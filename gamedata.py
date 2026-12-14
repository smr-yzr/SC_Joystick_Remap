"""Spieldaten (defaultProfile.xml, global_en.ini, global_de.ini) zur Laufzeit aus der eigenen
Star-Citizen-Installation holen.

- Data.p4k wird ueber den Mappings-/actionmaps-Pfad gefunden (Ordner nach oben, bis Data.p4k daneben liegt),
  sonst ueber einen gespeicherten Spielordner (settings.json: game_dir) oder typische Installationspfade.
- Nur die drei Eintraege werden gelesen und nach %APPDATA%\\SC_Joystick_Remap\\gamedata\\<KANAL>\\ entpackt.
  Groesse/Zeitstempel der p4k stehen in meta.json; nach einem Patch wird automatisch neu entpackt.
- In den Spielordner wird nie geschrieben.
- Ohne p4k: Dateien neben app.py / <exe>\\_tools (Entwickler-Fallback) oder ein alter Cache.
"""
import os, re, json, threading, time
import p4k
import i18n
import sc_data

CHANNELS = ("LIVE", "PTU", "EPTU", "TECH-PREVIEW", "HOTFIX")
# (Dateiname im Cache, Pfad in Data.p4k, Pflicht)
FILES = (("defaultProfile.xml", "Data\\Libs\\Config\\defaultProfile.xml", True),
         ("global_en.ini", "Data\\Localization\\english\\global.ini", True),
         ("global_de.ini", "Data\\Localization\\german_(germany)\\global.ini", False))
META = "meta.json"
META_VERSION = 1
_ROOTS = ("{d}\\SC\\StarCitizen", "{d}\\Program Files\\Roberts Space Industries\\StarCitizen",
          "{d}\\Roberts Space Industries\\StarCitizen", "{d}\\StarCitizen", "{d}\\Games\\StarCitizen")


# ---------------------------------------------------------------- Installation finden
def channel_dir_of(path, levels=10):
    """Ordner oberhalb von path (Datei oder Ordner), der Data.p4k enthaelt - oder None.
    D:\\SC\\StarCitizen\\PTU\\user\\client\\0\\Profiles\\default\\actionmaps.xml -> D:\\SC\\StarCitizen\\PTU"""
    if not path:
        return None
    d = os.path.abspath(path)
    if not os.path.isdir(d):
        d = os.path.dirname(d)
    for _ in range(levels):
        if os.path.isfile(os.path.join(d, "Data.p4k")):
            return d
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
    return None


def channel_hint(path):
    """Kanalname aus einem Pfad ablesen (auch wenn dort keine p4k liegt), z. B. '...\\PTU\\user\\...' -> 'PTU'."""
    parts = [p.upper() for p in re.split(r"[\\/]+", path or "")]
    for p in reversed(parts):
        if p in CHANNELS:
            return p
    return None


def channel_name(chdir):
    n = re.sub(r"[^A-Z0-9_-]+", "_", os.path.basename(os.path.normpath(chdir)).upper()).strip("_")
    return n or "GAME"


def resolve_game_dir(d, prefer=None):
    """Vom Nutzer gewaehlten Ordner auf den Kanalordner mit Data.p4k abbilden.
    Akzeptiert den Kanalordner selbst, einen Unterordner davon oder den StarCitizen-Stammordner."""
    if not d or not os.path.isdir(d):
        return None
    c = channel_dir_of(d)
    if c:
        return c
    order = ([prefer] if prefer else []) + [ch for ch in CHANNELS if ch != prefer]
    for ch in order:
        sub = os.path.join(d, ch)
        if os.path.isfile(os.path.join(sub, "Data.p4k")):
            return sub
    return None


def install_candidates():
    out = []
    if os.name != "nt":
        return out
    for drive in ("C:", "D:", "E:", "F:", "G:"):
        for r in _ROOTS:
            out.append(r.format(d=drive))
    return out


def find_install(mappings_dir=None, game_dir=None):
    """-> Kanalordner mit Data.p4k oder None. Reihenfolge: Pfad der Mappings/actionmaps, gespeicherter
    Spielordner, typische Installationspfade (bevorzugt derselbe Kanal wie im Mappings-Pfad)."""
    c = channel_dir_of(mappings_dir)
    if c:
        return c
    hint = channel_hint(mappings_dir)
    c = resolve_game_dir(game_dir, hint)
    if c:
        return c
    for root in install_candidates():
        c = resolve_game_dir(root, hint)
        if c:
            return c
    return None


# ---------------------------------------------------------------- Cache
def cache_root():
    env = os.environ.get("SCJM_GAMEDATA")
    if env:
        return env
    return os.path.join(os.path.dirname(i18n.settings_path()), "gamedata")


def cache_dir(channel):
    return os.path.join(cache_root(), channel)


def p4k_signature(p4k_path):
    st = os.stat(p4k_path)
    return {"size": st.st_size, "mtime": round(st.st_mtime, 3)}


def read_meta(cdir):
    try:
        with open(os.path.join(cdir, META), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def cached_files(cdir):
    """{Dateiname: Pfad} fuer vorhandene Cache-Dateien."""
    out = {}
    for name, _src, _req in FILES:
        p = os.path.join(cdir, name)
        if os.path.isfile(p):
            out[name] = p
    return out


def _complete(files):
    return all(name in files for name, _s, req in FILES if req)


def cache_valid(cdir, p4k_path):
    m = read_meta(cdir)
    if not m or m.get("version") != META_VERSION:
        return False
    try:
        sig = p4k_signature(p4k_path)
    except OSError:
        return False
    return (os.path.normcase(os.path.abspath(m.get("p4k", ""))) == os.path.normcase(os.path.abspath(p4k_path))
            and m.get("size") == sig["size"] and m.get("mtime") == sig["mtime"]
            and _complete(cached_files(cdir)))


def _inside(child, parent):
    try:
        c, p = os.path.normcase(os.path.abspath(child)), os.path.normcase(os.path.abspath(parent))
        return os.path.commonpath([c, p]) == p
    except ValueError:
        return False


def _write_atomic(path, data):
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def extract(p4k_path, cdir, progress=None):
    """Die drei Dateien aus Data.p4k nach cdir entpacken. progress(anteil 0..1).
    Liest nur EOCD, zentrales Verzeichnis und die drei Eintraege. -> {Dateiname: Pfad}"""
    if _inside(cdir, os.path.dirname(os.path.abspath(p4k_path))):
        raise p4k.P4KError("Cache-Ordner liegt im Spielordner - abgebrochen")
    prog = progress or (lambda f: None)
    sig = p4k_signature(p4k_path)
    found = p4k.find_entries(p4k_path, [src for _n, src, _r in FILES],
                             progress=lambda d, t: prog(0.85 * d / max(t, 1)))
    missing = [src for _n, src, req in FILES if req and p4k.norm(src) not in found]
    if missing:
        raise p4k.P4KError("nicht in Data.p4k gefunden: " + ", ".join(missing))
    os.makedirs(cdir, exist_ok=True)
    try:
        os.remove(os.path.join(cdir, META))          # waehrend des Schreibens ungueltig
    except OSError:
        pass
    out = {}
    for i, (name, src, _req) in enumerate(FILES):
        dst = os.path.join(cdir, name)
        info = found.get(p4k.norm(src))
        if info is None:                              # optional (z. B. Deutsch fehlt) -> alte Datei weg
            if os.path.exists(dst):
                os.remove(dst)
            continue
        data = p4k.read_entry(p4k_path, info)
        if name.endswith(".xml"):
            data = p4k.cryxml_to_xml(data).encode("utf-8")
        _write_atomic(dst, data)
        out[name] = dst
        prog(0.85 + 0.15 * (i + 1) / len(FILES))
    meta = dict(version=META_VERSION, p4k=os.path.abspath(p4k_path), files=sorted(out),
                extracted=time.strftime("%Y-%m-%d %H:%M:%S"), **sig)
    _write_atomic(os.path.join(cdir, META), json.dumps(meta, indent=2).encode("utf-8"))
    prog(1.0)
    return out


def dev_files():
    """Entwickler-Fallback: Dateien neben app.py bzw. <exe>\\_tools."""
    out = {}
    for name, _s, _r in FILES:
        p = sc_data.find_data(name)
        if p:
            out[name] = p
    return out


def any_cache(prefer=None):
    """Bester vorhandener vollstaendiger Cache (fuer den Fall, dass die p4k gerade fehlt)."""
    root = cache_root()
    try:
        chans = sorted(os.listdir(root))
    except OSError:
        return None, {}
    if prefer in chans:
        chans.remove(prefer); chans.insert(0, prefer)
    for ch in chans:
        files = cached_files(os.path.join(root, ch))
        if _complete(files):
            return ch, files
    return None, {}


# ---------------------------------------------------------------- Ablauf fuer die App
class Plan:
    """Ergebnis der schnellen Pruefung beim Start (nur stat()-Aufrufe, kein Lesen der p4k).
    files  : sofort ladbare Dateien
    source : 'cache' | 'cache_old' | 'cache_offline' | 'dev' | None
    extract: True -> im Hintergrund (neu) entpacken"""

    def __init__(self, mappings_dir=None, game_dir=None):
        self.chdir = find_install(mappings_dir, game_dir)
        self.p4k = os.path.join(self.chdir, "Data.p4k") if self.chdir else None
        self.channel = channel_name(self.chdir) if self.chdir else channel_hint(mappings_dir)
        self.cdir = cache_dir(self.channel) if self.channel else None
        self.files, self.source, self.extract = {}, None, False
        if self.p4k:
            if cache_valid(self.cdir, self.p4k):
                self.files, self.source = cached_files(self.cdir), "cache"
                return
            self.extract = True
            old = cached_files(self.cdir)
            if _complete(old):
                self.files, self.source = old, "cache_old"
                return
        else:
            ch, files = any_cache(self.channel)
            if files:
                self.files, self.source, self.channel = files, "cache_offline", ch
                self.cdir = cache_dir(ch)
                return
        dev = dev_files()
        if _complete(dev):
            self.files, self.source = dev, "dev"


class Extractor(threading.Thread):
    """Hintergrund-Entpacken. Die GUI fragt state/progress/files/error per after() ab."""

    def __init__(self, p4k_path, cdir):
        super().__init__(daemon=True)
        self.p4k, self.cdir = p4k_path, cdir
        self.state, self.progress, self.files, self.error = "running", 0.0, {}, None

    def run(self):
        try:
            self.files = extract(self.p4k, self.cdir, progress=self._prog)
            self.state = "done"
        except Exception as ex:          # noqa: BLE001 - Fehler wird in der GUI angezeigt
            self.error = ex
            self.state = "error"

    def _prog(self, f):
        self.progress = max(0.0, min(1.0, f))
