"""
CLI Backup - Default backup callback, interactive --prompt/--select flows, and manifest/drive inspection.
"""

import shutil
import time
from pathlib import Path
from typing import Optional

import typer
from rich.markup import escape
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from smartbackup.cli.app import _version_callback, app
from smartbackup.config import EXCLUDED_EXTENSIONS, ConfigManager
from smartbackup.core.scanner import ExclusionFilter
from smartbackup.manifest.factory import (
    SUPPORTED_MANIFEST_FORMATS,
    get_manifest_manager,
    has_manifest,
    resolve_device_target,
)
from smartbackup.models import SelectionMetadata
from smartbackup.platform.resolver import PathResolver
from smartbackup.ui.colors import console
from smartbackup.ui.logger import BackupLogger


def _resolve_device_target(root: Path, device: Optional[str] = None) -> Path:
    """Resolve the backup target directory, accounting for device subfolders."""
    return resolve_device_target(root, device)


def _list_devices(backup_path: Path, backup_folder: str = "Documents-Backup") -> None:
    """List all device backup folders on the drive."""
    logger = BackupLogger(verbose=True)
    root = backup_path / backup_folder

    if not root.exists():
        logger.warning("No backup directory found!")
        return

    logger.header("Devices with Backups")

    table = Table(show_header=True, header_style="bold cyan", expand=False)
    table.add_column("Device", style="bold")
    table.add_column("Files", justify="right")
    table.add_column("Size", justify="right")
    table.add_column("Last Backup")

    devices_found = False
    for item in sorted(root.iterdir()):
        if item.is_dir() and not item.name.startswith(("_", ".")):
            if has_manifest(item):
                manager = get_manifest_manager(item, logger=logger)
                manifest = manager.load()
                if manifest:
                    table.add_row(
                        item.name,
                        f"{manifest.total_files:,}",
                        f"{manifest.total_size / (1024**2):.1f} MB",
                        manifest.updated.strftime("%Y-%m-%d %H:%M"),
                    )
                    devices_found = True

    if devices_found:
        console.print(table)
    else:
        logger.warning("No device backups found")


def _list_available_drives() -> None:
    """Display all available external drives."""
    logger = BackupLogger(verbose=True)
    logger.header("Available External Storage Media")

    drives = PathResolver.find_external_drives()

    if not drives:
        logger.warning("No external storage media found!")
        return

    table = Table(show_header=True, header_style="bold cyan", expand=False)
    table.add_column("No.", justify="right", style="dim")
    table.add_column("Label", style="bold")
    table.add_column("Path")
    table.add_column("Free", justify="right", style="green")

    for i, (path, label, free) in enumerate(drives, 1):
        free_str = f"{free / (1024**3):.1f} GB"
        table.add_row(str(i), label, str(path), free_str)

    console.print()
    console.print(table)
    console.print()


def _show_manifest(
    backup_path: Path,
    backup_folder: str = "Documents-Backup",
    device: Optional[str] = None,
) -> None:
    """Display manifest contents."""
    logger = BackupLogger(verbose=True)
    logger.header("Backup Manifest")

    root = backup_path / backup_folder
    if not root.exists():
        logger.error(f"Backup directory not found: {root}")
        return

    # Determine target: device subfolder or legacy layout
    target = _resolve_device_target(root, device)

    manager = get_manifest_manager(target, logger=logger)
    if not manager.exists():
        logger.warning("No manifest found in backup directory")
        return

    manifest = manager.load()
    if manifest is None:
        logger.error("Failed to load manifest")
        return

    table = Table(
        title="MANIFEST INFORMATION",
        title_style="bold cyan",
        show_header=False,
        expand=False,
        border_style="cyan",
        padding=(0, 2),
    )
    table.add_column("Field", style="bold")
    table.add_column("Value")

    table.add_row("Version", str(manifest.version))
    table.add_row("Format", manifest.format.value)
    table.add_row("Source", str(manifest.source))
    if hasattr(manifest, "hostname") and manifest.hostname:
        table.add_row("Hostname", manifest.hostname)
    table.add_row("Created", manifest.created.strftime("%Y-%m-%d %H:%M:%S"))
    table.add_row("Updated", manifest.updated.strftime("%Y-%m-%d %H:%M:%S"))
    table.add_row("Backup Count", str(manifest.backup_count))
    mode_label = (
        "[bold cyan]Selective (--select)[/bold cyan]"
        if manifest.last_backup_mode == "select"
        else "Full"
    )
    table.add_row("Last Backup Mode", mode_label)
    if manifest.last_backup_mode == "select" and manifest.last_selected_folders:
        table.add_row(
            "Last Selected Folders",
            escape(", ".join(manifest.last_selected_folders)),
        )
    table.add_row("Total Files", f"{manifest.total_files:,}")
    table.add_row("Total Size", f"{manifest.total_size / (1024 * 1024):.2f} MB")

    console.print()
    console.print(table)

    if manifest.selective_backups:
        sel_table = Table(
            title="Selective Backup History (--select)",
            title_style="bold cyan",
            border_style="cyan",
            show_header=True,
            expand=False,
            padding=(0, 1),
        )
        sel_table.add_column("Run ID", style="bold")
        sel_table.add_column("Timestamp")
        sel_table.add_column("Folders")
        sel_table.add_column("Copied", justify="right", style="green")
        sel_table.add_column("Updated", justify="right", style="blue")
        sel_table.add_column("Deleted", justify="right", style="yellow")
        sel_table.add_column("Duration", justify="right")

        for rec in manifest.selective_backups:
            sel_table.add_row(
                escape(rec.run_id),
                rec.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                escape(", ".join(rec.selected_folders)),
                str(rec.files_copied),
                str(rec.files_updated),
                str(rec.files_deleted),
                f"{rec.duration_seconds:.1f}s",
            )

        console.print()
        console.print(sel_table)

    console.print()


def _verify_manifest(
    backup_path: Path,
    backup_folder: str = "Documents-Backup",
    device: Optional[str] = None,
) -> int:
    """Verify backup files against manifest."""
    logger = BackupLogger(verbose=True)
    logger.header("Verifying Backup Against Manifest")

    root = backup_path / backup_folder
    if not root.exists():
        logger.error(f"Backup directory not found: {root}")
        return 1

    target = _resolve_device_target(root, device)

    manager = get_manifest_manager(target, logger=logger)
    manifest = manager.load()
    if manifest is None:
        logger.error("No manifest found or failed to load")
        return 1

    logger.info(f"Verifying {manifest.total_files} files...")
    errors = manager.verify(manifest, target, verify_hashes=True)

    if not errors:
        logger.success("All files verified successfully!")
        return 0
    else:
        logger.error(f"Found {len(errors)} verification errors:")
        for error in errors[:20]:  # Show first 20 errors
            console.print(f"  [red]-[/red] {error}")
        if len(errors) > 20:
            console.print(f"  ... and {len(errors) - 20} more errors")
        return 1


@app.callback(invoke_without_command=True)
def backup_cmd(
    ctx: typer.Context,
    source: Optional[Path] = typer.Option(
        None, "-s", "--source", help="Source directory (default: Documents folder)"
    ),
    target: Optional[Path] = typer.Option(
        None,
        "-t",
        "--target",
        help="Target directory/drive (default: auto-detect external drive)",
    ),
    label: Optional[str] = typer.Option(None, "-l", "--label", help="Preferred target drive label"),
    prompt: bool = typer.Option(
        False, "--prompt", help="Run interactive prompt mode for detected drive"
    ),
    select: bool = typer.Option(
        False,
        "--select",
        help="Interactively select specific top-level folders from source to back up",
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Simulate backup without copying files"),
    quiet: bool = typer.Option(False, "-q", "--quiet", help="Minimal output"),
    exclude: Optional[list[str]] = typer.Option(
        None, "--exclude", help="Additional exclusion patterns"
    ),
    list_drives: bool = typer.Option(
        False, "--list-drives", help="List available external drives and exit"
    ),
    device_name: Optional[str] = typer.Option(
        None,
        "--device-name",
        help="Custom device name for backup subfolder (default: auto-detected hostname)",
    ),
    list_devices: bool = typer.Option(
        False,
        "--list-devices",
        help="List devices with backups on the target drive and exit",
    ),
    no_manifest: bool = typer.Option(False, "--no-manifest", help="Disable manifest tracking"),
    manifest_format: Optional[str] = typer.Option(
        None,
        "--manifest-format",
        help="Manifest storage backend: json or sqlite (default: config manifest_format, else json)",
        metavar="FORMAT",
    ),
    show_manifest: bool = typer.Option(
        False, "--show-manifest", help="Display manifest contents and exit"
    ),
    verify: bool = typer.Option(False, "--verify", help="Verify backup against manifest and exit"),
    notify: bool = typer.Option(
        False,
        "--notify",
        help="Send a desktop notification when the backup finishes",
    ),
    compress: Optional[str] = typer.Option(
        None,
        "--compress",
        help="Compress backup into archive after copying (zip or tar.gz)",
        metavar="FORMAT",
    ),
    use_hash: bool = typer.Option(
        False,
        "--hash",
        help="Enable SHA-256 hashing for more accurate change detection (files up to 50MB)",
    ),
    hash_all: bool = typer.Option(
        False,
        "--hash-all",
        help="Hash all files regardless of size (implies --hash, slower for large files)",
    ),
    version: Optional[bool] = typer.Option(
        None,
        "-v",
        "--version",
        help="Show version and exit",
        callback=_version_callback,
        is_eager=True,
    ),
) -> None:
    """SmartBackup - Intelligent Backup System for Developers."""
    import smartbackup.cli as cli_pkg

    # If a subcommand was invoked, do nothing here
    if ctx.invoked_subcommand is not None:
        return

    # --- flag-only actions (exit early) ---

    if list_drives:
        _list_available_drives()
        raise typer.Exit(code=0)

    if list_devices:
        if not target:
            logger = BackupLogger(verbose=True)
            logger.error("Please specify backup directory with --target")
            raise typer.Exit(code=1)
        _list_devices(target)
        raise typer.Exit(code=0)

    # Initialize logger
    logger = BackupLogger(verbose=not quiet)

    if show_manifest:
        if not target:
            logger.error("Please specify backup directory with --target")
            raise typer.Exit(code=1)
        _show_manifest(target, device=device_name)
        raise typer.Exit(code=0)

    if verify:
        if not target:
            logger.error("Please specify backup directory with --target")
            raise typer.Exit(code=1)
        code = _verify_manifest(target, device=device_name)
        raise typer.Exit(code=code)

    # --- Interactive Prompt Flow (--prompt) ---
    if prompt:
        # Determine drive info
        drive_path = target
        if drive_path is None:
            from smartbackup.platform.devices import DeviceDetector

            detector = DeviceDetector(logger)
            drive_path = detector.find_backup_device(required_space=100 * 1024 * 1024)

        if drive_path is None:
            logger.error("No backup medium found for prompt mode.")
            time.sleep(3)
            raise typer.Exit(code=1)

        # Retrieve disk capacity info
        try:
            total, used, free = shutil.disk_usage(drive_path)
            free_gb = free / (1024**3)
            total_gb = total / (1024**3)
            space_info = f"{free_gb:.1f} GB free of {total_gb:.1f} GB"
        except Exception:
            space_info = "Available"

        source_display = source or PathResolver.get_documents_path()
        dev_name = device_name or cli_pkg.get_device_name()

        banner_text = (
            f"[bold cyan]Detected External Backup Drive[/bold cyan]\n\n"
            f"[bold]Drive Path:[/bold]  [green]{drive_path}[/green]\n"
            f"[bold]Capacity:[/bold]    {space_info}\n"
            f"[bold]Source:[/bold]      {source_display}\n"
            f"[bold]Device ID:[/bold]   [yellow]{dev_name}[/yellow]"
        )

        console.print()
        console.print(
            Panel(
                banner_text,
                title="[bold green]SmartBackup Auto-Detect[/bold green]",
                border_style="green",
                expand=False,
            )
        )
        console.print()

        try:
            choice = (
                Prompt.ask(
                    "[bold]Start backup now?[/bold] "
                    "([bold green]Y[/bold green]es / [bold red]n[/bold red]o / "
                    "[bold yellow]d[/bold yellow]ry-run)",
                    default="y",
                )
                .strip()
                .lower()
            )
        except (KeyboardInterrupt, EOFError):
            console.print("\n[yellow]Backup cancelled by user.[/yellow]")
            raise typer.Exit(code=0) from None

        if choice in ("n", "no"):
            console.print("[dim]Backup skipped by user.[/dim]")
            raise typer.Exit(code=0)
        elif choice in ("d", "dry-run", "dryrun"):
            dry_run = True
            logger.info("Executing backup in dry-run simulation mode...")
        elif choice in ("y", "yes", ""):
            dry_run = False
        else:
            console.print(
                f"[yellow]Unrecognized option '{choice}', proceeding with standard backup.[/yellow]"
            )

    # --- Normal backup flow ---

    # Validate compression format if provided
    if compress:
        from smartbackup.core.compressor import SUPPORTED_FORMATS

        if compress not in SUPPORTED_FORMATS:
            logger.error(
                f"Unsupported compression format: {compress!r}. "
                f"Use one of: {', '.join(SUPPORTED_FORMATS)}"
            )
            raise typer.Exit(code=1)
        logger.info(f"Compression enabled: {compress}")

    # Log hash mode
    if hash_all:
        logger.info("SHA-256 hashing enabled for ALL files (--hash-all)")
    elif use_hash:
        logger.info("SHA-256 hashing enabled for files up to 50MB (--hash)")

    # Load config and add exclusions
    config_manager = ConfigManager(logger=logger)
    if exclude:
        for pat in exclude:
            config_manager.add_exclusion(pat)
            logger.info(f"Exclusion added: {pat}")

    # Effective exclusion set for this run: built-in defaults + persisted
    # custom patterns (get_exclusions() re-reads config, so patterns added
    # above are included immediately)
    merged_exclusions = config_manager.get_exclusions()
    logger.info(f"Exclusion patterns in effect: {len(merged_exclusions)}")

    # Get preferred target
    target_label = label or config_manager.get_preferred_target()

    # Resolve and validate manifest format (flag > config > "json")
    raw_manifest_format = (
        manifest_format if manifest_format is not None else config_manager.get_manifest_format()
    )
    resolved_manifest_format = raw_manifest_format.strip().lower()
    if resolved_manifest_format not in SUPPORTED_MANIFEST_FORMATS:
        logger.error(
            f"Unsupported manifest format: {raw_manifest_format!r}. "
            f"Choose from: {', '.join(SUPPORTED_MANIFEST_FORMATS)}"
        )
        raise typer.Exit(code=1)

    # --- Interactive Selective Folder Backup (--select) ---
    selected_folders: Optional[list[str]] = None
    selection_metadata: Optional[SelectionMetadata] = None
    if select:
        if not cli_pkg._is_interactive_tty():
            logger.error(
                "The --select option requires an interactive terminal (TTY). "
                "Run SmartBackup in an interactive shell or omit --select."
            )
            raise typer.Exit(code=1)

        resolved_source = source if source is not None else PathResolver.get_documents_path()
        if not resolved_source.exists() or not resolved_source.is_dir():
            logger.error(
                f"Source directory does not exist or is not a directory: {resolved_source}"
            )
            raise typer.Exit(code=1)

        # Best-effort lookup of previously backed-up top-level folders for UI badges
        previously_backed_up: set[str] = set()
        if target is not None:
            try:
                backup_root = target / "Documents-Backup"
                candidate_dir = _resolve_device_target(backup_root, device_name)
                if candidate_dir.is_dir():
                    existing_mgr = get_manifest_manager(candidate_dir, logger=logger)
                    existing_manifest = existing_mgr.load() if existing_mgr.exists() else None
                    if existing_manifest is not None:
                        for rel_path in existing_manifest.entries:
                            parts = Path(rel_path.replace("\\", "/")).parts
                            if len(parts) >= 2:
                                previously_backed_up.add(parts[0])
            except Exception:
                pass

        selector = cli_pkg.FolderSelector(
            source_path=resolved_source,
            exclusion_filter=ExclusionFilter(
                merged_exclusions, EXCLUDED_EXTENSIONS, logger=logger
            ),
            console=console,
            previously_backed_up=previously_backed_up,
        )
        selection_metadata = selector.select()
        if selection_metadata is None:
            console.print("[yellow]Selective backup cancelled.[/yellow]")
            raise typer.Exit(code=0)

        selected_folders = list(selection_metadata.selected_folders)
        logger.info(
            f"Selective mode (--select): {len(selected_folders)} folder(s) selected "
            f"({', '.join(selected_folders)})"
        )

    # Execute backup
    try:
        if dry_run:
            logger.warning("DRY-RUN MODE - No files will be copied!")

        backup = cli_pkg.SmartBackup()
        backup.logger = logger
        backup.fallback.logger = logger

        if no_manifest:
            logger.info("Manifest tracking disabled")

        success = backup.run(
            custom_source=source,
            custom_target=target,
            target_label=target_label,
            use_manifest=not no_manifest,
            device_name=device_name,
            compress_format=compress,
            use_hash=use_hash or hash_all,
            hash_all=hash_all,
            dry_run=dry_run,
            exclusions=merged_exclusions,
            manifest_format=resolved_manifest_format,
            notify=notify,
            selected_folders=selected_folders,
            selection_metadata=selection_metadata,
        )

        if prompt:
            console.print("\n[dim]Window will close automatically in 5 seconds...[/dim]")
            time.sleep(5)

        raise typer.Exit(code=0 if success else 1)

    except typer.Exit:
        raise

    except (FileNotFoundError, OSError) as e:
        logger.error(f"Storage medium error (drive may have been disconnected): {e}")
        if prompt:
            time.sleep(3)
        raise typer.Exit(code=1) from e

    except KeyboardInterrupt:
        console.print("\n[yellow]Backup cancelled by user.[/yellow]")
        raise typer.Exit(code=130) from None

    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        import traceback

        traceback.print_exc()
        if prompt:
            time.sleep(5)
        raise typer.Exit(code=1) from e
