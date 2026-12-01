"""
CLI Daemon - `watch`, `daemon`, and `schedule` subcommands.
"""

from typing import Optional

import typer
from rich.panel import Panel
from rich.table import Table

from smartbackup.cli.app import app, daemon_app
from smartbackup.config import ConfigManager
from smartbackup.platform.scheduler import SchedulerHelper
from smartbackup.ui.colors import console


@app.command("watch", help="Watch for external backup storage media and trigger prompts")
def watch_cmd(
    interval: float = typer.Option(2.5, "-i", "--interval", help="Polling interval in seconds"),
    cooldown: Optional[int] = typer.Option(
        None,
        "-c",
        "--cooldown",
        help="Cooldown in seconds between drive prompts "
        "(default: auto_watch_cooldown config, else 300)",
    ),
) -> None:
    """Run foreground drive watcher daemon."""
    _handle_watch(interval=interval, cooldown=cooldown)


def _handle_watch(interval: float = 2.5, cooldown: Optional[int] = None) -> None:
    """Foreground drive watcher logic."""
    import smartbackup.cli as cli_pkg

    if cooldown is None:
        try:
            cooldown = ConfigManager().get_auto_watch_cooldown()
        except (TypeError, ValueError):
            # Hand-edited config: fall back to the historical default.
            cooldown = 300

    console.print(
        Panel(
            f"[bold green]SmartBackup Drive Watcher Active[/bold green]\n\n"
            f"[dim]Polling interval:[/dim] {interval}s\n"
            f"[dim]Debounce cooldown:[/dim] {cooldown}s\n\n"
            f"Listening for attached external backup storage media...\n"
            f"[dim]Press Ctrl+C to stop.[/dim]",
            title="[bold cyan]SmartBackup Watcher[/bold cyan]",
            border_style="cyan",
            expand=False,
        )
    )
    spawner = cli_pkg.TerminalSpawner()
    watcher = cli_pkg.DeviceWatcher(
        interval=interval,
        cooldown=cooldown,
        on_drive_detected=spawner.spawn_prompt,
    )
    try:
        watcher.start(blocking=True)
    except KeyboardInterrupt:
        watcher.stop()
        console.print("\n[yellow]Watcher stopped by user.[/yellow]")
        raise typer.Exit(code=0) from None


@daemon_app.command("install", help="Install and start the background watcher service")
def daemon_install_cmd() -> None:
    """Install the background auto-detect watcher daemon service."""
    success, message = SchedulerHelper.install_daemon_service()
    if success:
        console.print(
            Panel(
                f"[bold green]Success:[/bold green] {message}",
                title="[bold cyan]Daemon Installation[/bold cyan]",
                border_style="green",
                expand=False,
            )
        )
        raise typer.Exit(code=0)
    else:
        console.print(
            Panel(
                f"[bold red]Error:[/bold red] {message}",
                title="[bold red]Daemon Installation Failed[/bold red]",
                border_style="red",
                expand=False,
            )
        )
        raise typer.Exit(code=1)


@daemon_app.command("uninstall", help="Uninstall and stop the background watcher service")
def daemon_uninstall_cmd() -> None:
    """Uninstall the background auto-detect watcher daemon service."""
    success, message = SchedulerHelper.uninstall_daemon_service()
    if success:
        console.print(
            Panel(
                f"[bold green]Success:[/bold green] {message}",
                title="[bold cyan]Daemon Removal[/bold cyan]",
                border_style="green",
                expand=False,
            )
        )
        raise typer.Exit(code=0)
    else:
        console.print(
            Panel(
                f"[bold red]Error:[/bold red] {message}",
                title="[bold red]Daemon Removal Failed[/bold red]",
                border_style="red",
                expand=False,
            )
        )
        raise typer.Exit(code=1)


@daemon_app.command("status", help="Check the status of the background watcher service")
def daemon_status_cmd() -> None:
    """Query background watcher daemon service status."""
    status = SchedulerHelper.get_daemon_status()
    table = Table(
        title="DAEMON SERVICE STATUS",
        title_style="bold cyan",
        border_style="cyan",
        show_header=False,
        expand=False,
    )
    table.add_column("Field", style="bold")
    table.add_column("Value")

    installed_str = (
        "[green]Installed[/green]" if status["installed"] else "[red]Not Installed[/red]"
    )
    table.add_row("Installed", installed_str)

    if status["running"]:
        running_str = (
            f"[bold green]Running[/bold green] (PID: {status['pid']})"
            if status.get("pid")
            else "[bold green]Running[/bold green]"
        )
    else:
        running_str = "[yellow]Stopped[/yellow]"
    table.add_row("Status", running_str)

    if status.get("service_path"):
        table.add_row("Service Path", status["service_path"])
    table.add_row("Details", status.get("details", ""))

    console.print()
    console.print(table)
    console.print()
    raise typer.Exit(code=0)


@daemon_app.command("clear-state", help="Clear watcher debounce state (watcher_state.json)")
def daemon_clear_state_cmd() -> None:
    """Reset the watcher debounce lock so drives can prompt immediately."""
    from smartbackup.platform.watcher import DebounceLock

    lock = DebounceLock()
    lock.clear()
    console.print(
        Panel(
            f"[bold green]Success:[/bold green] Cleared watcher debounce state ({lock.state_file}).",
            title="[bold cyan]Daemon State Cleared[/bold cyan]",
            border_style="green",
            expand=False,
        )
    )
    raise typer.Exit(code=0)


@app.command("schedule", help="Show instructions to schedule periodic backups")
def schedule_cmd(
    hours: int = typer.Option(
        24, "--hours", "-H", min=1, help="Backup interval in hours"
    ),
) -> None:
    """Display OS-specific instructions for scheduling periodic backups."""
    SchedulerHelper.setup_scheduled_backup(interval_hours=hours)
    raise typer.Exit(code=0)
