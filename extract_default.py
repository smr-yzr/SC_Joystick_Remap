"""Kommandozeile: einen Eintrag aus Data.p4k lesen (CryXmlB -> XML).

    python extract_default.py <Data.p4k> <ausgabe> [interner_pfad]

Standard-Pfad: Data\\Libs\\Config\\defaultProfile.xml. Die App selbst nutzt dafuer gamedata.py.
"""
import sys
import p4k

if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    src, out = sys.argv[1], sys.argv[2]
    name = sys.argv[3] if len(sys.argv) > 3 else "Data\\Libs\\Config\\defaultProfile.xml"
    info = p4k.find_entries(src, [name]).get(p4k.norm(name))
    if not info:
        sys.exit("%s nicht gefunden" % name)
    print("Datei:", info["name"], "Methode", info["method"], "komp", info["comp"], "roh", info["uncomp"])
    data = p4k.read_entry(src, info)
    if data[:7] == b"CryXmlB":
        with open(out, "w", encoding="utf-8") as f:
            f.write(p4k.cryxml_to_xml(data))
    else:
        with open(out, "wb") as f:
            f.write(data)
    print("OK ->", out)
