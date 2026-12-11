"""Central branding and update-source configuration for Meu Karaoke.

Change ``UPDATE_MANIFEST_URL`` or ``UPDATE_GITHUB_REPO`` here (or override them
at runtime via ``config.ini`` or environment variables) before building a new
release so installed clients automatically detect and install updates.
"""

from __future__ import annotations

APP_NAME = "Meu Karaokê"
APP_SLUG = "MeuKaraoke"

# Option A — JSON manifest hosted anywhere (Netlify, Cloudflare, own website, etc.)
# Expected JSON format:
#   {
#     "version": "1.24.0",
#     "download_url": "https://.../MeuKaraoke-1.24.0-windows-setup.exe",
#     "release_url": "https://...",
#     "notes": "Novidades desta versão..."
#   }
# Leave empty ("") to use GitHub Releases below.
UPDATE_MANIFEST_URL = ""

# Option B — GitHub Releases ("owner/repo").
# Whenever you publish a GitHub Release with MeuKaraoke-X.Y.Z-windows-setup.exe
# attached, installed clients will detect it automatically.
UPDATE_GITHUB_REPO = "asilvamaia/meu-karaoke"
