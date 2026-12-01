"""
CLI App - Typer application instances, shared helpers, and main() entry point.
"""

import sys

import typer

from smartbackup._version import __version__
from smartbackup.platform.runtime import ensure_utf8_console
from smartbackup.ui.colors import console


def _is_interactive_tty() -> bool:
    """Return True when both stdin and stdout are attached to an interactive TTY."""
    return bool(sys.stdin.isatty() and sys.stdout.isatty())


def _version_callback(value: bool) -> None:
    """Print version and exit."""
    if value:
        console.print(f"smartbackup {__version__}")
        raise typer.Exit()


app = typer.Typer(
    name="smartbackup",
    help="SmartBackup - Intelligent Backup System for Developers",
    add_completion=False,
    rich_markup_mode="rich",
    no_args_is_help=False,
)

daemon_app = typer.Typer(
    name="daemon",
    help="Manage OS background watcher daemon service",
    add_completion=False,
    rich_markup_mode="rich",
    no_args_is_help=True,
)
app.add_typer(daemon_app, name="daemon")

config_app = typer.Typer(
    name="config",
    help="Inspect and update the persistent SmartBackup configuration",
    add_completion=False,
    rich_markup_mode="rich",
    no_args_is_help=True,
)
app.add_typer(config_app, name="config")


def main() -> int:
    """
    Main entry point of the program.

    Returns:
        Exit code (0 for success, non-zero for errors)
    """
    ensure_utf8_console()
    try:
        result = app(standalone_mode=False)
        # typer.Exit(code=N) with standalone_mode=False returns N
        if isinstance(result, int):
            return result
        return 0
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        return int(code) if isinstance(code, int) else 1
    except KeyboardInterrupt:
        return 130
    except Exception:
        return 1
