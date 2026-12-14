"""The YouTube search page. What it calls lives in `search_api`."""

from __future__ import annotations

import threading
import time
from typing import Any

import flask_babel
from flask import render_template, request
from flask_smorest import Blueprint

from pikaraoke.lib.auth import public
from pikaraoke.lib.current_app import get_karaoke_instance, get_site_name
from pikaraoke.lib.youtube_dl import SearchResult, get_search_results

_ = flask_babel.gettext

search_bp = Blueprint("search", __name__)

_SEARCH_CACHE_TTL = 600.0
_SEARCH_CACHE_MAX_ENTRIES = 32
_MAX_TOTAL_RESULTS = 100
_search_cache_lock = threading.Lock()
_search_cache: dict[str, dict[str, Any]] = {}


def _get_paginated_results(
    effective_query: str,
    page: int,
    per_page: int,
    explicit_page: bool,
) -> tuple[list[SearchResult], bool]:
    """Fetch and deduplicate YouTube search results across pages.

    A fresh search (no explicit ``page`` param) resets the cache entry for this
    query. Navigating to Page 2, 3, ... fetches a larger batch only as needed
    and appends strictly unseen ``video_id`` values so no video repeats across
    pages.
    """
    now = time.time()
    start_idx = (page - 1) * per_page
    end_idx = page * per_page
    needed = min(_MAX_TOTAL_RESULTS, end_idx + 1)

    with _search_cache_lock:
        entry = _search_cache.get(effective_query)
        expired = entry is None or (now - float(entry["ts"])) > _SEARCH_CACHE_TTL
        if not explicit_page or expired:
            entry = {"ts": now, "results": [], "exhausted": False}
            _search_cache[effective_query] = entry
            if len(_search_cache) > _SEARCH_CACHE_MAX_ENTRIES:
                oldest_key = min(_search_cache, key=lambda key: _search_cache[key]["ts"])
                _search_cache.pop(oldest_key, None)
        cached_results: list[SearchResult] = list(entry["results"])
        exhausted: bool = bool(entry["exhausted"])

    if len(cached_results) < needed and not exhausted:
        # Ask yt-dlp for slightly more than needed when paginating so shifting
        # YouTube rankings still yield enough unique videos for the next page.
        fetch_count = needed if page == 1 else min(_MAX_TOTAL_RESULTS, needed + per_page)
        fetched = get_search_results(effective_query, num_results=fetch_count)
        seen_ids = {r.video_id for r in cached_results}
        added = 0
        for item in fetched:
            if item.video_id not in seen_ids:
                cached_results.append(item)
                seen_ids.add(item.video_id)
                added += 1
        if (
            len(fetched) < fetch_count
            or (page > 1 and added == 0)
            or fetch_count >= _MAX_TOTAL_RESULTS
        ):
            exhausted = True

        with _search_cache_lock:
            _search_cache[effective_query] = {
                "ts": now,
                "results": cached_results,
                "exhausted": exhausted,
            }

    page_results = cached_results[start_idx:end_idx]
    has_next = (len(cached_results) > end_idx) or (
        not exhausted and len(page_results) == per_page and end_idx < _MAX_TOTAL_RESULTS
    )
    return page_results, has_next


@search_bp.route("/search", methods=["GET"])
@public
def search():
    """YouTube search page."""
    k = get_karaoke_instance()
    site_name = get_site_name()
    search_string = request.args.get("search_string")
    non_karaoke = request.args.get("non_karaoke") == "true"
    raw_page = request.args.get("page")
    explicit_page = raw_page is not None
    try:
        page = max(1, int(raw_page)) if raw_page else 1
    except (TypeError, ValueError):
        page = 1

    raw_per_page = k.preferences.get_or_default("youtube_search_results")
    if isinstance(raw_per_page, (int, str)) and not isinstance(raw_per_page, bool):
        try:
            per_page = max(1, min(50, int(raw_per_page)))
        except ValueError:
            per_page = 10
    else:
        per_page = 10

    has_next = False
    if search_string:
        effective_query = search_string if non_karaoke else f'{search_string} "karaoke"'
        search_results, has_next = _get_paginated_results(
            effective_query, page=page, per_page=per_page, explicit_page=explicit_page
        )
    else:
        search_string = None
        search_results = None
    # A result already on this machine gets a queue action instead of a pointless
    # second download. One indexed query for the page, not one per result.
    library_matches = (
        k.db.get_paths_by_youtube_ids([r.video_id for r in search_results])
        if search_results
        else {}
    )
    # Also surface similar songs already downloaded in the local library so users
    # can queue an existing file immediately instead of downloading a duplicate.
    local_similar: list[dict[str, str]] = []
    if search_string:
        terms = [t for t in search_string.lower().split() if len(t) >= 2]
        if terms:
            matched_paths = set(library_matches.values())
            for song_path in k.song_manager.songs:
                if song_path in matched_paths:
                    continue
                display = k.song_manager.display_name_from_path(song_path)
                lower_display = display.lower()
                if all(t in lower_display for t in terms):
                    local_similar.append({"path": song_path, "title": display})
                    if len(local_similar) >= 4:
                        break
    return render_template(
        "search.html",
        site_title=site_name,
        # MSG: Title of the page used to get new songs into the library.
        title=_("Add New"),
        search_results=search_results,
        search_string=search_string,
        library_matches=library_matches,
        local_similar=local_similar,
        page=page,
        has_prev=page > 1,
        has_next=has_next,
        non_karaoke=non_karaoke,
    )
