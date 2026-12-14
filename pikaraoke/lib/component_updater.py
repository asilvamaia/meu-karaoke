"""Component version checking and in-app updater for PiKaraoke.

Manages checking and updating the four core runtime components:
- ``yt-dlp``: standalone self-updating binary (all supported platforms)
- ``ffmpeg``: FFmpeg + FFprobe full build with librubberband (Windows managed bin)
- ``deno``: JavaScript runtime for yt-dlp (Windows managed bin)
- ``pikaraoke``: PiKaraoke itself (GitHub release check, Windows installer launch,
  or uv/pip upgrade in non-frozen installs)
"""

from __future__ import annotations

import logging
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pikaraoke import VERSION
from pikaraoke.lib.branding import (
    APP_NAME,
    APP_SLUG,
    UPDATE_GITHUB_REPO,
    UPDATE_MANIFEST_URL,
)
from pikaraoke.lib.ffmpeg import get_ffmpeg_version, is_transpose_enabled
from pikaraoke.lib.get_platform import get_installed_js_runtime, is_windows
from pikaraoke.lib.windows_runtime import (
    configure_runtime_path,
    get_managed_bin_dir,
    is_frozen,
)
from pikaraoke.lib.youtube_dl import get_youtubedl_version, upgrade_youtubedl

if TYPE_CHECKING:
    from pikaraoke.karaoke import Karaoke

COMPONENTS = ("pikaraoke", "yt-dlp", "ffmpeg", "deno")
_GITHUB_API_HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": f"{APP_SLUG}/{VERSION}",
}
_CHUNK_SIZE = 1 << 16


@dataclass
class AppUpdateInfo:
    """Result of checking for a new Meu Karaoke release."""

    current_version: str
    latest_version: str | None = None
    update_available: bool = False
    download_url: str = ""
    release_url: str = ""
    notes: str = ""


@dataclass
class ComponentStatus:
    """Snapshot of a single component's installed and latest versions."""

    id: str
    name: str
    installed_version: str
    latest_version: str | None = None
    update_available: bool = False
    can_auto_update: bool = True
    location: str = ""
    release_url: str = ""
    note: str = ""


@dataclass
class UpdateResult:
    """Outcome of updating a single component."""

    component: str
    success: bool
    message: str
    old_version: str = ""
    new_version: str = ""
    restart_required: bool = False
    release_url: str = ""


def _parse_version_tuple(version: str | None) -> tuple[int, ...] | None:
    """Extract numeric version segments for loose semantic/calver comparison."""
    if not version:
        return None
    cleaned = version.strip().lstrip("vV")
    nums = re.findall(r"\d+", cleaned)
    if not nums:
        return None
    return tuple(int(n) for n in nums[:4])


def is_newer_version(installed: str | None, latest: str | None) -> bool:
    """Return True when ``latest`` is strictly newer than ``installed``."""
    if not latest:
        return False
    if not installed or installed.lower() in (
        "not found",
        "not installed",
        "error",
        "ffmpeg is not installed",
        "unable to parse ffmpeg version",
    ):
        return True
    v_inst = _parse_version_tuple(installed)
    v_lat = _parse_version_tuple(latest)
    if v_inst is None or v_lat is None:
        return installed.strip().lstrip("vV") != latest.strip().lstrip("vV")
    # Pad shorter tuple with zeros for fair comparison (e.g. 7.1 vs 7.1.1)
    max_len = max(len(v_inst), len(v_lat))
    v_inst_pad = v_inst + (0,) * (max_len - len(v_inst))
    v_lat_pad = v_lat + (0,) * (max_len - len(v_lat))
    return v_lat_pad > v_inst_pad


def _github_latest_release(repo: str, timeout: int = 15) -> dict[str, Any] | None:
    """Fetch the latest GitHub release JSON for ``owner/repo``.

    Falls back to ``/releases?per_page=1`` when ``/releases/latest`` returns 404
    (for example when only pre-releases exist on GitHub).
    """
    import requests

    url = f"https://api.github.com/repos/{repo}/releases/latest"
    try:
        resp = requests.get(url, headers=_GITHUB_API_HEADERS, timeout=timeout)
        if resp.status_code == 404:
            fallback_url = f"https://api.github.com/repos/{repo}/releases?per_page=5"
            fb_resp = requests.get(fallback_url, headers=_GITHUB_API_HEADERS, timeout=timeout)
            fb_resp.raise_for_status()
            releases = fb_resp.json()
            if isinstance(releases, list):
                for rel in releases:
                    if isinstance(rel, dict) and not rel.get("draft"):
                        return rel
            return None
        resp.raise_for_status()
        return resp.json()
    except (requests.RequestException, ValueError) as exc:
        logging.warning("Failed to query latest release for %s: %s", repo, exc)
        return None


def _download_file(url: str, dest: Path, timeout: tuple[int, int] = (15, 300)) -> None:
    """Stream-download ``url`` to ``dest``."""
    import requests

    with requests.get(url, headers=_GITHUB_API_HEADERS, stream=True, timeout=timeout) as resp:
        resp.raise_for_status()
        with open(dest, "wb") as fh:
            for chunk in resp.iter_content(chunk_size=_CHUNK_SIZE):
                if chunk:
                    fh.write(chunk)


def _safe_replace_binary(src: Path, dest: Path) -> None:
    """Replace ``dest`` with ``src``, handling Windows in-use executables gracefully."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not is_windows():
        os.chmod(src, 0o755)
        os.replace(src, dest)
        return

    old_backup = dest.with_suffix(dest.suffix + ".old")
    if old_backup.exists():
        try:
            old_backup.unlink()
        except OSError:
            pass

    try:
        os.replace(src, dest)
    except PermissionError:
        # On Windows, a running executable can often be renamed even when it
        # cannot be unlinked directly.
        if dest.exists():
            os.replace(dest, old_backup)
        os.replace(src, dest)


def get_deno_version() -> str:
    """Return installed Deno version string, or 'Not installed'."""
    deno_path = shutil.which("deno")
    if not deno_path:
        return "Not installed"
    try:
        out = subprocess.check_output([deno_path, "--version"], stderr=subprocess.STDOUT, text=True)
        first_line = out.splitlines()[0].strip() if out else ""
        # Format: "deno 2.x.y (release, ...)"
        parts = first_line.split()
        if len(parts) >= 2 and parts[0].lower() == "deno":
            return parts[1]
        return first_line or "Unknown"
    except (subprocess.CalledProcessError, FileNotFoundError, OSError) as exc:
        logging.warning("Could not read deno version: %s", exc)
        return "Error"


def get_update_manifest_url(preferences: Any | None = None) -> str:
    """Return configured JSON manifest URL for app updates, or empty string."""
    env_url = os.environ.get("MEUKARAOKE_UPDATE_URL", "").strip()
    if env_url:
        return env_url
    if preferences is not None:
        pref_url = str(preferences.get("update_manifest_url") or "").strip()
        if pref_url:
            return pref_url
    return UPDATE_MANIFEST_URL.strip()


def get_pikaraoke_repo(preferences: Any | None = None) -> str:
    """Return the GitHub repo used for app release checks."""
    for env_key in ("MEUKARAOKE_UPDATE_REPO", "PIKARAOKE_UPDATE_REPO"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
    if preferences is not None:
        pref_repo = str(preferences.get("update_github_repo") or "").strip()
        if pref_repo:
            return pref_repo
    return UPDATE_GITHUB_REPO.strip()


def check_app_update(
    timeout: float = 4.0,
    preferences: Any | None = None,
) -> AppUpdateInfo:
    """Check either the configured JSON manifest URL or GitHub Releases for a newer app version."""
    from pikaraoke.lib.windows_runtime import is_msix_package

    if is_msix_package():
        return AppUpdateInfo(
            current_version=VERSION,
            latest_version=VERSION,
            update_available=False,
            download_url=None,
            release_url=None,
            notes="Updates managed by Microsoft Store",
        )
    manifest_url = get_update_manifest_url(preferences)
    if manifest_url:
        import requests

        try:
            resp = requests.get(manifest_url, headers=_GITHUB_API_HEADERS, timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
            latest = str(data.get("version", "")).strip().lstrip("vV") or None
            download_url = str(data.get("download_url", "")).strip()
            release_url = str(data.get("release_url", "")).strip() or download_url
            notes = str(data.get("notes", "")).strip()
            return AppUpdateInfo(
                current_version=VERSION,
                latest_version=latest,
                update_available=is_newer_version(VERSION, latest),
                download_url=download_url,
                release_url=release_url,
                notes=notes,
            )
        except Exception as exc:
            logging.warning("Failed to check update manifest %s: %s", manifest_url, exc)
            return AppUpdateInfo(current_version=VERSION)

    repo = get_pikaraoke_repo(preferences)
    rel = _github_latest_release(repo, timeout=int(max(2, round(timeout))))
    default_url = f"https://github.com/{repo}/releases/latest"
    if not rel:
        return AppUpdateInfo(current_version=VERSION, release_url=default_url)

    latest = str(rel.get("tag_name", "")).strip().lstrip("vV") or None
    release_url = str(rel.get("html_url", "")).strip() or default_url
    notes = str(rel.get("body", "") or "").strip()
    download_url = ""
    for asset in rel.get("assets", []):
        name = str(asset.get("name", ""))
        if name.lower().endswith(".exe") and "setup" in name.lower():
            download_url = str(asset.get("browser_download_url", "")).strip()
            break

    return AppUpdateInfo(
        current_version=VERSION,
        latest_version=latest,
        update_available=is_newer_version(VERSION, latest),
        download_url=download_url,
        release_url=release_url,
        notes=notes,
    )


def download_and_launch_installer(download_url: str, version: str) -> tuple[bool, str]:
    """Download a Windows setup .exe to TEMP and launch it."""
    installer_name = f"{APP_SLUG}-{version}-windows-setup.exe"
    installer_path = Path(tempfile.gettempdir()) / installer_name
    try:
        logging.info("Downloading %s installer from %s", APP_NAME, download_url)
        _download_file(download_url, installer_path)
        subprocess.Popen([str(installer_path)], close_fds=True)
        return True, f"Instalador do {APP_NAME} {version} baixado e iniciado."
    except Exception as exc:
        logging.error("Failed to download/launch installer: %s", exc)
        return False, f"Falha ao baixar o instalador do {APP_NAME}: {exc}"


def prompt_windows_startup_update(preferences: Any | None = None) -> bool:
    """Check for app updates on Windows startup and prompt the user via native dialog.

    Returns True if the user chose to update and the new installer was launched
    (meaning the current process should exit cleanly so files can be replaced).
    """
    if not is_windows():
        return False
    from pikaraoke.lib.windows_runtime import is_msix_package

    if is_msix_package():
        return False
    if os.environ.get("MEUKARAOKE_SKIP_UPDATE_CHECK", "").lower() in ("1", "true", "yes"):
        return False

    info = check_app_update(timeout=3.5, preferences=preferences)
    if not info.update_available or not info.latest_version:
        return False

    try:
        import ctypes
        import webbrowser

        notes_preview = ""
        if info.notes:
            short = info.notes.strip().splitlines()[:4]
            notes_preview = "\n\nNovidades:\n" + "\n".join(short)
            if len(notes_preview) > 360:
                notes_preview = notes_preview[:357] + "..."

        message = (
            f"Uma nova versão do {APP_NAME} está disponível!\n\n"
            f"Versão atual: {info.current_version}\n"
            f"Nova versão: {info.latest_version}"
            f"{notes_preview}\n\n"
            "Deseja atualizar agora?"
        )
        title = f"{APP_NAME} — Atualização disponível"
        # MB_YESNO (0x04) | MB_ICONINFORMATION (0x40) | MB_TOPMOST (0x40000)
        IDYES = 6
        choice = ctypes.windll.user32.MessageBoxW(0, message, title, 0x04 | 0x40 | 0x40000)
        if choice != IDYES:
            return False

        if info.download_url:
            ok, msg = download_and_launch_installer(info.download_url, info.latest_version)
            if ok:
                return True
            ctypes.windll.user32.MessageBoxW(0, msg, title, 0x00 | 0x10 | 0x40000)
            return False

        if info.release_url:
            webbrowser.open(info.release_url)
        return False
    except Exception as exc:
        logging.debug("Startup update prompt failed: %s", exc)
        return False


def get_component_status(component: str, check_remote: bool = False) -> ComponentStatus:
    """Collect current (and optionally latest) version info for a component."""
    configure_runtime_path()

    if component == "pikaraoke":
        repo = get_pikaraoke_repo()
        status = ComponentStatus(
            id="pikaraoke",
            name=APP_NAME,
            installed_version=VERSION,
            can_auto_update=True,
            location=sys.executable if is_frozen() else str(Path(__file__).resolve().parent.parent),
            release_url=f"https://github.com/{repo}/releases/latest",
        )
        if check_remote:
            info = check_app_update(timeout=10.0)
            if info.latest_version:
                status.latest_version = info.latest_version
                status.release_url = info.release_url or status.release_url
                status.update_available = info.update_available
        return status

    if component == "yt-dlp":
        installed = get_youtubedl_version()
        yt_loc = shutil.which("yt-dlp") or ""
        from pikaraoke.lib.ytdlp_binary import binary_path

        managed_yt = binary_path()
        if os.path.exists(managed_yt):
            yt_loc = managed_yt
        status = ComponentStatus(
            id="yt-dlp",
            name="yt-dlp",
            installed_version=installed,
            can_auto_update=True,
            location=yt_loc or "python module",
            release_url="https://github.com/yt-dlp/yt-dlp/releases/latest",
        )
        if check_remote:
            rel = _github_latest_release("yt-dlp/yt-dlp")
            if rel:
                latest = str(rel.get("tag_name", "")).lstrip("vV")
                status.latest_version = latest or None
                status.release_url = rel.get("html_url", status.release_url)
                status.update_available = is_newer_version(installed, latest)
        return status

    if component == "ffmpeg":
        installed = get_ffmpeg_version()
        ff_loc = shutil.which("ffmpeg") or ""
        transpose_ok = is_transpose_enabled()
        status = ComponentStatus(
            id="ffmpeg",
            name="FFmpeg",
            installed_version=installed,
            can_auto_update=is_windows(),
            location=ff_loc,
            release_url="https://github.com/GyanD/codexffmpeg/releases/latest",
            note="" if transpose_ok else "librubberband missing (pitch shift disabled)",
        )
        if check_remote:
            rel = _github_latest_release("GyanD/codexffmpeg")
            if rel:
                latest = str(rel.get("tag_name", "")).lstrip("vV")
                status.latest_version = latest or None
                status.release_url = rel.get("html_url", status.release_url)
                status.update_available = is_newer_version(installed, latest)
        return status

    if component == "deno":
        installed = get_deno_version()
        deno_loc = shutil.which("deno") or ""
        active_rt = get_installed_js_runtime()
        note = ""
        if installed == "Not installed" and active_rt:
            note = f"Using {active_rt} as JS runtime"
        status = ComponentStatus(
            id="deno",
            name="Deno (JS Runtime)",
            installed_version=installed,
            can_auto_update=is_windows(),
            location=deno_loc,
            release_url="https://github.com/denoland/deno/releases/latest",
            note=note,
        )
        if check_remote:
            rel = _github_latest_release("denoland/deno")
            if rel:
                latest = str(rel.get("tag_name", "")).lstrip("vV")
                status.latest_version = latest or None
                status.release_url = rel.get("html_url", status.release_url)
                status.update_available = is_newer_version(installed, latest)
        return status

    raise ValueError(f"Unknown component: {component}")


def get_all_components_status(check_remote: bool = False) -> list[dict[str, Any]]:
    """Return status dictionaries for all managed components."""
    return [asdict(get_component_status(c, check_remote=check_remote)) for c in COMPONENTS]


def update_ytdlp_component(k: Karaoke | None = None) -> UpdateResult:
    """Update yt-dlp via PiKaraoke's self-updating standalone binary workflow."""
    old_ver = get_youtubedl_version()
    new_ver = upgrade_youtubedl()
    if k is not None:
        k.youtubedl_version = new_ver
    if new_ver in ("Not found", "Error"):
        return UpdateResult(
            component="yt-dlp",
            success=False,
            message="Failed to update yt-dlp.",
            old_version=old_ver,
            new_version=new_ver,
        )
    msg = (
        f"yt-dlp updated from {old_ver} to {new_ver}."
        if old_ver != new_ver
        else f"yt-dlp is already up to date ({new_ver})."
    )
    return UpdateResult(
        component="yt-dlp",
        success=True,
        message=msg,
        old_version=old_ver,
        new_version=new_ver,
    )


def update_ffmpeg_component(k: Karaoke | None = None) -> UpdateResult:
    """Download and install the latest Windows FFmpeg full build (with librubberband)."""
    old_ver = get_ffmpeg_version()
    if not is_windows():
        return UpdateResult(
            component="ffmpeg",
            success=False,
            message="Automatic FFmpeg updates are currently supported on Windows only. Use your OS package manager.",
            old_version=old_ver,
            new_version=old_ver,
        )

    rel = _github_latest_release("GyanD/codexffmpeg")
    if not rel:
        return UpdateResult(
            component="ffmpeg",
            success=False,
            message="Could not reach GitHub to check for FFmpeg releases.",
            old_version=old_ver,
            new_version=old_ver,
        )

    asset_url = None
    for asset in rel.get("assets", []):
        name = str(asset.get("name", "")).lower()
        if name.endswith("-full_build.zip"):
            asset_url = asset.get("browser_download_url")
            break

    if not asset_url:
        return UpdateResult(
            component="ffmpeg",
            success=False,
            message="No Windows full_build.zip asset found in the latest FFmpeg release.",
            old_version=old_ver,
            new_version=old_ver,
            release_url=rel.get("html_url", ""),
        )

    bin_dir = get_managed_bin_dir(create=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="pikaraoke_ffmpeg_", dir=str(bin_dir)))
    zip_path = tmp_dir / "ffmpeg.zip"
    try:
        logging.info("Downloading FFmpeg from %s", asset_url)
        _download_file(asset_url, zip_path)

        extracted: dict[str, Path] = {}
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.namelist():
                base = os.path.basename(member).lower()
                if base in ("ffmpeg.exe", "ffprobe.exe"):
                    out_file = tmp_dir / base
                    with zf.open(member) as src_fh, open(out_file, "wb") as dst_fh:
                        shutil.copyfileobj(src_fh, dst_fh)
                    extracted[base] = out_file

        if "ffmpeg.exe" not in extracted or "ffprobe.exe" not in extracted:
            return UpdateResult(
                component="ffmpeg",
                success=False,
                message="Downloaded FFmpeg archive did not contain ffmpeg.exe and ffprobe.exe.",
                old_version=old_ver,
                new_version=old_ver,
            )

        for name, src_file in extracted.items():
            _safe_replace_binary(src_file, bin_dir / name)

        configure_runtime_path()
        new_ver = get_ffmpeg_version()
        if k is not None:
            k.ffmpeg_version = new_ver
            k.is_transpose_enabled = is_transpose_enabled()

        return UpdateResult(
            component="ffmpeg",
            success=True,
            message=f"FFmpeg updated to {new_ver}.",
            old_version=old_ver,
            new_version=new_ver,
        )
    except Exception as exc:
        logging.error("FFmpeg update failed: %s", exc)
        return UpdateResult(
            component="ffmpeg",
            success=False,
            message=f"FFmpeg update failed: {exc}",
            old_version=old_ver,
            new_version=get_ffmpeg_version(),
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def update_deno_component(k: Karaoke | None = None) -> UpdateResult:
    """Download and install the latest Windows Deno standalone binary."""
    old_ver = get_deno_version()
    if not is_windows():
        return UpdateResult(
            component="deno",
            success=False,
            message="Automatic Deno updates are currently supported on Windows only. Run 'deno upgrade'.",
            old_version=old_ver,
            new_version=old_ver,
        )

    rel = _github_latest_release("denoland/deno")
    if not rel:
        return UpdateResult(
            component="deno",
            success=False,
            message="Could not reach GitHub to check for Deno releases.",
            old_version=old_ver,
            new_version=old_ver,
        )

    machine = platform.machine().lower()
    target_asset = (
        "deno-aarch64-pc-windows-msvc.zip"
        if machine in ("arm64", "aarch64")
        else "deno-x86_64-pc-windows-msvc.zip"
    )
    asset_url = None
    for asset in rel.get("assets", []):
        if str(asset.get("name", "")).lower() == target_asset:
            asset_url = asset.get("browser_download_url")
            break

    if not asset_url:
        return UpdateResult(
            component="deno",
            success=False,
            message=f"Could not find {target_asset} in the latest Deno release.",
            old_version=old_ver,
            new_version=old_ver,
            release_url=rel.get("html_url", ""),
        )

    bin_dir = get_managed_bin_dir(create=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="pikaraoke_deno_", dir=str(bin_dir)))
    zip_path = tmp_dir / "deno.zip"
    try:
        logging.info("Downloading Deno from %s", asset_url)
        _download_file(asset_url, zip_path)

        deno_tmp = tmp_dir / "deno.exe"
        found = False
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.namelist():
                if os.path.basename(member).lower() == "deno.exe":
                    with zf.open(member) as src_fh, open(deno_tmp, "wb") as dst_fh:
                        shutil.copyfileobj(src_fh, dst_fh)
                    found = True
                    break

        if not found:
            return UpdateResult(
                component="deno",
                success=False,
                message="Downloaded Deno archive did not contain deno.exe.",
                old_version=old_ver,
                new_version=old_ver,
            )

        _safe_replace_binary(deno_tmp, bin_dir / "deno.exe")
        configure_runtime_path()
        new_ver = get_deno_version()
        return UpdateResult(
            component="deno",
            success=True,
            message=f"Deno updated to {new_ver}.",
            old_version=old_ver,
            new_version=new_ver,
        )
    except Exception as exc:
        logging.error("Deno update failed: %s", exc)
        return UpdateResult(
            component="deno",
            success=False,
            message=f"Deno update failed: {exc}",
            old_version=old_ver,
            new_version=get_deno_version(),
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def update_pikaraoke_component(k: Karaoke | None = None) -> UpdateResult:
    """Check configured manifest URL or GitHub for a newer app release and update."""
    prefs = k.preferences if k is not None else None
    info = check_app_update(timeout=12.0, preferences=prefs)
    if not info.latest_version:
        return UpdateResult(
            component="pikaraoke",
            success=False,
            message=f"Não foi possível verificar atualizações do {APP_NAME}.",
            old_version=VERSION,
            new_version=VERSION,
            release_url=info.release_url,
        )

    latest = info.latest_version
    release_url = info.release_url
    if not info.update_available:
        return UpdateResult(
            component="pikaraoke",
            success=True,
            message=f"{APP_NAME} já está atualizado ({VERSION}).",
            old_version=VERSION,
            new_version=VERSION,
            release_url=release_url,
        )

    # Frozen Windows build: download & launch setup .exe if available
    if is_frozen() and is_windows():
        if not info.download_url:
            return UpdateResult(
                component="pikaraoke",
                success=True,
                message=(
                    f"{APP_NAME} {latest} está disponível! Baixe o novo instalador na página de releases."
                ),
                old_version=VERSION,
                new_version=latest,
                release_url=release_url,
            )

        ok, msg = download_and_launch_installer(info.download_url, latest)
        return UpdateResult(
            component="pikaraoke",
            success=ok,
            message=msg,
            old_version=VERSION,
            new_version=latest if ok else VERSION,
            restart_required=ok,
            release_url=release_url,
        )

    # Non-frozen install: try uv tool upgrade, else pip
    try:
        if shutil.which("uv"):
            uv_list = subprocess.check_output(
                ["uv", "tool", "list"], text=True, stderr=subprocess.STDOUT
            )
            if "pikaraoke" in uv_list.lower():
                subprocess.check_output(
                    ["uv", "tool", "upgrade", "pikaraoke"], stderr=subprocess.STDOUT
                )
                return UpdateResult(
                    component="pikaraoke",
                    success=True,
                    message=f"PiKaraoke upgraded to {latest} via uv. Restart PiKaraoke to apply.",
                    old_version=VERSION,
                    new_version=latest,
                    restart_required=True,
                    release_url=release_url,
                )
        subprocess.check_output(
            [sys.executable, "-m", "pip", "install", "--upgrade", "pikaraoke"],
            stderr=subprocess.STDOUT,
        )
        return UpdateResult(
            component="pikaraoke",
            success=True,
            message=f"PiKaraoke upgraded to {latest} via pip. Restart PiKaraoke to apply.",
            old_version=VERSION,
            new_version=latest,
            restart_required=True,
            release_url=release_url,
        )
    except Exception as exc:
        logging.warning("Automatic PiKaraoke upgrade failed: %s", exc)
        return UpdateResult(
            component="pikaraoke",
            success=False,
            message=f"PiKaraoke {latest} is available, but automatic upgrade failed: {exc}",
            old_version=VERSION,
            new_version=VERSION,
            release_url=release_url,
        )


def update_component(component: str, k: Karaoke | None = None) -> UpdateResult:
    """Dispatch update for a single component by name."""
    if component == "yt-dlp":
        return update_ytdlp_component(k)
    if component == "ffmpeg":
        return update_ffmpeg_component(k)
    if component == "deno":
        return update_deno_component(k)
    if component == "pikaraoke":
        return update_pikaraoke_component(k)
    raise ValueError(f"Unknown component: {component}")


class ComponentUpdateManager:
    """Thread-safe coordinator for background component update jobs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running = False
        self._current_component: str | None = None
        self._results: list[dict[str, Any]] = []
        self._last_updated_at: float | None = None

    def get_job_state(self) -> dict[str, Any]:
        with self._lock:
            return {
                "running": self._running,
                "current_component": self._current_component,
                "results": list(self._results),
                "last_updated_at": self._last_updated_at,
            }

    def start_update(self, target: str, k: Karaoke | None = None) -> bool:
        """Start updating ``target`` ('all' or a single component) in a background thread.

        Returns False if another update job is already running.
        """
        targets = list(COMPONENTS) if target == "all" else [target]
        for t in targets:
            if t not in COMPONENTS:
                raise ValueError(f"Unknown component: {t}")

        with self._lock:
            if self._running:
                return False
            self._running = True
            self._current_component = targets[0]
            self._results = []

        def _worker() -> None:
            results: list[dict[str, Any]] = []
            try:
                for comp in targets:
                    with self._lock:
                        self._current_component = comp
                    res = update_component(comp, k=k)
                    results.append(asdict(res))
                    with self._lock:
                        self._results = list(results)
                    if k is not None:
                        color = "success" if res.success else "danger"
                        k.send_notification(res.message, color)
            finally:
                with self._lock:
                    self._running = False
                    self._current_component = None
                    self._last_updated_at = time.time()

        threading.Thread(target=_worker, daemon=True).start()
        return True


component_update_manager = ComponentUpdateManager()


def update_components_cli(argv: list[str]) -> int:
    """CLI entry point for ``pikaraoke update-components [all|yt-dlp|ffmpeg|deno|pikaraoke]``."""
    configure_runtime_path()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    target = argv[0].lower() if argv else "all"
    if target in ("-h", "--help"):
        print("Usage: pikaraoke update-components [all|yt-dlp|ffmpeg|deno|pikaraoke]")
        return 0
    if target != "all" and target not in COMPONENTS:
        print(f"Unknown component '{target}'. Valid choices: all, {', '.join(COMPONENTS)}")
        return 2

    targets = list(COMPONENTS) if target == "all" else [target]
    all_ok = True
    print("=== PiKaraoke Component Updater ===")
    for comp in targets:
        print(f"\n-> Updating {comp}...")
        res = update_component(comp)
        status_label = "OK" if res.success else "FAILED"
        print(f"   [{status_label}] {res.message}")
        if res.release_url and not res.success:
            print(f"   Release URL: {res.release_url}")
        if not res.success:
            all_ok = False

    print("\nDone.")
    return 0 if all_ok else 1
