# -*- coding: utf-8 -*-
"""
Polyvox — the desktop app.

The window, theming and all user interaction. Everything that actually makes
audio lives in tts_core.py, which the command-line tts.py shares.

Setup:
    pip install -r requirements.txt

Run:
    python tts_gui.py
"""

import asyncio
import os
import queue
import sys
import subprocess
import tempfile
import threading

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import edge_tts

from tts_core import (
    AUTHOR,
    AUTHOR_URL,
    Cancelled,
    DEFAULT_SECONDARY_VOICE,
    FORMATS,
    HISTORY_LIMIT,
    preview_sample_for,
    VOICES,
    __version__,
    _bundle_dir,
    _is_writable,
    _open_externally,
    _settings_path,
    add_diacritics,
    build_voice_catalog,
    default_output_path,
    diacritics_available,
    generate_offline,
    generate_wav,
    is_mostly_arabic,
    offline_available,
    offline_voice_for,
    offline_voices,
    open_url,
    numbers_available as _numbers_available,
    play_audio,
    playback_available,
    stop_audio,
    load_settings,
    read_batch_entries,
    safe_filename,
    save_settings,
    spoken_text,
    swap_extension,
)



# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
# Two themes sharing one set of token names. Surfaces get lighter as they come
# forward in dark, and darker as they come forward in light: page -> card ->
# button, with inputs recessed back toward the page tone either way.
#
# The accent is the indigo from the app mark, so the icon and the interface
# read as the same product.
THEMES = {
    "dark": {
        "BG": "#0b1220",        # window / page background
        "CARD": "#161f33",      # grouped panels
        "FIELD": "#0b1220",     # inputs — reads as recessed
        "BTN": "#293650",
        "BTN_HOVER": "#374766",
        "BORDER": "#273348",
        "TEXT": "#e6ebf4",      # body text
        "TEXT_MUTED": "#95a3bb",
        "TEXT_DIM": "#5d6b85",  # disabled
        # A touch deeper than the mark's indigo-500: white sits on this for
        # the primary button, and indigo-500 misses WCAG AA against white by
        # a hair (4.47:1). This clears it at 5.6:1 and still reads as vivid
        # against the page.
        "ACCENT": "#5850ec",
        "ACCENT_DARK": "#4338ca",
        "ACCENT_LIGHT": "#818cf8",
        "SELECT": "#3730a3",
        "SELECT_FG": "#ffffff",
        "OK": "#34d399",        # status colours, lightened to stay legible
        "WARN": "#fbbf24",
        "ERR": "#f87171",
        "ON_ACCENT": "#ffffff",
        "ON_WARN": "#1f2937",
        "LINKEDIN": "#4aa8ef",       # lifted for a dark ground
        "LINKEDIN_HOVER": "#7cc2f5",
    },
    "light": {
        "BG": "#f4f6fb",
        "CARD": "#ffffff",
        "FIELD": "#eef1f8",
        "BTN": "#e2e8f2",
        "BTN_HOVER": "#cfd8e8",
        "BORDER": "#d3dae8",
        "TEXT": "#111827",
        "TEXT_MUTED": "#586179",
        "TEXT_DIM": "#9aa4b8",
        "ACCENT": "#4f46e5",    # indigo-600: darker, for contrast on white
        "ACCENT_DARK": "#4338ca",
        "ACCENT_LIGHT": "#6366f1",
        "SELECT": "#c7d2fe",
        "SELECT_FG": "#1e1b4b",
        "OK": "#047857",        # status colours darkened to stay legible
        "WARN": "#b45309",
        "ERR": "#b91c1c",
        "ON_ACCENT": "#ffffff",
        "ON_WARN": "#ffffff",
        "LINKEDIN": "#0a66c2",       # LinkedIn brand blue
        "LINKEDIN_HOVER": "#004182",
    },
}

DEFAULT_THEME = "dark"

# One 4px spacing scale, so gaps between rows, groups and panes relate to
# each other instead of each being whatever looked right at the time.
SP_XS, SP_S, SP_M, SP_L, SP_XL = 4, 8, 12, 16, 24

# The token names are used as plain globals all through the GUI, so switching
# theme rebinds them in one place rather than threading a palette object
# through every widget call. Widgets created with a colour baked in are
# re-coloured explicitly by App._restyle_widgets.
def use_theme(name):
    """Point the palette globals at one of THEMES."""
    globals().update(THEMES[name])
    return name


use_theme(DEFAULT_THEME)


def _apply_titlebar(root, dark):
    """Ask Windows to draw the title bar to match the theme.

    Windows 10 1809+ / 11. Older builds used a different attribute id, and
    anything that understands neither just keeps the default bar.
    """
    if sys.platform != "win32":
        return
    try:
        import ctypes

        root.update_idletasks()  # the native window has to exist first
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        enabled = ctypes.c_int(1 if dark else 0)
        for attribute in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE, then legacy
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attribute, ctypes.byref(enabled),
                    ctypes.sizeof(enabled)) == 0:
                break
    except Exception:
        pass  # cosmetic only — never let this stop the app from opening


def _apply_window_icon(root):
    """Use our own icon in the title bar / taskbar instead of Tk's feather."""
    path = os.path.join(_bundle_dir(), "assets", "icon.ico")
    if os.path.exists(path):
        try:
            root.iconbitmap(default=path)
        except tk.TclError:
            pass


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------
class Slider:
    """A labeled slider row that shows its live value."""

    def __init__(self, parent, label, lo, hi, default, fmt):
        self.fmt = fmt
        row = ttk.Frame(parent, style="Card.TFrame")
        row.pack(fill="x", pady=3)
        ttk.Label(row, text=label, style="Card.TLabel", width=8).pack(side="left")
        self.var = tk.DoubleVar(value=default)
        self.value_lbl = ttk.Label(row, text=fmt(default), style="Muted.TLabel", width=10)
        self.value_lbl.pack(side="right")
        self.scale = ttk.Scale(row, from_=lo, to=hi, variable=self.var,
                               command=self._update)
        self.scale.pack(side="left", fill="x", expand=True, padx=8)

    def _update(self, _=None):
        self.value_lbl.config(text=self.fmt(self.var.get()))

    def get(self):
        return self.var.get()

    def set(self, value):
        self.var.set(value)
        self._update()


class App:
    def __init__(self, root):
        self.root = root
        self.last_saved = None
        self.settings = load_settings()

        # Preview files are per-instance so two open copies of the app cannot
        # fight over the same path.
        self._preview_tmp = os.path.join(
            tempfile.gettempdir(), f"tts_preview_{os.getpid()}.wav")

        self.voice_catalog = list(VOICES)   # replaced once the full list loads
        self._cancel = threading.Event()
        self._busy = False
        self._ui_queue = queue.Queue()
        self._pumping = True
        self._pump_after = None
        self._menus = []   # context menus, kept alive
        self._tile_images = []      # PhotoImages must outlive the style
        self._rounded_elements = set()

        # Theme is chosen before any widget exists, so nothing is built with
        # the wrong colours baked in.
        self.theme = self.settings.get("theme")
        if self.theme not in THEMES:
            self.theme = DEFAULT_THEME
        use_theme(self.theme)

        root.title(f"Polyvox {__version__}")
        root.geometry("700x820")
        root.minsize(580, 580)
        root.configure(bg=BG)
        _apply_window_icon(root)
        _apply_titlebar(root, self.theme == "dark")

        self._init_style()
        self._build()
        self._apply_settings()
        self._bind_shortcuts()

        root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._pump()  # must start on the Tk thread
        threading.Thread(target=self._load_voices, daemon=True).start()

    # --- styling -------------------------------------------------------
    def _init_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        # clam draws every bevel from lightcolor/darkcolor/bordercolor, which
        # default to near-white and leave bright seams around a dark UI. Set
        # them once on the root style so every widget class inherits.
        style.configure(".",
                        background=BG, foreground=TEXT,
                        bordercolor=BORDER, lightcolor=BORDER,
                        darkcolor=BORDER, troughcolor=FIELD,
                        fieldbackground=FIELD, focuscolor=ACCENT,
                        font=("Segoe UI", 10))

        # Surfaces and text ---------------------------------------------
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=CARD)
        style.configure("TLabel", background=BG, foreground=TEXT,
                        font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=CARD, foreground=TEXT,
                        font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=CARD,
                        foreground=TEXT_MUTED, font=("Segoe UI", 9))
        style.configure("Header.TLabel", background=BG, foreground=TEXT,
                        font=("Segoe UI Semibold", 18))
        style.configure("Sub.TLabel", background=BG,
                        foreground=TEXT_MUTED, font=("Segoe UI", 9))
        # Borderless: the card reads as a raised surface through its own
        # colour, which is softer than boxing everything in a 1px outline.
        style.configure("Group.TLabelframe", background=CARD,
                        bordercolor=CARD, lightcolor=CARD,
                        darkcolor=CARD, relief="flat", borderwidth=0)
        style.configure("Group.TLabelframe.Label", background=BG,
                        foreground=ACCENT_LIGHT,
                        font=("Segoe UI Semibold", 10))
        style.configure("TSeparator", background=BORDER)
        style.configure("Ok.TLabel", background=CARD, foreground=OK,
                        font=("Segoe UI", 9))
        style.configure("Page.TFrame", background=BG)
        style.configure("Card.TRadiobutton", background=CARD,
                        foreground=TEXT, font=("Segoe UI", 10), focuscolor=CARD)
        style.map("Card.TRadiobutton",
                  background=[("active", CARD)],
                  foreground=[("disabled", TEXT_DIM)],
                  indicatorcolor=[("selected", ACCENT), ("!selected", FIELD)])

        # Tabs: no heavy chrome, and the active page is marked by the accent
        # rather than by a raised bevel.
        style.configure("Main.TNotebook", background=BG, borderwidth=0,
                        tabmargins=(0, 0, 0, 0))
        style.configure("Main.TNotebook.Tab", background=BG,
                        foreground=TEXT_MUTED, bordercolor=BG,
                        lightcolor=BG, darkcolor=BG, focuscolor=BG,
                        padding=(SP_M, SP_S), font=("Segoe UI", 10))
        style.map("Main.TNotebook.Tab",
                  background=[("selected", CARD), ("active", CARD)],
                  foreground=[("selected", TEXT), ("active", TEXT)],
                  lightcolor=[("selected", CARD), ("active", CARD)],
                  darkcolor=[("selected", CARD), ("active", CARD)],
                  bordercolor=[("selected", CARD), ("active", CARD)],
                  font=[("selected", ("Segoe UI Semibold", 10))])
        style.configure("Card.TCheckbutton", background=CARD,
                        foreground=TEXT_MUTED, font=("Segoe UI", 9),
                        focuscolor=CARD)
        style.map("Card.TCheckbutton",
                  background=[("active", CARD)],
                  foreground=[("disabled", TEXT_DIM), ("active", TEXT)],
                  indicatorcolor=[("selected", ACCENT), ("!selected", FIELD)])

        # Buttons --------------------------------------------------------
        style.configure("TButton", background=BTN, foreground=TEXT,
                        bordercolor=BORDER, lightcolor=BTN, darkcolor=BTN,
                        focuscolor=BTN, relief="flat",
                        font=("Segoe UI", 10), padding=6)
        style.map("TButton",
                  background=[("disabled", CARD), ("pressed", ACCENT_DARK),
                              ("active", BTN_HOVER)],
                  lightcolor=[("pressed", ACCENT_DARK), ("active", BTN_HOVER)],
                  darkcolor=[("pressed", ACCENT_DARK), ("active", BTN_HOVER)],
                  foreground=[("disabled", TEXT_DIM)])

        style.configure("Accent.TButton", background=ACCENT, foreground=ON_ACCENT,
                        bordercolor=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT,
                        focuscolor=ACCENT, relief="flat",
                        font=("Segoe UI Semibold", 11), padding=8)
        style.map("Accent.TButton",
                  background=[("disabled", BTN), ("pressed", ACCENT_DARK),
                              ("active", ACCENT_DARK)],
                  lightcolor=[("disabled", BTN), ("pressed", ACCENT_DARK),
                              ("active", ACCENT_DARK)],
                  darkcolor=[("disabled", BTN), ("pressed", ACCENT_DARK),
                             ("active", ACCENT_DARK)],
                  foreground=[("disabled", TEXT_DIM)])

        # Cancel reuses the accent button's weight in a warning color, so the
        # primary action keeps the same visual footprint while it is running.
        style.configure("Cancel.TButton", background=WARN, foreground=ON_WARN,
                        bordercolor=WARN, lightcolor=WARN, darkcolor=WARN,
                        focuscolor=WARN, relief="flat",
                        font=("Segoe UI Semibold", 11), padding=8)
        style.map("Cancel.TButton",
                  background=[("pressed", ACCENT_DARK), ("active", WARN)],
                  lightcolor=[("pressed", ACCENT_DARK), ("active", WARN)],
                  darkcolor=[("pressed", ACCENT_DARK), ("active", WARN)])

        # Tertiary actions (Stop, Open folder) sit quietly until hovered, so
        # the row reads primary -> secondary -> tertiary rather than as four
        # buttons of equal importance.
        style.configure("Ghost.TButton", background=BG, foreground=TEXT_MUTED,
                        bordercolor=BG, lightcolor=BG, darkcolor=BG,
                        focuscolor=BG, relief="flat",
                        font=("Segoe UI", 10), padding=6)
        style.map("Ghost.TButton",
                  background=[("disabled", BG), ("active", BTN)],
                  lightcolor=[("active", BTN)],
                  darkcolor=[("active", BTN)],
                  bordercolor=[("active", BTN)],
                  foreground=[("disabled", TEXT_DIM), ("active", TEXT)])

        style.configure("Link.TButton", background=CARD, foreground=LINKEDIN,
                        bordercolor=CARD, lightcolor=CARD, darkcolor=CARD,
                        focuscolor=CARD, relief="flat",
                        font=("Segoe UI Semibold", 10), padding=(SP_S, SP_XS))
        style.map("Link.TButton",
                  background=[("active", CARD)],
                  lightcolor=[("active", CARD)],
                  darkcolor=[("active", CARD)],
                  bordercolor=[("active", CARD)],
                  foreground=[("active", LINKEDIN_HOVER)])

        # Inputs ---------------------------------------------------------
        style.configure("TCombobox", padding=4, fieldbackground=FIELD,
                        background=BTN, foreground=TEXT,
                        arrowcolor=TEXT_MUTED, insertcolor=TEXT)
        style.map("TCombobox",
                  fieldbackground=[("readonly", FIELD), ("disabled", CARD)],
                  foreground=[("disabled", TEXT_DIM)],
                  background=[("active", BTN_HOVER)],
                  arrowcolor=[("active", TEXT)],
                  bordercolor=[("focus", ACCENT)],
                  # A readonly combobox highlights its text by default, which
                  # shows up as a blue block sitting in the field.
                  selectbackground=[("readonly", FIELD)],
                  selectforeground=[("readonly", TEXT)])

        style.configure("TEntry", padding=4, fieldbackground=FIELD,
                        foreground=TEXT, insertcolor=TEXT)
        style.map("TEntry", bordercolor=[("focus", ACCENT)])

        style.configure("TSpinbox", padding=2, fieldbackground=FIELD,
                        foreground=TEXT, background=BTN,
                        arrowcolor=TEXT_MUTED, insertcolor=TEXT)
        style.map("TSpinbox",
                  arrowcolor=[("active", TEXT)],
                  bordercolor=[("focus", ACCENT)])

        # Sliders, progress, scrollbar -----------------------------------
        # clam couples the scale's parts: `background` paints the handle *and*
        # the trough outline, and any bordercolor that differs from the
        # background surfaces as grip lines across the handle. Taking all four
        # accent is the only combination that yields a clean solid handle, so
        # the track keeps a thin accent outline as the price of that. A wider
        # slider makes the handle read as a grip rather than a stray block.
        style.configure("Horizontal.TScale", troughcolor=FIELD,
                        background=ACCENT, bordercolor=ACCENT,
                        lightcolor=ACCENT, darkcolor=ACCENT,
                        sliderlength=26)
        style.map("Horizontal.TScale",
                  background=[("active", ACCENT_LIGHT)],
                  bordercolor=[("active", ACCENT_LIGHT)],
                  lightcolor=[("active", ACCENT_LIGHT)],
                  darkcolor=[("active", ACCENT_LIGHT)])
        style.configure("Horizontal.TProgressbar", background=ACCENT,
                        troughcolor=FIELD, bordercolor=BORDER,
                        lightcolor=ACCENT, darkcolor=ACCENT, thickness=8)
        style.configure("Vertical.TScrollbar", background=BTN, troughcolor=BG,
                        bordercolor=BG, arrowcolor=TEXT_MUTED,
                        lightcolor=BTN, darkcolor=BTN)
        style.map("Vertical.TScrollbar",
                  background=[("active", BTN_HOVER)],
                  lightcolor=[("active", BTN_HOVER)],
                  darkcolor=[("active", BTN_HOVER)])

        # The combobox dropdown is a plain Tk listbox, unreachable through
        # ttk styles — it has to be themed via the option database.
        self.root.option_add("*TCombobox*Listbox.background", CARD)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.root.option_add("*TCombobox*Listbox.selectForeground", ON_ACCENT)
        self.root.option_add("*TCombobox*Listbox.font", ("Segoe UI", 10))

        self._apply_rounded_buttons(style)

    def _tab(self, title):
        """Add a notebook page whose content scrolls if the window is small."""
        page = ttk.Frame(self.tabs, style="Page.TFrame", padding=SP_L)
        self.tabs.add(page, text=f"  {title}  ")

        canvas = tk.Canvas(page, bg=BG, highlightthickness=0, takefocus=0)
        bar = ttk.Scrollbar(page, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        self._canvases.append(canvas)

        inner = ttk.Frame(canvas)
        window = canvas.create_window((0, 0), window=inner, anchor="nw")

        def resized(_event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            # An always-present scrollbar on a page that fits reads as broken.
            needed = inner.winfo_reqheight() > canvas.winfo_height()
            if needed and not bar.winfo_ismapped():
                bar.pack(side="right", fill="y")
            elif not needed and bar.winfo_ismapped():
                bar.pack_forget()

        inner.bind("<Configure>", resized)
        canvas.bind("<Configure>",
                    lambda e: (canvas.itemconfig(window, width=e.width),
                               resized()))
        return inner

    @staticmethod
    def _autohide(bar):
        """A yscrollcommand that hides its scrollbar when nothing overflows."""
        def setter(first, last):
            if float(first) <= 0.0 and float(last) >= 1.0:
                if bar.winfo_ismapped():
                    bar.pack_forget()
            elif not bar.winfo_ismapped():
                bar.pack(side="right", fill="y")
            bar.set(first, last)
        return setter

    def _enclosing_canvas(self, widget):
        """The scrollable canvas a widget sits in, if any."""
        while widget is not None:
            if widget in self._canvases:
                return widget
            widget = getattr(widget, "master", None)
        return None

    def _build_settings(self, parent):
        """Preferences and everything worth knowing about this install."""
        g = self._group(parent, "  Appearance  ")
        row = ttk.Frame(g, style="Card.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text="Theme", style="Card.TLabel",
                  width=14).pack(side="left")
        self.theme_choice = tk.StringVar(value=self.theme)
        for name in ("dark", "light"):
            ttk.Radiobutton(row, text=name.capitalize(), value=name,
                            variable=self.theme_choice,
                            style="Card.TRadiobutton",
                            command=lambda: self._set_theme(
                                self.theme_choice.get())).pack(
                                    side="left", padx=(0, SP_M))

        g = self._group(parent, "  Optional features  ")
        # These are extras the user can install; saying so beats a control
        # that is greyed out for no visible reason.
        for label, available, hint in (
                ("Arabic diacritics", diacritics_available(),
                 "pip install mishkal"),
                ("Offline voices", offline_available(), "pip install pyttsx3"),
                ("Numbers as words", _numbers_available(), "pip install pyarabic"),
                ("Audio playback", playback_available(), "no player found")):
            line = ttk.Frame(g, style="Card.TFrame")
            line.pack(fill="x", pady=SP_XS // 2)
            ttk.Label(line, text=label, style="Card.TLabel",
                      width=20).pack(side="left")
            if available:
                ttk.Label(line, text="installed", style="Ok.TLabel").pack(side="left")
            else:
                ttk.Label(line, text=hint, style="Muted.TLabel").pack(side="left")

        g = self._group(parent, "  About  ")
        for label, value in (
                ("Version", __version__),
                ("Voices", "loading..."),
                ("Settings file", _settings_path())):
            line = ttk.Frame(g, style="Card.TFrame")
            line.pack(fill="x", pady=SP_XS // 2)
            ttk.Label(line, text=label, style="Card.TLabel",
                      width=14).pack(side="left")
            widget = ttk.Label(line, text=value, style="Muted.TLabel")
            widget.pack(side="left")
            if label == "Voices":
                self.voice_total_lbl = widget

        # Credit sits in About rather than in a group of its own: another
        # section header would push it off the bottom of the page.
        credit = ttk.Frame(g, style="Card.TFrame")
        credit.pack(fill="x", pady=SP_XS // 2)
        ttk.Label(credit, text="Made by", style="Card.TLabel",
                  width=14).pack(side="left")
        ttk.Label(credit, text=AUTHOR, style="Muted.TLabel").pack(side="left")
        ttk.Button(credit, text="LinkedIn", style="Link.TButton",
                   command=lambda: open_url(AUTHOR_URL)).pack(
                       side="left", padx=(SP_S, 0))

        buttons = ttk.Frame(g, style="Card.TFrame")
        buttons.pack(fill="x", pady=(SP_M, 0))
        ttk.Button(buttons, text="Open settings folder",
                   command=lambda: _open_externally(
                       os.path.dirname(_settings_path()))).pack(side="left")

    def _group(self, parent, title):
        # SP_M, not SP_L: with seven groups stacked, the extra 4px each side
        # costs ~56px of vertical room and pushes Output below the fold.
        lf = ttk.Labelframe(parent, text=title, style="Group.TLabelframe",
                            padding=SP_M)
        lf.pack(fill="x", pady=(0, SP_M))
        inner = ttk.Frame(lf, style="Card.TFrame")
        inner.pack(fill="x")
        return inner

    # --- layout --------------------------------------------------------
    def _build(self):
        outer = ttk.Frame(self.root, padding=(SP_L, SP_L, SP_L, SP_M))
        outer.pack(fill="both", expand=True)

        # Header (fixed, top) -------------------------------------------
        header = ttk.Frame(outer)
        header.pack(side="top", fill="x", pady=(0, SP_L))

        self._logo = self._load_logo()
        if self._logo is not None:
            ttk.Label(header, image=self._logo, style="TLabel").pack(
                side="left", padx=(0, 12))

        titles = ttk.Frame(header)
        titles.pack(side="left", anchor="w")
        ttk.Label(titles, text="Polyvox", style="Header.TLabel").pack(anchor="w")
        ttk.Label(titles, text="Every voice, every language",
                  style="Sub.TLabel").pack(anchor="w")

        self.theme_btn = ttk.Button(header, width=3, style="Ghost.TButton",
                                    command=self._toggle_theme)
        self.theme_btn.pack(side="right", anchor="n")
        self._sync_theme_button()

        # Footer (fixed, bottom) — always visible -----------------------
        footer = ttk.Frame(outer)
        footer.pack(side="bottom", fill="x", pady=(SP_M, 0))
        ttk.Separator(footer, orient="horizontal").pack(
            side="top", fill="x", pady=(0, SP_M))

        prog_row = ttk.Frame(footer)
        prog_row.pack(side="top", fill="x", pady=(0, 2))
        self.progress = ttk.Progressbar(prog_row, mode="determinate", maximum=100)
        self.progress.pack(side="left", fill="x", expand=True)
        self.pct_lbl = ttk.Label(prog_row, text="0%", style="Sub.TLabel", width=5)
        self.pct_lbl.pack(side="left", padx=(8, 0))

        self.status = ttk.Label(footer, text="Ready.", style="Sub.TLabel")
        self.status.pack(side="top", anchor="w")

        btns = ttk.Frame(footer)
        btns.pack(side="top", fill="x", pady=(8, 0))
        self.gen_btn = ttk.Button(btns, text="Generate",
                                  style="Accent.TButton", command=self._on_generate)
        self.gen_btn.pack(side="left")
        self.play_btn = ttk.Button(btns, text="▶ Play", command=self._play,
                                   state="disabled")
        self.play_btn.pack(side="left", padx=SP_M)
        self.stop_btn = ttk.Button(btns, text="■ Stop", style="Ghost.TButton",
                                   command=self._stop)
        self.stop_btn.pack(side="left")
        self.folder_btn = ttk.Button(btns, text="Open folder",
                                     style="Ghost.TButton",
                                     command=self._open_folder, state="disabled")
        self.folder_btn.pack(side="left", padx=SP_S)

        # Tabs (middle) -------------------------------------------------
        # One screen per concern, so nothing important sits below the fold.
        self.tabs = ttk.Notebook(outer, style="Main.TNotebook")
        self.tabs.pack(side="top", fill="both", expand=True)
        self._canvases = []
        self.root.bind_all("<MouseWheel>", self._on_wheel)

        body = self._tab("Voice")
        text_tab = self._tab("Text")
        output_tab = self._tab("Output")
        recent_tab = self._tab("Recent")
        settings_tab = self._tab("Settings")

        # Voice group ---------------------------------------------------
        g = self._group(body, "  Voice  ")
        pick = ttk.Frame(g, style="Card.TFrame")
        pick.pack(fill="x")
        self.voice_var = tk.StringVar(value=self.voice_catalog[0][0])
        self.voice_box = ttk.Combobox(pick, textvariable=self.voice_var,
                                      state="readonly",
                                      values=[l for l, _ in self.voice_catalog])
        self.voice_box.pack(side="left", fill="x", expand=True)
        # Once the user picks a voice themselves, the catalog arriving later
        # must not yank the selection back to whatever was saved.
        self.voice_box.bind("<<ComboboxSelected>>",
                            lambda e: setattr(self, "_wanted_voice", None))
        self.preview_btn = ttk.Button(pick, text="▶ Preview", command=self._preview)
        self.preview_btn.pack(side="left", padx=(8, 0))

        filt = ttk.Frame(g, style="Card.TFrame")
        filt.pack(fill="x", pady=(6, 0))
        ttk.Label(filt, text="Filter:", style="Muted.TLabel").pack(side="left")
        self.voice_filter = tk.StringVar()
        ttk.Entry(filt, textvariable=self.voice_filter).pack(
            side="left", fill="x", expand=True, padx=(6, 6))
        self.voice_count = ttk.Label(filt, text="", style="Muted.TLabel")
        self.voice_count.pack(side="left")
        self.voice_filter.trace_add("write", lambda *_: self._filter_voices())

        # Second voice for Latin-script runs, so an Arabic voice does not
        # have to spell its way through embedded English.
        second = ttk.Frame(g, style="Card.TFrame")
        second.pack(fill="x", pady=(8, 0))
        self.dual_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(second, text="Separate voice for Latin text:",
                        variable=self.dual_var, style="Card.TCheckbutton",
                        command=self._sync_dual).pack(side="left")
        self.voice2_var = tk.StringVar(value=VOICES[-3][0])
        self.voice2_box = ttk.Combobox(second, textvariable=self.voice2_var,
                                       state="disabled",
                                       values=[l for l, _ in self.voice_catalog])
        self.voice2_box.pack(side="left", fill="x", expand=True, padx=(8, 0))

        # Offline mode. Never automatic: the system voices sound markedly
        # worse, and on most machines there is no Arabic one at all.
        offline_row = ttk.Frame(g, style="Card.TFrame")
        offline_row.pack(fill="x", pady=(8, 0))
        self.offline_var = tk.BooleanVar(value=False)
        self.offline_check = ttk.Checkbutton(
            offline_row, text="Offline mode (system voices — lower quality)",
            variable=self.offline_var, style="Card.TCheckbutton",
            command=self._sync_offline)
        self.offline_check.pack(side="left")
        self.offline_note = ttk.Label(offline_row, text="", style="Muted.TLabel")
        self.offline_note.pack(side="left", padx=8)
        if not offline_available():
            self.offline_check.state(["disabled"])
            self.offline_note.config(text="needs: pip install pyttsx3")

        # Tuning group --------------------------------------------------
        g = self._group(body, "  Voice tuning  ")
        self.speed = Slider(g, "Speed", -50, 100, 0,
                            lambda v: f"{'+' if v>=0 else ''}{int(round(v))}%")
        self.volume = Slider(g, "Volume", -100, 100, 0,
                             lambda v: f"{'+' if v>=0 else ''}{int(round(v))}%")
        self.pitch = Slider(g, "Pitch", -50, 50, 0,
                            lambda v: f"{'+' if v>=0 else ''}{int(round(v))} Hz")

        # Text group ----------------------------------------------------
        g = self._group(text_tab, "  Text  ")
        tools = ttk.Frame(g, style="Card.TFrame")
        tools.pack(fill="x", pady=(0, 6))
        ttk.Label(tools, text="Insert:", style="Muted.TLabel").pack(side="left")
        for token in ("[short-pause]", "[pause]", "[long-pause]"):
            ttk.Button(tools, text=token, width=13,
                       command=lambda t=token: self._insert(t)).pack(side="left", padx=3)
        self.char_lbl = ttk.Label(tools, text="0 chars", style="Muted.TLabel")
        self.char_lbl.pack(side="right")

        # Arabic text helpers -------------------------------------------
        helpers = ttk.Frame(g, style="Card.TFrame")
        helpers.pack(fill="x", pady=(0, 6))
        self.tashkeel_btn = ttk.Button(helpers, text="Add diacritics",
                                       command=self._add_diacritics)
        self.tashkeel_btn.pack(side="left")
        ttk.Button(helpers, text="Preview spoken text",
                   command=self._show_spoken).pack(side="left", padx=6)
        self.numbers_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(helpers, text="Numbers as Arabic words",
                        variable=self.numbers_var,
                        style="Card.TCheckbutton").pack(side="left", padx=6)
        if not diacritics_available():
            self.tashkeel_btn.state(["disabled"])

        text_wrap = ttk.Frame(g, style="Card.TFrame")
        text_wrap.pack(fill="both", expand=True)
        self.text = tk.Text(text_wrap, height=7, wrap="word", font=("Segoe UI", 12),
                            relief="flat", borderwidth=0, undo=True,
                            bg=FIELD, fg=TEXT, insertbackground=ACCENT_LIGHT,
                            selectbackground=SELECT, selectforeground=SELECT_FG,
                            highlightthickness=1, highlightbackground=BORDER,
                            highlightcolor=ACCENT, padx=10, pady=8)
        text_sb = ttk.Scrollbar(text_wrap, orient="vertical",
                                command=self.text.yview)
        self.text.configure(yscrollcommand=self._autohide(text_sb))
        text_sb.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        # Arabic reads right-to-left, so the paragraph should sit on the right.
        self.text.tag_configure("rtl", justify="right")
        self.text.insert("1.0",
                         "مرحبا [pause] كيف حالك؟ [long-pause] أهلا وسهلا بك.")
        self.text.bind("<KeyRelease>", self._on_text_changed)
        self._install_editing(self.text)
        self._sync_direction()

        # Pause durations ----------------------------------------------
        g = self._group(text_tab, "  Pause lengths (seconds)  ")
        self.pause_vars = {}
        defaults = {"[short-pause]": 0.3, "[pause]": 0.5, "[long-pause]": 1.2}
        for token, dflt in defaults.items():
            cell = ttk.Frame(g, style="Card.TFrame")
            cell.pack(side="left", expand=True, fill="x", padx=4)
            ttk.Label(cell, text=token, style="Muted.TLabel").pack()
            var = tk.DoubleVar(value=dflt)
            ttk.Spinbox(cell, from_=0.0, to=10.0, increment=0.1, width=6,
                        textvariable=var, format="%.1f").pack()
            self.pause_vars[token] = var

        # Output group --------------------------------------------------
        g = self._group(output_tab, "  Output  ")
        row = ttk.Frame(g, style="Card.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text="Format:", style="Muted.TLabel").pack(side="left")
        self.fmt_var = tk.StringVar(value="wav")
        fmt_box = ttk.Combobox(row, textvariable=self.fmt_var, state="readonly",
                               width=6, values=FORMATS)
        fmt_box.pack(side="left", padx=(6, 12))
        self.srt_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row, text="Also write subtitles (.srt)",
                        variable=self.srt_var,
                        style="Card.TCheckbutton").pack(side="left")

        path_row = ttk.Frame(g, style="Card.TFrame")
        path_row.pack(fill="x", pady=(8, 0))
        self.out_var = tk.StringVar(value=default_output_path())
        ttk.Entry(path_row, textvariable=self.out_var).pack(
            side="left", fill="x", expand=True)
        ttk.Button(path_row, text="Browse...", command=self._browse).pack(
            side="left", padx=(8, 0))
        # Keep the filename's extension honest when the format changes.
        self.fmt_var.trace_add("write", lambda *_: self._on_format_change())

        batch_row = ttk.Frame(g, style="Card.TFrame")
        batch_row.pack(fill="x", pady=(8, 0))
        ttk.Button(batch_row, text="Batch from file / folder...",
                   command=self._batch).pack(side="left")
        ttk.Label(batch_row,
                  text="one audio file per line, or per .txt in a folder",
                  style="Muted.TLabel").pack(side="left", padx=8)

        # Audio polish --------------------------------------------------
        g = self._group(output_tab, "  Audio polish  ")
        polish = ttk.Frame(g, style="Card.TFrame")
        polish.pack(fill="x")
        self.normalize_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(polish, text="Normalize loudness",
                        variable=self.normalize_var,
                        style="Card.TCheckbutton").pack(side="left")
        self.trim_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(polish, text="Trim silence",
                        variable=self.trim_var,
                        style="Card.TCheckbutton").pack(side="left", padx=12)
        ttk.Label(polish, text="Fade (s):", style="Muted.TLabel").pack(side="left")
        self.fade_var = tk.DoubleVar(value=0.0)
        ttk.Spinbox(polish, from_=0.0, to=5.0, increment=0.1, width=5,
                    textvariable=self.fade_var, format="%.1f").pack(
                        side="left", padx=(6, 0))

        # History -------------------------------------------------------
        g = self._group(recent_tab, "  Recent files  ")
        hist_wrap = ttk.Frame(g, style="Card.TFrame")
        hist_wrap.pack(fill="both", expand=True)
        self.history = []
        self.hist_list = tk.Listbox(
            hist_wrap, height=4, activestyle="none", font=("Segoe UI", 9),
            bg=FIELD, fg=TEXT, selectbackground=ACCENT,
            selectforeground=ON_ACCENT, highlightthickness=1,
            highlightbackground=BORDER, highlightcolor=ACCENT,
            relief="flat", borderwidth=0)
        hist_sb = ttk.Scrollbar(hist_wrap, orient="vertical",
                                command=self.hist_list.yview)
        self.hist_list.configure(yscrollcommand=self._autohide(hist_sb))
        hist_sb.pack(side="right", fill="y")
        self.hist_list.pack(side="left", fill="both", expand=True)
        self.hist_list.bind("<Double-Button-1>", lambda e: self._hist_play())

        hist_btns = ttk.Frame(g, style="Card.TFrame")
        hist_btns.pack(fill="x", pady=(6, 0))
        ttk.Button(hist_btns, text="▶ Play", command=self._hist_play).pack(side="left")
        ttk.Button(hist_btns, text="Open folder",
                   command=self._hist_folder).pack(side="left", padx=6)
        ttk.Button(hist_btns, text="Restore settings",
                   command=self._hist_restore).pack(side="left")

        self._build_settings(settings_tab)

        self._update_chars()
        self._filter_voices()

    # --- settings ------------------------------------------------------
    def _apply_settings(self):
        """Restore what the user had last time, ignoring anything unusable."""
        s = self.settings
        try:
            self.speed.set(float(s.get("speed", 0)))
            self.volume.set(float(s.get("volume", 0)))
            self.pitch.set(float(s.get("pitch", 0)))
        except (TypeError, ValueError):
            pass

        for token, var in self.pause_vars.items():
            try:
                var.set(float(s["pauses"][token]))
            except (KeyError, TypeError, ValueError):
                pass

        fmt = s.get("format")
        if fmt in FORMATS:
            self.fmt_var.set(fmt)
        self.srt_var.set(bool(s.get("subtitles", False)))
        self.numbers_var.set(bool(s.get("numbers", False)))
        if offline_available():
            self.offline_var.set(bool(s.get("offline", False)))
        self.normalize_var.set(bool(s.get("normalize", False)))
        self.trim_var.set(bool(s.get("trim_silence", False)))
        try:
            self.fade_var.set(float(s.get("fade", 0.0)))
        except (TypeError, ValueError):
            pass

        self.dual_var.set(bool(s.get("dual_voice", False)))
        self._sync_dual()
        # Like the primary voice, this is stored as a stable id and may only
        # resolve to a label once the full catalog arrives.
        self._wanted_voice2 = s.get("secondary_voice") or DEFAULT_SECONDARY_VOICE
        self._select_voice_id(self._wanted_voice2, box="voice2")

        folder = s.get("output_folder")
        if folder and os.path.isdir(folder):
            name = os.path.basename(self.out_var.get()) or "output.wav"
            self.out_var.set(swap_extension(os.path.join(folder, name),
                                            self.fmt_var.get()))

        # The saved voice is a stable id; the label it maps to may only show
        # up once the full catalog loads, so remember it for _load_voices too.
        self._wanted_voice = s.get("voice")
        self._select_voice_id(self._wanted_voice)

    def _collect_settings(self):
        return {
            "voice": self._voice_id(),
            "speed": self.speed.get(),
            "volume": self.volume.get(),
            "pitch": self.pitch.get(),
            "pauses": {t: v.get() for t, v in self.pause_vars.items()},
            "format": self.fmt_var.get(),
            "subtitles": bool(self.srt_var.get()),
            "theme": self.theme,
            "numbers": bool(self.numbers_var.get()),
            "offline": bool(self.offline_var.get()),
            "normalize": bool(self.normalize_var.get()),
            "trim_silence": bool(self.trim_var.get()),
            "fade": self._fade_seconds(),
            "dual_voice": bool(self.dual_var.get()),
            "secondary_voice": self._secondary_voice(),
            "output_folder": os.path.dirname(self.out_var.get().strip()),
        }

    def _on_close(self):
        # Cancel the queued tick as well as stopping the loop: a pending
        # `after` fires on a destroyed interpreter and prints a Tcl error.
        self._pumping = False
        if self._pump_after is not None:
            try:
                self.root.after_cancel(self._pump_after)
            except tk.TclError:
                pass
            self._pump_after = None
        try:
            save_settings(self._collect_settings())
        except tk.TclError:
            pass
        self._cancel.set()
        self._stop()
        try:
            os.remove(self._preview_tmp)
        except OSError:
            pass
        self.root.destroy()

    # --- rounded widgets ------------------------------------------------
    # ttk has no border-radius, so a rounded button means handing ttk a
    # picture of one and letting it nine-slice: RADIUS px of each corner is
    # pinned, the middle stretches to the label. Tiles come from
    # assets/make_widgets.py.
    _TILE_RADIUS = 10
    _ROUNDED_ROLES = {"TButton": "btn", "Accent.TButton": "accent",
                      "Cancel.TButton": "cancel"}

    def _apply_rounded_buttons(self, style):
        """Swap the flat button faces for rounded ones, if we can.

        Entirely cosmetic, so every failure path just leaves the flat styles
        in place: a missing asset folder, a Tk without PNG support, or a
        theme engine that will not take the element all end up the same way.
        """
        folder = os.path.join(_bundle_dir(), "assets", "widgets")
        if not os.path.isdir(folder):
            return
        for target, role in self._ROUNDED_ROLES.items():
            element = f"{self.theme}.{role}.face"
            try:
                if element not in self._rounded_elements:
                    images = {}
                    for state in ("normal", "active", "pressed", "disabled"):
                        path = os.path.join(
                            folder, f"{self.theme}-{role}-{state}.png")
                        if not os.path.exists(path):
                            raise FileNotFoundError(path)
                        images[state] = tk.PhotoImage(file=path)
                    # PhotoImages are dropped the moment nothing references
                    # them, taking the element's artwork with them.
                    self._tile_images.append(images)
                    style.element_create(
                        element, "image", images["normal"],
                        ("disabled", images["disabled"]),
                        ("pressed", images["pressed"]),
                        ("active", images["active"]),
                        border=self._TILE_RADIUS, sticky="nsew")
                    self._rounded_elements.add(element)
                style.layout(target, [
                    (element, {"sticky": "nsew", "children": [
                        ("Button.padding", {"sticky": "nsew", "children": [
                            ("Button.label", {"sticky": "nsew"})]})]})])
            except (tk.TclError, OSError):
                return  # keep the flat look rather than a half-styled one

        # Ghost inherits TButton's layout, so redefining that above would
        # otherwise hand the quiet buttons a filled face and flatten the
        # primary/secondary/tertiary hierarchy. Give it a face-less layout.
        try:
            for flat in ("Ghost.TButton", "Link.TButton"):
                style.layout(flat, [
                    ("Button.padding", {"sticky": "nsew", "children": [
                        ("Button.label", {"sticky": "nsew"})]})])
        except tk.TclError:
            pass

    # --- theming --------------------------------------------------------
    def _load_logo(self):
        """The header mark, or None if the asset is missing."""
        path = os.path.join(_bundle_dir(), "assets", "logo48.png")
        if not os.path.exists(path):
            return None
        try:
            return tk.PhotoImage(file=path)
        except tk.TclError:
            return None  # a Tk without PNG support; the header just loses it

    def _sync_theme_button(self):
        if getattr(self, "theme_choice", None) is not None:
            self.theme_choice.set(self.theme)
        # The button shows what you would switch *to*, which is the common
        # convention and avoids people reading it as a state indicator.
        self.theme_btn.config(text="☀" if self.theme == "dark" else "☾")

    def _toggle_theme(self):
        self._set_theme("light" if self.theme == "dark" else "dark")

    def _set_theme(self, name):
        self.theme = use_theme(name)
        self.root.configure(bg=BG)
        _apply_titlebar(self.root, name == "dark")
        self._init_style()          # ttk widgets pick this up on their own
        self._restyle_widgets()     # plain Tk widgets need telling
        self._sync_theme_button()

    def _restyle_widgets(self):
        """Re-colour the widgets that are not ttk.

        tk.Text, tk.Listbox and tk.Canvas take their colours as options at
        creation, so a theme switch has to set them again by hand.
        """
        for canvas in self._canvases:
            canvas.configure(bg=BG)
        self.text.configure(
            bg=FIELD, fg=TEXT, insertbackground=ACCENT_LIGHT,
            selectbackground=SELECT, selectforeground=SELECT_FG,
            highlightbackground=BORDER, highlightcolor=ACCENT)
        self.hist_list.configure(
            bg=FIELD, fg=TEXT, selectbackground=ACCENT,
            selectforeground=ON_ACCENT, highlightbackground=BORDER,
            highlightcolor=ACCENT)
        # Status text carries a state colour that the style does not own.
        current = str(self.status.cget("foreground"))
        if current not in (OK, WARN, ERR):
            self.status.config(foreground=TEXT_MUTED)

    # --- background -> UI ----------------------------------------------
    def _ui(self, func, *args):
        """Hand work back to the Tk thread from a worker thread.

        Tkinter is not thread-safe, and `after` called from another thread
        registers the callback without reliably waking the event loop — so
        the work is queued here and drained by _pump on the Tk thread.
        """
        self._ui_queue.put((func, args))

    def _pump(self):
        """Drain the worker->UI queue. Runs on the Tk thread only."""
        try:
            while True:
                func, args = self._ui_queue.get_nowait()
                try:
                    func(*args)
                except tk.TclError:
                    pass  # widget went away mid-update; nothing to do
        except queue.Empty:
            pass
        if self._pumping:
            self._pump_after = self.root.after(40, self._pump)

    # --- voice catalog -------------------------------------------------
    def _load_voices(self):
        """Fetch the full voice list in the background.

        Failure is fine — the built-in list is already showing, so the app
        just keeps working with it.
        """
        try:
            voices = asyncio.run(edge_tts.list_voices())
            catalog = build_voice_catalog(voices)
        except Exception:
            return
        if catalog:
            self._ui(self._voices_loaded, catalog)

    def _voices_loaded(self, catalog):
        self.voice_catalog = catalog
        if getattr(self, "voice_total_lbl", None) is not None:
            self.voice_total_lbl.config(text=f"{len(catalog)} available")
        self._filter_voices()
        self._select_voice_id(getattr(self, "_wanted_voice", None)
                              or self._voice_id())
        self._select_voice_id(getattr(self, "_wanted_voice2", None)
                              or DEFAULT_SECONDARY_VOICE, box="voice2")

    def _filter_voices(self):
        """Narrow the dropdown to voices matching the filter box."""
        needle = self.voice_filter.get().strip().lower()
        labels = [l for l, _ in self.voice_catalog
                  if not needle or needle in l.lower()]
        if not labels:  # never leave the user with an empty dropdown
            labels = [l for l, _ in self.voice_catalog]
        self.voice_box.config(values=labels)
        self.voice2_box.config(values=[l for l, _ in self.voice_catalog])
        self.voice_count.config(text=f"{len(labels)} voices")
        if self.voice_var.get() not in labels:
            self.voice_var.set(labels[0])

    def _select_voice_id(self, voice_id, box="voice"):
        if not voice_id:
            return
        widget = self.voice_box if box == "voice" else self.voice2_box
        var = self.voice_var if box == "voice" else self.voice2_var
        for label, vid in self.voice_catalog:
            if vid == voice_id:
                if label not in widget.cget("values"):
                    widget.config(values=[l for l, _ in self.voice_catalog])
                var.set(label)
                return

    def _voice_id(self):
        label = self.voice_var.get()
        for lbl, vid in self.voice_catalog:
            if lbl == label:
                return vid
        return self.voice_catalog[0][1]

    # --- small helpers -------------------------------------------------
    def _on_wheel(self, event):
        """Scroll whatever is under the pointer, falling back to the page.

        Tk delivers <MouseWheel> to the focused widget on Windows, so the
        widget under the cursor has to be looked up explicitly — otherwise
        the page scrolls out from under someone editing the text box.

        A text box that is already at the end of its content must hand the
        scroll back to the page, or hovering the (large) editor makes the
        window feel stuck.
        """
        widget = self.root.winfo_containing(event.x_root, event.y_root)
        delta = int(-event.delta / 120)
        if isinstance(widget, (tk.Text, tk.Listbox)) and \
                self._can_scroll(widget, delta):
            widget.yview_scroll(delta, "units")
        else:
            canvas = self._enclosing_canvas(widget)
            if canvas is not None:
                canvas.yview_scroll(delta, "units")
        return "break"

    @staticmethod
    def _can_scroll(widget, delta):
        """True when widget still has room to move in that direction."""
        try:
            first, last = widget.yview()
        except (tk.TclError, ValueError):
            return False
        if first <= 0.0 and last >= 1.0:
            return False                      # content fits; nothing to scroll
        return last < 1.0 if delta > 0 else first > 0.0

    # --- clipboard ------------------------------------------------------
    def _install_editing(self, widget):
        """Make an editor behave the way people expect it to.

        Two gaps in Tk's defaults, both of which read as "copy/paste is
        broken":

        * <<Copy>> and friends are mapped by *keysym* (<Control-Key-c>). On a
          non-Latin keyboard layout — Arabic, Hebrew, Cyrillic — Ctrl+C sends
          a different keysym and the virtual event never fires. Matching on
          the hardware keycode instead works on every layout.
        * There is no right-click menu at all, which is how a lot of people
          paste in the first place.
        """
        widget.bind("<Key>", self._clipboard_by_keycode)
        menu = tk.Menu(widget, tearoff=0)
        for label, command in (
                ("Cut", lambda: widget.event_generate("<<Cut>>")),
                ("Copy", lambda: widget.event_generate("<<Copy>>")),
                ("Paste", lambda: widget.event_generate("<<Paste>>")),
                (None, None),
                ("Select all", lambda: widget.event_generate("<<SelectAll>>"))):
            if label is None:
                menu.add_separator()
            else:
                menu.add_command(label=label, command=command)
        self._menus.append(menu)

        def popup(event):
            widget.focus_set()
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()
            return "break"

        widget.bind("<Button-3>", popup)

    # Windows/X11 hardware keycodes for the clipboard keys. These do not move
    # when the keyboard layout changes, which is the whole point.
    _EDIT_KEYCODES = {67: "<<Copy>>", 86: "<<Paste>>", 88: "<<Cut>>",
                      65: "<<SelectAll>>", 90: "<<Undo>>", 89: "<<Redo>>"}

    def _clipboard_by_keycode(self, event):
        if not (event.state & 0x4):           # Control held?
            return None
        virtual = self._EDIT_KEYCODES.get(event.keycode)
        if virtual is None:
            return None
        # Already handled natively on a Latin layout; firing again would
        # paste twice, so only step in when the keysym did not match.
        if event.keysym.lower() in ("c", "v", "x", "a", "z", "y"):
            return None
        event.widget.event_generate(virtual)
        return "break"

    def _bind_shortcuts(self):
        self.root.bind("<Control-Return>", lambda e: self._shortcut(self._on_generate))
        self.text.bind("<Control-Return>", lambda e: self._shortcut(self._on_generate))
        self.root.bind("<Control-p>", lambda e: self._shortcut(self._preview))
        self.root.bind("<Control-s>", lambda e: self._shortcut(self._browse))
        self.root.bind("<space>", self._on_space)

    def _shortcut(self, action):
        action()
        return "break"  # keep Ctrl+Enter from also inserting a newline

    def _on_space(self, _event):
        """Space toggles playback, unless the user is typing into something."""
        focused = self.root.focus_get()
        if isinstance(focused, (tk.Text, tk.Entry, ttk.Entry, ttk.Combobox,
                                ttk.Spinbox)):
            return None
        self._play()
        return "break"

    def _insert(self, token):
        self.text.insert("insert", token)
        self._update_chars()

    # --- Arabic text helpers -------------------------------------------
    def _sync_dual(self):
        self.voice2_box.config(
            state="readonly" if self.dual_var.get() else "disabled")

    def _sync_offline(self):
        """Warn when offline mode cannot actually pronounce the text."""
        if not self.offline_var.get():
            self.offline_note.config(text="", foreground=TEXT_MUTED)
            return
        body = self.text.get("1.0", "end").strip()
        if offline_voice_for(body) is None:
            names = ", ".join(n for _, n, _ in offline_voices()) or "none"
            self.offline_note.config(
                text="no matching system voice", foreground=WARN)
            messagebox.showwarning(
                "No Arabic system voice",
                "Offline mode uses the voices Windows has installed, and none "
                "of them matches this text.\n\n"
                f"Installed: {names}\n\n"
                "Arabic needs the Windows Arabic language pack "
                "(Settings → Time & language → Language). Without it, offline "
                "mode will mispronounce Arabic badly.\n\n"
                "Subtitles are also unavailable offline.")
        else:
            self.offline_note.config(text="subtitles unavailable offline",
                                     foreground=TEXT_MUTED)

    def _secondary_voice(self):
        """The Latin-script voice id, or None when dual voice is off."""
        if not self.dual_var.get():
            return None
        label = self.voice2_var.get()
        for lbl, vid in self.voice_catalog:
            if lbl == label:
                return vid
        return DEFAULT_SECONDARY_VOICE

    def _sync_direction(self):
        """Right-align the text box when the content is mostly Arabic."""
        body = self.text.get("1.0", "end")
        self.text.tag_remove("rtl", "1.0", "end")
        if is_mostly_arabic(body):
            self.text.tag_add("rtl", "1.0", "end")

    def _on_text_changed(self, _=None):
        self._update_chars()
        self._sync_direction()

    def _replace_text(self, new_text):
        self.text.delete("1.0", "end")
        self.text.insert("1.0", new_text)
        self._on_text_changed()

    def _add_diacritics(self):
        """Diacritize the text, letting the user compare before applying."""
        original = self.text.get("1.0", "end").strip()
        if not original:
            return
        self.tashkeel_btn.state(["disabled"])
        self.status.config(text="Adding diacritics...", foreground=TEXT_MUTED)
        threading.Thread(target=self._tashkeel_worker, args=(original,),
                         daemon=True).start()

    def _tashkeel_worker(self, original):
        try:
            self._ui(self._tashkeel_done, original, add_diacritics(original))
        except Exception as e:
            self._ui(self._tashkeel_failed, e)

    def _tashkeel_failed(self, err):
        self.tashkeel_btn.state(["!disabled"])
        self.status.config(text="Ready.", foreground=TEXT_MUTED)
        messagebox.showinfo("Diacritics unavailable", str(err))

    def _tashkeel_done(self, original, result):
        self.tashkeel_btn.state(["!disabled"])
        self.status.config(text="Ready.", foreground=TEXT_MUTED)
        if result.strip() == original.strip():
            messagebox.showinfo("No change",
                                "The text already carries its diacritics.")
            return
        if self._confirm_replacement("Add diacritics?", original, result):
            self._replace_text(result)

    def _show_spoken(self):
        """Show the text exactly as it will be sent to the voice."""
        original = self.text.get("1.0", "end").strip()
        result = spoken_text(original, numbers=self.numbers_var.get())
        if result.strip() == original.strip():
            messagebox.showinfo(
                "Spoken text",
                "The voice receives your text unchanged.\n\n"
                "Tick 'Numbers as Arabic words' to spell digits out.")
            return
        self._confirm_replacement("This is what will be spoken", original,
                                  result, apply_label=None)

    def _confirm_replacement(self, title, before, after, apply_label="Apply"):
        """Side-by-side before/after. Returns True when the user accepts.

        Automatic Arabic processing is never perfect, so nothing rewrites the
        user's text without them seeing it first.
        """
        win = tk.Toplevel(self.root)
        win.title(title)
        win.configure(bg=BG)
        win.geometry("720x460")
        win.transient(self.root)
        win.grab_set()
        _apply_titlebar(win, self.theme == "dark")

        outcome = {"ok": False}
        frame = ttk.Frame(win, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=title, style="Header.TLabel").pack(anchor="w")
        ttk.Label(frame, text="Review the change before applying it.",
                  style="Sub.TLabel").pack(anchor="w", pady=(0, 10))

        for caption, content in (("Before", before), ("After", after)):
            ttk.Label(frame, text=caption, style="Sub.TLabel").pack(anchor="w")
            box = tk.Text(frame, height=6, wrap="word", font=("Segoe UI", 12),
                          bg=FIELD, fg=TEXT, relief="flat", borderwidth=0,
                          highlightthickness=1, highlightbackground=BORDER,
                          padx=8, pady=6)
            box.insert("1.0", content)
            box.tag_configure("rtl", justify="right")
            if is_mostly_arabic(content):
                box.tag_add("rtl", "1.0", "end")
            box.config(state="disabled")
            box.pack(fill="both", expand=True, pady=(0, 10))

        btns = ttk.Frame(frame)
        btns.pack(fill="x")

        def accept():
            outcome["ok"] = True
            win.destroy()

        if apply_label:
            ttk.Button(btns, text=apply_label, style="Accent.TButton",
                       command=accept).pack(side="left")
            ttk.Button(btns, text="Cancel",
                       command=win.destroy).pack(side="left", padx=8)
        else:
            ttk.Button(btns, text="Close", style="Accent.TButton",
                       command=win.destroy).pack(side="left")

        self.root.wait_window(win)
        return outcome["ok"]

    # --- batch ----------------------------------------------------------
    def _batch(self):
        """Render many entries in one go, into a folder the user picks."""
        if self._busy:
            return
        source = filedialog.askopenfilename(
            title="Pick a text file (or Cancel to pick a folder)",
            filetypes=[("Text files", "*.txt"), ("CSV files", "*.csv"),
                       ("All files", "*.*")])
        if not source:
            source = filedialog.askdirectory(
                title="Pick a folder of .txt files")
        if not source:
            return

        try:
            entries = read_batch_entries(source)
        except OSError as e:
            messagebox.showerror("Cannot read that", str(e))
            return
        if not entries:
            messagebox.showinfo(
                "Nothing to do",
                "No usable entries were found.\n\n"
                "Use a .txt file with one line per clip, or a folder of "
                ".txt files.")
            return

        dest = filedialog.askdirectory(title="Where should the audio go?")
        if not dest:
            return
        if not _is_writable(dest):
            messagebox.showerror(
                "Cannot save there",
                f"You do not have permission to write to:\n\n{dest}")
            return
        if not messagebox.askyesno(
                "Start batch?",
                f"{len(entries)} file{'s' if len(entries) != 1 else ''} will be "
                f"written to:\n\n{dest}\n\nExisting files with the same names "
                f"are replaced."):
            return

        self._stop()
        self._cancel.clear()
        self._busy = True
        self.gen_btn.config(text="Cancel", style="Cancel.TButton")
        self.preview_btn.config(state="disabled")
        self._set_progress(0, f"Batch: 0 of {len(entries)}")

        args = (entries, dest, self._voice_id(), self.speed.get(),
                self.volume.get(), self.pitch.get(), self._pause_durations(),
                self.fmt_var.get(), bool(self.srt_var.get()),
                self._render_options())
        threading.Thread(target=self._batch_worker, args=args,
                         daemon=True).start()

    def _batch_worker(self, entries, dest, voice, speed, volume, pitch,
                      pauses, fmt, subtitles, options):
        written, failed = [], []
        try:
            for i, (hint, body) in enumerate(entries, start=1):
                if self._cancel.is_set():
                    raise Cancelled()
                stem = hint or safe_filename(body, i)
                out = os.path.join(dest, f"{stem}.{fmt}")
                self._ui(self._set_progress, (i - 1) / len(entries),
                         f"Batch: {i} of {len(entries)} — {os.path.basename(out)}")
                try:
                    generate_wav(body, voice, speed, volume, pitch, pauses,
                                 out, cancel=self._cancel, fmt=fmt,
                                 subtitles=subtitles, **options)
                    written.append(out)
                except Cancelled:
                    raise
                except Exception as e:
                    # One bad entry should not throw away the whole batch.
                    failed.append((stem, str(e)))
            self._ui(self._batch_done, dest, written, failed)
        except Cancelled:
            self._ui(self._batch_cancelled, written)
        except Exception as e:
            self._ui(self._on_error, e)

    def _batch_done(self, dest, written, failed):
        self._idle()
        for path in written:
            self._remember(path)
        self._set_progress(1.0, f"Batch finished: {len(written)} file(s) in {dest}")
        self.status.config(foreground=OK if not failed else WARN)
        if failed:
            detail = "\n".join(f"• {name}: {err}" for name, err in failed[:8])
            more = f"\n\n...and {len(failed) - 8} more." if len(failed) > 8 else ""
            messagebox.showwarning(
                "Some entries failed",
                f"{len(written)} succeeded, {len(failed)} failed.\n\n"
                f"{detail}{more}")

    def _batch_cancelled(self, written):
        self._idle()
        for path in written:
            self._remember(path)
        self._set_progress(0, f"Batch cancelled after {len(written)} file(s).")
        self.status.config(foreground=WARN)

    # --- history --------------------------------------------------------
    def _remember(self, path):
        """Record a finished render so it can be replayed or restored."""
        entry = {"path": path, "settings": self._collect_settings(),
                 "text": self.text.get("1.0", "end").strip()}
        self.history.insert(0, entry)
        del self.history[HISTORY_LIMIT:]
        self.hist_list.delete(0, "end")
        for item in self.history:
            self.hist_list.insert("end", os.path.basename(item["path"]))

    def _hist_selection(self):
        picked = self.hist_list.curselection()
        if not picked:
            return None
        return self.history[picked[0]]

    def _hist_play(self):
        entry = self._hist_selection()
        if entry and os.path.exists(entry["path"]):
            self.last_saved = entry["path"]
            self._play()

    def _hist_folder(self):
        entry = self._hist_selection()
        if entry:
            _open_externally(os.path.dirname(entry["path"]))

    def _hist_restore(self):
        """Put the sliders, voice and text back to how that render was made."""
        entry = self._hist_selection()
        if not entry:
            return
        self.settings = entry["settings"]
        self._wanted_voice = entry["settings"].get("voice")
        self._apply_settings()
        self._replace_text(entry["text"])
        self.out_var.set(entry["path"])
        self.status.config(text=f"Restored: {os.path.basename(entry['path'])}",
                           foreground=TEXT_MUTED)

    def _update_chars(self, _=None):
        n = len(self.text.get("1.0", "end").strip())
        self.char_lbl.config(text=f"{n} chars")

    def _on_format_change(self):
        current = self.out_var.get().strip()
        if current:
            self.out_var.set(swap_extension(current, self.fmt_var.get()))

    def _browse(self):
        current = self.out_var.get().strip()
        fmt = self.fmt_var.get()
        path = filedialog.asksaveasfilename(
            defaultextension=f".{fmt}",
            filetypes=[(f"{fmt.upper()} audio", f"*.{fmt}"), ("All files", "*.*")],
            initialdir=os.path.dirname(current) or None,
            initialfile=os.path.basename(current) or f"output.{fmt}")
        if path:
            self.out_var.set(path)

    def _pause_durations(self):
        out = {}
        for token, var in self.pause_vars.items():
            try:
                out[token] = float(var.get())
            except (tk.TclError, ValueError):
                out[token] = 0.0
        return out

    def _set_progress(self, frac, msg):
        self.progress["value"] = frac * 100
        self.pct_lbl.config(text=f"{int(frac * 100)}%")
        self.status.config(text=msg, foreground=TEXT_MUTED)

    def _selected_text(self):
        try:
            return self.text.get("sel.first", "sel.last").strip()
        except tk.TclError:
            return ""

    # --- preview -------------------------------------------------------
    def _preview(self):
        if self._busy:
            return
        # Playing a file keeps a handle on it, so stop before overwriting.
        self._stop()
        sample = self._selected_text() or preview_sample_for(self._voice_id())
        self.preview_btn.config(state="disabled")
        self._set_progress(0, "Preparing preview...")
        # Read every Tk variable here — a worker thread must not touch them.
        args = (sample, self._voice_id(), self.speed.get(), self.volume.get(),
                self.pitch.get(), self._pause_durations(),
                self._render_options())
        threading.Thread(target=self._preview_worker, args=args,
                         daemon=True).start()

    def _preview_worker(self, sample, voice, speed, volume, pitch, pauses,
                        options):
        out = self._preview_tmp
        # Polish filters are about the finished file, not a quick audition.
        options = dict(options, normalize=False, trim_silence=False, fade=0.0)
        try:
            generate_wav(sample, voice, speed, volume, pitch, pauses, out,
                         progress=lambda f, m: self._ui(self._set_progress, f, m),
                         **options)
            self._ui(self._preview_done, out)
        except Exception as e:
            self._ui(self._on_error, e)

    def _preview_done(self, out):
        self.preview_btn.config(state="normal")
        self._set_progress(0, "Ready.")
        play_audio(out)

    # --- generate ------------------------------------------------------
    def _validate_output(self, out):
        """Check the destination before spending time synthesizing."""
        folder = os.path.dirname(out) or "."
        if not os.path.isdir(folder):
            messagebox.showerror(
                "Cannot save there",
                f"This folder does not exist:\n\n{folder}\n\n"
                "Use Browse... to pick another one.")
            return False
        if not _is_writable(folder):
            messagebox.showerror(
                "Cannot save there",
                f"You do not have permission to write to:\n\n{folder}\n\n"
                "Use Browse... to pick a folder you own, such as Documents.")
            return False
        if os.path.exists(out):
            if not messagebox.askyesno(
                    "Overwrite?",
                    f"This file already exists:\n\n{out}\n\nReplace it?"):
                return False
        return True

    def _on_generate(self):
        if self._busy:  # the button is showing Cancel
            self._cancel.set()
            self.gen_btn.config(state="disabled")
            self.status.config(text="Cancelling...", foreground=WARN)
            return

        out = self.out_var.get().strip()
        fmt = self.fmt_var.get()
        if not out:
            messagebox.showerror("Error", "Please choose an output file.")
            return
        out = swap_extension(out, fmt)
        self.out_var.set(out)

        if not self.text.get("1.0", "end").strip():
            messagebox.showerror("Error", "Please enter some text to speak.")
            return
        if not self._validate_output(out):
            return

        # Playback holds the previous file open, which would block the write.
        self._stop()
        self._cancel.clear()
        self._busy = True
        self.gen_btn.config(text="Cancel", style="Cancel.TButton")
        self.play_btn.config(state="disabled")
        self.folder_btn.config(state="disabled")
        self.preview_btn.config(state="disabled")
        self._set_progress(0, "Starting...")

        args = (self.text.get("1.0", "end").strip(), self._voice_id(),
                self.speed.get(), self.volume.get(), self.pitch.get(),
                self._pause_durations(), out, fmt, bool(self.srt_var.get()),
                self._render_options(), bool(self.offline_var.get()))
        threading.Thread(target=self._gen_worker, args=args, daemon=True).start()

    def _render_options(self):
        """Every extra render setting, read on the Tk thread."""
        return {
            "secondary_voice": self._secondary_voice(),
            "numbers": bool(self.numbers_var.get()),
            "normalize": bool(self.normalize_var.get()),
            "trim_silence": bool(self.trim_var.get()),
            "fade": self._fade_seconds(),
        }

    def _fade_seconds(self):
        try:
            return float(self.fade_var.get())
        except (tk.TclError, ValueError):
            return 0.0

    def _gen_worker(self, text, voice, speed, volume, pitch, pauses, out,
                    fmt, subtitles, options, offline):
        report = lambda f, m: self._ui(self._set_progress, f, m)  # noqa: E731
        try:
            if offline:
                result = generate_offline(
                    text, out, pause_durations=pauses,
                    voice_id=offline_voice_for(text), rate_pct=speed,
                    volume_pct=volume, fmt=fmt, progress=report)
            else:
                result = generate_wav(
                    text, voice, speed, volume, pitch, pauses, out,
                    progress=report, cancel=self._cancel, fmt=fmt,
                    subtitles=subtitles, **options)
            self._ui(self._gen_done, result)
        except Cancelled:
            self._ui(self._gen_cancelled)
        except Exception as e:
            self._ui(self._on_error, e)

    def _idle(self):
        self._busy = False
        self.gen_btn.config(text="Generate", style="Accent.TButton",
                            state="normal")
        self.preview_btn.config(state="normal")

    def _gen_done(self, result):
        self.last_saved = result["audio"]
        self._remember(result["audio"])
        self._idle()
        self.play_btn.config(
            state="normal" if playback_available() else "disabled")
        self.folder_btn.config(state="normal")
        note = "  (+ .srt)" if result.get("subtitles") else ""
        self._set_progress(1.0, f"Saved: {result['audio']}{note}")
        self.status.config(foreground=OK)

    def _gen_cancelled(self):
        self._idle()
        self._set_progress(0, "Cancelled.")
        self.status.config(foreground=WARN)

    def _on_error(self, err):
        self._idle()
        self._set_progress(0, "Error.")
        self.status.config(foreground=ERR)
        messagebox.showerror(
            "Error",
            f"{err}\n\nIf this looks like a network problem, check your "
            f"internet connection (voices are generated online).")

    # --- playback ------------------------------------------------------
    def _play(self):
        play_audio(self.last_saved)

    def _stop(self):
        stop_audio()

    def _open_folder(self):
        if self.last_saved:
            _open_externally(os.path.dirname(self.last_saved))


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
