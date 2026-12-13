"""Frozen-executable entry point for PyInstaller Windows builds."""

import multiprocessing
import os
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    # In PyInstaller console=False builds, sys.stdout/sys.stderr are None;
    # redirect to os.devnull so print() or libraries writing to stdout never crash.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    from pikaraoke.lib.windows_runtime import install_no_console_subprocess_patch

    install_no_console_subprocess_patch()

    from pikaraoke.cli import main

    sys.exit(main())
