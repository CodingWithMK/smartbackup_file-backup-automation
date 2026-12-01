"""
Models - Data classes for SmartBackup.
"""

import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from pathlib import Path
from typing import Optional


class FileAction(Enum):
    """Actions that can be applied to files."""

    COPIED = auto()
    UPDATED = auto()
    SKIPPED = auto()
    DELETED = auto()
    ERROR = auto()


@dataclass
class FileInfo:
    """Information about a single file."""

    path: Path
    relative_path: Path
    size: int
    mtime: float
    file_hash: Optional[str] = None
    hash_error: bool = False

    def needs_update(self, other: "FileInfo", use_hash: bool = False) -> bool:
        """Checks if the file needs to be updated."""
        if self.size != other.size:
            return True
        if self.mtime != other.mtime:
            return True
        if use_hash and self.hash_error:
            return True
        if use_hash and self.file_hash and other.file_hash:
            return self.file_hash != other.file_hash
        return False


@dataclass
class SelectionMetadata:
    """Captures the interactive --select session details for logging & manifest audit."""

    command_option: str = "--select"
    source_root: str = ""
    available_folders: list[str] = field(default_factory=list)
    selected_folders: list[str] = field(default_factory=list)
    excluded_folders_count: int = 0
    selected_at: datetime = field(default_factory=datetime.now)
    workflow_steps: list[str] = field(default_factory=list)


@dataclass
class BackupResult:
    """Result of a backup operation."""

    total_files: int = 0
    copied_files: int = 0
    updated_files: int = 0
    skipped_files: int = 0
    deleted_files: int = 0
    errors: int = 0
    total_size: int = 0
    copied_size: int = 0
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    _start_monotonic: float = field(
        default_factory=lambda: time.monotonic(), repr=False, compare=False
    )
    file_actions: list[tuple[Path, FileAction, str]] = field(default_factory=list)
    backup_mode: str = "full"  # "full" or "select"
    selected_folders: list[str] = field(default_factory=list)
    selection_metadata: Optional[SelectionMetadata] = None

    def finish(self) -> None:
        """Record completion wall-clock timestamp and monotonic elapsed duration."""
        self.end_time = datetime.now()
        self.duration_seconds = max(0.0, time.monotonic() - self._start_monotonic)

    @property
    def duration(self) -> float:
        """Duration of the backup in seconds (monotonic when tracked)."""
        if self.duration_seconds is not None:
            return max(0.0, self.duration_seconds)
        if self.end_time is not None:
            return max(0.0, (self.end_time - self.start_time).total_seconds())
        return max(0.0, time.monotonic() - self._start_monotonic)

    @property
    def speed_mbps(self) -> float:
        """Backup speed in MB/s."""
        if self.duration > 0:
            return (self.copied_size / (1024 * 1024)) / self.duration
        return 0.0
