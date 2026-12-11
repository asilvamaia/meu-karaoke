"""Frozen-executable entry point for PyInstaller Windows builds."""

import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from pikaraoke.cli import main

    sys.exit(main())
