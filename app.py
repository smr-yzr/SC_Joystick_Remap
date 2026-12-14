"""SC Joystick Remap - GUI (customtkinter, dunkles HUD-Design)."""
import os, sys, glob, datetime, shutil, time
# Nur unter Wine (Testumgebung): WMI-Abfrage von platform umgehen. Auf echtem Windows inaktiv.
try:
    import ctypes
    if hasattr(ctypes.WinDLL("ntdll"), "wine_get_version"):
        import platform
        def _nowmi(*a, **k): raise OSError("no wmi")
        platform._wmi_query = _nowmi
except Exception:
    pass
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import customtkinter as ctk
import sc_core as core

from ui_common import (APP_NAME, VERSION, BG, PANEL, PANEL2, LINE, ACCENT, ACCENT_D, TXT, DIM, OK, WARN, BAD,
                       DEV_COLORS, FONT, short, Card)
import sc_data, sc_layout, hid_axes, gamedata
import i18n
from i18n import T
from page_axes import AxesPage
from page_editor import EditorPage


def exe_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def ist_file(mappings_dir):
    """Aktueller Spielstand: Profiles\\default\\actionmaps.xml (neben controls\\mappings)."""
    return sc_data.ist_file(mappings_dir)


def default_folder():
    cands = [exe_dir()]
    for drive in ("D:", "C:", "E:"):
        for ch in ("LIVE", "PTU", "EPTU", "HOTFIX"):
            cands.append(rf"{drive}\SC\StarCitizen\{ch}\user\client\0\controls\mappings")
            cands.append(rf"{drive}\Program Files\Roberts Space Industries\StarCitizen\{ch}\user\client\0\controls\mappings")
            cands.append(rf"{drive}\Roberts Space Industries\StarCitizen\{ch}\user\client\0\controls\mappings")
    for c in cands:
        if os.path.isdir(c) and glob.glob(os.path.join(c, "*.xml")):
            return c
    return exe_dir()


class App(ctk.CTk):
    def __init__(self, lang=None):
        super().__init__()
        i18n.init_lang(lang)
        ctk.set_appearance_mode("dark")
        self.title(f"{APP_NAME}  v{VERSION}")
        self.geometry("1180x760")
        self.minsize(1000, 640)
        self.configure(fg_color=BG)
        try:
            ico = os.path.join(getattr(sys, "_MEIPASS", exe_dir()), "icon.ico")
            if os.path.exists(ico):
                self.iconbitmap(ico)
        except Exception:
            pass

        self.folder = tk.StringVar(value=default_folder())
        self.src_var = tk.StringVar()
        self.cur_var = tk.StringVar()
        self.out_var = tk.StringVar()
        self.edit_var = tk.StringVar()
        self.files = []
        self.layout = None        # sc_layout.Layout fuer Editor + Achsen-Seite
        self.numbering = None     # Ergebnis von sync_numbering(): jsN-Stand des Spiels
        self.current = None
        self.db = None
        self.gd_plan = None       # gamedata.Plan
        self.gd_job = None        # gamedata.Extractor (Hintergrund)
        self.gd_error = None
        self.gd_start(build=False)
        self.hw = hid_axes.Backend()
        try:
            self.hw.start()
        except Exception as ex:
            self.hw.error = ("err_devices", {"ex": ex})

        self._style_tree()
        self._build()
        self.show("remap")
        self.refresh_files()
        self._gd_kick()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ------------------------------------------------------------ layout
    def _style_tree(self):
        s = ttk.Style()
        s.theme_use("default")
        s.configure("HUD.Treeview", background=PANEL2, fieldbackground=PANEL2, foreground=TXT,
                    rowheight=26, borderwidth=0, font=(FONT, 10))
        s.map("HUD.Treeview", background=[("selected", ACCENT_D)], foreground=[("selected", "#ffffff")])
        s.configure("HUD.Treeview.Heading", background=PANEL, foreground=ACCENT, relief="flat",
                    font=(FONT, 10, "bold"), borderwidth=0)
        s.map("HUD.Treeview.Heading", background=[("active", LINE)])
        s.layout("HUD.Treeview", [("HUD.Treeview.treearea", {"sticky": "nswe"})])

    def _build(self, editor_state=None):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.side = side = ctk.CTkFrame(self, width=220, fg_color=PANEL, corner_radius=0)
        side.grid(row=0, column=0, sticky="nsw")
        side.grid_propagate(False)
        logo = ctk.CTkFrame(side, fg_color="transparent")
        logo.pack(fill="x", padx=20, pady=(26, 30))
        ctk.CTkLabel(logo, text="◢◤", font=(FONT, 26, "bold"), text_color=ACCENT).pack(anchor="w")
        ctk.CTkLabel(logo, text="SC JOYSTICK", font=(FONT, 17, "bold"), text_color=TXT).pack(anchor="w")
        ctk.CTkLabel(logo, text="REMAP", font=(FONT, 17, "bold"), text_color=ACCENT).pack(anchor="w")
        ctk.CTkLabel(logo, text=f"v{VERSION}  ·  {T('subtitle')}", font=(FONT, 10), text_color=DIM).pack(anchor="w", pady=(4, 0))

        # Sprachumschalter DE | EN
        lang_box = ctk.CTkFrame(side, fg_color="transparent")
        lang_box.pack(fill="x", padx=20, pady=(0, 18))
        ctk.CTkLabel(lang_box, text=T("language"), font=(FONT, 10, "bold"), text_color=DIM).pack(side="left", padx=(0, 10))
        self.lang_var = tk.StringVar(value=i18n.get_lang().upper())
        self.lang_switch = ctk.CTkSegmentedButton(
            lang_box, values=["DE", "EN"], variable=self.lang_var, width=96, height=26, font=(FONT, 11, "bold"),
            selected_color=ACCENT_D, selected_hover_color=ACCENT, unselected_color=PANEL2,
            unselected_hover_color=LINE, fg_color=PANEL, text_color=TXT,
            command=lambda v: self.set_language(v.lower()))
        self.lang_switch.pack(side="left")

        self.nav = {}
        for key, label in (("remap", T("nav_remap")), ("editor", T("nav_editor")), ("achsen", T("nav_axes")), ("info", T("nav_info"))):
            b = ctk.CTkButton(side, text=label, anchor="w", height=42, corner_radius=8, font=(FONT, 13),
                              fg_color="transparent", hover_color=PANEL2, text_color=TXT,
                              command=lambda k=key: self.show(k))
            b.pack(fill="x", padx=12, pady=3)
            self.nav[key] = b
        self.db_lbl = ctk.CTkLabel(side, text="", font=(FONT, 10), text_color=DIM, justify="left", wraplength=185)
        self.db_lbl.pack(side="bottom", anchor="w", padx=20, pady=(4, 20))
        # Spieldaten (aus der eigenen Installation): Status, Fortschritt, Ordnerwahl
        self.gd_btn = ctk.CTkButton(side, text=T("gd_pick"), height=28, fg_color=PANEL2, hover_color=LINE,
                                    border_width=1, border_color=LINE, font=(FONT, 11), command=self.pick_game_dir)
        self.gd_btn.pack(side="bottom", fill="x", padx=16, pady=(4, 0))
        self.gd_bar = ctk.CTkProgressBar(side, height=8, progress_color=ACCENT, fg_color=PANEL2)
        self.gd_bar.set(0)
        self.gd_lbl = ctk.CTkLabel(side, text="", font=(FONT, 10), text_color=DIM, justify="left",
                                   anchor="w", wraplength=185)
        self.gd_lbl.pack(side="bottom", anchor="w", fill="x", padx=20, pady=(0, 2))
        ctk.CTkLabel(side, text=T("gd_title"), font=(FONT, 10, "bold"), text_color=DIM).pack(
            side="bottom", anchor="w", padx=20, pady=(10, 0))

        self.main = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.main.grid(row=0, column=1, sticky="nsew", padx=22, pady=18)
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(1, weight=1)

        # Ordnerleiste (global)
        top = Card(self.main)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        ctk.CTkLabel(top, text=T("mappings_folder"), font=(FONT, 11, "bold"), text_color=DIM).pack(side="left", padx=(16, 10), pady=12)
        ctk.CTkEntry(top, textvariable=self.folder, fg_color=PANEL2, border_color=LINE, text_color=TXT,
                     font=(FONT, 11)).pack(side="left", fill="x", expand=True, pady=12)
        ctk.CTkButton(top, text=T("folder_btn"), width=90, fg_color=PANEL2, hover_color=LINE, border_width=1,
                      border_color=LINE, command=self.pick_folder).pack(side="left", padx=8)
        ctk.CTkButton(top, text="↻", width=40, fg_color=PANEL2, hover_color=LINE, border_width=1,
                      border_color=LINE, command=self.refresh_files).pack(side="left", padx=(0, 16))

        self.pages = {}
        self.pages["remap"] = self._page_remap()
        self.editor = EditorPage(self, self.main, state=editor_state)
        self.axes = AxesPage(self, self.main)
        self.pages["editor"] = self.editor.frame
        self.pages["achsen"] = self.axes.frame
        self.pages["info"] = self._page_info()
        self._gd_render()

    # ------------------------------------------------------------ Spieldaten (Data.p4k)
    def gd_start(self, build=True, game_dir=None):
        """Schnelle Pruefung (nur stat()), sofort verfuegbare Daten laden, ggf. Hintergrund-Entpacken starten."""
        if game_dir is None:
            game_dir = i18n.load_settings().get("game_dir")
        try:
            plan = gamedata.Plan(self.folder.get(), game_dir)
        except Exception as ex:
            plan = None
            self.gd_error = ex
        self.gd_plan = plan
        self._load_db(plan.files if plan else {})
        if build:
            self._gd_kick()
            self._gd_render()
            self._gd_refresh_views()

    def _gd_kick(self):
        p = self.gd_plan
        if not (p and p.extract) or (self.gd_job and self.gd_job.is_alive()):
            return
        self.gd_error = None
        self.gd_job = gamedata.Extractor(p.p4k, p.cdir)
        self.gd_job.start()
        self._gd_render()
        self.after(200, self._gd_poll)

    def _gd_poll(self):
        job = self.gd_job
        if job is None:
            return
        if job.state == "running":
            self._gd_render()
            self.after(200, self._gd_poll)
            return
        self.gd_job = None
        p = self.gd_plan
        if job.state == "done":
            if p and p.p4k == job.p4k:
                p.files, p.source, p.extract = job.files, "cache", False
                self._load_db(job.files)
                self._gd_refresh_views()
            elif p and p.extract:
                self._gd_kick()          # inzwischen anderer Kanal gewaehlt
        else:
            self.gd_error = job.error
            print("Data.p4k:", job.error)
        self._gd_render()

    def _load_db(self, files):
        try:
            self.db = sc_data.ActionDB(files.get("defaultProfile.xml"), files.get("global_en.ini"),
                                       files.get("global_de.ini"), fallback=False)
        except Exception as ex:
            self.db = None
            self.gd_error = ex
            print("defaultProfile/Lokalisierung nicht ladbar:", ex)

    def _gd_refresh_views(self):
        if not hasattr(self, "editor"):
            return
        self.editor.fill()
        if self.current == "achsen":
            self.axes.refresh()

    def _gd_render(self):
        if not hasattr(self, "gd_lbl"):
            return
        p, job = self.gd_plan, self.gd_job
        running = job is not None and job.state == "running"
        ch = (p.channel if p else None) or "?"
        if running:
            txt, col = T("gd_extracting", ch=ch, p=int(job.progress * 100)), ACCENT
        elif self.gd_error is not None and not (p and p.source == "cache"):
            txt, col = T("gd_error", ex=i18n.exc(self.gd_error)), BAD
        elif p and p.source == "cache":
            txt, col = T("gd_ok", ch=ch), OK
        elif p and p.source == "cache_old":
            txt, col = T("gd_old", ch=ch), WARN
        elif p and p.source == "cache_offline":
            txt, col = T("gd_offline", ch=ch), WARN
        elif p and p.source == "dev":
            txt, col = T("gd_dev"), WARN
        else:
            txt, col = T("gd_missing"), WARN
        self.gd_lbl.configure(text=txt, text_color=col)
        if running:
            self.gd_bar.set(job.progress)
            if not self.gd_bar.winfo_ismapped():
                self.gd_bar.pack(side="bottom", fill="x", padx=20, pady=(2, 2), before=self.gd_lbl)
        elif self.gd_bar.winfo_manager():
            self.gd_bar.pack_forget()
        n = len(self.db.actions) if self.db and self.db.actions else 0
        db_txt = T("actions_loaded", n=n) if n else T("profile_missing")
        self.db_lbl.configure(text=db_txt + ("\n" + T("demo_mode") if self.hw.demo else ""),
                              text_color=WARN if (self.hw.demo or not n) else DIM)

    def pick_game_dir(self):
        start = i18n.load_settings().get("game_dir") or (self.gd_plan.chdir if self.gd_plan else None)
        d = filedialog.askdirectory(title=T("gd_pick_title"), initialdir=start if start and os.path.isdir(start) else None)
        if not d:
            return
        c = gamedata.resolve_game_dir(os.path.normpath(d), gamedata.channel_hint(self.folder.get()))
        if not c:
            messagebox.showwarning(APP_NAME, T("gd_pick_invalid", d=os.path.normpath(d)))
            return
        i18n.save_settings(game_dir=c)
        self.gd_error = None
        # ausdruecklich gewaehlter Ordner hat Vorrang vor der automatischen Erkennung
        plan = gamedata.Plan(c, None)
        self.gd_plan = plan
        self._load_db(plan.files)
        self._gd_kick()
        self._gd_render()
        self._gd_refresh_views()

    # ------------------------------------------------------------ Sprache
    def set_language(self, lang):
        if lang == i18n.get_lang() or lang not in i18n.LANGS:
            return
        i18n.set_lang(lang)
        i18n.save_settings(lang=lang)
        self.after(10, self._rebuild)   # nicht im Callback des Umschalters selbst zerstoeren

    def _rebuild(self):
        """Oberflaeche in der neuen Sprache neu aufbauen; Zustand (Ordner, SOLL/IST, Layout, Editor) bleibt."""
        cur = self.current or "remap"
        ed_state = self.editor.get_state()
        if self.current == "editor":
            self.editor.hide()
        if self.current == "achsen":
            self.axes.hide()
        self.current = None
        self.side.destroy()
        self.main.destroy()
        self._build(editor_state=ed_state)
        self.show(cur)
        self.refresh_files(keep=True)

    def show(self, key):
        for k, p in self.pages.items():
            p.grid_forget()
            self.nav[k].configure(fg_color="transparent", text_color=TXT)
        if self.current == "editor":
            self.editor.hide()
        if self.current == "achsen":
            self.axes.hide()
        self.current = key
        self.pages[key].grid(row=1, column=0, sticky="nsew")
        self.nav[key].configure(fg_color=PANEL2, text_color=ACCENT)
        if key == "editor":
            self.editor.show()
        elif key == "achsen":
            if self.layout is None:
                self.ensure_layout()
            self.axes.show()

    # ------------------------------------------------------------ Layout fuer Editor/Achsen
    def ensure_layout(self):
        """Ohne geladenes Layout das neueste passende XML im Ordner laden."""
        for f in self.files:
            if self.load_layout(f, quiet=True):
                return True
        return False

    def load_layout(self, path, quiet=False):
        if self.layout is not None and self.layout.dirty and os.path.abspath(path) != os.path.abspath(self.layout.path):
            if not messagebox.askyesno(APP_NAME, T("ask_discard_load")):
                self.edit_var.set(os.path.basename(self.layout.path))
                return False
        try:
            lay = sc_layout.Layout(path)
        except Exception as ex:
            if not quiet:
                messagebox.showerror(APP_NAME, T("layout_unreadable", path=path, ex=i18n.exc(ex)))
            return False
        self.layout = lay
        self.sync_numbering(lay)
        if path not in self.files:
            self.files.append(path); self._update_menus()
        self.edit_var.set(os.path.basename(path))
        if self.current == "editor":
            self.editor.on_layout_changed()
        if self.current == "achsen":
            self.axes.refresh()
        return True

    def sync_numbering(self, lay=None):
        """Gleicht die jsN der geladenen Datei mit der Nummerierung ab, die das Spiel aktuell vergibt."""
        lay = lay if lay is not None else self.layout
        self.numbering = sc_layout.sync_numbering(lay, self.folder.get()) if lay is not None else None
        return self.numbering

    def numbering_text(self):
        """Kurztext zum jsN-Stand des Spiels fuer die Statuszeilen. -> (text, farbe)"""
        n = self.numbering
        if not n:
            return T("num_none"), WARN
        if n.get("same_file"):
            return T("num_same_file"), DIM
        if not n.get("path"):
            return T("num_none"), WARN
        ch = {a: b for a, b in n.get("mapping", {}).items() if a != b}
        txt = T("num_synced", m=", ".join(f"js{a}→js{b}" for a, b in sorted(ch.items())) or T("num_current"))
        if n.get("source"):
            txt += "  ·  " + T("num_src_log" if n["source"] == "log" else "num_src_current")
        if n.get("mtime"):
            mins = int((time.time() - n["mtime"]) / 60)
            txt += "  ·  " + T("num_stale", age=(f"{mins} min" if mins < 120 else f"{mins // 60} h"))
        return txt, (WARN if ch else DIM)

    def load_layout_label(self, label):
        p = self.path_of(label)
        if p:
            self.load_layout(p)

    def open_layout_dialog(self):
        p = filedialog.askopenfilename(initialdir=self.folder.get() or None, filetypes=[("XML", "*.xml"), (T("all_files"), "*.*")])
        if p:
            self.load_layout(os.path.normpath(p))

    def layout_changed_externally(self):
        pass

    def after_save(self, path):
        self.refresh_files(keep=True)
        if path not in self.files:
            self.files.append(path)
        self._update_menus()
        self.edit_var.set(os.path.basename(path))
        self.editor.on_layout_changed()

    def on_close(self):
        if self.layout is not None and self.layout.dirty:
            if not messagebox.askyesno(APP_NAME, T("ask_discard_quit")):
                return
        self.hw.stop()
        self.destroy()

    # ------------------------------------------------------------ remap page
    def _page_remap(self):
        p = ctk.CTkFrame(self.main, fg_color="transparent")
        p.grid_columnconfigure((0, 1), weight=1)
        p.grid_rowconfigure(2, weight=1)

        for col, (title, var, hint) in enumerate((
                (T("soll_title"), self.src_var, T("soll_hint")),
                (T("ist_title"), self.cur_var, T("ist_hint")))):
            c = Card(p, title=title)
            c.grid(row=0, column=col, sticky="nsew", padx=(0, 7) if col == 0 else (7, 0))
            ctk.CTkLabel(c, text=hint, font=(FONT, 11), text_color=DIM).pack(anchor="w", padx=16)
            om = ctk.CTkOptionMenu(c, variable=var, values=["—"], fg_color=PANEL2, button_color=LINE,
                                   button_hover_color=ACCENT_D, dropdown_fg_color=PANEL2, text_color=TXT,
                                   font=(FONT, 12), height=34, command=lambda _v: self.preview())
            om.pack(fill="x", padx=16, pady=(8, 6))
            ctk.CTkButton(c, text=T("other_file"), height=26, fg_color="transparent", hover_color=PANEL2,
                          text_color=ACCENT, font=(FONT, 11), anchor="w",
                          command=lambda v=var: self.pick_file(v)).pack(anchor="w", padx=10, pady=(0, 12))
            if col == 0:
                self.src_menu = om
            else:
                self.cur_menu = om

        # Zuordnungs-Vorschau
        self.map_card = Card(p, title=T("compare_title"))
        self.map_card.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=14)
        self.map_body = ctk.CTkScrollableFrame(self.map_card, fg_color="transparent")
        self.map_body.pack(fill="both", expand=True, padx=8, pady=(4, 10))

        # Aktionsleiste
        act = Card(p)
        act.grid(row=3, column=0, columnspan=2, sticky="ew")
        ctk.CTkLabel(act, text=T("output"), font=(FONT, 11, "bold"), text_color=DIM).pack(side="left", padx=(16, 10), pady=14)
        ctk.CTkEntry(act, textvariable=self.out_var, fg_color=PANEL2, border_color=LINE, text_color=TXT,
                     font=(FONT, 11)).pack(side="left", fill="x", expand=True)
        self.go_btn = ctk.CTkButton(act, text=T("remap_btn"), height=40, width=250,
                                    font=(FONT, 13, "bold"), fg_color=ACCENT, hover_color=ACCENT_D,
                                    text_color="#00141a", command=self.do_remap)
        self.go_btn.pack(side="left", padx=16, pady=12)
        self.status = ctk.CTkLabel(p, text="", font=(FONT, 11), text_color=DIM, anchor="w")
        self.status.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        return p

    def _row(self, parent, color, old, new, name, how, state):
        r = ctk.CTkFrame(parent, fg_color=PANEL2, corner_radius=8)
        r.pack(fill="x", pady=4, padx=4)
        ctk.CTkFrame(r, width=4, height=20, fg_color=color, corner_radius=2).pack(side="left", fill="y", padx=(0, 12))
        ctk.CTkLabel(r, text=old, width=90, font=("Consolas", 15, "bold"), text_color=TXT).pack(side="left", pady=10)
        ctk.CTkLabel(r, text="➜", width=30, font=(FONT, 16), text_color=ACCENT if old != new else DIM).pack(side="left")
        ctk.CTkLabel(r, text=new, width=90, font=("Consolas", 15, "bold"),
                     text_color=ACCENT if old != new else TXT).pack(side="left")
        ctk.CTkLabel(r, text=name, font=(FONT, 13), text_color=TXT, anchor="w").pack(side="left", padx=14, fill="x", expand=True)
        col = {"ok": OK, "same": DIM, "warn": WARN, "bad": BAD}[state]
        ctk.CTkLabel(r, text=how, font=(FONT, 11, "bold"), text_color=col).pack(side="right", padx=16)

    def preview(self):
        for w in self.map_body.winfo_children():
            w.destroy()
        src, cur = self.path_of(self.src_var.get()), self.path_of(self.cur_var.get())
        if src:
            b, e = os.path.splitext(os.path.basename(src))
            if not self.out_var.get() or self.out_var.get().endswith("_remapped.xml"):
                self.out_var.set(b + "_remapped.xml")
        if not (src and cur):
            ctk.CTkLabel(self.map_body, text=T("choose_both"), text_color=DIM,
                         font=(FONT, 12)).pack(pady=30)
            return
        if os.path.abspath(src) == os.path.abspath(cur):
            ctk.CTkLabel(self.map_body, text=T("same_file"),
                         text_color=WARN, font=(FONT, 12)).pack(pady=30)
            self.go_btn.configure(state="disabled")
            return
        hdr = ctk.CTkFrame(self.map_body, fg_color="transparent")
        hdr.pack(fill="x", padx=4)
        for t, w in ((T("hdr_soll"), 106), ("", 30), (T("hdr_ist"), 90), (T("hdr_device"), 0)):
            ctk.CTkLabel(hdr, text=t, width=w, font=(FONT, 10, "bold"), text_color=DIM, anchor="w").pack(side="left", padx=(0, 4))
        try:
            st, ct = core.read(src), core.read(cur)
            out, mapping, info, missing, extra = core.remap(st, ct)
        except Exception as ex:
            ctk.CTkLabel(self.map_body, text=T("error", ex=i18n.exc(ex)), text_color=BAD).pack(pady=30)
            self.go_btn.configure(state="disabled")
            return
        counts = {}
        for bd in core.bindings(st):
            counts[bd["dev"]] = counts.get(bd["dev"], 0) + (0 if bd["unbound"] else 1)
        changed = 0
        for i, (s, c, how) in enumerate(info):
            same = s[0] == c[0]
            changed += 0 if same else 1
            n = counts.get(f"js{s[0]}", 0)
            label = f"{s[2]}    ·  " + T("n_bindings", n=n)
            tag = T("tag_same") if same else T("tag_rewrite", a=s[0], b=c[0])
            self._row(self.map_body, DEV_COLORS[i % 8], f"js{s[0]}", f"js{c[0]}", label, tag,
                      "same" if same else "ok")
        for s in missing:
            self._row(self.map_body, BAD, f"js{s[0]}", f"js{mapping[s[0]]}", s[2], T("tag_missing"), "bad")
        for c in extra:
            self._row(self.map_body, DIM, "—", f"js{c[0]}", c[2], T("tag_extra"), "same")
        self.go_btn.configure(state="normal")
        self.status.configure(text=T("status_changed", n=changed) if changed else T("status_same"),
                              text_color=ACCENT if changed else DIM)

    def do_remap(self):
        src, cur = self.path_of(self.src_var.get()), self.path_of(self.cur_var.get())
        if not (src and cur):
            messagebox.showwarning(APP_NAME, T("choose_both_box")); return
        name = self.out_var.get().strip() or "remapped.xml"
        if not name.lower().endswith(".xml"):
            name += ".xml"
        out_p = name if os.path.isabs(name) else os.path.join(os.path.dirname(src), name)
        if os.path.abspath(out_p) in (os.path.abspath(src), os.path.abspath(cur)):
            if not messagebox.askyesno(APP_NAME, T("ask_overwrite_input")):
                return
        try:
            rep, p = core.run(src, cur, out_p)
        except Exception as ex:
            messagebox.showerror(APP_NAME, i18n.exc(ex)); return
        self.refresh_files(keep=True)
        self.status.configure(text=T("saved_status", p=p), text_color=OK)
        messagebox.showinfo(APP_NAME, T("saved_box", p=p, name=os.path.splitext(os.path.basename(p))[0]))

    # ------------------------------------------------------------ info page
    def _page_info(self):
        p = Card(self.main, title=T("info_title"))
        txt = T("info_text")
        ctk.CTkLabel(p, text=txt, justify="left", font=(FONT, 13), text_color=TXT, anchor="nw").pack(
            fill="both", expand=True, padx=22, pady=(6, 20))
        return p

    # ------------------------------------------------------------ files
    def pick_folder(self):
        d = filedialog.askdirectory(initialdir=self.folder.get() or None)
        if d:
            self.folder.set(os.path.normpath(d)); self.refresh_files()
            self.gd_start()

    def pick_file(self, var):
        p = filedialog.askopenfilename(initialdir=self.folder.get() or None, filetypes=[("XML", "*.xml"), (T("all_files"), "*.*")])
        if p:
            p = os.path.normpath(p)
            if p not in self.files:
                self.files.append(p)
            self._update_menus()
            var.set(os.path.basename(p)); self.preview()

    def path_of(self, label):
        for f in self.files:
            if os.path.basename(f) == label:
                return f
        return None

    def refresh_files(self, keep=False):
        d = self.folder.get()
        fs = glob.glob(os.path.join(d, "*.xml")) if os.path.isdir(d) else []
        fs.sort(key=os.path.getmtime, reverse=True)
        extra = [f for f in self.files if f not in fs and os.path.exists(f)] if keep else []
        self.files = fs + extra
        ist = ist_file(d) if os.path.isdir(d) else None
        if ist and ist not in self.files:
            self.files.append(ist)
        self._update_menus()
        names = [os.path.basename(f) for f in self.files]
        if not names:
            self.status.configure(text=T("no_xml"), text_color=WARN)
        else:
            if self.cur_var.get() not in names:
                self.cur_var.set("actionmaps.xml" if ist else names[0])
            if self.src_var.get() not in names or self.src_var.get() == self.cur_var.get():
                others = [n for n in names if n != self.cur_var.get()]
                good = [n for n in others if not any(k in n for k in ("_remapped", "_ist", "_edited"))]
                self.src_var.set((good or others or names)[0])
            if self.layout is not None:
                self.edit_var.set(os.path.basename(self.layout.path))
        self.preview()

    def _update_menus(self):
        names = [os.path.basename(f) for f in self.files] or ["—"]
        for m in (self.src_menu, self.cur_menu, self.editor.menu, self.axes.menu):
            m.configure(values=names)


def _args(argv):
    out = {}
    it = iter(argv)
    for a in it:
        if a in ("--page", "--layout", "--select", "--geometry", "--lang"):
            out[a[2:]] = next(it, "")
        elif a == "--dropdown":
            out["dropdown"] = True
    return out


if __name__ == "__main__":
    args = _args(sys.argv[1:])
    app = App(lang=args.get("lang") if args.get("lang") in i18n.LANGS else None)
    if args.get("geometry"):
        app.geometry(args["geometry"])
    if args.get("layout") and os.path.exists(args["layout"]):
        app.load_layout(os.path.normpath(args["layout"]), quiet=True)
    if args.get("page") in app.pages:
        app.show(args["page"])
    if args.get("select") and "/" in args["select"]:
        m, a = args["select"].split("/", 1)
        def _sel():
            ed = app.editor
            for iid, act in ed.items.items():
                if act.map == m and act.name == a:
                    ed.tree.selection_set(iid); ed.tree.see(iid); ed.on_select()
                    if args.get("dropdown"):
                        app.after(1500, ed.inp_menu._open_dropdown_menu)
                    break
        app.after(1500, _sel)
    app.mainloop()
