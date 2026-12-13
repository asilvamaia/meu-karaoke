"""Frozen-executable entry point for PyInstaller Windows builds."""

import multiprocessing
import os
import subprocess
import sys


def _hide_child_console_windows() -> None:
    """Prevent console-subsystem child processes (ffmpeg, yt-dlp, deno, powershell)
    from flashing black CMD windows when MeuKaraoke runs in GUI (console=False) mode.
    """
    if sys.platform != "win32":
        return
    create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    orig_popen_init = subprocess.Popen.__init__

    def _patched_popen_init(self, args, *pargs, **kwargs):
        if "creationflags" not in kwargs or kwargs["creationflags"] == 0:
            exe = ""
            if isinstance(args, (list, tuple)) and args:
                exe = str(args[0]).lower()
            elif isinstance(args, str):
                exe = args.lower()
            # Keep normal flags for GUI browsers and installers
            if not any(gui in exe for gui in ("chrome.exe", "msedge.exe", "setup.exe")):
                kwargs["creationflags"] = create_no_window
        return orig_popen_init(self, args, *pargs, **kwargs)

    subprocess.Popen.__init__ = _patched_popen_init


if __name__ == "__main__":
    multiprocessing.freeze_support()
    # In PyInstaller console=False builds, sys.stdout/sys.stderr are None;
    # redirect to os.devnull so print() or libraries writing to stdout never crash.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    _hide_child_console_windows()

    from pikaraoke.cli import main

    sys.exit(main())
