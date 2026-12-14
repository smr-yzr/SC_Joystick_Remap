"""Seite 'Achsen': pro Gamecontroller alle Achsen mit Star-Citizen-Namen, Live-Balken und Belegungen."""
import time
import tkinter as tk
import customtkinter as ctk

import sc_data as D
import i18n
from i18n import T
from ui_common import (Card, PANEL, PANEL2, LINE, ACCENT, TXT, DIM, OK, WARN, BAD, DEV_COLORS, C_AXIS,
                       C_BUTTON, C_HAT, HILITE, FONT, MONO, short, option_menu, ghost_button)

BAR_W, BAR_H = 170, 14


class AxisRow:
    def __init__(self, parent, axis, color):
        self.axis = axis
        self.frame = ctk.CTkFrame(parent, fg_color=PANEL2, corner_radius=6)
        self.frame.pack(fill="x", padx=12, pady=2)
        self.line = ctk.CTkFrame(self.frame, fg_color="transparent")
        self.line.pack(fill="x")
        self.name = ctk.CTkLabel(self.line, text=axis, width=70, font=(MONO, 14, "bold"), text_color=color, anchor="w")
        self.name.pack(side="left", padx=(10, 4), pady=4)
        ctk.CTkLabel(self.line, text=i18n.axis_name(axis), width=118, font=(FONT, 12), text_color=TXT,
                     anchor="w").pack(side="left")
        self.cv = tk.Canvas(self.line, width=BAR_W, height=BAR_H, bg="#0b121b", highlightthickness=0, bd=0)
        self.cv.pack(side="left", padx=6)
        self.cv.create_line(BAR_W // 2, 0, BAR_W // 2, BAR_H, fill=LINE)
        self.fill = self.cv.create_rectangle(0, 2, 0, BAR_H - 2, fill=color, width=0)
        self.knob = self.cv.create_rectangle(0, 0, 3, BAR_H, fill="#ffffff", width=0)
        self.pct = ctk.CTkLabel(self.line, text="  –", width=44, font=(MONO, 11), text_color=DIM, anchor="e")
        self.pct.pack(side="left")
        self.free = ctk.CTkLabel(self.line, text="", font=(FONT, 11), text_color=DIM, anchor="w")
        self.free.pack(side="left", padx=(10, 8))
        self.bound = ctk.CTkLabel(self.frame, text="", font=(FONT, 11), text_color=TXT, anchor="w",
                                  justify="left", wraplength=480)

    def set_bound(self, acts):
        if acts:
            self.free.configure(text="")
            self.bound.configure(text="→ " + ", ".join(acts))
            self.bound.pack(fill="x", padx=(80, 8), pady=(0, 4))
        else:
            self.free.configure(text=T("free"))
        self.avg, self.hot_until, self.hot = None, 0.0, False

    def update(self, v, now):
        if v is None:
            return
        x = int(v * BAR_W)
        self.cv.coords(self.fill, min(x, BAR_W // 2), 2, max(x, BAR_W // 2), BAR_H - 2)
        self.cv.coords(self.knob, max(0, x - 2), 0, min(BAR_W, x + 2), BAR_H)
        self.pct.configure(text=f"{int(round(v * 100)):3d}%")
        if self.avg is None:
            self.avg = v
        if abs(v - self.avg) > 0.025:
            self.hot_until = now + 0.7
        self.avg = self.avg * 0.85 + v * 0.15
        hot = now < self.hot_until
        if hot != self.hot:
            self.hot = hot
            self.frame.configure(fg_color=HILITE if hot else PANEL2, border_width=1 if hot else 0,
                                 border_color=ACCENT)


class AxesPage:
    def __init__(self, app, master):
        self.app = app
        self.frame = p = ctk.CTkFrame(master, fg_color="transparent")
        p.grid_columnconfigure(0, weight=1)
        p.grid_rowconfigure(1, weight=1)
        bar = Card(p)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(bar, text=T("layout_for"), font=(FONT, 11, "bold"), text_color=DIM).pack(side="left", padx=(16, 8), pady=12)
        self.menu = option_menu(bar, app.edit_var, ["—"], width=300, command=lambda v: app.load_layout_label(v))
        self.menu.pack(side="left")
        ghost_button(bar, T("rescan"), self.rescan, width=170).pack(side="right", padx=16)
        ghost_button(bar, T("num_check"), self.check_numbering, width=170).pack(side="right", padx=(0, 8))
        self.info = ctk.CTkLabel(bar, text="", font=(FONT, 11), text_color=DIM)
        self.info.pack(side="left", padx=14)
        self.num = ctk.CTkLabel(bar, text="", font=(FONT, 11), text_color=DIM)
        self.num.pack(side="left", padx=(0, 14))
        self.body = ctk.CTkScrollableFrame(p, fg_color="transparent")
        self.body.grid(row=1, column=0, sticky="nsew")
        self.body.grid_columnconfigure((0, 1), weight=1, uniform="c")
        self.hint = ctk.CTkLabel(p, text=T("axes_tip"), font=(FONT, 11), text_color=DIM, anchor="w")
        self.hint.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.cards = []   # (device, rows, btn_label, status_label)
        self.visible = False

    # ------------------------------------------------------------
    def rescan(self):
        self.app.hw.start()
        self.app.sync_numbering()
        self.refresh()

    def check_numbering(self):
        """jsN erneut beim Spiel abfragen und die Anzeige aktualisieren."""
        self.app.sync_numbering()
        self.refresh()

    def refresh(self):
        for w in self.body.winfo_children():
            w.destroy()
        self.cards = []
        hw = self.app.hw.devices
        lay = self.app.layout
        ldevs = lay.devices if lay else []
        match = D.match_devices([dict(name=d.name, vid=d.vid, pid=d.pid) for d in hw], ldevs)
        binds = lay.all_js_bindings() if lay else {}
        db = self.app.db
        demo = T("demo_suffix") if self.app.hw.demo else ""
        self.info.configure(text=T("ctrl_found", n=len(hw)) + demo + ("" if lay else T("no_layout_js")))
        ntxt, ncol = self.app.numbering_text()
        self.num.configure(text=ntxt, text_color=ncol)
        if not hw:
            msg = i18n.msg(self.app.hw.error) or T("no_ctrl")
            ctk.CTkLabel(self.body, text=msg, font=(FONT, 13), text_color=WARN, wraplength=700).grid(row=0, column=0, columnspan=2, pady=40)
        for i, d in enumerate(hw):
            m = match.get(i)
            inst = m[0] if m else None
            color = DEV_COLORS[(inst - 1) % 8] if inst else DIM
            card = ctk.CTkFrame(self.body, fg_color="#0f1620", corner_radius=10, border_width=1, border_color=LINE)
            card.grid(row=i // 2, column=i % 2, sticky="nsew", padx=6, pady=6)
            head = ctk.CTkFrame(card, fg_color="transparent")
            head.pack(fill="x", padx=12, pady=(10, 4))
            ctk.CTkLabel(head, text=f"js{inst}" if inst else "js?", width=58, height=40, corner_radius=8,
                         fg_color=color, text_color="#06121a", font=(MONO, 18, "bold")).pack(side="left", padx=(0, 10))
            tbox = ctk.CTkFrame(head, fg_color="transparent")
            tbox.pack(side="left", fill="x", expand=True)
            name = m[1] if m else d.name
            if getattr(d, "dup_index", 1) > 1:
                name += f"  (#{d.dup_index})"
            ctk.CTkLabel(tbox, text=short(name, 44), font=(FONT, 14, "bold"), text_color=TXT, anchor="w").pack(fill="x")
            how = (T("match_by", how=T("match_name") if m[2] == "Name" else m[2]) if m
                   else (T("not_in_layout") if lay else T("no_layout")))
            ctk.CTkLabel(tbox, text=f"VID {d.vid} · PID {d.pid}  ·  {how}", font=(FONT, 11),
                         text_color=DIM if m else WARN, anchor="w").pack(fill="x")
            ctk.CTkLabel(card, text=T("dev_summary", a=len(d.axes), b=d.buttons, h=len(d.hats)),
                         font=(FONT, 11, "bold"), text_color=ACCENT, anchor="w").pack(fill="x", padx=14, pady=(2, 4))
            rows = []
            for a in d.axes:
                r = AxisRow(card, a["name"], C_AXIS)
                if inst:
                    acts = [(db.get(mm, an).en if db and db.get(mm, an) else an)
                            for (mm, an), (ii, k) in binds.items() if ii == inst and k == a["name"]]
                    acts = list(dict.fromkeys(acts))
                    r.set_bound(acts)
                rows.append(r)
            if not d.axes:
                ctk.CTkLabel(card, text=T("no_axes"), font=(FONT, 11), text_color=DIM).pack(anchor="w", padx=14)
            bl = ctk.CTkLabel(card, text="", font=(FONT, 11), text_color=DIM, anchor="w")
            bl.pack(fill="x", padx=14, pady=(4, 2))
            st = ctk.CTkLabel(card, text="", font=(FONT, 11), text_color=WARN, anchor="w", justify="left", wraplength=520)
            st.pack(fill="x", padx=14, pady=(0, 10))
            self.cards.append((d, rows, bl, st))
        # Layout-Geraete ohne Hardware
        if lay:
            missing = [x for x in ldevs if x[0] not in {v[0] for v in match.values()}]
            if missing:
                txt = T("missing_devs") + "\n" + "\n".join(f"   js{x[0]} · {x[2]}" for x in missing)
                ctk.CTkLabel(self.body, text=txt, font=(FONT, 11), text_color=DIM, anchor="w", justify="left").grid(
                    row=(len(hw) + 1) // 2 + 1, column=0, columnspan=2, sticky="w", padx=8, pady=8)

    def tick(self):
        if not self.visible:
            return
        now = time.time()
        for d, rows, bl, st in self.cards:
            try:
                vals, pressed, hats = d.snapshot()
                for r in rows:
                    r.update(vals.get(r.axis), now)
                parts = []
                if pressed:
                    parts.append(T("buttons_list", x=", ".join(str(b) for b in sorted(pressed)[:8])))
                for h, dirs in sorted(hats.items()):
                    if dirs:
                        parts.append(f"Hat {h} " + "+".join(i18n.hat_dir(x) for x in sorted(dirs)))
                bl.configure(text=T("pressed", x="  ·  ".join(parts)) if parts else
                             (T("live") if d.live else T("no_live")),
                             text_color=C_BUTTON if parts else (OK if d.live else DIM))
                st.configure(text=i18n.msg(d.error))
            except Exception as ex:   # niemals die ganze Seite abbrechen
                st.configure(text=T("display_error", ex=ex))
        self.app.after(50, self.tick)

    def show(self):
        self.visible = True
        self.refresh()
        self.tick()

    def hide(self):
        self.visible = False
