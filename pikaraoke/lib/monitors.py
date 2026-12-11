"""Multi-monitor detection for positioning the TV splash screen accurately."""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from typing import Any

from pikaraoke.lib.get_platform import is_windows


@dataclass
class MonitorInfo:
    """Geometry and identity of one connected display."""

    index: int  # 1-based user-facing index
    label: str
    x: int
    y: int
    width: int
    height: int
    is_primary: bool


def list_monitors() -> list[dict[str, Any]]:
    """Return connected displays as dicts. Uses Win32 EnumDisplayMonitors on Windows."""
    if not is_windows():
        return [
            asdict(
                MonitorInfo(
                    index=1,
                    label="Monitor 1 (Principal)",
                    x=0,
                    y=0,
                    width=1920,
                    height=1080,
                    is_primary=True,
                )
            )
        ]

    try:
        import ctypes
        from ctypes import wintypes

        class RECT(ctypes.Structure):
            _fields_ = [
                ("left", wintypes.LONG),
                ("top", wintypes.LONG),
                ("right", wintypes.LONG),
                ("bottom", wintypes.LONG),
            ]

        class MONITORINFOEXW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("rcMonitor", RECT),
                ("rcWork", RECT),
                ("dwFlags", wintypes.DWORD),
                ("szDevice", wintypes.WCHAR * 32),
            ]

        MONITORINFOF_PRIMARY = 0x00000001
        raw_monitors: list[tuple[bool, int, int, int, int]] = []

        MonitorEnumProc = ctypes.WINFUNCTYPE(
            wintypes.BOOL,
            wintypes.HMONITOR,
            wintypes.HDC,
            ctypes.POINTER(RECT),
            wintypes.LPARAM,
        )

        def _callback(hmonitor, hdc, lprect, lparam):
            info = MONITORINFOEXW()
            info.cbSize = ctypes.sizeof(MONITORINFOEXW)
            if ctypes.windll.user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
                r = info.rcMonitor
                is_prim = bool(info.dwFlags & MONITORINFOF_PRIMARY)
                raw_monitors.append((is_prim, r.left, r.top, r.right - r.left, r.bottom - r.top))
            return True

        ctypes.windll.user32.EnumDisplayMonitors(0, 0, MonitorEnumProc(_callback), 0)

        # Put primary monitor first, then secondary monitors left-to-right
        raw_monitors.sort(key=lambda m: (not m[0], m[1], m[2]))

        result: list[dict[str, Any]] = []
        for idx, (is_prim, x, y, w, h) in enumerate(raw_monitors, start=1):
            role = "Principal" if is_prim else "TV / Secundário"
            label = f"Monitor {idx} ({role}) — {w}×{h}"
            result.append(
                asdict(
                    MonitorInfo(
                        index=idx,
                        label=label,
                        x=x,
                        y=y,
                        width=w,
                        height=h,
                        is_primary=is_prim,
                    )
                )
            )
        if result:
            return result
    except Exception as exc:
        logging.warning("Monitor enumeration failed: %s", exc)

    return [
        asdict(
            MonitorInfo(
                index=1,
                label="Monitor 1 (Principal)",
                x=0,
                y=0,
                width=1920,
                height=1080,
                is_primary=True,
            )
        )
    ]


def get_monitor_position(monitor_index: int = 0, external_monitor: bool = False) -> tuple[int, int]:
    """Resolve the (x, y) origin for the chosen 1-based monitor index.

    ``monitor_index == 0`` means automatic: primary monitor unless
    ``external_monitor`` is True (in which case the first secondary monitor is
    used, falling back to ``(2000, 0)`` if only one display is reported).
    """
    monitors = list_monitors()
    if monitor_index > 0:
        for m in monitors:
            if m["index"] == monitor_index:
                return int(m["x"]), int(m["y"])
    if external_monitor:
        for m in monitors:
            if not m["is_primary"]:
                return int(m["x"]), int(m["y"])
        return 2000, 0
    return 0, 0
