#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$REPO_ROOT"

VERSION="$(python3 -c "import re; print(re.search(r'__version__\s*=\s*\"([^\"]+)\"', open('pikaraoke/version.py').read()).group(1))")"
DEB_VERSION="${VERSION}"
if [[ ! "$DEB_VERSION" =~ ^[0-9]+(\.[0-9]+)+$ ]]; then
  DEB_VERSION="1.0.0"
fi

echo "=== Meu Karaokê Linux Build (v$VERSION) ==="

echo "[1/5] Compiling Babel translations..."
pybabel compile -f -d pikaraoke/translations

echo "[2/5] Running PyInstaller..."
rm -rf build/linux_build dist/MeuKaraoke
pyinstaller --noconfirm --clean \
  --workpath build/linux_build \
  --distpath dist \
  build_scripts/unix/pikaraoke_unix.spec

BIN_DIR="dist/MeuKaraoke/bin"
mkdir -p "$BIN_DIR"

echo "[3/5] Bundling ffmpeg, ffprobe, yt-dlp, and deno..."
# yt-dlp standalone Linux binary
curl -fsSL "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux" -o "$BIN_DIR/yt-dlp"
chmod +x "$BIN_DIR/yt-dlp"

# deno Linux x86_64 binary
curl -fsSL "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-unknown-linux-gnu.zip" -o /tmp/deno.zip
unzip -o /tmp/deno.zip -d "$BIN_DIR"
chmod +x "$BIN_DIR/deno"
rm -f /tmp/deno.zip

# ffmpeg + ffprobe static Linux x86_64 binaries (BtbN GPL build)
curl -fsSL "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz" -o /tmp/ffmpeg.tar.xz
mkdir -p /tmp/ffmpeg_ext
tar -xJf /tmp/ffmpeg.tar.xz -C /tmp/ffmpeg_ext --strip-components=1
cp /tmp/ffmpeg_ext/bin/ffmpeg /tmp/ffmpeg_ext/bin/ffprobe "$BIN_DIR/"
chmod +x "$BIN_DIR/ffmpeg" "$BIN_DIR/ffprobe"
rm -rf /tmp/ffmpeg.tar.xz /tmp/ffmpeg_ext

echo "[4/5] Building .deb package..."
DEB_ROOT="build/deb_pkg"
rm -rf "$DEB_ROOT"
mkdir -p "$DEB_ROOT/DEBIAN" \
  "$DEB_ROOT/opt/meu-karaoke" \
  "$DEB_ROOT/usr/bin" \
  "$DEB_ROOT/usr/share/applications" \
  "$DEB_ROOT/usr/share/icons/hicolor/256x256/apps"

cp -a dist/MeuKaraoke/. "$DEB_ROOT/opt/meu-karaoke/"
ln -sf /opt/meu-karaoke/MeuKaraoke "$DEB_ROOT/usr/bin/meu-karaoke"
cp pikaraoke/static/images/logo.png "$DEB_ROOT/usr/share/icons/hicolor/256x256/apps/meu-karaoke.png"

cat > "$DEB_ROOT/usr/share/applications/meu-karaoke.desktop" <<'EOF'
[Desktop Entry]
Name=Meu Karaokê
Comment=Transforme sua TV e celulares em um karaokê completo na rede local
Exec=/opt/meu-karaoke/MeuKaraoke
Icon=meu-karaoke
Terminal=false
Type=Application
Categories=AudioVideo;Audio;Music;
EOF

cat > "$DEB_ROOT/DEBIAN/control" <<EOF
Package: meu-karaoke
Version: ${DEB_VERSION}
Section: sound
Priority: optional
Architecture: amd64
Maintainer: Ale MaIA <alemaia@alemaia.com.br>
Homepage: https://meukaraoke.app.br
Description: Meu Karaokê — Servidor e player de karaokê local para TV e celular
 Transforme seu PC e sua TV em uma máquina de karaokê completa.
 Convidados escaneiam o QR Code no celular para pedir músicas sem instalar app.
EOF

DEB_OUT="dist/MeuKaraoke-${VERSION}-linux-x86_64.deb"
dpkg-deb --build --root-owner-group "$DEB_ROOT" "$DEB_OUT"

echo "[5/5] Building .AppImage..."
APPDIR="build/MeuKaraoke.AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin"
cp -a dist/MeuKaraoke/. "$APPDIR/usr/bin/"
cp pikaraoke/static/images/logo.png "$APPDIR/meu-karaoke.png"
ln -sf meu-karaoke.png "$APPDIR/.DirIcon"

cat > "$APPDIR/meu-karaoke.desktop" <<'EOF'
[Desktop Entry]
Name=Meu Karaokê
Comment=Transforme sua TV e celulares em um karaokê completo na rede local
Exec=MeuKaraoke
Icon=meu-karaoke
Terminal=false
Type=Application
Categories=AudioVideo;Audio;Music;
EOF

cat > "$APPDIR/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "$0")")"
export PATH="$HERE/usr/bin/bin:$PATH"
exec "$HERE/usr/bin/MeuKaraoke" "$@"
EOF
chmod +x "$APPDIR/AppRun"

curl -fsSL "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage" -o /tmp/appimagetool
chmod +x /tmp/appimagetool
APPIMAGE_OUT="dist/MeuKaraoke-${VERSION}-linux-x86_64.AppImage"
ARCH=x86_64 /tmp/appimagetool --appimage-extract-and-run "$APPDIR" "$APPIMAGE_OUT"
chmod +x "$APPIMAGE_OUT"
rm -f /tmp/appimagetool

echo "=== Linux build complete! ==="
ls -lh "$DEB_OUT" "$APPIMAGE_OUT"
