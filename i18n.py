"""UI-Sprache (Deutsch/Englisch): Texte, Auswahl speichern, Hilfsfunktionen.

T(key, **kw)   -> Text in der aktuellen Sprache (str.format mit kw)
msg(obj)       -> obj ist str oder (key, kwargs) -> Text (fuer Fehler, die vor einem Sprachwechsel entstanden)
"""
import json
import os
import sys

LANGS = ("de", "en")
_lang = "de"

AXIS_NAMES = {
    "de": {"x": "X-Achse", "y": "Y-Achse", "z": "Z-Achse", "rotx": "Rotation X", "roty": "Rotation Y",
           "rotz": "Rotation Z", "slider1": "Slider 1", "slider2": "Slider 2"},
    "en": {"x": "X-Axis", "y": "Y-Axis", "z": "Z-Axis", "rotx": "X-Axis Rotation", "roty": "Y-Axis Rotation",
           "rotz": "Z-Axis Rotation", "slider1": "Slider 1", "slider2": "Slider 2"},
}
HAT_NAMES = {
    "de": {"up": "oben", "down": "unten", "left": "links", "right": "rechts"},
    "en": {"up": "up", "down": "down", "left": "left", "right": "right"},
}

_INFO_DE = (
    "Problem\n"
    "Star Citizen speichert Bindings pro Joystick-Nummer (js1, js2 …), nicht pro Gerät. Windows vergibt diese\n"
    "Nummern neu, wenn du USB-Geräte an- oder absteckst – dann landen deine Bindings auf dem falschen Stick.\n\n"
    "Lösung in 4 Schritten\n"
    "1.  IST wird automatisch gelesen: Profiles\\default\\actionmaps.xml = aktueller Spielstand\n"
    "     (z. B. als 'aktuell'). Das zeigt die JETZIGE Reihenfolge deiner Geräte.\n"
    "2.  Hier: SOLL = dein gutes Profil (bei dem alles stimmte), IST = actionmaps.xml.\n"
    "3.  Vorschau prüfen und auf 'Neu zuordnen & speichern' klicken.\n"
    "4.  Im Spiel das neue Profil (…_remapped) importieren – fertig.\n\n"
    "Hinweise\n"
    "•  Zuordnung zuerst per GUID, sonst per Gerätename (z. B. wenn sich die GUID durch einen\n"
    "    anderen USB-Port geändert hat – dann gelb markiert).\n"
    "•  Die Quelldateien werden nie verändert. Existiert die Ausgabedatei schon, wird ein Backup angelegt.\n"
    "•  Tipp: Geräte immer an denselben USB-Ports lassen, dann passiert es seltener.\n"
    "•  Die .exe kannst du direkt in den Mappings-Ordner legen – sie öffnet ihn dann automatisch.\n\n"
    "Bindings-Editor & Achsen\n"
    "•  Achsen: zeigt pro Controller jsN, alle echten Achsen (x, y, z, rotx, roty, rotz, slider1/2) mit Live-Balken.\n"
    "    Hebel bewegen → die Zeile leuchtet auf. Darunter steht, welche SC-Aktion auf der Achse liegt.\n"
    "•  Editor: Aktion wählen → Gerät + Achse/Knopf aus dem Dropdown wählen ODER 'Erkennen' und Stick bewegen\n"
    "    → ZUWEISEN → LAYOUT SPEICHERN (neue Datei …_edited.xml) → im Spiel importieren.\n"
    "•  Spieldaten (Aktionsliste, Namen) liest die App selbst aus deiner Installation (Data.p4k) und legt sie in\n"
    "    %APPDATA%\\SC_Joystick_Remap\\gamedata ab. Nach einem Patch wird automatisch neu gelesen.\n"
    "    Nicht gefunden? Links unten 'Spielordner wählen…' (z. B. D:\\SC\\StarCitizen\\PTU).\n"
    "•  Sprache: oben links zwischen DE und EN umschalten – die Auswahl wird gespeichert."
)
_INFO_EN = (
    "The problem\n"
    "Star Citizen stores bindings per joystick number (js1, js2 …), not per device. Windows hands out these\n"
    "numbers again whenever you plug or unplug USB devices – and suddenly your bindings end up on the wrong stick.\n\n"
    "The fix in 4 steps\n"
    "1.  CURRENT is read automatically: Profiles\\default\\actionmaps.xml = the game's current state.\n"
    "     It shows the order in which the game numbers your devices RIGHT NOW.\n"
    "2.  Here: TARGET = your good profile (where everything was right), CURRENT = actionmaps.xml.\n"
    "3.  Check the preview and click 'Remap & save'.\n"
    "4.  Import the new profile (…_remapped) in the game – done.\n\n"
    "Notes\n"
    "•  Devices are matched by GUID first, otherwise by device name (e.g. when the GUID changed\n"
    "    because you used a different USB port).\n"
    "•  Your source files are never modified. If the output file already exists, a backup is created first.\n"
    "•  Tip: keep your devices on the same USB ports – then it happens less often.\n"
    "•  You can put the .exe straight into the mappings folder – it will then open that folder automatically.\n\n"
    "Bindings editor & axes\n"
    "•  Axes: shows jsN for each controller and all real axes (x, y, z, rotx, roty, rotz, slider1/2) with live bars.\n"
    "    Move a lever → its row lights up. Below it you see which SC action is bound to that axis.\n"
    "•  Editor: pick an action → choose device + axis/button from the dropdown OR click 'Detect' and move the stick\n"
    "    → ASSIGN → SAVE LAYOUT (new file …_edited.xml) → import it in the game.\n"
    "•  Game data (action list, names) is read by the app itself from your installation (Data.p4k) and stored in\n"
    "    %APPDATA%\\SC_Joystick_Remap\\gamedata. After a patch it is read again automatically.\n"
    "    Not found? Use 'Choose game folder…' at the bottom left (e.g. D:\\SC\\StarCitizen\\PTU).\n"
    "•  Language: switch between DE and EN at the top left – your choice is remembered."
)

STRINGS = {
    # ---------------------------------------------------------------- allgemein / Sidebar
    "subtitle": ("Bindings per Hardware-ID", "Bindings by hardware ID"),
    "language": ("SPRACHE", "LANGUAGE"),
    "nav_remap": ("⟲   Neu zuordnen", "⟲   Remap"),
    "nav_editor": ("✎   Bindings-Editor", "✎   Bindings Editor"),
    "nav_axes": ("◎   Achsen", "◎   Axes"),
    "nav_info": ("ⓘ   Anleitung", "ⓘ   Guide"),
    "actions_loaded": ("{n} Aktionen geladen", "{n} actions loaded"),
    "profile_missing": ("Keine Aktionsliste geladen", "No action list loaded"),
    "gd_title": ("SPIELDATEN", "GAME DATA"),
    "gd_pick": ("Spielordner wählen…", "Choose game folder…"),
    "gd_pick_title": ("Star-Citizen-Ordner mit Data.p4k wählen (z. B. …\\StarCitizen\\PTU)",
                      "Choose the Star Citizen folder containing Data.p4k (e.g. …\\StarCitizen\\PTU)"),
    "gd_pick_invalid": ("In diesem Ordner wurde keine Data.p4k gefunden:\n{d}\n\n"
                        "Bitte den Kanalordner wählen, z. B. D:\\SC\\StarCitizen\\PTU oder …\\LIVE.",
                        "No Data.p4k was found in this folder:\n{d}\n\n"
                        "Please choose the channel folder, e.g. D:\\SC\\StarCitizen\\PTU or …\\LIVE."),
    "gd_extracting": ("{ch}: lese Spieldaten aus Data.p4k … {p} %", "{ch}: reading game data from Data.p4k … {p}%"),
    "gd_ok": ("{ch} · aus Data.p4k geladen", "{ch} · loaded from Data.p4k"),
    "gd_old": ("{ch} · Spiel wurde aktualisiert – lese neu …", "{ch} · game was updated – re-reading …"),
    "gd_offline": ("{ch} · Data.p4k nicht gefunden, nutze gespeicherte Kopie",
                   "{ch} · Data.p4k not found, using saved copy"),
    "gd_dev": ("Eingebaute Spieldaten (Stand des Builds) – Data.p4k nicht gefunden",
               "Built-in game data (as of build) – Data.p4k not found"),
    "gd_missing": ("Keine Spieldaten gefunden. Bitte den Star-Citizen-Ordner mit Data.p4k wählen. "
                   "Neu zuordnen funktioniert auch ohne.",
                   "No game data found. Please choose the Star Citizen folder containing Data.p4k. "
                   "Remap works without it, too."),
    "gd_error": ("Data.p4k konnte nicht gelesen werden: {ex}", "Could not read Data.p4k: {ex}"),
    "editor_no_gamedata": ("⚠  Keine Spieldaten – Aktionsliste leer. Links unten 'Spielordner wählen…'.",
                           "⚠  No game data – action list is empty. Use 'Choose game folder…' at the bottom left."),
    "demo_mode": ("DEMO-MODUS", "DEMO MODE"),
    "mappings_folder": ("MAPPINGS-ORDNER", "MAPPINGS FOLDER"),
    "folder_btn": ("Ordner…", "Folder…"),
    "all_files": ("Alle", "All files"),
    "unsaved_suffix": ("ungespeicherte Änderungen", "unsaved changes"),
    "ask_discard_load": ("Es gibt ungespeicherte Änderungen im Editor.\nVerwerfen und anderes Layout laden?",
                         "There are unsaved changes in the editor.\nDiscard them and load another layout?"),
    "ask_discard_quit": ("Ungespeicherte Änderungen im Bindings-Editor verwerfen und beenden?",
                         "Discard unsaved changes in the bindings editor and quit?"),
    "layout_unreadable": ("Layout nicht lesbar:\n{path}\n\n{ex}", "Cannot read layout:\n{path}\n\n{ex}"),
    "error": ("Fehler: {ex}", "Error: {ex}"),
    "saved_status": ("✓ Gespeichert: {p}", "✓ Saved: {p}"),
    "saved_box": ("Gespeichert:\n{p}\n\nIn Star Citizen:\nOptions → Keybindings → Control Profiles\n"
                  "→ Profil „{name}“ importieren.",
                  "Saved:\n{p}\n\nIn Star Citizen:\nOptions → Keybindings → Control Profiles\n"
                  "→ import profile “{name}”."),
    "backup_note": ("   (Backup: {f})", "   (backup: {f})"),
    # ---------------------------------------------------------------- Remap-Seite
    "soll_title": ("1 · SOLL – so willst du es haben", "1 · TARGET – how you want it"),
    "ist_title": ("2 · IST – so nummeriert das Spiel JETZT", "2 · CURRENT – how the game numbers devices NOW"),
    "soll_hint": ("Profil, bei dem alles stimmte (z. B. layout_5_0)",
                  "The profile where everything was right (e.g. layout_5_0)"),
    "ist_hint": ("Automatisch: Profiles\\default\\actionmaps.xml (aktueller Spielstand)",
                 "Automatic: Profiles\\default\\actionmaps.xml (the game's current state)"),
    "other_file": ("Andere Datei wählen…", "Choose another file…"),
    "compare_title": ("Vergleich SOLL ↔ IST · pro Gerät", "Compare TARGET ↔ CURRENT · per device"),
    "output": ("AUSGABE", "OUTPUT"),
    "remap_btn": ("NEU ZUORDNEN & SPEICHERN", "REMAP & SAVE"),
    "choose_both": ("SOLL und IST wählen.", "Choose TARGET and CURRENT."),
    "choose_both_box": ("Bitte SOLL und IST wählen.", "Please choose TARGET and CURRENT."),
    "same_file": ("SOLL und IST sind dieselbe Datei – für IST bitte actionmaps.xml wählen.",
                  "TARGET and CURRENT are the same file – please use actionmaps.xml as CURRENT."),
    "hdr_soll": ("IM SOLL", "IN TARGET"),
    "hdr_ist": ("IM SPIEL JETZT", "IN GAME NOW"),
    "hdr_device": ("GERÄT", "DEVICE"),
    "n_bindings": ("{n} Bindings", "{n} bindings"),
    "tag_same": ("passt schon", "already correct"),
    "tag_rewrite": ("wird umgeschrieben · js{a} → js{b}", "will be rewritten · js{a} → js{b}"),
    "tag_missing": ("nicht angeschlossen", "not connected"),
    "tag_extra": ("neu · ohne Bindings", "new · no bindings"),
    "status_changed": ("Das Spiel nummeriert {n} Gerät(e) anders – deine Bindings werden passend umgeschrieben.",
                       "The game numbers {n} device(s) differently – your bindings will be rewritten to match."),
    "status_same": ("SOLL und IST haben dieselbe Reihenfolge – nichts umzuschreiben.",
                    "TARGET and CURRENT use the same order – nothing to rewrite."),
    "ask_overwrite_input": ("Die Ausgabe überschreibt eine Eingabedatei.\nEs wird vorher ein Backup angelegt. Fortfahren?",
                            "The output would overwrite an input file.\nA backup will be created first. Continue?"),
    "no_xml": ("Keine XML-Dateien im Ordner gefunden – Ordner wählen.",
               "No XML files found in this folder – choose a folder."),
    # ---------------------------------------------------------------- Anleitung
    "info_title": ("So gehst du vor", "How it works"),
    "info_text": (_INFO_DE, _INFO_EN),
    # ---------------------------------------------------------------- Editor
    "layout": ("LAYOUT", "LAYOUT"),
    "open_btn": ("Öffnen…", "Open…"),
    "flt_all": ("Alle", "All"),
    "flt_axes": ("Achsen", "Axes"),
    "flt_buttons": ("Knöpfe", "Buttons"),
    "search_ph": ("Suchen (EN/DE/Name/Belegung)…", "Search (name / ID / binding)…"),
    "only_bound": ("Nur belegte", "Bound only"),
    "show_all": ("Auch Aktionen ohne Joystick", "Include non-joystick actions"),
    "col_action": ("Aktion (wie im Spiel)", "Action (as in game)"),
    "col_type": ("Typ", "Type"),
    "col_bind": ("Belegung", "Binding"),
    "col_extra": ("Deutsch", "Action ID"),
    "card_action": ("Aktion", "Action"),
    "save_as": ("SPEICHERN ALS", "SAVE AS"),
    "save_btn": ("LAYOUT SPEICHERN", "SAVE LAYOUT"),
    "pick_action": ("Aktion links auswählen", "Select an action on the left"),
    "current": ("AKTUELL", "CURRENT"),
    "assign_new": ("NEU ZUWEISEN", "ASSIGN NEW"),
    "device": ("Gerät", "Device"),
    "input": ("Eingabe", "Input"),
    "invert": ("Achse invertieren", "Invert axis"),
    "assign_btn": ("ZUWEISEN", "ASSIGN"),
    "detect_btn": ("⦿  Erkennen", "⦿  Detect"),
    "cancel_btn": ("■  Abbrechen", "■  Cancel"),
    "unbind_btn": ("Entbinden", "Unbind"),
    "reset_btn": ("Spiel-Standard", "Game default"),
    "default_bind": ("Standard: {x}", "Default: {x}"),
    "unbound": ("— entbunden (js{i})", "— unbound (js{i})"),
    "not_in_profile": ("(nicht im defaultProfile)", "(not in defaultProfile)"),
    "count": ("{n} Aktionen  ·  {a} Achsen  ·  {b} Knöpfe", "{n} actions  ·  {a} axes  ·  {b} buttons"),
    "lay_info": ("Profil „{p}“ · {n} Joysticks", "Profile “{p}” · {n} joysticks"),
    "no_layout": ("kein Layout geladen", "no layout loaded"),
    "not_bound": ("nicht belegt", "not bound"),
    "inp_hybrid": ("Achse oder Knopf (Halbachse)", "Axis or button (half axis)"),
    "inp_axis": ("Achse", "Axis"),
    "inp_button": ("Knopf / Hat-Richtung", "Button / hat direction"),
    "load_first": ("Erst ein Layout laden.", "Load a layout first."),
    "note_axes": ("Gerät nicht verbunden – alle 8 Achsen zur Auswahl.",
                  "Device not connected – all 8 axes listed."),
    "note_buttons": ("Gerät nicht verbunden – Standardliste (64 Knöpfe, 2 Hats).",
                     "Device not connected – default list (64 buttons, 2 hats)."),
    "button_n": ("Knopf {i}", "Button {i}"),
    "inv_note": ("Gilt in SC für die Optionsgruppe „{g}“ auf js{i}.", "In SC this applies to option group “{g}” on js{i}."),
    "type_mismatch": ("Typ passt nicht: Achsen-Aktionen brauchen eine Achse, Knopf-Aktionen einen Knopf oder Hat.",
                      "Type mismatch: axis actions need an axis, button actions need a button or hat."),
    "ask_conflict": ("js{inp} ist in „{map}“ schon belegt mit:\n\n• {names}\n\nTrotzdem zusätzlich zuweisen?",
                     "js{inp} is already used in “{map}” by:\n\n• {names}\n\nAssign it anyway?"),
    "dup_bound": ("⚠ Doppelt belegt mit: {names}", "⚠ Also bound to: {names}"),
    "assigned": ("✓ {a} → js{inp} ({lbl})", "✓ {a} → js{inp} ({lbl})"),
    "unbound_msg": ("✓ {a} entbunden", "✓ {a} unbound"),
    "reset_msg": ("✓ {a} auf Spiel-Standard zurückgesetzt", "✓ {a} reset to game default"),
    "inv_on": ("an", "on"),
    "inv_off": ("aus", "off"),
    "inv_status": ("✓ Invertierung {st}: {g} auf js{i}", "✓ Invert {st}: {g} on js{i}"),
    "no_options": ("Für dieses Gerät gibt es keinen <options>-Eintrag im Layout.",
                   "This device has no <options> entry in the layout."),
    "no_ctrl_detect": ("Keine Controller gefunden – Erkennen nicht möglich.",
                       "No controllers found – detection not possible."),
    "nothing_detected": ("Nichts erkannt. Achse weiter bewegen bzw. Knopf fester drücken.",
                         "Nothing detected. Move the axis further or press the button harder."),
    "move_axis": ("Achse jetzt deutlich bewegen", "Move the axis clearly now"),
    "press_button": ("Knopf drücken oder Hat bewegen", "Press a button or move a hat"),
    "detect_wait": ("⦿ {what} …  ({s} s)", "⦿ {what} …  ({s} s)"),
    "detected_unknown": ("Erkannt: {dev} / {key} – dieses Gerät steht aber nicht im Layout. "
                         "Im Spiel einmal exportieren und neu laden.",
                         "Detected: {dev} / {key} – but this device is not in the layout. "
                         "Export once in the game and reload."),
    "detected_ok": ("✓ Erkannt: js{i} · {lbl} ({key}) – mit ZUWEISEN übernehmen.",
                    "✓ Detected: js{i} · {lbl} ({key}) – click ASSIGN to apply."),
    "no_layout_box": ("Kein Layout geladen.", "No layout loaded."),
    "ask_overwrite_loaded": ("Das überschreibt die geladene Datei.\n", "This overwrites the loaded file.\n"),
    "ask_exists": ("„{f}“ existiert schon.\n", "“{f}” already exists.\n"),
    "ask_backup": ("Vorher wird automatisch ein Backup (.bak_…) angelegt. Fortfahren?",
                   "A backup (.bak_…) is created automatically first. Continue?"),
    "save_failed": ("Speichern fehlgeschlagen:\n{ex}", "Saving failed:\n{ex}"),
    "type_axis": ("ACHSE", "AXIS"),
    "type_button": ("KNOPF", "BUTTON"),
    "type_hat": ("HAT", "HAT"),
    # ---------------------------------------------------------------- Achsen-Seite
    "layout_for": ("LAYOUT FÜR jsN", "LAYOUT FOR jsN"),
    "rescan": ("⟳  Geräte neu suchen", "⟳  Rescan devices"),
    "axes_tip": ("Tipp: Bewege einen Hebel – die passende Zeile leuchtet auf. So siehst du sofort, "
                 "welcher Hebel z. B. „slider1“ ist.",
                 "Tip: move a lever – its row lights up. That way you instantly see which lever is e.g. “slider1”."),
    "free": ("frei", "free"),
    "ctrl_found": ("{n} Controller gefunden", "{n} controller(s) found"),
    "demo_suffix": (" · DEMO-MODUS", " · DEMO MODE"),
    "no_layout_js": ("  ·  kein Layout geladen – jsN unbekannt", "  ·  no layout loaded – jsN unknown"),
    "no_ctrl": ("Keine Gamecontroller gefunden. Prüfe die USB-Verbindung und klicke auf „Geräte neu suchen“.",
                "No game controllers found. Check the USB connection and click “Rescan devices”."),
    "match_by": ("im Layout per {how}", "matched in layout by {how}"),
    "match_name": ("Name", "name"),
    "not_in_layout": ("nicht im geladenen Layout", "not in the loaded layout"),
    "dev_summary": ("{a} Achsen  ·  {b} Knöpfe  ·  {h} Hats", "{a} axes  ·  {b} buttons  ·  {h} hats"),
    "no_axes": ("Keine Achsen", "No axes"),
    "missing_devs": ("Im Layout, aber nicht angeschlossen:", "In the layout, but not connected:"),
    # ---------------------------------------------------------------- jsN-Stand des Spiels
    "num_current": ("Nummerierung entspricht dem Spiel", "Numbering matches the game"),
    "num_synced": ("Spiel: {m}", "Game: {m}"),
    "num_none": ("kein Spielstand gefunden – jsN aus der Datei", "no game state found – jsN from the file"),
    "num_same_file": ("geladene Datei ist der Spielstand", "loaded file is the game state"),
    "num_check": ("Nummerierung prüfen", "Check numbering"),
    "num_stale": ("Spielstand {age} alt", "game state {age} old"),
    "num_mismatch": ("DirectInput: {m}", "DirectInput: {m}"),
    "num_checked": ("jsN geprüft: {m}", "jsN checked: {m}"),
    "num_src_log": ("Game.log", "Game.log"),
    "num_src_current": ("Spielstand-Datei", "save file"),
    "pressed": ("● Gedrückt: {x}", "● Pressed: {x}"),
    "buttons_list": ("Knopf {x}", "Button {x}"),
    "live": ("● live", "● live"),
    "no_live": ("○ keine Live-Werte", "○ no live values"),
    "display_error": ("Anzeige-Fehler: {ex}", "Display error: {ex}"),
    # ---------------------------------------------------------------- Hardware-Fehler (hid_axes)
    "err_devices": ("Geräte konnten nicht gelesen werden: {ex}", "Could not read devices: {ex}"),
    "err_live_open": ("Live-Werte nicht lesbar (Windows-Fehler {err}{extra}). Achsen-Liste stammt aus den Geräte-Infos.",
                      "Live values not readable (Windows error {err}{extra}). Axis list comes from the device info."),
    "err_access": (": Zugriff verweigert – evtl. exklusiv von anderer Software belegt",
                   ": access denied – maybe held exclusively by other software"),
    "err_lost": ("Verbindung verloren (Windows-Fehler {err}).", "Connection lost (Windows error {err})."),
    "err_read": ("Lesefehler: {ex}", "Read error: {ex}"),
    "err_windows_only": ("Live-Werte nur unter Windows verfügbar.", "Live values are only available on Windows."),
    "err_live_na": ("Live-Werte nicht verfügbar: {ex}", "Live values not available: {ex}"),
    # ---------------------------------------------------------------- bekannte Exceptions aus sc_core/sc_layout
    "exc_no_devices": ("Keine Joystick-Geräte in einer der Dateien gefunden.",
                       "No joystick devices found in one of the files."),
    "exc_no_layout": ("Keine Star-Citizen-Layout-Datei (<ActionMaps> fehlt).",
                      "Not a Star Citizen layout file (<ActionMaps> missing)."),
}

# Exception-Texte der Logik-Module (bleiben dort unveraendert) -> Schluessel
_EXC = {
    "Keine Joystick-Geraete in einer der Dateien gefunden.": "exc_no_devices",
    "Keine Star-Citizen-Layout-Datei (<ActionMaps> fehlt).": "exc_no_layout",
}


# ---------------------------------------------------------------- Sprache
def get_lang():
    return _lang


def set_lang(lang):
    global _lang
    if lang in LANGS:
        _lang = lang


def T(_key, /, **kw):
    pair = STRINGS.get(_key)
    if pair is None:
        return _key
    s = pair[1] if _lang == "en" else pair[0]
    return s.format(**kw) if kw else s


def msg(obj):
    """str bleibt str; (key, kwargs) wird uebersetzt (kwargs-Werte duerfen selbst (key, kw) sein)."""
    if isinstance(obj, tuple) and obj and obj[0] in STRINGS:
        kw = {k: msg(v) for k, v in (obj[1] if len(obj) > 1 else {}).items()}
        return T(obj[0], **kw)
    return "" if obj is None else str(obj)


def exc(ex):
    s = str(ex)
    return T(_EXC[s]) if s in _EXC else s


def axis_name(a):
    return AXIS_NAMES[_lang].get(a, a)


def hat_dir(d):
    return HAT_NAMES[_lang].get(d, d)


def input_label(key):
    """Eingabe so, wie das (englische) Spielmenue sie anzeigt, z. B. 'X-Axis', 'Button 12' - in beiden Sprachen."""
    import sc_data
    return sc_data.input_label(key, "en")


def type_name(kind):
    return T({"axis": "type_axis", "button": "type_button", "hat": "type_hat"}.get(kind, "type_button"))


# ---------------------------------------------------------------- Einstellungen
def settings_path():
    """%APPDATA%\\SC_Joystick_Remap\\settings.json (Windows) bzw. ~/.config/SC_Joystick_Remap/settings.json.
    SCJM_SETTINGS ueberschreibt den Pfad (Tests). Nie im _MEIPASS-Temp-Ordner."""
    if os.environ.get("SCJM_SETTINGS"):
        return os.environ["SCJM_SETTINGS"]
    base = os.environ.get("APPDATA") if sys.platform == "win32" else None
    if not base:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "SC_Joystick_Remap", "settings.json")


def load_settings():
    try:
        with open(settings_path(), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_settings(**kw):
    d = load_settings()
    d.update(kw)
    p = settings_path()
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2)
        os.replace(tmp, p)
        return True
    except Exception:
        return False


def system_lang():
    """'en' nur bei eindeutig englischem System, sonst 'de' (Standard)."""
    try:
        if sys.platform == "win32":
            import ctypes
            lid = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
            return "en" if lid == 0x09 else "de"
        import locale
        loc = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG")
               or (locale.getlocale()[0] or ""))
        return "en" if loc.lower().startswith("en") else "de"
    except Exception:
        return "de"


def init_lang(override=None):
    """Reihenfolge: override (CLI/ENV) -> gespeicherte Wahl -> Systemsprache -> Deutsch."""
    lang = override or os.environ.get("SCJM_LANG") or load_settings().get("lang") or system_lang()
    set_lang(lang if lang in LANGS else "de")
    return _lang
