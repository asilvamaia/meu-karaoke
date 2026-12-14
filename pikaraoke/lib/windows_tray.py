"""Windows System Tray icon for Meu Karaokê.

Runs unobtrusively near the Windows clock so the user does not need a black
console window open while hosting a karaoke session.
"""

from __future__ import annotations

import logging
import os
import subprocess
import threading
import webbrowser
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from pikaraoke import VERSION
from pikaraoke.lib.branding import APP_NAME
from pikaraoke.lib.get_platform import is_windows

if TYPE_CHECKING:
    from pikaraoke.karaoke import Karaoke


def _copy_to_clipboard(text: str) -> None:
    """Copy plain text to the Windows clipboard via clip.exe."""
    try:
        subprocess.run(
            ["clip"],
            input=text.encode("utf-16le"),
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except Exception as exc:
        logging.debug("Clipboard copy failed: %s", exc)


def _load_tray_image():
    """Load the Meu Karaokê icon as a PIL Image for pystray."""
    from PIL import Image  # pylint: disable=import-error

    base = Path(__file__).resolve().parent.parent
    for rel in ("static/images/microphone.png", "static/icons/logo.ico"):
        candidate = base / rel
        if candidate.is_file():
            return Image.open(candidate).convert("RGBA")
    return Image.new("RGBA", (64, 64), (45, 212, 191, 255))


class WindowsTray:
    """Manages the Windows notification-area icon and quick actions menu."""

    def __init__(
        self,
        karaoke: Karaoke,
        on_open_splash: Callable[[], None],
        on_quit: Callable[[], None],
    ) -> None:
        self._k = karaoke
        self._on_open_splash = on_open_splash
        self._on_quit = on_quit
        self._icon = None
        self._thread: threading.Thread | None = None

    def start(self) -> bool:
        """Start the tray icon in a background daemon thread."""
        if not is_windows():
            return False
        try:
            import pystray
        except ImportError:
            logging.debug("pystray not installed; skipping system tray icon.")
            return False

        try:
            image = _load_tray_image()
            menu = pystray.Menu(
                pystray.MenuItem(f"{APP_NAME} v{VERSION}", None, enabled=False),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Abrir Tela da TV (Splash)", self._handle_open_splash),
                pystray.MenuItem("Abrir Interface Web", self._handle_open_web),
                pystray.MenuItem(f"Copiar endereço ({self._k.url})", self._handle_copy_url),
                pystray.MenuItem("Abrir Pasta de Músicas", self._handle_open_songs),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Verificar Atualizações", self._handle_check_updates),
                pystray.MenuItem(f"Sair do {APP_NAME}", self._handle_quit),
            )
            self._icon = pystray.Icon(
                "meukaraoke",
                image,
                f"{APP_NAME} ({self._k.url})",
                menu,
            )
            # CRITICAL: Use an unpatched native OS thread, NOT a gevent greenlet!
            # pystray's Win32 GetMessageW loop blocks in C and would freeze gevent's
            # WSGIServer if run inside a monkey-patched threading.Thread.
            try:
                from gevent.monkey import get_original

                RealThread = get_original("threading", "Thread")
            except Exception:
                RealThread = threading.Thread
            self._thread = RealThread(target=self._icon.run, name="WindowsTray", daemon=True)
            self._thread.start()
            return True
        except Exception as exc:
            logging.warning("Could not start Windows tray icon: %s", exc)
            return False

    def stop(self) -> None:
        """Remove the tray icon cleanly on shutdown."""
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass
            self._icon = None

    def _handle_open_splash(self, icon=None, item=None) -> None:
        threading.Thread(target=self._on_open_splash, daemon=True).start()

    def _handle_open_web(self, icon=None, item=None) -> None:
        webbrowser.open(f"http://127.0.0.1:{self._k.port}/")

    def _handle_copy_url(self, icon=None, item=None) -> None:
        _copy_to_clipboard(self._k.url)

    def _handle_open_songs(self, icon=None, item=None) -> None:
        try:
            if os.path.isdir(self._k.download_path):
                os.startfile(self._k.download_path)  # pylint: disable=no-member
        except Exception as exc:
            logging.warning("Could not open songs folder: %s", exc)

    def _handle_check_updates(self, icon=None, item=None) -> None:
        def _check() -> None:
            from pikaraoke.lib.component_updater import (
                check_app_update,
                prompt_windows_startup_update,
            )

            info = check_app_update(timeout=5.0, preferences=self._k.preferences)
            if info.update_available:
                if prompt_windows_startup_update(self._k.preferences):
                    self._handle_quit()
            else:
                try:
                    import ctypes

                    ctypes.windll.user32.MessageBoxW(
                        0,
                        f"O {APP_NAME} já está na versão mais recente ({VERSION}).",
                        f"{APP_NAME} — Atualizações",
                        0x00 | 0x40 | 0x40000,
                    )
                except Exception:
                    pass

        threading.Thread(target=_check, daemon=True).start()

    def _handle_quit(self, icon=None, item=None) -> None:
        self.stop()
        threading.Thread(target=self._on_quit, daemon=True).start()
