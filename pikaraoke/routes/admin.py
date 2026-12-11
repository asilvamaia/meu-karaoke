"""Admin routes for system control and authentication."""

import getpass
import logging
import math
import shutil
import subprocess
import sys
import threading
import time

import flask_babel
from flask import Response, flash, jsonify, redirect, request, session, url_for
from flask_smorest import Blueprint
from marshmallow import Schema, fields

from pikaraoke.karaoke import Karaoke
from pikaraoke.lib.auth import grant_admin_session, log_in, public
from pikaraoke.lib.component_updater import (
    COMPONENTS,
    check_app_update,
    component_update_manager,
    get_all_components_status,
)
from pikaraoke.lib.current_app import get_admin_auth, get_karaoke_instance
from pikaraoke.lib.get_platform import is_windows
from pikaraoke.lib.youtube_dl import get_youtubedl_version, upgrade_youtubedl

_ = flask_babel.gettext

admin_bp = Blueprint("admin", __name__)


class AdminPasswordForm(Schema):
    admin_password = fields.String(
        load_default="", metadata={"description": "New admin password; empty clears it"}
    )


class AuthForm(Schema):
    admin_password = fields.String(load_default="", metadata={"description": "Admin password"})


# A desktop session's polkit agent would otherwise put a password dialog on the TV and
# hold the halt until someone answers it.
_SYSTEMCTL = ["systemctl", "--no-ask-password"]

# Each host step, named for the log.
HostStep = tuple[str, list[str]]
_SHUTDOWN: HostStep = ("Shutting down", [*_SYSTEMCTL, "poweroff"])
_REBOOT: HostStep = ("Rebooting", [*_SYSTEMCTL, "reboot"])
_WIN_SHUTDOWN: HostStep = ("Shutting down", ["shutdown", "/s", "/t", "0"])
_WIN_REBOOT: HostStep = ("Rebooting", ["shutdown", "/r", "/t", "0"])
_EXPAND: HostStep = ("Expanding the filesystem", ["raspi-config", "--expand-rootfs"])


def _run_as_root(step: HostStep) -> bool:
    """Run a root-only command directly, then through passwordless sudo.

    PiKaraoke normally runs as a user, so the direct attempt only succeeds as root or
    where polkit allows it, and the sudo one only where a sudoers rule does.
    """
    action, cmd = step
    # On stock Pi OS the direct attempt is always refused and sudo succeeds, so a
    # refusal is only a warning once every attempt has failed.
    refusals = []
    for attempt in (cmd, ["sudo", "-n", *cmd]):
        try:
            result = subprocess.run(attempt, capture_output=True, text=True)
        except OSError as e:
            refusals.append(f"{' '.join(attempt)}: {e}")
            continue
        if result.returncode == 0:
            refused_first = f", after {'; '.join(refusals)}" if refusals else ""
            logging.info(f"{action}: ran {' '.join(attempt)}{refused_first}")
            return True
        refusals.append(f"{' '.join(attempt)}: {result.stderr.strip()}")
    rule = f"{getpass.getuser()} ALL=(root) NOPASSWD: {shutil.which(cmd[0]) or cmd[0]}"
    logging.warning(
        f"{action} refused - {'; '.join(refusals)}. To allow it, add this line with "
        f"'sudo visudo -f /etc/sudoers.d/pikaraoke': {' '.join([rule, *cmd[1:]])}"
    )
    return False


def delayed_halt(k: Karaoke, steps: list[HostStep], refused: str = "") -> None:
    """Run the host commands once the page has rendered, then stop PiKaraoke.

    No steps means quit. A refused step leaves the queue and playback as they were,
    and tells the room, since the page has already claimed success.
    """
    time.sleep(1.5)
    # all() stops at the first refusal, so a failed expand never reboots.
    if not all(_run_as_root(step) for step in steps):
        k.send_notification(refused, "danger")
        return
    k.queue_manager.queue_clear()
    k.stop()
    if not steps:
        sys.exit()


@admin_bp.route("/update_ytdl", methods=["POST"])
def update_ytdl():
    """Update yt-dlp to the latest version."""
    k = get_karaoke_instance()

    def update_youtube_dl():
        time.sleep(3)
        k.youtubedl_version = upgrade_youtubedl()

    flash(
        # MSG: Message shown after starting the yt-dlp update.
        _("Updating yt-dlp! Should take a minute or two... "),
        "is-warning",
    )
    th = threading.Thread(target=update_youtube_dl)
    th.start()
    return redirect(url_for("settings.settings"))


def _announce_halt(message: str, steps: list[HostStep], refused: str = "") -> Response:
    """Tell every screen in the room, then halt once the page has rendered."""
    k = get_karaoke_instance()
    flash(message, "is-danger")
    k.send_notification(message, "danger")
    threading.Thread(target=delayed_halt, args=[k, steps, refused]).start()
    return redirect(url_for("home.home"))


@admin_bp.route("/quit", methods=["POST"])
def quit():
    """Exit the PiKaraoke application."""
    # MSG: Message shown after quitting pikaraoke.
    return _announce_halt(_("Exiting pikaraoke now!"), [])


@admin_bp.route("/shutdown", methods=["POST"])
def shutdown():
    """Shut down the host system."""
    step = _WIN_SHUTDOWN if is_windows() else _SHUTDOWN
    return _announce_halt(
        # MSG: Message shown after shutting down the system.
        _("Shutting down system now!"),
        [step],
        # MSG: Message shown when the system refuses to let pikaraoke shut it down.
        _("Shutdown failed: pikaraoke does not have permission to power off this system."),
    )


@admin_bp.route("/reboot", methods=["POST"])
def reboot():
    """Reboot the host system."""
    step = _WIN_REBOOT if is_windows() else _REBOOT
    return _announce_halt(
        # MSG: Message shown after rebooting the system.
        _("Rebooting system now!"),
        [step],
        # MSG: Message shown when the system refuses to let pikaraoke reboot it.
        _("Reboot failed: pikaraoke does not have permission to restart this system."),
    )


@admin_bp.route("/expand_fs", methods=["POST"])
def expand_fs():
    """Expand filesystem on Raspberry Pi."""
    k = get_karaoke_instance()
    if k.is_raspberry_pi:
        # MSG: Message shown after expanding the filesystem.
        flash(_("Expanding filesystem and rebooting system now!"), "is-danger")
        # MSG: Message shown when the system refuses to let pikaraoke expand the filesystem.
        refused = _("Expand failed: pikaraoke does not have permission to resize the filesystem.")
        threading.Thread(target=delayed_halt, args=[k, [_EXPAND, _REBOOT], refused]).start()
    else:
        # MSG: Message shown after trying to expand the filesystem on a non-raspberry pi device.
        flash(_("Cannot expand fs on non-raspberry pi devices!"), "is-danger")
    return redirect(url_for("home.home"))


@admin_bp.route("/auth", methods=["POST"])
@public
@admin_bp.arguments(AuthForm, location="form")
def auth(form):
    """Authenticate as admin from the browser form."""
    outcome = log_in(form["admin_password"])
    if outcome.granted:
        # MSG: Message shown after logging in as admin successfully
        flash(_("Admin mode granted!"), "is-success")
    elif outcome.throttled:
        # MSG: Message shown after too many failed admin login attempts.
        flash(
            _(
                "Too many attempts. Try again in %(seconds)d seconds.",
                seconds=math.ceil(outcome.retry_after),
            ),
            "is-danger",
        )
    else:
        # MSG: Message shown after failing to login as admin
        flash(_("Incorrect admin password!"), "is-danger")
    # The login form only renders on the settings page, so that is where it ends.
    return redirect(url_for("settings.settings"))


@admin_bp.route("/admin_password", methods=["POST"])
@admin_bp.arguments(AdminPasswordForm, location="form")
def set_admin_password(form):
    """Set, change or clear the admin password without restarting."""
    # No current-password field: an admin session can already shut the box down.
    password = form["admin_password"]
    admin_auth = get_admin_auth()
    admin_auth.set_password(password)
    if password:
        # set_password logged every device out; keep the one that just set it.
        grant_admin_session()
        # MSG: Message shown after setting a new admin password.
        flash(_("Admin password set. Other devices will need to log in again."), "is-success")
    else:
        # MSG: Message shown after clearing the admin password, making everyone an admin.
        flash(_("Admin password cleared. Everyone is an admin again."), "is-warning")
    return redirect(url_for("settings.settings"))


@admin_bp.route("/logout", methods=["POST"])
# Public though the button is admin-only: it clears the caller's own
# session and grants nothing, so gating it would refuse a no-op.
@public
def logout():
    """Log out of admin mode."""
    session.pop("admin", None)
    # MSG: Message shown after logging out as admin successfully
    flash(_("Logged out of admin mode!"), "is-success")
    return redirect(url_for("settings.settings"))


_APP_UPDATE_CACHE: dict[str, object] = {"ts": 0.0, "data": None}
_APP_UPDATE_CACHE_TTL = 600.0


@admin_bp.route("/api/app_update", methods=["GET"])
def app_update_check():
    """Return cached status of whether a newer Meu Karaoke version is available."""
    now = time.time()
    force = request.args.get("force", "0").lower() in ("1", "true", "yes")
    cached_data = _APP_UPDATE_CACHE.get("data")
    if force or cached_data is None or (now - float(_APP_UPDATE_CACHE.get("ts", 0.0))) > _APP_UPDATE_CACHE_TTL:
        k = get_karaoke_instance()
        info = check_app_update(timeout=4.0, preferences=k.preferences)
        cached_data = {
            "current_version": info.current_version,
            "latest_version": info.latest_version,
            "update_available": info.update_available,
            "download_url": info.download_url,
            "release_url": info.release_url,
            "notes": info.notes,
        }
        _APP_UPDATE_CACHE["data"] = cached_data
        _APP_UPDATE_CACHE["ts"] = now
    return jsonify(cached_data)


@admin_bp.route("/api/components/status", methods=["GET"])
def components_status():
    """Return installed/latest versions for managed components and active job state."""
    check_remote = request.args.get("check", "0").lower() in ("1", "true", "yes")
    return jsonify(
        {
            "components": get_all_components_status(check_remote=check_remote),
            "job": component_update_manager.get_job_state(),
        }
    )


@admin_bp.route("/api/components/update", methods=["POST"])
def components_update():
    """Trigger a background update for one component or all components."""
    payload = request.get_json(silent=True) or request.form or {}
    target = str(payload.get("component", "")).strip().lower()
    if target != "all" and target not in COMPONENTS:
        return (
            jsonify(
                {
                    "error": f"Invalid component '{target}'. Expected one of: all, {', '.join(COMPONENTS)}"
                }
            ),
            400,
        )

    k = get_karaoke_instance()
    started = component_update_manager.start_update(target, k=k)
    if not started:
        return (
            jsonify(
                {
                    "status": "already_running",
                    "job": component_update_manager.get_job_state(),
                }
            ),
            409,
        )

    return jsonify(
        {
            "status": "started",
            "component": target,
            "job": component_update_manager.get_job_state(),
        }
    )
