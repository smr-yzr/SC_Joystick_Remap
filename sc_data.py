"""Star-Citizen-Aktionsdaten: defaultProfile.xml lesen, Lokalisierung (global_en/de.ini),
Klassifikation Achse/Knopf, Joystick-Input-Namen und GUID->VID/PID."""
import os, re, sys
import xml.etree.ElementTree as ET

AXES = ("x", "y", "z", "rotx", "roty", "rotz", "slider1", "slider2")
AXIS_DE = {"x": "X-Achse", "y": "Y-Achse", "z": "Z-Achse", "rotx": "Rotation X", "roty": "Rotation Y",
           "rotz": "Rotation Z", "slider1": "Slider 1", "slider2": "Slider 2"}
# wie im Spielmenue angezeigt (englisch)
AXIS_EN = {"x": "X-Axis", "y": "Y-Axis", "z": "Z-Axis", "rotx": "X-Axis Rotation", "roty": "Y-Axis Rotation",
           "rotz": "Z-Axis Rotation", "slider1": "Slider 1", "slider2": "Slider 2"}
HAT_DIRS = ("up", "down", "left", "right")
HAT_DE = {"up": "oben", "down": "unten", "left": "links", "right": "rechts"}

AXIS, BUTTON, HAT = "axis", "button", "hat"
TYPE_DE = {AXIS: "ACHSE", BUTTON: "KNOPF", HAT: "HAT"}

# Digitale Varianten (Knoepfe), obwohl sie oft eine optionGroup einer Achse teilen
_DIGITAL_SUFFIX = re.compile(r"_(up|down|left|right|increase|decrease|increment|decrement|in|out|toggle|hold|"
                             r"on|off|short|long|reset|max|min|cycle|fwd|swap|invert)$")
# Bekannte analoge Aktionen ohne optionGroup im defaultProfile
_KNOWN_ANALOG = {"v_hud_stick_x", "v_hud_stick_y", "tractor_beam_rotate_x", "spectate_zoom",
                 "v_salvage_beam_spacing_rel", "v_salvage_beam_spacing_abs", "hmd_theater_screen_move"}
_KNOWN_DIGITAL = {"v_space_brake"}
# Halbachsen: analog, aber im Spiel auch mit Knoepfen belegbar (z.B. "Throttle - Increase")
HYBRID = {"v_strafe_forward", "v_strafe_back", "eva_strafe_forward", "eva_strafe_back",
          "v_move_forward", "v_move_back"}
_ANALOG_NAME = re.compile(r"(_abs|_rel)$")


def data_dirs():
    """Suchreihenfolge fuer Datendateien: <exe>/_tools, <exe>, PyInstaller-Bundle, Skriptordner."""
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    out = [os.path.join(base, "_tools"), base]
    mp = getattr(sys, "_MEIPASS", None)
    if mp:
        out.append(mp)
    out.append(os.path.dirname(os.path.abspath(__file__)))
    return out


def find_data(name, extra_dirs=()):
    for d in list(extra_dirs) + data_dirs():
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    return None


def load_ini(path, wanted=None):
    """key(lower, ohne ',P'-Suffix) -> Text. wanted = Menge benoetigter Keys (lower) oder None."""
    out = {}
    if not path:
        return out
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            k, sep, v = line.partition("=")
            if not sep:
                continue
            k = k.split(",", 1)[0].strip().lower()
            if wanted is not None and k not in wanted:
                continue
            out[k] = v.rstrip("\r\n").replace("\\n", " ").strip()
    return out


class Action:
    __slots__ = ("map", "name", "label_key", "desc_key", "js_default", "mouse", "option_group", "kind",
                 "joystick_ok", "en", "de", "desc_en", "desc_de", "map_en", "map_de", "category")

    def __init__(self, **kw):
        for s in self.__slots__:
            setattr(self, s, kw.get(s))


def classify(name, js_default=None, mouse=None, option_group=None, ui_flags=False):
    """-> AXIS oder BUTTON."""
    jd = (js_default or "").strip().lower()
    if jd in AXES:
        return AXIS
    if jd.startswith("button") or jd.startswith("hat"):
        return BUTTON
    if (mouse or "").startswith("maxis"):
        return AXIS
    if _DIGITAL_SUFFIX.search(name) or name in _KNOWN_DIGITAL:
        return BUTTON
    if name in _KNOWN_ANALOG:
        return AXIS
    if option_group or ui_flags:
        return AXIS
    if _ANALOG_NAME.search(name):
        return AXIS
    return BUTTON


def kind_of_input(key):
    """Typ aus einem Input-Key wie 'x', 'slider1', 'button5', 'hat1_up'."""
    k = (key or "").strip().lower()
    if k in AXES:
        return AXIS
    if k.startswith("hat"):
        return HAT
    if k.startswith("button"):
        return BUTTON
    return None


def input_label(key, lang="en"):
    """'x' -> 'X-Axis', 'button13' -> 'Button 13', 'hat1_up' -> 'Up (Hat 1)'."""
    k = (key or "").strip().lower()
    if not k:
        return ""
    if k in AXES:
        return (AXIS_EN if lang == "en" else AXIS_DE)[k]
    m = re.match(r"button(\d+)$", k)
    if m:
        return ("Button " if lang == "en" else "Knopf ") + m.group(1)
    m = re.match(r"hat(\d+)_(up|down|left|right)$", k)
    if m:
        d = m.group(2)
        return f"{d.capitalize()} (Hat {m.group(1)})" if lang == "en" else f"Hat {m.group(1)} {HAT_DE[d]}"
    return k


class ActionDB:
    def __init__(self, profile_path=None, en_path=None, de_path=None, fallback=True):
        """fallback=False: nur die uebergebenen Pfade nutzen (keine Suche neben app.py / _tools)."""
        fd = find_data if fallback else (lambda _n: None)
        self.profile_path = profile_path or fd("defaultProfile.xml")
        self.en_path = en_path or fd("global_en.ini")
        self.de_path = de_path or fd("global_de.ini")
        self.actions = []          # Liste Action in Profil-Reihenfolge
        self.maps = []             # (name, en, de, category_en)
        self.by_key = {}           # (map, action) -> Action
        self.found_en = self.found_de = self.total_labels = 0
        if self.profile_path:
            self._load()

    def _load(self):
        root = ET.parse(self.profile_path).getroot()
        flags_by_group = {}
        for tree in root.iter("optiontree"):
            if tree.get("type") != "joystick":
                continue
            for og in tree.iter("optiongroup"):
                flags_by_group[og.get("name")] = og.get("UIShowInvert") == "1" or og.get("UIShowCurve") == "1"
        raw, keys = [], set()
        for am in root.iter("actionmap"):
            mname = am.get("name")
            mlab = am.get("UILabel") or ""
            mcat = am.get("UICategory") or ""
            keys.update(k[1:].lower() for k in (mlab, mcat) if k.startswith("@"))
            self.maps.append([mname, mlab, mcat])
            for a in am.findall("action"):
                name = a.get("name")
                if not name:
                    continue
                js = a.get("joystick")
                child = a.find("joystick")
                if js is None and child is not None:
                    js = child.get("input", "")
                lab = a.get("UILabel") or ""
                desc = a.get("UIDescription") or ""
                keys.update(k[1:].lower() for k in (lab, desc) if k.startswith("@"))
                og = a.get("optionGroup")
                ui = any(a.get(f) for f in ("UIShowInvert", "UIShowCurve", "UIShowSensitivity"))
                raw.append((mname, name, lab, desc, js, a.get("mouse"), og, ui or flags_by_group.get(og, False)))
        en, de = load_ini(self.en_path, keys), load_ini(self.de_path, keys)
        tr = lambda d, k: d.get(k[1:].lower(), "") if k.startswith("@") else k
        maps = {}
        for m in self.maps:
            maps[m[0]] = (tr(en, m[1]) or m[0], tr(de, m[1]) or tr(en, m[1]) or m[0], tr(en, m[2]))
        self.maps = [(m, *maps[m]) for m in maps]
        labels = set()
        for mname, name, lab, desc, js, mouse, og, ui in raw:
            e, d = tr(en, lab), tr(de, lab)
            if lab.startswith("@"):
                labels.add(lab.lower())
            act = Action(map=mname, name=name, label_key=lab, desc_key=desc, js_default=(js or "").strip(),
                         mouse=mouse, option_group=og, joystick_ok=js is not None,
                         kind=classify(name, js, mouse, og, ui), en=e or name, de=d or e or name,
                         desc_en=tr(en, desc), desc_de=tr(de, desc) or tr(en, desc),
                         map_en=maps[mname][0], map_de=maps[mname][1], category=maps[mname][2])
            self.actions.append(act)
            self.by_key[(mname, name)] = act
        self.total_labels = len(labels)
        self.found_en = sum(1 for k in labels if k[1:] in en)
        self.found_de = sum(1 for k in labels if k[1:] in de)

    def get(self, mname, aname):
        return self.by_key.get((mname, aname))

    def counts(self, joystick_only=True):
        acts = [a for a in self.actions if a.joystick_ok or not joystick_only]
        return {"total": len(acts), AXIS: sum(a.kind == AXIS for a in acts),
                BUTTON: sum(a.kind == BUTTON for a in acts)}


# ---------------------------------------------------------------- Geraete / GUID
def guid_to_vidpid(guid):
    """DirectInput-Produkt-GUID {PPPPVVVV-0000-0000-0000-504944564944} -> ('VVVV','PPPP') oder None."""
    g = (guid or "").strip("{} ").upper()
    m = re.match(r"([0-9A-F]{8})-0000-0000-0000-504944564944$", g)
    if not m:
        return None
    d1 = m.group(1)
    return d1[4:], d1[:4]


def vidpid_to_guid(vid, pid):
    return "{%04X%04X-0000-0000-0000-504944564944}" % (int(pid, 16), int(vid, 16))


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def match_devices(hw, layout_devs):
    """hw: Liste dicts mit vid,pid,name. layout_devs: Liste (instance, product, name, guid).
    -> dict hw_index -> (instance, layout_name, 'VID/PID'|'Name')."""
    used, res = set(), {}
    for i, h in enumerate(hw):
        for inst, _p, name, guid in layout_devs:
            if inst in used:
                continue
            vp = guid_to_vidpid(guid)
            if vp and vp[0] == h["vid"].upper() and vp[1] == h["pid"].upper():
                res[i] = (inst, name, "VID/PID"); used.add(inst); break
    for i, h in enumerate(hw):
        if i in res:
            continue
        for inst, _p, name, guid in layout_devs:
            if inst not in used and _norm(name) and _norm(name) == _norm(h["name"]):
                res[i] = (inst, name, "Name"); used.add(inst); break
    return res


# ---------------------------------------------------------------- IST-Zustand des Spiels
def ist_file(mappings_dir):
    """Aktueller Spielstand: Profiles\\default\\actionmaps.xml (neben controls\\mappings)."""
    try:
        f = os.path.normpath(os.path.join(mappings_dir, "..", "..", "Profiles", "default", "actionmaps.xml"))
        return f if os.path.isfile(f) else None
    except Exception:
        return None


def current_devices(mappings_dir):
    """Nummerierung, die das Spiel zuletzt gespeichert hat.
    -> (pfad, mtime, devices) oder None. devices wie sc_core.devices()."""
    p = ist_file(mappings_dir)
    if not p:
        return None
    try:
        import sc_core
        return p, os.path.getmtime(p), sc_core.devices(sc_core.read(p))
    except Exception:
        return None


def game_log(mappings_dir):
    """Game.log des Zweigs (<branch>/Game.log). Dort protokolliert SC seine Geraetenummern."""
    try:
        branch = os.path.normpath(os.path.join(mappings_dir, "..", "..", "..", "..", ".."))
        p = os.path.join(branch, "Game.log")
        return p if os.path.isfile(p) else None
    except Exception:
        return None


_LOG_JS = re.compile(r"Connected joystick(\d+):\s*(.+?)\s*\{([0-9A-Fa-f\-]{36})\}")


def log_numbering(mappings_dir):
    """Nummerierung, die das Spiel beim Start tatsaechlich vergeben hat.
    Quelle: 'Connected joystick<N>: <Product> {GUID}' im Game.log; jsN = N+1.
    -> (pfad, mtime, devices) oder None. devices wie sc_core.devices()."""
    p = game_log(mappings_dir)
    if not p:
        return None
    try:
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            txt = f.read()
    except Exception:
        return None
    hits = _LOG_JS.findall(txt)
    if not hits:
        return None
    tail = []                                  # letzter vollstaendiger Block (ab joystick0)
    for idx, name, guid in reversed(hits):
        tail.append((int(idx), name.strip(), guid.upper()))
        if int(idx) == 0:
            break
    tail.reverse()
    devs = [(i + 1, f"{n}  {{{g}}}", n, g) for i, n, g in tail]
    try:
        return p, os.path.getmtime(p), devs
    except Exception:
        return None


def live_numbering(mappings_dir):
    """Alle Quellen fuer die aktuelle jsN-Vergabe, beste zuerst.
    -> dict(log=..., current=..., dinput=[...])"""
    din = []
    try:
        import hid_axes
        din = hid_axes.dinput_devices()
    except Exception:
        din = []
    return dict(log=log_numbering(mappings_dir), current=current_devices(mappings_dir), dinput=din)
