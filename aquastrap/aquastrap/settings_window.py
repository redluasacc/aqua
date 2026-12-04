"""Aquastrap settings shell: native Tk, existing application services unchanged.

Place this file under the filename of your original settings module if different.
Keep aquastrap_style.py alongside it. Public entry points remain SettingsView and
SoberManagerApp. The existing launch.LauncherView is intentionally reused.
"""

from __future__ import annotations

import json
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

from app_config import AppSettings
from catalog import FLAG_BY_NAME, FLAG_DEFINITIONS, SETTING_DEFINITIONS
from config_store import ConfigStore
from discord_rpc import DiscordPresence
from launch import LauncherView
from models import SoberConfig
from presets import PRESETS, preset_values
from sober_fonts import FontOverlayError, apply_font, current_font
from theme import APP_VERSION
from aquastrap_style import (
    INK,
    SIDEBAR,
    SURFACE,
    RAISED,
    HOVER,
    LINE,
    TEXT,
    MUTED,
    FAINT,
    ACCENT,
    ACCENT_HI,
    ACCENT_INK,
    TEAL,
    DANGER,
    DANGER_BG,
    Fonts,
    Motion,
    Button,
    Toggle,
    NavItem,
    ScrollPage,
    Toast,
    mix,
    rounded,
    glyph,
)

APP_NAME = "Aquastrap"
CANCEL = object()
PAGE_INFO = {
    "home": ("Make it yours.", "A quieter control room for Roblox on Linux."),
    "settings": ("Settings", "The essentials. Nothing in your way."),
    "flags": ("FastFlags", "Precise control, one flag at a time."),
    "appearance": ("Appearance", "A familiar game. A little more you."),
    "presets": ("Find your balance.", "Thoughtful starting points for your hardware."),
    "integrations": ("Integrations", "Your game, connected to the rest of your world."),
    "discord": ("Discord", "Let your friends know what you’re working on."),
    "about": ("Built around you.", "Local configuration. No unnecessary ceremony."),
}
NAV = (
    ("home", "home", "Overview"),
    ("settings", "settings", "Settings"),
    ("flags", "flags", "FastFlags"),
    ("appearance", "appearance", "Appearance"),
    ("presets", "presets", "Presets"),
    ("integrations", "integrations", "Integrations"),
    ("discord", "discord", "Discord"),
    ("about", "about", "About"),
)
GENERAL_SETTINGS = ("close_on_leave", "use_libsecret")
GRAPHICS_SETTINGS = ("use_opengl", "enable_gamemode")
APPEARANCE_SETTINGS = (
    "enable_hidpi",
    "enable_mobile_home_screen",
    "use_console_experience",
)
INTEGRATION_SETTINGS = (
    "discord_rpc_enabled",
    "discord_rpc_show_join_button",
    "server_location_indicator_enabled",
    "allow_gamepad_permission",
)


def label(parent, text, font, fg=TEXT, **kwargs):
    return tk.Label(
        parent,
        text=text,
        bg=parent.cget("bg"),
        fg=fg,
        font=font,
        anchor="w",
        bd=0,
        **kwargs,
    )


def entry(parent, variable=None, width=24, mono=False, fonts=None):
    return tk.Entry(
        parent,
        textvariable=variable,
        width=width,
        bg=RAISED,
        fg=TEXT,
        insertbackground=ACCENT_HI,
        selectbackground=ACCENT,
        selectforeground=ACCENT_INK,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=LINE,
        highlightcolor=ACCENT,
        font=fonts.mono if mono else fonts.body,
    )


class SettingRow(tk.Frame):
    """Flat editorial settings row. No nested card chrome."""

    def __init__(self, master, title, subtitle, variable, view, command=None):
        super().__init__(master, bg=SURFACE)
        self.grid_columnconfigure(0, weight=1)
        copy = tk.Frame(self, bg=SURFACE)
        copy.grid(row=0, column=0, sticky="ew", pady=15, padx=(0, 18))
        self.title = label(copy, title, view.fonts.strong)
        self.title.pack(fill="x")
        self.subtitle = label(
            copy, subtitle, view.fonts.small, MUTED, justify="left", wraplength=520
        )
        self.subtitle.pack(fill="x", pady=(4, 0))
        Toggle(
            self, variable, command=command, reduced=view.reduced_motion, label=title
        ).grid(row=0, column=1, sticky="e")
        tk.Frame(self, bg=LINE, height=1).grid(
            row=1, column=0, columnspan=2, sticky="ew"
        )
        copy.bind("<Configure>", lambda e: self._wrap(e.width))

    def _wrap(self, width):
        self.title.configure(wraplength=max(120, width))
        self.subtitle.configure(wraplength=max(120, width))


class SettingsView(tk.Frame):
    def __init__(self, master, store: ConfigStore, app):
        super().__init__(master, bg=INK)
        self.store, self.app = store, app
        self.app_settings = app.app_settings
        self.fonts = getattr(app, "ui_fonts", None) or Fonts.create(
            self.winfo_toplevel()
        )
        self.reduced_motion = getattr(app, "reduced_motion", False)
        self.motion = Motion(self, self.reduced_motion)
        self.config_model = SoberConfig()
        self.setting_vars = {}
        self.status_var = tk.StringVar(self, value="Ready")
        self.client_var = tk.StringVar(self, value=store.client)
        self.search_var = tk.StringVar(self)
        self.pages = {}
        self.nav_items = {}
        self.active_page = ""
        self.dirty = False
        self._loading = False
        self._poll_job = None
        self._reveal_job = None
        self._compact = None
        self._toast_widget = None
        self._flag_names = {}
        self._setting_traces = []
        self._build_shell()
        self._create_pages()
        self.bind("<Destroy>", self._cleanup, add="+")
        self._shortcuts = []
        top = self.winfo_toplevel()
        for sequence, callback in (
            ("<Control-s>", self._shortcut_save),
            ("<Control-f>", self._shortcut_find),
        ):
            self._shortcuts.append((sequence, top.bind(sequence, callback, add="+")))
        self._load(True)
        self._show_page("home", animate=False)

    # -- shell -----------------------------------------------------------
    def _build_shell(self):
        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.sidebar = tk.Frame(self, bg=SIDEBAR, width=210)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_columnconfigure(0, weight=1)
        self.sidebar.grid_rowconfigure(3, weight=1)
        tk.Frame(self, bg=LINE, width=1).grid(row=0, column=1, sticky="ns")
        self.content = tk.Frame(self, bg=SURFACE)
        self.content.grid(row=0, column=2, sticky="nsew")
        self._build_sidebar()
        self._build_content()
        self.bind("<Configure>", self._resize, add="+")

    def _build_sidebar(self):
        self.brand = tk.Canvas(
            self.sidebar, height=96, bg=SIDEBAR, highlightthickness=0, bd=0
        )
        self.brand.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 0))
        self.brand.bind("<Configure>", lambda e: self._draw_brand())
        self.nav_caption = label(
            self.sidebar, "YOUR WORKSPACE", self.fonts.micro, FAINT
        )
        self.nav_caption.grid(row=1, column=0, sticky="w", padx=24, pady=(3, 10))
        navigation = tk.Frame(self.sidebar, bg=SIDEBAR)
        navigation.grid(row=2, column=0, sticky="ew", padx=10)
        self.nav_separators = []
        for i, (key, icon, title) in enumerate(NAV):
            if i in (2, 5, 7):
                separator = tk.Frame(navigation, bg=LINE, height=1)
                separator.pack(fill="x", padx=12, pady=10)
                self.nav_separators.append(separator)
            item = NavItem(
                navigation,
                icon,
                title,
                lambda name=key: self._show_page(name),
                self.fonts,
                self.reduced_motion,
            )
            item.pack(fill="x", pady=1)
            self.nav_items[key] = item
        self.side_footer = tk.Frame(self.sidebar, bg=SIDEBAR)
        self.side_footer.grid(row=4, column=0, sticky="ew", padx=16, pady=(8, 18))
        self.version_label = label(
            self.side_footer, f"v{APP_VERSION}  /  LINUX", self.fonts.micro, FAINT
        )
        self.version_label.pack(anchor="w", pady=(0, 10))
        self.launcher_button = self._button(
            self.side_footer, "Open launcher  ↗", self._open_launcher, accent=True
        )
        self.launcher_button.pack(fill="x")

    def _draw_brand(self):
        c = self.brand
        c.delete("all")
        w = c.winfo_width()
        compact = bool(self._compact)
        x = w / 2 if compact else 23
        rounded(c, x - 17, 20, x + 17, 54, 11, fill=ACCENT, outline="")
        # A custom cut-water mark rather than another stock app glyph.
        c.create_line(
            x - 9,
            43,
            x - 2,
            29,
            x + 4,
            43,
            fill=ACCENT_INK,
            width=2.3,
            joinstyle="round",
        )
        c.create_line(
            x - 5, 39, x + 10, 39, fill=ACCENT_INK, width=2.3, capstyle="round"
        )
        if not compact:
            c.create_text(
                50, 33, text=APP_NAME, anchor="w", fill=TEXT, font=self.fonts.section
            )
            c.create_text(
                51,
                53,
                text="A LITTLE MORE YOURS",
                anchor="w",
                fill=FAINT,
                font=self.fonts.micro,
            )

    def _build_content(self):
        self.header = tk.Frame(self.content, bg=SURFACE)
        self.header.pack(fill="x", padx=32, pady=(25, 16))
        top = tk.Frame(self.header, bg=SURFACE)
        top.pack(fill="x", pady=(0, 17))
        label(top, "CONTROL ROOM  /  SOBER", self.fonts.micro, TEAL).pack(side="left")
        self.client_menu = tk.OptionMenu(
            top, self.client_var, "Sober", "Mocktail", command=self._switch_client
        )
        self.client_menu.configure(
            bg=RAISED,
            fg=TEXT,
            activebackground=HOVER,
            activeforeground=TEXT,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=LINE,
            highlightcolor=ACCENT,
            font=self.fonts.small,
            padx=10,
            pady=6,
            takefocus=1,
        )
        self.client_menu["menu"].configure(
            bg=RAISED,
            fg=TEXT,
            activebackground=ACCENT,
            activeforeground=ACCENT_INK,
            font=self.fonts.body,
            bd=0,
        )
        self.client_menu.pack(side="right")
        self.page_title = label(self.header, "", self.fonts.display)
        self.page_title.pack(fill="x")
        self.page_subtitle = label(
            self.header, "", self.fonts.small, MUTED, justify="left"
        )
        self.page_subtitle.pack(fill="x", pady=(7, 0))
        self.page_host = tk.Frame(self.content, bg=SURFACE)
        self.page_host.pack(fill="both", expand=True, padx=32, pady=(4, 22))
        self.page_host.bind("<Configure>", self._host_resize)

    def _resize(self, event):
        if event.widget is not self:
            return
        compact = event.width < 880
        short = event.height < 720
        self.brand.configure(height=68 if short else 96)
        for item in self.nav_items.values():
            item.configure(height=38 if short else 46)
        for separator in self.nav_separators:
            separator.pack_configure(pady=4 if short else 10)
        if compact != self._compact:
            self._compact = compact
            self.sidebar.configure(width=72 if compact else 210)
            self.nav_caption.configure(text="—" if compact else "YOUR WORKSPACE")
            self.nav_caption.grid_configure(padx=27 if compact else 24)
            for item in self.nav_items.values():
                item.compact = compact
                item.draw()
            self.version_label.configure(
                text="" if compact else f"v{APP_VERSION}  /  LINUX"
            )
            self.launcher_button.text = "↗" if compact else "Open launcher  ↗"
            self.launcher_button._width = 40 if compact else 172
            self.launcher_button.configure(width=self.launcher_button._width)
            self.launcher_button.draw()
            self.side_footer.grid_configure(padx=12 if compact else 16)
            self._draw_brand()
        gutter = 18 if compact else 32
        self.header.pack_configure(padx=gutter)
        self.page_host.pack_configure(padx=gutter)
        if hasattr(self, "hero"):
            self._draw_hero()

    def _host_resize(self, event):
        self.page_subtitle.configure(wraplength=max(200, event.width))
        if self._toast_widget is not None and self._toast_widget.winfo_exists():
            self._toast_widget.copy.configure(
                wraplength=max(180, min(410, event.width - 70))
            )

    def _cleanup(self, event):
        if event.widget is not self:
            return
        for job in (self._poll_job, self._reveal_job):
            if job:
                try:
                    self.after_cancel(job)
                except tk.TclError:
                    pass
        for var, token in self._setting_traces:
            var.trace_remove("write", token)
        for sequence, token in self._shortcuts:
            try:
                self.winfo_toplevel().unbind(sequence, token)
            except tk.TclError:
                pass

    def _shortcut_save(self, event):
        if self.winfo_ismapped():
            self._save()
            return "break"

    def _shortcut_find(self, event):
        if self.winfo_ismapped():
            self._show_page("flags")
            self.search_entry.focus_set()
            self.search_entry.selection_range(0, "end")
            return "break"

    # -- page framework --------------------------------------------------
    def _create_pages(self):
        self.pages = {
            "home": self._home_page(),
            "settings": self._settings_page(),
            "flags": self._flags_page(),
            "appearance": self._appearance_page(),
            "presets": self._presets_page(),
            "integrations": self._integrations_page(),
            "discord": self._discord_page(),
            "about": self._about_page(),
        }

    def _page_frame(self):
        return ScrollPage(self.page_host)

    def show_page(self, key):
        self._show_page(key, animate=False)

    def _show_page(self, key, animate=True):
        if key not in self.pages:
            return
        self.motion.cancel("page")
        if self._reveal_job:
            self.after_cancel(self._reveal_job)
            self._reveal_job = None
        for page in self.pages.values():
            page.place_forget()
        page = self.pages[key]
        page.place(x=0, y=0, relwidth=1, relheight=1)
        self.active_page = key
        title, subtitle = PAGE_INFO[key]
        self.page_title.configure(text=title)
        self.page_subtitle.configure(text=subtitle)
        self.app.set_presence_activity(f"Viewing {key.title()}")
        for name, item in self.nav_items.items():
            item.set_active(name == key)
        if animate and not self.reduced_motion:
            self.motion.values["page"] = 0
            self.motion.velocities["page"] = 0
            self.motion.to(
                "page", 1, lambda t: page.place_configure(x=round(12 * (1 - t)))
            )
            self._stagger(page)

    def _stagger(self, page):
        """Brief ordered emphasis, not opacity faking or hidden form fields."""
        body = page.body if isinstance(page, ScrollPage) else page
        sections = [w for w in body.winfo_children() if hasattr(w, "reveal_bar")]

        def reveal(index=0):
            self._reveal_job = None
            if index >= len(sections) or not page.winfo_ismapped():
                return
            widget = sections[index]
            widget.reveal_bar.configure(bg=TEAL)
            # Each section's accent settles back through an owned spring.
            motion = getattr(widget, "motion", None)
            if motion is None:
                motion = widget.motion = Motion(widget, self.reduced_motion)
            motion.values["reveal"] = 0
            motion.velocities["reveal"] = 0

            def settle(t, w=widget):
                w.reveal_bar.configure(bg=mix(TEAL, LINE, t))
                w.pack_configure(padx=(max(0, round(8 * (1 - t))), 0))

            motion.to("reveal", 1, settle)
            self._reveal_job = self.after(65, lambda: reveal(index + 1))

        reveal()

    def _section(self, parent, title, subtitle="", eyebrow=""):
        section = tk.Frame(parent, bg=SURFACE)
        section.pack(fill="x", pady=(0, 25))
        if eyebrow:
            label(section, eyebrow, self.fonts.micro, TEAL).pack(
                anchor="w", pady=(0, 8)
            )
        title_label = label(section, title, self.fonts.section)
        title_label.pack(fill="x")
        if subtitle:
            sub = label(
                section,
                subtitle,
                self.fonts.small,
                MUTED,
                justify="left",
                wraplength=650,
            )
            sub.pack(fill="x", pady=(5, 0))
            sub.bind(
                "<Configure>", lambda e: sub.configure(wraplength=max(140, e.width))
            )
        section.reveal_bar = tk.Frame(section, bg=LINE, height=1)
        section.reveal_bar.pack(fill="x", pady=(14, 0))
        return section

    def _setting_row(self, parent, key):
        title, subtitle = SETTING_DEFINITIONS[key]
        if key not in self.setting_vars:
            var = tk.BooleanVar(self, value=False)
            self.setting_vars[key] = var
            token = var.trace_add("write", self._mark_dirty)
            self._setting_traces.append((var, token))
        SettingRow(parent, title, subtitle, self.setting_vars[key], self).pack(fill="x")

    def _action_bar(self, page):
        parent = page.footer if isinstance(page, ScrollPage) else page
        bar = tk.Frame(parent, bg=SURFACE)
        bar.pack(side="bottom", fill="x", pady=(10, 0))
        tk.Frame(bar, bg=LINE, height=1).pack(fill="x", pady=(0, 10))
        actions = tk.Frame(bar, bg=SURFACE)
        actions.pack(fill="x")
        self._button(actions, "Save changes", self._save, accent=True).pack(
            side="right"
        )
        self._button(actions, "Reload", lambda: self._load(False)).pack(
            side="right", padx=(0, 8)
        )
        # Compact status stays beneath controls, never crowds the form header.
        label(
            bar,
            "",
            self.fonts.micro,
            FAINT,
            textvariable=self.status_var,
            wraplength=500,
            justify="left",
        ).pack(fill="x", pady=(6, 0))

    def _button(self, parent, text, command, accent=False, danger=False, soft=False):
        return Button(
            parent,
            text,
            command,
            self.fonts,
            "danger" if danger else "accent" if accent else "ghost",
            self.reduced_motion,
        )

    def _toast(self, message, tone="info"):
        if self._toast_widget is not None:
            try:
                self._toast_widget.destroy()
            except tk.TclError:
                pass
        self._toast_widget = Toast(
            self.content, message, self.fonts, tone == "error", self.reduced_motion
        )
        self._toast_widget.copy.configure(
            wraplength=max(180, min(410, self.content.winfo_width() - 80))
        )

    def _mark_dirty(self, *_):
        if not self._loading:
            self.dirty = True
            self.status_var.set("Unsaved changes · Ctrl+S to save")

    def _confirm_discard(self):
        return not self.dirty or messagebox.askyesno(
            "Unsaved changes",
            "Discard your unsaved configuration changes?",
            parent=self.winfo_toplevel(),
            default="no",
        )

    def _open_launcher(self):
        if self._confirm_discard():
            self.app.show_launcher()

    # -- overview --------------------------------------------------------
    def _home_page(self):
        page = self._page_frame()
        self.hero = tk.Canvas(
            page.body, bg=SURFACE, height=230, highlightthickness=0, bd=0
        )
        self.hero.pack(fill="x", pady=(0, 24))
        self.hero.bind("<Configure>", lambda e: self._draw_hero())
        actions = tk.Frame(page.body, bg=SURFACE)
        actions.pack(fill="x", pady=(0, 30))
        self._button(
            actions,
            "Tune your setup  ↗",
            lambda: self._show_page("settings"),
            accent=True,
        ).pack(side="left")
        self._button(actions, "Open launcher", self._open_launcher).pack(
            side="left", padx=(10, 0)
        )
        section = self._section(
            page.body, "A good place to start.", eyebrow="THE SHORTLIST"
        )
        for n, title, subtitle, key in (
            (
                "01",
                "Fine-tune the details",
                "Edit FastFlags without opening a JSON file.",
                "flags",
            ),
            (
                "02",
                "Choose your pace",
                "Apply a hardware profile, then make it your own.",
                "presets",
            ),
            (
                "03",
                "Stay connected",
                "Presence, controller access, and session behaviour.",
                "integrations",
            ),
        ):
            self._link_row(section, n, title, subtitle, key)
        return page

    def _draw_hero(self):
        c = self.hero
        w = max(c.winfo_width(), 300)
        h = 230
        c.delete("all")
        # Procedural, clipped tinted field: no downloaded assets or opaque glass claims.
        for y in range(h):
            c.create_line(0, y, w, y, fill=mix("#34473B", "#263D36", y / h))
        # Subtle fine-line topography and a little intentional asymmetry.
        cx, cy = w * 0.96, 35
        for i in range(10):
            r = 65 + i * 22
            c.create_oval(
                cx - r,
                cy - r,
                cx + r,
                cy + r,
                outline=mix("#3E5948", TEAL, 0.08),
                width=1,
            )
        for yy in range(8, h, 13):
            for xx in range(8, w, 17):
                if ((xx * 7 + yy * 11) // 13) % 5 == 0:
                    c.create_line(xx, yy, xx + 1, yy, fill="#425346")
        c.create_text(
            24,
            28,
            text="LESS FRICTION. MORE PLAY.",
            anchor="nw",
            fill=ACCENT_HI,
            font=self.fonts.micro,
        )
        compact = w < 620
        c.create_text(
            22,
            65,
            text="Your setup.\nYour own rhythm.",
            anchor="nw",
            fill=TEXT,
            font=self.fonts.display if compact else self.fonts.hero,
            width=w - 40,
        )
        c.create_text(
            24,
            197,
            text="NATIVE TO LINUX  /  CONFIGURED BY YOU",
            anchor="nw",
            fill="#D0DDCC",
            font=self.fonts.micro,
        )

    def _link_row(self, parent, number, title, subtitle, key):
        row = tk.Frame(parent, bg=SURFACE, pady=15)
        row.pack(fill="x")
        label(row, number, self.fonts.mono, TEAL).pack(
            side="left", anchor="n", padx=(0, 18), pady=3
        )
        self._button(row, "Open ↗", lambda: self._show_page(key)).pack(
            side="right", padx=(12, 0)
        )
        text = tk.Frame(row, bg=SURFACE)
        text.pack(side="left", fill="x", expand=True)
        label(text, title, self.fonts.strong).pack(fill="x")
        sub = label(
            text, subtitle, self.fonts.small, MUTED, wraplength=420, justify="left"
        )
        sub.pack(fill="x", pady=(4, 0))
        text.bind("<Configure>", lambda e: sub.configure(wraplength=max(100, e.width)))
        tk.Frame(parent, bg=LINE, height=1).pack(fill="x")

    # -- configuration pages --------------------------------------------
    def _settings_page(self):
        page = self._page_frame()
        for title, subtitle, keys, number in (
            (
                "Everyday behaviour",
                "How Sober stores its session and closes.",
                GENERAL_SETTINGS,
                "01 / GENERAL",
            ),
            (
                "Under the surface",
                "Rendering backend and Linux system optimisations.",
                GRAPHICS_SETTINGS,
                "02 / GRAPHICS",
            ),
        ):
            section = self._section(page.body, title, subtitle, number)
            for key in keys:
                self._setting_row(section, key)
        self._action_bar(page)
        return page

    def _appearance_page(self):
        page = self._page_frame()
        section = self._section(
            page.body,
            "A different type of game.",
            "Replace Roblox’s in-game font using Sober’s asset overlay.",
            "01 / TYPOGRAPHY",
        )
        sample = tk.Frame(section, bg=RAISED, padx=22, pady=20)
        sample.pack(fill="x", pady=(18, 12))
        label(sample, "Aa / 0123456789", self.fonts.display, ACCENT_HI).pack(anchor="w")
        label(sample, "YOUR NEXT POINT OF VIEW", self.fonts.micro, TEAL).pack(
            anchor="w", pady=(8, 0)
        )
        copy = label(
            section,
            "Choose a .ttf, .otf, or .ttc file. Restart Sober after applying it. "
            "The Roblox APK and your system fonts are never modified.",
            self.fonts.small,
            MUTED,
            wraplength=640,
            justify="left",
        )
        copy.pack(fill="x", pady=(0, 12))
        copy.bind("<Configure>", lambda e: copy.configure(wraplength=max(140, e.width)))
        applied = current_font()
        self._font_status_var = tk.StringVar(
            self,
            value=f"Current: {applied}" if applied else "Using the default game font.",
        )
        label(
            section,
            "",
            self.fonts.mono,
            FAINT,
            textvariable=self._font_status_var,
            wraplength=500,
        ).pack(fill="x", pady=(0, 8))
        self._button(section, "Choose font  ↗", self._add_font, accent=True).pack(
            anchor="w"
        )
        display = self._section(
            page.body, "The way you see it.", eyebrow="02 / DISPLAY"
        )
        for key in APPEARANCE_SETTINGS:
            self._setting_row(display, key)
        self._action_bar(page)
        return page

    def _integrations_page(self):
        page = self._page_frame()
        for title, subtitle, keys, eyebrow in (
            (
                "In good company.",
                "Sober’s in-game Discord presence. Separate from Aquastrap’s app presence.",
                INTEGRATION_SETTINGS[:2],
                "01 / DISCORD",
            ),
            (
                "The little extras.",
                "Location information and controller access.",
                INTEGRATION_SETTINGS[2:],
                "02 / GAME ACTIVITY",
            ),
        ):
            section = self._section(page.body, title, subtitle, eyebrow)
            for key in keys:
                self._setting_row(section, key)
        self._action_bar(page)
        return page

    # -- app presence ----------------------------------------------------
    def _discord_page(self):
        page = self._page_frame()
        section = self._section(
            page.body,
            "Your control room, on Discord.",
            "Show what you’re doing in Aquastrap. This does not change Sober’s in-game presence.",
            "APP PRESENCE",
        )
        status = tk.Frame(section, bg=RAISED, padx=18, pady=16)
        status.pack(fill="x", pady=(18, 10))
        self._presence_dot = label(status, "●", self.fonts.body, FAINT)
        self._presence_dot.pack(side="left", anchor="n")
        self._presence_status = label(
            status, "", self.fonts.small, MUTED, wraplength=550, justify="left"
        )
        self._presence_status.pack(side="left", fill="x", expand=True, padx=(10, 0))
        status.bind(
            "<Configure>",
            lambda e: self._presence_status.configure(
                wraplength=max(100, e.width - 70)
            ),
        )
        self.presence_enabled_var = tk.BooleanVar(
            self, value=self.app_settings.discord_enabled
        )
        SettingRow(
            section,
            "Show Aquastrap in Discord",
            "Requires the Discord desktop app. Changes apply immediately.",
            self.presence_enabled_var,
            self,
            self._toggle_presence,
        ).pack(fill="x")
        self._refresh_presence_status()
        self._poll_job = self.after(1500, self._poll_presence)
        return page

    def _refresh_presence_status(self):
        settings = self.app.app_settings
        presence = self.app.presence
        if not settings.discord_enabled:
            text, tone = "Presence is off.", FAINT
        elif not settings.discord_app_id:
            text, tone = "Presence is not configured.", MUTED
        elif presence is None:
            text, tone = "Starting presence…", MUTED
        elif presence.connected:
            text, tone = "Connected · showing Aquastrap in Discord.", ACCENT
        elif presence.last_error:
            text, tone = f"Discord: {presence.last_error}", DANGER
        else:
            text, tone = "Waiting for the Discord desktop app…", MUTED
        self._presence_status.configure(text=text, fg=tone)
        self._presence_dot.configure(fg=tone)

    def _poll_presence(self):
        self._poll_job = None
        if self.winfo_exists():
            self._refresh_presence_status()
            self._poll_job = self.after(1500, self._poll_presence)

    def _toggle_presence(self):
        previous = self.app_settings.discord_enabled
        self.app_settings.discord_enabled = bool(self.presence_enabled_var.get())
        try:
            self.app_settings.save()
        except OSError as error:
            self.app_settings.discord_enabled = previous
            self.presence_enabled_var.set(previous)
            self._toast(f"Could not save Discord settings: {error}", "error")
            return
        self.app.sync_presence()
        self._refresh_presence_status()

    # -- presets ---------------------------------------------------------
    def _presets_page(self):
        page = self._page_frame()
        note = label(
            page.body,
            "A preset replaces the current FastFlag section. Review the result, then save when you’re ready.",
            self.fonts.small,
            MUTED,
            wraplength=620,
            justify="left",
        )
        note.pack(fill="x", pady=(0, 26))
        note.bind("<Configure>", lambda e: note.configure(wraplength=max(140, e.width)))
        for i, (name, values) in enumerate(PRESETS.items(), 1):
            section = self._section(page.body, name, eyebrow=f"PROFILE / {i:02d}")
            row = tk.Frame(section, bg=SURFACE, pady=14)
            row.pack(fill="x")
            self._button(
                row,
                "Use profile  ↗",
                lambda preset=name: self._apply_preset(preset),
                accent=i == 2,
            ).pack(side="right")
            label(
                row, f"{len(values):02d} recommended FastFlags", self.fonts.mono, MUTED
            ).pack(side="left", pady=12)
        return page

    # -- FastFlag workspace ---------------------------------------------
    def _flags_page(self):
        page = tk.Frame(self.page_host, bg=SURFACE)
        self._action_bar(page)
        tools = tk.Frame(page, bg=SURFACE)
        tools.pack(fill="x", pady=(0, 10))
        self._button(tools, "Paste JSON", self._paste_json, accent=True).pack(
            side="left"
        )
        self._button(tools, "Add flag", self._add_flag).pack(side="left", padx=8)
        self._button(tools, "Manual", self._manual_flag).pack(side="left")
        search = tk.Frame(page, bg=SURFACE)
        search.pack(fill="x", pady=(0, 12))
        label(search, "FIND", self.fonts.micro, TEAL).pack(side="left", padx=(0, 12))
        self.search_entry = entry(search, self.search_var, fonts=self.fonts)
        self.search_entry.pack(side="left", fill="x", expand=True, ipady=10)
        self.flag_count = label(search, "0 FLAGS", self.fonts.micro, FAINT)
        self.flag_count.pack(side="right", padx=(12, 0))
        editbar = tk.Frame(page, bg=SURFACE)
        editbar.pack(fill="x", pady=(0, 10))
        self._button(editbar, "Edit", self._edit_selected).pack(side="left")
        self._button(editbar, "Delete", self._delete_flag, danger=True).pack(
            side="left", padx=8
        )
        self._button(editbar, "Delete all", self._delete_all, danger=True).pack(
            side="right"
        )
        table = tk.Frame(page, bg=LINE, padx=1, pady=1)
        table.pack(fill="both", expand=True)
        style = ttk.Style(self)
        # Scoped styles; do not change the global ttk theme or launcher widgets.
        style.configure(
            "Aqua.Treeview",
            background=SURFACE,
            fieldbackground=SURFACE,
            foreground=TEXT,
            rowheight=43,
            font=self.fonts.mono,
            borderwidth=0,
            relief="flat",
        )
        style.map(
            "Aqua.Treeview",
            background=[("selected", "#40573F")],
            foreground=[("selected", TEXT)],
        )
        style.configure(
            "Aqua.Treeview.Heading",
            background=RAISED,
            foreground=TEXT,
            font=self.fonts.small,
            relief="flat",
            padding=(10, 10),
        )
        style.map("Aqua.Treeview.Heading", background=[("active", HOVER)])
        self.flag_tree = ttk.Treeview(
            table,
            columns=("name", "category", "value", "description"),
            show="headings",
            selectmode="browse",
            style="Aqua.Treeview",
            height=7,
        )
        for name, title, width in (
            ("name", "Flag", 310),
            ("category", "Category", 130),
            ("value", "Value", 140),
            ("description", "Description", 370),
        ):
            self.flag_tree.heading(name, text=title, anchor="w")
            self.flag_tree.column(
                name,
                width=width,
                minwidth=90,
                stretch=name == "description",
                anchor="w",
            )
        yscroll = tk.Scrollbar(
            table,
            orient="vertical",
            command=self.flag_tree.yview,
            width=10,
            bg=RAISED,
            troughcolor=SURFACE,
            bd=0,
            highlightthickness=0,
        )
        xscroll = tk.Scrollbar(
            table,
            orient="horizontal",
            command=self.flag_tree.xview,
            width=10,
            bg=RAISED,
            troughcolor=SURFACE,
            bd=0,
            highlightthickness=0,
        )
        self.flag_tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        table.grid_rowconfigure(0, weight=1)
        table.grid_columnconfigure(0, weight=1)
        self.flag_tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        self.empty_flags_label = label(
            table,
            "No flags yet. Add one or paste your JSON.",
            self.fonts.small,
            MUTED,
            wraplength=300,
            justify="center",
        )
        self.flag_tree.bind("<Double-1>", self._tree_edit)
        self.flag_tree.bind("<Return>", lambda e: self._edit_selected())
        self.flag_tree.bind("<Delete>", lambda e: self._delete_flag())
        self.search_var.trace_add("write", lambda *_: self._refresh_flags())
        return page

    def _tree_edit(self, event):
        if self.flag_tree.identify_region(event.x, event.y) in ("cell", "tree"):
            self._edit_selected()

    def _refresh_flags(self):
        if not hasattr(self, "flag_tree"):
            return
        previous = self._selected_name()
        self.flag_tree.delete(*self.flag_tree.get_children())
        self._flag_names = {}
        query = self.search_var.get().lower().strip()
        for name, value in self.config_model.fflags.items():
            definition = FLAG_BY_NAME.get(name)
            category = definition.category if definition else "Manual"
            description = definition.description if definition else "Custom user flag"
            if query and not any(
                query in s.lower() for s in (name, category, description)
            ):
                continue
            display = json.dumps(value, ensure_ascii=False)
            item = self.flag_tree.insert(
                "", "end", values=(name, category, display, description)
            )
            self._flag_names[item] = name
            if name == previous:
                self.flag_tree.selection_set(item)
        count = len(self._flag_names)
        self.flag_count.configure(text=f"{count} FLAG{'S' if count!=1 else ''}")
        if not count:
            text = (
                "No matching flags. Try another search."
                if query
                else "No flags yet. Add one or paste your JSON."
            )
            self.empty_flags_label.configure(text=text)
            self.empty_flags_label.place(relx=0.5, rely=0.5, anchor="center")
        else:
            self.empty_flags_label.place_forget()

    def _selected_name(self):
        if not hasattr(self, "flag_tree"):
            return None
        selection = self.flag_tree.selection()
        return self._flag_names.get(selection[0]) if selection else None

    # -- keyboard-accessible native sheets ------------------------------
    def _sheet(self, title, subtitle="", size=(660, 520)):
        dialog = tk.Toplevel(self)
        dialog.withdraw()
        dialog.title(f"{APP_NAME} · {title}")
        dialog.configure(bg=SURFACE)
        dialog.transient(self.winfo_toplevel())
        dialog.minsize(420, 330)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        width, height = min(size[0], sw - 40), min(size[1], sh - 70)
        parent = self.winfo_toplevel()
        x = max(
            0,
            min(sw - width, parent.winfo_rootx() + (parent.winfo_width() - width) // 2),
        )
        y = max(
            0,
            min(
                sh - height,
                parent.winfo_rooty() + (parent.winfo_height() - height) // 2,
            ),
        )
        dialog.geometry(f"{width}x{height}+{x}+{y}")
        outer = tk.Frame(dialog, bg=SURFACE, padx=24, pady=22)
        outer.pack(fill="both", expand=True)
        label(outer, title, self.fonts.section).pack(fill="x")
        if subtitle:
            sub = label(
                outer, subtitle, self.fonts.small, MUTED, justify="left", wraplength=580
            )
            sub.pack(fill="x", pady=(8, 18))
            sub.bind(
                "<Configure>", lambda e: sub.configure(wraplength=max(120, e.width))
            )
        old_focus = self.focus_get()

        def close():
            dialog.grab_release()
            dialog.destroy()
            if old_focus:
                try:
                    old_focus.focus_set()
                except tk.TclError:
                    pass

        dialog.close = close
        dialog.protocol("WM_DELETE_WINDOW", close)
        dialog.bind("<Escape>", lambda e: close())
        # Deiconify only after geometry is ready; true composited blur is not
        # available in portable Tk, so sheets use opaque high-contrast surfaces.
        dialog.deiconify()
        dialog.grab_set()
        dialog.lift()
        return dialog, outer

    def _show_inline_panel(self, mode):
        titles = {
            "paste": "Paste FastFlags JSON",
            "manual": "Add a manual FastFlag",
            "add": "Add a FastFlag",
        }
        dialog, body = self._sheet(
            titles[mode], "Changes stay in Aquastrap until you save the configuration."
        )
        actions = tk.Frame(body, bg=SURFACE)
        actions.pack(side="bottom", fill="x", pady=(18, 0))
        self._button(actions, "Cancel", dialog.close).pack(side="left")
        if mode == "paste":
            area = tk.Frame(body, bg=SURFACE)
            area.pack(fill="both", expand=True)
            editor = tk.Text(
                area,
                bg=RAISED,
                fg=TEXT,
                insertbackground=ACCENT_HI,
                relief="flat",
                highlightthickness=1,
                highlightbackground=LINE,
                highlightcolor=ACCENT,
                wrap="none",
                font=self.fonts.mono,
                undo=True,
                padx=12,
                pady=12,
            )
            sy = tk.Scrollbar(area, orient="vertical", command=editor.yview)
            sx = tk.Scrollbar(area, orient="horizontal", command=editor.xview)
            editor.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
            area.grid_rowconfigure(0, weight=1)
            area.grid_columnconfigure(0, weight=1)
            editor.grid(row=0, column=0, sticky="nsew")
            sy.grid(row=0, column=1, sticky="ns")
            sx.grid(row=1, column=0, sticky="ew")
            editor.insert(
                "1.0",
                '{\n  "DFIntTextureQualityOverride": 2,\n  "FIntFRMMaxGrassDistance": 200\n}',
            )
            error = label(
                body, "", self.fonts.small, DANGER, wraplength=560, justify="left"
            )
            error.pack(fill="x", pady=(8, 0))
            self._button(
                actions,
                "Import flags",
                lambda: self._import_inline_json(editor, dialog, error),
                accent=True,
            ).pack(side="right")
            editor.focus_set()
        elif mode == "manual":
            label(body, "FLAG NAME", self.fonts.micro, TEAL).pack(
                anchor="w", pady=(10, 7)
            )
            name_entry = entry(body, fonts=self.fonts, mono=True)
            name_entry.pack(fill="x", ipady=11)
            label(body, "JSON VALUE", self.fonts.micro, TEAL).pack(
                anchor="w", pady=(22, 7)
            )
            value_entry = entry(body, fonts=self.fonts, mono=True)
            value_entry.insert(0, "true")
            value_entry.pack(fill="x", ipady=11)
            error = label(
                body, "", self.fonts.small, DANGER, wraplength=560, justify="left"
            )
            error.pack(fill="x", pady=(12, 0))
            submit = lambda: self._import_inline_manual(
                name_entry, value_entry, dialog, error
            )
            self._button(actions, "Add flag", submit, accent=True).pack(side="right")
            dialog.bind(
                "<Return>",
                lambda e: submit() if isinstance(e.widget, tk.Entry) else None,
            )
            name_entry.focus_set()
        else:
            available = [
                item.name
                for item in FLAG_DEFINITIONS
                if item.name not in self.config_model.fflags
            ]
            query = tk.StringVar(dialog)
            search = entry(body, query, fonts=self.fonts)
            search.pack(fill="x", ipady=10, pady=(0, 12))
            listframe = tk.Frame(body, bg=SURFACE)
            listframe.pack(fill="both", expand=True)
            choices = tk.Listbox(
                listframe,
                bg=RAISED,
                fg=TEXT,
                selectbackground=ACCENT,
                selectforeground=ACCENT_INK,
                relief="flat",
                font=self.fonts.mono,
                highlightthickness=1,
                highlightbackground=LINE,
                highlightcolor=ACCENT,
                activestyle="none",
                exportselection=False,
            )
            scroll = tk.Scrollbar(listframe, command=choices.yview)
            choices.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right", fill="y")
            choices.pack(fill="both", expand=True)

            def refresh(*_):
                choices.delete(0, "end")
                for name in available:
                    if query.get().lower() in name.lower():
                        choices.insert("end", name)
                if choices.size():
                    choices.selection_set(0)

            query.trace_add("write", refresh)
            refresh()

            def submit():
                selected = choices.curselection()
                if not selected:
                    return
                name = choices.get(selected[0])
                dialog.close()
                self._create_flag(name)

            self._button(actions, "Add selected", submit, accent=True).pack(
                side="right"
            )
            choices.bind("<Double-1>", lambda e: submit())
            choices.bind("<Return>", lambda e: submit())
            search.focus_set()

    def _import_inline_json(self, editor, dialog, error):
        try:
            data = json.loads(editor.get("1.0", "end-1c"))
            if not isinstance(data, dict):
                raise ValueError("The pasted JSON must be an object.")
            if self.store.client == "Sober" and "fflags" in data:
                flags = data["fflags"]
                if not isinstance(flags, dict):
                    raise ValueError("The fflags property must be a JSON object.")
            else:
                flags = data
            if any(not key.strip() for key in flags):
                raise ValueError("Flag names cannot be empty.")
        except (json.JSONDecodeError, ValueError) as exc:
            error.configure(text=f"Invalid import: {exc}")
            return
        self.config_model.fflags.update(flags)
        self._mark_dirty()
        self._refresh_flags()
        dialog.close()
        self._toast(f"Imported {len(flags)} flags. Save when you’re ready.")

    def _import_inline_manual(self, name_entry, value_entry, dialog, error):
        name = name_entry.get().strip()
        if not name:
            error.configure(text="Enter a FastFlag name.")
            return
        try:
            value = json.loads(value_entry.get().strip())
        except json.JSONDecodeError as exc:
            error.configure(text=f"Invalid JSON value: {exc}")
            return
        if name in self.config_model.fflags and not messagebox.askyesno(
            "Replace flag",
            f"Replace the existing value for {name}?",
            parent=dialog,
            default="no",
        ):
            return
        self.config_model.fflags[name] = value
        self._mark_dirty()
        self._refresh_flags()
        dialog.close()

    def _add_flag(self):
        self._show_inline_panel("add")

    def _manual_flag(self):
        self._show_inline_panel("manual")

    def _paste_json(self):
        self._show_inline_panel("paste")

    def _create_flag(self, name):
        definition = FLAG_BY_NAME[name]
        initial = (
            False
            if definition.value_type == "bool"
            else (
                definition.choices[0]
                if definition.choices
                else definition.minimum if definition.minimum is not None else 0
            )
        )
        value = self._value_dialog(definition, initial)
        if value is not CANCEL:
            self.config_model.fflags[name] = value
            self._mark_dirty()
            self._refresh_flags()

    def _edit_selected(self):
        name = self._selected_name()
        if not name:
            self._toast("Select a flag first.")
            return
        definition = FLAG_BY_NAME.get(name)
        if definition:
            value = self._value_dialog(definition, self.config_model.fflags[name])
        else:
            raw = self._text_dialog(
                "Edit value",
                f"JSON value for {name}",
                json.dumps(self.config_model.fflags[name]),
            )
            if raw is None:
                return
            try:
                value = json.loads(raw)
            except json.JSONDecodeError as error:
                self._toast(f"Invalid JSON: {error}", "error")
                return
        if value is not CANCEL:
            self.config_model.fflags[name] = value
            self._mark_dirty()
            self._refresh_flags()

    def _delete_flag(self):
        name = self._selected_name()
        if not name:
            self._toast("Select a flag first.")
            return
        if messagebox.askyesno(
            "Delete FastFlag",
            f"Remove {name}? Changes are not written until you save.",
            parent=self.winfo_toplevel(),
            default="no",
        ):
            self.config_model.fflags.pop(name, None)
            self._mark_dirty()
            self._refresh_flags()

    def _delete_all(self):
        if not self.config_model.fflags:
            self._toast("There are no FastFlags to delete.")
            return
        if messagebox.askyesno(
            "Delete all FastFlags",
            "Remove every flag from this client? Changes are not written until you save.",
            parent=self.winfo_toplevel(),
            default="no",
        ):
            self.config_model.fflags.clear()
            self._mark_dirty()
            self._refresh_flags()

    def _value_dialog(self, definition, initial):
        if definition.value_type == "bool":
            value = messagebox.askyesnocancel(
                definition.name,
                f"{definition.description}\n\nEnable this flag?",
                default="yes" if initial else "no",
                parent=self.winfo_toplevel(),
            )
            if value is None:
                return CANCEL
        else:
            raw = self._text_dialog(
                definition.name,
                f"{definition.description}\n\nWhole-number value",
                str(initial),
            )
            if raw is None:
                return CANCEL
            try:
                value = int(raw)
            except ValueError:
                self._toast("Enter a whole number.", "error")
                return CANCEL
        valid, error = definition.validate(value)
        if not valid:
            self._toast(error, "error")
            return CANCEL
        if definition.warning and not messagebox.askyesno(
            "Before you apply",
            definition.warning + "\n\nApply anyway?",
            parent=self.winfo_toplevel(),
            default="no",
        ):
            return CANCEL
        return value

    def _text_dialog(self, title, prompt, initial):
        dialog, body = self._sheet(title, prompt, size=(620, 360))
        variable = tk.StringVar(dialog, value=initial)
        field = entry(body, variable, fonts=self.fonts, mono=True)
        field.pack(fill="x", ipady=12, pady=(10, 18))
        field.focus_set()
        field.selection_range(0, "end")
        result = {"value": None}

        def accept():
            result["value"] = variable.get()
            dialog.close()

        actions = tk.Frame(body, bg=SURFACE)
        actions.pack(side="bottom", fill="x")
        self._button(actions, "Cancel", dialog.close).pack(side="left")
        self._button(actions, "Apply", accept, accent=True).pack(side="right")
        field.bind("<Return>", lambda e: accept())
        self.wait_window(dialog)
        return result["value"]

    def _apply_preset(self, name):
        if messagebox.askyesno(
            "Apply preset",
            "Replace the current FastFlag section with this preset? Review it before saving.",
            parent=self.winfo_toplevel(),
            default="no",
        ):
            self.config_model.fflags = preset_values(name)
            self._mark_dirty()
            self._refresh_flags()
            self._show_page("flags")
            self._toast(f"{name} applied. Review your flags, then save.")

    # -- about / configuration services ---------------------------------
    def _about_page(self):
        page = self._page_frame()
        section = self._section(
            page.body,
            APP_NAME,
            f"Version {APP_VERSION} · Sober control room for Linux",
            "SMALL DETAILS. REAL CARE.",
        )
        copy = label(
            section,
            "Your configuration stays local. Aquastrap uses the existing configuration store, "
            "which keeps a timestamped backup before replacing an existing file. "
            "Close Sober before applying changes.",
            self.fonts.body,
            MUTED,
            wraplength=650,
            justify="left",
        )
        copy.pack(fill="x", pady=(20, 22))
        copy.bind("<Configure>", lambda e: copy.configure(wraplength=max(120, e.width)))
        label(section, "ACTIVE CONFIGURATION", self.fonts.micro, TEAL).pack(
            anchor="w", pady=(0, 8)
        )
        self.path_var = tk.StringVar(self, value=str(self.store.path))
        path = entry(section, self.path_var, fonts=self.fonts, mono=True)
        path.configure(state="readonly", readonlybackground=RAISED)
        path.pack(fill="x", ipady=12)
        self._button(section, "Copy path", self._copy_path).pack(
            anchor="w", pady=(12, 0)
        )
        label(
            page.body, "AQUASTRAP  /  MADE FOR YOUR OWN RHYTHM", self.fonts.micro, FAINT
        ).pack(anchor="w", pady=(18, 0))
        return page

    def _copy_path(self):
        self.clipboard_clear()
        self.clipboard_append(str(self.store.path))
        self._toast("Configuration path copied.")

    def _switch_client(self, client):
        previous = self.store.client
        if client == previous:
            return
        if not self._confirm_discard():
            self.client_var.set(previous)
            return
        try:
            self.store.switch_client(client)
            # Load before touching the UI/model, so a failed read is reversible.
            model = self.store.load()
        except (OSError, ValueError, json.JSONDecodeError) as error:
            try:
                self.store.switch_client(previous)
            except (OSError, ValueError):
                pass
            self.client_var.set(self.store.client)
            self._toast(f"Client switch failed: {error}", "error")
            return
        self._apply_model(model)
        self.status_var.set(f"Loaded {client} configuration")

    def _apply_model(self, model):
        self._loading = True
        try:
            self.config_model = model
            self.client_var.set(self.store.client)
            for key, var in self.setting_vars.items():
                var.set(bool(model.settings.get(key, False)))
            self.path_var.set(str(self.store.path))
            self.dirty = False
            self._refresh_flags()
        finally:
            self._loading = False

    def _load(self, silent):
        if not silent and not self._confirm_discard():
            return
        try:
            model = self.store.load()
            self._apply_model(model)
            self.status_var.set(f"Loaded {self.store.client} configuration")
        except (OSError, ValueError, json.JSONDecodeError) as error:
            self.status_var.set("Load failed · existing changes kept")
            if not silent:
                self._toast(f"Configuration error: {error}", "error")

    def _save(self):
        for key, var in self.setting_vars.items():
            self.config_model.settings[key] = var.get()
        try:
            path = self.store.save(self.config_model)
            self.dirty = False
            self.status_var.set(f"Saved {path.name}")
            self._toast(f"{self.store.client} configuration saved.")
        except (OSError, TypeError, ValueError) as error:
            self._toast(f"Save failed: {error}", "error")

    def _add_font(self):
        source = filedialog.askopenfilename(
            title="Choose a Sober font",
            parent=self.winfo_toplevel(),
            filetypes=(
                ("Font files", "*.ttf *.otf *.ttc *.TTF *.OTF *.TTC"),
                ("All files", "*.*"),
            ),
        )
        if not source:
            return
        font_path = Path(source)
        try:
            apply_font(font_path)
        except FontOverlayError as error:
            self._toast(str(error), "error")
            return
        except OSError as error:
            self._toast(f"Could not install the font: {error}", "error")
            return
        self._font_status_var.set(f"Current: {font_path.name}")
        self._toast("Font applied. Restart Sober to see it.")


class SoberManagerApp(tk.Tk):
    def __init__(self, store: ConfigStore):
        super().__init__()
        self.store = store
        self.view = None
        self.app_settings = AppSettings.load()
        self.presence = None
        self.reduced_motion = os.getenv("AQUASTRAP_REDUCED_MOTION", "").casefold() in (
            "1",
            "true",
            "yes",
        )
        self.ui_fonts = Fonts.create(self)
        self.motion = Motion(self, self.reduced_motion)
        self.title(APP_NAME)
        self.configure(bg=INK)
        self.protocol("WM_DELETE_WINDOW", self._request_close)
        self.sync_presence()
        self.show_launcher()
        self.bind("<Escape>", self._on_escape)

    def sync_presence(self):
        if self.presence is not None:
            self.presence.stop()
            self.presence = None
        settings = self.app_settings
        if settings.discord_enabled and settings.discord_app_id:
            self.presence = DiscordPresence(
                settings.discord_app_id, image_key=settings.discord_image_key
            )
            self.presence.start()
        self._announce_current()

    def set_presence_activity(self, state, details="Managing Sober"):
        if self.presence is not None:
            self.presence.update(details=details, state=state)

    def _announce_current(self):
        if isinstance(self.view, SettingsView):
            self.set_presence_activity(f"Viewing {self.view.active_page.title()}")
        elif isinstance(self.view, LauncherView):
            self.set_presence_activity("Ready to launch", details="Sober control room")

    def _request_close(self):
        if isinstance(self.view, SettingsView) and not self.view._confirm_discard():
            return
        self.destroy()

    def destroy(self):
        if self.presence is not None:
            self.presence.stop()
            self.presence = None
        super().destroy()

    def _on_escape(self, event=None):
        # A sheet handles its own Escape binding. Never close the launcher from
        # an event dispatched by another toplevel.
        if event is not None and event.widget.winfo_toplevel() is not self:
            return
        if isinstance(self.view, LauncherView):
            self._request_close()

    def _center(self, width, height):
        self.update_idletasks()
        width = min(width, max(580, self.winfo_screenwidth() - 40))
        height = min(height, max(480, self.winfo_screenheight() - 90))
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height) // 3)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _swap(self, view):
        if self.view is not None:
            self.view.destroy()
        self.view = view
        view.pack(fill="both", expand=True)
        # No full-window alpha fades: reliable on composited and plain X11.

    def show_launcher(self):
        self.minsize(1, 1)
        self.resizable(False, False)
        self.title(APP_NAME)
        self._center(LauncherView.WIDTH, LauncherView.HEIGHT)
        view = LauncherView(
            self,
            on_configure=lambda: self.show_settings("settings"),
            on_about=lambda: self.show_settings("about"),
            on_quit=self._request_close,
        )
        self._swap(view)
        self._announce_current()

    def show_settings(self, page="home"):
        self.resizable(True, True)
        self.minsize(620, 560)
        self.title(f"{APP_NAME} · Settings")
        self._center(1180, 800)
        view = SettingsView(self, self.store, self)
        self._swap(view)
        view.show_page(page)
