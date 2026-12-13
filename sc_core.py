#!/usr/bin/env python3
"""SC Joystick Remap - ordnet Star-Citizen-Bindings per Geraetename/GUID neu zu.

Idee: Quelle = XML mit deinen guten Bindings (alte jsN-Nummern).
      Aktuell = frisch exportierte XML (zeigt die AKTUELLE Windows-Reihenfolge).
Das Tool schreibt die Bindings der Quelle so um, dass jedes Geraet wieder
seine Bindings bekommt, auch wenn die Nummer sich geaendert hat.

GUI:  python sc_js_remap.py
CLI:  python sc_js_remap.py QUELLE.xml AKTUELL.xml [AUSGABE.xml] [--dry]
"""
import re, sys, shutil, os, datetime

OPT_RE = re.compile(r'(<options type="joystick" instance=")(\d+)(" Product=")([^"]*)(")')
HDR_RE = re.compile(r'(<joystick instance=")(\d+)("\s*/>)')
BIND_RE = re.compile(r'(\binput=")js(\d+)(_)')

def read(p):
    with open(p, 'r', encoding='utf-8-sig', newline='') as f:
        return f.read()

def devices(text):
    """-> Liste (instance, product_voll, name, guid)"""
    out = []
    for m in OPT_RE.finditer(text):
        prod = m.group(4)
        mm = re.match(r'(.*?)\s*\{([0-9A-Fa-f\-]+)\}\s*$', prod)
        name, guid = (mm.group(1).strip(), mm.group(2).upper()) if mm else (prod.strip(), '')
        out.append((int(m.group(2)), prod, name, guid))
    return out

def build_mapping(src, cur):
    """old_instance -> new_instance. Erst exakte GUID, dann Name, jeweils in Reihenfolge."""
    mapping, used_cur, info = {}, set(), []
    for key in ('guid', 'name'):
        for s in src:
            if s[0] in mapping:
                continue
            for c in cur:
                if c[0] in used_cur:
                    continue
                ok = (s[3] and s[3] == c[3]) if key == 'guid' else (s[2].lower() == c[2].lower())
                if ok:
                    mapping[s[0]] = c[0]; used_cur.add(c[0])
                    info.append((s, c, 'GUID' if key == 'guid' else 'Name'))
                    break
    # Nicht gefundene Quell-Geraete: freie Nummern hinter allen aktuellen
    nxt = max([c[0] for c in cur] + list(mapping.values()) + [0]) + 1
    missing = []
    for s in src:
        if s[0] not in mapping:
            mapping[s[0]] = nxt; nxt += 1; missing.append(s)
    return mapping, info, missing

def remap(src_text, cur_text):
    src, cur = devices(src_text), devices(cur_text)
    if not src or not cur:
        raise ValueError('Keine Joystick-Geraete in einer der Dateien gefunden.')
    mapping, info, missing = build_mapping(src, cur)
    cur_prod = {c[0]: c[1] for c in cur}
    # Reihenfolge erhalten: sicher in einem Durchlauf ersetzen (kein Zwischenwert noetig)
    def f_opt(m):
        new = mapping[int(m.group(2))]
        prod = cur_prod.get(new, m.group(4))
        return f'{m.group(1)}{new}{m.group(3)}{prod}{m.group(5)}'
    def f_hdr(m): return f'{m.group(1)}{mapping.get(int(m.group(2)), int(m.group(2)))}{m.group(3)}'
    def f_bind(m):
        n = int(m.group(2)); return f'{m.group(1)}js{mapping.get(n, n)}{m.group(3)}'
    out = OPT_RE.sub(f_opt, src_text)
    out = HDR_RE.sub(f_hdr, out)
    out = BIND_RE.sub(f_bind, out)
    extra = [c for c in cur if c[0] not in set(mapping.values())]
    return out, mapping, info, missing, extra

def report(mapping, info, missing, extra):
    L = ['Zuordnung (alt -> neu):']
    for s, c, how in info:
        L.append(f'  js{s[0]} -> js{c[0]}   {s[2]}   [{how}]' + ('' if s[0] != c[0] else '  (unveraendert)'))
    for s in missing:
        L.append(f'  js{s[0]} -> js{mapping[s[0]]}   {s[2]}   [NICHT in aktueller Datei - Bindings bleiben, aber ohne Geraet]')
    for c in extra:
        L.append(f'  (neu, ohne Quell-Bindings) js{c[0]}  {c[2]}')
    return '\n'.join(L)

def run(src_p, cur_p, out_p=None, dry=False):
    out, mapping, info, missing, extra = remap(read(src_p), read(cur_p))
    rep = report(mapping, info, missing, extra)
    if dry:
        return rep, None
    if not out_p:
        b, e = os.path.splitext(src_p)
        out_p = b + '_remapped' + e
    if os.path.exists(out_p):
        shutil.copy2(out_p, out_p + '.bak_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
    with open(out_p, 'w', encoding='utf-8', newline='') as f:
        f.write(out)
    return rep, out_p

def gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext
    d = r'D:\SC\StarCitizen\PTU\user\client\0\controls\mappings'
    root = tk.Tk(); root.title('SC Joystick Remap'); root.geometry('820x560')
    sv, cv = tk.StringVar(), tk.StringVar()
    def pick(v, t):
        p = filedialog.askopenfilename(title=t, initialdir=d if os.path.isdir(d) else None,
                                       filetypes=[('XML', '*.xml'), ('Alle', '*.*')])
        if p: v.set(p)
    for i, (lbl, v) in enumerate((('1) QUELLE: XML mit deinen guten Bindings', sv),
                                  ('2) AKTUELL: frisch exportierte XML (jetzige Reihenfolge)', cv))):
        tk.Label(root, text=lbl, anchor='w').grid(row=i, column=0, sticky='w', padx=8, pady=4)
        tk.Entry(root, textvariable=v, width=70).grid(row=i, column=1)
        tk.Button(root, text='...', command=lambda v=v, l=lbl: pick(v, l)).grid(row=i, column=2, padx=4)
    box = scrolledtext.ScrolledText(root, width=98, height=24)
    box.grid(row=3, column=0, columnspan=3, padx=8, pady=8)
    def go(dry):
        try:
            rep, o = run(sv.get(), cv.get(), None, dry)
        except Exception as e:
            messagebox.showerror('Fehler', str(e)); return
        box.delete('1.0', 'end'); box.insert('end', rep + ('\n\nVorschau - nichts geschrieben.' if dry else f'\n\nGeschrieben: {o}\nIn Star Citizen: Controls > Import und die neue Datei waehlen.'))
    tk.Button(root, text='Vorschau', command=lambda: go(True)).grid(row=2, column=0, pady=4)
    tk.Button(root, text='Neu zuordnen und speichern', command=lambda: go(False)).grid(row=2, column=1)
    root.mainloop()

if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    if len(a) < 2:
        gui()
    else:
        rep, o = run(a[0], a[1], a[2] if len(a) > 2 else None, '--dry' in sys.argv)
        print(rep); print('Geschrieben:', o) if o else print('(Vorschau)')


# ---------- Bindings lesen (Grundlage fuer spaeteren Editor) ----------
ACTMAP_RE = re.compile(r'<actionmap name="([^"]*)">(.*?)</actionmap>', re.S)
ACTION_RE = re.compile(r'<action name="([^"]*)">(.*?)</action>', re.S)
REBIND_RE = re.compile(r'<rebind\b[^>]*\binput="([^"]*)"')

def bindings(text):
    """-> Liste dicts: map, action, input, dev ('js1','kb1','mo1'...), key, unbound"""
    out = []
    for am in ACTMAP_RE.finditer(text):
        for ac in ACTION_RE.finditer(am.group(2)):
            for rb in REBIND_RE.finditer(ac.group(2)):
                inp = rb.group(1)
                dev, _, key = inp.partition('_')
                out.append(dict(map=am.group(1), action=ac.group(1), input=inp, dev=dev,
                                key=key.strip(), unbound=(key.strip() == '')))
    return out
