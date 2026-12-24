"""Tests for Desktop v1.0.2 party features: lock, moderation, voting, popular, favorites, retrospective."""

from pathlib import Path
from unittest.mock import MagicMock

from flask import Flask
from flask_babel import Babel

from pikaraoke.lib.auth import install_auth_gate
from pikaraoke.lib.events import EventSystem
from pikaraoke.lib.karaoke_database import KaraokeDatabase
from pikaraoke.lib.play_history_manager import PlayHistoryManager
from pikaraoke.lib.preference_manager import PreferenceManager
from pikaraoke.lib.queue_manager import QueueManager
from pikaraoke.lib.singer_manager import SingerManager
from pikaraoke.lib.song_manager import SongManager
from pikaraoke.routes.party_api import party_api_bp
from pikaraoke.routes.queue_api import queue_api_bp
from pikaraoke.routes.sessions import sessions_bp
from pikaraoke.routes.singers_api import singers_api_bp
from tests.conftest import StubAdminAuth


class _PartyAppKaraoke:
    def __init__(self, tmp_path):
        self.events = EventSystem()
        self.preferences = PreferenceManager(str(tmp_path / "config.ini"))
        self.db = KaraokeDatabase(str(tmp_path / "test.db"))
        self.download_path = str(tmp_path / "songs")
        Path(self.download_path).mkdir(exist_ok=True)
        self.song_manager = SongManager(self.download_path, db=self.db, events=self.events)
        self.singer_manager = SingerManager(
            db=self.db,
            events=self.events,
            song_display_name=self.song_manager.display_name_from_path,
        )
        self.play_history = PlayHistoryManager(
            db=self.db, events=self.events, singers=self.singer_manager
        )
        self.queue_manager = QueueManager(
            preferences=self.preferences,
            events=self.events,
            get_now_playing_user=lambda: None,
            filename_from_path=self.song_manager.display_name_from_path,
            get_available_songs=lambda: self.song_manager.songs,
            get_turns_taken=lambda: self.play_history.get_turns_taken(),
        )
        self.queue_locked = False
        self.socketio = None

    def update_now_playing_socket(self):
        return None


def _build_party_app(tmp_path, admin=True):
    pkg = Path(__file__).resolve().parent.parent.parent / "pikaraoke"
    app = Flask(__name__, template_folder=str(pkg / "templates"))
    app.secret_key = "test"
    app.config["ADMIN_AUTH"] = StubAdminAuth(admin)
    app.config["SITE_NAME"] = "Meu Karaokê"
    k = _PartyAppKaraoke(tmp_path)
    app.config["KARAOKE_INSTANCE"] = k
    app.extensions["socketio"] = MagicMock()
    Babel(app)
    for bp in (party_api_bp, queue_api_bp, singers_api_bp, sessions_bp):
        app.register_blueprint(bp)
    from pikaraoke.lib.auth import public
    from tests.conftest import _BASE_TEMPLATE_ENDPOINTS

    for rule, endpoint in _BASE_TEMPLATE_ENDPOINTS:
        if endpoint not in app.view_functions:
            app.add_url_rule(rule, endpoint, public(lambda: ""), methods=["GET"])

    @app.context_processor
    def inject():
        return {
            "base_path": "",
            "cookie_path": "/",
            "socketio_path": "/socket.io",
            "singer_name_max_length": 30,
            "is_admin": lambda: admin,
            "active_session_name": lambda: k.play_history.get_current_session_name(),
            "has_active_session": lambda: k.play_history.has_active_session(),
            "favourite_paths": lambda: set(),
        }

    install_auth_gate(app)
    return app, k


def test_party_features_end_to_end(tmp_path):
    app, k = _build_party_app(tmp_path, admin=True)
    song_path = str(tmp_path / "songs" / "Anitta - Show.mp4")
    open(song_path, "wb").close()
    k.db.insert_songs([{"file_path": song_path, "youtube_id": "vid123", "format": "mp4"}])
    k.song_manager.songs.add(song_path)

    client = app.test_client()

    # 1) Queue Lock: lock as admin, then verify guest is blocked while admin-lock holds
    resp = client.post("/api/queue/lock", json={"locked": True})
    assert resp.status_code == 200
    assert resp.get_json()["queue_locked"] is True

    app.config["ADMIN_AUTH"] = StubAdminAuth(False)
    r_locked = client.post(
        "/api/enqueue",
        data={"song_to_add": song_path, "song_added_by": "Ana"},
    )
    assert r_locked.status_code == 403
    assert "fechada" in r_locked.get_json()["success"][1].lower()

    app.config["ADMIN_AUTH"] = StubAdminAuth(True)
    resp_unlock = client.post("/api/queue/lock", json={"locked": False})
    assert resp_unlock.status_code == 200
    assert resp_unlock.get_json()["queue_locked"] is False

    # 2) Enqueue & Star favourite
    r_enq = client.post(
        "/api/enqueue",
        data={"song_to_add": song_path, "song_added_by": "Ana"},
    )
    assert r_enq.status_code == 200
    assert r_enq.get_json()["success"][0] is True

    r_fav = client.post(
        "/api/singer/favourite",
        data={"song": song_path, "starred": "true", "song_added_by": "Ana"},
    )
    assert r_fav.status_code == 200
    assert r_fav.get_json()["starred"] is True

    r_fav_list = client.get("/api/favorites?singer=Ana")
    assert r_fav_list.status_code == 200
    assert len(r_fav_list.get_json()["songs"]) == 1

    # 3) Record a play, cast crowd vote, check popular & retrospective
    song_id, _ = k.db.get_song_identity(song_path)
    k.play_history.record_play(song_id, "vid123", "Ana", "Anitta - Show")
    r_vote = client.post("/api/vote", json={"rating": 5, "voter": "Lucas"})
    assert r_vote.status_code == 200
    v_data = r_vote.get_json()
    assert v_data["vote_avg"] == 5.0
    assert v_data["vote_count"] == 1

    k.events.emit("song_ended", reason="complete")

    r_pop = client.get("/api/popular?limit=5")
    assert r_pop.status_code == 200
    assert len(r_pop.get_json()["songs"]) == 1
    assert r_pop.get_json()["songs"][0]["play_count"] == 1

    r_retro_json = client.get("/api/retrospective")
    assert r_retro_json.status_code == 200
    retro = r_retro_json.get_json()
    assert retro["has_data"] is True
    assert retro["total_plays"] == 1
    assert retro["crowd_favorite"]["avg_rating"] == 5.0

    r_retro_page = client.get("/retrospective")
    assert r_retro_page.status_code == 200

    # 4) Moderation: promote to KJ and ban participant
    r_role = client.post("/api/participants/role", json={"name": "Lucas", "role": "kj"})
    assert r_role.status_code == 200
    assert k.singer_manager.get_role("Lucas") == "kj"

    r_ban = client.post("/api/participants/ban", json={"name": "Ana", "banned": True})
    assert r_ban.status_code == 200
    assert k.singer_manager.is_banned("Ana") is True
    assert len(k.queue_manager.queue) == 0

    r_banned_enq = client.post(
        "/api/enqueue",
        data={"song_to_add": song_path, "song_added_by": "Ana"},
    )
    assert r_banned_enq.status_code == 403

    r_parts = client.get("/api/participants")
    assert r_parts.status_code == 200
    names = {p["name"]: p for p in r_parts.get_json()["participants"]}
    assert names["Ana"]["banned"] is True
    assert names["Lucas"]["role"] == "kj"
