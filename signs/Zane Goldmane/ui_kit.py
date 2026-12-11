"""Small Tkinter widget kit: design tokens, buttons, segmented control, stat row, line chart.

All colors come from the token tables below. Widgets do not use other colors.
The dark theme is the default. Theme.toggle() changes to the light theme.
"""
import tkinter as tk

DARK = {
    "bg": "#111214", "stage": "#0d0e10", "panel": "#16171a", "raised": "#1d1e22",
    "raised-2": "#24252a", "line": "#26272c", "line-strong": "#33343a",
    "text": "#e6e6e9", "text-2": "#b4b5bc", "muted": "#84868f", "faint": "#5d5f68",
    "accent": "#8f80f5", "accent-strong": "#a395ff", "accent-ink": "#0f0d1f",
    "accent-soft": "#29283d", "ok": "#5fc48a", "warn": "#e3b55b", "danger": "#ec6a6a",
    # Chart series colors (checked for color-blind separation on the dark surface).
    "series-1": "#338ced", "series-2": "#e76624", "series-3": "#00a888", "series-4": "#d28e05",
}
LIGHT = {
    "bg": "#f5f5f6", "stage": "#ececee", "panel": "#ffffff", "raised": "#f2f2f4",
    "raised-2": "#e9e9ec", "line": "#e4e4e8", "line-strong": "#d4d4da",
    "text": "#18181b", "text-2": "#3f4047", "muted": "#6b6d76", "faint": "#9a9ca4",
    "accent": "#6553d6", "accent-strong": "#5442c4", "accent-ink": "#ffffff",
    "accent-soft": "#eeecfa", "ok": "#2f9a5e", "warn": "#b7841f", "danger": "#cf4040",
    "series-1": "#257de0", "series-2": "#f47230", "series-3": "#00b894", "series-4": "#f2a600",
}

FONT_UI = ("Segoe UI", 9)
FONT_UI_BOLD = ("Segoe UI Semibold", 9)
FONT_SMALL = ("Segoe UI", 8)
FONT_TITLE = ("Segoe UI Semibold", 10)
FONT_MONO = ("Consolas", 9)
FONT_MONO_BIG = ("Consolas", 10)


class Theme:
    """Hold the active tokens and tell the widgets when the theme changes."""

    def __init__(self, name="dark"):
        self.name = name
        self.tokens = dict(DARK if name == "dark" else LIGHT)
        self._listeners = []

    def __getitem__(self, token):
        return self.tokens[token]

    def bind(self, restyle):
        """Register a function that applies the colors. Call it one time now."""
        self._listeners.append(restyle)
        restyle()

    def toggle(self):
        self.name = "light" if self.name == "dark" else "dark"
        self.tokens = dict(DARK if self.name == "dark" else LIGHT)
        for restyle in self._listeners:
            restyle()


class Panel(tk.Frame):
    """Frame that takes its background from a token."""

    def __init__(self, parent, theme, token="panel", **options):
        super().__init__(parent, bd=0, highlightthickness=0, **options)
        theme.bind(lambda: self.configure(bg=theme[token]))


class Line(tk.Frame):
    """1 px separator line."""

    def __init__(self, parent, theme, vertical=False):
        size = {"width": 1} if vertical else {"height": 1}
        super().__init__(parent, bd=0, highlightthickness=0, **size)
        theme.bind(lambda: self.configure(bg=theme["line"]))


class Text(tk.Label):
    """Label with token colors."""

    def __init__(self, parent, theme, text="", color="text", bg="panel", font=FONT_UI, **options):
        super().__init__(parent, text=text, font=font, bd=0, **options)
        theme.bind(lambda: self.configure(fg=theme[color], bg=theme[bg]))


class Button(tk.Label):
    """Flat button. kind is "primary", "outline" or "ghost"."""

    def __init__(self, parent, theme, text, command, kind="outline", bg="bg"):
        super().__init__(parent, text=text, font=FONT_UI_BOLD if kind == "primary" else FONT_UI,
                         padx=11, pady=5, bd=0, highlightthickness=1, cursor="hand2", takefocus=1)
        self.theme, self.kind, self.command, self.parent_bg = theme, kind, command, bg
        self.hover = False
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Button-1>", lambda e: self.invoke())
        self.bind("<Return>", lambda e: self.invoke())
        self.bind("<space>", lambda e: self.invoke())
        theme.bind(self.restyle)

    def invoke(self):
        self.focus_set()
        self.command()

    def _set_hover(self, value):
        self.hover = value
        self.restyle()

    def restyle(self):
        t = self.theme
        if self.kind == "primary":
            bg = t["accent-strong"] if self.hover else t["accent"]
            self.configure(bg=bg, fg=t["accent-ink"], highlightbackground=bg)
        elif self.kind == "outline":
            self.configure(bg=t[self.parent_bg], fg=t["text"],
                           highlightbackground=t["faint"] if self.hover else t["line-strong"])
        else:
            bg = t["raised"] if self.hover else t[self.parent_bg]
            self.configure(bg=bg, fg=t["text"] if self.hover else t["muted"],
                           highlightbackground=bg)
        self.configure(highlightcolor=t["accent"])   # Visible focus ring.


class Segmented(tk.Frame):
    """Segmented control: one active option in a row of options."""

    def __init__(self, parent, theme, options, value, command):
        super().__init__(parent, bd=0, highlightthickness=1, padx=2, pady=2)
        self.theme, self.value, self.command = theme, value, command
        self.items = {}
        for key, label in options:
            item = tk.Label(self, text=label, font=FONT_UI, padx=9, pady=3, bd=0,
                            highlightthickness=1, cursor="hand2", takefocus=1)
            item.pack(side="left", padx=1, fill="x", expand=True)
            item.bind("<Button-1>", lambda e, k=key: self.select(k))
            item.bind("<Return>", lambda e, k=key: self.select(k))
            item.bind("<space>", lambda e, k=key: self.select(k))
            self.items[key] = item
        theme.bind(self.restyle)

    def select(self, key, notify=True):
        self.value = key
        self.restyle()
        if notify:
            self.command(key)

    def restyle(self):
        t = self.theme
        self.configure(bg=t["raised"], highlightbackground=t["line"])
        for key, item in self.items.items():
            active = key == self.value
            item.configure(bg=t["panel"] if active else t["raised"],
                           fg=t["text"] if active else t["muted"],
                           highlightbackground=t["line-strong"] if active else t["raised"],
                           highlightcolor=t["accent"])


class StatRow(tk.Frame):
    """Row of cells. Each cell has a small label above a value."""

    def __init__(self, parent, theme, labels):
        super().__init__(parent, bd=0, highlightthickness=0)
        self.theme = theme
        self.cells, self.values, self.names, self.lines = [], [], [], []
        for index, label in enumerate(labels):
            if index:
                line = tk.Frame(self, width=1, bd=0)
                line.pack(side="left", fill="y")
                self.lines.append(line)
            cell = tk.Frame(self, bd=0, padx=10, pady=7)
            cell.pack(side="left", fill="both", expand=True)
            name = tk.Label(cell, text=label, font=FONT_SMALL, anchor="w", bd=0)
            name.pack(fill="x")
            value = tk.Label(cell, text="–", font=FONT_MONO_BIG, anchor="w", bd=0)
            value.pack(fill="x")
            self.cells.append(cell)
            self.names.append(name)
            self.values.append(value)
        theme.bind(self.restyle)

    def set(self, index, text):
        self.values[index].configure(text=text)

    def restyle(self):
        t = self.theme
        self.configure(bg=t["panel"])
        for line in self.lines:
            line.configure(bg=t["line"])
        for cell, name, value in zip(self.cells, self.names, self.values):
            cell.configure(bg=t["panel"])
            name.configure(bg=t["panel"], fg=t["faint"])
            value.configure(bg=t["panel"], fg=t["text"])


class LineChart(tk.Canvas):
    """Line chart on a canvas with one y axis.

    series is a list of dictionaries: name, token (color), points [(x, y), ...],
    and the optional keys "dots" (draw points only) and "width".
    """

    def __init__(self, parent, theme, height=180, y_label="", x_label="", bg="panel"):
        super().__init__(parent, height=height, bd=0, highlightthickness=0)
        self.theme, self.bg_token = theme, bg
        self.y_label, self.x_label = y_label, x_label
        self.series = []
        self.y_fixed = None
        self.bind("<Configure>", lambda e: self.redraw())
        theme.bind(self.redraw)

    def set_series(self, series, y_range=None):
        self.series = series
        self.y_fixed = y_range
        self.redraw()

    def redraw(self):
        t = self.theme
        self.configure(bg=t[self.bg_token])
        self.delete("all")
        width, height = self.winfo_width(), self.winfo_height()
        if width < 60 or height < 60:
            return
        left, right, top, bottom = 34, 10, 22, 22
        plot_w, plot_h = width - left - right, height - top - bottom
        points = [p for s in self.series for p in s["points"]]
        x_max = max([p[0] for p in points], default=1) or 1
        if self.y_fixed:
            y_min, y_max = self.y_fixed
        else:
            y_min, y_max = 0, max([p[1] for p in points], default=1) or 1
        y_span = (y_max - y_min) or 1

        def to_xy(x, y):
            return left + plot_w * x / x_max, top + plot_h * (1 - (y - y_min) / y_span)

        for share in (0, 0.5, 1):
            y = top + plot_h * (1 - share)
            self.create_line(left, y, width - right, y, fill=t["line"])
            value = y_min + y_span * share
            label = f"{value:.2f}" if y_span <= 2 else f"{value:.0f}"
            self.create_text(left - 5, y, text=label, anchor="e", fill=t["muted"], font=FONT_SMALL)
        self.create_text(width - right, height - 10, text=f"{x_max:g} {self.x_label}".strip(),
                         anchor="e", fill=t["muted"], font=FONT_SMALL)
        self.create_text(left, height - 10, text="0", anchor="w", fill=t["muted"],
                         font=FONT_SMALL)
        legend_x = left
        for s in self.series:
            color = t[s["token"]]
            if s.get("dots"):
                for x, y in s["points"]:
                    px, py = to_xy(x, min(max(y, y_min), y_max))
                    self.create_rectangle(px - 1, py - 1, px + 1, py + 1, fill=color, outline="")
            elif len(s["points"]) > 1:
                flat = [v for x, y in s["points"] for v in to_xy(x, min(max(y, y_min), y_max))]
                self.create_line(*flat, fill=color, width=s.get("width", 2))
            self.create_rectangle(legend_x, 8, legend_x + 10, 12, fill=color, outline="")
            label = self.create_text(legend_x + 14, 10, text=s["name"], anchor="w",
                                     fill=t["text-2"], font=FONT_SMALL)
            legend_x = self.bbox(label)[2] + 14
        if self.y_label:
            self.create_text(width - right, 10, text=self.y_label, anchor="e",
                             fill=t["faint"], font=FONT_SMALL)
