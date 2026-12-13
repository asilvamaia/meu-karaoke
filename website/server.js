const http = require("http");
const https = require("https");
const fs = require("fs");
const path = require("path");

const PORT = parseInt(process.env.PORT || "80", 10);
const PUBLIC_DIR = path.join(__dirname, "public");
const GITHUB_REPO = process.env.GITHUB_REPO || "asilvamaia/meu-karaoke";

const FALLBACK_RELEASE = {
  version: "1.0",
  tag: "v1.0",
  download_url:
    "https://github.com/asilvamaia/meu-karaoke/releases/download/v1.0/MeuKaraoke-1.0-windows-setup.exe",
  release_url: `https://github.com/${GITHUB_REPO}/releases/latest`,
  size_mb: 235,
  published_at: "",
  notes: "Instalador completo para Windows 10/11 (64-bit) com FFmpeg, Deno e yt-dlp integrados.",
};

let releaseCache = { ts: 0, data: FALLBACK_RELEASE };
const CACHE_TTL_MS = 5 * 60 * 1000;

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
};

function fetchLatestRelease() {
  return new Promise((resolve) => {
    const now = Date.now();
    if (now - releaseCache.ts < CACHE_TTL_MS && releaseCache.data) {
      return resolve(releaseCache.data);
    }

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
        let body = "";
        res.on("data", (chunk) => (body += chunk));
        res.on("end", () => {
          try {
            if (res.statusCode !== 200) return resolve(releaseCache.data);
            const rel = JSON.parse(body);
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
            releaseCache = { ts: Date.now(), data };
            resolve(data);
          } catch {
            resolve(releaseCache.data);
          }
        });
      }
    );

    req.on("error", () => resolve(releaseCache.data));
    req.on("timeout", () => {
      req.destroy();
      resolve(releaseCache.data);
    });
  });
}

function sendFile(res, filePath) {
  fs.readFile(filePath, (err, content) => {
    if (err) {
      res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
      res.end("Not found");
      return;
    }
    const ext = path.extname(filePath).toLowerCase();
    res.writeHead(200, {
      "Content-Type": MIME_TYPES[ext] || "application/octet-stream",
      "Cache-Control": ext === ".html" ? "no-cache" : "public, max-age=86400",
    });
    res.end(content);
  });
}

const server = http.createServer(async (req, res) => {
  const urlPath = (req.url || "/").split("?")[0];

  if (urlPath === "/api/latest-release") {
    const data = await fetchLatestRelease();
    res.writeHead(200, {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "public, max-age=120",
    });
    res.end(JSON.stringify(data));
    return;
  }

const MICROSOFT_STORE_URL = "https://apps.microsoft.com/detail/9PDDSRM6Z3PV";

  if (urlPath === "/download" || urlPath === "/download/windows") {
    res.writeHead(302, { Location: MICROSOFT_STORE_URL });
    res.end();
    return;
  }

  if (urlPath === "/download/windows-exe") {
    const data = await fetchLatestRelease();
    const target = (data.platforms && data.platforms.windows && data.platforms.windows.url) || data.download_url;
    res.writeHead(302, { Location: target });
    res.end();
    return;
  }

  if (urlPath === "/download/macos") {
    const data = await fetchLatestRelease();
    const target = (data.platforms && data.platforms.macos && data.platforms.macos.url) || data.release_url;
    res.writeHead(302, { Location: target });
    res.end();
    return;
  }

  if (urlPath === "/download/linux-deb") {
    const data = await fetchLatestRelease();
    const target = (data.platforms && data.platforms.linux_deb && data.platforms.linux_deb.url) || data.release_url;
    res.writeHead(302, { Location: target });
    res.end();
    return;
  }

  if (urlPath === "/download/linux-appimage") {
    const data = await fetchLatestRelease();
    const target = (data.platforms && data.platforms.linux_appimage && data.platforms.linux_appimage.url) || data.release_url;
    res.writeHead(302, { Location: target });
    res.end();
    return;
  }

  if (urlPath === "/health") {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ status: "ok" }));
    return;
  }

  if (urlPath === "/privacidade" || urlPath === "/privacidade/" || urlPath === "/privacy" || urlPath === "/privacy/") {
    sendFile(res, path.join(PUBLIC_DIR, "privacidade.html"));
    return;
  }

  const safePath = path.normalize(urlPath === "/" ? "/index.html" : urlPath).replace(/^(\.\.[/\\])+/, "");
  const fullPath = path.join(PUBLIC_DIR, safePath);
  if (!fullPath.startsWith(PUBLIC_DIR)) {
    res.writeHead(403);
    res.end("Forbidden");
    return;
  }

  fs.stat(fullPath, (err, stats) => {
    if (!err && stats.isFile()) {
      sendFile(res, fullPath);
    } else {
      sendFile(res, path.join(PUBLIC_DIR, "index.html"));
    }
  });
});

server.listen(PORT, "0.0.0.0", () => {
  console.log(`Meu Karaoke site running on port ${PORT}`);
});
