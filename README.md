# SC Joystick Remap

**🇩🇪 Deutsch** · [🇬🇧 English](#english)

Ein kleines Windows-Tool für **Star Citizen**, das verrutschte Joystick-Nummern (js1 … js5) repariert – plus Bindings-Editor und Live-Achsenanzeige.

> Fanprojekt. Nicht mit Cloud Imperium Games (CIG) verbunden oder von CIG unterstützt. Star Citizen® ist eine Marke von Cloud Imperium Rights LLC.

## Das Problem

Star Citizen speichert Bindings pro **Joystick-Nummer** (`js1_x`, `js2_button5` …), nicht pro Gerät. Windows vergibt diese Nummern neu, wenn USB-Geräte an- oder abgesteckt werden – danach liegen die Bindings plötzlich auf dem falschen Stick, Throttle oder Pedal.

## Was das Tool kann

- **Neu zuordnen:** Vergleicht dein gutes Layout (SOLL, z. B. `layout_5_0_exported.xml` in `…\user\client\0\controls\mappings`) mit dem aktuellen Spielstand (IST, `…\user\client\0\Profiles\default\actionmaps.xml`). Die Geräte werden per GUID bzw. Gerätename einander zugeordnet und alle Bindings auf die neuen jsN-Nummern umgeschrieben. Ergebnis: eine neue Datei `…_remapped.xml`, die du im Spiel unter *Options → Keybindings → Control Profiles* importierst. Die Quelldateien werden nie verändert; beim Überschreiben wird ein Backup angelegt.
- **Bindings-Editor:** Alle Aktionen des Spiels (Namen auf Englisch/Deutsch), Filter Achsen/Knöpfe und Suche. Belegen per Dropdown oder mit **Erkennen** (Stick bewegen / Knopf drücken), außerdem Entbinden, Spiel-Standard, Achse invertieren und eine Warnung bei Doppelbelegung. Gespeichert wird als `…_edited.xml`.
- **Achsen:** Zeigt pro angeschlossenem Controller die jsN-Nummer, alle echten Achsen (x, y, z, rotx, roty, rotz, slider1/2) mit Live-Balken und die darauf gebundenen Aktionen. Hebel bewegen → die Zeile leuchtet auf.
- **Sprache DE/EN:** Umschalter oben links; die Auswahl wird in `%APPDATA%\SC_Joystick_Remap\settings.json` gespeichert.

## Benutzung (fertige .exe)

Die fertige `SC_Joystick_Remap.exe` (siehe *Releases*, falls vorhanden) braucht **nichts weiter** – kein Python, keine Installation. Am einfachsten legst du sie direkt in deinen `controls\mappings`-Ordner, dann öffnet sie ihn automatisch.

Danach:

1. SOLL = dein gutes Layout wählen.
2. IST = `actionmaps.xml` wählen; das wird automatisch erkannt.
3. Vorschau prüfen und auf **Neu zuordnen & speichern** klicken.
4. Im Spiel das neue Profil importieren.

## Aus dem Quellcode starten

### Voraussetzungen

- Windows (das Live-Auslesen der Achsen nutzt die Windows-HID-API; unter anderen Systemen startet die Oberfläche, aber ohne Live-Werte)
- Python 3 (getestet mit 3.11) mit tkinter (beim offiziellen Windows-Installer dabei)
- `pip install customtkinter`
- `pip install zstandard` (zum Lesen der `Data.p4k`)

Alles andere stammt aus der Python-Standardbibliothek.

### Spieldaten – automatisch aus deiner Installation

Die App braucht drei Dateien von Cloud Imperium Games (Aktionsliste + Texte). Sie sind **nicht im Repository**. Die App liest sie **beim Start selbst aus deiner `Data.p4k`**:

| Datei | Quelle in `Data.p4k` |
|---|---|
| `defaultProfile.xml` | `Data\Libs\Config\defaultProfile.xml` (binäres CryXML → XML) |
| `global_en.ini` | `Data\Localization\english\global.ini` |
| `global_de.ini` | `Data\Localization\german_(germany)\global.ini` (optional) |

- **Automatisch gefunden:** Vom Mappings-Ordner bzw. von der `actionmaps.xml` aus geht die App nach oben, bis `Data.p4k` daneben liegt. Beispiel: `D:\SC\StarCitizen\PTU\user\client\0\Profiles\default\actionmaps.xml` → `D:\SC\StarCitizen\PTU\Data.p4k`. Funktioniert für LIVE, PTU, EPTU, TECH-PREVIEW und HOTFIX. Zusätzlich werden typische Installationspfade auf C:–G: geprüft.
- **Nicht gefunden?** In der Seitenleiste links unten auf **Spielordner wählen…** klicken. Gewählt wird der Kanalordner (z. B. `D:\SC\StarCitizen\PTU`) oder der `StarCitizen`-Ordner. Die Wahl wird in `settings.json` gespeichert.
- **Cache:** `%APPDATA%\SC_Joystick_Remap\gamedata\<KANAL>\`. In `meta.json` stehen Größe und Zeitstempel der `Data.p4k`. Nach einem Patch wird automatisch neu gelesen. In den Spielordner wird **nie** geschrieben.
- **Schnell:** Gelesen werden nur das Inhaltsverzeichnis und die drei Einträge, nie die ganze (~100 GB große) Datei. Das läuft im Hintergrund; die Seitenleiste zeigt Fortschritt und Status.
- **Fallback:** Liegen die Dateien neben `app.py` oder in `_tools`, werden sie genutzt, wenn keine `Data.p4k` gefunden wird. Ohne Spieldaten startet die App trotzdem: *Neu zuordnen* und *Achsen* funktionieren normal, nur der Bindings-Editor bleibt leer und zeigt einen Hinweis.

Manuell geht es weiterhin mit `python extract_default.py <Data.p4k> <Ausgabe> [Pfad in der p4k]`. Verschlüsselte Einträge werden nicht unterstützt.

### Starten

```
python app.py
```

Optionen: `--lang de|en`. Mit `SCJM_DEMO=1` startet ein Demo-Modus mit simulierten Controllern.

## Selbst bauen (.exe)

```
pip install pyinstaller customtkinter zstandard
python -m PyInstaller --noconfirm SC_Joystick_Remap.spec
```

Ergebnis: `dist\SC_Joystick_Remap.exe`.

Die .exe liest die Spieldaten zur Laufzeit aus deiner `Data.p4k`. Liegen `defaultProfile.xml` / `global_*.ini` beim Bauen im Projektordner, packt die `.spec` sie zusätzlich als Fallback ein. Eine solche .exe enthält CIG-Daten – bitte **nicht öffentlich** weitergeben. Ohne die Dateien entsteht eine .exe ganz ohne CIG-Daten.

Tests: `python test_gamedata.py` (synthetische p4k, braucht `zstandard`).

---

<a name="english"></a>
# 🇬🇧 English

A small Windows tool for **Star Citizen** that fixes shifted joystick numbers (js1 … js5) – plus a bindings editor and a live axis view.

> Fan project. Not affiliated with or endorsed by Cloud Imperium Games (CIG). Star Citizen® is a trademark of Cloud Imperium Rights LLC.

## The problem

Star Citizen stores bindings per **joystick number** (`js1_x`, `js2_button5` …), not per device. Windows reassigns these numbers when USB devices are plugged in or out – and suddenly your bindings end up on the wrong stick, throttle or pedals.

## Features

- **Remap:** Compares your good layout (TARGET, e.g. `layout_5_0_exported.xml` in `…\user\client\0\controls\mappings`) with the game's current state (CURRENT, `…\user\client\0\Profiles\default\actionmaps.xml`). Devices are matched by GUID or device name, and all bindings are rewritten to the new jsN numbers. The result is a new file `…_remapped.xml` that you import in-game via *Options → Keybindings → Control Profiles*. Source files are never modified; a backup is created before anything is overwritten.
- **Bindings editor:** All game actions (English/German names), an axis/button filter and search. Assign via dropdown or with **Detect** (move the stick / press a button), plus unbind, reset to game default, invert axis and a warning on duplicate bindings. Saves as `…_edited.xml`.
- **Axes:** For each connected controller it shows the jsN number, all real axes (x, y, z, rotx, roty, rotz, slider1/2) with live bars, and the actions bound to them. Move a lever → its row lights up.
- **Language DE/EN:** Switch at the top left; your choice is saved in `%APPDATA%\SC_Joystick_Remap\settings.json`.

## Usage (ready-made .exe)

The ready-made `SC_Joystick_Remap.exe` (see *Releases*, if available) needs **nothing else** – no Python, no installation. Easiest: put it into your `controls\mappings` folder; it then opens that folder automatically.

Then:

1. Choose your good layout as TARGET.
2. Choose `actionmaps.xml` as CURRENT; it is detected automatically.
3. Check the preview and click **Remap & save**.
4. Import the new profile in the game.

## Running from source

### Requirements

- Windows (live axis reading uses the Windows HID API; on other systems the UI starts, but without live values)
- Python 3 (tested with 3.11) with tkinter (included in the official Windows installer)
- `pip install customtkinter`
- `pip install zstandard` (to read `Data.p4k`)

Everything else comes from the Python standard library.

### Game data – read automatically from your installation

The app needs three files by Cloud Imperium Games (action list + texts). They are **not in this repository**. The app **reads them from your own `Data.p4k` at startup**:

| File | Source inside `Data.p4k` |
|---|---|
| `defaultProfile.xml` | `Data\Libs\Config\defaultProfile.xml` (binary CryXML → XML) |
| `global_en.ini` | `Data\Localization\english\global.ini` |
| `global_de.ini` | `Data\Localization\german_(germany)\global.ini` (optional) |

- **Found automatically:** Starting from the mappings folder / `actionmaps.xml`, the app walks up until `Data.p4k` sits next to it. Example: `D:\SC\StarCitizen\PTU\user\client\0\Profiles\default\actionmaps.xml` → `D:\SC\StarCitizen\PTU\Data.p4k`. Works for LIVE, PTU, EPTU, TECH-PREVIEW and HOTFIX. Typical install paths on C:–G: are checked as well.
- **Not found?** Click **Choose game folder…** at the bottom of the sidebar. Pick the channel folder (e.g. `D:\SC\StarCitizen\PTU`) or the `StarCitizen` folder. The choice is saved in `settings.json`.
- **Cache:** `%APPDATA%\SC_Joystick_Remap\gamedata\<CHANNEL>\`. `meta.json` stores the size and timestamp of `Data.p4k`. After a patch the data is re-read automatically. Nothing is **ever** written into the game folder.
- **Fast:** Only the central directory and the three entries are read, never the whole (~100 GB) file. This runs in the background; the sidebar shows progress and status.
- **Fallback:** Files next to `app.py` or in `_tools` are used when no `Data.p4k` is found. Without game data the app still starts: *Remap* and *Axes* work normally, only the bindings editor stays empty and shows a hint.

Manual extraction still works with `python extract_default.py <Data.p4k> <output> [path inside the p4k]`. Encrypted entries are not supported.

### Start

```
python app.py
```

Options: `--lang de|en`. `SCJM_DEMO=1` starts a demo mode with simulated controllers.

## Building the .exe

```
pip install pyinstaller customtkinter zstandard
python -m PyInstaller --noconfirm SC_Joystick_Remap.spec
```

Output: `dist\SC_Joystick_Remap.exe`.

The .exe reads the game data from your `Data.p4k` at runtime. If `defaultProfile.xml` / `global_*.ini` are in the project folder when building, the `.spec` also bundles them as a fallback. Such an .exe contains CIG data – please do **not distribute it publicly**. Without the files you get an .exe with no CIG data at all.

Tests: `python test_gamedata.py` (synthetic p4k, needs `zstandard`).
