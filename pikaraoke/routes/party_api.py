"""Party social & moderation APIs: voting, popular songs, favorites, moderation, retrospective."""

import flask_babel
from flask import jsonify, request
from flask_smorest import Blueprint

from pikaraoke.lib.auth import public
from pikaraoke.lib.current_app import (
    broadcast_event,
    current_singer_name,
    favourite_paths,
    get_karaoke_instance,
)
from pikaraoke.lib.singer_manager import normalize_name

_ = flask_babel.gettext

party_api_bp = Blueprint("party_api", __name__)


@party_api_bp.route("/api/vote", methods=["POST"])
@public
def cast_vote():
    """Record a 1..5 star crowd vote for the currently playing performance."""
    k = get_karaoke_instance()
    payload = request.get_json(silent=True) or request.form or {}
    voter = normalize_name(str(payload.get("voter") or current_singer_name() or "Convidado"))
    if k.singer_manager.is_banned(voter):
        return jsonify({"success": False, "error": "Participante suspenso pelo Anfitrião."}), 403

    try:
        rating = int(payload.get("rating", 0))
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "Informe uma nota de 1 a 5."}), 400
    if rating < 1 or rating > 5:
        return jsonify({"success": False, "error": "A nota deve ser entre 1 e 5."}), 400

    try:
        result = k.play_history.cast_vote(voter, rating)
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400

    k.update_now_playing_socket()
    return jsonify({"success": True, **result})


@party_api_bp.route("/api/popular")
@public
def get_popular():
    """Return the most-played songs currently available in the local library."""
    k = get_karaoke_instance()
    raw_limit = request.args.get("limit", 15)
    try:
        limit = max(1, min(50, int(raw_limit)))
    except (TypeError, ValueError):
        limit = 15

    favs = favourite_paths()
    rows = k.play_history.get_top_songs(limit=limit * 2)
    songs = []
    for row in rows:
        fp = row.get("file_path")
        if not fp or fp not in k.song_manager.songs:
            continue
        songs.append(
            {
                "file_path": fp,
                "title": k.song_manager.display_name_from_path(fp) or row["song"],
                "play_count": row["play_count"],
                "starred": fp in favs,
            }
        )
        if len(songs) >= limit:
            break
    return jsonify({"songs": songs})


@party_api_bp.route("/api/favorites")
@public
def get_favorites():
    """Return the current device singer's starred songs."""
    name = current_singer_name() or normalize_name(str(request.args.get("singer") or ""))
    if not name:
        return jsonify({"singer": None, "songs": []})
    k = get_karaoke_instance()
    songs = k.singer_manager.get_favourite_songs(name)
    return jsonify({"singer": name, "songs": songs})


@party_api_bp.route("/api/retrospective")
@public
def get_retrospective():
    """Return party retrospective summary JSON for a session or current night."""
    k = get_karaoke_instance()
    session_uuid = str(request.args.get("session") or "").strip() or None
    return jsonify(k.play_history.get_retrospective(session_uuid))


@party_api_bp.route("/api/participants")
def get_participants():
    """List participants with queue count, role, and ban status (admin only)."""
    k = get_karaoke_instance()
    roster = k.singer_manager.get_roster()
    queue_counts: dict[str, int] = {}
    for item in k.queue_manager.queue:
        u = str(item.get("user") or "").strip().lower()
        if u:
            queue_counts[u] = queue_counts.get(u, 0) + 1

    participants = []
    for row in roster:
        if row.get("merged_into") is not None or row.get("is_system"):
            continue
        participants.append(
            {
                "name": row["name"],
                "play_count": row.get("play_count", 0),
                "queued_count": queue_counts.get(row["name"].lower(), 0),
                "role": row.get("role", "guest"),
                "banned": bool(row.get("banned")),
            }
        )
    return jsonify({"participants": participants})


@party_api_bp.route("/api/participants/ban", methods=["POST"])
def ban_participant():
    """Ban or unban a participant (admin only). Removes their queued songs when banned."""
    k = get_karaoke_instance()
    payload = request.get_json(silent=True) or request.form or {}
    name = normalize_name(str(payload.get("name") or ""))
    if not name:
        return jsonify({"success": False, "error": "Informe o nome do participante."}), 400
    banned = bool(payload.get("banned", True))
    if not k.singer_manager.set_banned(name, banned):
        return (
            jsonify({"success": False, "error": "Não foi possível atualizar este participante."}),
            400,
        )

    if banned:
        # Remove any pending songs by the banned participant from the queue
        removed = False
        for item in list(k.queue_manager.queue):
            if str(item.get("user") or "").strip().lower() == name.lower():
                if k.queue_manager.queue_edit(item["file"], "delete"):
                    removed = True
        if removed:
            broadcast_event("queue_update")

    return jsonify({"success": True, "name": name, "banned": banned})


@party_api_bp.route("/api/participants/role", methods=["POST"])
def set_participant_role():
    """Promote a participant to 'kj' or demote back to 'guest' (admin only)."""
    k = get_karaoke_instance()
    payload = request.get_json(silent=True) or request.form or {}
    name = normalize_name(str(payload.get("name") or ""))
    role = "kj" if str(payload.get("role") or "").strip().lower() == "kj" else "guest"
    if not name:
        return jsonify({"success": False, "error": "Informe o nome do participante."}), 400
    if not k.singer_manager.set_role(name, role):
        return (
            jsonify({"success": False, "error": "Não foi possível atualizar este participante."}),
            400,
        )
    return jsonify({"success": True, "name": name, "role": role})
