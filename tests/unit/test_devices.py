"""
Unit tests for platform.devices.DeviceDetector.
"""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from smartbackup.platform.devices import DeviceDetector
from smartbackup.platform.resolver import PathResolver
from smartbackup.ui.logger import BackupLogger

GB = 1024**3


class TestDeviceDetectorValidation:
    """Tests for DeviceDetector.validate_device() (F8, Q12d)."""

    def test_validate_device_writable_dir(self, tmp_path: Path):
        detector = DeviceDetector(BackupLogger(verbose=False))
        assert detector.validate_device(tmp_path) is True
        assert not (tmp_path / ".write_test").exists()

    def test_validate_device_missing_dir(self, tmp_path: Path):
        detector = DeviceDetector(BackupLogger(verbose=False))
        assert detector.validate_device(tmp_path / "nonexistent") is False

    def test_validate_device_unwritable_dir(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        def deny_write(self, *args, **kwargs):
            raise PermissionError("read-only")

        monkeypatch.setattr(Path, "write_text", deny_write)
        detector = DeviceDetector(BackupLogger(verbose=False))
        assert detector.validate_device(tmp_path) is False

    def test_validate_device_oserror_on_write(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        def fail_write(self, *args, **kwargs):
            raise OSError("no space left on device")

        monkeypatch.setattr(Path, "write_text", fail_write)
        detector = DeviceDetector(BackupLogger(verbose=False))
        assert detector.validate_device(tmp_path) is False

    def test_validate_device_unlink_failure_returns_false(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        def fail_unlink(self, *args, **kwargs):
            raise PermissionError("cannot remove test file")

        monkeypatch.setattr(Path, "unlink", fail_unlink)
        detector = DeviceDetector(BackupLogger(verbose=False))
        assert detector.validate_device(tmp_path) is False


class TestDeviceDetectorDiscovery:
    """Tests for DeviceDetector.find_backup_device() (Q12d)."""

    def test_returns_none_when_no_external_drives_found(
        self, monkeypatch: pytest.MonkeyPatch
    ):
        monkeypatch.setattr(PathResolver, "find_external_drives", staticmethod(lambda: []))
        logger = MagicMock(spec=BackupLogger)

        detector = DeviceDetector(logger)
        assert detector.find_backup_device() is None
        logger.warning.assert_called_once()
        assert "No external storage medium found" in logger.warning.call_args[0][0]

    def test_returns_none_when_no_drive_meets_required_space(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        small_drive = tmp_path / "SmallUSB"
        monkeypatch.setattr(
            PathResolver,
            "find_external_drives",
            staticmethod(lambda: [(small_drive, "SmallUSB", 1 * GB)]),
        )
        logger = MagicMock(spec=BackupLogger)

        detector = DeviceDetector(logger)
        assert detector.find_backup_device(required_space=5 * GB) is None
        logger.warning.assert_called_once()
        assert "sufficient storage space" in logger.warning.call_args[0][0]

    def test_space_filtering_skips_undersized_and_accepts_exact_boundary(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        tiny = tmp_path / "Tiny"
        exact = tmp_path / "Exact"
        monkeypatch.setattr(
            PathResolver,
            "find_external_drives",
            staticmethod(lambda: [(tiny, "Tiny", 5 * GB - 1), (exact, "Exact", 5 * GB)]),
        )
        logger = MagicMock(spec=BackupLogger)

        detector = DeviceDetector(logger)
        selected = detector.find_backup_device(required_space=5 * GB)
        assert selected == exact
        logger.success.assert_called_once()
        assert "Exact" in logger.success.call_args[0][0]

    def test_preferred_label_matches_case_insensitively_across_multiple_drives(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        first = tmp_path / "MediaDrive"
        preferred = tmp_path / "BackupSSD"
        monkeypatch.setattr(
            PathResolver,
            "find_external_drives",
            staticmethod(
                lambda: [
                    (first, "MediaDrive", 500 * GB),
                    (preferred, "BackupSSD", 250 * GB),
                ]
            ),
        )
        logger = MagicMock(spec=BackupLogger)

        detector = DeviceDetector(logger)
        selected = detector.find_backup_device(
            required_space=10 * GB, preferred_label="backupssd"
        )
        assert selected == preferred
        logger.success.assert_called_once()
        assert "Preferred drive found: BackupSSD" in logger.success.call_args[0][0]

    def test_preferred_drive_ignored_if_insufficient_space(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        preferred_full = tmp_path / "BackupSSD"
        other_spacious = tmp_path / "SpareDrive"
        monkeypatch.setattr(
            PathResolver,
            "find_external_drives",
            staticmethod(
                lambda: [
                    (preferred_full, "BackupSSD", 1 * GB),
                    (other_spacious, "SpareDrive", 100 * GB),
                ]
            ),
        )
        logger = MagicMock(spec=BackupLogger)

        detector = DeviceDetector(logger)
        selected = detector.find_backup_device(
            required_space=20 * GB, preferred_label="BackupSSD"
        )
        assert selected == other_spacious

    def test_single_suitable_drive_selected_directly(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        only_drive = tmp_path / "WorkUSB"
        monkeypatch.setattr(
            PathResolver,
            "find_external_drives",
            staticmethod(lambda: [(only_drive, "WorkUSB", 64 * GB)]),
        )
        logger = MagicMock(spec=BackupLogger)

        detector = DeviceDetector(logger)
        selected = detector.find_backup_device(required_space=1 * GB)
        assert selected == only_drive
        logger.success.assert_called_once()
        assert "External medium found: WorkUSB" in logger.success.call_args[0][0]

    def test_multiple_suitable_drives_lists_options_and_auto_selects_first(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
    ):
        drive_a = tmp_path / "DriveA"
        drive_b = tmp_path / "DriveB"
        monkeypatch.setattr(
            PathResolver,
            "find_external_drives",
            staticmethod(
                lambda: [
                    (drive_a, "DriveA", 128 * GB),
                    (drive_b, "DriveB", 256 * GB),
                ]
            ),
        )
        logger = MagicMock(spec=BackupLogger)

        detector = DeviceDetector(logger)
        selected = detector.find_backup_device(
            required_space=10 * GB, preferred_label="NonExistentLabel"
        )

        assert selected == drive_a
        out = capsys.readouterr().out
        assert "[1] DriveA" in out
        assert "[2] DriveB" in out
        info_msgs = [call.args[0] for call in logger.info.call_args_list]
        assert any("Multiple external media found" in msg for msg in info_msgs)
        assert any("Automatic selection: DriveA" in msg for msg in info_msgs)
