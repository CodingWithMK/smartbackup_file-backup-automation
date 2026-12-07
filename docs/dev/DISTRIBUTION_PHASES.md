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


* [x] Standalone-Single-File-Binaries (z. B. via PyInstaller, ohne Runtime-Zwang auf `uv`) für Linux, macOS und Windows werden gebaut.


* [x] `SHA256SUMS.txt` sowie `scripts/install.sh` und `scripts/install.ps1` werden erstellt bzw. an das GitHub Release angehängt.





---

### Phase 3: Ersten Binary-Release veröffentlichen & One-Line-Installer testen

* [ ] **Release-Tag setzen & pushen:** Version in `pyproject.toml` und `src/smartbackup/__init__.py` angleichen, Tag pushen (z. B. `git tag v0.9.0 && git push origin v0.9.0`) und GitHub Release abwarten.


* [ ] **Blank-PC / `curl`-Installation testen:** Auf Linux/macOS den Einzeiler (`curl -fsSL ... | sh`) in einer sauberen Umgebung testen und prüfen, ob `smartbackup` über `PATH` direkt funktioniert.


* [ ] **PowerShell-Installation testen:** Auf Windows `install.ps1` (`irm ... | iex`) testen und `PATH`-Eintrag sowie `smartbackup --version` und `smartbackup --select` prüfen.


* [ ] **Landing Page & `README.md` aktualisieren:** `curl`- und PowerShell-Befehle sowie Feature-Übersicht (inkl. `--select`) sauber verlinken.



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