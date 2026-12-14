"""Headless-Smoke-Test Sprachumschaltung DE/EN (xvfb)."""
import os, re, sys, time, json, shutil
APPD = '/home/ubuntu/sc_remap_app'
sys.path.insert(0, APPD); sys.argv = ['app.py']
os.environ['SCJM_DEMO'] = '1'
os.environ['LANG'] = 'C.UTF-8'
os.environ.pop('SCJM_LANG', None)
SET = '/home/ubuntu/.tmp/scjm_settings/settings.json'
os.environ['SCJM_SETTINGS'] = SET
shutil.rmtree(os.path.dirname(SET), ignore_errors=True)

# Testordner kopieren (Speichern im Test soll Originale nicht anfassen)
SRC = '/home/ubuntu/sm'
WORK = '/home/ubuntu/.tmp/sm_i18n'
shutil.rmtree(WORK, ignore_errors=True); shutil.copytree(SRC, WORK)
MAPD = os.path.join(WORK, '0/controls/mappings')

import tkinter as tk
from tkinter import messagebox
BOXES = []
def _box(kind):
    def f(title, text, **k):
        BOXES.append((kind, text)); return True
    return f
for k in ('askyesno', 'showinfo', 'showwarning', 'showerror'):
    setattr(messagebox, k, _box(k))

import app as A
import i18n
FAIL = []
def check(cond, what):
    print(('  OK   ' if cond else '  FAIL ') + what)
    if not cond: FAIL.append(what)

def pump(a, t=0.4):
    end = time.time() + t
    while time.time() < end:
        a.update(); time.sleep(0.02)

def texts(w, out, skip_tree_items=False):
    """Alle sichtbaren Texte (Labels, Buttons, Optionen, Placeholder, Treeview)."""
    for opt in ('text', 'placeholder_text'):
        try:
            v = w.cget(opt)
            if isinstance(v, str) and v.strip(): out.append(v)
        except Exception:
            pass
    try:
        v = w.cget('values')
        if isinstance(v, (list, tuple)): out.extend(str(x) for x in v)
    except Exception:
        pass
    if w.winfo_class() == 'Treeview':
        for c in ('#0',) + tuple(w.cget('columns')):
            out.append(w.heading(c, 'text'))
        if not skip_tree_items:
            def rec(iid):
                for ch in w.get_children(iid):
                    it = w.item(ch); out.append(it['text']); out.extend(str(x) for x in it['values']); rec(ch)
            rec('')
    for ch in w.winfo_children():
        texts(ch, out, skip_tree_items)
    return out

def all_texts(a):
    out = [a.title()]
    for key in ('remap', 'editor', 'achsen', 'info'):
        a.show(key); pump(a, 0.5)
        texts(a, out)
    return out

GERMAN = re.compile(r'[äöüÄÖÜß„]|\b(und|nicht|Gerät|Geräte|Achse|Achsen|Knopf|Knöpfe|wählen|Speichern|SPEICHERN|'
                    r'Aktion|Aktionen|Belegung|Ordner|Anleitung|ZUORDNEN|zuordnen|Keine|keine|gefunden|passt|'
                    r'umgeschrieben|Datei|SOLL|IST|AUSGABE|Erkennen|Entbinden|Eingabe|Spiel|frei|Tipp|oben|unten|'
                    r'links|rechts|Profil|Vergleich|SPRACHE|Hebel|belegte|entbunden|Standard|ungespeichert\w*)\b')
EN_ONLY = {v[1] for v in i18n.STRINGS.values() if v[0] != v[1] and len(v[1]) > 3}
DE_ONLY = {v[0] for v in i18n.STRINGS.values() if v[0] != v[1] and len(v[0]) > 3}

def scan_en(tx):
    bad = sorted({t for t in tx if GERMAN.search(t) and 'layout_' not in t and 'actionmaps' not in t})
    bad += sorted({t for t in tx if t in DE_ONLY})
    return bad

def scan_de(tx):
    return sorted({t for t in tx if t in EN_ONLY})

# ------------------------------------------------------------------ 1. Start: Standard Deutsch
print('== Start (keine settings.json) ==')
a = A.App(); a.geometry('1480x930+0+0')
a.folder.set(MAPD); a.refresh_files(); pump(a)
check(i18n.get_lang() == 'de', 'Standardsprache Deutsch')
check(a.cur_var.get() == 'actionmaps.xml', f'IST = actionmaps.xml ({a.cur_var.get()})')
src0, cur0 = a.src_var.get(), a.cur_var.get()
tx = all_texts(a)
bad = scan_de(tx); check(not bad, f'DE: keine englischen UI-Texte {bad[:6]}')
check(any('passt schon' in t or 'wird umgeschrieben' in t for t in tx), 'DE: Remap-Tags deutsch')

# Editor-Zustand aufbauen: Layout laden, Änderung (dirty), Filter, Suche, Auswahl
a.load_layout(os.path.join(MAPD, 'layout_5_0_exported.xml'), quiet=True)
a.show('editor'); pump(a)
ed = a.editor
def sel(m, n):
    for iid, act in ed.items.items():
        if act.map == m and act.name == n:
            ed.tree.selection_set(iid); ed.on_select(); pump(a, 0.2); return act
act = sel('spaceship_movement', 'v_strafe_longitudinal')
# jsN des WarBRD nach sync_numbering (Game.log/actionmaps.xml kann umnummerieren)
js_warbrd = next(d[0] for d in a.layout.devices if 'WarBRD' in d[1])
print('   Nummerierung:', a.numbering_text()[0], '| WarBRD = js%d' % js_warbrd)
ed.dev_var.set(ed.dev_label(js_warbrd)); ed.fill_inputs()
ed.inp_var.set(next(v for v in ed.inp_menu.cget('values') if v.startswith('slider1'))); ed.assign(); pump(a)
check(a.layout.dirty, 'Editor: Änderung ist ungespeichert (dirty)')
ed.filter_var.set(ed.flt_labels['axes']); ed.search_var.set('strafe'); ed.fill(); pump(a, 0.5)
sel('spaceship_movement', 'v_strafe_longitudinal')
lay_obj = a.layout
bind_before = lay_obj.js_binding('spaceship_movement', 'v_strafe_longitudinal')
de_title = ed.d_title.cget('text'); de_extra = ed.tree.item(ed.tree.selection()[0])['values'][2]
print('   DE Auswahl:', de_title, '|', de_extra, '| Bindung', bind_before)

# ------------------------------------------------------------------ 2. Umschalten auf EN (Editor offen)
print('== Umschalten EN ==')
a.lang_var.set('EN'); a.set_language('en'); pump(a, 0.8)
check(i18n.get_lang() == 'en', 'Sprache jetzt EN')
check(json.load(open(SET)).get('lang') == 'en', f'settings.json gespeichert ({SET})')
check(a.current == 'editor', f'aktuelle Seite bleibt Editor ({a.current})')
check(a.layout is lay_obj and a.layout.dirty, 'Layout-Objekt + ungespeicherte Änderungen erhalten')
check(a.layout.js_binding('spaceship_movement', 'v_strafe_longitudinal') == bind_before, 'Bindung erhalten')
ed = a.editor
check(ed.filter_key() == 'axes' and ed.search_var.get() == 'strafe', 'Filter + Suche erhalten')
s = ed.tree.selection()
check(bool(s) and ed.items[s[0]].name == 'v_strafe_longitudinal', 'Auswahl im Editor erhalten')
if s:
    print('   EN Auswahl:', ed.d_title.cget('text'), '|', ed.tree.item(s[0])['values'])
check(a.folder.get() == MAPD and a.src_var.get() == src0 and a.cur_var.get() == cur0, 'Ordner + SOLL/IST erhalten')
check('unsaved' in ed.status.cget('text'), f'Status zeigt ungespeichert ({ed.status.cget("text")})')
BOXES.clear()
ed.inp_var.set('x  —  X-Axis')
act = sel('seat_general', 'v_eject') if False else None
tx = all_texts(a)
bad = scan_en(tx); check(not bad, f'EN: keine deutschen Texte {bad[:8]}')
# Typ-Konflikt-Meldung auf Englisch
a.show('editor'); pump(a)
ed.search_var.set(''); ed.filter_var.set(ed.flt_labels['all']); ed.fill(); pump(a)
sel('seat_general', 'v_eject'); ed.inp_menu.configure(values=['x  —  X-Axis']); ed.inp_var.set('x  —  X-Axis'); ed.assign()
check(BOXES and BOXES[-1][1] == i18n.T('type_mismatch'), f'EN-Messagebox: {BOXES[-1:]}')
check(GERMAN.search(ed.d_desc.cget('text') or '') is None, f'EN-Beschreibung englisch: {ed.d_desc.cget("text")[:60]}')

# Screenshot Remap-Seite EN
a.show('remap'); pump(a, 1.0)
rows = [' | '.join(w.cget('text') for w in r.winfo_children() if 'text' in w.keys() and w.cget('text'))
        for r in a.map_body.winfo_children()]
for r in rows: print('   ', r)
print('   STATUS:', a.status.cget('text'))
os.system('import -window root /home/ubuntu/sc_remap_app/screenshot_remap_en.png')
a.show('achsen'); pump(a, 1.0); os.system('import -window root /home/ubuntu/.tmp/shot_axes_en.png')
a.show('editor'); pump(a, 0.6); os.system('import -window root /home/ubuntu/.tmp/shot_editor_en.png')
a.show('info'); pump(a, 0.4); os.system('import -window root /home/ubuntu/.tmp/shot_info_en.png')
a.layout.dirty = False; a.on_close()

# ------------------------------------------------------------------ 3. Neustart: EN bleibt
print('== Neustart ==')
i18n.set_lang('de')   # Modulzustand zuruecksetzen, App muss aus settings.json lesen
a = A.App(); a.geometry('1480x930+0+0'); a.folder.set(MAPD); a.refresh_files(); pump(a)
check(i18n.get_lang() == 'en' and a.lang_var.get() == 'EN', 'Sprache nach Neustart EN (persistiert)')
tx = all_texts(a); bad = scan_en(tx); check(not bad, f'EN nach Neustart sauber {bad[:6]}')
# zurück auf DE (von Remap-Seite)
a.show('remap'); pump(a)
a.set_language('de'); pump(a, 0.8)
check(i18n.get_lang() == 'de' and json.load(open(SET))['lang'] == 'de', 'zurück auf DE + gespeichert')
check(a.current == 'remap' and a.cur_var.get() == 'actionmaps.xml', 'Remap-Seite + IST erhalten')
tx = all_texts(a); bad = scan_de(tx); check(not bad, f'DE nach Rückschalten sauber {bad[:6]}')
a.show('remap'); pump(a, 0.5); os.system('import -window root /home/ubuntu/.tmp/shot_remap_de.png')
a.on_close()
# actionmaps.xml unverändert?
import filecmp
check(filecmp.cmp(os.path.join(SRC, '0/Profiles/default/actionmaps.xml'),
                  os.path.join(WORK, '0/Profiles/default/actionmaps.xml'), shallow=False), 'actionmaps.xml unverändert')
print('\nRESULT:', 'ALL OK' if not FAIL else f'{len(FAIL)} FAIL')
sys.exit(1 if FAIL else 0)
