"""
CLI - Modular Typer command line interface package for SmartBackup.

Re-exports the public CLI entry points, Typer apps, helpers, and patched
collaborators so callers importing ``smartbackup.cli`` remain 100% compatible
with the former single-file module.
"""

from smartbackup._version import __version__
from smartbackup.backup import SmartBackup
from smartbackup.cli.app import (
    _is_interactive_tty,
    _version_callback,
    app,
    config_app,
    daemon_app,
    main,
)
from smartbackup.cli.backup import (
    _list_available_drives,
    _list_devices,
    _resolve_device_target,
    _show_manifest,
    _verify_manifest,
    backup_cmd,
)
from smartbackup.cli.compress import _handle_compress, compress_cmd
from smartbackup.cli.config import (
    _CONFIG_KEYS,
    _reject_unknown_config_key,
    config_exclude_cmd,
    config_get_cmd,
    config_list_cmd,
    config_set_cmd,
    config_unexclude_cmd,
    config_unset_cmd,
)
from smartbackup.cli.daemon import (
    _handle_watch,
    daemon_clear_state_cmd,
    daemon_install_cmd,
    daemon_status_cmd,
    daemon_uninstall_cmd,
    schedule_cmd,
    watch_cmd,
)
from smartbackup.cli.restore import _handle_restore, restore_cmd
from smartbackup.config import ConfigManager
from smartbackup.platform.identity import get_device_name
from smartbackup.platform.resolver import PathResolver
from smartbackup.platform.scheduler import SchedulerHelper
from smartbackup.platform.terminal import TerminalSpawner
from smartbackup.platform.watcher import DeviceWatcher
from smartbackup.ui.colors import console
from smartbackup.ui.selector import FolderSelector

__all__ = [
    "__version__",
    "app",
    "daemon_app",
    "config_app",
    "console",
    "main",
    "_is_interactive_tty",
    "_version_callback",
    "_resolve_device_target",
    "_list_devices",
    "_list_available_drives",
    "_show_manifest",
    "_verify_manifest",
    "backup_cmd",
    "restore_cmd",
    "_handle_restore",
    "compress_cmd",
    "_handle_compress",
    "watch_cmd",
    "_handle_watch",
    "daemon_install_cmd",
    "daemon_uninstall_cmd",
    "daemon_status_cmd",
    "daemon_clear_state_cmd",
    "schedule_cmd",
    "_CONFIG_KEYS",
    "_reject_unknown_config_key",
    "config_list_cmd",
    "config_get_cmd",
    "config_set_cmd",
    "config_unset_cmd",
    "config_exclude_cmd",
    "config_unexclude_cmd",
    "SmartBackup",
    "FolderSelector",
    "DeviceWatcher",
    "TerminalSpawner",
    "ConfigManager",
    "PathResolver",
    "SchedulerHelper",
    "get_device_name",
]
