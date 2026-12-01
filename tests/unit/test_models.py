"""
Unit tests for core data models (FileAction, FileInfo, BackupResult).
"""

from datetime import datetime, timedelta
from pathlib import Path

from smartbackup.models import BackupResult, FileAction, FileInfo


class TestFileAction:
    """Tests for FileAction enum."""

    def test_all_actions_exist(self):
        """All expected file actions should exist."""
        assert FileAction.COPIED
        assert FileAction.UPDATED
        assert FileAction.SKIPPED
        assert FileAction.DELETED
        assert FileAction.ERROR


class TestFileInfo:
    """Tests for FileInfo dataclass."""

    def test_file_info_creation(self, tmp_path: Path):
        """FileInfo should be creatable with required fields."""
        path = tmp_path / "test.txt"
        info = FileInfo(
            path=path,
            relative_path=Path("test.txt"),
            size=100,
            mtime=1234567890.0,
        )

        assert info.path == path
        assert info.relative_path == Path("test.txt")
        assert info.size == 100
        assert info.mtime == 1234567890.0
        assert info.file_hash is None

    def test_file_info_with_hash(self, tmp_path: Path):
        """FileInfo should accept optional hash."""
        info = FileInfo(
            path=tmp_path / "test.txt",
            relative_path=Path("test.txt"),
            size=100,
            mtime=1234567890.0,
            file_hash="abc123",
        )

        assert info.file_hash == "abc123"

    def test_needs_update_different_size(self, tmp_path: Path):
        """File needs update if size differs."""
        source = FileInfo(
            path=tmp_path / "src.txt",
            relative_path=Path("test.txt"),
            size=200,
            mtime=1234567890.0,
        )
        backup = FileInfo(
            path=tmp_path / "bak.txt",
            relative_path=Path("test.txt"),
            size=100,
            mtime=1234567890.0,
        )

        assert source.needs_update(backup) is True

    def test_needs_update_newer_mtime(self, tmp_path: Path):
        """File needs update if source is newer."""
        source = FileInfo(
            path=tmp_path / "src.txt",
            relative_path=Path("test.txt"),
            size=100,
            mtime=1234567900.0,
        )
        backup = FileInfo(
            path=tmp_path / "bak.txt",
            relative_path=Path("test.txt"),
            size=100,
            mtime=1234567890.0,
        )

        assert source.needs_update(backup) is True

    def test_needs_update_backward_mtime(self) -> None:
        """FileInfo.needs_update() should detect backward mtime changes."""
        source = FileInfo(
            path=Path("/src.txt"),
            relative_path=Path("test.txt"),
            size=100,
            mtime=1000.0,
        )
        backup = FileInfo(
            path=Path("/bak.txt"),
            relative_path=Path("test.txt"),
            size=100,
            mtime=2000.0,
        )

        assert source.needs_update(backup) is True

    def test_needs_update_same_file(self, tmp_path: Path):
        """File does not need update if same size and mtime."""
        source = FileInfo(
            path=tmp_path / "src.txt",
            relative_path=Path("test.txt"),
            size=100,
            mtime=1234567890.0,
        )
        backup = FileInfo(
            path=tmp_path / "bak.txt",
            relative_path=Path("test.txt"),
            size=100,
            mtime=1234567890.0,
        )

        assert source.needs_update(backup) is False

    def test_needs_update_different_hash(self, tmp_path: Path):
        """File needs update if hash differs (when using hash)."""
        source = FileInfo(
            path=tmp_path / "src.txt",
            relative_path=Path("test.txt"),
            size=100,
            mtime=1234567890.0,
            file_hash="abc123",
        )
        backup = FileInfo(
            path=tmp_path / "bak.txt",
            relative_path=Path("test.txt"),
            size=100,
            mtime=1234567890.0,
            file_hash="def456",
        )

        assert source.needs_update(backup, use_hash=True) is True

    def test_needs_update_same_hash(self, tmp_path: Path):
        """File does not need update if hash is same."""
        source = FileInfo(
            path=tmp_path / "src.txt",
            relative_path=Path("test.txt"),
            size=100,
            mtime=1234567890.0,
            file_hash="abc123",
        )
        backup = FileInfo(
            path=tmp_path / "bak.txt",
            relative_path=Path("test.txt"),
            size=100,
            mtime=1234567890.0,
            file_hash="abc123",
        )

        assert source.needs_update(backup, use_hash=True) is False


class TestBackupResult:
    """Tests for BackupResult dataclass."""

    def test_default_result(self):
        """Default result should have zero counts."""
        result = BackupResult()

        assert result.total_files == 0
        assert result.copied_files == 0
        assert result.updated_files == 0
        assert result.skipped_files == 0
        assert result.deleted_files == 0
        assert result.errors == 0
        assert result.total_size == 0
        assert result.copied_size == 0

    def test_result_with_values(self):
        """Result should accept initial values."""
        result = BackupResult(
            total_files=100,
            copied_files=50,
            updated_files=10,
            errors=2,
        )

        assert result.total_files == 100
        assert result.copied_files == 50
        assert result.updated_files == 10
        assert result.errors == 2

    def test_duration_without_end_time(self):
        """Duration should work without end_time set."""
        result = BackupResult()
        assert result.duration >= 0

    def test_duration_with_end_time(self):
        """Duration should calculate correctly with end_time."""
        start = datetime.now()
        end = start + timedelta(seconds=10)

        result = BackupResult(start_time=start, end_time=end)
        assert result.duration == 10.0

    def test_speed_mbps_zero_duration(self):
        """Speed should be 0 when duration is 0."""
        start = datetime.now()
        result = BackupResult(
            start_time=start,
            end_time=start,
            copied_size=1024 * 1024,
        )

        assert result.speed_mbps == 0.0

    def test_speed_mbps_calculation(self):
        """Speed should calculate correctly."""
        start = datetime.now()
        end = start + timedelta(seconds=2)

        result = BackupResult(
            start_time=start,
            end_time=end,
            copied_size=2 * 1024 * 1024,
        )

        assert result.speed_mbps == 1.0

    def test_file_actions_list(self):
        """File actions should be trackable."""
        result = BackupResult()

        result.file_actions.append((Path("test.txt"), FileAction.COPIED, "OK"))
        result.file_actions.append((Path("other.txt"), FileAction.ERROR, "Failed"))

        assert len(result.file_actions) == 2
        assert result.file_actions[0][1] == FileAction.COPIED
        assert result.file_actions[1][1] == FileAction.ERROR

    def test_monotonic_duration_immune_to_wall_clock_jump(self, monkeypatch):
        """Duration must use time.monotonic() and ignore backward DST/NTP wall-clock jumps (Q12c)."""
        import smartbackup.models as models_mod

        ticks = iter([100.0, 103.5, 110.0])
        monkeypatch.setattr(models_mod.time, "monotonic", lambda: next(ticks))

        wall_start = datetime(2026, 11, 1, 2, 0, 0)
        wall_jumped_back = datetime(2026, 11, 1, 1, 0, 0)  # DST fallback (-1 hour)

        result = BackupResult(start_time=wall_start)
        assert result.duration == 3.5

        # Calling finish() freezes duration_seconds via monotonic clock even if wall clock went backward
        monkeypatch.setattr(
            models_mod,
            "datetime",
            type("FakeDateTime", (), {"now": staticmethod(lambda: wall_jumped_back)}),
        )
        result.finish()

        assert result.end_time == wall_jumped_back
        assert result.duration_seconds == 10.0
        assert result.duration == 10.0

    def test_finish_freezes_duration_across_subsequent_ticks(self, monkeypatch):
        """Once finish() is called, further monotonic ticks must not drift duration (Q12c)."""
        import smartbackup.models as models_mod

        ticks = iter([50.0, 52.25, 999.0])
        monkeypatch.setattr(models_mod.time, "monotonic", lambda: next(ticks))

        result = BackupResult()
        result.finish()

        assert result.duration_seconds == 2.25
        assert result.duration == 2.25

    def test_explicit_negative_wall_clock_clamped_to_zero(self):
        """Explicit start_time > end_time without monotonic finish clamps to 0.0 (Q12c)."""
        start = datetime(2026, 11, 1, 2, 0, 0)
        end = start - timedelta(minutes=30)
        result = BackupResult(start_time=start, end_time=end)
        assert result.duration == 0.0
        assert result.speed_mbps == 0.0
