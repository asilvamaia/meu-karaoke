"""Choosing which background video the splash screen plays."""

import os
import random

# The set every target browser plays. .mov is h264 in a QuickTime container
# often enough to be tempting and fails often enough outside Safari to become a
# support question; .mkv and .avi are not browser formats.
VIDEO_EXTENSIONS = (".mp4", ".m4v", ".webm")

# Built-in animated stage backgrounds shipped in pikaraoke/static/video/
BUILTIN_BG_VIDEOS: list[tuple[str, str]] = [
    ("palco_microfone_4k.mp4", "Palco Microfone (Padrão)"),
    ("night_sea.mp4", "Mar Noturno"),
    ("the_drive_by_visualdon.mp4", "Estrada Neon (Synthwave)"),
    ("aurora_palco.mp4", "Aurora de Palco"),
    ("confete_festa.mp4", "Festa & Luzes Bokeh"),
    ("onda_musical.mp4", "Ondas Musicais Neon"),
    ("estrelas_galaxia.mp4", "Céu Estrelado (Galáxia)"),
]

BUILTIN_BG_VIDEO_NAMES: set[str] = {name for name, _ in BUILTIN_BG_VIDEOS}


def builtin_video_options(video_dir: str) -> list[dict[str, str]]:
    """Return available built-in background video choices for Settings."""
    options: list[dict[str, str]] = []
    if video_dir and os.path.isdir(video_dir):
        for filename, label in BUILTIN_BG_VIDEOS:
            if os.path.isfile(os.path.join(video_dir, filename)):
                options.append({"value": filename, "label": label})
    if len(options) > 1:
        options.append({"value": "random", "label": "Aleatório (troca a cada intervalo)"})
    return options


def video_choices(path: str | None, limit: int = 50) -> list[str]:
    """The videos at `path` the splash screen picks one of each time it idles.

    Resolved as the page renders, never per request: the route answers range
    requests, so choosing per request would serve one video's bytes against
    another video's length. Shuffled before the limit is applied so a folder
    larger than it does not always offer the same videos.
    """
    if path is None or not os.path.exists(path):
        return []
    names = [os.path.basename(path)] if os.path.isfile(path) else os.listdir(path)
    videos = [name for name in names if name.lower().endswith(VIDEO_EXTENSIONS)]
    random.shuffle(videos)
    return videos[:limit]
