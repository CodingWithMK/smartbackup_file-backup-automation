"""
CLI Restore - `smartbackup restore` subcommand.
"""

from pathlib import Path
from typing import Optional

import typer
from rich.table import Table

from smartbackup.cli.app import app
from smartbackup.ui.colors import console
from smartbackup.ui.logger import BackupLogger


@app.command("restore", help="Restore files from backup")
def restore_cmd(
    source: Path = typer.Option(..., "-s", "--source", help="Backup source directory"),
    target: Optional[Path] = typer.Option(
        None, "-t", "--target", help="Target directory to restore to"
    ),
    pattern: Optional[list[str]] = typer.Option(
        None, "-p", "--pattern", help="Glob patterns to filter files"
    ),
    overwrite: bool = typer.Option(False, "--overwrite", help="Overwrite existing files"),
    conflict: Optional[str] = typer.Option(
        None,
        "--conflict",
        help="Conflict resolution: skip, overwrite, newer, rename",
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview restore without copying"),
    list_files: bool = typer.Option(False, "--list", help="List files in backup"),
    manifest_info: bool = typer.Option(
        False, "--manifest-info", help="Show backup manifest summary"
    ),
    device_name: Optional[str] = typer.Option(
        None,
        "--device-name",
        help="Device name to restore from (default: auto-detected hostname)",
    ),
) -> None:
    """Handle the restore subcommand."""
    _handle_restore(
        source=source,
        target=target,
        pattern=pattern,
        overwrite=overwrite,
        conflict=conflict,
        dry_run=dry_run,
        list_files=list_files,
        manifest_info=manifest_info,
        device_name=device_name,
    )


def _handle_restore(
    source: Path,
    target: Optional[Path],
    pattern: Optional[list[str]],
    overwrite: bool,
    conflict: Optional[str],
    dry_run: bool,
    list_files: bool,
    device_name: Optional[str],
    manifest_info: bool = False,
) -> int:
    """Handle the restore subcommand (core logic)."""
    logger = BackupLogger(verbose=True)

    try:
        from smartbackup.core.restore import ConflictResolution, RestoreEngine
    except ImportError:
        logger.error("Restore functionality not yet available")
        logger.info("This feature will be implemented in the next version")
        raise typer.Exit(code=1) from None

    conflict_map = {
        "skip": ConflictResolution.SKIP,
        "overwrite": ConflictResolution.OVERWRITE,
        "newer": ConflictResolution.NEWER,
        "rename": ConflictResolution.RENAME,
    }
    conflict_resolution = None
    if conflict is not None:
        key = conflict.strip().lower()
        if key not in conflict_map:
            logger.error(
                f"Invalid --conflict value: {conflict}. "
                "Choose from: skip, overwrite, newer, rename"
            )
            raise typer.Exit(code=1)
        conflict_resolution = conflict_map[key]

    resolved_device = device_name or ""
    restore_engine = RestoreEngine(
        backup_path=source,
        target_path=target,
        logger=logger,
        device_name=resolved_device,
    )

    if manifest_info:
        if not restore_engine.backup_target.exists():
            logger.error(f"Backup directory not found: {restore_engine.backup_target}")
            raise typer.Exit(code=1)
        info = restore_engine.get_manifest_info()
        if info is None:
            logger.warning("No manifest found in backup.")
            raise typer.Exit(code=1)
        table = Table(
            title="BACKUP MANIFEST INFO",
            title_style="bold cyan",
            border_style="cyan",
            show_header=False,
            expand=False,
        )
        table.add_column("Field", style="bold")
        table.add_column("Value")
        table.add_row("Source", str(info["source"]))
        table.add_row("Created", str(info["created"]))
        table.add_row("Updated", str(info["updated"]))
        table.add_row("Backup Count", str(info["backup_count"]))
        table.add_row("Total Files", f"{info['total_files']:,}")
        table.add_row("Total Size", f"{info['total_size']:,} bytes")
        console.print()
        console.print(table)
        console.print()
        raise typer.Exit(code=0)

    if list_files:
        logger.header("Files in Backup")
        if not restore_engine.backup_target.exists():
            logger.error(f"Backup directory not found: {restore_engine.backup_target}")
            raise typer.Exit(code=1)
        files = restore_engine.list_files(patterns=pattern)
        if not files:
            logger.warning("No matching files found in backup.")
        else:
            for rel_path, size in files:
                console.print(f"  {rel_path} ({size:,} bytes)")
        raise typer.Exit(code=0)

    # Perform restore
    try:
        if dry_run:
            logger.warning("DRY-RUN MODE - No files will be restored!")

        result = restore_engine.restore(
            patterns=pattern,
            overwrite=overwrite,
            dry_run=dry_run,
            conflict=conflict_resolution,
        )

        code = 0 if result.errors == 0 else 1
        raise typer.Exit(code=code)

    except typer.Exit:
        raise
    except Exception as e:
        logger.error(f"Restore failed: {e}")
        import traceback

        traceback.print_exc()
        raise typer.Exit(code=1) from e
