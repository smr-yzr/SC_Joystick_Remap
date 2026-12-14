# Build-Auftrag für SC_Joystick_Remap

Kopiere alles ab der Trennlinie in den anderen Agenten.

---

## Auftrag

Baue aus `C:\Users\kornm\Downloads\SC_Joystick_Remap_Code` eine neue
`SC_Joystick_Remap.exe` und lege sie nach `C:\Users\kornm\Downloads\`.
Der Quellcode ist fertig und getestet – **ändere keine Programmlogik**, nur bauen
und verifizieren. Wenn beim Bauen ein Fehler auftritt, melde ihn, statt Code umzuschreiben.

## Ausgangslage

- Projekt: `C:\Users\kornm\Downloads\SC_Joystick_Remap_Code`
- GUI: customtkinter, Einstiegspunkt `app.py`, Spec-Datei `SC_Joystick_Remap.spec` liegt vor
- Python: nur `C:\Python314\python.exe` (3.14), kein venv im Projekt
- **Fehlt aktuell:** `pyinstaller` und `customtkinter` – beide müssen installiert werden
- Vorhandene, veraltete EXEn (nicht überschreiben, nur informativ):
  - `C:\Users\kornm\Downloads\SC_Joystick_Remap.exe` (13.12.2026 14:52)
  - `C:\Users\kornm\Downloads\SC_Joystick_Remap_EN.exe` (13.12.2026 15:08)
  - `D:\SC\StarCitizen\PTU\user\client\0\controls\mappings\SC_Joystick_Remap.exe` (13.12.2026 13:05)

## Was in dieser Runde am Code geändert wurde

Alle Änderungen liegen in `C:\Users\kornm\Downloads\SC_Joystick_Remap_Code`.
Geänderte Dateien: `hid_axes.py`, `sc_data.py`, `sc_layout.py`, `app.py`,
`page_axes.py`, `page_editor.py`, `i18n.py`, `test_logic.py`.

### Hintergrund: der behobene Bug

Star Citizen vergibt die Joystick-Nummern `jsN` bei jedem Start neu, in seiner eigenen
Enumeration. Diese Reihenfolge ist **nicht** die DirectInput-Reihenfolge und ändert sich
zwischen Starts. Beim Start schreibt SC in `Profiles\default\actionmaps.xml` die
`<options instance="N">` auf die neuen Nummern um, lässt die `<rebind input="jsN_...">`
aber auf den alten stehen. Beobachtet am 14.12.2026: `<options>` 1–5, Rebinds weiterhin
`js6` (46×) und `js7` (2×). Dadurch zeigen die Bindings auf ein nicht mehr existierendes
Gerät, das Panel reagiert nicht.

Die autoritative Quelle ist `Game.log` im Zweigverzeichnis:

```
- Connected joystick0: Throttle - HOTAS Warthog  {0404044F-...}
- Connected joystick4: RIGHT VPC Panel #2  {425A3344-...}
```

`jsN = N + 1`, also `joystick4` → `js5`. Das ist die Nummer, die die Spiel-UI anzeigt.

### Neue Schnittstellen (nur zur Orientierung, nicht ändern)

| Datei | Funktion | Zweck |
|---|---|---|
| `sc_data.py` | `ist_file(mappings_dir)` | Pfad der `actionmaps.xml` |
| `sc_data.py` | `current_devices(mappings_dir)` | `(pfad, mtime, devices)` aus der actionmaps.xml |
| `sc_data.py` | `game_log(mappings_dir)` | Pfad der `Game.log` des Zweigs |
| `sc_data.py` | `log_numbering(mappings_dir)` | `(pfad, mtime, devices)` aus Game.log, `jsN = N+1` |
| `sc_data.py` | `live_numbering(mappings_dir)` | `dict(log=…, current=…, dinput=[…])` |
| `sc_layout.py` | `Layout.renumber(mapping, products=None)` | schreibt `<options>`, `<joystick instance>` und alle `jsN_`-Rebinds kollisionssicher um |
| `sc_layout.py` | `sync_numbering(lay, mappings_dir)` | Priorität Game.log → actionmaps.xml → DirectInput |
| `hid_axes.py` | `dinput_devices(cls=None)` | DirectInput8-Enumeration per ctypes |
| `app.py` | `App.sync_numbering()` / `App.numbering_text()` | Sync + Text für die Statuszeile |
| `page_axes.py` | `check_numbering()` | Button „Nummerierung prüfen" |

`actionmaps.xml` hat die Wurzel `<ActionProfiles>`, nicht `<ActionMaps>` – sie ist kein
Layout und darf nicht als `sc_layout.Layout` geladen werden.

## Build

```bat
cd C:\Users\kornm\Downloads\SC_Joystick_Remap_Code
python -m pip install --upgrade pyinstaller customtkinter
python -m PyInstaller --noconfirm --clean SC_Joystick_Remap.spec
```

Die Spec bündelt bereits `icon.ico`, `defaultProfile.xml`, `global_en.ini`,
`global_de.ini` und customtkinter via `collect_all`. Ergebnis: `dist\SC_Joystick_Remap.exe`.

Danach nach `C:\Users\kornm\Downloads\SC_Joystick_Remap.exe` kopieren. Die alte EXE
vorher nach `SC_Joystick_Remap.exe.bak_<YYYYMMDD_HHMMSS>` sichern, nicht löschen.

## Verifikation (bitte tatsächlich ausführen, nicht nur behaupten)

1. `python -m unittest test_logic.TestNumbering -v` → 6 Tests, alle grün.
   `python -m unittest test_logic.TestBranches -v` → Zweige LIVE und HOTFIX: aus
   `...\StarCitizen\LIVE\user\client\0\controls\mappings` wird `...\LIVE\Game.log` gefunden
   (dasselbe für HOTFIX), `Connected joystickN` ergibt jsN = N+1, `sync_numbering` nutzt Game.log als Quelle.
2. `python -m py_compile app.py sc_layout.py sc_data.py hid_axes.py page_axes.py page_editor.py i18n.py test_logic.py` → fehlerfrei.
3. Neue EXE starten und prüfen:
   - Fenster öffnet sich, keine Traceback-Meldung
   - Achsen-Seite: Statuszeile zeigt `Spiel: … · Game.log`
   - Button „Nummerierung prüfen" vorhanden und klickbar
   - Editor-Seite: Statuszeile zeigt denselben Text
4. Gegenprobe mit den echten Daten:
   ```
   python -c "import sc_data; print([(d[0],d[2]) for d in sc_data.log_numbering(r'D:\SC\StarCitizen\PTU\user\client\0\controls\mappings')[2]])"
   ```
   Erwartung: `RIGHT VPC Panel #2` erscheint als `js5`.
5. Dateigröße und Zeitstempel der neuen EXE melden.

## Berichte am Ende

- Pfad, Größe und Zeitstempel der neuen EXE
- Ergebnis der 6 Tests
- Was du im Fenster tatsächlich gesehen hast (Statuszeile, Button) – oder explizit,
  dass du die GUI nicht öffnen konntest
- Alle Abweichungen vom Auftrag
