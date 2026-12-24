"""API for previewing and downloading YouTube results."""

import flask_babel
from flask import jsonify, request
from flask_smorest import Blueprint
from marshmallow import Schema, ValidationError, fields, validate, validates_schema

from pikaraoke.lib.auth import public
from pikaraoke.lib.current_app import get_karaoke_instance, is_admin
from pikaraoke.lib.singer_manager import SINGER_NAME_MAX_LENGTH
from pikaraoke.lib.youtube_dl import (
    canonical_youtube_url,
    get_playlist_entries,
    get_stream_url,
    is_youtube_playlist_url,
)

_ = flask_babel.gettext

search_api_bp = Blueprint("search_api", __name__)


def _validate_youtube_target(value: str, field_name: str) -> str:
    canonical = canonical_youtube_url(value)
    if canonical is None:
        # MSG: Error when a download or preview URL is not a valid YouTube video URL or ID
        raise ValidationError(_("Invalid YouTube URL"), field_name)
    return canonical


class PreviewQuery(Schema):
    url = fields.String(required=True, metadata={"description": "YouTube video URL to preview"})

    @validates_schema
    def check_url(self, data, **kwargs):
        data["url"] = _validate_youtube_target(data["url"], "url")


class DownloadBody(Schema):
    song_url = fields.String(required=True, metadata={"description": "YouTube URL to download"})
    song_added_by = fields.String(
        required=True,
        validate=validate.Length(max=SINGER_NAME_MAX_LENGTH),
        metadata={"description": "Name of the user requesting the download"},
    )
    song_title = fields.String(
        required=True, metadata={"description": "Display title for the song"}
    )
    queue = fields.Boolean(
        load_default=False, metadata={"description": "Whether to queue the song after download"}
    )

    @validates_schema
    def check_fields(self, data, **kwargs):
        name = data["song_added_by"]
        # Whitespace-only is blank: it would be truthy everywhere the name is read.
        if not name.strip():
            # MSG: Error when a download is requested without a name
            raise ValidationError(_("A name is required"), "song_added_by")
        if "<" in name or ">" in name:
            # MSG: Error when a singer name contains disallowed HTML angle brackets
            raise ValidationError(_("Invalid singer name"), "song_added_by")
        data["song_url"] = _validate_youtube_target(data["song_url"], "song_url")


@search_api_bp.route("/api/preview")
@public
@search_api_bp.arguments(PreviewQuery, location="query")
def preview(query):
    """Get a direct stream URL for previewing a YouTube video."""
    stream_url = get_stream_url(query["url"])
    if stream_url is None:
        return jsonify({"error": "Could not fetch stream URL"}), 500
    return jsonify({"stream_url": stream_url})


@search_api_bp.route("/api/download", methods=["POST"])
@public
@search_api_bp.arguments(DownloadBody, location="json")
def download(form):
    """Download a video from YouTube."""
    k = get_karaoke_instance()
    song = form["song_url"]
    user = form["song_added_by"]
    title = form["song_title"]
    queue = form.get("queue", False)

    if k.singer_manager.is_banned(user) is True:
        return jsonify({"error": "Você foi suspenso desta festa pelo Anfitrião."}), 403
    if queue and k.queue_locked is True and not is_admin():
        return jsonify({"error": "A fila está fechada no momento (últimas músicas)."}), 403

    # Queue the download (processed serially by the download worker)
    k.download_manager.queue_download(song, queue, user, title)

    return jsonify({"status": "ok"})


@search_api_bp.route("/api/playlist/inspect", methods=["POST"])
def inspect_playlist():
    """Inspect a YouTube playlist URL and mark tracks already in the local library."""
    payload = request.get_json(silent=True) or {}
    raw_url = str(payload.get("url") or "").strip()
    if not is_youtube_playlist_url(raw_url):
        return (
            jsonify({"error": "Informe um link válido de playlist do YouTube (com ?list=...)."}),
            400,
        )

    k = get_karaoke_instance()
    try:
        result = get_playlist_entries(raw_url, max_items=100)
    except Exception as exc:
        return jsonify({"error": f"Não foi possível ler a playlist: {exc}"}), 500

    entries = result["entries"]
    video_ids = [e["video_id"] for e in entries]
    existing = k.db.get_paths_by_youtube_ids(video_ids) if video_ids else {}
    already_count = 0
    for entry in entries:
        is_local = entry["video_id"] in existing
        entry["already_downloaded"] = is_local
        if is_local:
            already_count += 1

    return jsonify(
        {
            "title": result["title"],
            "total": len(entries),
            "already_downloaded": already_count,
            "entries": entries,
        }
    )


@search_api_bp.route("/api/playlist/download", methods=["POST"])
def download_playlist():
    """Queue multiple selected videos from a YouTube playlist for background download."""
    payload = request.get_json(silent=True) or {}
    items = payload.get("items") or []
    user = str(payload.get("user") or "Playlist").strip()[:SINGER_NAME_MAX_LENGTH] or "Playlist"
    if not isinstance(items, list) or not items:
        return jsonify({"error": "Nenhuma música selecionada."}), 400

    k = get_karaoke_instance()
    queued = 0
    skipped = 0
    for item in items[:100]:
        if not isinstance(item, dict):
            skipped += 1
            continue
        raw_url = str(item.get("url") or "").strip()
        canonical = canonical_youtube_url(raw_url)
        title = str(item.get("title") or "").strip() or raw_url
        if not canonical:
            skipped += 1
            continue
        k.download_manager.queue_download(canonical, False, user, title)
        queued += 1

    return jsonify({"status": "ok", "queued": queued, "skipped": skipped})
