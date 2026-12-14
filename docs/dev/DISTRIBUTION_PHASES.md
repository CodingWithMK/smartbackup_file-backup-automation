### Phase 1: Branches sauber zusammenführen & `main` stabilisieren

* [x] **Ausgangslage prüfen:** Mit `git status` und `git branch -a` prüfen, welche Branches lokal/remote existieren und wo uncommittete Änderungen liegen.


* [x] **CI-Branch in den `--select`-Branch mergen:** Den CI-Stand in deinen `--select`-Feature-Branch holen, damit du die neuen Workflows direkt gegen den `--select`-Code testen kannst.


* [x] **Merge-Konflikte gezielt lösen:** Besonders `README.md`, `pyproject.toml`, Versionsangaben und `src/smartbackup/cli.py` prüfen, damit weder `--select` noch die CI-/Release-Workflows überschrieben werden.


* [x] **Lokal testen:** `pytest` und `ruff check` auf dem zusammengeführten Branch ausführen.


* [x] **In `main` mergen:** Den getesteten Branch über PR oder Merge in `main` überführen und bereits vollständig gemergte Feature-Branches aufräumen (`git branch -d ...`).



---

### Phase 2: CI- & Release-Workflows verifizieren

* [x] **CI-Workflow (`.github/workflows/ci.yml`) prüfen:** Sicherstellen, dass `pytest` und `ruff check` auf `ubuntu-latest`, `macos-latest` und `windows-latest` bei Push/PR auf `main` laufen.


* [x] **Release-Workflow (`.github/workflows/release.yml`) prüfen:**
* [x] Versionsabgleich zwischen Git-Tag (`v*`), `pyproject.toml` und `src/smartbackup/__init__.py` aktiv.


* [x] Standalone-Single-File-Binaries (z. B. via PyInstaller, ohne Runtime-Zwang auf `uv`) für Linux (`x86_64`), macOS (`arm64` & `x86_64` via `macos-15-intel`) und Windows (`x86_64` & `arm64` via `windows-11-arm`) werden inkl. Python-Architektur-Pinning und PE/Mach-O/ELF-Header-Prüfung gebaut.


* [x] `SHA256SUMS.txt` sowie `scripts/install.sh` (macOS `arm64`/`x86_64`, Linux `x86_64`) und `scripts/install.ps1` (Windows `x86_64`/`arm64` Auto-Erkennung) werden erstellt bzw. an das GitHub Release angehängt.





---

### Phase 3: Ersten Binary-Release veröffentlichen & One-Line-Installer testen

* [x] **Pre-Release-Tag `v0.9.0-rc.1` setzen & pushen:** Version in `pyproject.toml` und `src/smartbackup/_version.py` auf `0.9.0rc1` angeglichen, PEP-440-Tag-Parität in `.github/workflows/release.yml` ergänzt, über `chore/release-v0.9.0-rc.1` → `main` (`e404574`) mit grüner CI auf allen OS-Runnern gemergt und `v0.9.0-rc.1` als GitHub Pre-Release mit allen 6 Assets (`smartbackup-linux-x86_64`, `smartbackup-macos-arm64`, `smartbackup-windows-x86_64.exe`, `SHA256SUMS.txt`, `install.sh`, `install.ps1`) veröffentlicht.


* [x] **Pre-Release-Tag `v0.9.0-rc.2` setzen & pushen (macOS `x86_64` & Windows 11 `arm64`):** Release-Matrix auf alle 5 Binaries (`smartbackup-linux-x86_64`, `smartbackup-macos-arm64`, `smartbackup-macos-x86_64`, `smartbackup-windows-x86_64.exe`, `smartbackup-windows-arm64.exe`) inkl. `setup-python`-Architektur-Pinning und PE/Mach-O/ELF-Header-Prüfung erweitert, Windows-ARM64-Auto-Erkennung in `scripts/install.ps1` ergänzt, Version auf `0.9.0rc2` angehoben und `v0.9.0-rc.2` getaggt & gepusht.


* [ ] **Blank-PC / `curl`-Installation testen (Linux & macOS):** Auf einer sauberen Linux-/macOS-Umgebung (`arm64` & Intel `x86_64`) den Einzeiler gegen `v0.9.0-rc.2` (`curl -fsSL ... | SMARTBACKUP_VERSION=v0.9.0-rc.2 sh` bzw. `sh verify-rc-unix.sh`) testen und prüfen, ob `smartbackup` über `PATH` direkt funktioniert *(CI-Sandbox-Smoke-Tests auf `ubuntu-latest` und `macos-latest` bereits grün; lokaler Intel-macOS-PyInstaller-Build + Mach-O-`x86_64`-Header-Check ebenfalls grün)*.


* [x] **PowerShell-Installation testen (Windows):** Live gegen `v0.9.0-rc.1` über `install.ps1` (`irm ... | iex`) in isoliertem Temp-Verzeichnis getestet — SHA-256-Prüfsumme bestätigt, `PATH`-Eintrag verifiziert, `smartbackup --version` (`0.9.0rc1`), `--help` und Python-freier Zero-Write-`--dry-run` erfolgreich *(zusätzlich gegen `v0.9.0-rc.2` auf Windows 11 `arm64` sowie interaktives `--select` in einer echten TTY-Shell testen)*.


* [x] **Landing Page & `README.md` aktualisieren:** `curl`- und PowerShell-Befehle (inkl. korrigierter POSIX-`SMARTBACKUP_VERSION`-Übergabe, 5 Zielarchitekturen und vorübergehendem `v0.9.0-rc.2`-Pin für `curl` und PowerShell bis zum stabilen `v0.9.0`-Release), Feature-Übersicht (inkl. `--select`) sowie Haftungsausschluss/Disclaimer in `README.md`, `docs/i18n/README.tr.md` und `docs/i18n/README.de.md` aktualisiert.


* [ ] **Stabiles Release `v0.9.0` promoten:** Nach erfolgreicher Linux-/macOS-/Windows-ARM64-Prüfung Version von `0.9.0rc2` auf `0.9.0` anheben, `docs/CHANGELOG.md` finalisieren und stabilen Tag `v0.9.0` veröffentlichen.



---

### Phase 4: Architektur & Design für `smartbackup update` & `smartbackup upgrade` festlegen

* [ ] **Verantwortlichkeiten trennen:**
* [ ] `smartbackup update`: Prüft GitHub Releases auf neuere Releases **innerhalb derselben Major-Version** (z. B. `0.9.0` $\rightarrow$ `0.9.1` oder `0.10.0`). Bei einem neuen Major-Release (z. B. `1.0.0`) auf `smartbackup upgrade` hinweisen.


* [ ] `smartbackup upgrade`: Prüft auf **neue Major-Versionen** (z. B. `0.x` $\rightarrow$ `1.0.0`) oder eine explizit per `--version <tag>` gewählte Zielversion, zeigt Release-Hinweise/Warnung zu Breaking Changes und fragt vorab um Bestätigung (sofern nicht `--yes`/`-y` gesetzt ist).




* [ ] **SemVer-Vergleich definieren:** Sauberes Parsen von Tags (`v0.9.0`, `v1.0.0`, optional Prereleases) mit numerischem Tupelvergleich (`(major, minor, patch)`), damit `0.10.0 > 0.9.0` gilt.


* [ ] **Binary-Austausch & Checksummen festlegen:** Passendes Asset für OS/Architektur aus dem GitHub Release laden, gegen `SHA256SUMS.txt` prüfen und das laufende/installierte Binary sicher ersetzen (inkl. Windows-Fallback für laufende `.exe`-Dateien).


* [ ] **Fehler- & Rate-Limit-Verhalten definieren:** Timeout, Offline-Zustand, HTTP `403`/`429` (GitHub API Rate-Limit) sowie optionalen `GITHUB_TOKEN` abfangen und saubere Fallback-Hinweise ausgeben.



---

### Phase 5: Implementierung von `smartbackup update` & `smartbackup upgrade`

* [ ] **Updater-Modul erstellen (`src/smartbackup/platform/updater.py`):** Nur Python-Standardbibliothek nutzen (`urllib.request`, `json`, `hashlib`, `platform`, `shutil`, `subprocess`, `tempfile`, `pathlib`)—keine neuen Drittanbieter-Pakete in `pyproject.toml`.


* [ ] **CLI-Befehle in `src/smartbackup/cli.py` ergänzen:**
* [ ] `smartbackup update` (mit Optionen wie `--check`, `--pre`, `--yes`).


* [ ] `smartbackup upgrade` (mit Optionen wie `--check`, `--version`, `--pre`, `--yes`).




* [ ] **Unit- & Integrationstests schreiben (`tests/test_updater.py`):** SemVer-Logik, Major-vs.-Minor-Trennung, Checksum-Prüfung, GitHub-API-Mocks (inkl. Rate-Limit/Timeout) und CLI-Befehle offline testen.


* [ ] **Dokumentation & Qualitätscheck:** `README.md` und `docs/USER_GUIDE.md` um `smartbackup update` und `smartbackup upgrade` ergänzen, danach `pytest` und `ruff check` ausführen.



---

### Phase 6: End-to-End-Test des Update-Flows mit einem echten Release

* [ ] **Test-Release veröffentlichen:** Einen neuen Tag (z. B. `v0.9.1` oder `v1.0.0-rc.1`) pushen, damit CI die aktualisierte Binary mit `update`/`upgrade` baut und auf GitHub Releases veröffentlicht.


* [ ] **Live-Update & Major-Upgrade testen:** Von einer älteren installierten Binary aus `smartbackup update --check`, `smartbackup update` sowie `smartbackup upgrade` gegen das echte GitHub Release testen und `smartbackup --version` verifizieren.