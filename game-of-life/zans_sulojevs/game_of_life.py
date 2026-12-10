"""Conway's Game of Life with a Tkinter interface.

Start the program with: python game_of_life.py
The simulation logic is in engine.py. This file has only the interface.
"""

from __future__ import annotations

import os
import sys
import time
import tkinter as tk
from collections import deque
from tkinter import filedialog, messagebox

from engine import (
    DEFAULT_HEIGHT,
    DEFAULT_WIDTH,
    PATTERNS,
    RULE_PRESETS,
    LifeEngine,
    Rule,
    cells_size,
    flip_cells,
    normalize_cells,
    rotate_cells,
)

# ---------------------------------------------------------------- tokens

# All colors of the interface are here. Other code uses the token names.
TOKENS = {
    "dark": {
        "bg": "#111214",
        "stage": "#0d0e10",
        "panel": "#16171a",
        "raised": "#1d1e22",
        "raised_2": "#24252a",
        "line": "#26272c",
        "line_strong": "#33343a",
        "text": "#e6e6e9",
        "text_2": "#b4b5bc",
        "muted": "#84868f",
        "faint": "#5d5f68",
        "accent": "#8f80f5",
        "accent_strong": "#a395ff",
        "accent_ink": "#0f0d1f",
        "ok": "#5fc48a",
        "warn": "#e3b55b",
        "danger": "#ec6a6a",
    },
    "light": {
        "bg": "#f5f5f6",
        "stage": "#ececee",
        "panel": "#ffffff",
        "raised": "#f2f2f4",
        "raised_2": "#e9e9ec",
        "line": "#e4e4e8",
        "line_strong": "#d4d4da",
        "text": "#18181b",
        "text_2": "#3f4047",
        "muted": "#6b6d76",
        "faint": "#9a9ca4",
        "accent": "#6553d6",
        "accent_strong": "#5442c4",
        "accent_ink": "#ffffff",
        "ok": "#2f9a5e",
        "warn": "#b7841f",
        "danger": "#cf4040",
    },
}

FONT_UI = ("Segoe UI", 9)
FONT_UI_BOLD = ("Segoe UI", 9, "bold")
FONT_TITLE = ("Segoe UI", 10, "bold")
FONT_SMALL = ("Segoe UI", 8)
FONT_MONO = ("Consolas", 10)
FONT_MONO_SMALL = ("Consolas", 8)

SPEED_MIN, SPEED_MAX, SPEED_DEFAULT = 1, 60, 12
DENSITY_MIN, DENSITY_MAX, DENSITY_DEFAULT = 5, 90, 25
GRAPH_POINTS = 240
DEFAULT_RULE = "B3/S23"
DEFAULT_PATTERN = "glider"

# A cell gets the next age color when it reaches one of these ages.
AGE_STEPS = {2: 1, 3: 2, 5: 3, 9: 4, 17: 5}
AGE_COLOR_COUNT = 6

TOOL_DRAW, TOOL_ERASE, TOOL_PATTERN = "draw", "erase", "pattern"


def mix(color, base, amount):
    """Blend `color` over `base`. Amount 1 gives `color`, 0 gives `base`."""
    color_value = int(color[1:], 16)
    base_value = int(base[1:], 16)
    parts = []
    for shift in (16, 8, 0):
        top = (color_value >> shift) & 255
        bottom = (base_value >> shift) & 255
        parts.append(round(bottom + (top - bottom) * amount))
    return "#%02x%02x%02x" % tuple(parts)


def rgb_bytes(color):
    """Return the three color bytes of a color in the form "#rrggbb"."""
    return bytes.fromhex(color[1:])


def age_color_index(age):
    """Return the index of the age color for a cell age (1 or more)."""
    return min(AGE_COLOR_COUNT - 1, (age - 1).bit_length())


def line_cells(start, end):
    """Return the cells on a straight line from `start` to `end`."""
    x, y = start
    end_x, end_y = end
    delta_x, delta_y = abs(end_x - x), -abs(end_y - y)
    step_x = 1 if x < end_x else -1
    step_y = 1 if y < end_y else -1
    error = delta_x + delta_y
    cells = []
    while True:
        cells.append((x, y))
        if (x, y) == (end_x, end_y):
            return cells
        double = 2 * error
        if double >= delta_y:
            error += delta_y
            x += step_x
        if double <= delta_x:
            error += delta_x
            y += step_y


class Theme:
    """The current color set. It recolors widgets when the theme changes."""

    def __init__(self, name="dark"):
        self.name = name
        self._bound = []
        self._listeners = []
        self._colors = {}
        self._load()

    def _load(self):
        colors = dict(TOKENS[self.name])
        # Tkinter has no transparent colors, so blend the soft accent here.
        colors["accent_soft"] = mix(colors["accent"], colors["panel"], 0.16)
        self._colors = colors

    def __getitem__(self, token):
        return self._colors[token]

    def bind(self, widget, **options):
        """Connect widget options to tokens, for example bg="panel"."""
        self._bound.append((widget, options))
        self._apply(widget, options)
        return widget

    def listen(self, callback):
        """Call `callback` after each theme change."""
        self._listeners.append(callback)

    def _apply(self, widget, options):
        widget.configure(
            **{option: self._colors[token] for option, token in options.items()}
        )

    def set(self, name):
        self.name = name
        self._load()
        for widget, options in self._bound:
            self._apply(widget, options)
        for callback in self._listeners:
            callback()


class UiContext:
    """Shared things that each widget needs: root, theme and pixel scale."""

    def __init__(self, root, theme):
        self.root = root
        self.theme = theme
        # Tk scales fonts for the screen. Scale pixel sizes the same way.
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96.0)

    def px(self, value):
        return max(1, round(value * self.scale))


# --------------------------------------------------------------- widgets

class FlatButton(tk.Label):
    """A flat button. The kind is "primary", "outline" or "ghost"."""

    def __init__(self, parent, ui, text, command, kind="outline",
                 surface="bg", width=0):
        primary = kind == "primary"
        super().__init__(
            parent, text=text, width=width, bd=0, cursor="hand2", takefocus=1,
            font=FONT_UI_BOLD if primary else FONT_UI,
            padx=ui.px(12 if primary else 10), pady=ui.px(5),
            highlightthickness=1,
        )
        self._theme = ui.theme
        self._command = command
        self._kind = kind
        self._surface = surface
        self._hover = False
        self.bind("<Enter>", lambda event: self._set_hover(True))
        self.bind("<Leave>", lambda event: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Return>", self._on_key)
        self.bind("<space>", self._on_key)
        ui.theme.listen(self.refresh)
        self.refresh()

    def refresh(self):
        theme = self._theme
        if self._kind == "primary":
            fill = theme["accent_strong" if self._hover else "accent"]
            ink, border, focus = theme["accent_ink"], fill, theme["text"]
        elif self._kind == "outline":
            fill, ink = theme[self._surface], theme["text"]
            border = theme["faint" if self._hover else "line_strong"]
            focus = theme["accent"]
        else:
            fill = theme["raised" if self._hover else self._surface]
            ink = theme["text" if self._hover else "muted"]
            border, focus = fill, theme["accent"]
        self.configure(bg=fill, fg=ink, highlightbackground=border,
                       highlightcolor=focus)

    def invoke(self):
        self._command()

    def _set_hover(self, value):
        self._hover = value
        self.refresh()

    def _on_release(self, event):
        if 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self._command()

    def _on_key(self, event):
        self._command()
        return "break"


class Chevron(tk.Canvas):
    """A small arrow that points down or to the right."""

    def __init__(self, parent, ui, surface, direction="down"):
        self._size = ui.px(10)
        super().__init__(parent, width=self._size, height=self._size, bd=0,
                         highlightthickness=0)
        self._theme = ui.theme
        self._surface = surface
        self._direction = direction
        self._width = ui.px(1.5)
        ui.theme.listen(self.refresh)
        self.refresh()

    def set_direction(self, direction):
        self._direction = direction
        self.refresh()

    def refresh(self):
        size = self._size
        near, middle, far = size * 0.2, size * 0.5, size * 0.8
        low, high = size * 0.33, size * 0.67
        if self._direction == "down":
            points = (near, low, middle, high, far, low)
        else:
            points = (low, near, high, middle, low, far)
        self.configure(bg=self._theme[self._surface])
        self.delete("all")
        self.create_line(*points, fill=self._theme["muted"], width=self._width,
                         capstyle="round", joinstyle="round")


class Segmented(tk.Frame):
    """A row of options where one option is active."""

    def __init__(self, parent, ui, options, value, command):
        super().__init__(parent, bd=0, highlightthickness=1,
                         padx=ui.px(2), pady=ui.px(2))
        self._theme = ui.theme
        self._command = command
        self._value = value
        self._buttons = {}
        for index, (option, text) in enumerate(options):
            button = tk.Label(self, text=text, font=FONT_UI, bd=0,
                              pady=ui.px(3), cursor="hand2", takefocus=1,
                              highlightthickness=1)
            button.grid(row=0, column=index, sticky="ew",
                        padx=(ui.px(2) if index else 0, 0))
            self.columnconfigure(index, weight=1, uniform="segment")
            button.bind("<Button-1>", lambda event, o=option: self._pick(o))
            button.bind("<Return>", lambda event, o=option: self._pick(o))
            button.bind("<space>", lambda event, o=option: self._pick(o))
            self._buttons[option] = button
        ui.theme.listen(self.refresh)
        self.refresh()

    def get(self):
        return self._value

    def set(self, value):
        """Show a value. This does not call the command."""
        self._value = value
        self.refresh()

    def _pick(self, option):
        self.set(option)
        self._command(option)
        return "break"

    def refresh(self):
        theme = self._theme
        self.configure(bg=theme["raised"], highlightbackground=theme["line"],
                       highlightcolor=theme["line"])
        for option, button in self._buttons.items():
            if option == self._value:
                button.configure(bg=theme["panel"], fg=theme["text"],
                                 highlightbackground=theme["line_strong"])
            else:
                button.configure(bg=theme["raised"], fg=theme["muted"],
                                 highlightbackground=theme["raised"])
            button.configure(highlightcolor=theme["accent"])


class SwitchRow(tk.Frame):
    """A label with an on/off switch at the right side."""

    def __init__(self, parent, ui, text, value, command, surface="panel"):
        super().__init__(parent, bd=0)
        self._theme = ui.theme
        self._command = command
        self._value = bool(value)
        self._surface = surface
        self._track_w, self._track_h = ui.px(28), ui.px(16)
        self._knob = ui.px(10)
        self._label = tk.Label(self, text=text, font=FONT_UI, anchor="w", bd=0,
                               cursor="hand2")
        self._label.pack(side="left", fill="x", expand=True)
        self._canvas = tk.Canvas(self, width=self._track_w, height=self._track_h,
                                 bd=0, highlightthickness=1, cursor="hand2",
                                 takefocus=1)
        self._canvas.pack(side="right")
        for widget in (self._label, self._canvas):
            widget.bind("<Button-1>", self._toggle)
        self._canvas.bind("<Return>", self._toggle)
        self._canvas.bind("<space>", self._toggle)
        ui.theme.listen(self.refresh)
        self.refresh()

    def get(self):
        return self._value

    def set(self, value):
        """Show a value. This does not call the command."""
        self._value = bool(value)
        self.refresh()

    def _toggle(self, event=None):
        self.set(not self._value)
        self._command(self._value)
        return "break"

    def refresh(self):
        theme = self._theme
        surface = theme[self._surface]
        self.configure(bg=surface)
        self._label.configure(bg=surface, fg=theme["text_2"])
        canvas = self._canvas
        canvas.configure(bg=surface, highlightbackground=surface,
                         highlightcolor=theme["accent"])
        canvas.delete("all")
        # A thick line with round ends gives the pill shape.
        offset = int(canvas["highlightthickness"])
        width, height = self._track_w, self._track_h
        middle = offset + height / 2
        left, right = offset + height / 2, offset + width - height / 2
        if self._value:
            border, fill, knob = theme["accent"], theme["accent"], theme["accent_ink"]
            knob_x = right
        else:
            border, fill, knob = theme["line_strong"], theme["raised_2"], theme["muted"]
            knob_x = left
        canvas.create_line(left, middle, right, middle, fill=border,
                           width=height, capstyle="round")
        canvas.create_line(left, middle, right, middle, fill=fill,
                           width=height - 2, capstyle="round")
        radius = self._knob / 2
        canvas.create_oval(knob_x - radius, middle - radius, knob_x + radius,
                           middle + radius, fill=knob, width=0)


class Slider(tk.Canvas):
    """A slider for whole numbers. The part before the thumb has the accent."""

    def __init__(self, parent, ui, minimum, maximum, value, command,
                 surface="panel"):
        self._pad = ui.px(8)
        self._track = ui.px(4)
        self._radius = ui.px(6)
        super().__init__(parent, height=ui.px(20), width=ui.px(120), bd=0,
                         highlightthickness=1, cursor="hand2", takefocus=1)
        self._theme = ui.theme
        self._surface = surface
        self._minimum, self._maximum = minimum, maximum
        self._value = value
        self._command = command
        self.bind("<Configure>", lambda event: self.refresh())
        self.bind("<Button-1>", self._on_pointer)
        self.bind("<B1-Motion>", self._on_pointer)
        self.bind("<Left>", lambda event: self._nudge(-1))
        self.bind("<Right>", lambda event: self._nudge(1))
        ui.theme.listen(self.refresh)
        self.refresh()

    def get(self):
        return self._value

    def set(self, value):
        """Show a value. This does not call the command."""
        self._value = max(self._minimum, min(self._maximum, int(value)))
        self.refresh()

    def _change(self, value):
        value = max(self._minimum, min(self._maximum, int(value)))
        if value != self._value:
            self.set(value)
            self._command(value)

    def _nudge(self, amount):
        self._change(self._value + amount)
        return "break"

    def _on_pointer(self, event):
        self.focus_set()
        span = max(1, self.winfo_width() - 2 * self._pad)
        part = (event.x - self._pad) / span
        self._change(round(self._minimum + part * (self._maximum - self._minimum)))

    def refresh(self):
        theme = self._theme
        surface = theme[self._surface]
        self.configure(bg=surface, highlightbackground=surface,
                       highlightcolor=theme["accent"])
        self.delete("all")
        width = max(self.winfo_width(), 2 * self._pad + 1)
        middle = self.winfo_height() / 2
        part = (self._value - self._minimum) / (self._maximum - self._minimum)
        thumb_x = self._pad + part * (width - 2 * self._pad)
        self.create_line(self._pad, middle, width - self._pad, middle,
                         fill=theme["raised_2"], width=self._track,
                         capstyle="round")
        self.create_line(self._pad, middle, thumb_x, middle,
                         fill=theme["accent"], width=self._track,
                         capstyle="round")
        radius = self._radius
        self.create_oval(thumb_x - radius, middle - radius, thumb_x + radius,
                         middle + radius, fill=theme["text"],
                         outline=theme["line_strong"], width=1)


class Select(tk.Frame):
    """A field that opens a menu with options."""

    def __init__(self, parent, ui, options, value, command):
        super().__init__(parent, bd=0, highlightthickness=1, cursor="hand2",
                         takefocus=1)
        self._theme = ui.theme
        self._command = command
        self._labels = dict(options)
        self._value = value
        self._hover = False
        self._label = tk.Label(self, anchor="w", font=FONT_UI, bd=0,
                               padx=ui.px(8), pady=ui.px(5))
        self._label.pack(side="left", fill="x", expand=True)
        self._chevron = Chevron(self, ui, "bg")
        self._chevron.pack(side="right", padx=(0, ui.px(8)))
        self._menu = tk.Menu(self, tearoff=0, bd=0, font=FONT_UI,
                             activeborderwidth=0, relief="flat")
        for option, text in options:
            self._menu.add_command(
                label=text, command=lambda o=option: self._pick(o)
            )
        for widget in (self, self._label, self._chevron):
            widget.bind("<Button-1>", self.open)
            widget.bind("<Enter>", lambda event: self._set_hover(True))
            widget.bind("<Leave>", lambda event: self._set_hover(False))
        self.bind("<Return>", self.open)
        self.bind("<space>", self.open)
        ui.theme.listen(self.refresh)
        self.set(value)

    def get(self):
        return self._value

    def set(self, value, text=None):
        """Show a value. This does not call the command.

        Give `text` to show a value that is not in the menu.
        """
        self._value = value
        self._label.configure(text=text or self._labels.get(value, str(value)))
        self.refresh()

    def choose(self, value):
        """Select a menu option and call the command."""
        self._pick(value)

    def open(self, event=None):
        self.focus_set()
        self._menu.tk_popup(self.winfo_rootx(),
                            self.winfo_rooty() + self.winfo_height())
        return "break"

    def _pick(self, option):
        self.set(option)
        self._command(option)

    def _set_hover(self, value):
        self._hover = value
        self.refresh()

    def refresh(self):
        theme = self._theme
        self.configure(
            bg=theme["bg"],
            highlightbackground=theme["line_strong" if self._hover else "line"],
            highlightcolor=theme["accent"],
        )
        self._label.configure(bg=theme["bg"], fg=theme["text"])
        self._menu.configure(bg=theme["panel"], fg=theme["text"],
                             activebackground=theme["raised"],
                             activeforeground=theme["text"])


class TextField(tk.Frame):
    """A one-line text field with a border that shows focus and errors."""

    def __init__(self, parent, ui, text, on_commit, on_enter=None):
        """Make the field.

        `on_commit` gets the text and returns True if the text is good.
        `on_enter` runs after a good commit with the Enter key.
        """
        super().__init__(parent, bd=0, highlightthickness=1)
        self._theme = ui.theme
        self._on_commit = on_commit
        self._on_enter = on_enter
        self._error = False
        self._focus = False
        self.entry = tk.Entry(self, font=FONT_MONO, bd=0, relief="flat",
                              highlightthickness=0, insertwidth=1)
        self.entry.pack(fill="x", padx=ui.px(8), pady=ui.px(5))
        self.entry.insert(0, text)
        self._committed = text
        self.entry.bind("<Return>", self._on_return)
        self.entry.bind("<Escape>", lambda event: self.set(self._committed))
        self.entry.bind("<FocusIn>", lambda event: self._set_focus(True))
        self.entry.bind("<FocusOut>", self._on_focus_out)
        ui.theme.listen(self.refresh)
        self.refresh()

    def get(self):
        return self.entry.get()

    def set(self, text):
        self._committed = text
        self.entry.delete(0, "end")
        self.entry.insert(0, text)
        self.set_error(False)

    def set_error(self, value):
        self._error = value
        self.refresh()

    def _on_return(self, event):
        if self._on_commit(self.entry.get()) and self._on_enter:
            self._on_enter()

    def _set_focus(self, value):
        self._focus = value
        self.refresh()

    def _on_focus_out(self, event):
        self._set_focus(False)
        if self.entry.get() != self._committed:
            self._on_commit(self.entry.get())

    def refresh(self):
        theme = self._theme
        if self._error:
            border = theme["danger"]
        elif self._focus:
            border = theme["accent"]
        else:
            border = theme["line"]
        self.configure(bg=theme["bg"], highlightbackground=border,
                       highlightcolor=border)
        self.entry.configure(
            bg=theme["bg"], fg=theme["text"], insertbackground=theme["text"],
            selectbackground=theme["accent_soft"],
            selectforeground=theme["text"],
        )


class Section(tk.Frame):
    """A part of the side panel that the user can open and close."""

    def __init__(self, parent, ui, title, opened=True):
        super().__init__(parent, bd=0)
        theme = ui.theme
        theme.bind(self, bg="panel")
        self._opened = opened
        self._value = ""
        self._header = tk.Frame(self, bd=0, cursor="hand2", takefocus=1,
                                highlightthickness=1)
        theme.bind(self._header, bg="panel", highlightbackground="panel",
                   highlightcolor="accent")
        self._header.pack(fill="x")
        title_label = tk.Label(self._header, text=title, font=FONT_UI_BOLD,
                               bd=0, anchor="w")
        theme.bind(title_label, bg="panel", fg="text")
        title_label.pack(side="left", padx=(ui.px(13), ui.px(8)), pady=ui.px(11))
        self._value_label = tk.Label(self._header, font=FONT_UI, bd=0, anchor="w")
        theme.bind(self._value_label, bg="panel", fg="faint")
        self._value_label.pack(side="left", fill="x", expand=True)
        self._chevron = Chevron(self._header, ui, "panel")
        self._chevron.pack(side="right", padx=(0, ui.px(10)))
        self.body = tk.Frame(self, bd=0, padx=ui.px(14))
        theme.bind(self.body, bg="panel")
        self._line = tk.Frame(self, height=1, bd=0)
        theme.bind(self._line, bg="line")
        self._line.pack(fill="x", side="bottom")
        for widget in (self._header, title_label, self._value_label, self._chevron):
            widget.bind("<Button-1>", self.toggle)
        self._header.bind("<Return>", self.toggle)
        self._header.bind("<space>", self.toggle)
        self._show()

    @property
    def opened(self):
        return self._opened

    def set_value(self, text):
        """Set the short text that a closed section shows after its title."""
        self._value = text
        self._show()

    def toggle(self, event=None):
        self._opened = not self._opened
        self._show()
        return "break"

    def _show(self):
        if self._opened:
            self.body.pack(fill="x", after=self._header)
        else:
            self.body.pack_forget()
        self._value_label.configure(text="" if self._opened else self._value)
        self._chevron.set_direction("down" if self._opened else "right")


class ScrollArea(tk.Frame):
    """A frame that scrolls up and down. Put the widgets in `content`."""

    def __init__(self, parent, ui, surface="panel"):
        super().__init__(parent, bd=0)
        self._theme = ui.theme
        theme = ui.theme
        theme.bind(self, bg=surface)
        self._bar = tk.Canvas(self, width=ui.px(6), bd=0, highlightthickness=0)
        theme.bind(self._bar, bg=surface)
        self._bar.pack(side="right", fill="y")
        self._canvas = tk.Canvas(self, bd=0, highlightthickness=0,
                                 yscrollcommand=self._on_view)
        theme.bind(self._canvas, bg=surface)
        self._canvas.pack(side="left", fill="both", expand=True)
        self.content = tk.Frame(self._canvas, bd=0)
        theme.bind(self.content, bg=surface)
        self._window = self._canvas.create_window(0, 0, anchor="nw",
                                                  window=self.content)
        self._view = (0.0, 1.0)
        self.content.bind("<Configure>", self._on_content)
        self._canvas.bind("<Configure>", self._on_canvas)
        self._bar.bind("<Configure>", lambda event: self._draw_bar())
        self._bar.bind("<Button-1>", self._on_bar)
        self._bar.bind("<B1-Motion>", self._on_bar)
        theme.listen(self._draw_bar)

    def contains(self, widget):
        """Return True if the widget is inside this area."""
        return widget is not None and str(widget).startswith(str(self))

    def scroll(self, units):
        if self._view != (0.0, 1.0):
            self._canvas.yview_scroll(units, "units")

    def _on_content(self, event):
        self._canvas.configure(scrollregion=(0, 0, event.width, event.height))

    def _on_canvas(self, event):
        self._canvas.itemconfigure(self._window, width=event.width)

    def _on_view(self, first, last):
        self._view = (float(first), float(last))
        self._draw_bar()

    def _on_bar(self, event):
        first, last = self._view
        height = max(1, self._bar.winfo_height())
        self._canvas.yview_moveto(event.y / height - (last - first) / 2)

    def _draw_bar(self):
        self._bar.delete("all")
        first, last = self._view
        if first <= 0.0 and last >= 1.0:
            return
        height = self._bar.winfo_height()
        width = self._bar.winfo_width()
        self._bar.create_rectangle(1, first * height, width - 1, last * height,
                                   fill=self._theme["line_strong"], width=0)


# ------------------------------------------------------------------- app

class LifeApp:
    """The main window: top bar, stage in the center, side panel at the right."""

    def __init__(self, root, width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT):
        self.root = root
        self.theme = Theme("dark")
        self.ui = UiContext(root, self.theme)
        self.px = self.ui.px
        self.engine = LifeEngine(width, height)

        self.running = False
        self.speed = SPEED_DEFAULT
        self.density = DENSITY_DEFAULT
        self.tool = TOOL_DRAW
        self.age_colors = True
        self.show_grid = True
        self.pattern_key = DEFAULT_PATTERN
        self.pattern_cells = normalize_cells(PATTERNS[DEFAULT_PATTERN].cells())
        self.history = deque(maxlen=GRAPH_POINTS)
        self.file_path = None

        self._job = None
        self._resize_job = None
        self._last_tick = None
        self._rate = None
        self._palette = []
        self._cell_size = 1
        self._gap = 0
        self._origin = (0, 0)
        self._image = None
        self._rows = []
        self._blocks = []
        self._dirty = set()
        self._chunks = []
        self._dead_chunk = b""
        self._gap_row = b""
        self._last_cell = None
        self._ghost_cell = None
        self._status = ("", "faint")
        self._rule_bad = False

        root.title("Dzīvības spēle")
        window_w = min(self.px(1280), root.winfo_screenwidth() - self.px(60))
        window_h = min(self.px(760), root.winfo_screenheight() - self.px(110))
        root.geometry(f"{window_w}x{window_h}")
        root.minsize(min(self.px(820), window_w), min(self.px(560), window_h))
        self.theme.bind(root, bg="bg")
        root.rowconfigure(2, weight=1)
        root.columnconfigure(0, weight=1)

        self._build_top_bar()
        self._build_body()
        self._bind_keys()
        self.theme.listen(self._on_theme)
        self._on_theme()
        self._seed_demo()
        self.set_status("Atstarpes taustiņš palaiž un aptur simulāciju.")
        root.protocol("WM_DELETE_WINDOW", self.close)

    # -- small helpers

    def _label(self, parent, text, color="text_2", font=FONT_UI,
               surface="panel", **options):
        label = tk.Label(parent, text=text, font=font, bd=0, anchor="w",
                         **options)
        return self.theme.bind(label, bg=surface, fg=color)

    def _line(self, parent, vertical=False):
        if vertical:
            line = tk.Frame(parent, width=1, bd=0)
        else:
            line = tk.Frame(parent, height=1, bd=0)
        return self.theme.bind(line, bg="line")

    def _hint(self, parent, text):
        hint = self._label(parent, text, "faint", FONT_SMALL, justify="left",
                           wraplength=self.px(250))
        hint.pack(fill="x", pady=(self.px(6), 0))
        return hint

    # -- layout

    def _build_top_bar(self):
        px = self.px
        bar = tk.Frame(self.root, height=px(48), bd=0)
        self.theme.bind(bar, bg="bg")
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_propagate(False)
        bar.rowconfigure(0, weight=1)
        bar.columnconfigure(0, weight=1, uniform="side")
        bar.columnconfigure(2, weight=1, uniform="side")
        self._line(self.root).grid(row=1, column=0, sticky="ew")

        left = tk.Frame(bar, bd=0)
        self.theme.bind(left, bg="bg")
        left.grid(row=0, column=0, sticky="w", padx=px(16))
        self._label(left, "Dzīvības spēle", "text", FONT_TITLE, "bg").pack(side="left")
        self.file_label = self._label(left, "nesaglabāts", "muted", FONT_UI, "bg")
        self.file_label.pack(side="left", padx=(px(12), 0))

        center = tk.Frame(bar, bd=0)
        self.theme.bind(center, bg="bg")
        center.grid(row=0, column=1)
        self.run_button = FlatButton(center, self.ui, "Palaist", self.toggle_run,
                                     kind="primary", width=8)
        self.run_button.pack(side="left")
        for text, command in (("Solis", self.step_once),
                              ("Nejauši", self.random_fill),
                              ("Notīrīt", self.clear)):
            FlatButton(center, self.ui, text, command).pack(
                side="left", padx=(px(8), 0)
            )

        right = tk.Frame(bar, bd=0)
        self.theme.bind(right, bg="bg")
        right.grid(row=0, column=2, sticky="e", padx=px(16))
        self.theme_button = FlatButton(right, self.ui, "Gaišā tēma",
                                       self.toggle_theme, kind="ghost", width=11)
        self.theme_button.pack(side="left")
        FlatButton(right, self.ui, "Atvērt", self.on_open).pack(
            side="left", padx=(px(8), 0)
        )
        FlatButton(right, self.ui, "Saglabāt", self.on_save).pack(
            side="left", padx=(px(8), 0)
        )

    def _build_body(self):
        px = self.px
        body = tk.Frame(self.root, bd=0)
        self.theme.bind(body, bg="stage")
        body.grid(row=2, column=0, sticky="nsew")
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)

        self.stage = tk.Canvas(body, bd=0, highlightthickness=0, takefocus=1,
                               cursor="crosshair")
        self.theme.bind(self.stage, bg="stage")
        self.stage.grid(row=0, column=0, sticky="nsew")
        self._stage_path = str(self.stage)
        self.stage.bind("<Configure>", self._on_stage_resize)
        self.stage.bind("<Button-1>", lambda event: self._on_press(event, True))
        self.stage.bind("<B1-Motion>", lambda event: self._on_drag(event, True))
        self.stage.bind("<Button-3>", lambda event: self._on_press(event, False))
        self.stage.bind("<B3-Motion>", lambda event: self._on_drag(event, False))
        self.stage.bind("<ButtonRelease-1>", self._on_release)
        self.stage.bind("<ButtonRelease-3>", self._on_release)
        self.stage.bind("<Motion>", self._on_hover)
        self.stage.bind("<Leave>", lambda event: self._set_ghost(None))

        self._line(body, vertical=True).grid(row=0, column=1, sticky="ns")

        panel = tk.Frame(body, width=px(288), bd=0)
        self.theme.bind(panel, bg="panel")
        panel.grid(row=0, column=2, sticky="ns")
        panel.pack_propagate(False)

        self._build_stats(panel)
        self._line(panel).pack(fill="x")
        self._build_footer(panel)
        self._line(panel).pack(fill="x", side="bottom")
        self._build_graph(panel)
        self._line(panel).pack(fill="x", side="bottom")

        self.scroll_area = ScrollArea(panel, self.ui)
        self.scroll_area.pack(fill="both", expand=True)
        sections = self.scroll_area.content
        self._build_simulation_section(sections)
        self._build_draw_section(sections)
        self._build_rule_section(sections)
        self._build_look_section(sections)

    def _build_stats(self, parent):
        px = self.px
        row = tk.Frame(parent, bd=0)
        self.theme.bind(row, bg="panel")
        row.pack(fill="x")
        self._stats = {}
        names = (("generation", "Paaudze"), ("population", "Dzīvās šūnas"),
                 ("rate", "Ātrums"))
        for index, (key, text) in enumerate(names):
            if index:
                self._line(row, vertical=True).grid(row=0, column=2 * index - 1,
                                                    sticky="ns")
            cell = tk.Frame(row, bd=0, padx=px(10), pady=px(7))
            self.theme.bind(cell, bg="panel")
            cell.grid(row=0, column=2 * index, sticky="nsew")
            row.columnconfigure(2 * index, weight=1, uniform="stat")
            self._label(cell, text, "faint", FONT_SMALL).pack(fill="x")
            value = self._label(cell, "0", "text", FONT_MONO)
            value.pack(fill="x")
            self._stats[key] = value

    def _slider_field(self, parent, text, minimum, maximum, value, command):
        """Make a label, a number and a slider. Return slider and number."""
        px = self.px
        head = tk.Frame(parent, bd=0)
        self.theme.bind(head, bg="panel")
        head.pack(fill="x", pady=(0, px(2)))
        self._label(head, text).pack(side="left")
        number = self._label(head, "", "text", FONT_MONO)
        number.pack(side="right")
        slider = Slider(parent, self.ui, minimum, maximum, value, command)
        slider.pack(fill="x", pady=(0, px(10)))
        return slider, number

    def _build_simulation_section(self, parent):
        section = Section(parent, self.ui, "Simulācija")
        section.pack(fill="x")
        body = section.body
        self.speed_slider, self.speed_number = self._slider_field(
            body, "Ātrums (paaudzes sekundē)", SPEED_MIN, SPEED_MAX,
            self.speed, self.set_speed,
        )
        self.density_slider, self.density_number = self._slider_field(
            body, "Nejaušās aizpildes blīvums", DENSITY_MIN, DENSITY_MAX,
            self.density, self.set_density,
        )
        self.wrap_switch = SwitchRow(body, self.ui, "Savienotas malas",
                                     self.engine.wrap, self.set_wrap)
        self.wrap_switch.pack(fill="x")
        self._hint(body, "Šūnas, kas iziet pa vienu malu, atgriežas pa pretējo.")
        self._spacer(body)
        self.simulation_section = section

    def _spacer(self, parent, height=12):
        spacer = tk.Frame(parent, height=self.px(height), bd=0)
        self.theme.bind(spacer, bg="panel")
        spacer.pack(fill="x")

    def _build_draw_section(self, parent):
        px = self.px
        section = Section(parent, self.ui, "Zīmēšana un figūras")
        section.pack(fill="x")
        body = section.body
        self.tool_control = Segmented(
            body, self.ui,
            ((TOOL_DRAW, "Zīmēt"), (TOOL_ERASE, "Dzēst"), (TOOL_PATTERN, "Figūra")),
            self.tool, self.set_tool,
        )
        self.tool_control.pack(fill="x", pady=(0, px(10)))
        self._label(body, "Gatavā figūra").pack(fill="x", pady=(0, px(6)))
        self.pattern_select = Select(
            body, self.ui,
            [(key, pattern.name) for key, pattern in PATTERNS.items()],
            self.pattern_key, self.select_pattern,
        )
        self.pattern_select.pack(fill="x", pady=(0, px(8)))

        row = tk.Frame(body, bd=0)
        self.theme.bind(row, bg="panel")
        row.pack(fill="x")
        buttons = tk.Frame(row, bd=0)
        self.theme.bind(buttons, bg="panel")
        buttons.pack(side="right", padx=(px(8), 0))
        FlatButton(buttons, self.ui, "Pagriezt", self.rotate_pattern,
                   surface="panel", width=8).pack(pady=(0, px(6)))
        FlatButton(buttons, self.ui, "Spoguļot", self.flip_pattern,
                   surface="panel", width=8).pack()
        self.preview = tk.Canvas(row, height=px(64), width=px(120), bd=0,
                                 highlightthickness=1)
        self.theme.bind(self.preview, bg="bg", highlightbackground="line",
                        highlightcolor="line")
        self.preview.pack(side="left", fill="both", expand=True)
        self.preview.bind("<Configure>", lambda event: self._draw_preview())
        self._hint(body, "Kreisā peles poga zīmē, labā poga dzēš. "
                         "Figūru novieto ar klikšķi uz laukuma.")
        self._spacer(body)
        self.draw_section = section

    def _build_rule_section(self, parent):
        px = self.px
        section = Section(parent, self.ui, "Noteikumi", opened=False)
        section.pack(fill="x")
        body = section.body
        self._label(body, "Gatavie noteikumi").pack(fill="x", pady=(0, px(6)))
        self.rule_select = Select(
            body, self.ui,
            [(rule, f"{name} · {rule}") for name, rule in RULE_PRESETS],
            DEFAULT_RULE, self.apply_rule,
        )
        self.rule_select.pack(fill="x", pady=(0, px(10)))
        self._label(body, "Savs noteikums").pack(fill="x", pady=(0, px(6)))
        self.rule_field = TextField(body, self.ui, DEFAULT_RULE,
                                    self.apply_rule, self.stage.focus_set)
        self.rule_field.pack(fill="x")
        self.rule_hint = self._hint(body, "")
        self._spacer(body)
        self.rule_section = section

    def _build_look_section(self, parent):
        px = self.px
        section = Section(parent, self.ui, "Izskats", opened=False)
        section.pack(fill="x")
        body = section.body
        self.age_switch = SwitchRow(body, self.ui, "Krāsa pēc vecuma",
                                    self.age_colors, self.set_age_colors)
        self.age_switch.pack(fill="x", pady=(0, px(8)))
        self.legend = tk.Canvas(body, height=px(10), bd=0, highlightthickness=0)
        self.theme.bind(self.legend, bg="panel")
        self.legend.pack(fill="x")
        self.legend.bind("<Configure>", lambda event: self._draw_legend())
        ends = tk.Frame(body, bd=0)
        self.theme.bind(ends, bg="panel")
        ends.pack(fill="x", pady=(px(3), px(10)))
        self._label(ends, "jauna šūna", "faint", FONT_SMALL).pack(side="left")
        self._label(ends, "veca šūna", "faint", FONT_SMALL).pack(side="right")
        self.grid_switch = SwitchRow(body, self.ui, "Režģa līnijas",
                                     self.show_grid, self.set_show_grid)
        self.grid_switch.pack(fill="x")
        self._spacer(body)
        self.look_section = section

    def _build_graph(self, parent):
        px = self.px
        block = tk.Frame(parent, bd=0, padx=px(14), pady=px(10))
        self.theme.bind(block, bg="panel")
        block.pack(fill="x", side="bottom")
        head = tk.Frame(block, bd=0)
        self.theme.bind(head, bg="panel")
        head.pack(fill="x", pady=(0, px(6)))
        self._label(head, "Populācija", "text", FONT_UI_BOLD).pack(side="left")
        self.graph_max = self._label(head, "", "faint", FONT_MONO_SMALL)
        self.graph_max.pack(side="right")
        self.graph = tk.Canvas(block, height=px(64), bd=0, highlightthickness=1)
        self.theme.bind(self.graph, bg="bg", highlightbackground="line",
                        highlightcolor="line")
        self.graph.pack(fill="x")
        self.graph.bind("<Configure>", lambda event: self._draw_graph())

    def _build_footer(self, parent):
        px = self.px
        footer = tk.Frame(parent, bd=0, padx=px(8), pady=px(6))
        self.theme.bind(footer, bg="panel")
        footer.pack(fill="x", side="bottom")
        FlatButton(footer, self.ui, "Atiestatīt", self.reset_defaults,
                   kind="ghost", surface="panel").pack(side="left")
        self.status_label = tk.Label(footer, font=FONT_SMALL, bd=0, anchor="e",
                                     justify="right", wraplength=px(180))
        self.status_label.pack(side="right", fill="x", expand=True)

    def _bind_keys(self):
        self.root.bind("<Key>", self._on_key)
        self.root.bind_all("<Button-1>", self._on_any_click, add="+")
        self.root.bind_all("<MouseWheel>", self._on_wheel)
        self.root.bind_all("<Button-4>", self._on_wheel)
        self.root.bind_all("<Button-5>", self._on_wheel)

    # -- theme

    def _on_theme(self):
        theme = self.theme
        old = mix(theme["accent"], theme["stage"], 0.45)
        self._palette = [
            theme["text"],
            mix(theme["text"], theme["accent_strong"], 0.5),
            theme["accent_strong"],
            theme["accent"],
            mix(theme["accent"], old, 0.5),
            old,
        ]
        self.theme_button.configure(
            text="Gaišā tēma" if theme.name == "dark" else "Tumšā tēma"
        )
        self.set_status(*self._status)
        self._refresh_rule_hint()
        self._set_title_bar()
        self._redraw_stage()
        self._draw_preview()
        self._draw_legend()
        self._draw_graph()

    def _set_title_bar(self):
        """Ask Windows for a dark or light title bar. Do nothing elsewhere."""
        if sys.platform != "win32":
            return
        try:
            import ctypes
            from ctypes import wintypes

            self.root.update_idletasks()
            handle = ctypes.windll.user32.GetParent(self.root.winfo_id())
            value = ctypes.c_int(1 if self.theme.name == "dark" else 0)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                wintypes.HWND(handle), 20, ctypes.byref(value),
                ctypes.sizeof(value),
            )
        except (AttributeError, OSError, ValueError, tk.TclError):
            pass

    def toggle_theme(self):
        self.theme.set("light" if self.theme.name == "dark" else "dark")

    def set_status(self, text, tone="faint"):
        """Show a short message in the footer. The tone is a token name."""
        self._status = (text, tone)
        self.status_label.configure(text=text, bg=self.theme["panel"],
                                    fg=self.theme[tone])

    # -- stage

    def _on_stage_resize(self, event):
        if self._resize_job is None:
            self._resize_job = self.root.after_idle(self._finish_resize)

    def _finish_resize(self):
        self._resize_job = None
        self._redraw_stage()

    def _cell_chunk(self, age):
        """Return the pixel bytes of one live cell with the given age."""
        if self.age_colors:
            return self._chunks[age_color_index(age)]
        return self._chunks[0]

    def _redraw_stage(self):
        """Draw the full grid again. Use this after a large change.

        The grid is one image, because many canvas items are slow.
        Each cell is a small piece of pixel bytes in `_rows`.
        """
        stage = self.stage
        engine = self.engine
        theme = self.theme
        stage.delete("all")
        self._ghost_cell = None
        margin = self.px(12)
        size = max(1, min((stage.winfo_width() - 2 * margin) // engine.width,
                          (stage.winfo_height() - 2 * margin) // engine.height))
        board_w, board_h = size * engine.width, size * engine.height
        left = max(0, (stage.winfo_width() - board_w) // 2)
        top = max(0, (stage.winfo_height() - board_h) // 2)
        gap = 1 if size >= 4 else 0
        self._cell_size = size
        self._gap = gap
        self._origin = (left, top)

        # The first pixel column and row of each cell make the grid lines.
        gap_color = rgb_bytes(theme["line" if self.show_grid else "stage"])
        fill = size - gap
        self._dead_chunk = gap_color * gap + rgb_bytes(theme["stage"]) * fill
        self._chunks = [
            gap_color * gap + rgb_bytes(color) * fill for color in self._palette
        ]
        self._gap_row = gap_color * (board_w * gap)
        self._rows = [
            [self._dead_chunk] * engine.width for _ in range(engine.height)
        ]
        for (x, y), age in engine.cells.items():
            self._rows[y][x] = self._cell_chunk(age)
        self._blocks = [b""] * engine.height
        self._dirty = set(range(engine.height))

        self._image = tk.PhotoImage(master=self.root, width=board_w,
                                    height=board_h)
        stage.create_image(left, top, image=self._image, anchor="nw")
        stage.create_rectangle(left, top, left + board_w, top + board_h,
                               outline=theme["line_strong"], width=1)
        self._flush()

    def _flush(self):
        """Send the changed rows to the image with one call."""
        dirty = self._dirty
        if not dirty:
            return
        size = self._cell_size
        rows = self._rows
        blocks = self._blocks
        repeat = size - self._gap
        gap_row = self._gap_row
        for y in dirty:
            blocks[y] = gap_row + b"".join(rows[y]) * repeat
        first, last = min(dirty), max(dirty)
        dirty.clear()
        header = b"P6 %d %d 255\n" % (size * self.engine.width,
                                      size * (last - first + 1))
        self.stage.tk.call(
            str(self._image), "put", header + b"".join(blocks[first:last + 1]),
            "-format", "ppm", "-to", 0, first * size,
        )

    def _paint_cell(self, cell):
        """Make one cell in the image data match the engine."""
        x, y = cell
        age = self.engine.cells.get(cell)
        self._rows[y][x] = self._dead_chunk if age is None else self._cell_chunk(age)
        self._dirty.add(y)

    def _draw_step(self, born, died):
        """Change only the cells that are different after one step."""
        rows = self._rows
        dirty = self._dirty
        chunk = self._dead_chunk
        for x, y in died:
            rows[y][x] = chunk
            dirty.add(y)
        chunk = self._chunks[0]
        for x, y in born:
            rows[y][x] = chunk
            dirty.add(y)
        if self.age_colors:
            chunks = self._chunks
            steps = AGE_STEPS
            for (x, y), age in self.engine.cells.items():
                if age in steps:
                    rows[y][x] = chunks[steps[age]]
                    dirty.add(y)
        self._flush()

    def _cell_at(self, event):
        """Return the grid cell under the pointer, or None."""
        size = self._cell_size
        x = (event.x - self._origin[0]) // size
        y = (event.y - self._origin[1]) // size
        if self.engine.in_bounds(x, y):
            return (x, y)
        return None

    def _pattern_origin(self, cell):
        """Return the top-left cell for a pattern with its center at `cell`."""
        width, height = cells_size(self.pattern_cells)
        return cell[0] - width // 2, cell[1] - height // 2

    def _set_ghost(self, cell):
        """Show where the pattern goes. Use None to remove the preview."""
        if cell == self._ghost_cell:
            return
        self.stage.delete("ghost")
        self._ghost_cell = cell
        if cell is None:
            return
        size = self._cell_size
        gap = 1 if size >= 4 else 0
        # A gray preview is easy to tell from the violet age colors.
        color = mix(self.theme["text"], self.theme["stage"], 0.45)
        origin_x, origin_y = self._pattern_origin(cell)
        for x, y in self.engine.target_cells(self.pattern_cells, origin_x, origin_y):
            left = self._origin[0] + x * size
            top = self._origin[1] + y * size
            self.stage.create_rectangle(left + gap, top + gap, left + size,
                                        top + size, fill=color, width=0,
                                        tags="ghost")

    # -- mouse and keys

    def _on_hover(self, event):
        if self.tool == TOOL_PATTERN:
            self._set_ghost(self._cell_at(event))

    def _on_press(self, event, left_button):
        self.stage.focus_set()
        cell = self._cell_at(event)
        if cell is None:
            return
        if left_button and self.tool == TOOL_PATTERN:
            self.stamp_at(*cell)
            return
        self._last_cell = cell
        self.paint_cells([cell], left_button and self.tool == TOOL_DRAW)

    def _on_drag(self, event, left_button):
        cell = self._cell_at(event)
        if left_button and self.tool == TOOL_PATTERN:
            self._set_ghost(cell)
            return
        if cell is None:
            self._last_cell = None
            return
        cells = line_cells(self._last_cell, cell) if self._last_cell else [cell]
        self._last_cell = cell
        self.paint_cells(cells, left_button and self.tool == TOOL_DRAW)

    def _on_release(self, event):
        self._last_cell = None

    def _on_any_click(self, event):
        """Take the focus from the text field after a click elsewhere."""
        focus = self.root.focus_get()
        if isinstance(focus, tk.Entry) and event.widget is not focus:
            self.stage.focus_set()

    def _on_wheel(self, event):
        under = self.root.winfo_containing(event.x_root, event.y_root)
        if not self.scroll_area.contains(under):
            return
        if event.num == 4 or event.delta > 0:
            self.scroll_area.scroll(-2)
        else:
            self.scroll_area.scroll(2)

    def _on_key(self, event):
        if isinstance(event.widget, tk.Entry):
            return
        key = event.keysym.lower()
        if event.state & 0x4:
            if key == "s":
                self.on_save()
            elif key == "o":
                self.on_open()
            return
        actions = {
            "space": self.toggle_run,
            "n": self.step_once,
            "right": self.step_once,
            "c": self.clear,
            "delete": self.clear,
            "f": self.random_fill,
            "r": self.rotate_pattern,
            "m": self.flip_pattern,
            "t": self.toggle_theme,
            "1": lambda: self.set_tool(TOOL_DRAW),
            "2": lambda: self.set_tool(TOOL_ERASE),
            "3": lambda: self.set_tool(TOOL_PATTERN),
            "plus": lambda: self.set_speed(self.speed + 1),
            "equal": lambda: self.set_speed(self.speed + 1),
            "minus": lambda: self.set_speed(self.speed - 1),
        }
        action = actions.get(key)
        if action:
            action()

    # -- simulation actions

    def toggle_run(self):
        if self.running:
            self.pause()
        else:
            self.start()

    def start(self):
        if self.running:
            return
        self.running = True
        self._last_tick = None
        self._rate = None
        self.run_button.configure(text="Pauze")
        self._job = self.root.after(1, self._tick)
        self._sync_stats()

    def pause(self):
        self.running = False
        if self._job is not None:
            self.root.after_cancel(self._job)
            self._job = None
        self.run_button.configure(text="Palaist")
        self._sync_stats()

    def _tick(self):
        self._job = None
        if not self.running:
            return
        started = time.perf_counter()
        if self._last_tick is not None and started > self._last_tick:
            rate = 1.0 / (started - self._last_tick)
            self._rate = rate if self._rate is None else 0.8 * self._rate + 0.2 * rate
        self._last_tick = started
        self.step_once()
        if not self.running:
            return
        # Draw now. A fast timer can keep Tk from its own redraw.
        self.root.update_idletasks()
        spent = (time.perf_counter() - started) * 1000
        delay = max(1, int(1000 / self.speed - spent))
        self._job = self.root.after(delay, self._tick)

    def step_once(self):
        """Go one generation forward and draw the changes."""
        born, died = self.engine.step()
        self._draw_step(born, died)
        self.history.append(self.engine.population)
        self._sync_stats()
        if self.running and self.engine.population == 0:
            self.pause()
            self.set_status("Visas šūnas ir mirušas. Simulācija apturēta.")

    def clear(self):
        self.pause()
        self.engine.clear()
        self._after_big_change()
        self.set_status("Laukums ir notīrīts.")

    def random_fill(self):
        self.engine.randomize(self.density / 100)
        self._after_big_change()
        self.set_status("Laukums ir aizpildīts nejauši.")

    def _after_big_change(self):
        """Draw all again and start a new population graph."""
        self.history.clear()
        self.history.append(self.engine.population)
        self._redraw_stage()
        self._sync_stats()

    def paint_cells(self, cells, alive):
        """Make the given cells live or dead and draw them."""
        changed = False
        for x, y in cells:
            if self.engine.set_cell(x, y, alive):
                self._paint_cell((x, y))
                changed = True
        if changed:
            self._after_edit()

    def stamp_at(self, x, y):
        """Put the selected pattern with its center at cell (x, y)."""
        origin_x, origin_y = self._pattern_origin((x, y))
        changed = self.engine.stamp(self.pattern_cells, origin_x, origin_y)
        for cell in changed:
            self._paint_cell(cell)
        if changed:
            self._after_edit()

    def _after_edit(self):
        if self.history:
            self.history[-1] = self.engine.population
        else:
            self.history.append(self.engine.population)
        self._flush()
        self._sync_stats()

    def _sync_stats(self):
        self._stats["generation"].configure(text=str(self.engine.generation))
        self._stats["population"].configure(text=str(self.engine.population))
        if self.running and self._rate is not None:
            rate = f"{self._rate:.0f}/s"
        else:
            rate = "—"
        self._stats["rate"].configure(text=rate)
        self._draw_graph()

    # -- settings

    def set_speed(self, value):
        self.speed = max(SPEED_MIN, min(SPEED_MAX, int(value)))
        self.speed_slider.set(self.speed)
        self.speed_number.configure(text=str(self.speed))

    def set_density(self, value):
        self.density = max(DENSITY_MIN, min(DENSITY_MAX, int(value)))
        self.density_slider.set(self.density)
        self.density_number.configure(text=f"{self.density} %")

    def set_wrap(self, value):
        self.engine.wrap = bool(value)
        self.wrap_switch.set(self.engine.wrap)
        self.simulation_section.set_value(
            "malas savienotas" if self.engine.wrap else "malas atvērtas"
        )

    def set_age_colors(self, value):
        self.age_colors = bool(value)
        self.age_switch.set(self.age_colors)
        self._redraw_stage()

    def set_show_grid(self, value):
        self.show_grid = bool(value)
        self.grid_switch.set(self.show_grid)
        self._redraw_stage()

    def set_tool(self, tool):
        self.tool = tool
        self.tool_control.set(tool)
        if tool != TOOL_PATTERN:
            self._set_ghost(None)

    def select_pattern(self, key):
        """Select a library pattern and change to the pattern tool."""
        self.pattern_key = key
        self.pattern_cells = normalize_cells(PATTERNS[key].cells())
        self.pattern_select.set(key)
        self.draw_section.set_value(PATTERNS[key].name)
        self._pattern_changed()
        self.set_tool(TOOL_PATTERN)

    def rotate_pattern(self):
        self.pattern_cells = rotate_cells(self.pattern_cells)
        self._pattern_changed()

    def flip_pattern(self):
        self.pattern_cells = flip_cells(self.pattern_cells)
        self._pattern_changed()

    def _pattern_changed(self):
        cell = self._ghost_cell
        self._set_ghost(None)
        if self.tool == TOOL_PATTERN:
            self._set_ghost(cell)
        self._draw_preview()

    def apply_rule(self, text):
        """Use a new rule. Return False if the text is not a rule."""
        try:
            rule = Rule.parse(text)
        except ValueError:
            self._rule_bad = True
            self.rule_field.set_error(True)
            self._refresh_rule_hint()
            return False
        self.engine.rule = rule
        self._show_rule()
        self.set_status(f"Noteikums: {rule}")
        return True

    def _show_rule(self):
        """Make the rule controls match the engine."""
        text = str(self.engine.rule)
        names = {rule: name for name, rule in RULE_PRESETS}
        self._rule_bad = False
        self.rule_field.set(text)
        if text in names:
            self.rule_select.set(text)
            self.rule_section.set_value(f"{names[text]} · {text}")
        else:
            self.rule_select.set(text, f"Pielāgots · {text}")
            self.rule_section.set_value(text)
        self._refresh_rule_hint()

    def _refresh_rule_hint(self):
        if self._rule_bad:
            self.rule_hint.configure(
                text="Nederīgs noteikums. Piemērs: B36/S23.",
                fg=self.theme["danger"],
            )
        else:
            self.rule_hint.configure(
                text="Raksti B un dzimšanas skaitļus, tad /S un izdzīvošanas "
                     "skaitļus. Piemērs: B36/S23. Apstiprini ar Enter.",
                fg=self.theme["faint"],
            )

    def reset_defaults(self):
        """Set all controls to the start values. Keep the cells."""
        self.set_speed(SPEED_DEFAULT)
        self.set_density(DENSITY_DEFAULT)
        self.set_wrap(True)
        self.engine.rule = DEFAULT_RULE
        self._show_rule()
        self.age_colors = True
        self.age_switch.set(True)
        self.show_grid = True
        self.grid_switch.set(True)
        self.pattern_key = DEFAULT_PATTERN
        self.pattern_cells = normalize_cells(PATTERNS[DEFAULT_PATTERN].cells())
        self.pattern_select.set(DEFAULT_PATTERN)
        self.draw_section.set_value(PATTERNS[DEFAULT_PATTERN].name)
        self._draw_preview()
        self.set_tool(TOOL_DRAW)
        self._redraw_stage()
        self.set_status("Iestatījumi ir atiestatīti.")

    # -- small drawings in the side panel

    def _draw_preview(self):
        """Draw the selected pattern in its current rotation."""
        canvas = self.preview
        canvas.delete("all")
        width, height = cells_size(self.pattern_cells)
        if not width:
            return
        pad = self.px(6)
        size = max(1, min((canvas.winfo_width() - 2 * pad) // width,
                          (canvas.winfo_height() - 2 * pad) // height,
                          self.px(8)))
        left = (canvas.winfo_width() - size * width) // 2
        top = (canvas.winfo_height() - size * height) // 2
        gap = 1 if size >= 4 else 0
        color = self.theme["text_2"]
        for x, y in self.pattern_cells:
            canvas.create_rectangle(
                left + x * size + gap, top + y * size + gap,
                left + (x + 1) * size, top + (y + 1) * size,
                fill=color, width=0,
            )

    def _draw_legend(self):
        """Draw the age colors from young to old."""
        canvas = self.legend
        canvas.delete("all")
        width, height = canvas.winfo_width(), canvas.winfo_height()
        count = len(self._palette)
        for index, color in enumerate(self._palette):
            canvas.create_rectangle(
                round(index * width / count), 0,
                round((index + 1) * width / count) - 1, height,
                fill=color, width=0,
            )

    def _draw_graph(self):
        """Draw the population of the last generations."""
        canvas = self.graph
        canvas.delete("all")
        values = self.history
        top_value = max(values) if values else 0
        self.graph_max.configure(text=f"maks. {top_value}")
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if len(values) < 2 or width < 8 or height < 8:
            return
        pad = self.px(4)
        scale_y = (height - 2 * pad) / max(1, top_value)
        step_x = (width - 2 * pad) / (GRAPH_POINTS - 1)
        points = []
        for index, value in enumerate(values):
            points.append(pad + index * step_x)
            points.append(height - pad - value * scale_y)
        base = height - pad
        canvas.create_polygon(*points, points[-2], base, pad, base,
                              fill=self.theme["accent_soft"], width=0)
        canvas.create_line(*points, fill=self.theme["accent"],
                           width=self.px(1.5), joinstyle="round")

    # -- files

    def save_to(self, path):
        """Save the grid to a JSON file."""
        self.engine.save(path)
        self._set_file(path)
        self.set_status(f"Saglabāts: {os.path.basename(path)}", "ok")

    def load_from(self, path):
        """Load a grid from a JSON file and show it."""
        engine = LifeEngine.load(path)
        self.pause()
        self.engine = engine
        self.set_wrap(engine.wrap)
        self._show_rule()
        self._set_file(path)
        self._after_big_change()
        self.set_status(f"Ielādēts: {os.path.basename(path)}", "ok")

    def _set_file(self, path):
        self.file_path = path
        self.file_label.configure(text=os.path.basename(path))

    def _file_options(self):
        return {
            "parent": self.root,
            "filetypes": [("JSON faili", "*.json"), ("Visi faili", "*.*")],
            "initialdir": os.path.dirname(self.file_path) if self.file_path else None,
        }

    def on_save(self):
        """Ask for a file name and save the grid."""
        was_running = self.running
        self.pause()
        name = os.path.basename(self.file_path) if self.file_path else "laukums.json"
        path = filedialog.asksaveasfilename(
            title="Saglabāt laukumu", defaultextension=".json",
            initialfile=name, **self._file_options(),
        )
        if path:
            try:
                self.save_to(path)
            except OSError as error:
                self.set_status("Failu neizdevās saglabāt.", "danger")
                messagebox.showerror(
                    "Kļūda", f"Failu neizdevās saglabāt.\n\n{error}",
                    parent=self.root,
                )
        if was_running:
            self.start()

    def on_open(self):
        """Ask for a file and load the grid from it."""
        was_running = self.running
        self.pause()
        path = filedialog.askopenfilename(
            title="Atvērt laukumu", **self._file_options()
        )
        if not path:
            if was_running:
                self.start()
            return
        try:
            self.load_from(path)
        except (OSError, ValueError) as error:
            self.set_status("Failu neizdevās atvērt.", "danger")
            messagebox.showerror(
                "Kļūda",
                "Failu neizdevās atvērt. Tas nav derīgs dzīvības spēles "
                f"laukums.\n\n{error}",
                parent=self.root,
            )

    # -- start and stop

    def _seed_demo(self):
        """Put some patterns on the grid so that the first start shows life."""
        engine = self.engine
        placed = (("gosper_gun", 4, 4), ("pulsar", 70, 12), ("lwss", 96, 60),
                  ("pentadecathlon", 20, 58))
        for key, x, y in placed:
            cells = PATTERNS[key].cells()
            width, height = cells_size(cells)
            if x + width <= engine.width and y + height <= engine.height:
                engine.stamp(cells, x, y)
        self.set_speed(self.speed)
        self.set_density(self.density)
        self.set_wrap(engine.wrap)
        self._show_rule()
        self.draw_section.set_value(PATTERNS[self.pattern_key].name)
        self._after_big_change()

    def close(self):
        self.pause()
        self.root.destroy()


def enable_sharp_text():
    """Ask Windows to draw the window at the real screen resolution."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass


def main():
    enable_sharp_text()
    root = tk.Tk()
    LifeApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
