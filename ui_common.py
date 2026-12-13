"""Gemeinsame Farben, Schriften und Widgets (HUD-Design)."""
import customtkinter as ctk

APP_NAME = "SC JOYSTICK REMAP"
VERSION = "2.0"

BG = "#0a0e14"; PANEL = "#111823"; PANEL2 = "#16202e"; LINE = "#1f2d40"
ACCENT = "#00d4ff"; ACCENT_D = "#0094b3"; TXT = "#d6e4f0"; DIM = "#6b819a"
OK = "#3ddc97"; WARN = "#ffb547"; BAD = "#ff5c7a"
DEV_COLORS = ["#00d4ff", "#ff9f43", "#3ddc97", "#c56cf0", "#ff5c7a", "#feca57", "#54a0ff", "#1dd1a1"]
# Typ-Farben
C_AXIS = "#00d4ff"; C_BUTTON = "#ff9f43"; C_HAT = "#c56cf0"
HILITE = "#0f3a4a"

FONT = "Segoe UI"
MONO = "Consolas"


def short(name, n=34):
    return name if len(name) <= n else name[: n - 1] + "…"


class Card(ctk.CTkFrame):
    def __init__(self, master, title=None, **kw):
        super().__init__(master, fg_color=PANEL, corner_radius=10, border_width=1, border_color=LINE, **kw)
        if title:
            bar = ctk.CTkFrame(self, fg_color="transparent")
            bar.pack(fill="x", padx=16, pady=(12, 4))
            ctk.CTkFrame(bar, width=3, height=16, fg_color=ACCENT, corner_radius=2).pack(side="left", padx=(0, 8))
            ctk.CTkLabel(bar, text=title.upper(), font=(FONT, 12, "bold"), text_color=ACCENT).pack(side="left")


def option_menu(master, var, values, width=200, command=None, **kw):
    return ctk.CTkOptionMenu(master, variable=var, values=values or ["—"], width=width, fg_color=PANEL2,
                             button_color=LINE, button_hover_color=ACCENT_D, dropdown_fg_color=PANEL2,
                             dropdown_hover_color=ACCENT_D, text_color=TXT, font=(FONT, 12),
                             dropdown_font=(FONT, 12), command=command, dynamic_resizing=False, **kw)


def ghost_button(master, text, command, width=110, **kw):
    return ctk.CTkButton(master, text=text, width=width, height=32, fg_color=PANEL2, hover_color=LINE,
                         border_width=1, border_color=LINE, text_color=TXT, font=(FONT, 12), command=command, **kw)


def tag_label(master, text, color, width=70):
    """Farbiges Typ-Tag (ACHSE/KNOPF/HAT)."""
    return ctk.CTkLabel(master, text=text, width=width, height=22, corner_radius=6, fg_color=color,
                        text_color="#06121a", font=(FONT, 10, "bold"))
