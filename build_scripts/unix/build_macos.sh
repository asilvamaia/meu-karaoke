#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$REPO_ROOT"

VERSION="$(python3 -c "import re; print(re.search(r'__version__\s*=\s*\"([^\"]+)\"', open('pikaraoke/version.py').read()).group(1))")"
ARCH_RAW="$(uname -m)"
if [[ "$ARCH_RAW" == "arm64" ]]; then
  ARCH_LABEL="arm64"
  DENO_ASSET="deno-aarch64-apple-darwin.zip"
else
  ARCH_LABEL="x86_64"
  DENO_ASSET="deno-x86_64-apple-darwin.zip"
fi

echo "=== Meu Karaokê macOS Build (v$VERSION - $ARCH_LABEL) ==="

echo "[1/5] Compiling Babel translations..."
pybabel compile -f -d pikaraoke/translations

echo "[2/5] Running PyInstaller..."
rm -rf build/macos_build dist/MeuKaraoke dist/MeuKaraoke.app
pyinstaller --noconfirm --clean \
  --workpath build/macos_build \
  --distpath dist \
  build_scripts/unix/pikaraoke_unix.spec

APP_BUNDLE="dist/MeuKaraoke.app"
BIN_DIR="$APP_BUNDLE/Contents/MacOS/bin"
mkdir -p "$BIN_DIR"

echo "[3/5] Bundling ffmpeg, ffprobe, yt-dlp, and deno..."
# yt-dlp universal macOS binary
curl -fsSL "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_macos" -o "$BIN_DIR/yt-dlp"
chmod +x "$BIN_DIR/yt-dlp"

# deno macOS binary
curl -fsSL "https://github.com/denoland/deno/releases/latest/download/${DENO_ASSET}" -o /tmp/deno.zip
unzip -o /tmp/deno.zip -d "$BIN_DIR"
chmod +x "$BIN_DIR/deno"
rm -f /tmp/deno.zip

# ffmpeg + ffprobe via Homebrew (installed in runner) or static download
if command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1; then
  # Copy static or brew ffmpeg if available; prefer evermeet/static or brew + dylibs?
  # Static binaries are self-contained without Homebrew dylib path issues!
  true
fi

# Download self-contained static macOS ffmpeg & ffprobe builds
if [[ "$ARCH_LABEL" == "arm64" ]]; then
  curl -fsSL "https://www.osxexperts.net/ffmpeg71arm.zip" -o /tmp/ffmpeg.zip || true
  curl -fsSL "https://www.osxexperts.net/ffprobe71arm.zip" -o /tmp/ffprobe.zip || true
else
  curl -fsSL "https://evermeet.cx/ffmpeg/getrelease/ffmpeg/zip" -o /tmp/ffmpeg.zip || true
  curl -fsSL "https://evermeet.cx/ffmpeg/getrelease/ffprobe/zip" -o /tmp/ffprobe.zip || true
fi

if [[ -s /tmp/ffmpeg.zip && -s /tmp/ffprobe.zip ]] && unzip -tq /tmp/ffmpeg.zip >/dev/null 2>&1 && unzip -tq /tmp/ffprobe.zip >/dev/null 2>&1; then
  unzip -o /tmp/ffmpeg.zip -d "$BIN_DIR"
  unzip -o /tmp/ffprobe.zip -d "$BIN_DIR"
else
  echo "Falling back to system ffmpeg/ffprobe..."
  cp "$(command -v ffmpeg)" "$BIN_DIR/ffmpeg"
  cp "$(command -v ffprobe)" "$BIN_DIR/ffprobe"
fi
chmod +x "$BIN_DIR/ffmpeg" "$BIN_DIR/ffprobe"
rm -f /tmp/ffmpeg.zip /tmp/ffprobe.zip

echo "[4/5] Applying ad-hoc codesign to app bundle..."
codesign --force --deep --sign - "$APP_BUNDLE"

echo "[5/5] Creating .dmg installer..."
DMG_STAGING="build/dmg_staging"
rm -rf "$DMG_STAGING"
mkdir -p "$DMG_STAGING"
cp -R "$APP_BUNDLE" "$DMG_STAGING/"
ln -s /Applications "$DMG_STAGING/Applications"

DMG_OUT="dist/MeuKaraoke-${VERSION}-macos-${ARCH_LABEL}.dmg"
rm -f "$DMG_OUT"
hdiutil create \
  -volname "Meu Karaokê ${VERSION}" \
  -srcfolder "$DMG_STAGING" \
  -ov -format UDZO \
  "$DMG_OUT"

echo "=== macOS build complete! ==="
ls -lh "$DMG_OUT"
