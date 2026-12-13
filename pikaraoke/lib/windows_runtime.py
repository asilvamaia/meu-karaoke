"""Windows & frozen-executable (PyInstaller) runtime path utilities.

When PiKaraoke is packaged as a standalone Windows executable, bundled tools
(ffmpeg, ffprobe, deno, yt-dlp) live alongside the executable in ``<app>/bin``,
while user-updated tools live in ``%APPDATA%/pikaraoke/bin`` (writable without
administrator privileges).

Prepending the managed bin directory first and the bundled bin directory second
to ``PATH`` ensures that:
- Fresh offline installs immediately find bundled ``ffmpeg``, ``ffprobe``,
  ``deno``, and ``yt-dlp``.
- In-app component updates written to the managed bin directory automatically
  take precedence over bundled or system binaries without requiring UAC.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from pikaraoke.lib.get_platform import get_data_directory


def is_frozen() -> bool:
    """Return True when running inside a PyInstaller frozen bundle."""
    return bool(getattr(sys, "frozen", False))


def is_msix_package() -> bool:
    """Return True when running inside a Windows MSIX / Microsoft Store package."""
    if sys.platform != "win32":
        return False
    if "windowsapps" in str(sys.executable).lower():
        return True
    try:
        import ctypes

        length = ctypes.c_uint32(0)
        rc = ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(length), None)
        # 122 = ERROR_INSUFFICIENT_BUFFER (packaged app); 15700 = APPMODEL_ERROR_NO_PACKAGE
        return rc in (0, 122)
    except Exception:
        return False


def get_app_dir() -> Path:
    """Return the application directory (exe dir when frozen, package root otherwise)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_bundled_bin_dir() -> Path:
    """Return the directory where installer-bundled binaries reside."""
    return get_app_dir() / "bin"


def get_managed_bin_dir(create: bool = True) -> Path:
    """Return the writable per-user directory for updated component binaries."""
    bin_dir = Path(get_data_directory()) / "bin"
    if create:
        bin_dir.mkdir(parents=True, exist_ok=True)
    return bin_dir


def configure_runtime_path() -> list[str]:
    """Prepend managed and bundled binary directories to ``os.environ['PATH']``.

    Priority order (highest first):
    1. Managed user bin dir (``<data_dir>/bin``) — user-updated binaries
    2. Data dir (``<data_dir>``) — legacy/standalone ``yt-dlp`` binary location
    3. Bundled bin dir (``<app_dir>/bin``) — binaries shipped with the installer
    4. Existing ``PATH`` entries

    Returns:
        List of directories that were prepended.
    """
    candidates = [
        get_managed_bin_dir(create=False),
        Path(get_data_directory()),
        get_bundled_bin_dir(),
    ]

    existing_raw = os.environ.get("PATH", "")
    existing_parts = [p for p in existing_raw.split(os.pathsep) if p]
    existing_norm = {os.path.normcase(os.path.normpath(p)) for p in existing_parts}

    to_prepend: list[str] = []
    for candidate in candidates:
        if not candidate.is_dir():
            continue
        str_path = str(candidate)
        norm_path = os.path.normcase(os.path.normpath(str_path))
        if norm_path not in existing_norm:
            to_prepend.append(str_path)
            existing_norm.add(norm_path)

    if to_prepend:
        os.environ["PATH"] = os.pathsep.join(to_prepend + existing_parts)

    return to_prepend


_GUI_EXECUTABLES = (
    "chrome.exe",
    "msedge.exe",
    "firefox.exe",
    "brave.exe",
    "opera.exe",
    "setup.exe",
    "explorer.exe",
)


def _extract_executable_name(args: object, executable: object = None) -> str:
    """Return a lowercased string representation of the target executable."""
    target = executable
    if target is None:
        if isinstance(args, (list, tuple)) and args:
            target = args[0]
        else:
            target = args
    if isinstance(target, bytes):
        return target.decode("utf-8", errors="ignore").lower()
    return str(target or "").lower()


def _patch_popen_class(popen_cls: type) -> None:
    """Patch a Popen class (stdlib or gevent) to suppress console windows on Windows."""
    import subprocess

    orig_init = popen_cls.__init__
    if getattr(orig_init, "_meukaraoke_no_console", False):
        return

    create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    startf_useshowwindow = getattr(subprocess, "STARTF_USESHOWWINDOW", 0x00000001)
    sw_hide = getattr(subprocess, "SW_HIDE", 0)
    startupinfo_cls = getattr(subprocess, "STARTUPINFO", None)

    def _patched_popen_init(self, args, *pargs, **kwargs):
        exe = _extract_executable_name(args, kwargs.get("executable"))
        if not any(gui in exe for gui in _GUI_EXECUTABLES):
            kwargs["creationflags"] = int(kwargs.get("creationflags", 0) or 0) | create_no_window
            if (
                startupinfo_cls is not None
                and kwargs.get("startupinfo") is None
                and "powershell" not in exe
            ):
                si = startupinfo_cls()
                si.dwFlags |= startf_useshowwindow
                si.wShowWindow = sw_hide
                kwargs["startupinfo"] = si
        return orig_init(self, args, *pargs, **kwargs)

    _patched_popen_init._meukaraoke_no_console = True  # type: ignore[attr-defined]
    popen_cls.__init__ = _patched_popen_init  # type: ignore[method-assign]


def install_no_console_subprocess_patch() -> None:
    """Ensure child console processes (ffmpeg, yt-dlp, deno, powershell, etc.)
    do not flash visible CMD windows on Windows.

    Must be called AFTER ``gevent.monkey.patch_all()`` because gevent replaces
    ``subprocess.Popen`` with ``gevent.subprocess.Popen``. Safe to call multiple times.
    """
    if sys.platform != "win32":
        return

    import subprocess

    _patch_popen_class(subprocess.Popen)

    gevent_subprocess = sys.modules.get("gevent.subprocess")
    if gevent_subprocess is not None and hasattr(gevent_subprocess, "Popen"):
        _patch_popen_class(gevent_subprocess.Popen)
