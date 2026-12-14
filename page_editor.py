"""Seite 'Bindings-Editor': alle Star-Citizen-Aktionen, Belegung per Dropdown oder per Erkennen."""
import os, time
import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk

import sc_data as D
import sc_layout as L
import hid_axes as H
import i18n
from i18n import T
from ui_common import (APP_NAME, Card, PANEL, PANEL2, LINE, ACCENT, ACCENT_D, TXT, DIM, OK, WARN, BAD, C_AXIS,
                       C_BUTTON, C_HAT, FONT, MONO, short, option_menu, ghost_button, tag_label)

TYPE_SYM = {D.AXIS: "◆", D.BUTTON: "■", D.HAT: "✚"}
TYPE_COL = {D.AXIS: C_AXIS, D.BUTTON: C_BUTTON, D.HAT: C_HAT}
FILTERS = ("all", "axes", "buttons")           # interne Schluessel; Anzeige per T("flt_...")
DETECT_SECONDS = 10


def type_txt(kind):
    return f"{TYPE_SYM[kind]} {i18n.type_name(kind)}"


def extra_col(a):
    """3. Spalte: DE-Modus = deutscher Name, EN-Modus = interne Aktions-ID."""
    if i18n.get_lang() == "en":
        return a.name
    return a.de if a.de != a.en else ""


def map_extra(a):
    if i18n.get_lang() == "en":
        return ""
    return a.map_de if a.map_de != a.map_en else ""


class EditorPage:
    def __init__(self, app, master, state=None):
        self.app = app
        self.sel = None          # Action
        self.det = None
        self.items = {}          # tree iid -> Action
        self.extra = []          # Aktionen aus dem Layout, die nicht im defaultProfile stehen
        self.frame = p = ctk.CTkFrame(master, fg_color="transparent")
        p.grid_columnconfigure(0, weight=1)
        p.grid_rowconfigure(2, weight=1)

        # --- Layout-Leiste
        bar = Card(p)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(bar, text="LAYOUT", font=(FONT, 11, "bold"), text_color=DIM).pack(side="left", padx=(16, 8), pady=12)
        self.menu = option_menu(bar, app.edit_var, ["—"], width=300, command=lambda v: app.load_layout_label(v))
        self.menu.pack(side="left")
        ghost_button(bar, T("open_btn"), app.open_layout_dialog, width=90).pack(side="left", padx=8)
        self.lay_info = ctk.CTkLabel(bar, text="", font=(FONT, 11), text_color=DIM)
        self.lay_info.pack(side="left", padx=8)
        self.num_lbl = ctk.CTkLabel(bar, text="", font=(FONT, 11), text_color=DIM)
        self.num_lbl.pack(side="left", padx=8)

        # --- Filter
        flt = ctk.CTkFrame(p, fg_color="transparent")
        flt.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        self.flt_labels = {k: T("flt_" + k) for k in FILTERS}
        self.filter_var = tk.StringVar(value=self.flt_labels["all"])
        ctk.CTkSegmentedButton(flt, values=[self.flt_labels[k] for k in FILTERS], variable=self.filter_var, command=lambda _v: self.fill(),
                               selected_color=ACCENT_D, selected_hover_color=ACCENT, unselected_color=PANEL2,
                               unselected_hover_color=LINE, fg_color=PANEL, text_color=TXT,
                               font=(FONT, 12)).pack(side="left")
        self.search_var = tk.StringVar()
        ctk.CTkEntry(flt, textvariable=self.search_var, placeholder_text=T("search_ph"), width=300,
                     fg_color=PANEL2, border_color=LINE, text_color=TXT).pack(side="left", padx=12)
        self.search_var.trace_add("write", lambda *_: self._schedule_fill())
        self.bound_var = tk.BooleanVar(value=False)
        self.all_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(flt, text=T("only_bound"), variable=self.bound_var, command=self.fill, font=(FONT, 12),
                        text_color=TXT, fg_color=ACCENT_D, hover_color=ACCENT, border_color=LINE,
                        checkbox_width=18, checkbox_height=18).pack(side="left", padx=6)
        ctk.CTkCheckBox(flt, text=T("show_all"), variable=self.all_var, command=self.fill,
                        font=(FONT, 12), text_color=TXT, fg_color=ACCENT_D, hover_color=ACCENT, border_color=LINE,
                        checkbox_width=18, checkbox_height=18).pack(side="left", padx=6)
        self.count_lbl = ctk.CTkLabel(flt, text="", font=(FONT, 11), text_color=DIM)
        self.count_lbl.pack(side="right")

        # --- Liste
        card = Card(p)
        card.grid(row=2, column=0, sticky="nsew")
        wrap = tk.Frame(card, bg=PANEL2)
        wrap.pack(fill="both", expand=True, padx=10, pady=10)
        self.tree = ttk.Treeview(wrap, columns=("typ", "bind", "de"), show="tree headings", style="HUD.Treeview",
                                 selectmode="browse")
        self.tree.heading("#0", text=T("col_action"), anchor="w")
        self.tree.heading("typ", text=T("col_type"), anchor="w")
        self.tree.heading("bind", text=T("col_bind"), anchor="w")
        self.tree.heading("de", text=T("col_extra"), anchor="w")
        self.tree.column("#0", width=290, anchor="w")
        self.tree.column("typ", width=82, anchor="w", stretch=False)
        self.tree.column("bind", width=210, anchor="w")
        self.tree.column("de", width=200, anchor="w")
        sb = ctk.CTkScrollbar(wrap, command=self.tree.yview, button_color=LINE, button_hover_color=ACCENT_D)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        for k, c in TYPE_COL.items():
            self.tree.tag_configure(k, foreground=c)
        self.tree.tag_configure("grp", foreground=ACCENT, font=(FONT, 10, "bold"))
        self.tree.tag_configure("unb", foreground=DIM)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self.on_select())

        # --- Detail
        self.det_card = Card(p, title=T("card_action"))
        self.det_card.grid(row=2, column=1, sticky="nsew", padx=(10, 0))
        self.det_card.configure(width=380)
        self._build_detail(self.det_card)

        # --- Speichern
        sv = Card(p)
        sv.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ctk.CTkLabel(sv, text=T("save_as"), font=(FONT, 11, "bold"), text_color=DIM).pack(side="left", padx=(16, 10), pady=12)
        self.out_var = tk.StringVar()
        ctk.CTkEntry(sv, textvariable=self.out_var, fg_color=PANEL2, border_color=LINE, text_color=TXT,
                     font=(FONT, 11)).pack(side="left", fill="x", expand=True)
        self.save_btn = ctk.CTkButton(sv, text=T("save_btn"), height=38, width=210, font=(FONT, 13, "bold"),
                                      fg_color=ACCENT, hover_color=ACCENT_D, text_color="#00141a", command=self.save)
        self.save_btn.pack(side="left", padx=16, pady=10)
        self.status = ctk.CTkLabel(p, text="", font=(FONT, 11), text_color=DIM, anchor="w")
        self.status.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self._fill_job = None
        self._restore_out = self._restore_dev = None
        if state:
            self.set_state(state)

    # ------------------------------------------------------------ Zustand (fuer Sprachwechsel)
    def filter_key(self):
        v = self.filter_var.get()
        return next((k for k, lbl in self.flt_labels.items() if lbl == v), "all")

    def get_state(self):
        if self._fill_job:
            self.app.after_cancel(self._fill_job)
            self._fill_job = None
        self.cancel_detect()
        return dict(filter=self.filter_key(), search=self.search_var.get(), bound=self.bound_var.get(),
                    all=self.all_var.get(), sel=self.sel, out=self.out_var.get(), dev=self.dev_var.get(),
                    dirty=bool(self.lay is not None and self.lay.dirty))

    def set_state(self, st):
        self.filter_var.set(self.flt_labels.get(st.get("filter"), self.flt_labels["all"]))
        self.bound_var.set(st.get("bound", False))
        self.all_var.set(st.get("all", False))
        self.search_var.set(st.get("search", ""))
        if self._fill_job:     # trace hat einen fill geplant; show() fuellt ohnehin
            self.app.after_cancel(self._fill_job)
            self._fill_job = None
        self.sel = st.get("sel")
        self._restore_out = st.get("out")
        self._restore_dev = st.get("dev")
        if st.get("dirty"):
            self.status.configure(text=T("unsaved_suffix"), text_color=WARN)

    # ------------------------------------------------------------ Detailbereich
    def _build_detail(self, c):
        b = ctk.CTkFrame(c, fg_color="transparent", width=360)
        b.pack(fill="both", expand=True, padx=16, pady=(4, 12))
        self.d_title = ctk.CTkLabel(b, text=T("pick_action"), font=(FONT, 16, "bold"), text_color=TXT,
                                    anchor="w", justify="left", wraplength=340)
        self.d_title.pack(fill="x")
        self.d_de = ctk.CTkLabel(b, text="", font=(FONT, 12), text_color=DIM, anchor="w", justify="left", wraplength=340)
        self.d_de.pack(fill="x")
        row = ctk.CTkFrame(b, fg_color="transparent")
        row.pack(fill="x", pady=(8, 2))
        self.d_tag = tag_label(row, "—", LINE)
        self.d_tag.pack(side="left")
        self.d_map = ctk.CTkLabel(row, text="", font=(FONT, 11), text_color=DIM, anchor="w")
        self.d_map.pack(side="left", padx=8)
        self.d_desc = ctk.CTkLabel(b, text="", font=(FONT, 11), text_color=DIM, anchor="w", justify="left", wraplength=340)
        self.d_desc.pack(fill="x", pady=(4, 6))

        ctk.CTkLabel(b, text=T("current"), font=(FONT, 11, "bold"), text_color=DIM, anchor="w").pack(fill="x", pady=(6, 0))
        self.d_cur = ctk.CTkLabel(b, text="—", font=(MONO, 14, "bold"), text_color=ACCENT, anchor="w", justify="left",
                                  wraplength=340)
        self.d_cur.pack(fill="x")

        ctk.CTkFrame(b, height=1, fg_color=LINE).pack(fill="x", pady=10)
        ctk.CTkLabel(b, text=T("assign_new"), font=(FONT, 11, "bold"), text_color=ACCENT, anchor="w").pack(fill="x")
        ctk.CTkLabel(b, text=T("device"), font=(FONT, 11), text_color=DIM, anchor="w").pack(fill="x", pady=(4, 0))
        self.dev_var = tk.StringVar(value="—")
        self.dev_menu = option_menu(b, self.dev_var, ["—"], width=340, command=lambda _v: self.fill_inputs())
        self.dev_menu.pack(fill="x")
        self.inp_lbl = ctk.CTkLabel(b, text=T("input"), font=(FONT, 11), text_color=DIM, anchor="w")
        self.inp_lbl.pack(fill="x", pady=(6, 0))
        self.inp_var = tk.StringVar(value="—")
        self.inp_menu = option_menu(b, self.inp_var, ["—"], width=340)
        self.inp_menu.pack(fill="x")
        self.inv_var = tk.BooleanVar(value=False)
        self.inv_cb = ctk.CTkCheckBox(b, text=T("invert"), variable=self.inv_var, font=(FONT, 12),
                                      text_color=TXT, fg_color=ACCENT_D, hover_color=ACCENT, border_color=LINE,
                                      checkbox_width=18, checkbox_height=18, command=self.toggle_invert)
        self.inv_cb.pack(fill="x", pady=(8, 0))
        self.inv_note = ctk.CTkLabel(b, text="", font=(FONT, 10), text_color=DIM, anchor="w", justify="left", wraplength=340)
        self.inv_note.pack(fill="x")

        btns = ctk.CTkFrame(b, fg_color="transparent")
        btns.pack(fill="x", pady=(10, 4))
        self.assign_btn = ctk.CTkButton(btns, text=T("assign_btn"), height=36, width=160, font=(FONT, 13, "bold"),
                                        fg_color=ACCENT, hover_color=ACCENT_D, text_color="#00141a", command=self.assign)
        self.assign_btn.pack(side="left")
        self.detect_btn = ctk.CTkButton(btns, text=T("detect_btn"), height=36, width=170, font=(FONT, 13, "bold"),
                                        fg_color="#1d2c3e", hover_color=LINE, border_width=1, border_color=ACCENT,
                                        text_color=ACCENT, command=self.detect)
        self.detect_btn.pack(side="right")
        btns2 = ctk.CTkFrame(b, fg_color="transparent")
        btns2.pack(fill="x", pady=(4, 4))
        ghost_button(btns2, T("unbind_btn"), self.unbind, width=165).pack(side="left")
        ghost_button(btns2, T("reset_btn"), self.reset, width=165).pack(side="right")
        self.d_msg = ctk.CTkLabel(b, text="", font=(FONT, 11), text_color=DIM, anchor="w", justify="left", wraplength=340)
        self.d_msg.pack(fill="x", pady=(8, 0))
        self._set_detail_state(False)

    def _set_detail_state(self, on):
        st = "normal" if on else "disabled"
        for w in (self.dev_menu, self.inp_menu, self.assign_btn, self.detect_btn):
            w.configure(state=st)

    # ------------------------------------------------------------ Daten
    @property
    def lay(self):
        return self.app.layout

    def kind_of(self, act):
        """Anzeige-Typ: HAT, wenn auf einen Hat gelegt; sonst Klassifikation."""
        b = self.lay.js_binding(act.map, act.name) if self.lay else None
        if b and D.kind_of_input(b[1]) == D.HAT:
            return D.HAT
        return act.kind

    def bind_text(self, act, long=False):
        b = self.lay.js_binding(act.map, act.name) if self.lay else None
        if b is None:
            if act.js_default:
                return T("default_bind", x=i18n.input_label(act.js_default))
            return ""
        inst, key = b
        if not key:
            return T("unbound", i=inst)
        name = self.lay.device_name(inst)
        if long:
            return f"js{inst}_{key}\n{i18n.input_label(key)}  ·  {name}"
        return f"js{inst} · {i18n.input_label(key)}"

    def _actions(self):
        db = self.app.db
        acts = list(db.actions) if db else []
        known = {(a.map, a.name) for a in acts}
        self.extra = []
        if self.lay:
            for (m, an), (i, k) in self.lay.all_js_bindings().items():
                if (m, an) not in known:
                    kd = D.kind_of_input(k)
                    self.extra.append(D.Action(map=m, name=an, en=an, de=T("not_in_profile"), desc_en="",
                                               desc_de="", js_default="", joystick_ok=True, option_group=None,
                                               kind=D.AXIS if kd == D.AXIS else D.BUTTON, map_en=m, map_de=m))
        return acts + self.extra

    def _schedule_fill(self):
        if self._fill_job:
            self.app.after_cancel(self._fill_job)
        self._fill_job = self.app.after(250, self.fill)

    def fill(self, keep=None):
        self._fill_job = None
        tree = self.tree
        keep = keep or (self.sel and (self.sel.map, self.sel.name))
        tree.delete(*tree.get_children())
        self.items = {}
        f = self.filter_key()
        q = self.search_var.get().lower().strip()
        only_b, show_all = self.bound_var.get(), self.all_var.get()
        groups, n, n_ax, n_bt = {}, 0, 0, 0
        sel_iid = None
        if not (self.app.db and self.app.db.actions):
            tree.insert("", "end", text=T("editor_no_gamedata"), tags=("unb",), values=("", "", ""))
        for a in self._actions():
            if not (a.joystick_ok or show_all):
                continue
            if f == "axes" and a.kind != D.AXIS:
                continue
            if f == "buttons" and a.kind == D.AXIS:
                continue
            bt = self.bind_text(a)
            bound = self.lay is not None and self.lay.js_binding(a.map, a.name) not in (None,) and not bt.startswith("—")
            if only_b and not bound:
                continue
            if q and q not in f"{a.en} {a.de} {a.name} {bt} {a.map_en} {a.map_de}".lower():
                continue
            g = groups.get(a.map)
            if g is None:
                g = groups[a.map] = tree.insert("", "end", text=f"{a.map_en}", open=True, tags=("grp",),
                                                values=("", "", map_extra(a)))
            kd = self.kind_of(a)
            tags = (kd,) if not bt.startswith("—") else ("unb",)
            iid = tree.insert(g, "end", text="   " + a.en, values=(type_txt(kd), bt, extra_col(a)), tags=tags)
            self.items[iid] = a
            n += 1; n_ax += a.kind == D.AXIS; n_bt += a.kind != D.AXIS
            if keep == (a.map, a.name):
                sel_iid = iid
        self.count_lbl.configure(text=T("count", n=n, a=n_ax, b=n_bt))
        if sel_iid:
            tree.selection_set(sel_iid); tree.see(sel_iid)

    def refresh_row(self, act):
        for iid, a in self.items.items():
            if a is act:
                kd = self.kind_of(a)
                bt = self.bind_text(a)
                self.tree.item(iid, values=(type_txt(kd), bt, extra_col(a)),
                               tags=(kd,) if not bt.startswith("—") else ("unb",))

    # ------------------------------------------------------------ Seite
    def on_layout_changed(self):
        lay = self.lay
        if lay:
            self.lay_info.configure(text=T("lay_info", p=lay.profile_name, n=len(lay.devices)), text_color=DIM)
            self.out_var.set(self._restore_out or L.edited_name(lay.path))
            self._restore_out = None
        else:
            self.lay_info.configure(text=T("no_layout"), text_color=WARN)
        ntxt, ncol = self.app.numbering_text()
        self.num_lbl.configure(text=ntxt, text_color=ncol)
        devs = [self.dev_label(d[0]) for d in lay.devices] if lay else []
        self.dev_menu.configure(values=devs or ["—"])
        rd, self._restore_dev = self._restore_dev, None
        if rd:
            inst = self.inst_of_label(rd)
            rd = next((d for d in devs if self.inst_of_label(d) == inst), None)
        if rd:
            self.dev_var.set(rd)
        elif self.dev_var.get() not in devs:
            self.dev_var.set(devs[0] if devs else "—")
        self.fill()
        self.on_select()

    def dev_label(self, inst):
        hw = self.hw_for(inst)
        return f"js{inst} · {short(self.lay.device_name(inst), 30)}" + ("  ●" if hw else "")

    def inst_of_label(self, label):
        try:
            return int(label.split(" ", 1)[0][2:])
        except Exception:
            return None

    def hw_for(self, inst):
        """Angeschlossenes Geraet (hid_axes.Device) zur Layout-Instanz oder None."""
        if not self.lay:
            return None
        hw = self.app.hw.devices
        m = D.match_devices([dict(name=d.name, vid=d.vid, pid=d.pid) for d in hw], self.lay.devices)
        for i, v in m.items():
            if v[0] == inst:
                return hw[i]
        return None

    def inst_for_hw(self, idx):
        hw = self.app.hw.devices
        m = D.match_devices([dict(name=d.name, vid=d.vid, pid=d.pid) for d in hw], self.lay.devices)
        return m.get(idx, (None,))[0]

    def on_select(self):
        s = self.tree.selection()
        a = self.items.get(s[0]) if s else None
        self.cancel_detect()
        self.sel = a
        if not a:
            self.d_title.configure(text=T("pick_action")); self.d_de.configure(text="")
            self.d_desc.configure(text=""); self.d_cur.configure(text="—"); self.d_map.configure(text="")
            self.d_tag.configure(text="—", fg_color=LINE)
            self._set_detail_state(False); self.inv_cb.pack_forget(); self.inv_note.configure(text="")
            return
        self.d_title.configure(text=a.en)
        self.d_de.configure(text=extra_col(a) if i18n.get_lang() == "de" else "")
        kd = self.kind_of(a)
        self.d_tag.configure(text=i18n.type_name(kd), fg_color=TYPE_COL[kd])
        self.d_map.configure(text=f"{short(a.map_en, 34)}  ·  {a.name}")
        desc = (a.desc_en or "") if i18n.get_lang() == "en" else (a.desc_de or a.desc_en or "")
        self.d_desc.configure(text=short(desc, 220))
        self.d_cur.configure(text=self.bind_text(a, long=True) or T("not_bound"))
        self._set_detail_state(self.lay is not None and bool(self.lay.devices))
        b = self.lay.js_binding(a.map, a.name) if self.lay else None
        if b and b[0] in [d[0] for d in self.lay.devices]:
            self.dev_var.set(self.dev_label(b[0]))
        self.inp_lbl.configure(text=T("inp_hybrid") if a.name in D.HYBRID else
                               T("inp_axis") if a.kind == D.AXIS else T("inp_button"))
        self.fill_inputs(preselect=b[1] if b else None)
        if not self.lay:
            self.d_msg.configure(text=T("load_first"), text_color=WARN)

    def fill_inputs(self, preselect=None):
        a = self.sel
        inst = self.inst_of_label(self.dev_var.get())
        if not a or inst is None:
            self.inp_menu.configure(values=["—"]); self.inp_var.set("—"); return
        hw = self.hw_for(inst)
        vals, note = [], ""
        if a.kind == D.AXIS:
            axes = hw.axis_names if hw and hw.axes else list(D.AXES)
            vals = [f"{x}  —  {i18n.axis_name(x)}" for x in axes]
            note = "" if hw else T("note_axes")
        if a.kind != D.AXIS or a.name in D.HYBRID:
            nb = hw.buttons if hw and hw.buttons else 64
            nh = len(hw.hats) if hw else 2
            vals += [f"button{i}  —  " + T("button_n", i=i) for i in range(1, nb + 1)]
            vals += [f"hat{h}_{d}  —  Hat {h} {i18n.hat_dir(d)}" for h in range(1, nh + 1) for d in D.HAT_DIRS]
            note = note or ("" if hw else T("note_buttons"))
        self.inp_menu.configure(values=vals)
        pick = next((v for v in vals if preselect and v.split()[0] == preselect), None)
        if pick or self.inp_var.get() not in vals:
            self.inp_var.set(pick or vals[0])
        self.d_msg.configure(text=note, text_color=DIM)
        # Invertieren
        if a.kind == D.AXIS and a.option_group:
            self.inv_cb.pack(fill="x", pady=(8, 0), before=self.inv_note)
            self.inv_var.set(self.lay.get_invert(inst, a.option_group))
            self.inv_note.configure(text=T("inv_note", g=a.option_group, i=inst))
        else:
            self.inv_cb.pack_forget(); self.inv_note.configure(text="")

    # ------------------------------------------------------------ Aktionen
    def _changed(self, msg):
        self.refresh_row(self.sel)
        self.d_cur.configure(text=self.bind_text(self.sel, long=True) or T("not_bound"))
        kd = self.kind_of(self.sel)
        self.d_tag.configure(text=i18n.type_name(kd), fg_color=TYPE_COL[kd])
        self.status.configure(text=msg + "   ·   " + T("unsaved_suffix"), text_color=WARN)
        self.app.layout_changed_externally()

    def assign(self):
        a, lay = self.sel, self.lay
        inst = self.inst_of_label(self.dev_var.get())
        if not (a and lay and inst is not None) or self.inp_var.get() == "—":
            return
        key = self.inp_var.get().split()[0]
        kd = D.kind_of_input(key)
        if (a.kind == D.AXIS) != (kd == D.AXIS) and a.name not in D.HYBRID:
            messagebox.showwarning(APP_NAME, T("type_mismatch"))
            return
        users = lay.users_of(a.map, inst, key, exclude=a.name)
        if users:
            names = [(self.app.db.get(a.map, u).en if self.app.db and self.app.db.get(a.map, u) else u) for u in users]
            if not messagebox.askyesno(APP_NAME, T("ask_conflict", inp=f"{inst}_{key}", map=a.map_en,
                                                   names="\n• ".join(names))):
                return
        lay.set_js(a.map, a.name, inst, key)
        self._changed(T("assigned", a=a.en, inp=f"{inst}_{key}", lbl=i18n.input_label(key)))
        if users:
            self.d_msg.configure(text=T("dup_bound", names=", ".join(users)), text_color=WARN)

    def unbind(self):
        a, lay = self.sel, self.lay
        inst = self.inst_of_label(self.dev_var.get())
        if a and lay and inst is not None:
            b = lay.js_binding(a.map, a.name)
            lay.set_js(a.map, a.name, b[0] if b else inst, "")
            self._changed(T("unbound_msg", a=a.en))

    def reset(self):
        a, lay = self.sel, self.lay
        if a and lay:
            lay.reset_js(a.map, a.name)
            self._changed(T("reset_msg", a=a.en))

    def toggle_invert(self):
        a, lay = self.sel, self.lay
        inst = self.inst_of_label(self.dev_var.get())
        if a and lay and inst is not None and a.option_group:
            if lay.set_invert(inst, a.option_group, self.inv_var.get()):
                self.status.configure(text=T("inv_status", st=T("inv_on") if self.inv_var.get() else T("inv_off"),
                                             g=a.option_group, i=inst) + "   ·   " + T("unsaved_suffix"),
                                      text_color=WARN)
            else:
                self.d_msg.configure(text=T("no_options"), text_color=WARN)

    # ------------------------------------------------------------ Erkennen
    def detect(self):
        a = self.sel
        if not a or not self.lay:
            return
        if self.det:
            self.cancel_detect(); return
        if not self.app.hw.devices:
            self.d_msg.configure(text=T("no_ctrl_detect"), text_color=WARN); return
        self.det = H.Detector(self.app.hw, "axis" if a.kind == D.AXIS else "button")
        self.det_end = time.time() + DETECT_SECONDS
        self.detect_btn.configure(text=T("cancel_btn"))
        self._poll_detect()

    def cancel_detect(self):
        if self.det:
            self.det = None
            self.detect_btn.configure(text=T("detect_btn"))

    def _poll_detect(self):
        if not self.det:
            return
        left = self.det_end - time.time()
        if left <= 0:
            self.cancel_detect()
            self.d_msg.configure(text=T("nothing_detected"), text_color=WARN)
            return
        what = T("move_axis") if self.det.want == "axis" else T("press_button")
        self.d_msg.configure(text=T("detect_wait", what=what, s=int(left) + 1), text_color=ACCENT)
        hit = self.det.poll()
        if hit:
            idx, key = hit
            self.cancel_detect()
            inst = self.inst_for_hw(idx)
            dev = self.app.hw.devices[idx]
            if inst is None:
                self.d_msg.configure(text=T("detected_unknown", dev=dev.name, key=key), text_color=WARN)
                return
            self.dev_var.set(self.dev_label(inst))
            self.fill_inputs(preselect=key)
            self.d_msg.configure(text=T("detected_ok", i=inst, lbl=i18n.input_label(key), key=key), text_color=OK)
            return
        self.app.after(40, self._poll_detect)

    # ------------------------------------------------------------ Speichern
    def save(self):
        lay = self.lay
        if not lay:
            messagebox.showwarning(APP_NAME, T("no_layout_box")); return
        name = self.out_var.get().strip() or L.edited_name(lay.path)
        if not name.lower().endswith(".xml"):
            name += ".xml"
        out = name if os.path.isabs(name) else os.path.join(os.path.dirname(lay.path), name)
        if os.path.exists(out):
            same = os.path.abspath(out) == os.path.abspath(lay.path)
            if not messagebox.askyesno(APP_NAME, (T("ask_overwrite_loaded") if same else
                                                  T("ask_exists", f=os.path.basename(out))) + T("ask_backup")):
                return
        try:
            p, bak = lay.save(out)
        except Exception as ex:
            messagebox.showerror(APP_NAME, T("save_failed", ex=i18n.exc(ex))); return
        lay.path = p
        self.app.after_save(p)
        self.status.configure(text=T("saved_status", p=p) + (T("backup_note", f=os.path.basename(bak)) if bak else ""),
                              text_color=OK)
        messagebox.showinfo(APP_NAME, T("saved_box", p=p, name=L.profile_name_for(p)))

    def show(self):
        if self.lay is None:
            self.app.ensure_layout()
        self.on_layout_changed()

    def hide(self):
        self.cancel_detect()
