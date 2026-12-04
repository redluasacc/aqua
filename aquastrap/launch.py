"""Aquastrap start screen: the launcher card shown over the moonlit ocean."""

from __future__ import annotations

import shutil
import subprocess
import tkinter as tk
import webbrowser

from theme import (
    ACCENT,
    ACCENT_SOFT,
    APP_NAME,
    APP_VERSION,
    CARD,
    CARD_HI,
    DANGER,
    FAINT,
    INK,
    MUTED,
    OceanScene,
    STROKE,
    TEXT,
    gradient_round_rect,
    load_icon,
    load_logo,
    mix,
    round_rect,
    tween,
)

ROWS = (
    ("launch", "play", "Launch Roblox", 100),
    ("configure", "settings", "Configure settings", 172),
    ("studio", "studio", "Launch Roblox Studio", 268),
)

TARGETS = {
    "roblox": (
        ("sober", ("sober",)),
        ("flatpak", ("flatpak", "run", "org.vinegarhq.Sober")),
    ),
    "studio": (
        ("vinegar", ("vinegar", "studio")),
        ("flatpak", ("flatpak", "run", "org.vinegarhq.Vinegar", "studio")),
    ),
}


def launch_target(kind: str) -> tuple[bool, str]:
    """Best-effort launch of Sober or Roblox Studio using whatever is installed."""
    for binary, argv in TARGETS[kind]:
        if shutil.which(binary) is None:
            continue
        try:
            subprocess.Popen(
                argv,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError as error:
            return False, f"Could not launch: {error}"
        name = "Roblox" if kind == "roblox" else "Roblox Studio"
        return True, f"Launching {name}…"
    missing = "Sober" if kind == "roblox" else "Roblox Studio"
    return False, f"{missing} launcher not found on PATH"


class LauncherView(tk.Frame):
    WIDTH = 900
    HEIGHT = 500

    def __init__(self, master, *, on_configure, on_about, on_quit):
        super().__init__(master, bg=INK)
        self.on_configure = on_configure
        self.on_about = on_about
        self.on_quit = on_quit
        self.canvas = tk.Canvas(self, bg=INK, highlightthickness=0, bd=0, width=self.WIDTH, height=self.HEIGHT)
        self.canvas.pack(fill="both", expand=True)
        self.scene = OceanScene(self.canvas, animate=True, moon=(0.30, 0.14))
        self.logo = load_logo(120)
        self._row_icons = {
            "launch": load_icon("play", 18, "dark"),
            "configure": load_icon("settings", 18, "active"),
            "studio": load_icon("studio", 18),
        }
        self._row_levels = {key: 0.0 for key, _, _, _ in ROWS}
        self._row_parts: dict[str, dict] = {}
        self._status = "Ready"
        self._status_ok = True
        self._status_item: int | None = None
        self._status_dot: int | None = None
        self._ui_shift = 16.0
        self._stage = (self.WIDTH, self.HEIGHT)
        self._rendered = False
        self._intro_started = False
        self.bind("<Destroy>", lambda _event: self.scene.stop())
        self.canvas.bind("<Configure>", self._on_configure)

    # -- layout -----------------------------------------------------------
    def _on_configure(self, event) -> None:
        if event.width < 260 or event.height < 260:
            return
        if (event.width, event.height) == self._stage and self._rendered:
            return
        self._stage = (event.width, event.height)
        self._render(event.width, event.height)

    def _render(self, width: int, height: int) -> None:
        canvas = self.canvas
        canvas.delete("all")
        self.scene.paint(width, height)
        self.scene.start()

        offset = int(self._ui_shift)
        card_x1, card_y1 = width - 528, 20 + offset
        card_x2, card_y2 = width - 22, height - 20 + offset
        row_x1, row_x2 = card_x1 + 24, card_x2 - 24
        art_center = card_x1 / 2

        round_rect(
            canvas, card_x1, card_y1, card_x2, card_y2, 22,
            fill=mix(CARD, INK, 0.25), outline=STROKE, width=1, tags="ui",
        )

        if self.logo is not None:
            canvas.create_image(art_center, 92 + offset, image=self.logo, anchor="n", tags="ui")
        canvas.create_text(
            art_center, 244 + offset, text=APP_NAME, anchor="center",
            fill=TEXT, font=("TkDefaultFont", 28, "bold"), tags="ui",
        )
        canvas.create_text(
            art_center, 274 + offset, text=f"Version {APP_VERSION}", anchor="center",
            fill=MUTED, font=("TkDefaultFont", 9), tags="ui",
        )

        close_tag = "close"
        close_bg = round_rect(
            canvas, card_x2 - 46, card_y1 + 18, card_x2 - 18, card_y1 + 46, 10,
            fill=mix(CARD, INK, 0.25), outline="", tags=("ui", close_tag),
        )
        close_glyph = canvas.create_text(
            card_x2 - 32, card_y1 + 31, text="×", anchor="center",
            fill=MUTED, font=("TkDefaultFont", 14), tags=("ui", close_tag),
        )
        self._close_items = (close_bg, close_glyph)
        canvas.tag_bind(close_tag, "<Button-1>", lambda _event: self.on_quit())
        canvas.tag_bind(close_tag, "<Enter>", lambda _event: self._paint_close(True))
        canvas.tag_bind(close_tag, "<Leave>", lambda _event: self._paint_close(False))

        canvas.create_text(
            row_x1, card_y1 + 62, text="QUICK START", anchor="w",
            fill=FAINT, font=("TkDefaultFont", 8, "bold"), tags="ui",
        )

        self._row_parts = {}
        for key, icon, label, y in ROWS:
            self._draw_row(key, icon, label, row_x1, row_x2, y)
            tag = f"row-{key}"
            canvas.tag_bind(tag, "<Button-1>", lambda _event, name=key: self._activate(name))
            canvas.tag_bind(tag, "<Enter>", lambda _event, name=key: self._hover(name, True))
            canvas.tag_bind(tag, "<Leave>", lambda _event, name=key: self._hover(name, False))

        for key, label, y in (
            ("about", "ⓘ   About " + APP_NAME, 372),
            ("docs", "↗   Sober documentation", 402),
        ):
            item = canvas.create_text(
                row_x1, card_y1 + y - 20, text=label, anchor="w",
                fill=MUTED, font=("TkDefaultFont", 9), tags=("ui", f"link-{key}"),
            )
            canvas.tag_bind(f"link-{key}", "<Enter>", lambda _event, i=item: self._paint_link(i, True))
            canvas.tag_bind(f"link-{key}", "<Leave>", lambda _event, i=item: self._paint_link(i, False))
        canvas.tag_bind("link-about", "<Button-1>", lambda _event: self.on_about())
        canvas.tag_bind("link-docs", "<Button-1>", lambda _event: self._open_docs())

        footer_y = card_y2 - 30
        self._status_dot = canvas.create_oval(
            row_x1 - 1, footer_y - 3, row_x1 + 5, footer_y + 3,
            fill=ACCENT, outline="", tags="ui",
        )
        self._status_item = canvas.create_text(
            row_x1 + 14, footer_y, text=self._status, anchor="w",
            fill=MUTED, font=("TkDefaultFont", 9), tags="ui",
        )
        canvas.create_text(
            row_x2, footer_y, text=f"v{APP_VERSION}", anchor="e",
            fill=FAINT, font=("TkDefaultFont", 8), tags="ui",
        )
        self._rendered = True
        if not self._intro_started:
            self._intro_started = True
            self.after(60, self.play_intro)

    def _row_colors(self, level: float, primary: bool = False) -> tuple[str, str]:
        top = mix(CARD_HI, "#ffffff", 0.05)
        bottom = mix(CARD_HI, INK, 0.45)
        if primary:
            top = mix(top, ACCENT, 0.10)
            bottom = mix(bottom, ACCENT, 0.05)
        return mix(top, "#2b6484", 0.85 * level), mix(bottom, "#0e3651", 0.75 * level)

    def _draw_row(self, key, icon, label, x1, x2, y) -> None:
        level = self._row_levels[key]
        canvas = self.canvas
        tags = ("ui", f"row-{key}")
        y = y + int(self._ui_shift)
        primary = key == "launch"
        top, bottom = self._row_colors(level, primary)
        bands = gradient_round_rect(canvas, x1, y, x2, y + 58, 14, top, bottom, tags=tags)
        ring = round_rect(canvas, x1 + 1, y + 1, x2 - 1, y + 57, 13, fill="",
                          outline=mix(STROKE, ACCENT, 0.10 + 0.55 * level), width=1, tags=tags)
        tile_x1, tile_y1 = x1 + 16, y + 13
        tile_x2, tile_y2 = tile_x1 + 32, tile_y1 + 32
        tile = None
        if primary:
            gradient_round_rect(canvas, tile_x1, tile_y1, tile_x2, tile_y2, 10,
                                ACCENT_SOFT, ACCENT, tags=tags)
        else:
            tile = round_rect(canvas, tile_x1, tile_y1, tile_x2, tile_y2, 10,
                              fill=mix(CARD, ACCENT, 0.12 + 0.20 * level),
                              outline=mix(STROKE, ACCENT, 0.22 + 0.35 * level), width=1, tags=tags)
        icon_x = tile_x1 + 16 + (1 if key == "launch" else 0)
        icon_image = self._row_icons.get(key)
        if icon_image is not None:
            icon_item = canvas.create_image(icon_x, tile_y1 + 16, image=icon_image,
                                            anchor="center", tags=tags)
        else:
            glyph = {"play": "▶", "settings": "⚙", "studio": "▣"}.get(icon, "•")
            icon_item = canvas.create_text(icon_x, tile_y1 + 16, text=glyph, anchor="center",
                                           fill="#04131f" if primary else mix(MUTED, TEXT, 0.35 + 0.65 * level),
                                           font=("TkDefaultFont", 12), tags=tags)
        canvas.create_text(x1 + 62, y + 29, text=label, anchor="w", fill=TEXT,
                           font=("TkDefaultFont", 10, "bold"), tags=tags)
        chevron_x, chevron_y = x2 - 24, y + 29
        chevron = canvas.create_text(chevron_x + 4 * level, chevron_y, text="›", anchor="center",
                                     fill=mix(FAINT, ACCENT, level),
                                     font=("TkDefaultFont", 15, "bold"), tags=tags)
        self._row_parts[key] = {
            "bands": bands, "ring": ring, "tile": tile, "icon": icon_item,
            "icon_dark": primary, "icon_is_image": icon_image is not None, "primary": primary,
            "chevron": chevron, "chevron_xy": (chevron_x, chevron_y),
        }

    # -- interaction ------------------------------------------------------
    def _paint_row(self, key, level: float) -> None:
        self._row_levels[key] = level
        parts = self._row_parts.get(key)
        if not parts:
            return
        try:
            top, bottom = self._row_colors(level, parts["primary"])
            for item, t in parts["bands"]:
                self.canvas.itemconfigure(item, fill=mix(top, bottom, t))
            self.canvas.itemconfigure(parts["ring"],
                                      outline=mix(STROKE, ACCENT, 0.10 + 0.55 * level))
            if parts["tile"] is not None:
                self.canvas.itemconfigure(
                    parts["tile"],
                    fill=mix(CARD, ACCENT, 0.12 + 0.20 * level),
                    outline=mix(STROKE, ACCENT, 0.22 + 0.35 * level),
                )
            if not parts["icon_dark"] and not parts["icon_is_image"]:
                self.canvas.itemconfigure(parts["icon"],
                                          fill=mix(MUTED, TEXT, 0.35 + 0.65 * level))
            self.canvas.itemconfigure(parts["chevron"], fill=mix(FAINT, ACCENT, level))
            chevron_x, chevron_y = parts["chevron_xy"]
            self.canvas.coords(parts["chevron"], chevron_x + 4 * level, chevron_y)
        except tk.TclError:
            return

    def _hover(self, key: str, entered: bool) -> None:
        start = self._row_levels[key]
        target = 1.0 if entered else 0.0
        self.canvas.configure(cursor="hand2" if entered else "")
        tween(self, f"row-{key}", 6, 14, lambda t: self._paint_row(key, start + (target - start) * t))

    def _activate(self, key: str) -> None:
        if key == "configure":
            self.on_configure()
            return
        kind = "roblox" if key == "launch" else "studio"
        ok, message = launch_target(kind)
        self._set_status(message, ok)

    def _set_status(self, message: str, ok: bool = True) -> None:
        self._status = message
        self._status_ok = ok
        if self._status_item is not None:
            self.canvas.itemconfigure(self._status_item, text=message, fill=MUTED if ok else "#f0a3b0")
        if self._status_dot is not None:
            self.canvas.itemconfigure(self._status_dot, fill=ACCENT if ok else DANGER)

    def _paint_link(self, item: int, hovered: bool) -> None:
        self.canvas.itemconfigure(item, fill=ACCENT if hovered else MUTED)
        self.canvas.configure(cursor="hand2" if hovered else "")

    def _paint_close(self, hovered: bool) -> None:
        if not hasattr(self, "_close_items"):
            return
        background, glyph = self._close_items
        self.canvas.itemconfigure(background, fill=CARD_HI if hovered else mix(CARD, INK, 0.25))
        self.canvas.itemconfigure(glyph, fill=TEXT if hovered else MUTED)
        self.canvas.configure(cursor="hand2" if hovered else "")

    def _open_docs(self) -> None:
        try:
            webbrowser.open("https://vinegarhq.org/Sober/")
        except Exception:
            self._set_status("Could not open the browser", False)

    def play_intro(self) -> None:
        """Fade the window and slide the card up into place."""
        tween(self, "intro", 10, 18, lambda t: self._shift(t))

    def _shift(self, t: float) -> None:
        target = 16.0 * (1.0 - t)
        self.canvas.move("ui", 0, target - self._ui_shift)
        self._ui_shift = target
