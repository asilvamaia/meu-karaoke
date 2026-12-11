"""Console-script entry point.

Dispatches subcommands before importing pikaraoke.app, which parses CLI args and
sets up gevent and Flask at module load - too early for an in-server front door.
"""

import sys


def main() -> None:
    from pikaraoke.lib.windows_runtime import configure_runtime_path

    configure_runtime_path()

    if len(sys.argv) > 1 and sys.argv[1] == "set-admin-password":
        from pikaraoke.lib.set_admin_password import set_admin_password_command

        sys.exit(set_admin_password_command(sys.argv[2:]))

    if len(sys.argv) > 1 and sys.argv[1] == "update-components":
        from pikaraoke.lib.component_updater import update_components_cli

        sys.exit(update_components_cli(sys.argv[2:]))

    from pikaraoke.app import main as run_server

    run_server()
