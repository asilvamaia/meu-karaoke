const http = require("http");
const https = require("https");
const fs = require("fs");
const path = require("path");

const PORT = parseInt(process.env.PORT || "80", 10);
const PUBLIC_DIR = path.resolve(__dirname, "public");
const GITHUB_REPO = process.env.GITHUB_REPO || "asilvamaia/meu-karaoke";
const MICROSOFT_STORE_URL = "https://apps.microsoft.com/detail/9PDDSRM6Z3PV";

const CACHE_TTL_MS = 5 * 60 * 1000; // 5 min on successful GitHub lookup
const ERROR_BACKOFF_MS = 60 * 1000; // 60 s backoff on failed GitHub lookup
const MAX_GITHUB_BODY_BYTES = 512 * 1024; // 512 KB response size cap

const RATE_LIMIT_WINDOW_MS = 60 * 1000;
const RATE_LIMIT_MAX_REQUESTS = 60; // per IP per minute on /api/latest-release
const RATE_LIMIT_GLOBAL_MAX_REQUESTS = 300; // global cap across all IPs per minute
const RATE_LIMIT_MAX_ENTRIES = 5000; // hard memory cap for 512 MB container

const FALLBACK_RELEASE = {
  version: "1.0",
  tag: "v1.0",
  download_url:
    "https://github.com/asilvamaia/meu-karaoke/releases/download/v1.0/MeuKaraoke-1.0-windows-setup.exe",
  release_url: `https://github.com/${GITHUB_REPO}/releases/latest`,
  size_mb: 235,
  published_at: "",
  notes: "Instalador completo para Windows, macOS e Linux.",
  platforms: {
    windows: null,
    macos: null,
    linux_deb: null,
    linux_appimage: null,
  },
};

const SECURITY_HEADERS = {
  "Content-Security-Policy": [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com",
    "img-src 'self' data:",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "upgrade-insecure-requests",
  ].join("; "),
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
  "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
};

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".svg": "image/svg+xml",
  ".ico": "image/x-icon",
  ".webp": "image/webp",
  ".pdf": "application/pdf",
};

let releaseCache = {
  data: FALLBACK_RELEASE,
  hasRealData: false,
  expiresAt: 0,
};
let inFlightReleasePromise = null;

// Lightweight bounded in-memory rate limiter for /api/latest-release
const apiRateLimits = new Map();
let globalRateWindow = { count: 0, resetAt: 0 };

function normalizeIp(raw) {
  const ip = String(raw || "").trim();
  return ip.startsWith("::ffff:") ? ip.slice(7) : ip;
}

function isTrustedProxyIp(rawIp) {
  const ip = normalizeIp(rawIp).toLowerCase();
  if (!ip) return false;
  if (ip === "::1" || ip.startsWith("127.") || ip.startsWith("10.") || ip.startsWith("192.168.")) {
    return true;
  }
  if (ip.startsWith("172.")) {
    const second = parseInt(ip.split(".")[1], 10);
    if (second >= 16 && second <= 31) return true;
  }
  // IPv6 ULA (fc00::/7) and link-local (fe80::/10)
  if (ip.startsWith("fc") || ip.startsWith("fd") || ip.startsWith("fe80:")) {
    return true;
  }
  return false;
}

function getClientIp(req) {
  const remoteIp = normalizeIp(req.socket.remoteAddress || "unknown");
  // Trust only CF-Connecting-IP (overwritten by Cloudflare at the edge) when
  // the TCP connection arrives from our internal/private reverse proxy.
  // Never trust client-modifiable X-Forwarded-For chains.
  if (isTrustedProxyIp(remoteIp)) {
    const cfIp = req.headers["cf-connecting-ip"];
    if (typeof cfIp === "string" && cfIp.trim()) return normalizeIp(cfIp);
  }
  return remoteIp;
}

function isRateLimited(ip) {
  const now = Date.now();
  // Global safety cap prevents bypass even if upstream proxy headers were spoofed
  if (now >= globalRateWindow.resetAt) {
    globalRateWindow = { count: 1, resetAt: now + RATE_LIMIT_WINDOW_MS };
  } else {
    globalRateWindow.count += 1;
    if (globalRateWindow.count > RATE_LIMIT_GLOBAL_MAX_REQUESTS) {
      return true;
    }
  }
  const entry = apiRateLimits.get(ip);
  if (entry && now < entry.resetAt) {
    entry.count += 1;
    return entry.count > RATE_LIMIT_MAX_REQUESTS;
  }
  if (entry) {
    apiRateLimits.delete(ip);
  }
  if (apiRateLimits.size >= RATE_LIMIT_MAX_ENTRIES) {
    for (const [k, existing] of apiRateLimits.entries()) {
      if (now >= existing.resetAt) apiRateLimits.delete(k);
    }
    while (apiRateLimits.size >= RATE_LIMIT_MAX_ENTRIES) {
      const oldestKey = apiRateLimits.keys().next().value;
      apiRateLimits.delete(oldestKey);
    }
  }
  apiRateLimits.set(ip, { count: 1, resetAt: now + RATE_LIMIT_WINDOW_MS });
  return false;
}

function queryGitHubRelease() {
  if (inFlightReleasePromise) {
    return inFlightReleasePromise;
  }

  inFlightReleasePromise = new Promise((resolve) => {
    const failWithBackoff = () => {
      releaseCache.expiresAt = Date.now() + ERROR_BACKOFF_MS;
      resolve(releaseCache.data);
    };

    const req = https.get(
      `https://api.github.com/repos/${GITHUB_REPO}/releases/latest`,
      {
        headers: {
          "User-Agent": "MeuKaraoke-Website/1.0",
          Accept: "application/vnd.github+json",
        },
        timeout: 4500,
      },
      (res) => {
        if (res.statusCode !== 200) {
          res.resume();
          return failWithBackoff();
        }

        const chunks = [];
        let totalBytes = 0;
        let aborted = false;

        res.on("data", (chunk) => {
          totalBytes += chunk.length;
          if (totalBytes > MAX_GITHUB_BODY_BYTES) {
            aborted = true;
            req.destroy();
            return;
          }
          chunks.push(chunk);
        });

        res.on("end", () => {
          if (aborted) return failWithBackoff();
          try {
            const rel = JSON.parse(Buffer.concat(chunks).toString("utf-8"));
            const tag = String(rel.tag_name || FALLBACK_RELEASE.tag);
            const version = tag.replace(/^v/i, "");
            const assets = Array.isArray(rel.assets) ? rel.assets : [];
            const exeAsset = assets.find(
              (a) =>
                typeof a.name === "string" &&
                a.name.toLowerCase().endsWith(".exe") &&
                a.name.toLowerCase().includes("setup")
            );
            const macAsset = assets.find(
              (a) => typeof a.name === "string" && a.name.toLowerCase().endsWith(".dmg")
            );
            const debAsset = assets.find(
              (a) => typeof a.name === "string" && a.name.toLowerCase().endsWith(".deb")
            );
            const appImageAsset = assets.find(
              (a) => typeof a.name === "string" && a.name.toLowerCase().endsWith(".appimage")
            );
            const toInfo = (a) =>
              a
                ? {
                    name: a.name,
                    url: a.browser_download_url,
                    size_mb: a.size ? Math.round(a.size / (1024 * 1024)) : 0,
                  }
                : null;
            const data = {
              version,
              tag,
              download_url: exeAsset
                ? exeAsset.browser_download_url
                : rel.html_url || FALLBACK_RELEASE.download_url,
              release_url: rel.html_url || FALLBACK_RELEASE.release_url,
              size_mb: exeAsset && exeAsset.size ? Math.round(exeAsset.size / (1024 * 1024)) : 235,
              published_at: rel.published_at || "",
              notes: String(rel.body || "").trim() || FALLBACK_RELEASE.notes,
              platforms: {
                windows: toInfo(exeAsset),
                macos: toInfo(macAsset),
                linux_deb: toInfo(debAsset),
                linux_appimage: toInfo(appImageAsset),
              },
            };
            releaseCache = {
              data,
              hasRealData: true,
              expiresAt: Date.now() + CACHE_TTL_MS,
            };
            resolve(data);
          } catch {
            failWithBackoff();
          }
        });
      }
    );

    req.on("error", failWithBackoff);
    req.on("timeout", () => {
      req.destroy();
      failWithBackoff();
    });
  }).finally(() => {
    inFlightReleasePromise = null;
  });

  return inFlightReleasePromise;
}

function fetchLatestRelease() {
  const now = Date.now();
  if (now < releaseCache.expiresAt) {
    return Promise.resolve(releaseCache.data);
  }
  // Stale-while-revalidate: serve last known real release immediately while refreshing
  if (releaseCache.hasRealData) {
    void queryGitHubRelease();
    return Promise.resolve(releaseCache.data);
  }
  return queryGitHubRelease();
}

function writeResponse(res, statusCode, headers, body, isHead = false) {
  res.writeHead(statusCode, { ...SECURITY_HEADERS, ...headers });
  if (isHead || body == null) {
    res.end();
  } else {
    res.end(body);
  }
}

function send404(req, res, isHead) {
  const acceptsHtml = String(req.headers.accept || "").includes("text/html");
  const notFoundPage = path.join(PUBLIC_DIR, "404.html");
  if (acceptsHtml) {
    fs.readFile(notFoundPage, (err, content) => {
      if (!err) {
        writeResponse(
          res,
          404,
          { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" },
          content,
          isHead
        );
      } else {
        writeResponse(
          res,
          404,
          { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
          "404 Not Found",
          isHead
        );
      }
    });
    return;
  }
  writeResponse(
    res,
    404,
    { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
    "404 Not Found",
    isHead
  );
}

function sendFile(req, res, filePath, isHead) {
  fs.readFile(filePath, (err, content) => {
    if (err) {
      return send404(req, res, isHead);
    }
    const ext = path.extname(filePath).toLowerCase();
    writeResponse(
      res,
      200,
      {
        "Content-Type": MIME_TYPES[ext] || "application/octet-stream",
        "Cache-Control": ext === ".html" ? "no-cache" : "public, max-age=86400",
      },
      content,
      isHead
    );
  });
}

const server = http.createServer(async (req, res) => {
  const method = (req.method || "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD") {
    return writeResponse(
      res,
      405,
      { Allow: "GET, HEAD", "Content-Type": "text/plain; charset=utf-8" },
      "Method Not Allowed"
    );
  }
  const isHead = method === "HEAD";

  let urlPath;
  try {
    urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
  } catch {
    return writeResponse(res, 400, { "Content-Type": "text/plain; charset=utf-8" }, "Bad Request", isHead);
  }

  if (urlPath === "/api/latest-release") {
    if (isRateLimited(getClientIp(req))) {
      return writeResponse(
        res,
        429,
        {
          "Content-Type": "application/json; charset=utf-8",
          "Retry-After": "60",
          "Cache-Control": "no-store",
        },
        JSON.stringify({ error: "Too many requests" }),
        isHead
      );
    }
    const data = await fetchLatestRelease();
    return writeResponse(
      res,
      200,
      {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "public, max-age=120",
      },
      JSON.stringify(data),
      isHead
    );
  }

  if (urlPath === "/download" || urlPath === "/download/windows") {
    return writeResponse(res, 302, { Location: MICROSOFT_STORE_URL, "Cache-Control": "no-cache" }, null, isHead);
  }

  if (urlPath === "/download/windows-exe") {
    const data = await fetchLatestRelease();
    const target = (data.platforms && data.platforms.windows && data.platforms.windows.url) || data.download_url;
    return writeResponse(res, 302, { Location: target, "Cache-Control": "no-cache" }, null, isHead);
  }

  if (urlPath === "/download/macos") {
    const data = await fetchLatestRelease();
    const target = (data.platforms && data.platforms.macos && data.platforms.macos.url) || data.release_url;
    return writeResponse(res, 302, { Location: target, "Cache-Control": "no-cache" }, null, isHead);
  }

  if (urlPath === "/download/linux-deb") {
    const data = await fetchLatestRelease();
    const target = (data.platforms && data.platforms.linux_deb && data.platforms.linux_deb.url) || data.release_url;
    return writeResponse(res, 302, { Location: target, "Cache-Control": "no-cache" }, null, isHead);
  }

  if (urlPath === "/download/linux-appimage") {
    const data = await fetchLatestRelease();
    const target =
      (data.platforms && data.platforms.linux_appimage && data.platforms.linux_appimage.url) || data.release_url;
    return writeResponse(res, 302, { Location: target, "Cache-Control": "no-cache" }, null, isHead);
  }

  if (urlPath === "/health") {
    return writeResponse(
      res,
      200,
      { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" },
      JSON.stringify({ status: "ok" }),
      isHead
    );
  }

  if (urlPath === "/" || urlPath === "/index.html") {
    return sendFile(req, res, path.join(PUBLIC_DIR, "index.html"), isHead);
  }

  if (urlPath === "/privacidade" || urlPath === "/privacidade/" || urlPath === "/privacy" || urlPath === "/privacy/") {
    return sendFile(req, res, path.join(PUBLIC_DIR, "privacidade.html"), isHead);
  }

  if (urlPath === "/manual" || urlPath === "/manual/" || urlPath === "/manual-meu-karaoke.pdf") {
    const manualPath = path.join(PUBLIC_DIR, "manual-meu-karaoke.pdf");
    return fs.readFile(manualPath, (err, content) => {
      if (err) return send404(req, res, isHead);
      return writeResponse(
        res,
        200,
        {
          "Content-Type": "application/pdf",
          "Content-Disposition": 'inline; filename="Manual-Meu-Karaoke-v1.0.pdf"',
          "Cache-Control": "public, max-age=86400",
        },
        content,
        isHead
      );
    });
  }

  // Block hidden/dotfiles and resolve strictly inside PUBLIC_DIR
  const segments = urlPath.split("/").filter(Boolean);
  if (segments.some((seg) => seg.startsWith("."))) {
    return send404(req, res, isHead);
  }

  const fullPath = path.resolve(PUBLIC_DIR, ...segments);
  if (!fullPath.startsWith(PUBLIC_DIR + path.sep)) {
    return send404(req, res, isHead);
  }

  fs.stat(fullPath, (err, stats) => {
    if (!err && stats.isFile()) {
      sendFile(req, res, fullPath, isHead);
    } else {
      send404(req, res, isHead);
    }
  });
});

server.listen(PORT, "0.0.0.0", () => {
  console.log(`Meu Karaoke site running on port ${PORT}`);
});
