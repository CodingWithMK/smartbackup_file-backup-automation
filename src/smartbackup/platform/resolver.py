"""
PathResolver - Cross-platform path resolution.
"""

import os
import platform
import shutil
from pathlib import Path


class PathResolver:
    """
    Cross-Platform Path Resolution.

    Automatically detects:
    - Documents folder on all operating systems
    - External storage media
    - Different drives (Windows) / mount points (Unix)
    """

    @staticmethod
    def get_documents_path() -> Path:
        """Determines the Documents folder in a platform-independent way."""
        system = platform.system()

        if system == "Windows":
            # Try to use Shell Folders
            try:
                import winreg

                key = winreg.OpenKey(  # type: ignore[attr-defined]
                    winreg.HKEY_CURRENT_USER,  # type: ignore[attr-defined]
                    r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders",
                )
                documents, _ = winreg.QueryValueEx(key, "Personal")  # type: ignore[attr-defined]
                winreg.CloseKey(key)  # type: ignore[attr-defined]
                return Path(documents)
            except Exception:
                pass

            # Fallback
            return Path.home() / "Documents"

        elif system == "Darwin":  # macOS
            return Path.home() / "Documents"

        else:  # Linux and others
            # Check XDG configuration
            xdg_docs = os.environ.get("XDG_DOCUMENTS_DIR")
            if xdg_docs:
                return Path(xdg_docs)

            # Try to read user-dirs.dirs
            user_dirs = Path.home() / ".config" / "user-dirs.dirs"
            if user_dirs.exists():
                try:
                    with open(user_dirs) as f:
                        for line in f:
                            if line.startswith("XDG_DOCUMENTS_DIR"):
                                path = line.split("=")[1].strip().strip('"')
                                path = path.replace("$HOME", str(Path.home()))
                                return Path(path)
                except Exception:
                    pass

            # Fallbacks for different languages
            for name in ["Documents", "Dokumente", "documents"]:
                candidate = Path.home() / name
                if candidate.exists():
                    return candidate

            return Path.home() / "Documents"

    @staticmethod
    def find_external_drives() -> list[tuple[Path, str, int]]:
        """
        Finds all external storage media.

        Returns:
            List of tuples (path, label, free space in bytes)
        """
        drives: list[tuple[Path, str, int]] = []
        system = platform.system()

        if system == "Windows":
            drives = PathResolver._find_windows_drives()
        elif system == "Darwin":
            drives = PathResolver._find_macos_drives()
        else:
            drives = PathResolver._find_linux_drives()

        return drives

    @staticmethod
    def _find_windows_drives() -> list[tuple[Path, str, int]]:
        """Finds external drives on Windows."""
        drives: list[tuple[Path, str, int]] = []
        system_drive = os.environ.get("SystemDrive", "C:").rstrip(":\\").upper()
        home_drive = Path.home().drive.rstrip(":\\").upper()
        ignored = {system_drive, home_drive, "A", "B"}

        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]

            bitmask = kernel32.GetLogicalDrives()
            for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                bit = ord(letter) - ord("A")
                if not (bitmask & (1 << bit)) or letter in ignored:
                    continue

                drive_path = Path(f"{letter}:\\")
                try:
                    drive_type = kernel32.GetDriveTypeW(str(drive_path))

                    # 2 = Removable, 3 = Fixed (external USB drives)
                    if drive_type in (2, 3) and drive_path.exists():
                        try:
                            # Check disk usage
                            _, _, free = shutil.disk_usage(drive_path)

                            # Query volume label
                            buffer = ctypes.create_unicode_buffer(261)
                            res = kernel32.GetVolumeInformationW(
                                str(drive_path),
                                buffer,
                                261,
                                None,
                                None,
                                None,
                                None,
                                0,
                            )
                            if isinstance(res, str) and res:
                                label = res
                            else:
                                label = buffer.value or f"Drive {letter}"

                            drives.append((drive_path, label, free))
                        except Exception:
                            pass
                except Exception:
                    pass

        except Exception:
            pass

        # If drives is still empty or an exception occurs, provide a resilient fallback
        if not drives:
            for letter in "DEFGHIJKLMNOPQRSTUVWXYZ":
                if letter in ignored:
                    continue
                drive_path = Path(f"{letter}:\\")
                try:
                    if drive_path.exists():
                        _, _, free = shutil.disk_usage(drive_path)
                        drives.append((drive_path, f"Drive {letter}", free))
                except Exception:
                    pass

        return drives

    @staticmethod
    def _find_macos_drives() -> list[tuple[Path, str, int]]:
        """Finds external drives on macOS."""
        drives: list[tuple[Path, str, int]] = []
        volumes_path = Path("/Volumes")
        excluded_names = {
            "Macintosh HD",
            "Macintosh HD - Data",
            "Macbook",
            "Macbook - Data",
            ".timemachine",
        }

        if volumes_path.exists():
            for volume in volumes_path.iterdir():
                if (
                    volume.is_dir()
                    and volume.name not in excluded_names
                    and not volume.name.startswith(".")
                ):
                    try:
                        _, _, free = shutil.disk_usage(volume)
                        drives.append((volume, volume.name, free))
                    except Exception:
                        pass

        return drives

    @staticmethod
    def _find_linux_drives() -> list[tuple[Path, str, int]]:
        """Finds external drives on Linux."""
        drives: list[tuple[Path, str, int]] = []

        # Common mount points for external media
        mount_points = [
            Path("/media") / os.environ.get("USER", ""),
            Path("/mnt"),
            Path("/run/media") / os.environ.get("USER", ""),
        ]

        for mount_base in mount_points:
            if mount_base.exists():
                for mount in mount_base.iterdir():
                    if mount.is_dir():
                        try:
                            _, _, free = shutil.disk_usage(mount)
                            drives.append((mount, mount.name, free))
                        except Exception:
                            pass

        return drives
