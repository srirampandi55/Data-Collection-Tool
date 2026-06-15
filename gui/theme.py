"""
Central UI theme + small animation helpers.

Two palettes: dark (neon cyan on slate) and light (cyan on soft white).
The palette is selected at IMPORT TIME by reading config/app_settings.json
"theme_mode" (default = "dark"). Changing the theme requires an app
restart so all already-captured color constants pick up the new values.
"""
import json
import os
import tkinter as tk
from tkinter import ttk


# -------- Palettes --------

_PALETTE_DARK = {
    "BG":             "#1e1e2e",
    "BG_ALT":         "#252537",
    "BG_HOVER":       "#2e2e44",
    "BORDER":         "#3a3a52",
    "TEXT":           "#e6e6f0",
    "TEXT_DIM":       "#9090a8",
    "TEXT_MUTE":      "#5e5e75",
    "ACCENT":         "#00d4ff",
    "ACCENT_HOVER":   "#33dfff",
    "ACCENT_PRESSED": "#0099bb",
    "SUCCESS":        "#7df09a",
    "WARNING":        "#ffcc66",
    "DANGER":         "#ff6b9d",
    "HEADER_BG":      "#0f1320",
}

_PALETTE_LIGHT = {
    "BG":             "#f5f5fa",
    "BG_ALT":         "#ffffff",
    "BG_HOVER":       "#e9eaf3",
    "BORDER":         "#d0d4e0",
    "TEXT":           "#1c1f2b",
    "TEXT_DIM":       "#5d6275",
    "TEXT_MUTE":      "#9aa0b3",
    "ACCENT":         "#00a8cc",
    "ACCENT_HOVER":   "#33b8d6",
    "ACCENT_PRESSED": "#007a9c",
    "SUCCESS":        "#28a76b",
    "WARNING":        "#c47900",
    "DANGER":         "#d6275f",
    "HEADER_BG":      "#1c2030",
}


def _load_saved_mode():
    """Read theme_mode from config/app_settings.json, default 'dark'."""
    settings_path = "config/app_settings.json"
    try:
        if os.path.exists(settings_path):
            with open(settings_path) as f:
                return json.load(f).get("theme_mode", "dark")
    except Exception:
        pass
    return "dark"


MODE = _load_saved_mode()
_palette = _PALETTE_LIGHT if MODE == "light" else _PALETTE_DARK

# Expose as module-level constants (backward compatible)
BG             = _palette["BG"]
BG_ALT         = _palette["BG_ALT"]
BG_HOVER       = _palette["BG_HOVER"]
BORDER         = _palette["BORDER"]
TEXT           = _palette["TEXT"]
TEXT_DIM       = _palette["TEXT_DIM"]
TEXT_MUTE      = _palette["TEXT_MUTE"]
ACCENT         = _palette["ACCENT"]
ACCENT_HOVER   = _palette["ACCENT_HOVER"]
ACCENT_PRESSED = _palette["ACCENT_PRESSED"]
SUCCESS        = _palette["SUCCESS"]
WARNING        = _palette["WARNING"]
DANGER         = _palette["DANGER"]
HEADER_BG      = _palette["HEADER_BG"]


# -------- Font helpers --------

def font_title(size=18):
    return ("Segoe UI", size, "bold")

def font_h2(size=14):
    return ("Segoe UI", size, "bold")

def font_body(size=11):
    return ("Segoe UI", size)

def font_small(size=9):
    return ("Segoe UI", size)


# -------- ttk styling --------

def apply_styles(root):
    """
    Apply ttk styles using whichever palette was loaded at import time.
    Call this once on app start. To change the palette, save the new
    'theme_mode' to app_settings.json and restart the app.
    """
    return apply_dark_styles(root)


def apply_dark_styles(root):
    """
    Configure ttk styles. Despite the name, this works for both dark
    and light palettes (the module-level constants change based on the
    saved theme_mode).
    """
    style = ttk.Style(root)
    try:
        style.theme_use("clam")  # clam allows the most color overrides
    except tk.TclError:
        pass

    root.configure(bg=BG)

    # Frame
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=BG_ALT)
    style.configure("Header.TFrame", background=HEADER_BG)

    # Label
    style.configure("TLabel", background=BG, foreground=TEXT,
                    font=font_body())
    style.configure("Title.TLabel", background=BG, foreground=TEXT,
                    font=font_title(20))
    style.configure("H2.TLabel", background=BG, foreground=TEXT,
                    font=font_h2())
    style.configure("Dim.TLabel", background=BG, foreground=TEXT_DIM,
                    font=font_small())
    style.configure("Header.TLabel", background=HEADER_BG,
                    foreground=ACCENT, font=font_h2(13))
    style.configure("CardTitle.TLabel", background=BG_ALT,
                    foreground=ACCENT, font=font_h2(13))
    style.configure("CardBody.TLabel", background=BG_ALT,
                    foreground=TEXT_DIM, font=font_small(10))

    # Button (default = secondary)
    style.configure("TButton",
                    background=BG_ALT, foreground=TEXT,
                    bordercolor=BORDER, focusthickness=0,
                    padding=(14, 8), font=font_body())
    style.map("TButton",
              background=[("active", BG_HOVER),
                          ("pressed", BORDER)],
              foreground=[("active", TEXT)])

    # Accent button (primary action)
    style.configure("Accent.TButton",
                    background=ACCENT, foreground=BG,
                    bordercolor=ACCENT, focusthickness=0,
                    padding=(16, 10), font=font_h2(11))
    style.map("Accent.TButton",
              background=[("active", ACCENT_HOVER),
                          ("pressed", ACCENT_PRESSED)],
              foreground=[("active", BG)])

    # Brighter version of the accent button, used for the "pulse"
    # half of the pulse_ttk animation
    style.configure("AccentPulse.TButton",
                    background=ACCENT_HOVER, foreground=BG,
                    bordercolor=ACCENT_HOVER, focusthickness=0,
                    padding=(16, 10), font=font_h2(11))
    style.map("AccentPulse.TButton",
              background=[("active", ACCENT_HOVER),
                          ("pressed", ACCENT_PRESSED)],
              foreground=[("active", BG)])

    # Danger button
    style.configure("Danger.TButton",
                    background=DANGER, foreground=BG,
                    bordercolor=DANGER, focusthickness=0,
                    padding=(14, 8), font=font_body())
    style.map("Danger.TButton",
              background=[("active", "#ff85b0")])

    # Entry
    style.configure("TEntry",
                    fieldbackground=BG_ALT, foreground=TEXT,
                    bordercolor=BORDER, insertcolor=ACCENT,
                    padding=6)

    # Checkbutton
    style.configure("TCheckbutton",
                    background=BG, foreground=TEXT,
                    focuscolor=BG, font=font_body())
    style.map("TCheckbutton",
              background=[("active", BG)],
              foreground=[("active", ACCENT)])

    # OptionMenu uses TMenubutton
    style.configure("TMenubutton",
                    background=BG_ALT, foreground=TEXT,
                    bordercolor=BORDER, padding=6,
                    font=font_body())

    # Progressbar
    style.configure("Accent.Horizontal.TProgressbar",
                    background=ACCENT, troughcolor=BG_ALT,
                    bordercolor=BG_ALT, lightcolor=ACCENT,
                    darkcolor=ACCENT)


# -------- Animation helpers --------

def bind_hover(widget, on_color, off_color, attr="background"):
    """
    Bind enter/leave to swap a color attribute. Works on tk widgets
    (uses configure with simple keys).
    """
    def _enter(_e):
        try: widget.configure(**{attr: on_color})
        except tk.TclError: pass
    def _leave(_e):
        try: widget.configure(**{attr: off_color})
        except tk.TclError: pass
    widget.bind("<Enter>", _enter, add="+")
    widget.bind("<Leave>", _leave, add="+")


def pulse(widget, color_a=ACCENT, color_b=ACCENT_HOVER,
          attr="background", interval_ms=600):
    """
    Cycle a widget's color attribute between color_a and color_b every
    interval_ms. Returns a stop() callback.

    Animation auto-stops if the widget is destroyed.
    """
    state = {"on": False, "running": True}

    def _tick():
        if not state["running"]:
            return
        try:
            state["on"] = not state["on"]
            widget.configure(**{
                attr: color_b if state["on"] else color_a
            })
            widget.after(interval_ms, _tick)
        except tk.TclError:
            state["running"] = False

    widget.after(interval_ms, _tick)

    def stop():
        state["running"] = False
        try:
            widget.configure(**{attr: color_a})
        except tk.TclError:
            pass
    return stop


def fade_in(widget, steps=8, interval_ms=20):
    """
    Quick fade-in via attributes. Tk widgets don't support real alpha,
    so we simulate by ramping a color toward the target.
    For Toplevels we use real -alpha. For other widgets this is a no-op
    so transitions feel quick but don't break layout.
    """
    # Real alpha only works on Toplevel/Tk
    if not isinstance(widget, (tk.Tk, tk.Toplevel)):
        return
    try:
        widget.attributes("-alpha", 0.0)
    except tk.TclError:
        return

    def _step(i):
        if i > steps:
            try: widget.attributes("-alpha", 1.0)
            except tk.TclError: pass
            return
        try:
            widget.attributes("-alpha", i / steps)
            widget.after(interval_ms, lambda: _step(i + 1))
        except tk.TclError:
            pass
    _step(1)


def spinner(canvas, size=40, color=ACCENT, bg=BG):
    """
    Run a rotating arc on the given Canvas. Returns stop().
    Canvas must be sized big enough.
    """
    pad = 4
    state = {"angle": 0, "running": True, "arc": None}

    def _tick():
        if not state["running"]:
            return
        try:
            canvas.delete("spin")
            canvas.create_arc(
                pad, pad, size - pad, size - pad,
                start=state["angle"], extent=90,
                outline=color, width=4, style="arc",
                tags="spin"
            )
            state["angle"] = (state["angle"] - 15) % 360
            canvas.after(40, _tick)
        except tk.TclError:
            state["running"] = False

    canvas.after(40, _tick)

    def stop():
        state["running"] = False
    return stop



def pulse_ttk(button, style_a, style_b, interval_ms=700):
    """
    Pulse a ttk widget between two style names every interval_ms.
    Returns stop(). Auto-stops if widget dies.
    """
    state = {"on": False, "running": True}

    def _tick():
        if not state["running"]:
            return
        try:
            state["on"] = not state["on"]
            button.configure(style=style_b if state["on"] else style_a)
            button.after(interval_ms, _tick)
        except tk.TclError:
            state["running"] = False

    button.after(interval_ms, _tick)

    def stop():
        state["running"] = False
        try:
            button.configure(style=style_a)
        except tk.TclError:
            pass
    return stop


def dots_animation(label, base_text="Working", interval_ms=400):
    """
    Cycle a label text through "Working", "Working.", "Working..",
    "Working...". Returns stop().
    """
    state = {"n": 0, "running": True}

    def _tick():
        if not state["running"]:
            return
        try:
            dots = "." * (state["n"] % 4)
            label.configure(text=f"{base_text}{dots}")
            state["n"] += 1
            label.after(interval_ms, _tick)
        except tk.TclError:
            state["running"] = False

    label.after(interval_ms, _tick)

    def stop():
        state["running"] = False
    return stop
