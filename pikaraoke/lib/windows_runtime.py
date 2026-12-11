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
