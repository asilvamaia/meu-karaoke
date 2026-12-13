# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for building standalone Linux and macOS Meu Karaokê bundles."""

import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

SPEC_DIR = Path(SPECPATH).resolve()
REPO_ROOT = SPEC_DIR.parent.parent
PKG_DIR = REPO_ROOT / "pikaraoke"
IS_MAC = sys.platform == "darwin"

# Read version for macOS Info.plist
version_text = (PKG_DIR / "version.py").read_text(encoding="utf-8")
APP_VERSION = "1.0"
for line in version_text.splitlines():
    if line.strip().startswith("__version__"):
        APP_VERSION = line.split("=", 1)[1].strip().strip('"').strip("'")
        break

datas = [
    (str(PKG_DIR / "templates"), "pikaraoke/templates"),
    (str(PKG_DIR / "static"), "pikaraoke/static"),
    (str(PKG_DIR / "translations"), "pikaraoke/translations"),
]
binaries = []
hiddenimports = [
    "gevent",
    "gevent.builtins",
    "gevent.pywsgi",
    "gevent.ssl",
    "gevent.threading",
    "gevent._socket3",
    "gevent.resolver.thread",
    "greenlet",
    "zope.event",
    "zope.interface",
    "engineio.async_drivers.gevent",
    "flask_socketio",
    "socketio",
    "engineio",
    "simple_websocket",
    "wsproto",
    "flask_babel",
    "babel.numbers",
    "babel.dates",
    "pytz",
    "flask_smorest",
    "flask_paginate",
    "marshmallow",
    "apispec",
    "webargs",
    "qrcode",
    "png",
    "ffmpeg",
    "psutil",
    "requests",
    "sounddevice",
    "PIL",
    "PIL.Image",
]

hiddenimports += collect_submodules("pikaraoke")

for pkg in ("babel", "flask_smorest"):
    datas += collect_data_files(pkg)

for pkg in ("_sounddevice_data", "gevent"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

a = Analysis(
    [str(SPEC_DIR / "entry_point.py")],
    pathex=[str(REPO_ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "scipy", "torch", "PySide6", "PyQt5", "PyQt6"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MeuKaraoke",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=not IS_MAC,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    icon=str(PKG_DIR / "static" / "icons" / "logo.icns") if IS_MAC else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="MeuKaraoke",
)

if IS_MAC:
    app = BUNDLE(
        coll,
        name="MeuKaraoke.app",
        icon=str(PKG_DIR / "static" / "icons" / "logo.icns"),
        bundle_identifier="br.app.meukaraoke",
        info_plist={
            "CFBundleName": "Meu Karaokê",
            "CFBundleDisplayName": "Meu Karaokê",
            "CFBundleShortVersionString": APP_VERSION,
            "CFBundleVersion": APP_VERSION,
            "NSHighResolutionCapable": True,
            "LSUIElement": False,
        },
    )
