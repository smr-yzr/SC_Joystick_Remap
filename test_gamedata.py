"""Tests fuer p4k.py / gamedata.py mit einer synthetischen, kleinen p4k-artigen Datei
(ZIP64, zstd = Methode 100, CryXmlB). Ein Test gegen eine echte Data.p4k ist damit NICHT ersetzt.

    python3 test_gamedata.py
"""
import os, sys, json, shutil, struct, tempfile, time, zlib, subprocess
import xml.etree.ElementTree as ET
import zstandard

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="scjm_gd_", dir=os.environ.get("TMPDIR") or None)
os.environ["SCJM_SETTINGS"] = os.path.join(TMP, "appdata", "settings.json")
os.environ.pop("SCJM_GAMEDATA", None)
import p4k, gamedata, sc_data, i18n  # noqa: E402

FAILS = []


def check(cond, what):
    print(("  ok   " if cond else "  FAIL ") + what)
    if not cond:
        FAILS.append(what)


# ---------------------------------------------------------------- synthetische Daten
def to_cryxml(xml_text):
    """Minimaler CryXmlB-Encoder (Gegenstueck zu p4k.cryxml_to_xml)."""
    root = ET.fromstring(xml_text)
    strings, sidx = bytearray(), {}

    def S(t):
        t = t or ""
        if t not in sidx:
            sidx[t] = len(strings); strings.extend(t.encode("utf-8") + b"\0")
        return sidx[t]
    nodes, attrs, childs = [], [], []
    order = [(root, -1)]
    i = 0
    idx_of = {}
    while i < len(order):                   # Breitensuche: Kinder eines Knotens liegen zusammen
        el, par = order[i]
        idx_of[id(el)] = i
        nodes.append([el, par]); i += 1
        for c in el:
            order.append((c, len(nodes) - 1))
    recs = []
    for n, (el, par) in enumerate(nodes):
        fa = len(attrs)
        for k, v in el.attrib.items():
            attrs.append((S(k), S(v)))
        kids = list(el)
        fc = len(childs)
        childs.extend(idx_of[id(c)] for c in kids)
        recs.append(struct.pack("<IIHHiiii", S(el.tag), S((el.text or "").strip()), len(el.attrib), len(kids),
                                par, fa, fc, 0))
    nt = b"".join(recs); at = b"".join(struct.pack("<II", *a) for a in attrs)
    ct = b"".join(struct.pack("<i", c) for c in childs)
    hdr = 8 + 36
    nto = hdr; ato = nto + len(nt); cto = ato + len(at); sdo = cto + len(ct)
    total = sdo + len(strings)
    head = b"CryXmlB\0" + struct.pack("<9I", total, nto, len(recs), ato, len(attrs), cto, len(childs), sdo, len(strings))
    return head + nt + at + ct + bytes(strings)


def make_p4k(path, entries, filler=0, dummies=0):
    """entries: [(name, data, method)], method 100=zstd, 8=deflate, 0=stored. ZIP64-EOCD, zip64-Extra fuer loff,
    0x5003-Extra (unverschluesselt) wie in Data.p4k."""
    cd = bytearray()
    cz = zstandard.ZstdCompressor()
    allents = list(entries)
    allents += [("Data\\Dummy\\file_%05d.txt" % k, b"x%d" % k, 0) for k in range(dummies)]
    if filler:
        allents.insert(0, ("Data\\Objects\\big_filler.bin", b"\0" * filler, 0))
    with open(path, "wb") as f:
        for name, data, method in allents:
            comp = cz.compress(data) if method == 100 else (zlib.compress(data, 6)[2:-4] if method == 8 else data)
            nb = name.encode()
            loff = f.tell()
            f.write(struct.pack("<4sHHHHHIIIHH", b"PK\x03\x04", 45, 0, method, 0, 0, zlib.crc32(data),
                                len(comp), len(data), len(nb), 0) + nb)
            f.write(comp)
            extra = struct.pack("<HHQ", 1, 8, loff) + struct.pack("<HHI", 0x5003, 4, 0)
            cd += struct.pack("<4sHHHHHHIIIHHHHHII", b"PK\x01\x02", 45, 45, 0, method, 0, 0, zlib.crc32(data),
                              len(comp), len(data), len(nb), len(extra), 0, 0, 0, 0, 0xFFFFFFFF) + nb + extra
        cd_off = f.tell(); f.write(cd)
        z64 = f.tell()
        n = len(allents)
        f.write(struct.pack("<4sQHHIIQQQQ", b"PK\x06\x06", 44, 45, 45, 0, 0, n, n, len(cd), cd_off))
        f.write(struct.pack("<4sIQI", b"PK\x06\x07", 0, z64, 1))
        f.write(struct.pack("<4sHHHHIIH", b"PK\x05\x06", 0, 0, 0xFFFF, 0xFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 0))


DEV_PROFILE = os.path.join(HERE, "defaultProfile.xml")
if os.path.isfile(DEV_PROFILE):
    PROFILE_XML = open(DEV_PROFILE, encoding="utf-8-sig").read()
else:
    PROFILE_XML = ('<profile><actionmap name="spaceship_movement" UILabel="@ui_m" UICategory="@ui_c">'
                   '<action name="v_pitch" joystick="y" UILabel="@ui_pitch"/></actionmap></profile>')
EN_INI = "ui_m=Movement\nui_c=Flight\nui_pitch=Pitch\n".encode("utf-8-sig")
DE_INI = "ui_m=Bewegung\nui_c=Flug\nui_pitch=Nicken\n".encode("utf-8-sig")
if os.path.isfile(os.path.join(HERE, "global_en.ini")):
    EN_INI = open(os.path.join(HERE, "global_en.ini"), "rb").read()
    DE_INI = open(os.path.join(HERE, "global_de.ini"), "rb").read()
CRY = to_cryxml(PROFILE_XML)
ENTRIES = [("Data\\Libs\\Config\\defaultProfile.xml", CRY, 100),
           ("Data\\Localization\\english\\global.ini", EN_INI, 100),
           ("Data\\Localization\\german_(germany)\\global.ini", DE_INI, 100)]


def install(channel):
    """Fake-Installation: <TMP>/SC/StarCitizen/<channel>/{Data.p4k, user/client/0/...}"""
    ch = os.path.join(TMP, "SC", "StarCitizen", channel)
    for sub in ("user/client/0/Profiles/default", "user/client/0/controls/mappings"):
        os.makedirs(os.path.join(ch, sub), exist_ok=True)
    with open(os.path.join(ch, "user/client/0/Profiles/default/actionmaps.xml"), "w") as f:
        f.write("<ActionMaps/>")
    return ch


def snapshot(d):
    return sorted((os.path.relpath(os.path.join(r, n), d), os.path.getsize(os.path.join(r, n)),
                   os.path.getmtime(os.path.join(r, n))) for r, _ds, fs in os.walk(d) for n in fs)


# ---------------------------------------------------------------- Tests
def test_cryxml_roundtrip():
    print("CryXmlB-Konverter")
    a = ET.fromstring(PROFILE_XML.encode("utf-8"))
    b = ET.fromstring(p4k.cryxml_to_xml(CRY).encode("utf-8"))
    ea, eb = list(a.iter()), list(b.iter())
    check(len(ea) == len(eb), "gleiche Knotenzahl (%d)" % len(ea))
    check(all(x.tag == y.tag and x.attrib == y.attrib for x, y in zip(ea, eb)), "Tags/Attribute identisch")


def test_detection():
    print("Installation erkennen")
    for chn in ("LIVE", "PTU", "EPTU", "TECH-PREVIEW"):
        ch = install(chn)
        make_p4k(os.path.join(ch, "Data.p4k"), ENTRIES)
        am = os.path.join(ch, "user", "client", "0", "Profiles", "default", "actionmaps.xml")
        mp = os.path.join(ch, "user", "client", "0", "controls", "mappings")
        check(gamedata.channel_dir_of(am) == ch, f"{chn}: actionmaps.xml -> Kanalordner")
        check(gamedata.channel_dir_of(mp) == ch, f"{chn}: mappings -> Kanalordner")
        check(gamedata.channel_name(ch) == chn, f"{chn}: Kanalname")
    root = os.path.join(TMP, "SC", "StarCitizen")
    check(gamedata.resolve_game_dir(root, "PTU").endswith("PTU"), "Stammordner + Hinweis PTU -> PTU")
    check(gamedata.resolve_game_dir(root).endswith("LIVE"), "Stammordner ohne Hinweis -> LIVE")
    check(gamedata.resolve_game_dir(os.path.join(TMP, "nix")) is None, "ungueltiger Ordner -> None")
    check(gamedata.channel_hint(r"D:\SC\StarCitizen\PTU\user\client\0\controls\mappings") == "PTU",
          "Kanal-Hinweis aus Windows-Pfad")
    check(gamedata.find_install("/does/not/exist", os.path.join(root, "EPTU")).endswith("EPTU"),
          "gespeicherter game_dir als Fallback")


def test_extract_cache_reextract():
    print("Entpacken, Cache, Neu-Entpacken")
    ch = install("PTU")
    pk = os.path.join(ch, "Data.p4k")
    make_p4k(pk, ENTRIES)
    mp = os.path.join(ch, "user", "client", "0", "controls", "mappings")
    game_before = snapshot(ch)
    plan = gamedata.Plan(mp, None)
    exp_cache = os.path.join(TMP, "appdata", "gamedata", "PTU")
    check(plan.p4k == pk and plan.channel == "PTU", "Plan findet Data.p4k + Kanal")
    check(os.path.normpath(plan.cdir) == exp_cache, "Cache unter <settings-Ordner>/gamedata/PTU")
    check(plan.extract and plan.source in ("dev", None), "ohne Cache: extract=True, Fallback=%s" % plan.source)
    job = gamedata.Extractor(plan.p4k, plan.cdir); job.start(); job.join(60)
    check(job.state == "done", "Hintergrund-Thread fertig (%s %s)" % (job.state, job.error))
    files = job.files
    check(sorted(files) == ["defaultProfile.xml", "global_de.ini", "global_en.ini"], "drei Dateien entpackt")
    check(open(files["global_en.ini"], "rb").read() == EN_INI, "global_en.ini byte-identisch")
    check(open(files["global_de.ini"], "rb").read() == DE_INI, "global_de.ini byte-identisch")
    db1 = sc_data.ActionDB(files["defaultProfile.xml"], files["global_en.ini"], files["global_de.ini"], fallback=False)
    ref = os.path.join(TMP, "ref.xml"); open(ref, "w", encoding="utf-8").write(PROFILE_XML)
    en_ref = os.path.join(TMP, "en.ini"); open(en_ref, "wb").write(EN_INI)
    de_ref = os.path.join(TMP, "de.ini"); open(de_ref, "wb").write(DE_INI)
    db0 = sc_data.ActionDB(ref, en_ref, de_ref, fallback=False)
    check(len(db1.actions) == len(db0.actions) > 0, "ActionDB aus Cache = Original (%d Aktionen)" % len(db1.actions))
    check([(a.map, a.name, a.en, a.de, a.kind) for a in db1.actions] ==
          [(a.map, a.name, a.en, a.de, a.kind) for a in db0.actions], "Aktionen/Texte/Typ identisch")
    meta = json.load(open(os.path.join(plan.cdir, "meta.json")))
    st = os.stat(pk)
    check(meta["size"] == st.st_size and meta["mtime"] == round(st.st_mtime, 3), "meta.json: Groesse/mtime")
    check(snapshot(ch) == game_before, "nichts in den Spielordner geschrieben")

    # 2. Start: Cache gueltig -> kein Entpacken
    t0 = os.path.getmtime(files["defaultProfile.xml"])
    plan2 = gamedata.Plan(mp, None)
    check(plan2.source == "cache" and not plan2.extract, "2. Start: Cache gueltig, kein Entpacken")
    check(os.path.getmtime(files["defaultProfile.xml"]) == t0, "Cache-Datei unveraendert")

    # Patch simuliert: nur mtime geaendert
    os.utime(pk, (time.time() + 100, time.time() + 100))
    plan3 = gamedata.Plan(mp, None)
    check(plan3.extract and plan3.source == "cache_old", "mtime geaendert -> alter Cache sofort, Neu-Entpacken")
    gamedata.extract(plan3.p4k, plan3.cdir)
    check(gamedata.Plan(mp, None).source == "cache", "danach wieder gueltig")

    # Patch simuliert: neuer Inhalt (Groesse aendert sich)
    en2 = EN_INI + b"ui_new_key=Brand new\n"
    make_p4k(pk, [ENTRIES[0], ("Data\\Localization\\english\\global.ini", en2, 100), ENTRIES[2]])
    plan4 = gamedata.Plan(mp, None)
    check(plan4.extract, "Groesse geaendert -> Neu-Entpacken")
    gamedata.extract(plan4.p4k, plan4.cdir)
    check(open(os.path.join(plan4.cdir, "global_en.ini"), "rb").read() == en2, "neuer Inhalt im Cache")
    make_p4k(pk, ENTRIES)


def test_reads_only_directory():
    print("Nur Verzeichnis + Eintraege lesen (keine ganze Datei)")
    ch = install("EPTU")
    pk = os.path.join(ch, "Data.p4k")
    make_p4k(pk, ENTRIES, filler=60 << 20)
    size = os.path.getsize(pk)
    read = [0]
    real_open = open

    class Counting:
        def __init__(self, f): self.f = f
        def read(self, n=-1):
            d = self.f.read(n); read[0] += len(d); return d
        def __getattr__(self, k): return getattr(self.f, k)
        def __enter__(self): return self
        def __exit__(self, *a): self.f.close()
    p4k.open = lambda *a, **k: Counting(real_open(*a, **k))
    try:
        gamedata.extract(pk, os.path.join(TMP, "cnt"))
    finally:
        del p4k.open
    # erwartet: 1 MB Dateiende + Verzeichnis + die drei komprimierten Eintraege (~3 MB) - nicht der 60-MB-Fueller
    check(read[0] < 8 << 20 and read[0] < size / 8, "gelesen %.2f MB von %.1f MB" % (read[0] / 1e6, size / 1e6))


def test_chunk_boundaries_and_methods():
    print("Viele Eintraege (Block-Grenzen), deflate/stored, Deutsch fehlt")
    os.makedirs(os.path.join(TMP, "multi"), exist_ok=True)
    pk = os.path.join(TMP, "multi", "Data.p4k")
    ents = [("Data\\Libs\\Config\\defaultProfile.xml", PROFILE_XML.encode(), 8),
            ("Data\\Localization\\english\\global.ini", EN_INI, 0)]
    make_p4k(pk, [("Data\\aaa.txt", b"a", 0)] + ents, dummies=3000)
    old = p4k.CHUNK
    p4k.CHUNK = 4096
    try:
        out = gamedata.extract(pk, os.path.join(TMP, "multi_cache"))
    finally:
        p4k.CHUNK = old
    check(sorted(out) == ["defaultProfile.xml", "global_en.ini"], "deflate + stored, global_de.ini optional")
    check(ET.parse(out["defaultProfile.xml"]).getroot() is not None, "Klartext-XML unveraendert gueltig")
    bad = os.path.join(TMP, "multi", "bad.p4k")
    make_p4k(bad, ents[1:])
    try:
        gamedata.extract(bad, os.path.join(TMP, "bad_cache")); ok = False
    except p4k.P4KError as ex:
        ok = "defaultProfile" in str(ex)
    check(ok, "fehlende defaultProfile.xml -> klarer Fehler")


def test_no_p4k_fallbacks():
    print("Ohne Data.p4k")
    nowhere = os.path.join(TMP, "nowhere", "PTU", "user", "client", "0", "controls", "mappings")
    os.makedirs(nowhere, exist_ok=True)
    plan = gamedata.Plan(nowhere, None)
    check(plan.p4k is None and plan.source == "cache_offline" and plan.channel == "PTU",
          "Kanal PTU ohne p4k -> gespeicherte Kopie")
    os.environ["SCJM_GAMEDATA"] = os.path.join(TMP, "empty_cache")
    try:
        plan = gamedata.Plan(nowhere, None)
        dev = os.path.isfile(os.path.join(HERE, "defaultProfile.xml"))
        check(plan.source == ("dev" if dev else None), "ohne Cache -> Entwickler-Dateien (%s)" % plan.source)
        real = sc_data.find_data
        sc_data.find_data = lambda *a, **k: None
        try:
            plan = gamedata.Plan(nowhere, None)
        finally:
            sc_data.find_data = real
        check(plan.source is None and not plan.files and not plan.extract, "gar nichts -> leer, kein Absturz")
        db = sc_data.ActionDB(None, None, None, fallback=False)
        check(db.actions == [], "leere ActionDB ohne Dateien")
    finally:
        os.environ.pop("SCJM_GAMEDATA", None)


def test_cli():
    print("extract_default.py (Kommandozeile)")
    pk = os.path.join(TMP, "SC", "StarCitizen", "PTU", "Data.p4k")
    out = os.path.join(TMP, "cli.xml")
    r = subprocess.run([sys.executable, os.path.join(HERE, "extract_default.py"), pk, out], capture_output=True, text=True)
    check(r.returncode == 0 and ET.parse(out).getroot().tag == ET.fromstring(PROFILE_XML.encode()).tag,
          "CLI entpackt defaultProfile.xml")


if __name__ == "__main__":
    try:
        test_cryxml_roundtrip()
        test_detection()
        test_extract_cache_reextract()
        test_reads_only_directory()
        test_chunk_boundaries_and_methods()
        test_no_p4k_fallbacks()
        test_cli()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("\n%s  (%d Fehler)" % ("ALLE TESTS OK" if not FAILS else "FEHLER", len(FAILS)))
    sys.exit(1 if FAILS else 0)
