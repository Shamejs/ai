"""Singleplayer screen: the infinite sandbox, stamps, rules, tutorial and challenges.

SingleplayerMixin is combined into the main GameOfLife window (game_ui.py).
"""
import colorsys
import math
import random
import tkinter as tk
from collections import Counter, deque
from tkinter import ttk

from game_core import *  # noqa: F401,F403
from ui_theme import *  # noqa: F401,F403


class SingleplayerMixin:
    def _build_singleplayer_screen(self):
        """The singleplayer sandbox: board, tools, color wheel and speed."""
        self.game_frame = ttk.Frame(self.root, style="Game.TFrame")
        self.game_frame.grid(row=0, column=0, sticky="nsew")
        self.game_frame.grid_remove()
        self.game_frame.columnconfigure(0, weight=1)
        self.game_frame.rowconfigure(1, weight=1)

        header = ttk.Frame(self.game_frame, style="Game.TFrame", padding=(18, 14, 18, 8))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        ttk.Label(
            header, text="CONWAY'S GAME OF LIFE", style="Title.TLabel"
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            header,
            text="Draw on an infinite grid. Use the scrollbars to explore and the mouse wheel to zoom.",
            style="Hint.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(3, 0))
        header_buttons = ttk.Frame(header, style="Game.TFrame")
        header_buttons.grid(row=0, column=1, rowspan=2, sticky="e", padx=(12, 12))
        ttk.Button(
            header_buttons,
            text="Tutorial",
            style="Game.TButton",
            command=self._show_tutorial,
        ).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(
            header_buttons,
            text="Challenges",
            style="Game.TButton",
            command=self._show_challenges,
        ).grid(row=0, column=1)
        self.population_canvas = tk.Canvas(
            header,
            width=220,
            height=52,
            background=BACKGROUND,
            highlightthickness=1,
            highlightbackground=GRID,
        )
        self.population_canvas.grid(row=0, column=2, rowspan=2, sticky="e")

        board_frame = ttk.Frame(self.game_frame, style="Game.TFrame", padding=(14, 8, 14, 8))
        board_frame.grid(row=1, column=0, sticky="nsew")
        board_frame.rowconfigure(0, weight=1)
        board_frame.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(
            board_frame,
            background=BACKGROUND,
            highlightthickness=1,
            highlightbackground=GRID,
            xscrollincrement=INITIAL_CELL_SIZE,
            yscrollincrement=INITIAL_CELL_SIZE,
            xscrollcommand=self._on_horizontal_scroll,
            yscrollcommand=self._on_vertical_scroll,
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.horizontal_scrollbar = ttk.Scrollbar(
            board_frame, orient="horizontal", command=self._scroll_x
        )
        self.horizontal_scrollbar.grid(row=1, column=0, sticky="ew")
        self.vertical_scrollbar = ttk.Scrollbar(
            board_frame, orient="vertical", command=self._scroll_y
        )
        self.vertical_scrollbar.grid(row=0, column=1, sticky="ns")
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", lambda _event: self._reset_paint())
        self.canvas.bind("<MouseWheel>", self._on_mouse_wheel)
        self.canvas.bind("<Button-4>", lambda event: self._zoom_at(event, 1.15))
        self.canvas.bind("<Button-5>", lambda event: self._zoom_at(event, 1 / 1.15))
        self.canvas.bind("<Motion>", self._on_canvas_motion)
        self.canvas.bind("<Leave>", self._on_canvas_leave)

        footer = ttk.Frame(self.game_frame, style="Game.TFrame", padding=(18, 8, 18, 14))
        footer.grid(row=2, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)

        controls = ttk.Frame(footer, style="Game.TFrame")
        controls.grid(row=0, column=0, sticky="w")
        self.tool_var = tk.StringVar(value="pencil")
        tool_button_style = {
            "background": BACKGROUND,
            "foreground": TEXT,
            "activebackground": TOOL_HOVER_BACKGROUND,
            "activeforeground": TEXT,
            "relief": tk.FLAT,
            "borderwidth": 0,
            "highlightthickness": 0,
            "font": ("Segoe UI", 10, "bold"),
            "width": 10,
            "padx": 12,
            "pady": 7,
        }
        tk.Radiobutton(
            controls,
            text="Pencil",
            variable=self.tool_var,
            value="pencil",
            command=self._set_tool,
            indicatoron=False,
            selectcolor=TOOL_SELECTED_BACKGROUND,
            **tool_button_style,
        ).grid(row=0, column=0, padx=(0, 6))
        tk.Radiobutton(
            controls,
            text="Eraser",
            variable=self.tool_var,
            value="eraser",
            command=self._set_tool,
            indicatoron=False,
            selectcolor=TOOL_SELECTED_BACKGROUND,
            **tool_button_style,
        ).grid(row=0, column=1, padx=6)
        tk.Button(
            controls,
            text="Randomize",
            command=self.randomize,
            **tool_button_style,
        ).grid(row=0, column=2, padx=6)
        tk.Button(
            controls,
            text="Clear",
            command=self.clear,
            **tool_button_style,
        ).grid(row=0, column=3, padx=6)

        options_row = ttk.Frame(footer, style="Game.TFrame")
        options_row.grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Label(options_row, text="Rules", style="Hint.TLabel").grid(
            row=0, column=0, padx=(0, 4)
        )
        rule_menu = ttk.Combobox(
            options_row,
            textvariable=self.sp_rule_var,
            values=tuple(LIFE_RULES),
            state="readonly",
            width=24,
        )
        rule_menu.grid(row=0, column=1, padx=(0, 10))
        rule_menu.bind("<<ComboboxSelected>>", lambda _event: self._set_rule())
        ttk.Label(options_row, text="Stamp", style="Hint.TLabel").grid(
            row=0, column=2, padx=(0, 4)
        )
        stamp_menu = ttk.Combobox(
            options_row,
            textvariable=self.sp_stamp_var,
            values=("None",) + tuple(PATTERNS),
            state="readonly",
            width=20,
        )
        stamp_menu.grid(row=0, column=3, padx=(0, 6))
        stamp_menu.bind("<<ComboboxSelected>>", lambda _event: self._set_tool())
        ttk.Button(
            options_row,
            text="Rotate (T)",
            style="Game.TButton",
            command=self._rotate_stamp,
        ).grid(row=0, column=4, padx=(0, 6))
        ttk.Button(
            options_row,
            text="Step back (B)",
            style="Game.TButton",
            command=self.step_back,
        ).grid(row=0, column=5, padx=(0, 6))
        tk.Checkbutton(
            options_row,
            text="Inherit colors",
            variable=self.sp_inherit_var,
            indicatoron=False,
            selectcolor=TOOL_SELECTED_BACKGROUND,
            background=BACKGROUND,
            foreground=TEXT,
            activebackground=TOOL_HOVER_BACKGROUND,
            activeforeground=TEXT,
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI", 10, "bold"),
            padx=10,
            pady=6,
        ).grid(row=0, column=6)

        toolbox = ttk.Frame(footer, style="Game.TFrame")
        toolbox.grid(
            row=0,
            column=1,
            rowspan=4,
            sticky="n",
            padx=24,
        )
        self.color_wheel = tk.Canvas(
            toolbox,
            width=144,
            height=144,
            background=BACKGROUND,
            highlightthickness=0,
            cursor="crosshair",
        )
        self.color_wheel.grid(row=0, column=0)
        self._render_color_wheel()
        self.color_wheel.bind("<Button-1>", self._choose_wheel_color)
        self.color_wheel.bind("<B1-Motion>", self._choose_wheel_color)

        self.tool_status = ttk.Label(
            footer,
            style="Hint.TLabel",
            text="Tool: pencil (E toggles; hold Shift to erase)",
        )
        self.tool_status.grid(row=2, column=0, sticky="w", pady=(6, 0))

        self.stats_label = ttk.Label(footer, style="Stats.TLabel")
        self.stats_label.grid(row=3, column=0, sticky="w", pady=(6, 0))

        speed_frame = ttk.Frame(footer, style="Game.TFrame")
        speed_frame.grid(row=0, column=2, rowspan=4, sticky="ne", padx=(8, 0))
        ttk.Label(speed_frame, text="Speed", style="Hint.TLabel").grid(
            row=0, column=0, sticky="n"
        )
        self.speed = tk.IntVar(value=10)
        ttk.Scale(
            speed_frame,
            from_=30,
            to=1,
            variable=self.speed,
            orient="vertical",
            length=130,
        ).grid(row=1, column=0, sticky="ns", pady=(4, 0))
        ttk.Label(
            footer,
            text=(
                "Space: start/pause   N: skip   B: step back   R: randomize   "
                "C: clear   T: rotate stamp   Wheel: zoom"
            ),
            style="Hint.TLabel",
        ).grid(row=4, column=0, sticky="w", pady=(9, 0))

        actions = ttk.Frame(footer, style="Game.TFrame")
        actions.grid(row=4, column=1, sticky="s", pady=(9, 0))
        ttk.Button(
            actions,
            text="Mode selection",
            style="Game.TButton",
            command=self.show_mode_selection,
        ).grid(row=0, column=0, padx=(0, 7))
        self.run_button = ttk.Button(
            actions,
            text="Start",
            style="Game.TButton",
            command=self.toggle_running,
        )
        self.run_button.grid(row=0, column=1, padx=7)
        ttk.Button(
            footer,
            text="Skip",
            style="Game.TButton",
            command=self.step,
        ).grid(row=4, column=2, sticky="se", padx=(7, 0), pady=(9, 0))

        self._set_color(self.selected_color)

    def start_singleplayer(self):
        self._show_screen(self.game_frame, "game")
        self._update_stats()
        self._draw_board()

    def _set_color(self, color):
        self.selected_color = color
        if not hasattr(self, "color_wheel"):
            return

        red, green, blue = (
            int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)
        )
        hue, saturation, _value = colorsys.rgb_to_hsv(red, green, blue)
        center = self.color_wheel_size / 2
        radius = self.color_wheel_radius * saturation
        angle = hue * 2 * math.pi
        x = center + radius * math.cos(angle)
        y = center + radius * math.sin(angle)
        self.color_wheel.delete("selection")
        self.color_wheel.create_oval(
            x - 6,
            y - 6,
            x + 6,
            y + 6,
            outline="#000000",
            width=3,
            tags="selection",
        )
        self.color_wheel.create_oval(
            x - 4,
            y - 4,
            x + 4,
            y + 4,
            outline="#ffffff",
            width=1,
            tags="selection",
        )

    def _set_tool(self):
        stamp = self._stamp_name() if hasattr(self, "sp_stamp_var") else None
        if stamp and self.tool_var.get() != "eraser":
            text = (
                f"Stamp: {stamp} (rotation {self.sp_stamp_rotation * 90} deg, "
                f"T rotates; pick 'None' to draw freely)"
            )
        else:
            text = f"Tool: {self.tool_var.get()} (E toggles; hold Shift to erase)"
        self.tool_status.configure(text=text)
        self.root.focus_set()

    def _render_color_wheel(self):
        self.color_wheel_size = 144
        self.color_wheel_radius = 62
        center = self.color_wheel_size / 2
        photo = tk.PhotoImage(
            master=self.root,
            width=self.color_wheel_size,
            height=self.color_wheel_size,
        )
        background_rgb = BACKGROUND
        for y in range(self.color_wheel_size):
            row = []
            dy = (y - center) / self.color_wheel_radius
            for x in range(self.color_wheel_size):
                dx = (x - center) / self.color_wheel_radius
                distance = math.hypot(dx, dy)
                if distance > 1:
                    row.append(background_rgb)
                    continue
                hue = math.atan2(dy, dx) / (2 * math.pi) % 1
                saturation = min(1, distance)
                rgb = colorsys.hsv_to_rgb(hue, saturation, 1)
                row.append(
                    "#"
                    + "".join(f"{round(channel * 255):02x}" for channel in rgb)
                )
            photo.put("{" + " ".join(row) + "}", (0, y))
        self.color_wheel_image = photo
        self.color_wheel.create_image(
            0, 0, image=photo, anchor="nw", tags="wheel"
        )

    def _choose_wheel_color(self, event):
        center = self.color_wheel_size / 2
        dx = event.x - center
        dy = event.y - center
        distance = math.hypot(dx, dy)
        saturation = min(1, distance / self.color_wheel_radius)
        hue = math.atan2(dy, dx) / (2 * math.pi) % 1
        rgb = colorsys.hsv_to_rgb(hue, saturation, 1)
        self._set_color(
            "#" + "".join(f"{round(channel * 255):02x}" for channel in rgb)
        )

    @staticmethod
    def glider():
        center_x = COLUMNS // 2
        center_y = ROWS // 2
        offsets = ((1, 0), (2, 1), (0, 2), (1, 2), (2, 2))
        return {(center_x + x, center_y + y) for x, y in offsets}

    def _on_canvas_configure(self, _event):
        self._draw_board()
        self._schedule_scroll_region_update()

    def _on_horizontal_scroll(self, first, last):
        self.horizontal_scrollbar.set(first, last)
        if not self.updating_scroll_region:
            self._schedule_scroll_region_update()

    def _on_vertical_scroll(self, first, last):
        self.vertical_scrollbar.set(first, last)
        if not self.updating_scroll_region:
            self._schedule_scroll_region_update()

    def _scroll_x(self, *args):
        self.canvas.xview(*args)
        self._draw_board()
        self._schedule_scroll_region_update()

    def _scroll_y(self, *args):
        self.canvas.yview(*args)
        self._draw_board()
        self._schedule_scroll_region_update()

    def _schedule_scroll_region_update(self):
        if self.scroll_region_update_id is None:
            self.scroll_region_update_id = self.root.after_idle(
                self._update_scroll_region
            )

    def _update_scroll_region(self, view_origin=None):
        self.scroll_region_update_id = None
        if not self.canvas.winfo_ismapped():
            return

        cell_size = self.cell_size
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        if width <= 1 or height <= 1:
            return

        if view_origin is None:
            view_left = self.canvas.canvasx(0)
            view_top = self.canvas.canvasy(0)
        else:
            view_left = view_origin[0] * cell_size
            view_top = view_origin[1] * cell_size

        padding = SCROLL_PADDING_CELLS
        min_column = int(view_left // cell_size) - padding
        min_row = int(view_top // cell_size) - padding
        max_column = int((view_left + width) // cell_size) + padding
        max_row = int((view_top + height) // cell_size) + padding
        if self.live_cells:
            min_column = min(min_column, min(x for x, _ in self.live_cells) - padding)
            min_row = min(min_row, min(y for _, y in self.live_cells) - padding)
            max_column = max(max_column, max(x for x, _ in self.live_cells) + padding)
            max_row = max(max_row, max(y for _, y in self.live_cells) + padding)

        x1 = min_column * cell_size
        y1 = min_row * cell_size
        x2 = (max_column + 1) * cell_size
        y2 = (max_row + 1) * cell_size
        region = (x1, y1, x2, y2)
        max_left = max(x1, x2 - width)
        max_top = max(y1, y2 - height)
        view_left = min(max(view_left, x1), max_left)
        view_top = min(max(view_top, y1), max_top)
        if (
            region == self.scroll_region
            and abs(self.canvas.canvasx(0) - view_left) < 0.5
            and abs(self.canvas.canvasy(0) - view_top) < 0.5
        ):
            # Nothing changed. Touching the canvas anyway would make Tk call
            # the scroll callbacks again, which would schedule another update
            # - an endless loop that froze the window whenever a dropdown or
            # a new window (Tutorial, Challenges) made Tk process idle work.
            self._draw_board()
            return
        self.scroll_region = region
        self.updating_scroll_region = True
        try:
            self.canvas.configure(scrollregion=region)
            self.canvas.xview_moveto((view_left - x1) / (x2 - x1))
            self.canvas.yview_moveto((view_top - y1) / (y2 - y1))
        finally:
            self.updating_scroll_region = False
        self._draw_board()

    def _draw_board(self):
        if not hasattr(self, "canvas"):
            return
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        if width <= 1 or height <= 1:
            return

        self.canvas.delete("all")
        cell_size = self.cell_size
        view_left = self.canvas.canvasx(0)
        view_top = self.canvas.canvasy(0)
        view_right = view_left + width
        view_bottom = view_top + height

        first_column = int(view_left // cell_size)
        last_column = int(view_right // cell_size) + 1
        first_row = int(view_top // cell_size)
        last_row = int(view_bottom // cell_size) + 1

        for column in range(first_column, last_column + 1):
            x = column * cell_size
            self.canvas.create_line(x, view_top, x, view_bottom, fill=GRID)
        for row in range(first_row, last_row + 1):
            y = row * cell_size
            self.canvas.create_line(view_left, y, view_right, y, fill=GRID)

        inset = min(1.5, cell_size * 0.12)
        for column, row in self.live_cells:
            if (
                first_column <= column <= last_column
                and first_row <= row <= last_row
            ):
                left = column * cell_size + inset
                top = row * cell_size + inset
                self.canvas.create_rectangle(
                    left,
                    top,
                    left + cell_size - 2 * inset,
                    top + cell_size - 2 * inset,
                    fill=self.cell_colors.get((column, row), ALIVE),
                    outline="",
                )

    def _on_mouse_wheel(self, event):
        factor = 1.15 if event.delta > 0 else 1 / 1.15
        self._zoom_at(event, factor)
        return "break"

    def _zoom_at(self, event, factor):
        old_size = self.cell_size
        new_size = min(MAX_CELL_SIZE, max(MIN_CELL_SIZE, old_size * factor))
        if new_size == old_size:
            return

        world_x = self.canvas.canvasx(event.x) / old_size
        world_y = self.canvas.canvasy(event.y) / old_size
        self.cell_size = new_size
        self.canvas.configure(
            xscrollincrement=new_size,
            yscrollincrement=new_size,
        )
        new_view_origin = (
            world_x - event.x / new_size,
            world_y - event.y / new_size,
        )
        self._update_scroll_region(view_origin=new_view_origin)

    def _cell_at(self, event):
        column = int(self.canvas.canvasx(event.x) // self.cell_size)
        row = int(self.canvas.canvasy(event.y) // self.cell_size)
        return column, row

    def _on_click(self, event):
        cell = self._cell_at(event)
        if cell is None:
            return
        shift_held = self._shift_held(event)
        if self._stamp_name() and self.tool_var.get() != "eraser" and not shift_held:
            self._place_stamp(cell)
            self.last_painted_cell = None
            self._refresh()
            return
        self._paint_cell(cell, shift_held=shift_held)
        self.last_painted_cell = cell
        self._refresh()

    def _on_drag(self, event):
        if self.last_painted_cell is None:
            return  # Stamps place once per click.
        cell = self._cell_at(event)
        if cell is None or cell == self.last_painted_cell:
            return
        self._paint_cell(cell, shift_held=self._shift_held(event))
        self.last_painted_cell = cell
        self._refresh()

    def _paint_cell(self, cell, shift_held=False):
        if self.tool_var.get() == "eraser" or shift_held:
            self.live_cells.discard(cell)
            self.cell_colors.pop(cell, None)
            return
        self.live_cells.add(cell)
        self.cell_colors[cell] = self.selected_color

    def _reset_paint(self):
        self.last_painted_cell = None

    def _init_singleplayer_state(self):
        self.sp_rule_var = tk.StringVar(value=DEFAULT_RULE)
        self.sp_birth, self.sp_survive = LIFE_RULES[DEFAULT_RULE]
        self.sp_stamp_var = tk.StringVar(value="None")
        self.sp_stamp_rotation = 0
        self.sp_hover_cell = None
        self.sp_inherit_var = tk.BooleanVar(value=True)
        self.sp_history = deque()
        self.sp_history_cells = 0
        self.population_history = [len(self.live_cells)]
        self.tutorial_window = None
        self.challenges_window = None
        self.completed_challenges = set(self.settings.get("challenges_done", []))

    def _set_rule(self):
        rule = self.sp_rule_var.get()
        self.sp_birth, self.sp_survive = LIFE_RULES[rule]
        used = set(self.settings.get("rules_used", [])) | {rule, DEFAULT_RULE}
        self.settings["rules_used"] = sorted(used)
        save_settings(self.settings)
        if len(used) >= 3:
            self._unlock("rule_explorer")
        self.root.focus_set()

    def _stamp_name(self):
        name = self.sp_stamp_var.get()
        return name if name in PATTERNS else None

    def _stamp_cells(self, cell):
        name = self._stamp_name()
        if name is None:
            return set()
        pattern = rotate_pattern(PATTERNS[name], self.sp_stamp_rotation)
        width = max(x for x, _ in pattern) + 1
        height = max(y for _, y in pattern) + 1
        origin_x = cell[0] - width // 2
        origin_y = cell[1] - height // 2
        return {(origin_x + x, origin_y + y) for x, y in pattern}

    def _place_stamp(self, cell):
        name = self._stamp_name()
        if name == "Glider":
            self._unlock("glider_pilot")
        elif name == "Gosper glider gun":
            self._unlock("gun_smith")
        for point in self._stamp_cells(cell):
            self.live_cells.add(point)
            self.cell_colors[point] = self.selected_color

    def _rotate_stamp(self):
        self.sp_stamp_rotation = (self.sp_stamp_rotation + 1) % 4
        self._set_tool()
        self._draw_stamp_ghost()

    def _on_canvas_motion(self, event):
        if not self._stamp_name():
            if self.sp_hover_cell is not None:
                self.sp_hover_cell = None
                self.canvas.delete("ghost")
            return
        cell = self._cell_at(event)
        if cell != self.sp_hover_cell:
            self.sp_hover_cell = cell
            self._draw_stamp_ghost()

    def _on_canvas_leave(self, _event):
        self.sp_hover_cell = None
        self.canvas.delete("ghost")

    def _draw_stamp_ghost(self):
        self.canvas.delete("ghost")
        if self.sp_hover_cell is None or not self._stamp_name():
            return
        cell_size = self.cell_size
        for column, row in self._stamp_cells(self.sp_hover_cell):
            left = column * cell_size + 1
            top = row * cell_size + 1
            self.canvas.create_rectangle(
                left,
                top,
                left + cell_size - 2,
                top + cell_size - 2,
                outline=self.selected_color,
                dash=(2, 2),
                tags="ghost",
            )

    def _save_history(self):
        """Remember the board for "Step back", within a fixed memory budget.

        Each saved generation copies every live cell, so a big random board
        running fast could otherwise use gigabytes of memory.
        """
        size = len(self.live_cells)
        if size > SP_HISTORY_CELL_BUDGET // 4:
            self.sp_history.clear()
            self.sp_history_cells = 0
            return
        self.sp_history.append(
            (
                frozenset(self.live_cells),
                dict(self.cell_colors),
                self.generation,
                len(self.population_history),
            )
        )
        self.sp_history_cells += size
        while self.sp_history and (
            self.sp_history_cells > SP_HISTORY_CELL_BUDGET
            or len(self.sp_history) > SP_HISTORY_MAX_STEPS
        ):
            self.sp_history_cells -= len(self.sp_history.popleft()[0])

    def step_back(self):
        if not self.sp_history:
            return
        cells, colors, generation, population_length = self.sp_history.pop()
        self.sp_history_cells -= len(cells)
        self.live_cells = set(cells)
        self.cell_colors = colors
        self.generation = generation
        del self.population_history[max(1, population_length):]
        self._refresh()

    def _update_stats(self):
        self.stats_label.configure(
            text=(
                f"Generation: {self.generation}     "
                f"Living cells: {len(self.live_cells)}     "
                f"Rule: {self.sp_rule_var.get()}"
            )
        )
        self._draw_population_graph()

    def _draw_population_graph(self):
        if not hasattr(self, "population_canvas"):
            return
        canvas = self.population_canvas
        canvas.delete("all")
        width = int(canvas.cget("width"))
        height = int(canvas.cget("height"))
        values = self.population_history[-200:]
        canvas.create_text(
            6, 4, text="Population", anchor="nw", fill=MUTED, font=("Segoe UI", 8)
        )
        if len(values) < 2:
            return
        peak = max(values) or 1
        canvas.create_text(
            width - 6, 4, text=f"peak {peak}", anchor="ne", fill=MUTED,
            font=("Segoe UI", 8),
        )
        step_x = (width - 8) / (len(values) - 1)
        points = []
        for index, value in enumerate(values):
            points.append(4 + index * step_x)
            points.append(height - 4 - (value / peak) * (height - 20))
        canvas.create_line(*points, fill=ALIVE, width=2)

    def _show_tutorial(self):
        if self.tutorial_window is not None and self.tutorial_window.winfo_exists():
            self.tutorial_window.lift()
            return
        window = tk.Toplevel(self.root)
        self.tutorial_window = window
        window.title("How the Game of Life works")
        window.configure(background=BACKGROUND)
        window.resizable(False, False)
        window.transient(self.root)
        content = ttk.Frame(window, style="Game.TFrame", padding=18)
        content.pack(fill="both", expand=True)
        title = ttk.Label(content, style="Title.TLabel", text="")
        title.pack(anchor="w", pady=(0, 8))
        body = ttk.Label(
            content, style="Hint.TLabel", text="", wraplength=380, justify="left"
        )
        body.pack(anchor="w", fill="x", expand=True)
        progress = ttk.Label(content, style="Hint.TLabel", text="")
        progress.pack(anchor="w", pady=(8, 0))
        buttons = ttk.Frame(content, style="Game.TFrame")
        buttons.pack(anchor="e", pady=(12, 0))
        step_index = [0]

        def render():
            name, text, pattern = TUTORIAL_STEPS[step_index[0]]
            title.configure(text=name.upper())
            body.configure(text=text)
            progress.configure(
                text=f"Step {step_index[0] + 1} of {len(TUTORIAL_STEPS)}"
            )
            show_button.configure(state="normal" if pattern else "disabled")
            back_button.configure(state="normal" if step_index[0] else "disabled")
            next_button.configure(
                text="Finish" if step_index[0] == len(TUTORIAL_STEPS) - 1 else "Next"
            )

        def show_example():
            pattern = TUTORIAL_STEPS[step_index[0]][2]
            if pattern:
                self._load_pattern(pattern)

        def go(delta):
            new_index = step_index[0] + delta
            if new_index >= len(TUTORIAL_STEPS):
                self._unlock("student")
                close()
                return
            step_index[0] = max(0, new_index)
            render()

        def close():
            window.destroy()
            self.tutorial_window = None

        back_button = ttk.Button(
            buttons, text="Back", style="Game.TButton", command=lambda: go(-1)
        )
        back_button.grid(row=0, column=0, padx=4)
        show_button = ttk.Button(
            buttons, text="Show me", style="Game.TButton", command=show_example
        )
        show_button.grid(row=0, column=1, padx=4)
        next_button = ttk.Button(
            buttons, text="Next", style="Game.TButton", command=lambda: go(1)
        )
        next_button.grid(row=0, column=2, padx=4)
        window.protocol("WM_DELETE_WINDOW", close)
        render()

    def _view_center_cell(self):
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        return (
            int(self.canvas.canvasx(width / 2) // self.cell_size),
            int(self.canvas.canvasy(height / 2) // self.cell_size),
        )

    def _load_pattern(self, pattern):
        """Clear the board and place a pattern in the middle of the view."""
        if self.running:
            self.toggle_running()
        center_x, center_y = self._view_center_cell()
        width = max(x for x, _ in pattern) + 1
        height = max(y for _, y in pattern) + 1
        self.live_cells = {
            (center_x - width // 2 + x, center_y - height // 2 + y)
            for x, y in pattern
        }
        self.cell_colors = {cell: self.selected_color for cell in self.live_cells}
        self.generation = 0
        self.sp_history.clear()
        self.sp_history_cells = 0
        self.population_history = [len(self.live_cells)]
        self._refresh()

    def _show_challenges(self):
        if (
            self.challenges_window is not None
            and self.challenges_window.winfo_exists()
        ):
            self.challenges_window.lift()
            return
        window = tk.Toplevel(self.root)
        self.challenges_window = window
        window.title("Challenges")
        window.configure(background=BACKGROUND)
        window.transient(self.root)
        content = ttk.Frame(window, style="Game.TFrame", padding=18)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text="CHALLENGES", style="Title.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 4)
        )
        ttk.Label(
            content,
            text=(
                "Clear the board, draw your answer, then press Check. "
                "Challenges always use the standard Conway rules."
            ),
            style="Hint.TLabel",
            wraplength=520,
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 12))
        summary = ttk.Label(content, style="Stats.TLabel", text="")
        summary.grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, 8))

        def update_summary():
            summary.configure(
                text=f"Completed: {len(self.completed_challenges)}/{len(CHALLENGES)}"
            )

        for index, (name, description, limit, check) in enumerate(CHALLENGES):
            row = 3 + index * 2
            done = "  [done]" if name in self.completed_challenges else ""
            title = ttk.Label(
                content, text=f"{index + 1}. {name}{done}", style="Stats.TLabel"
            )
            title.grid(row=row, column=0, sticky="w")
            ttk.Label(
                content,
                text=f"{description} (max {limit} cells)",
                style="Hint.TLabel",
                wraplength=380,
                justify="left",
            ).grid(row=row + 1, column=0, sticky="w", pady=(0, 10))
            result = ttk.Label(
                content, text="", style="Hint.TLabel", wraplength=180, justify="left"
            )
            result.grid(row=row, column=2, rowspan=2, sticky="w", padx=(8, 0))

            def run_check(name=name, limit=limit, check=check, result=result,
                          title=title, number=index + 1):
                cells = set(self.live_cells)
                if not cells:
                    result.configure(text="Draw a pattern on the board first.")
                    return
                if len(cells) > limit:
                    result.configure(
                        text=f"Too many cells: {len(cells)} (max {limit})."
                    )
                    return
                passed, explanation = check(cells)
                if passed:
                    self.completed_challenges.add(name)
                    self.settings["challenges_done"] = sorted(self.completed_challenges)
                    save_settings(self.settings)
                    if len(self.completed_challenges) >= len(CHALLENGES):
                        self._unlock("challenge_master")
                    title.configure(text=f"{number}. {name}  [done]")
                    result.configure(text=f"Passed! {explanation}")
                    self._play_sound("win")
                else:
                    result.configure(text=f"Not yet. {explanation}")
                update_summary()

            ttk.Button(
                content, text="Check", style="Game.TButton", command=run_check
            ).grid(row=row, column=1, rowspan=2, padx=8)
        update_summary()

        def close():
            window.destroy()
            self.challenges_window = None

        ttk.Button(content, text="Close", style="Game.TButton", command=close).grid(
            row=3 + len(CHALLENGES) * 2, column=0, columnspan=3, sticky="e",
            pady=(8, 0),
        )
        window.protocol("WM_DELETE_WINDOW", close)

    def _refresh(self):
        self._update_stats()
        self._draw_board()
        self._draw_stamp_ghost()
        self._schedule_scroll_region_update()

    def step(self):
        """Advance one generation using the selected rule.

        With "Inherit colors" on, a newborn cell takes the most common color
        among its live neighbours, so colored patterns keep their colors.
        """
        self._save_history()
        previous_cells = self.live_cells
        previous_colors = self.cell_colors
        selected_color = self.selected_color
        inherit = self.sp_inherit_var.get()
        neighbor_counts = Counter()
        neighbor_colors = {}
        for column, row in previous_cells:
            color = previous_colors.get((column, row), selected_color)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    neighbor = (column + dx, row + dy)
                    neighbor_counts[neighbor] += 1
                    if inherit:
                        neighbor_colors.setdefault(neighbor, []).append(color)

        birth, survive = self.sp_birth, self.sp_survive
        next_cells = set()
        next_colors = {}
        for cell, count in neighbor_counts.items():
            if cell in previous_cells:
                if count in survive:
                    next_cells.add(cell)
                    next_colors[cell] = previous_colors.get(cell, selected_color)
            elif count in birth:
                next_cells.add(cell)
                if inherit:
                    next_colors[cell] = Counter(
                        neighbor_colors[cell]
                    ).most_common(1)[0][0]
                else:
                    next_colors[cell] = selected_color
        if 0 in survive:
            for cell in previous_cells:
                if neighbor_counts[cell] == 0:
                    next_cells.add(cell)
                    next_colors[cell] = previous_colors.get(cell, selected_color)
        self.live_cells = next_cells
        self.cell_colors = next_colors
        self.generation += 1
        self.population_history.append(len(next_cells))
        if len(self.population_history) > 2000:
            del self.population_history[:-1000]
        self._refresh()

    def clear(self):
        self.live_cells.clear()
        self.cell_colors.clear()
        self.generation = 0
        self.sp_history.clear()
        self.sp_history_cells = 0
        self.population_history = [0]
        self._refresh()

    def randomize(self):
        view_left = int(self.canvas.canvasx(0) // self.cell_size)
        view_top = int(self.canvas.canvasy(0) // self.cell_size)
        visible_columns = int(self.canvas.winfo_width() // self.cell_size) + 1
        visible_rows = int(self.canvas.winfo_height() // self.cell_size) + 1
        self.live_cells = {
            (view_left + column, view_top + row)
            for column in range(visible_columns)
            for row in range(visible_rows)
            if random.random() < 0.25
        }
        self.cell_colors = {
            cell: self.selected_color for cell in self.live_cells
        }
        self.generation = 0
        self.sp_history.clear()
        self.sp_history_cells = 0
        self.population_history = [len(self.live_cells)]
        self._refresh()

    def toggle_running(self):
        if self.running:
            self.running = False
            self.run_button.configure(text="Start")
            if self.after_id is not None:
                self.root.after_cancel(self.after_id)
                self.after_id = None
            return

        self.running = True
        self.run_button.configure(text="Pause")
        self._schedule_step()

    def _schedule_step(self):
        if self.running:
            speed = max(1, self.speed.get())
            delay_ms = max(30, int(800 / speed))
            self.after_id = self.root.after(delay_ms, self._tick)

    def _tick(self):
        self.after_id = None
        if self.running:
            self.step()
            self._schedule_step()
