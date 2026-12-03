# SmartBackup Codebase Analysis

> **Version**: 0.9.0  
> **Author**: Muhammed Musab Kaya (@CodingWithMK)  
> **Repository**: [smartbackup_file-backup-automation](https://github.com/CodingWithMK/smartbackup_file-backup-automation)  
> **Language**: Python 3.9+  
> **License**: MIT

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Software Architecture Perspective](#2-software-architecture-perspective)
3. [Software Developer Perspective](#3-software-developer-perspective)
4. [Product Manager Perspective](#4-product-manager-perspective)
5. [Critical Findings & Recommendations](#5-critical-findings--recommendations)
6. [Appendix: Architecture Diagrams](#6-appendix-architecture-diagrams)

---

## 1. Executive Summary

SmartBackup is a cross-platform incremental backup tool for developers that automatically filters out build artifacts (`node_modules`, `venv`, `__pycache__`, `.git`, etc.). It is written in Python 3.9+ with a modular src-layout structure (**37 Python modules**), **564 automated tests** across a 4-layer test suite (`unit`, `integration`, `e2e`, `smoke`), cross-platform CI/CD (`ubuntu-latest`, `macos-latest`, `windows-latest`) running `ruff`, `mypy`, `pytest`, and PyInstaller standalone releases, and depends only on `rich` and `typer` at runtime.

**Health Assessment (v0.9.0 — Quality Hardened)**: All 12 quality, integrity, maintainability, and polish items (`Q1`–`Q12`) tracked in [`PLAN_QUALITY_FIXES.md`](PLAN_QUALITY_FIXES.md) are now resolved — including crash-proof `fnmatch.translate()` exclusions, honest hash failure reporting, corrupt-config backups and atomic saves, legacy migration rollback, non-TTY `EOFError` safety, unified manifest logging, shared device-target resolution, decomposed `BackupEngine.run_backup()` phase helpers, modular `cli/` subpackage, consolidated themed `Console` singleton, monotonic duration tracking, expanded `DeviceDetector` unit tests, and a 3-OS `mypy` static type-checking gate in CI.

---

## 2. Software Architecture Perspective

### 2.1 High-Level Architecture

```
src/smartbackup/                    # 37 modules
├── __init__.py                     # Package exports & public API (115)
├── __main__.py                     # `python -m smartbackup` entry point (8)
├── _version.py                     # Single source of truth: __version__ = "0.9.0" (3)
├── backup.py                       # SmartBackup orchestration class (179)
├── config.py                       # BackupConfig dataclass, ConfigManager (280+)
├── handlers.py                     # Fallback UI & cross-platform desktop notifications (200)
├── models.py                       # FileInfo, FileAction, BackupResult (monotonic duration), SelectionMetadata (102)
├── cli/                            # Modular Typer CLI subpackage (7 files)
│   ├── __init__.py                 # Backward-compatible re-exports & command registration (99)
│   ├── app.py                      # Typer app/daemon_app/config_app, TTY check, main() (75)
│   ├── backup.py                   # Default backup callback, --prompt, --select, manifest/drive inspection (583)
│   ├── restore.py                  # `restore` subcommand & handler (165)
│   ├── compress.py                 # `compress` subcommand & handler (122)
│   ├── daemon.py                   # `watch`, `daemon`, `schedule` subcommands (186)
│   └── config.py                   # `config` subcommand group (183)
├── core/                           # Core backup & restore logic
│   ├── __init__.py                 # Package exports (19)
│   ├── engine.py                   # BackupEngine (decomposed phase helpers), DryRunBackupEngine (784)
│   ├── scanner.py                  # FileScanner (full + include_folders), ExclusionFilter (232)
│   ├── detector.py                 # ChangeDetector with scoped_folders immunity (106)
│   ├── compressor.py               # BackupCompressor (zip/tar.gz) (188)
│   └── restore.py                  # RestoreEngine, ConflictResolution (411)
├── manifest/                       # Dual-backend manifest tracking system
│   ├── __init__.py                 # Package exports (39)
│   ├── base.py                     # Manifest, ManifestEntry, ManifestDiff, SelectiveBackupRecord, ManifestManager ABC (562)
│   ├── factory.py                  # get_manifest_manager, detect_manifest_manager, has_manifest (84)
│   ├── json_manifest.py            # JsonManifestManager (89)
│   └── sqlite_manifest.py          # SqliteManifestManager with selective_backups table (291)
├── platform/                       # Cross-platform abstractions & daemon automation
│   ├── __init__.py                 # Package exports (19)
│   ├── resolver.py                 # PathResolver (documents, Win32/macOS/Linux external drives) (210)
│   ├── devices.py                  # DeviceDetector & unified writability probe (96)
│   ├── identity.py                 # get_device_name(), sanitize_device_name() (40)
│   ├── runtime.py                  # Frozen-binary detection, argv builder, UTF-8 console (43)
│   ├── scheduler.py                # SchedulerHelper (recipes + OS daemon lifecycle) (512)
│   ├── terminal.py                 # TerminalSpawner (wt/cmd/ps, osascript, Linux emulators) (228)
│   └── watcher.py                  # DeviceWatcher, DriveMatcher, DebounceLock (455)
└── ui/                             # User interface
    ├── __init__.py                 # Package exports (7)
    ├── colors.py                   # Rich theme, shared Console, ANSI constants (49)
    ├── logger.py                   # BackupLogger (single-bar Rich progress + log buffer) (289)
    └── selector.py                 # FolderSelector, FolderItem, KeyAction (--select TUI) (432)
```

### 2.2 Dependency Flow

```mermaid
graph TD
    CLI["cli/ (Typer CLI subpackage)"] --> Backup["backup.py (SmartBackup)"]
    CLI --> ConfigMgmt["config.py (ConfigManager)"]
    CLI --> Selector["ui/selector.py (FolderSelector)"]
    CLI --> Watcher["platform/watcher.py (DeviceWatcher)"]
    CLI --> Scheduler["platform/scheduler.py (SchedulerHelper)"]
    CLI --> Restore["core/restore.py (RestoreEngine)"]

    Backup --> Engine["core/engine.py (BackupEngine)"]
    Backup --> Devices["platform/devices.py (DeviceDetector)"]
    Backup --> Fallback["handlers.py (FallbackHandler)"]
    Backup --> Logger["ui/logger.py (BackupLogger)"]
    Backup --> Runtime["platform/runtime.py"]

    Engine --> Scanner["core/scanner.py (FileScanner, ExclusionFilter)"]
    Engine --> Detector["core/detector.py (ChangeDetector)"]
    Engine --> ManifestFactory["manifest/factory.py"]
    Engine --> ManifestBase["manifest/base.py"]
    Engine --> Models["models.py"]
    Engine --> Compressor["core/compressor.py (BackupCompressor)"]
    Engine --> Devices
    Engine --> Logger

    ManifestFactory --> JsonMgr["manifest/json_manifest.py"]
    ManifestFactory --> SqliteMgr["manifest/sqlite_manifest.py"]
    JsonMgr --> ManifestBase
    SqliteMgr --> ManifestBase
    ManifestBase --> Models

    Selector --> Scanner
    Selector --> Models
    Scanner --> Models
    Scanner --> Logger
    Detector --> Models

    Restore --> ManifestFactory
    Restore --> Logger
    Restore --> Models

    Devices --> Resolver["platform/resolver.py"]
    Resolver --> Identity["platform/identity.py"]
    Watcher --> ManifestFactory
    Watcher --> Terminal["platform/terminal.py"]
    Terminal --> Runtime
    Scheduler --> Runtime

    classDef critical fill:#f99,stroke:#600,stroke-width:2px
    classDef core fill:#9cf,stroke:#069,stroke-width:2px
    classDef util fill:#cf9,stroke:#060,stroke-width:1px

    class Engine,Scanner,Detector,ManifestBase,ManifestFactory,JsonMgr,SqliteMgr,Selector core
    class Resolver,Identity,Devices,Scheduler,Terminal,Watcher,Runtime,Compressor util
    class CLI,Backup,Restore critical
```

### 2.3 Architectural Strengths

| Strength | Description | Evidence |
|---|---|---|
| **Clean package separation** | Modular layout (`core/`, `manifest/`, `platform/`, `ui/`) with pure leaf modules (`_version.py`, `models.py`, `runtime.py`, `identity.py`, `resolver.py`) | Clear acyclic layering |
| **Dual manifest backends via Factory + ABC** | `ManifestManager(ABC)` implemented cleanly by both `JsonManifestManager` and `SqliteManifestManager` with auto-detection and live format migration | `manifest/factory.py`, `manifest/sqlite_manifest.py` |
| **Zero-dependency cross-platform TUI** | `--select` interactive folder picker uses only `rich` + stdlib (`msvcrt` / `termios` / `tty` / `select`) with `try...finally` restoration and `cp1252` fallback | `ui/selector.py` |
| **Unselected-folder immunity & root-relative layout** | Scoped backups keep `source_path` at root and enforce `len(parts) < 2 or parts[0] not in scoped_set` across manifests and `ChangeDetector` | `manifest/base.py`, `core/detector.py`, `core/scanner.py` |
| **Global zero-write dry-run** | `DryRunBackupEngine` gates copies, deletions, manifest writes, layout migrations, compression, and log files | `core/engine.py`, `tests/integration/test_dry_run_isolation.py` |
| **Frozen-binary & UTF-8 runtime support** | Single-source `_version.py` + `platform/runtime.py` make scheduler/terminal/CLI work identically under Python and PyInstaller binaries | `platform/runtime.py`, `.github/workflows/release.yml` |
| **Atomic write patterns** | JSON manifests, SQLite databases, archives, and restored files all write to temp files and atomically swap via `replace()` | `json_manifest.py`, `sqlite_manifest.py`, `compressor.py`, `restore.py` |
| **4-layer test pyramid + 3-OS CI** | 564 tests across `unit/`, `integration/`, `e2e/`, `smoke/` with centralized autouse config isolation and live GitHub Actions verification (`ruff`, `mypy`, `pytest`) | `tests/`, `.github/workflows/ci.yml` |

### 2.4 Architectural Weaknesses

*All architectural weaknesses identified at the v0.9.0 baseline (`Q3`–`Q11`: monolithic `cli.py`, 264-line `run_backup()`, multi-console fragmentation, duplicated device-target lookup, manifest stderr bypass, and silent config load errors) have been resolved — see §5.0.*

---

## 3. Software Developer Perspective

### 3.1 Data Flow: End-to-End Backup (Full & `--select`)

```mermaid
sequenceDiagram
    actor User
    participant CLI as cli/
    participant Selector as ui/selector.py
    participant Backup as backup.py
    participant Engine as core/engine.py
    participant Scanner as core/scanner.py
    participant Manifest as manifest/ (JSON or SQLite)
    participant Detector as core/detector.py
    participant FS as Filesystem

    User->>CLI: smartbackup --select [--manifest-format sqlite]
    CLI->>CLI: ensure_utf8_console(), TTY check
    opt --select
        CLI->>Selector: FolderSelector.select()
        Selector-->>CLI: SelectionMetadata (selected_folders, workflow_steps)
    end
    CLI->>Backup: SmartBackup.run(..., selected_folders, selection_metadata)
    Backup->>Backup: Print banner, resolve source/device/drive
    Backup->>Engine: BackupEngine / DryRunBackupEngine.run_backup()

    Engine->>Engine: _validate_paths() [via DeviceDetector.validate_device()]
    Engine->>Scanner: FileScanner.scan(source, include_folders=selected_folders)
    Scanner->>FS: os.scandir() recursive walk
    Scanner->>Scanner: 4-tier ExclusionFilter checks
    Scanner-->>Engine: dict[Path, FileInfo]

    alt Manifest enabled
        Engine->>Manifest: ManifestManager.diff(source_files, manifest, scoped_folders=...)
        Manifest-->>Engine: ManifestDiff (new, modified, deleted within scope)
    else No manifest
        Engine->>Detector: ChangeDetector.detect_changes(..., scoped_folders=...)
        Detector-->>Engine: (new_files, modified_files, deleted_files)
    end

    Engine->>Engine: _copy_files(new + modified) + _delete_files(deleted)
    alt Real Run
        Engine->>Manifest: update_from_backup() + add_selective_backup() + save()
        opt compress_format
            Engine->>Engine: BackupCompressor.compress()
        end
        Engine->>Engine: _write_log_file()
    end

    Engine-->>Backup: BackupResult
    Backup->>Backup: logger.summary(result) + notify_completion(--notify)
    Backup-->>CLI: success=True/False
    CLI-->>User: Exit code 0/1
```

### 3.2 Change Detection & Scoped Immunity Strategies

```mermaid
flowchart TD
    A["Source file scanned<br/>(FileInfo with size, mtime, hash)"] --> B{Manifest exists?}
    B -->|Yes| C["Look up entry in manifest<br/>by relative_path"]
    B -->|No| D["Mark as NEW"]
    C --> E{Entry found?}
    E -->|No| F["Mark as NEW"]
    E -->|Yes| G{Size matches?}
    G -->|No| H["Mark as MODIFIED"]
    G -->|Yes| I{Mtime matches?}
    I -->|No| H
    I -->|Yes| J{Both have hashes?}
    J -->|Yes| K{Hash matches?}
    K -->|No| H
    K -->|Yes| L["Mark as UNCHANGED"]
    J -->|No| L
    D --> M["Build ManifestDiff"]
    F --> M
    H --> M
    L --> M
    M --> N["Evaluate unseen manifest entries"]
    N --> O{"scoped_folders is None OR<br/>(len(parts) >= 2 and parts[0] in scoped)?"}
    O -->|Yes| P["Mark as DELETED"]
    O -->|No| Q["IMMUNE (unselected folder / root file)"]

    style A fill:#e1f5fe
    style P fill:#fff3e0
    style Q fill:#e8f5e9
```

### 3.3 Key Code Snippets to Understand

#### Scoped Manifest Diff (`manifest/base.py`)

Protects unselected folders and loose root files (including a root file that happens to share a selected folder's name):

```python
scoped_set = set(scoped_folders) if scoped_folders is not None else None
for relative_path in manifest.entries:
    if relative_path not in seen_paths:
        if scoped_set is not None:
            parts = Path(relative_path.replace("\\", "/")).parts
            if len(parts) < 2 or parts[0] not in scoped_set:
                continue
        result.deleted_paths.append(relative_path)
```

#### Dual Manifest Factory & Auto-Detection (`manifest/factory.py`)

```python
def detect_manifest_manager(backup_path: Path) -> Optional[ManifestManager]:
    sqlite_mgr = SqliteManifestManager(backup_path)
    if sqlite_mgr.exists():
        return sqlite_mgr
    json_mgr = JsonManifestManager(backup_path)
    if json_mgr.exists():
        return json_mgr
    return None
```

#### Atomic SQLite Save with Dedicated `selective_backups` Table (`manifest/sqlite_manifest.py`)

Writes `metadata`, `files`, and `selective_backups` into a sibling temp database and atomically replaces `.smartbackup_manifest.db` via `os.replace()`. On `load()`, checks `sqlite_master` for `selective_backups` so legacy pre-v0.9.0 databases load cleanly.

#### Zero-Dependency POSIX Escape Disambiguation (`ui/selector.py:68-123`)

```python
old_settings = termios.tcgetattr(fd)
try:
    tty.setcbreak(fd)
    ...
    if ch == "\x1b":
        ready, _, _ = select.select([fd], [], [], 0.05)
        if not ready:
            return KeyAction.CANCEL  # Bare Esc
        # Otherwise decode CSI/SS3 arrow sequence (\x1b[A / \x1b[B)
finally:
    termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
```

### 3.4 Testing Strategy

The test suite has grown from **194 tests (16 flat files)** in v0.5.1 to **564 passing tests (33 test files + `conftest.py`, 9,679 lines)** structured into 4 registered pytest layers:

```
tests/
├── conftest.py          # Shared fixtures + autouse ConfigManager isolation (96 lines)
├── unit/                # 21 files, 6,565 lines (scanner, detector, devices, docs_i18n, selector, JSON/SQLite manifest, runtime, watcher, terminal, scheduler, resolver, restore, etc.)
├── integration/         # 8 files, 1,959 lines (engine, CLI backup/config/daemon/restore, dry-run isolation, SQLite migration, validation exit codes)
├── e2e/                 # 3 files, 593 lines (autodetect E2E, exclusion wiring E2E, selective backup E2E)
└── smoke/               # 1 file, 465 lines (isolated subprocess & SMARTBACKUP_BINARY smoke tests)
```

**Testing strengths (major improvements since v0.5.1)**:
- Windows Win32 drive-detection bitmask decoding & volume-label resolution are now covered by unit tests (`tests/unit/test_resolver.py`, `tests/unit/test_watcher.py`).
- Cross-platform TUI (`termios` restoration, 50ms ESC disambiguation, Windows `msvcrt`, `cp1252` ASCII fallback, Rich markup injection) is deterministically unit-tested (`tests/unit/test_selector.py`).
- Frozen-binary runtime helpers, CI/release workflow contracts, and `install.sh` / `install.ps1` syntax are tested (`tests/unit/test_runtime.py`).
- Localized documentation link, heading-anchor, version, and CLI parity are verified (`tests/unit/test_docs_i18n.py`).
- `DeviceDetector` discovery, space/label filtering, and write/unlink validation are covered by 12 unit tests (`tests/unit/test_devices.py`, `Q12d`).
- Centralized autouse config isolation prevents tests from polluting developer configs.
- Live GitHub Actions runs `ruff`, `mypy src/smartbackup/`, and the full 564-test suite across `ubuntu-latest`, `macos-latest`, and `windows-latest`.

**Remaining testing gaps**:
- No property-based / fuzz testing (e.g., `hypothesis`) for `ExclusionFilter` glob patterns or path edge cases.

---

## 4. Product Manager Perspective

### 4.1 Feature Map

```mermaid
mindmap
  root((SmartBackup v0.9.0))
    Core Backup
      Incremental (JSON & SQLite)
      Selective folders (--select)
      Zero-write dry-run
      Multithreaded copying
      Persisted exclusions
      Per-device subfolders + migration
    Restore
      Full & pattern-filtered restore
      4 conflict strategies (skip/overwrite/newer/rename)
      Manifest info & file list
      Dry-run preview
    Compression & Integrity
      Atomic ZIP & TAR.GZ
      SHA-256 tiered hashing (--hash / --hash-all)
      Manifest verification (--verify)
    Automation & UX
      USB auto-detect watcher (watch)
      OS background daemon (daemon)
      Interactive terminal spawner (--prompt)
      Schedule helper (schedule)
      Desktop notifications (--notify)
      Config CLI (config)
    Delivery
      PyInstaller standalone binaries
      One-line curl / PowerShell installers
      3-OS GitHub Actions CI & Release
```

### 4.2 Target User Personas

| Persona | Use Case | Key Features |
|---|---|---|
| **Solo Developer** | Back up `~/Documents` or pick specific project folders quickly | Zero-config, `--select`, smart filtering, standalone binary |
| **Multi-Device User** | Share one external drive across laptop + desktop with auto-prompt | Per-device subfolders, `--device-name`, `daemon install` |
| **Power User / Large Codebases** | Fast incremental scans over 100K+ files with integrity verification | `--manifest-format sqlite`, `--hash`, `--verify`, compression |
| **Non-Python End User** | Install and run backups on a blank machine without Python | `install.sh` / `install.ps1` standalone binaries |
| **Team / IT Operator** | Standardize exclusions, schedules, and notifications | `config` command group, `schedule`, `--notify` |

### 4.3 Competitive Positioning

| Competitor | SmartBackup Advantage | SmartBackup Disadvantage |
|---|---|---|
| **rsync** | Zero-config, smart dev filtering, `--select` TUI, Rich UI, standalone binary | No SSH / remote sync |
| **rsnapshot** | Automatic filtering, native Windows support, simpler setup | No hardlink retention snapshots |
| **Time Machine** | Cross-platform, inspectable backup layout, SQLite/JSON manifests | No GUI, no encryption yet |
| **BorgBackup** | No repo init, plain-file browsable backups, minimal learning curve | No deduplication or encryption yet |
| **Déjà Dup** | CLI-first, scriptable, USB auto-detect daemon | No cloud backends or encryption yet |

### 4.4 Roadmap Alignment

| Planned Feature | Current Status | Code Evidence |
|---|---|---|
| **SQLite manifest backend** | ✅ **Delivered (v0.8.0)** + `selective_backups` table (v0.9.0) | `manifest/sqlite_manifest.py`, `manifest/factory.py` |
| **Desktop notifications (`--notify`)** | ✅ **Delivered (v0.8.0)** | `handlers.py:97-184` (`osascript`, `notify-send`, PowerShell) |
| **USB watcher, terminal spawner & OS daemon** | ✅ **Delivered (v0.6.0 / v0.7.2)** | `platform/watcher.py`, `platform/terminal.py`, `platform/scheduler.py` |
| **Interactive selective folder backup (`--select`)** | ✅ **Delivered (v0.9.0)** | `ui/selector.py`, `core/scanner.py`, `manifest/base.py` |
| **Standalone binaries & cross-platform CI** | ✅ **Delivered (v0.9.0)** | `platform/runtime.py`, `.github/workflows/`, `scripts/` |
| **Encryption (AES-256 / age)** | ⏳ Not started | No crypto imports anywhere in codebase |
| **Backup profiles** | ⏳ Not started | `ConfigManager` stores flat global keys |
| **Resume interrupted backups** | ⏳ Not started | No mid-run checkpoint/resume mechanism |

---

## 5. Critical Findings & Recommendations

### 5.0 Resolved Since v0.5.1

| Former ID | Finding | Resolution |
|---|---|---|
| **CRIT-1** | Windows drive detection bitmask offset bug (`resolver.py`) | ✅ Fixed in v0.6.2 (`bit = ord(letter) - ord("A"); bitmask & (1 << bit)` + dynamic system-drive exclusion + tests) |
| **MAJ-4** | Duplicate write-test logic & dead `DeviceDetector.validate_device()` | ✅ Fixed in v0.7.2 (`BackupEngine._validate_paths()` delegates to `DeviceDetector.validate_device()`) |
| **Minor** | Unused `ConflictResolution.RENAME` & unreachable `NEWER` | ✅ Fixed in v0.7.0 (`restore --conflict [skip\|overwrite\|newer\|rename]`) |
| **Minor** | Dead `Align` import in `backup.py` | ✅ Fixed (`Align.center(art)` used in `_print_banner()`) |
| **Minor** | Hardcoded `.smartbackup_manifest.json` in `cli.py` | ✅ Fixed in v0.8.0 via `manifest/factory.py` |
| **Wiring** | `--dry-run` mutated manifest & `--exclude` patterns weren't merged | ✅ Fixed in v0.6.1 & hardened to global zero-write `--dry-run` in v0.9.0 |
| **Wiring** | Failed path validation exited `0` | ✅ Fixed in v0.6.3 (`errors += 1` → exit `1`) |
| **Q1 / CRIT-2** | Silent hash failure (`""`) in `_calculate_hash()` / `_hash_file()` | ✅ Fixed (`Optional[str]` returning `None`, `FileInfo.hash_error`, `--verify` error on unreadable files) |
| **Q2 / CRIT-1** | Naive glob-to-regex replacement in `ExclusionFilter` | ✅ Fixed (`fnmatch.translate()` + `re.error` literal-glob fallback) |
| **Q3 / MAJ-5** | `ConfigManager.load()` silently returning `{}` & non-atomic `save()` | ✅ Fixed (visible warning on corrupt/non-dict/non-UTF-8 JSON, `.corrupt.<ts>` backup, atomic temp replace) |
| **Q4 / MAJ-4** | `_migrate_legacy_layout()` orphaned `.migration_temp_*` on failure | ✅ Fixed (collision-safe temp dir, best-effort rollback, explicit recovery log, `run_backup()` aborts with `errors += 1`) |
| **Q5 / Minor** | Unguarded `input()` `EOFError` & cancel retry loop in `FallbackHandler` | ✅ Fixed (`EOFError` caught, `last_cancelled` exits `SmartBackup.run()` retry loop immediately, `DEFAULT_MAX_RETRIES = 3`) |
| **Q6 / MAJ-6** | Manifest managers bypassing `BackupLogger` via raw `sys.stderr` | ✅ Fixed (optional `logger` injected via factory/engines/CLI + hardened JSON/SQLite corrupt-load handling) |
| **Q7 / MAJ-7a** | Duplicated device-target resolution (`cli.py` & `core/restore.py`) | ✅ Fixed (`manifest.factory.resolve_device_target()` with `candidate.is_dir()` guard) |
| **Q8 / MAJ-7b** | Unconditional case-insensitive `ExclusionFilter` + redundant `venv_indicators[:6]` | ✅ Fixed (opt-in `case_sensitive: bool = False` documented & tested; redundant `[:6]` removed) |
| **Q9 / MAJ-1** | 264-line `BackupEngine.run_backup()` god method | ✅ Fixed (decomposed into `_prepare_backup_target`, `_initialize_manifest`, `_compute_changes`, `_execute_file_operations`, `_finalize_manifest`, `_maybe_compress`) |
| **Q10 / MAJ-2** | Monolithic 1,301-line `cli.py` | ✅ Fixed (split into `src/smartbackup/cli/` subpackage with 100% backward-compatible re-exports) |
| **Q11 / MAJ-3** | Multi-console fragmentation (8 separate `Console()` instances) | ✅ Fixed (consolidated onto themed `smartbackup.ui.colors.console` singleton with constructor DI retained for tests) |
| **Q12c / Minor** | Naive `datetime.now()` duration calculation skewed by DST/NTP | ✅ Fixed (monotonic `duration_seconds` + `.finish()` in `BackupResult` and `RestoreResult`) |
| **Q12d / Minor** | Sparse `DeviceDetector` unit test coverage (`test_devices.py`) | ✅ Fixed (expanded to 12 tests covering discovery, space filtering, preferred label, multi-drive selection, and write/unlink errors) |
| **Q12e / Polish** | No static type checking in dev deps or CI | ✅ Fixed (fixed all baseline `mypy` errors across 3 OS targets, added `mypy>=1.8.0` + `[tool.mypy]`, added `mypy src/smartbackup/` to `ci.yml` and `release.yml`) |

### 5.1 🔴 Open Critical Bugs

*None open — `CRIT-1` (`Q2`) and `CRIT-2` (`Q1`) have been resolved and covered by regression tests.*

### 5.2 🟠 Open Major Issues

*None open — `MAJ-1` (`Q9`), `MAJ-2` (`Q10`), `MAJ-3` (`Q11`), `MAJ-4` (`Q4`), `MAJ-5` (`Q3`), `MAJ-6` (`Q6`), and `MAJ-7` (`Q7`/`Q8`) have all been resolved — see §5.0.*

### 5.3 🟡 Open Minor Issues

*None open — monotonic duration tracking (`Q12c`), `DeviceDetector` unit tests (`Q12d`), and CI `mypy` enforcement (`Q12e`) have all been resolved — see §5.0.*

### 5.4 💡 Suggestions for Future

1. **Property-based testing**: Add `hypothesis` fuzzing for `ExclusionFilter` patterns and `ManifestManager.diff(..., scoped_folders=...)` path edge cases.
2. **Benchmarking**: Add a `pytest-benchmark` suite comparing JSON vs SQLite manifest performance at 10K–100K entries.
3. **Pre-commit hooks**: Provide `.pre-commit-config.yaml` running `ruff check`, `mypy src/smartbackup/`, and fast `pytest -m unit`.
4. **Encryption & checkpoint resume**: Design an optional encrypted backend / `--resume` checkpoint for v1.0+.

---

## 6. Appendix: Architecture Diagrams

### 6.1 Module Dependency Graph

```mermaid
graph TD
    subgraph "Entry Points"
        A1["main.py / PyInstaller"] --> A2["smartbackup/__init__.py"]
        A3["__main__.py"] --> A2
        A4["_version.py"] --> A2
    end

    subgraph "CLI & TUI Layer"
        B["cli/"] --> C["config.py"]
        B --> D["backup.py"]
        B --> E["ui/logger.py"]
        B --> SEL["ui/selector.py"]
        B --> MF["manifest/factory.py"]
        B --> G["platform/identity.py"]
        B --> H["platform/resolver.py"]
        B --> W["platform/watcher.py"]
        B --> S["platform/scheduler.py"]
    end

    subgraph "Business Logic"
        D --> I["core/engine.py"]
        D --> J["platform/devices.py"]
        D --> K["handlers.py"]
        D --> RT["platform/runtime.py"]
        D --> E
    end

    subgraph "Core Engine"
        I --> L["core/scanner.py"]
        I --> M["core/detector.py"]
        I --> N["manifest/base.py"]
        I --> MF
        I --> P["core/compressor.py"]
        I --> Q["models.py"]
        I --> J
        I --> E
    end

    subgraph "Restore"
        R["core/restore.py"] --> MF
        R --> E
        R --> Q
    end

    subgraph "Manifest"
        MF --> O1["manifest/json_manifest.py"]
        MF --> O2["manifest/sqlite_manifest.py"]
        O1 --> N
        O2 --> N
        N --> Q
    end

    subgraph "Platform"
        J --> H
        W --> MF
        W --> TERM["platform/terminal.py"]
        TERM --> RT
        S --> RT
    end

    subgraph "UI"
        T["ui/colors.py"]
        SEL --> L
        SEL --> Q
    end

    L --> Q
    L --> E
    M --> Q
    P --> E

    classDef entry fill:#e3f2fd
    classDef cli fill:#f3e5f5
    classDef logic fill:#e8f5e9
    classDef core fill:#fff3e0
    classDef manifest fill:#fce4ec
    classDef platform fill:#e0f7fa
    classDef ui fill:#f1f8e9

    class A1,A2,A3,A4 entry
    class B,C cli
    class D,I,R logic
    class L,M,P core
    class MF,N,O1,O2 manifest
    class H,J,G,S,W,TERM,RT platform
    class E,K,T,SEL ui
```

### 6.2 Class Hierarchy

```mermaid
classDiagram
    class SmartBackup {
        +logger: BackupLogger
        +fallback: FallbackHandler
        +run(custom_source, custom_target, ..., selected_folders, selection_metadata) bool
        -_print_banner()
    }

    class BackupEngine {
        +config: BackupConfig
        +logger: BackupLogger
        +result: BackupResult
        +run_backup() BackupResult
        -_validate_paths() bool
        -_record_workflow_step(step)
        -_has_existing_scoped_entries(target, scoped) bool
        -_copy_files(files, target, action)
        -_copy_single_file(file_info, target, action) tuple
        -_delete_files(files)
        -_write_log_file()
        -_migrate_legacy_layout(root)
    }

    class DryRunBackupEngine {
        +_copy_single_file(file_info, target, action) tuple
        +_delete_files(files)
    }

    class ManifestManager {
        <<abstract>>
        +backup_path: Path
        +manifest_path* Path
        +load*() Manifest
        +save*(manifest) bool
        +exists*() bool
        +create(source_path) Manifest
        +diff(source_files, manifest, scoped_folders) ManifestDiff
        +update_from_backup(manifest, files, deleted) Manifest
        +verify(manifest, target, verify_hashes) list~str~
    }

    class JsonManifestManager {
        +manifest_path Path
        +load() Manifest
        +save(manifest) bool
        +exists() bool
        +load_or_create(source_path) Manifest
    }

    class SqliteManifestManager {
        +manifest_path Path
        +load() Manifest
        +save(manifest) bool
        +exists() bool
        +load_or_create(source_path) Manifest
    }

    class FolderSelector {
        +source_path: Path
        +exclusion_filter: ExclusionFilter
        +discover_folders() tuple
        +select() Optional~SelectionMetadata~
    }

    class DeviceWatcher {
        +debounce: DebounceLock
        +matcher: DriveMatcher
        +spawner: TerminalSpawner
        +run_once() list~Path~
        +start()
        +stop()
    }

    class RestoreEngine {
        +backup_path: Path
        +target_path: Path
        +result: RestoreResult
        +restore(patterns, overwrite, dry_run, conflict) RestoreResult
        +list_files(patterns) list
        +get_manifest_info() dict
    }

    BackupEngine <|-- DryRunBackupEngine
    ManifestManager <|-- JsonManifestManager
    ManifestManager <|-- SqliteManifestManager
    SmartBackup *-- BackupEngine
    SmartBackup *-- DeviceDetector
    SmartBackup *-- FallbackHandler
    SmartBackup *-- BackupLogger
    BackupEngine *-- FileScanner
    BackupEngine *-- ChangeDetector
    BackupEngine *-- ManifestManager
    BackupEngine *-- BackupCompressor
    RestoreEngine *-- ManifestManager
    FolderSelector *-- ExclusionFilter
    FileScanner *-- ExclusionFilter
    DeviceWatcher *-- DriveMatcher
    DeviceWatcher *-- DebounceLock
    DeviceWatcher *-- TerminalSpawner
```

### 6.3 State Machine: Backup Run

```mermaid
stateDiagram-v2
    [*] --> INITIALIZING
    INITIALIZING --> SELECTING: --select (TTY required)
    INITIALIZING --> VALIDATING_PATHS: Full backup
    SELECTING --> VALIDATING_PATHS: Confirmed >= 1 folder
    SELECTING --> CANCELLED: Esc / q / no folders
    VALIDATING_PATHS --> SCANNING_SOURCE: Paths valid & writable
    VALIDATING_PATHS --> ERROR: Path invalid (errors += 1)
    SCANNING_SOURCE --> DETECTING_CHANGES: Scan complete
    SCANNING_SOURCE --> ERROR: Scan failed
    DETECTING_CHANGES --> COPYING_FILES: Changes detected
    DETECTING_CHANGES --> DELETING_OBSOLETE: Deletions only
    DETECTING_CHANGES --> UPDATING_MANIFEST: No file changes
    COPYING_FILES --> DELETING_OBSOLETE: Copies done
    DELETING_OBSOLETE --> UPDATING_MANIFEST: Deletions done
    UPDATING_MANIFEST --> COMPRESSING: Manifest saved (or dry-run skip)
    COMPRESSING --> COMPLETE: Archive created or skipped
    COMPLETE --> [*]
    CANCELLED --> [*]
    ERROR --> [*]
```

### 6.4 Data Model Relationships

```mermaid
erDiagram
    BackupResult ||--o{ FileAction : tracks
    BackupResult ||--o| SelectionMetadata : records
    BackupResult {
        int total_files
        int copied_files
        int updated_files
        int skipped_files
        int deleted_files
        int errors
        int total_size
        int copied_size
        datetime start_time
        datetime end_time
        string backup_mode
        list selected_folders
    }

    SelectionMetadata {
        string command_option
        string source_root
        list available_folders
        list selected_folders
        int excluded_folders_count
        datetime selected_at
        list workflow_steps
    }

    FileInfo {
        Path path
        Path relative_path
        int size
        float mtime
        string file_hash
    }

    Manifest ||--|{ ManifestEntry : contains
    Manifest ||--o{ SelectiveBackupRecord : audits
    Manifest {
        int version
        ManifestFormat format
        datetime created
        datetime updated
        string source
        string hostname
        string hash_algorithm
        int backup_count
        string last_backup_mode
        list last_selected_folders
    }

    ManifestEntry {
        string relative_path
        string file_hash
        int size
        float mtime
        int permissions
        float backed_up_at
    }

    SelectiveBackupRecord {
        string run_id
        datetime timestamp
        string command_option
        string scope
        string source_root
        list selected_folders
        int available_folders_count
        int files_copied
        int files_updated
        int files_deleted
        float duration_seconds
        list workflow_steps
    }

    BackupConfig {
        Path source_path
        Path backup_path
        string device_name
        set exclusions
        int max_workers
        bool use_hash_verification
        bool use_manifest
        string manifest_format
        string compress_format
        string backup_mode
        list selected_folders
    }
```

---

## Appendix A: File Inventory

| File | Lines | Purpose | Health |
|---|---|---|---|
| `src/smartbackup/_version.py` | 3 | Single-source package version (`0.9.0`) | ✅ |
| `src/smartbackup/__init__.py` | 115 | Package exports & public API | ✅ |
| `src/smartbackup/__main__.py` | 8 | `python -m smartbackup` entry | ✅ |
| `src/smartbackup/backup.py` | 179 | SmartBackup orchestration class | ✅ `DEFAULT_MAX_RETRIES`, shared themed `console` |
| `src/smartbackup/cli/` (7 files) | 1,413 | Modular Typer CLI subpackage (`app`, `backup`, `restore`, `compress`, `daemon`, `config`, `__init__`) | ✅ Decomposed with full backward-compat re-exports |
| `src/smartbackup/config.py` | 280+ | `BackupConfig`, `ConfigManager` | ✅ Corrupt-config warning, `.corrupt.<ts>` backup, atomic writes |
| `src/smartbackup/handlers.py` | 200 | Fallback UI & OS desktop notifications | ✅ `EOFError` guarded, shared themed `console` |
| `src/smartbackup/models.py` | 102 | `FileInfo`, `FileAction`, `BackupResult`, `SelectionMetadata` | ✅ Monotonic `duration_seconds` + `hash_error` |
| `src/smartbackup/core/__init__.py` | 19 | Core package exports | ✅ |
| `src/smartbackup/core/engine.py` | 784 | Main backup pipeline & `DryRunBackupEngine` | ✅ Decomposed phase helpers + migration rollback |
| `src/smartbackup/core/scanner.py` | 240+ | File scanning (`include_folders`), exclusions, hashing | ✅ `fnmatch.translate()`, `Optional[str]` hashes, opt-in `case_sensitive` |
| `src/smartbackup/core/detector.py` | 106 | No-manifest change detection with `scoped_folders` | ✅ |
| `src/smartbackup/core/compressor.py` | 188 | Atomic ZIP / TAR.GZ compression | ✅ Well-structured & mypy-clean |
| `src/smartbackup/core/restore.py` | 415 | Restore engine (`SKIP`/`OVERWRITE`/`NEWER`/`RENAME`) | ✅ Shared `console`, monotonic `duration_seconds`, shared `resolve_device_target` |
| `src/smartbackup/manifest/__init__.py` | 39 | Manifest package exports | ✅ |
| `src/smartbackup/manifest/base.py` | 570+ | Manifest ABC, `SelectiveBackupRecord`, scoped `diff()` | ✅ Honest hash failure reporting & unified logger routing |
| `src/smartbackup/manifest/factory.py` | 105+ | Backend factory, auto-detection & `resolve_device_target()` | ✅ Clean |
| `src/smartbackup/manifest/json_manifest.py` | 95+ | Atomic JSON manifest persistence | ✅ Routed via `BackupLogger` |
| `src/smartbackup/manifest/sqlite_manifest.py` | 300+ | Atomic SQLite manifest + `selective_backups` table | ✅ Routed via `BackupLogger` |
| `src/smartbackup/platform/__init__.py` | 19 | Platform package exports | ✅ |
| `src/smartbackup/platform/resolver.py` | 210 | Cross-platform path & external drive resolution | ✅ Bitmask bug fixed, tested & mypy-clean |
| `src/smartbackup/platform/devices.py` | 96 | External media selection & unified writability check | ✅ 12 unit tests covering all discovery/validation branches |
| `src/smartbackup/platform/identity.py` | 40 | Hostname & device-name sanitization | ✅ |
| `src/smartbackup/platform/runtime.py` | 43 | Frozen-binary helpers & UTF-8 console | ✅ Clean & tested |
| `src/smartbackup/platform/scheduler.py` | 509 | OS schedule recipes & daemon lifecycle | ✅ Shared themed `console` |
| `src/smartbackup/platform/terminal.py` | 228 | Native interactive terminal spawner | ✅ Well-tested |
| `src/smartbackup/platform/watcher.py` | 455 | `DriveMatcher`, `DebounceLock`, `DeviceWatcher` | ✅ Well-tested & mypy-clean |
| `src/smartbackup/ui/__init__.py` | 7 | UI package exports | ✅ |
| `src/smartbackup/ui/colors.py` | 49 | Rich theme & shared `Console` singleton | ✅ Single source of themed `Console` |
| `src/smartbackup/ui/logger.py` | 296 | Single-bar Rich progress, summary, log buffer | ✅ Shared themed `console` with DI override |
| `src/smartbackup/ui/selector.py` | 433 | Zero-dependency interactive `--select` TUI | ✅ Shared `console`, POSIX/Windows/cp1252 & mypy-clean |
| `.github/workflows/` (2 files) | 354 | 3-OS CI (`ci.yml`: ruff + mypy + pytest) & PyInstaller release (`release.yml`) | ✅ Verified across all 3 OSes |
| `scripts/` (2 files) | 305 | `install.sh` & `install.ps1` blank-machine installers | ✅ Contract & syntax tested |
| `tests/` (33 test files + `conftest.py`, 4 layers) | 9,679 | 564 passing tests (`unit`, `integration`, `e2e`, `smoke`) | ✅ Strong layered coverage |

---

## Appendix B: Issue Severity Matrix (Historical v0.9.0 Baseline — All Resolved)

All 12 baseline items (`Q1`–`Q12`) mapped below have been resolved as of v0.9.0 quality hardening (see §5.0 and [`PLAN_QUALITY_FIXES.md`](PLAN_QUALITY_FIXES.md)).

```mermaid
quadrantChart
    title Open Issue Severity Matrix (v0.9.0)
    x-axis Low Impact --> High Impact
    y-axis Low Likelihood --> High Likelihood
    quadrant-1 "Fix Immediately"
    quadrant-2 "Fix Soon"
    quadrant-3 "Monitor"
    quadrant-4 "Fix If Time"
    "Glob-to-Regex Bug": [0.65, 0.55]
    "Silent Hash Failure": [0.80, 0.35]
    "God Method run_backup()": [0.55, 0.85]
    "Monolithic cli.py": [0.50, 0.80]
    "Multi-Console Frag": [0.30, 0.85]
    "Orphaned Temp Dir": [0.70, 0.25]
    "Config Error Swallowing": [0.55, 0.40]
    "Manifest Logger Bypass": [0.40, 0.45]
    "Duplicated Target Lookup": [0.25, 0.60]
    "Linux Case Sensitivity": [0.30, 0.30]
    "Unguarded input() EOF": [0.20, 0.25]
    "Naive Datetime DST": [0.15, 0.15]
```

---

*Analysis updated on 2026-12-04. Based on commit history from v0.1.0 (2025-10-21) through v0.9.0 quality hardening (`main` @ `880197f`).*
