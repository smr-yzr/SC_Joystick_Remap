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
- Nur für `extract_default.py` zusätzlich: `pip install zstandard`

Alles andere stammt aus der Python-Standardbibliothek.

### Spieldaten (nicht im Repository!)

Drei Dateien sind **aus Urheberrechtsgründen nicht enthalten**. Sie sind Eigentum von Cloud Imperium Games, und du erzeugst sie aus deiner eigenen Star-Citizen-Installation:

| Datei | Inhalt | Quelle in `Data.p4k` |
|---|---|---|
| `defaultProfile.xml` | alle Aktionen + Standardbelegungen | `Data\Libs\Config\defaultProfile.xml` (binäres CryXML) |
| `global_en.ini` | englische Texte | `Data\Localization\english\global.ini` |
| `global_de.ini` | deutsche Texte | `Data\Localization\german_(germany)\global.ini` |

`Data.p4k` liegt im Spielordner, z. B. `C:\Program Files\Roberts Space Industries\StarCitizen\LIVE\Data.p4k`.

Ausgelesen werden die Dateien mit `extract_default.py`:

```
python extract_default.py <Pfad\zu\Data.p4k> <Ausgabedatei> [Pfad in der p4k]
```

Das Skript liest das Inhaltsverzeichnis der p4k, entpackt den gesuchten Eintrag (ZStd oder Deflate) und wandelt binäres CryXML in normales XML um. Andere Dateien wie die .ini werden unverändert geschrieben. Ohne drittes Argument wird `defaultProfile.xml` gesucht. Verschlüsselte Einträge werden nicht unterstützt.

```
python extract_default.py "C:\…\StarCitizen\LIVE\Data.p4k" defaultProfile.xml
python extract_default.py "C:\…\StarCitizen\LIVE\Data.p4k" global_en.ini "data\localization\english\global.ini"
python extract_default.py "C:\…\StarCitizen\LIVE\Data.p4k" global_de.ini "data\localization\german_(germany)\global.ini"
```

Falls deine Installation keine deutsche `global.ini` enthält, kannst du `global_de.ini` weglassen; dann werden die englischen Texte verwendet. Statt des Skripts gehen auch übliche p4k-Entpacker (z. B. *unp4k*).

Die Dateien legst du neben `app.py` oder in einen Unterordner `_tools`. Bei der fertigen .exe ist das `…\controls\mappings\_tools`, damit kannst du die Daten nach einem Spiel-Patch aktualisieren.

> **Ohne diese Dateien** startet die App trotzdem. Die Funktion *Neu zuordnen* und die Seite *Achsen* funktionieren normal. Der **Bindings-Editor ist dann aber leer**; die Seitenleiste zeigt „defaultProfile.xml fehlt“. Die Tests (`test_logic.py`, `smoke_i18n.py`) setzen die Dateien sowie eigene Beispiel-Layouts voraus (Pfade oben in den Skripten anpassen) und schlagen ohne sie fehl.

### Starten

```
python app.py
```

Optionen: `--lang de|en`. Mit `SCJM_DEMO=1` startet ein Demo-Modus mit simulierten Controllern.

## Selbst bauen (.exe)

```
pip install pyinstaller customtkinter
python -m PyInstaller --noconfirm SC_Joystick_Remap.spec
```

Ergebnis: `dist\SC_Joystick_Remap.exe`.

**Wichtig:** Die `.spec` bündelt `defaultProfile.xml`, `global_en.ini` und `global_de.ini` in die .exe. Die drei Dateien müssen deshalb vor dem Bauen im Projektordner liegen, sonst bricht PyInstaller ab. Eine so gebaute .exe enthält CIG-Daten – bitte **nicht öffentlich** weitergeben.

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
- For `extract_default.py` only: `pip install zstandard`

Everything else comes from the Python standard library.

### Game data (not in this repository!)

Three files are **not included for copyright reasons**. They are the property of Cloud Imperium Games, and you generate them from your own Star Citizen installation:

| File | Content | Source inside `Data.p4k` |
|---|---|---|
| `defaultProfile.xml` | all actions + default bindings | `Data\Libs\Config\defaultProfile.xml` (binary CryXML) |
| `global_en.ini` | English texts | `Data\Localization\english\global.ini` |
| `global_de.ini` | German texts | `Data\Localization\german_(germany)\global.ini` |

`Data.p4k` is in the game folder, e.g. `C:\Program Files\Roberts Space Industries\StarCitizen\LIVE\Data.p4k`.

Extract the files with `extract_default.py`:

```
python extract_default.py <path\to\Data.p4k> <output file> [path inside the p4k]
```

The script reads the p4k's central directory, decompresses the requested entry (ZStd or Deflate) and converts binary CryXML into plain XML. Other files such as the .ini are written as-is. Without a third argument it looks for `defaultProfile.xml`. Encrypted entries are not supported.

```
python extract_default.py "C:\…\StarCitizen\LIVE\Data.p4k" defaultProfile.xml
python extract_default.py "C:\…\StarCitizen\LIVE\Data.p4k" global_en.ini "data\localization\english\global.ini"
python extract_default.py "C:\…\StarCitizen\LIVE\Data.p4k" global_de.ini "data\localization\german_(germany)\global.ini"
```

If your installation has no German `global.ini`, you can skip `global_de.ini`; English texts are used instead. Common p4k extractors (e.g. *unp4k*) work as well.

Put the files next to `app.py` or into a subfolder `_tools`. For the ready-made .exe that is `…\controls\mappings\_tools`, which lets you update the data after a game patch.

> **Without these files** the app still starts. *Remap* and the *Axes* page work normally, but the **bindings editor is empty** and the sidebar shows "defaultProfile.xml missing". The tests (`test_logic.py`, `smoke_i18n.py`) require these files plus your own sample layouts (adjust the paths at the top of the scripts) and fail without them.

### Start

```
python app.py
```

Options: `--lang de|en`. `SCJM_DEMO=1` starts a demo mode with simulated controllers.

## Building the .exe

```
pip install pyinstaller customtkinter
python -m PyInstaller --noconfirm SC_Joystick_Remap.spec
```

Output: `dist\SC_Joystick_Remap.exe`.

**Important:** The `.spec` bundles `defaultProfile.xml`, `global_en.ini` and `global_de.ini` into the .exe. All three must therefore be in the project folder before building, otherwise PyInstaller aborts. An .exe built this way contains CIG data – please do **not distribute it publicly**.
