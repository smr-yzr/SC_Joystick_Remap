"""Liest Data/Libs/Config/defaultProfile.xml aus Data.p4k und wandelt CryXmlB in normales XML."""
import struct, sys, os, re
from xml.sax.saxutils import escape, quoteattr

P4K = sys.argv[1]
OUT = sys.argv[2]
T = (sys.argv[3] if len(sys.argv) > 3 else "data\\libs\\config\\defaultprofile.xml").lower().encode()
TARGETS = [T, T.replace(b"\\", b"/")]

f = open(P4K, "rb")
f.seek(0, 2); size = f.tell()
tail_len = min(size, 1 << 20)
f.seek(size - tail_len); tail = f.read()
i = tail.rfind(b"PK\x05\x06")
cd_size, cd_off = struct.unpack_from("<II", tail, i + 12)
j = tail.rfind(b"PK\x06\x07")
if j >= 0:
    z64 = struct.unpack_from("<Q", tail, j + 8)[0]
    f.seek(z64); r = f.read(56)
    cd_size, cd_off = struct.unpack_from("<QQ", r, 40)
print("Central dir:", cd_size // (1 << 20), "MB")
f.seek(cd_off)
cd = f.read(cd_size)
low = cd.lower()
pos = -1
for t in TARGETS:
    pos = low.find(t)
    if pos >= 0: break
if pos < 0:
    sys.exit("defaultProfile.xml nicht gefunden")
rec = pos - 46
assert cd[rec:rec + 4] == b"PK\x01\x02", "Header-Fehler"
method = struct.unpack_from("<H", cd, rec + 10)[0]
comp, uncomp = struct.unpack_from("<II", cd, rec + 20)
nlen, xlen, clen = struct.unpack_from("<HHH", cd, rec + 28)
loff = struct.unpack_from("<I", cd, rec + 42)[0]
name = cd[rec + 46:rec + 46 + nlen]
extra = cd[rec + 46 + nlen:rec + 46 + nlen + xlen]
k = 0; encrypted = False
while k + 4 <= len(extra):
    hid, hl = struct.unpack_from("<HH", extra, k)
    d = extra[k + 4:k + 4 + hl]
    if hid == 1:
        vals = list(struct.unpack_from("<%dQ" % (hl // 8), d))
        if uncomp == 0xFFFFFFFF: uncomp = vals.pop(0)
        if comp == 0xFFFFFFFF: comp = vals.pop(0)
        if loff == 0xFFFFFFFF: loff = vals.pop(0)
    if hid == 0x5003 and len(d) >= 4:
        encrypted = struct.unpack_from("<I", d, 0)[0] == 1
    k += 4 + hl
print("Datei:", name.decode(errors="replace"), "Methode", method, "komp", comp, "roh", uncomp, "verschl.", encrypted)
f.seek(loff); lh = f.read(30)
ln, lx = struct.unpack_from("<HH", lh, 26)
f.seek(loff + 30 + ln + lx)
data = f.read(comp)
if encrypted:
    sys.exit("Datei ist verschluesselt - nicht unterstuetzt")
if method == 100:
    import zstandard
    data = zstandard.ZstdDecompressor().decompress(data, max_output_size=uncomp)
elif method == 8:
    import zlib
    data = zlib.decompress(data, -15)
open(OUT + ".raw", "wb").write(data)

if data[:7] == b"CryXmlB":
    def parse(endian):
        h = struct.unpack_from(endian + "9I", data, 8)
        return h
    h = struct.unpack_from("<9I", data, 8); E = "<"
    if h[0] != len(data):
        h = struct.unpack_from(">9I", data, 8); E = ">"
    flen, nto, nc, ato, ac, cto, cc, sdo, sds = h
    sd = data[sdo:sdo + sds]
    def s(o):
        e = sd.find(b"\0", o); return sd[o:e].decode("utf-8", "replace")
    nodes = [struct.unpack_from(E + "IIHHiiii", data, nto + n * 28) for n in range(nc)]
    attrs = [struct.unpack_from(E + "II", data, ato + a * 8) for a in range(ac)]
    childs = [struct.unpack_from(E + "i", data, cto + c * 4)[0] for c in range(cc)]
    out = ['<?xml version="1.0" encoding="utf-8"?>']
    def emit(n, depth):
        tag, cont, na, nch, par, fa, fc, _ = nodes[n]
        at = "".join(" %s=%s" % (s(attrs[fa + a][0]), quoteattr(s(attrs[fa + a][1]))) for a in range(na))
        pad = " " * depth
        text = s(cont)
        if nch == 0 and not text:
            out.append("%s<%s%s/>" % (pad, s(tag), at)); return
        out.append("%s<%s%s>%s" % (pad, s(tag), at, escape(text)))
        for c in range(nch):
            emit(childs[fc + c], depth + 1)
        out.append("%s</%s>" % (pad, s(tag)))
    emit(0, 0)
    open(OUT, "w", encoding="utf-8").write("\n".join(out))
else:
    open(OUT, "wb").write(data)
os.remove(OUT + ".raw")
print("OK ->", OUT, os.path.getsize(OUT), "Bytes")
