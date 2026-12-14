"""Unit tests for Windows runtime paths and component updater."""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask
from flask_babel import Babel

from pikaraoke.lib.admin_auth import AdminAuth
from pikaraoke.lib.auth import install_auth_gate
from pikaraoke.lib.component_updater import (
    ComponentUpdateManager,
    is_newer_version,
)
from pikaraoke.lib.login_throttle import LoginThrottle
from pikaraoke.lib.preference_manager import PreferenceManager
from pikaraoke.lib.windows_runtime import configure_runtime_path
from pikaraoke.routes.admin import admin_bp


class TestVersionComparison:
    def test_newer_semver(self):
        assert is_newer_version("1.23.0", "1.24.0") is True
        assert is_newer_version("1.23.0", "1.23.1") is True
        assert is_newer_version("1.23.0", "1.23.0") is False
        assert is_newer_version("1.24.0", "1.23.0") is False

    def test_newer_calver_ytdlp(self):
        assert is_newer_version("2026.07.04", "2026.10.21") is True
        assert is_newer_version("2026.10.21", "2026.10.21") is False

    def test_missing_installed_counts_as_updatable(self):
        assert is_newer_version("Not installed", "2.1.0") is True
        assert is_newer_version("Not found", "2026.10.21") is True
        assert is_newer_version(None, "1.0.0") is True
        assert is_newer_version("1.0.0", None) is False


class TestConfigureRuntimePath:
    def test_prepends_existing_managed_and_bundled_dirs(self, tmp_path, monkeypatch):
        managed = tmp_path / "data" / "bin"
        bundled = tmp_path / "app" / "bin"
        managed.mkdir(parents=True)
        bundled.mkdir(parents=True)

        monkeypatch.setenv("PATH", r"C:\Windows\System32")
        with (
            patch("pikaraoke.lib.windows_runtime.get_managed_bin_dir", return_value=managed),
            patch(
                "pikaraoke.lib.windows_runtime.get_data_directory",
                return_value=str(tmp_path / "data"),
            ),
            patch("pikaraoke.lib.windows_runtime.get_bundled_bin_dir", return_value=bundled),
        ):
            added = configure_runtime_path()

        assert str(managed) in added
        assert str(bundled) in added
        parts = os.environ["PATH"].split(os.pathsep)
        assert parts.index(str(managed)) < parts.index(str(bundled))


class TestComponentUpdateManager:
    def test_rejects_unknown_component(self):
        mgr = ComponentUpdateManager()
        with pytest.raises(ValueError):
            mgr.start_update("not-a-component")


class TestComponentRoutes:
    @pytest.fixture
    def client(self, tmp_path):
        auth = AdminAuth(PreferenceManager(str(tmp_path / "config.ini")))
        auth.set_password("secret")
        app = Flask(__name__)
        app.secret_key = auth.secret_key
        app.config["ADMIN_AUTH"] = auth
        app.config["LOGIN_THROTTLE"] = LoginThrottle()
        app.config["KARAOKE_INSTANCE"] = MagicMock()
        Babel(app)
        app.register_blueprint(admin_bp)
        install_auth_gate(app)
        return app.test_client()

    def test_status_requires_admin(self, client):
        resp = client.get("/api/components/status")
        assert resp.status_code == 403

    def test_status_returns_components_for_admin(self, client):
        client.post("/auth", data={"admin_password": "secret"})
        resp = client.get("/api/components/status")
        assert resp.status_code == 200
        data = resp.get_json()
        ids = [c["id"] for c in data["components"]]
        assert ids == ["pikaraoke", "yt-dlp", "ffmpeg", "deno"]

    def test_update_rejects_invalid_component(self, client):
        client.post("/auth", data={"admin_password": "secret"})
        resp = client.post("/api/components/update", json={"component": "invalid"})
        assert resp.status_code == 400
