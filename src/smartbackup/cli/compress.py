"""
CLI Compress - `smartbackup compress` subcommand.
"""

import shutil
from pathlib import Path
from typing import Optional

import typer

from smartbackup.cli.app import app
from smartbackup.manifest.factory import resolve_device_target
from smartbackup.ui.logger import BackupLogger


@app.command("compress", help="Compress an existing backup into an archive")
def compress_cmd(
    target: Path = typer.Option(
        ...,
        "-t",
        "--target",
        help="Path to backup drive/directory containing Documents-Backup/",
    ),
    fmt: str = typer.Option(
        "zip",
        "-f",
        "--format",
        help="Compression format: zip or tar.gz",
    ),
    device_name: Optional[str] = typer.Option(
        None,
        "--device-name",
        help="Device name to compress (default: auto-detected hostname)",
    ),
    remove_source: bool = typer.Option(
        False,
        "--remove-source",
        help="Remove uncompressed backup directory after successful compression",
    ),
    backup_folder: str = typer.Option(
        "Documents-Backup",
        "--backup-folder",
        help="Backup folder name",
        hidden=True,
    ),
) -> None:
    """Compress an existing uncompressed backup into a zip or tar.gz archive."""
    _handle_compress(
        target=target,
        fmt=fmt,
        device_name=device_name,
        remove_source=remove_source,
        backup_folder=backup_folder,
    )


def _handle_compress(
    target: Path,
    fmt: str,
    device_name: Optional[str],
    remove_source: bool,
    backup_folder: str = "Documents-Backup",
) -> None:
    """Core logic for the compress subcommand."""
    from smartbackup.core.compressor import SUPPORTED_FORMATS, BackupCompressor

    logger = BackupLogger(verbose=True)
    logger.header("Compress Existing Backup")

    # Validate format
    if fmt not in SUPPORTED_FORMATS:
        logger.error(
            f"Unsupported compression format: {fmt!r}. "
            f"Use one of: {', '.join(SUPPORTED_FORMATS)}"
        )
        raise typer.Exit(code=1)

    # Resolve backup root
    root = target / backup_folder
    if not root.exists():
        logger.error(f"Backup directory not found: {root}")
        raise typer.Exit(code=1)

    # Resolve device target
    device_target = resolve_device_target(root, device_name)
    resolved_device = device_target.name

    if not device_target.exists():
        logger.error(f"Device backup directory not found: {device_target}")
        raise typer.Exit(code=1)

    # Check if already compressed
    compressor = BackupCompressor(logger)
    if compressor.is_already_compressed(root, resolved_device):
        logger.warning(f"Archives already exist for device '{resolved_device}'")
        existing = compressor.find_archives(root, resolved_device)
        for archive in existing:
            logger.info(f"  Existing archive: {archive.name}")
        logger.info("Proceeding with new archive anyway...")

    # Create the archive
    archive_name = compressor.get_archive_name(resolved_device, fmt)
    archive_path = root / archive_name

    try:
        compressor.compress(device_target, archive_path, fmt)
    except Exception as e:
        logger.error(f"Compression failed: {e}")
        raise typer.Exit(code=1) from e

    # Optionally remove the source directory
    if remove_source:
        logger.info(f"Removing uncompressed directory: {device_target}")
        try:
            shutil.rmtree(device_target)
            logger.success("Uncompressed backup directory removed")
        except Exception as e:
            logger.error(f"Failed to remove source directory: {e}")
            logger.warning("Archive was created successfully, but source was not removed")
            raise typer.Exit(code=1) from e

    raise typer.Exit(code=0)
