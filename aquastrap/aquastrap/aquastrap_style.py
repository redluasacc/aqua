"""Aquastrap's native Tk design system. No third-party UI dependencies."""

from __future__ import annotations

import math
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass

# Tinted ink, warm paper, oxidised sea glass. Intentionally not SaaS blue.
INK = "#171C1B"
SIDEBAR = "#1C2321"
SURFACE = "#202725"
RAISED = "#29332F"
HOVER = "#323E38"
LINE = "#424E47"
TEXT = "#F2EFE6"
MUTED = "#BEC5BB"
FAINT = "#A3B0A5"
ACCENT = "#C4DAA7"
ACCENT_HI = "#E0EDC7"
ACCENT_INK = "#1A291C"
TEAL = "#88BFB0"
DANGER = "#F2AAA1"
DANGER_BG = "#49312E"
FONT_DISPLAY = ("Space Grotesk", "Manrope", "DejaVu Sans", "Arial")
FONT_BODY = ("Manrope", "DejaVu Sans", "Arial")
FONT_MONO = ("IBM Plex Mono", "Liberation Mono", "DejaVu Sans Mono", "Courier")


def mix(a: str, b: str, amount: float) -> str:
    amount = max(0.0, min(1.0, amount))
    av = tuple(int(a[i : i + 2], 16) for i in (1, 3, 5))
    bv = tuple(int(b[i : i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(av, bv))


def rounded(canvas, x1, y1, x2, y2, radius, **kw):
    radius = max(0, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    r = radius
    return canvas.create_polygon(
        x1 + r,
        y1,
        x2 - r,
        y1,
        x2,
        y1,
        x2,
        y1 + r,
        x2,
        y2 - r,
        x2,
        y2,
        x2 - r,
        y2,
        x1 + r,
        y2,
        x1,
        y2,
        x1,
        y2 - r,
        x1,
        y1 + r,
        x1,
        y1,
        smooth=True,
        splinesteps=24,
        **kw,
    )


def gradient(canvas, x1, y1, x2, y2, radius, top, bottom):
    """Scanline gradient clipped to a rounded rectangle, not a square overlay."""
    h = max(1, int(y2 - y1))
    r = min(radius, (x2 - x1) / 2, h / 2)
    for row in range(h):
        y = row + 0.5
        dy = r - y if y < r else y - (h - r) if y > h - r else 0
        inset = r - math.sqrt(max(0, r * r - dy * dy)) if dy else 0
        canvas.create_line(
            x1 + inset,
            y1 + row,
            x2 - inset,
            y1 + row,
            fill=mix(top, bottom, row / max(1, h - 1)),
        )


@dataclass
class Fonts:
    display: tkfont.Font
    hero: tkfont.Font
    section: tkfont.Font
    body: tkfont.Font
    strong: tkfont.Font
    small: tkfont.Font
    mono: tkfont.Font
    micro: tkfont.Font

    @classmethod
    def create(cls, root):
        available = {name.casefold(): name for name in tkfont.families(root)}

        def family(options):
            return next(
                (available[n.casefold()] for n in options if n.casefold() in available),
                "TkDefaultFont",
            )

        def font(options, size, weight="normal"):
            return tkfont.Font(
                root=root, family=family(options), size=size, weight=weight
            )

        return cls(
            font(FONT_DISPLAY, 27, "bold"),
            font(FONT_DISPLAY, 35, "bold"),
            font(FONT_DISPLAY, 15, "bold"),
            font(FONT_BODY, 10),
            font(FONT_BODY, 10, "bold"),
            font(FONT_BODY, 9),
            font(FONT_MONO, 9),
            font(FONT_MONO, 8),
        )


class Motion:
    """Interruptible damped-spring motion; callbacks belong to their widget.

    Unlike a linear tween, velocity is integrated at a fixed 60 Hz. The visual
    amplitude is deliberately restrained. Reduced motion resolves immediately.
    """

    def __init__(self, widget, reduced=False):
        self.widget = widget
        self.reduced = reduced
        self.jobs = {}
        self.values = {}
        self.velocities = {}
        widget.bind("<Destroy>", self._destroy, add="+")

    def _destroy(self, event):
        if event.widget is self.widget:
            self.cancel_all()

    def cancel(self, key):
        job = self.jobs.pop(key, None)
        if job:
            try:
                self.widget.after_cancel(job)
            except tk.TclError:
                pass
        self.velocities[key] = 0.0

    def cancel_all(self):
        for key in list(self.jobs):
            self.cancel(key)

    def to(self, key, target, draw, initial=0.0):
        job = self.jobs.pop(key, None)
        if job:
            try:
                self.widget.after_cancel(job)
            except tk.TclError:
                pass
        self.values.setdefault(key, initial)
        if self.reduced:
            self.values[key] = target
            self.velocities[key] = 0
            draw(target)
            return

        def tick():
            self.jobs.pop(key, None)
            if not self.widget.winfo_exists():
                return
            value = self.values[key]
            velocity = self.velocities.get(key, 0.0)
            velocity += ((target - value) * 290 - velocity * 27) / 60
            value += velocity / 60
            self.values[key], self.velocities[key] = value, velocity
            if abs(target - value) < 0.002 and abs(velocity) < 0.015:
                self.values[key], self.velocities[key] = target, 0
                draw(target)
                return
            draw(value)
            self.jobs[key] = self.widget.after(16, tick)

        tick()


def glyph(c, name, x, y, color, size=18):
    """A deliberately small, consistent 1.7px monoline icon family."""
    s = size / 20

    def line(*pts):
        coords = []
        for i in range(0, len(pts), 2):
            coords.extend((x + pts[i] * s, y + pts[i + 1] * s))
        c.create_line(
            *coords, fill=color, width=1.7, capstyle="round", joinstyle="round"
        )

    def oval(a, b, d, e):
        c.create_oval(
            x + a * s, y + b * s, x + d * s, y + e * s, outline=color, width=1.7
        )

    if name == "home":
        line(2, 9, 10, 2, 18, 9)
        line(5, 8, 5, 18, 15, 18, 15, 8)
        line(8, 18, 8, 12, 12, 12, 12, 18)
    elif name == "settings":
        for yy, xx in ((5, 7), (10, 13), (15, 8)):
            line(2, yy, xx - 3, yy)
            line(xx + 3, yy, 18, yy)
            oval(xx - 2, yy - 2, xx + 2, yy + 2)
    elif name == "flags":
        line(4, 18, 4, 2, 16, 2, 13, 7, 16, 11, 4, 11)
    elif name == "appearance":
        line(3, 17, 10, 2, 17, 17)
        line(6, 12, 14, 12)
    elif name == "presets":
        line(2, 6, 10, 2, 18, 6, 10, 10, 2, 6)
        line(2, 11, 10, 15, 18, 11)
        line(2, 15, 10, 19, 18, 15)
    elif name == "integrations":
        oval(1, 7, 11, 17)
        oval(9, 1, 19, 11)
        line(7, 13, 13, 7)
    elif name == "discord":
        rounded(
            c,
            x + 2 * s,
            y + 3 * s,
            x + 18 * s,
            y + 15 * s,
            4 * s,
            fill="",
            outline=color,
            width=1.7,
        )
        line(5, 15, 4, 18, 9, 15)
        oval(6, 8, 7, 9)
        oval(13, 8, 14, 9)
    elif name == "about":
        oval(2, 2, 18, 18)
        line(10, 9, 10, 14)
        oval(9.6, 5.4, 10.4, 6.2)
    elif name == "arrow":
        line(3, 10, 17, 10)
        line(12, 5, 17, 10, 12, 15)
    elif name == "launch":
        line(5, 3, 17, 10, 5, 17, 5, 3)
    else:
        line(4, 10, 16, 10)
        line(10, 4, 10, 16)


class Button(tk.Canvas):
    def __init__(
        self, master, text, command, fonts, variant="ghost", reduced=False, width=None
    ):
        self.fonts, self.text, self.command, self.variant = (
            fonts,
            text,
            command,
            variant,
        )
        self._width = width or max(84, fonts.strong.measure(text) + 38)
        super().__init__(
            master,
            width=self._width,
            height=44,
            bg=master.cget("bg"),
            highlightthickness=0,
            bd=0,
            takefocus=1,
            cursor="hand2",
        )
        self._hover = 0.0
        self._pressed = False
        self._inside = False
        self.motion = Motion(self, reduced)
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Enter>", lambda e: self._enter(True))
        self.bind("<Leave>", lambda e: self._enter(False))
        self.bind("<FocusIn>", lambda e: self.draw())
        self.bind("<FocusOut>", lambda e: self.draw())
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<space>", self._key)
        self.bind("<Return>", self._key)
        self.draw()

    def _enter(self, inside):
        self._inside = inside
        if not inside:
            self._pressed = False
        self.motion.to("hover", float(inside), self._set_hover)

    def _set_hover(self, value):
        self._hover = value
        self.draw()

    def _press(self, event):
        self.focus_set()
        self._pressed = True
        self.draw()

    def _release(self, event):
        pressed = self._pressed
        self._pressed = False
        self.draw()
        if (
            pressed
            and 0 <= event.x <= self.winfo_width()
            and 0 <= event.y <= self.winfo_height()
        ):
            self.command()

    def _key(self, event):
        self.command()
        return "break"

    def draw(self):
        self.delete("all")
        w = max(self.winfo_width(), self._width)
        hover = max(0, min(1, self._hover))
        pressed = self._pressed
        inset = 2 if pressed else 0
        y = 4 if pressed else 2 - hover
        if self.variant == "accent":
            top, bottom, fg = (
                mix(ACCENT_HI, "#EDF6DC", hover),
                mix(ACCENT, TEAL, 0.18),
                ACCENT_INK,
            )
            rounded(
                self,
                4,
                y + 4,
                w - 4,
                43,
                20,
                fill=mix(self.cget("bg"), TEAL, 0.17),
                outline="",
            )
            gradient(self, 2 + inset, y, w - 2 - inset, 40, 19, top, bottom)
        else:
            fill = mix(
                DANGER_BG if self.variant == "danger" else RAISED,
                "#604139" if self.variant == "danger" else HOVER,
                hover,
            )
            fg = DANGER if self.variant == "danger" else TEXT
            rounded(
                self,
                2 + inset,
                y,
                w - 2 - inset,
                40,
                13,
                fill=fill,
                outline=mix(LINE, TEAL, hover * 0.6),
            )
        self.create_text(
            w / 2,
            21 + (1 if pressed else -hover),
            text=self.text,
            fill=fg,
            font=self.fonts.strong,
        )
        if self.focus_get() is self:
            rounded(self, 1, 1, w - 1, 43, 20, fill="", outline=ACCENT_HI, width=2)


class Toggle(tk.Canvas):
    def __init__(
        self, master, variable, fonts=None, command=None, reduced=False, label="Toggle"
    ):
        super().__init__(
            master,
            width=56,
            height=44,
            bg=master.cget("bg"),
            highlightthickness=0,
            bd=0,
            takefocus=1,
            cursor="hand2",
        )
        self.variable, self.command, self.label = variable, command, label
        self.pos = float(variable.get())
        self.motion = Motion(self, reduced)
        self.motion.values["state"] = self.pos
        self.trace = variable.trace_add("write", self._changed)
        self.bind("<Button-1>", self._activate)
        self.bind("<space>", self._activate)
        self.bind("<Return>", self._activate)
        self.bind("<FocusIn>", lambda e: self.draw())
        self.bind("<FocusOut>", lambda e: self.draw())
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Destroy>", self._cleanup, add="+")
        self.draw()

    def _cleanup(self, event):
        if event.widget is self:
            self.variable.trace_remove("write", self.trace)

    def _activate(self, event=None):
        self.focus_set()
        self.variable.set(not self.variable.get())
        if self.command:
            self.command()
        return "break"

    def _changed(self, *_):
        self.motion.to("state", float(self.variable.get()), self._set)

    def _set(self, value):
        self.pos = value
        self.draw()

    def draw(self):
        self.delete("all")
        p = max(0, min(1, self.pos))
        rounded(self, 4, 10, 52, 34, 12, fill=mix("#59665D", ACCENT, p), outline="")
        x = 16 + 24 * p
        self.create_oval(
            x - 9, 13, x + 9, 31, fill=mix(TEXT, ACCENT_INK, p), outline=""
        )
        # A tiny on-mark makes state legible independently of track colour.
        if p > 0.8:
            self.create_line(13, 20, 16, 23, 21, 18, fill=ACCENT_INK, width=1.5)
        if self.focus_get() is self:
            rounded(self, 1, 6, 55, 38, 16, fill="", outline=ACCENT_HI, width=2)


class NavItem(tk.Canvas):
    def __init__(self, master, icon, label, command, fonts, reduced=False):
        super().__init__(
            master,
            height=46,
            bg=SIDEBAR,
            highlightthickness=0,
            bd=0,
            takefocus=1,
            cursor="hand2",
        )
        self.icon, self.label, self.command, self.fonts = icon, label, command, fonts
        self.active = False
        self.compact = False
        self.level = 0.0
        self.motion = Motion(self, reduced)
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Button-1>", self._activate)
        self.bind("<Return>", self._activate)
        self.bind("<space>", self._activate)
        self.bind("<Enter>", lambda e: self.motion.to("hover", 1, self._hover))
        self.bind("<Leave>", lambda e: self.motion.to("hover", 0, self._hover))
        self.bind("<FocusIn>", lambda e: self.draw())
        self.bind("<FocusOut>", lambda e: self.draw())

    def _activate(self, event=None):
        self.focus_set()
        self.command()
        return "break"

    def _hover(self, value):
        self.level = value
        self.draw()

    def set_active(self, active):
        self.active = active
        self.draw()

    def draw(self):
        self.delete("all")
        w = self.winfo_width()
        if w < 2:
            return
        height = max(32, self.winfo_height())
        cy = height / 2
        fill = mix(SIDEBAR, RAISED, max(0.75 if self.active else 0, self.level * 0.65))
        rounded(self, 1, 2, w - 1, height - 2, 12, fill=fill, outline="")
        if self.active:
            rounded(self, 1, cy - 8, 4, cy + 8, 1, fill=ACCENT, outline="")
        color = ACCENT if self.active else TEXT if self.level > 0.5 else MUTED
        glyph(self, self.icon, (w - 18) / 2 if self.compact else 14, cy - 9, color)
        if not self.compact:
            self.create_text(
                44,
                cy,
                text=self.label,
                anchor="w",
                fill=color,
                font=self.fonts.strong if self.active else self.fonts.body,
            )
        if self.focus_get() is self:
            rounded(
                self, 2, 3, w - 2, height - 3, 12, fill="", outline=ACCENT_HI, width=2
            )


class ScrollPage(tk.Frame):
    """Scrollable page with a fixed action shelf and scoped wheel handling."""

    def __init__(self, master):
        super().__init__(master, bg=SURFACE)
        self.footer = tk.Frame(self, bg=SURFACE)
        self.footer.pack(side="bottom", fill="x")
        self.canvas = tk.Canvas(
            self, bg=SURFACE, highlightthickness=0, bd=0, takefocus=0
        )
        self.scroll = tk.Scrollbar(
            self,
            orient="vertical",
            command=self.canvas.yview,
            bg=RAISED,
            troughcolor=SURFACE,
            activebackground=LINE,
            highlightthickness=0,
            bd=0,
            width=9,
        )
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=SURFACE)
        self.window = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.canvas.configure(yscrollcommand=self._scrolled)
        self.canvas.bind("<Configure>", self._resize)
        self.body.bind("<Configure>", self._measure)
        self.bind("<Destroy>", self._cleanup, add="+")
        self.top = self.winfo_toplevel()
        self.bindings = []
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            token = self.top.bind(event, self._wheel, add="+")
            self.bindings.append((event, token))
        token = self.top.bind("<FocusIn>", self._reveal_focus, add="+")
        self.bindings.append(("<FocusIn>", token))

    def _resize(self, event):
        self.canvas.itemconfigure(self.window, width=max(1, event.width))
        self._measure()

    def _measure(self, event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _scrolled(self, first, last):
        self.scroll.set(first, last)
        if float(first) <= 0 and float(last) >= 0.999:
            self.scroll.pack_forget()
        elif not self.scroll.winfo_manager():
            self.scroll.pack(side="right", fill="y")

    def _belongs(self, widget):
        while widget is not None:
            if widget is self.body:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _wheel(self, event):
        if not self.winfo_ismapped() or not self._belongs(event.widget):
            return
        if isinstance(event.widget, (tk.Text, tk.Listbox)):
            return
        if self.body.winfo_height() <= self.canvas.winfo_height():
            return
        delta = (
            -1
            if getattr(event, "num", None) == 4
            else (
                1
                if getattr(event, "num", None) == 5
                else (
                    -int(event.delta / 120)
                    if abs(event.delta) >= 120
                    else (-1 if event.delta > 0 else 1)
                )
            )
        )
        self.canvas.yview_scroll(delta * 3, "units")
        return "break"

    def _reveal_focus(self, event):
        if not self.winfo_ismapped() or not self._belongs(event.widget):
            return
        widget = event.widget
        self.update_idletasks()
        top = widget.winfo_rooty() - self.body.winfo_rooty()
        bottom = top + widget.winfo_height()
        visible = self.canvas.canvasy(0)
        height = self.canvas.winfo_height()
        total = max(1, self.body.winfo_height())
        if top < visible:
            self.canvas.yview_moveto(max(0, top - 12) / total)
        elif bottom > visible + height:
            self.canvas.yview_moveto((bottom - height + 12) / total)

    def _cleanup(self, event):
        if event.widget is self:
            for sequence, token in self.bindings:
                try:
                    self.top.unbind(sequence, token)
                except tk.TclError:
                    pass


class Toast(tk.Frame):
    def __init__(self, master, message, fonts, error=False, reduced=False):
        super().__init__(
            master,
            bg=RAISED,
            highlightbackground=DANGER if error else TEAL,
            highlightthickness=1,
            bd=0,
        )
        self.motion = Motion(self, reduced)
        tk.Frame(self, bg=DANGER if error else ACCENT, width=4).pack(
            side="left", fill="y"
        )
        self.copy = tk.Label(
            self,
            text=message,
            bg=RAISED,
            fg=TEXT,
            font=fonts.small,
            wraplength=410,
            justify="left",
            padx=16,
            pady=14,
        )
        self.copy.pack(side="left", fill="x", expand=True)
        self.place(relx=1, rely=1, x=-18, y=12, anchor="se")
        self.lift()
        self.motion.to(
            "entrance", 1, lambda t: self.place_configure(y=round(12 - 30 * t))
        )
        self.timer = self.after(6500 if error else 4000, self.destroy)
        self.bind("<Button-1>", lambda e: self.destroy())
        self.copy.bind("<Button-1>", lambda e: self.destroy())
        self.bind("<Destroy>", self._cleanup, add="+")

    def _cleanup(self, event):
        if event.widget is self:
            try:
                self.after_cancel(self.timer)
            except tk.TclError:
                pass
