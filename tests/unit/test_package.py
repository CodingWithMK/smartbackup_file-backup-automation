"""
Unit tests for package metadata, public exports, SmartBackup init, and CLI command surface.
"""

import re
from pathlib import Path

import typer.main

from smartbackup import (
    BackupConfig,
    BackupEngine,
    BackupLogger,
    BackupResult,
    ChangeDetector,
    ConfigManager,
    DebounceLock,
    DeviceDetector,
    DeviceWatcher,
    DriveMatcher,
    ExclusionFilter,
    FallbackHandler,
    FileScanner,
    FolderItem,
    FolderSelector,
    KeyAction,
    PathResolver,
    SelectionMetadata,
    SelectiveBackupRecord,
    SmartBackup,
    TerminalSpawner,
    __version__,
)
from smartbackup.cli import __version__ as cli_version
from smartbackup.cli import app


class TestVersion:
    """Test version information."""

    def test_version_exists_and_matches_cli(self):
        """Package, CLI, and pyproject.toml versions should be PEP 440 formatted and consistent."""
        assert __version__ is not None
        assert isinstance(__version__, str)
        assert re.fullmatch(r"\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?", __version__) is not None
        assert cli_version == __version__

        pyproject_path = Path(__file__).resolve().parents[2] / "pyproject.toml"
        match = re.search(
            r'^version\s*=\s*"([^"]+)"',
            pyproject_path.read_text(encoding="utf-8"),
            re.MULTILINE,
        )
        assert match is not None
        assert match.group(1) == __version__


class TestImports:
    """Test that all public exports are importable."""

    def test_public_exports_importable(self):
        """All documented package exports should be importable."""
        exports = [
            SmartBackup,
            BackupConfig,
            BackupResult,
            PathResolver,
            BackupLogger,
            FileScanner,
            ExclusionFilter,
            ChangeDetector,
            BackupEngine,
            DeviceDetector,
            ConfigManager,
            FallbackHandler,
            DriveMatcher,
            DebounceLock,
            DeviceWatcher,
            TerminalSpawner,
            FolderItem,
            FolderSelector,
            KeyAction,
            SelectionMetadata,
            SelectiveBackupRecord,
        ]
        assert all(obj is not None for obj in exports)


class TestSmartBackup:
    """Unit tests for SmartBackup main class initialization."""

    def test_instance_creation(self):
        """SmartBackup instance should be created with a logger."""
        backup = SmartBackup()
        assert backup is not None
        assert backup.logger is not None


class TestCompressCLISurface:
    """Unit inspection tests for the compress CLI subcommand registration."""

    def test_compress_subcommand_exists(self):
        """The 'compress' subcommand is registered in the Typer app."""
        command_names = []
        if hasattr(app, "registered_commands"):
            for cmd in app.registered_commands:
                if hasattr(cmd, "name") and cmd.name:
                    command_names.append(cmd.name)

        click_app = typer.main.get_command(app)
        if hasattr(click_app, "commands"):
            command_names.extend(click_app.commands.keys())

        assert "compress" in command_names

    def test_compress_subcommand_help(self):
        """The compress subcommand has appropriate help text."""
        click_app = typer.main.get_command(app)
        compress_cmd = click_app.commands.get("compress")
        assert compress_cmd is not None
        assert "compress" in compress_cmd.help.lower() or "archive" in compress_cmd.help.lower()


class TestCLIPackageDecomposition:
    """Verify the modular smartbackup.cli subpackage preserves full surface (Q10)."""

    def test_cli_is_a_package_with_all_subcommands_registered(self):
        """All 6 top-level subcommands/groups must be registered on smartbackup.cli.app."""
        import smartbackup.cli as cli_pkg

        assert hasattr(cli_pkg, "__path__"), "smartbackup.cli should be a package"

        click_app = typer.main.get_command(cli_pkg.app)
        commands = set(click_app.commands.keys())
        for expected in ("restore", "compress", "watch", "schedule", "daemon", "config"):
            assert expected in commands, f"Missing CLI subcommand: {expected}"

        daemon_cmds = set(click_app.commands["daemon"].commands.keys())
        assert {"install", "uninstall", "status", "clear-state"}.issubset(daemon_cmds)

        config_cmds = set(click_app.commands["config"].commands.keys())
        assert {"list", "get", "set", "unset", "exclude", "unexclude"}.issubset(config_cmds)

    def test_cli_backward_compatible_reexports(self):
        """Key symbols formerly in cli.py must remain importable from smartbackup.cli."""
        import smartbackup.cli as cli_pkg

        required = [
            "app",
            "daemon_app",
            "config_app",
            "main",
            "__version__",
            "console",
            "_is_interactive_tty",
            "_list_available_drives",
            "_list_devices",
            "_show_manifest",
            "_verify_manifest",
            "_resolve_device_target",
            "SmartBackup",
            "FolderSelector",
            "DeviceWatcher",
            "TerminalSpawner",
            "get_device_name",
        ]
        for attr in required:
            assert hasattr(cli_pkg, attr), f"Missing backward-compat export: {attr}"
