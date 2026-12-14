"""Star-Citizen-Layout-XML (exportierte ActionMaps) laden, Joystick-Bindings aendern und speichern.
Alles andere (Tastatur/Maus/Gamepad-Rebinds, <options>, Header) bleibt unveraendert erhalten."""
import os, re, shutil, datetime
import xml.etree.ElementTree as ET

import sc_core

JS_RE = re.compile(r"^js(\d+)_(.*)$")


def split_input(inp):
    """'js2_slider1' -> (2, 'slider1'); 'js2_ ' -> (2, ''); andere Geraete -> None."""
    m = JS_RE.match(inp or "")
    if not m:
        return None
    return int(m.group(1)), m.group(2).strip()


class Layout:
    def __init__(self, path=None, text=None):
        self.path = path
        if text is None:
            text = sc_core.read(path)
        self.crlf = "\r\n" in text
        self.root = ET.fromstring(text)
        if self.root.tag != "ActionMaps":
            raise ValueError("Keine Star-Citizen-Layout-Datei (<ActionMaps> fehlt).")
        self.devices = sc_core.devices(text)   # (instance, product, name, guid)
        self.dirty = False

    # ------------------------------------------------------------ lesen
    @property
    def profile_name(self):
        return self.root.get("profileName", "")

    def device_name(self, inst):
        for d in self.devices:
            if d[0] == inst:
                return d[2]
        return f"Joystick {inst}"

    def _find_action(self, mname, aname, create=False):
        am = None
        for e in self.root.findall("actionmap"):
            if e.get("name") == mname:
                am = e; break
        if am is None:
            if not create:
                return None
            am = ET.Element("actionmap", {"name": mname})
            last = None
            for i, e in enumerate(list(self.root)):
                if e.tag == "actionmap":
                    last = i
            self.root.insert(len(self.root) if last is None else last + 1, am)
        for a in am.findall("action"):
            if a.get("name") == aname:
                return a
        if not create:
            return None
        a = ET.Element("action", {"name": aname})
        names = [x.get("name", "") for x in am.findall("action")]
        pos = sum(1 for n in names if n.lower() < aname.lower())   # SC exportiert alphabetisch
        am.insert(pos, a)
        return a

    def js_binding(self, mname, aname):
        """-> (instance, key) der Joystick-Belegung, key '' = explizit entbunden; None = keine Angabe (Standard)."""
        a = self._find_action(mname, aname)
        if a is None:
            return None
        for rb in a.findall("rebind"):
            s = split_input(rb.get("input"))
            if s:
                return s
        return None

    def all_js_bindings(self):
        """-> dict (map, action) -> (instance, key) fuer alle Joystick-Rebinds."""
        out = {}
        for am in self.root.findall("actionmap"):
            for a in am.findall("action"):
                for rb in a.findall("rebind"):
                    s = split_input(rb.get("input"))
                    if s:
                        out[(am.get("name"), a.get("name"))] = s
                        break
        return out

    def users_of(self, mname, inst, key, exclude=None):
        """Aktionen derselben Actionmap, die js<inst>_<key> schon benutzen."""
        if not key:
            return []
        return [an for (m, an), (i, k) in self.all_js_bindings().items()
                if m == mname and i == inst and k == key and an != exclude]

    # ------------------------------------------------------------ aendern
    def set_js(self, mname, aname, inst, key):
        """Joystick-Belegung setzen (key '' = explizit entbinden). Ersetzt eine vorhandene js-Belegung."""
        a = self._find_action(mname, aname, create=True)
        inp = f"js{inst}_{key}" if key else f"js{inst}_ "
        for rb in a.findall("rebind"):
            if split_input(rb.get("input")):
                rb.set("input", inp); self.dirty = True
                return
        rb = ET.SubElement(a, "rebind", {"input": inp})
        self.dirty = True

    def renumber(self, mapping, products=None):
        """Geraetenummern neu setzen: <options instance>, <joystick instance> und alle jsN_-Inputs.
        mapping: alt -> neu. products: neu -> Product-String (optional). -> True, wenn etwas geaendert wurde.
        Aendert 'dirty' nicht: das Renumbering ist idempotent und wird beim Laden wieder angewandt."""
        if not mapping:
            return False
        changed = False
        for o in self.root.findall("options"):
            if o.get("type") != "joystick":
                continue
            try:
                old = int(o.get("instance"))
            except (TypeError, ValueError):
                continue
            new = mapping.get(old, old)
            if new != old:
                o.set("instance", str(new)); changed = True
            prod = (products or {}).get(new)
            if prod and o.get("Product") != prod:
                o.set("Product", prod); changed = True
        for e in self.root.iter("joystick"):
            try:
                old = int(e.get("instance"))
            except (TypeError, ValueError):
                continue
            new = mapping.get(old, old)
            if new != old:
                e.set("instance", str(new)); changed = True
        for rb in self.root.iter("rebind"):
            s = split_input(rb.get("input"))
            if not s:
                continue
            old, key = s
            new = mapping.get(old, old)
            if new != old:
                rb.set("input", f"js{new}_{key}" if key else f"js{new}_ ")
                changed = True
        if changed:
            self.devices = sorted(
                ((mapping.get(d[0], d[0]), (products or {}).get(mapping.get(d[0], d[0]), d[1]), d[2], d[3])
                 for d in self.devices), key=lambda d: d[0])
        return changed

    def reset_js(self, mname, aname):
        """Joystick-Rebind entfernen -> Spiel-Standard gilt wieder."""
        a = self._find_action(mname, aname)
        if a is None:
            return
        for rb in list(a.findall("rebind")):
            if split_input(rb.get("input")):
                a.remove(rb); self.dirty = True
        if not list(a):
            for am in self.root.findall("actionmap"):
                if a in list(am):
                    am.remove(a)
                    if not list(am):
                        self.root.remove(am)
                    break

    def _options(self, inst):
        for o in self.root.findall("options"):
            if o.get("type") == "joystick" and o.get("instance") == str(inst):
                return o
        return None

    def get_invert(self, inst, group):
        o = self._options(inst)
        if o is None or not group:
            return False
        e = o.find(group)
        return e is not None and e.get("invert") == "1"

    def set_invert(self, inst, group, on):
        """Invertierung pro Geraet + Optionsgruppe (so speichert SC es: <options ...><group invert="1"/>)."""
        o = self._options(inst)
        if o is None or not group:
            return False
        e = o.find(group)
        if on:
            if e is None:
                e = ET.SubElement(o, group)
            e.set("invert", "1")
        elif e is not None:
            if "invert" in e.attrib:
                del e.attrib["invert"]
            if not e.attrib and not list(e):
                o.remove(e)
        self.dirty = True
        return True

    # ------------------------------------------------------------ speichern
    def to_text(self):
        root = self.root
        ET.indent(root, space=" ")
        txt = ET.tostring(root, encoding="unicode", short_empty_elements=True)
        txt = txt.replace(" />", "/>")
        txt += "\n"
        if self.crlf:
            txt = txt.replace("\r\n", "\n").replace("\n", "\r\n")
        return txt

    def set_profile_name(self, name):
        self.root.set("profileName", name)
        hdr = self.root.find("CustomisationUIHeader")
        if hdr is not None:
            hdr.set("label", name)

    def save(self, out_path, backup=True, rename_profile=True):
        """Schreibt die Datei. Existiert sie schon, wird vorher eine .bak-Kopie angelegt."""
        bak = None
        if rename_profile:
            self.set_profile_name(profile_name_for(out_path))
        if os.path.exists(out_path) and backup:
            bak = out_path + ".bak_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            shutil.copy2(out_path, bak)
        txt = self.to_text()
        ET.fromstring(txt)  # Selbsttest: muss wieder parsebar sein
        with open(out_path, "w", encoding="utf-8", newline="") as f:
            f.write(txt)
        self.dirty = False
        return out_path, bak


def sync_numbering(lay, mappings_dir):
    """Gleicht lay.devices mit der Nummerierung ab, die das Spiel aktuell vergibt.
    Reihenfolge: Game.log (was das Spiel beim Start vergeben hat) -> actionmaps.xml (letzter
    Spielstand) -> DirectInput. -> dict(source, path, mtime, mapping, changed, same_file, dinput)"""
    import sc_data
    live = sc_data.live_numbering(mappings_dir)
    info = dict(source=None, path=None, mtime=None, mapping={}, changed=False, same_file=False,
                dinput=live["dinput"])
    src = live["log"] or live["current"]
    if not src:
        return info
    path, mtime, devs = src
    info.update(source="log" if live["log"] else "current", path=path, mtime=mtime)
    if lay.path and os.path.abspath(path) == os.path.abspath(lay.path):
        info["same_file"] = True
        return info
    if not devs:
        return info
    _m, matched, _miss = sc_core.build_mapping(lay.devices, devs)
    mapping = {s[0]: c[0] for s, c, _how in matched}
    info["mapping"] = mapping
    info["changed"] = lay.renumber(mapping, {d[0]: d[1] for d in devs})
    return info


def edited_name(path):
    b, _e = os.path.splitext(os.path.basename(path))
    b = re.sub(r"_edited(_\d+)?$", "", b)
    return b + "_edited.xml"


def profile_name_for(path):
    b = os.path.splitext(os.path.basename(path))[0]
    b = re.sub(r"^layout_", "", b)
    return re.sub(r"_exported$", "", b)
