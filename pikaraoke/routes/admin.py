"""Admin routes for system control and authentication."""

import datetime
import getpass
import io
import logging
import math
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

import flask_babel
from flask import Response, current_app, flash, jsonify, redirect, request, send_file, session, url_for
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
from pikaraoke.lib.get_platform import get_data_directory, is_windows
from pikaraoke.lib.monitors import list_monitors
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


@admin_bp.route("/api/settings/browse_folder", methods=["POST"])
def browse_song_folder():
    """Open a native Windows folder picker dialog and return the selected directory."""
    if not is_windows():
        return jsonify({"error": "Folder picker dialog is only available on Windows."}), 400
    ps_script = (
        "$shell = New-Object -ComObject Shell.Application; "
        "$folder = $shell.BrowseForFolder(0, 'Selecione a pasta de músicas do Meu Karaokê', 0x40, 0); "
        "if ($folder) { [Console]::Out.Write($folder.Self.Path) }"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-STA", "-Command", ps_script],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=120,
        )
        chosen = (res.stdout or "").strip()
        if not chosen:
            return jsonify({"cancelled": True, "path": ""})
        return jsonify({"cancelled": False, "path": chosen})
    except Exception as exc:
        logging.warning("Folder picker failed: %s", exc)
        return jsonify({"error": str(exc)}), 500


@admin_bp.route("/api/settings/download_path", methods=["POST"])
def set_download_path():
    """Change the song library directory, persist it, and trigger a library rescan."""
    payload = request.get_json(silent=True) or request.form or {}
    raw_path = str(payload.get("path", "")).strip()
    if not raw_path:
        return jsonify({"error": "Path is required"}), 400

    resolved = os.path.abspath(os.path.expanduser(raw_path))
    try:
        os.makedirs(resolved, exist_ok=True)
    except OSError as exc:
        return jsonify({"error": f"Could not access or create folder: {exc}"}), 400

    k = get_karaoke_instance()
    k.preferences.set("download_path", resolved)
    k.download_path = resolved
    if hasattr(k, "download_manager") and k.download_manager is not None:
        k.download_manager._download_path = resolved
    k.sync_library()
    return jsonify({"success": True, "path": resolved})


@admin_bp.route("/api/monitors", methods=["GET"])
def get_monitors():
    """Return connected displays and the currently saved splash monitor index."""
    k = get_karaoke_instance()
    raw_sel = k.preferences.get_or_default("splash_monitor")
    selected = int(raw_sel) if isinstance(raw_sel, (int, str)) and str(raw_sel).isdigit() else 0
    return jsonify({"monitors": list_monitors(), "selected": selected})


@admin_bp.route("/api/monitors/launch", methods=["POST"])
def launch_on_monitor():
    """Save the chosen monitor index and relaunch the TV splash screen on it."""
    payload = request.get_json(silent=True) or request.form or {}
    try:
        monitor_idx = max(0, int(payload.get("monitor", 0)))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid monitor index"}), 400

    k = get_karaoke_instance()
    k.preferences.set("splash_monitor", monitor_idx)
    relaunch = current_app.config.get("RELAUNCH_SPLASH")
    if callable(relaunch):
        threading.Thread(target=relaunch, args=(monitor_idx,), daemon=True).start()
        return jsonify({"success": True, "monitor": monitor_idx, "launched": True})
    return jsonify({"success": True, "monitor": monitor_idx, "launched": False})


@admin_bp.route("/api/backup/export", methods=["GET"])
def export_backup():
    """Export config.ini and a consistent SQLite snapshot of pikaraoke.db as a ZIP."""
    k = get_karaoke_instance()
    data_dir = get_data_directory()
    config_path = getattr(k.preferences, "config_file_path", os.path.join(data_dir, "config.ini"))
    db_path = getattr(k.db, "db_path", os.path.join(data_dir, "pikaraoke.db"))

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if config_path and os.path.isfile(config_path):
            zf.write(config_path, arcname="config.ini")
        if db_path and os.path.isfile(db_path):
            tmp_db = os.path.join(tempfile.gettempdir(), f"meukaraoke_backup_{os.getpid()}.db")
            try:
                src_conn = sqlite3.connect(db_path)
                dst_conn = sqlite3.connect(tmp_db)
                try:
                    src_conn.backup(dst_conn)
                finally:
                    dst_conn.close()
                    src_conn.close()
                zf.write(tmp_db, arcname="pikaraoke.db")
            finally:
                if os.path.exists(tmp_db):
                    try:
                        os.remove(tmp_db)
                    except OSError:
                        pass

    buf.seek(0)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M")
    return send_file(
        buf,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"meukaraoke-backup-{stamp}.zip",
    )


@admin_bp.route("/api/backup/import", methods=["POST"])
def import_backup():
    """Restore config.ini and/or pikaraoke.db from an uploaded backup ZIP."""
    uploaded = request.files.get("backup_file")
    if not uploaded:
        return jsonify({"error": "No backup file uploaded."}), 400

    k = get_karaoke_instance()
    data_dir = get_data_directory()
    config_path = getattr(k.preferences, "config_file_path", os.path.join(data_dir, "config.ini"))
    db_path = getattr(k.db, "db_path", os.path.join(data_dir, "pikaraoke.db"))

    restored: list[str] = []
    try:
        raw_bytes = uploaded.read()
        with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
            names = set(zf.namelist())
            if "config.ini" not in names and "pikaraoke.db" not in names:
                return jsonify({"error": "ZIP does not contain config.ini or pikaraoke.db."}), 400

            if "config.ini" in names:
                tmp_cfg = config_path + ".restore"
                with open(tmp_cfg, "wb") as fh:
                    fh.write(zf.read("config.ini"))
                os.replace(tmp_cfg, config_path)
                restored.append("config.ini")

            if "pikaraoke.db" in names:
                tmp_db = db_path + ".restore"
                with open(tmp_db, "wb") as fh:
                    fh.write(zf.read("pikaraoke.db"))
                # Validate SQLite integrity before replacing live DB
                check_conn = sqlite3.connect(tmp_db)
                try:
                    check_conn.execute("PRAGMA quick_check").fetchone()
                finally:
                    check_conn.close()
                # Restore into the live DB via SQLite backup API so open connections stay safe
                src_conn = sqlite3.connect(tmp_db)
                dst_conn = sqlite3.connect(db_path)
                try:
                    src_conn.backup(dst_conn)
                finally:
                    dst_conn.close()
                    src_conn.close()
                os.remove(tmp_db)
                restored.append("pikaraoke.db")
    except zipfile.BadZipFile:
        return jsonify({"error": "Invalid ZIP file."}), 400
    except Exception as exc:
        logging.error("Backup restore failed: %s", exc)
        return jsonify({"error": f"Restore failed: {exc}"}), 500

    return jsonify(
        {
            "success": True,
            "restored": restored,
            "restart_required": True,
        }
    )
