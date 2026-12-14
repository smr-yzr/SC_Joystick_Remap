"""Minimaler Leser fuer Star Citizens Data.p4k (ZIP64, Eintraege zstd = Methode 100 / deflate / stored).

Gelesen werden nur das Dateiende (EOCD), das zentrale Verzeichnis (blockweise) und die gesuchten
Eintraege - niemals die ganze (~100 GB grosse) Datei. CryXmlB-Dateien werden in normales XML gewandelt.
"""
import os, struct, zlib
from xml.sax.saxutils import escape, quoteattr

CHUNK = 8 << 20


class P4KError(Exception):
    pass


def norm(name):
    """Eintragsname vergleichbar machen: Kleinbuchstaben, '/' als Trenner."""
    if isinstance(name, bytes):
        name = name.decode("utf-8", "replace")
    return name.replace("\\", "/").lower().lstrip("/")


def _central_dir(f, size):
    tail_len = min(size, 1 << 20)
    f.seek(size - tail_len)
    tail = f.read(tail_len)
    i = tail.rfind(b"PK\x05\x06")
    if i < 0 or i + 22 > len(tail):
        raise P4KError("kein ZIP-Verzeichnisende gefunden")
    n_entries, cd_size, cd_off = struct.unpack_from("<HII", tail, i + 10)
    j = tail.rfind(b"PK\x06\x07", 0, i + 1)
    if j >= 0:
        z64 = struct.unpack_from("<Q", tail, j + 8)[0]
        f.seek(z64)
        r = f.read(56)
        if r[:4] != b"PK\x06\x06":
            raise P4KError("ZIP64-Verzeichnisende defekt")
        n_entries = struct.unpack_from("<Q", r, 32)[0]
        cd_size, cd_off = struct.unpack_from("<QQ", r, 40)
    if cd_off + cd_size > size:
        raise P4KError("zentrales Verzeichnis ausserhalb der Datei")
    return cd_off, cd_size, n_entries


def _parse_record(buf, p):
    """-> (name_bytes, info, record_len)."""
    method = struct.unpack_from("<H", buf, p + 10)[0]
    comp, uncomp = struct.unpack_from("<II", buf, p + 20)
    nlen, xlen, clen = struct.unpack_from("<HHH", buf, p + 28)
    loff = struct.unpack_from("<I", buf, p + 42)[0]
    name = bytes(buf[p + 46:p + 46 + nlen])
    extra = buf[p + 46 + nlen:p + 46 + nlen + xlen]
    k, encrypted = 0, False
    while k + 4 <= len(extra):
        hid, hl = struct.unpack_from("<HH", extra, k)
        d = extra[k + 4:k + 4 + hl]
        if hid == 1:
            vals = list(struct.unpack_from("<%dQ" % (len(d) // 8), d))
            if uncomp == 0xFFFFFFFF and vals: uncomp = vals.pop(0)
            if comp == 0xFFFFFFFF and vals: comp = vals.pop(0)
            if loff == 0xFFFFFFFF and vals: loff = vals.pop(0)
        elif hid == 0x5003 and len(d) >= 4:
            encrypted = struct.unpack_from("<I", d, 0)[0] == 1
        k += 4 + hl
    info = {"name": name.decode("utf-8", "replace"), "method": method, "comp": comp, "uncomp": uncomp,
            "loff": loff, "encrypted": encrypted}
    return name, info, 46 + nlen + xlen + clen


def find_entries(path, wanted, progress=None):
    """wanted: Liste von Eintragsnamen. -> {norm(name): info}. progress(done_bytes, total_bytes)."""
    targets = {norm(w) for w in wanted}
    found = {}
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        cd_off, cd_size, _n = _central_dir(f, size)
        f.seek(cd_off)
        buf, p, done = b"", 0, 0
        while done < cd_size or p < len(buf):
            if len(buf) - p < 3 * 65536 + 46 and done < cd_size:      # Rest + naechsten Block nachladen
                block = f.read(min(CHUNK, cd_size - done))
                if not block:
                    break
                done += len(block)
                buf = buf[p:] + block
                p = 0
                if progress:
                    progress(done, cd_size)
            if len(buf) - p < 46:
                break
            if buf[p:p + 4] != b"PK\x01\x02":
                raise P4KError("zentrales Verzeichnis defekt (Offset %d)" % (cd_off + done - len(buf) + p))
            nlen = struct.unpack_from("<H", buf, p + 28)[0]
            name_n = norm(buf[p + 46:p + 46 + nlen])
            if name_n in targets:
                _name, info, rl = _parse_record(buf, p)
                found[name_n] = info
                if len(found) == len(targets):
                    break
            else:
                xlen, clen = struct.unpack_from("<HH", buf, p + 30)
                rl = 46 + nlen + xlen + clen
            p += rl
    if progress:
        progress(cd_size, cd_size)
    return found


def read_entry(path, info):
    """Rohdaten (entpackt) eines Eintrags."""
    if info["encrypted"]:
        raise P4KError("%s ist verschluesselt" % info["name"])
    with open(path, "rb") as f:
        f.seek(info["loff"])
        lh = f.read(30)
        if lh[:4] != b"PK\x03\x04":
            raise P4KError("lokaler Header defekt: %s" % info["name"])
        ln, lx = struct.unpack_from("<HH", lh, 26)
        f.seek(info["loff"] + 30 + ln + lx)
        data = f.read(info["comp"])
    m = info["method"]
    if m == 100:
        import zstandard
        return zstandard.ZstdDecompressor().decompress(data, max_output_size=max(info["uncomp"], 1))
    if m == 8:
        return zlib.decompress(data, -15)
    if m == 0:
        return data
    raise P4KError("Kompressionsmethode %d nicht unterstuetzt" % m)


def cryxml_to_xml(data):
    """CryXmlB-Binaerdaten -> XML-Text. Normales XML wird unveraendert (dekodiert) zurueckgegeben."""
    if data[:7] != b"CryXmlB":
        return data.decode("utf-8-sig", "replace")
    h = struct.unpack_from("<9I", data, 8); E = "<"
    if h[0] != len(data):
        h = struct.unpack_from(">9I", data, 8); E = ">"
    _flen, nto, nc, ato, ac, cto, cc, sdo, sds = h
    sd = data[sdo:sdo + sds]

    def s(o):
        e = sd.find(b"\0", o)
        return sd[o:e if e >= 0 else len(sd)].decode("utf-8", "replace")
    nodes = [struct.unpack_from(E + "IIHHiiii", data, nto + n * 28) for n in range(nc)]
    attrs = [struct.unpack_from(E + "II", data, ato + a * 8) for a in range(ac)]
    childs = [struct.unpack_from(E + "i", data, cto + c * 4)[0] for c in range(cc)]
    out = ['<?xml version="1.0" encoding="utf-8"?>']
    stack = [(0, 0, False)]
    while stack:                       # iterativ statt rekursiv (tiefe Baeume)
        n, depth, closing = stack.pop()
        tag, cont, na, nch, _par, fa, fc, _ = nodes[n]
        pad = " " * depth
        if closing:
            out.append("%s</%s>" % (pad, s(tag))); continue
        at = "".join(" %s=%s" % (s(attrs[fa + a][0]), quoteattr(s(attrs[fa + a][1]))) for a in range(na))
        text = s(cont)
        if nch == 0 and not text:
            out.append("%s<%s%s/>" % (pad, s(tag), at)); continue
        if nch == 0:
            out.append("%s<%s%s>%s</%s>" % (pad, s(tag), at, escape(text), s(tag))); continue
        out.append("%s<%s%s>%s" % (pad, s(tag), at, escape(text)))
        stack.append((n, depth, True))
        for c in reversed(range(nch)):
            stack.append((childs[fc + c], depth + 1, False))
    return "\n".join(out)
