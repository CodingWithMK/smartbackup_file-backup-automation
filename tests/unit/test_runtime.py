"""
Unit tests for standalone-binary runtime helpers, frozen-mode command generation,
Windows UTF-8 console reconfiguration, installer scripts, and release workflows.
"""

import io
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import textwrap
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from smartbackup.platform.runtime import (
    build_cli_command,
    ensure_utf8_console,
    is_frozen_binary,
)
from smartbackup.platform.scheduler import SchedulerHelper
from smartbackup.platform.terminal import TerminalSpawner

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestRuntimeHelpers:
    """Tests for frozen-binary detection, CLI argv construction, and UTF-8 console."""

    def test_is_frozen_binary_default_false(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.delattr(sys, "frozen", raising=False)
        assert is_frozen_binary() is False

    def test_is_frozen_binary_true_when_frozen(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        assert is_frozen_binary() is True

    def test_build_cli_command_under_python_interpreter(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.delattr(sys, "frozen", raising=False)
        monkeypatch.setattr(sys, "executable", "/usr/bin/python3")

        assert build_cli_command("watch") == ["/usr/bin/python3", "-m", "smartbackup", "watch"]
        assert build_cli_command() == ["/usr/bin/python3", "-m", "smartbackup"]

    def test_build_cli_command_under_frozen_binary(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "executable", "/home/user/.local/bin/smartbackup")

        assert build_cli_command("watch") == ["/home/user/.local/bin/smartbackup", "watch"]
        assert build_cli_command() == ["/home/user/.local/bin/smartbackup"]

    def test_build_cli_command_explicit_python_exe_overrides_frozen(
        self, monkeypatch: pytest.MonkeyPatch
    ):
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        assert build_cli_command("watch", python_exe="python3") == [
            "python3",
            "-m",
            "smartbackup",
            "watch",
        ]

    def test_ensure_utf8_console_reconfigures_non_utf8_streams(
        self, monkeypatch: pytest.MonkeyPatch
    ):
        class FakeStream:
            encoding = "cp1252"

            def __init__(self) -> None:
                self.reconfigured: list[tuple[str, str]] = []

            def reconfigure(self, *, encoding: str, errors: str) -> None:
                self.reconfigured.append((encoding, errors))

        fake_out = FakeStream()
        fake_err = FakeStream()
        monkeypatch.setattr(sys, "stdout", fake_out)
        monkeypatch.setattr(sys, "stderr", fake_err)

        ensure_utf8_console()

        assert fake_out.reconfigured == [("utf-8", "replace")]
        assert fake_err.reconfigured == [("utf-8", "replace")]

    def test_ensure_utf8_console_noop_on_utf8_or_stringio(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(sys, "stdout", io.StringIO())
        monkeypatch.setattr(sys, "stderr", io.StringIO())
        ensure_utf8_console()  # Must not raise


class TestFrozenBinaryIntegration:
    """Ensure TerminalSpawner and SchedulerHelper omit `-m smartbackup` when frozen."""

    def test_terminal_spawner_frozen_windows_omits_dash_m(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "executable", r"C:\Apps\smartbackup.exe")
        spawner = TerminalSpawner()

        with (
            patch("platform.system", return_value="Windows"),
            patch.object(spawner, "is_headless", return_value=False),
            patch(
                "shutil.which", side_effect=lambda x: r"C:\Windows\wt.exe" if "wt" in x else None
            ),
            patch("subprocess.Popen") as mock_popen,
        ):
            assert spawner.spawn_prompt(Path("E:/")) is True
            cmd = mock_popen.call_args[0][0]
            assert r"C:\Apps\smartbackup.exe" in cmd
            assert "-m" not in cmd
            assert "--prompt" in cmd

    def test_scheduler_daemon_install_frozen_linux_omits_dash_m(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "executable", "/home/alice/.local/bin/smartbackup")
        fake_service = tmp_path / "smartbackup-watcher.service"
        mock_res = MagicMock(returncode=0)

        with (
            patch("platform.system", return_value="Linux"),
            patch.object(SchedulerHelper, "_get_linux_service_path", return_value=fake_service),
            patch("subprocess.run", return_value=mock_res),
        ):
            success, _ = SchedulerHelper.install_daemon_service()
            assert success is True
            content = fake_service.read_text(encoding="utf-8")
            assert "ExecStart=/home/alice/.local/bin/smartbackup watch" in content
            assert "-m smartbackup" not in content

    def test_scheduler_daemon_install_frozen_macos_omits_dash_m(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "executable", "/Users/alice/.local/bin/smartbackup")
        fake_plist = tmp_path / "com.smartbackup.watcher.plist"
        mock_res = MagicMock(returncode=0)

        with (
            patch("platform.system", return_value="Darwin"),
            patch.object(SchedulerHelper, "_get_macos_plist_path", return_value=fake_plist),
            patch("subprocess.run", return_value=mock_res),
        ):
            success, _ = SchedulerHelper.install_daemon_service()
            assert success is True
            content = fake_plist.read_text(encoding="utf-8")
            assert "<string>/Users/alice/.local/bin/smartbackup</string>" in content
            assert "<string>watch</string>" in content
            assert "<string>-m</string>" not in content


class TestReleaseArtifactsAndInstallers:
    """Contract and syntax checks for CI workflows and blank-machine installer scripts."""

    def test_workflows_exist_and_target_all_three_evergreen_runners(self):
        ci_yml = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        release_yml = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(
            encoding="utf-8"
        )

        for content in (ci_yml, release_yml):
            assert "ubuntu-latest" in content
            assert "macos-latest" in content
            assert "windows-latest" in content

        assert '"chore/**"' in ci_yml
        assert "PyInstaller" in release_yml
        assert "SHA256SUMS.txt" in release_yml
        assert "workflow_dispatch" in release_yml
        assert "scripts/install.sh" in release_yml
        assert "scripts/install.ps1" in release_yml
        assert "PEP440_VERSION" in release_yml
        assert "prerelease: ${{ needs.verify.outputs.prerelease == 'true' }}" in release_yml

    def test_release_yml_matrix_defines_five_unique_platform_arch_targets(self):
        release_yml = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(
            encoding="utf-8"
        )
        assert "architecture: ${{ matrix.python_arch }}" in release_yml

        entry_pattern = re.compile(
            r"-\s+os:\s*(?P<os>\S+)\n"
            r"\s+platform:\s*(?P<platform>\S+)\n"
            r"\s+arch:\s*(?P<arch>\S+)\n"
            r"\s+python_arch:\s*(?P<python_arch>\S+)\n"
            r'\s+ext:\s*"(?P<ext>[^"]*)"'
        )
        entries = [m.groupdict() for m in entry_pattern.finditer(release_yml)]
        assert entries == [
            {
                "os": "ubuntu-latest",
                "platform": "linux",
                "arch": "x86_64",
                "python_arch": "x64",
                "ext": "",
            },
            {
                "os": "macos-latest",
                "platform": "macos",
                "arch": "arm64",
                "python_arch": "arm64",
                "ext": "",
            },
            {
                "os": "macos-15-intel",
                "platform": "macos",
                "arch": "x86_64",
                "python_arch": "x64",
                "ext": "",
            },
            {
                "os": "windows-latest",
                "platform": "windows",
                "arch": "x86_64",
                "python_arch": "x64",
                "ext": ".exe",
            },
            {
                "os": "windows-11-arm",
                "platform": "windows",
                "arch": "arm64",
                "python_arch": "arm64",
                "ext": ".exe",
            },
        ]

        asset_names = [f"smartbackup-{e['platform']}-{e['arch']}{e['ext']}" for e in entries]
        assert len(set(asset_names)) == 5
        assert asset_names == [
            "smartbackup-linux-x86_64",
            "smartbackup-macos-arm64",
            "smartbackup-macos-x86_64",
            "smartbackup-windows-x86_64.exe",
            "smartbackup-windows-arm64.exe",
        ]

    @pytest.mark.parametrize(
        ("plat", "raw_machine", "expected_arch"),
        [
            ("linux", "x86_64", "x86_64"),
            ("macos", "arm64", "arm64"),
            ("macos", "x86_64", "x86_64"),
            ("windows", "AMD64", "x86_64"),
            ("windows", "ARM64", "arm64"),
        ],
    )
    def test_release_yml_target_arch_resolution(
        self, plat: str, raw_machine: str, expected_arch: str
    ):
        release_yml = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(
            encoding="utf-8"
        )
        match = re.search(
            r'ARCH="\$\(python - <<\'PY\'\n(.*?)\n\s*PY\n',
            release_yml,
            re.DOTALL,
        )
        assert match is not None, "Target arch resolution snippet not found in release.yml"
        snippet = textwrap.dedent(match.group(1))

        proc = subprocess.run(
            [sys.executable, "-c", snippet],
            env={
                **os.environ,
                "PLATFORM": plat,
                "EXPECTED_ARCH": expected_arch,
                "RAW_MACHINE": raw_machine,
            },
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode == 0, proc.stderr
        assert proc.stdout.strip() == expected_arch

    @pytest.mark.parametrize(
        ("plat", "raw_machine", "expected_arch", "expected_error"),
        [
            ("windows", "AMD64", "arm64", "Architecture mismatch"),
            ("macos", "arm64", "x86_64", "Architecture mismatch"),
            ("windows", "x86", "x86_64", "Unsupported runner/Python architecture"),
        ],
    )
    def test_release_yml_target_arch_rejects_mismatch_or_unsupported(
        self, plat: str, raw_machine: str, expected_arch: str, expected_error: str
    ):
        release_yml = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(
            encoding="utf-8"
        )
        match = re.search(
            r'ARCH="\$\(python - <<\'PY\'\n(.*?)\n\s*PY\n',
            release_yml,
            re.DOTALL,
        )
        assert match is not None
        snippet = textwrap.dedent(match.group(1))

        proc = subprocess.run(
            [sys.executable, "-c", snippet],
            env={
                **os.environ,
                "PLATFORM": plat,
                "EXPECTED_ARCH": expected_arch,
                "RAW_MACHINE": raw_machine,
            },
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode != 0
        assert expected_error in proc.stderr

    @staticmethod
    def _build_synthetic_binary(plat: str, arch: str) -> bytes:
        if plat == "windows":
            pe_offset = 0x40
            machine = {"x86_64": 0x8664, "arm64": 0xAA64}[arch]
            header = bytearray(pe_offset + 6)
            header[0:2] = b"MZ"
            struct.pack_into("<I", header, 0x3C, pe_offset)
            header[pe_offset : pe_offset + 4] = b"PE\x00\x00"
            struct.pack_into("<H", header, pe_offset + 4, machine)
            return bytes(header)
        if plat == "macos":
            cputype = {"x86_64": 0x01000007, "arm64": 0x0100000C}[arch]
            return struct.pack("<II", 0xFEEDFACF, cputype)
        if plat == "linux":
            e_machine = {"x86_64": 0x003E, "aarch64": 0x00B7}[arch]
            header = bytearray(20)
            header[0:4] = b"\x7fELF"
            header[5] = 1  # little-endian
            struct.pack_into("<H", header, 18, e_machine)
            return bytes(header)
        raise ValueError(f"Unsupported synthetic platform: {plat}")

    @pytest.mark.parametrize(
        ("plat", "actual_arch", "expected_arch", "should_pass"),
        [
            ("windows", "x86_64", "x86_64", True),
            ("windows", "arm64", "arm64", True),
            ("windows", "x86_64", "arm64", False),
            ("macos", "x86_64", "x86_64", True),
            ("macos", "arm64", "arm64", True),
            ("macos", "arm64", "x86_64", False),
            ("linux", "x86_64", "x86_64", True),
            ("linux", "aarch64", "aarch64", True),
            ("linux", "x86_64", "aarch64", False),
        ],
    )
    def test_release_yml_binary_header_verification(
        self,
        tmp_path: Path,
        plat: str,
        actual_arch: str,
        expected_arch: str,
        should_pass: bool,
    ):
        release_yml = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(
            encoding="utf-8"
        )
        match = re.search(
            r"- name: Verify binary architecture.*?python - <<'PY'\n(.*?)\n\s*PY",
            release_yml,
            re.DOTALL,
        )
        assert match is not None, "Verify binary architecture snippet not found in release.yml"
        snippet = textwrap.dedent(match.group(1))

        fake_bin = tmp_path / f"smartbackup-{plat}-{actual_arch}"
        fake_bin.write_bytes(self._build_synthetic_binary(plat, actual_arch))

        proc = subprocess.run(
            [sys.executable, "-c", snippet],
            env={
                **os.environ,
                "PLATFORM": plat,
                "EXPECTED_ARCH": expected_arch,
                "BINARY_PATH": str(fake_bin),
            },
            capture_output=True,
            text=True,
            timeout=15,
        )
        if should_pass:
            assert proc.returncode == 0, proc.stderr
            assert f"-> {expected_arch}" in proc.stdout
        else:
            assert proc.returncode != 0
            assert "Binary architecture mismatch" in proc.stderr

    @pytest.mark.parametrize(
        ("tag", "expected"),
        [
            ("v0.9.0", "0.9.0"),
            ("v0.9.0-rc.1", "0.9.0rc1"),
            ("v0.9.0-rc.2", "0.9.0rc2"),
            ("v0.9.0-rc1", "0.9.0rc1"),
            ("v1.0.0-alpha.2", "1.0.0a2"),
            ("v1.0.0-beta.3", "1.0.0b3"),
        ],
    )
    def test_release_yml_pep440_tag_normalization(self, tag: str, expected: str):
        release_yml = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(
            encoding="utf-8"
        )
        match = re.search(
            r"PEP440_VERSION=\"\$\(TAG=\"\$TAG\" python3 - <<'PY'\n(.*?)\n\s*PY\n",
            release_yml,
            re.DOTALL,
        )
        assert match is not None, "PEP440 normalization snippet not found in release.yml"
        snippet = textwrap.dedent(match.group(1))

        proc = subprocess.run(
            [sys.executable, "-c", snippet],
            env={**os.environ, "TAG": tag},
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode == 0, proc.stderr
        assert proc.stdout.strip() == expected

    def test_release_yml_pep440_rejects_malformed_tag(self):
        release_yml = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(
            encoding="utf-8"
        )
        match = re.search(
            r"PEP440_VERSION=\"\$\(TAG=\"\$TAG\" python3 - <<'PY'\n(.*?)\n\s*PY\n",
            release_yml,
            re.DOTALL,
        )
        assert match is not None
        snippet = textwrap.dedent(match.group(1))

        proc = subprocess.run(
            [sys.executable, "-c", snippet],
            env={**os.environ, "TAG": "v0.9.0-invalid"},
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode != 0
        assert "Unsupported release tag format" in proc.stderr

    def test_install_sh_contract(self):
        script = REPO_ROOT / "scripts" / "install.sh"
        content = script.read_text(encoding="utf-8")

        assert content.startswith("#!/bin/sh\n")
        assert "CodingWithMK/smartbackup_file-backup-automation" in content
        assert "SMARTBACKUP_VERSION" in content
        assert ".local/bin" in content
        assert "SHA256SUMS.txt" in content
        assert "/releases/download/" in content
        assert "Verified SHA-256 checksum" in content

        if shutil.which("sh"):
            syntax = subprocess.run(
                ["sh", "-n", str(script)],
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert syntax.returncode == 0, syntax.stderr

            # Verify detect_os and detect_arch resolution for macOS Intel/ARM64 and Linux x86_64
            stripped = content.replace('main "$@"', "")
            for uname_s, uname_m, expected_asset in [
                ("Darwin", "x86_64", "smartbackup-macos-x86_64"),
                ("Darwin", "arm64", "smartbackup-macos-arm64"),
                ("Linux", "x86_64", "smartbackup-linux-x86_64"),
            ]:
                probe = (
                    f"{stripped}\n"
                    f'uname() {{ if [ "$1" = "-s" ]; then printf "{uname_s}"; '
                    f'else printf "{uname_m}"; fi; }}\n'
                    'os="$(detect_os)"\n'
                    'arch="$(detect_arch "$os")"\n'
                    'printf "smartbackup-%s-%s" "$os" "$arch"\n'
                )
                proc = subprocess.run(
                    ["sh", "-c", probe],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                assert proc.returncode == 0, proc.stderr
                assert proc.stdout.strip() == expected_asset

    def test_install_ps1_contract_and_syntax(self):
        script = REPO_ROOT / "scripts" / "install.ps1"
        content = script.read_text(encoding="utf-8")

        assert '$ErrorActionPreference = "Stop"' in content
        assert "CodingWithMK/smartbackup_file-backup-automation" in content
        assert "Resolve-ReleaseAssetName" in content
        assert "$AssetName = Resolve-ReleaseAssetName" in content
        assert '$AssetName = "smartbackup-windows-x86_64.exe"' not in content
        assert "$Asset =" not in content
        assert "smartbackup-windows-x86_64.exe" in content
        assert "smartbackup-windows-arm64.exe" in content
        assert "PROCESSOR_ARCHITEW6432" in content
        assert "PROCESSOR_ARCHITECTURE" in content
        assert "RuntimeInformation" in content
        assert "SMARTBACKUP_VERSION" in content
        assert "SHA256SUMS.txt" in content
        assert "/releases/download/" in content
        assert "Verified SHA-256 checksum" in content

        ps_exe = (
            "powershell"
            if platform.system() == "Windows"
            else (shutil.which("pwsh") or None)
        )
        if ps_exe:
            ps_check = (
                "$errors = $null; "
                f"[void][System.Management.Automation.Language.Parser]::ParseFile('{script}', [ref]$null, [ref]$errors); "
                "if ($errors.Count -gt 0) { $errors | ForEach-Object { Write-Error $_.Message }; exit 1 }"
            )
            proc = subprocess.run(
                [ps_exe, "-NoProfile", "-Command", ps_check],
                capture_output=True,
                text=True,
                timeout=30,
            )
            assert proc.returncode == 0, proc.stderr
