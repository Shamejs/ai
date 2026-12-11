"""Extra windows: rules, how-to-play guide, options, achievements, replay, history.

DialogsMixin is combined into the main GameOfLife window (game_ui.py).
"""
import datetime
import tkinter as tk
from tkinter import ttk

from game_core import *  # noqa: F401,F403
from ui_theme import *  # noqa: F401,F403


class DialogsMixin:
    def _show_rules(self):
        if self.rules_window is not None and self.rules_window.winfo_exists():
            self.rules_window.lift()
            return

        window = tk.Toplevel(self.root)
        self.rules_window = window
        window.title("Multiplayer Rules")
        window.configure(background=BACKGROUND)
        window.resizable(False, False)
        window.transient(self.root)

        rules = (
            "Setup: draw a starting pattern in your territory before the "
            "setup timer ends (or the host starts early).\n\n"
            "Each turn everyone draws at the same time. Cells drawn in your "
            "own territory are added. Red cells drawn in an enemy territory "
            "DESTROY any enemy cells they hit - aim for the cells that hold "
            "their patterns together. Teammates cannot attack each other.\n\n"
            "After each turn the board runs several generations (set by the "
            "host). Turn on Preview (G) to see a ghost of what your territory "
            "will look like afterwards.\n\n"
            "You are eliminated when your territory is empty; the last team "
            "standing wins. If time runs out, the team with the most cells "
            "wins. Ties use the previous generation, then the host.\n\n"
            "Game types: " + "  ".join(
                f"{GAME_TYPES[key]}: {GAME_TYPE_DESCRIPTIONS[key]}"
                for key in GAME_TYPES if key != "classic"
            )
            + "\n\nCard draft: pick one of 3 pattern cards each turn instead of "
            "drawing. Bombs destroy a 3x3 area of an enemy territory."
        )
        content = ttk.Frame(window, style="Game.TFrame", padding=18)
        content.pack(fill="both", expand=True)
        ttk.Label(
            content,
            text="MULTIPLAYER RULES",
            style="Title.TLabel",
        ).pack(anchor="w", pady=(0, 12))
        ttk.Label(
            content,
            text=rules,
            style="Hint.TLabel",
            wraplength=480,
            justify="left",
        ).pack(anchor="w", fill="x", expand=True)

        def close_window():
            window.destroy()
            self.rules_window = None

        ttk.Button(
            content,
            text="Close",
            style="Game.TButton",
            command=close_window,
        ).pack(anchor="e", pady=(12, 0))
        window.protocol("WM_DELETE_WINDOW", close_window)
        window.geometry("520x760")
        window.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - 520) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - 760) // 2
        window.geometry(f"+{max(0, x)}+{max(0, y)}")

    def _show_how_to_play(self, page=0):
        """Open the illustrated multiplayer tutorial (animated demo board)."""
        if self.how_to_window is not None and self.how_to_window.winfo_exists():
            self.how_to_window.lift()
            return
        pages = build_how_to_play_pages()
        window = tk.Toplevel(self.root)
        self.how_to_window = window
        window.title("How to play multiplayer")
        window.configure(background=BACKGROUND)
        window.resizable(False, False)
        window.transient(self.root)
        content = ttk.Frame(window, style="Game.TFrame", padding=18)
        content.pack(fill="both", expand=True)
        title = ttk.Label(content, style="Title.TLabel", text="")
        title.pack(anchor="w", pady=(0, 10))
        canvas_width, canvas_height = 600, 270
        canvas = tk.Canvas(
            content,
            width=canvas_width,
            height=canvas_height,
            background=BACKGROUND,
            highlightthickness=1,
            highlightbackground=GRID,
        )
        canvas.pack(pady=(0, 12))
        body = ttk.Label(
            content, style="Hint.TLabel", text="", wraplength=600, justify="left"
        )
        body.pack(anchor="w", fill="x")
        footer = ttk.Frame(content, style="Game.TFrame")
        footer.pack(fill="x", pady=(14, 0))
        progress = ttk.Label(footer, style="Hint.TLabel", text="")
        progress.pack(side="left")
        state = {"page": page, "frame": 0, "after": None}

        def stop_animation():
            if state["after"] is not None:
                try:
                    window.after_cancel(state["after"])
                except tk.TclError:
                    pass
                state["after"] = None

        def draw_board(frame):
            canvas.delete("all")
            size = min(
                (canvas_width - 20) / HOW_TO_COLUMNS,
                (canvas_height - 40) / HOW_TO_ROWS,
            )
            left = (canvas_width - size * HOW_TO_COLUMNS) / 2
            top = 30
            half = HOW_TO_COLUMNS // 2
            canvas.create_text(
                left + size * half / 2, 14, text="YOUR TERRITORY",
                fill=HOW_TO_OWN, font=("Segoe UI", 10, "bold"),
            )
            canvas.create_text(
                left + size * half * 1.5, 14, text="ENEMY TERRITORY",
                fill=HOW_TO_ENEMY, font=("Segoe UI", 10, "bold"),
            )
            for column in range(HOW_TO_COLUMNS + 1):
                x = left + column * size
                boundary = column == half
                canvas.create_line(
                    x, top, x, top + size * HOW_TO_ROWS,
                    fill=TEXT if boundary else GRID, width=2 if boundary else 1,
                )
            for row in range(HOW_TO_ROWS + 1):
                y = top + row * size
                canvas.create_line(
                    left, y, left + size * HOW_TO_COLUMNS, y, fill=GRID
                )
            for x, y, kind in frame:
                draw_demo_cell(canvas, left + x * size, top + y * size, size, kind)

        def draw_legend():
            canvas.delete("all")
            size = 26
            for row, (kind, text) in enumerate(HOW_TO_LEGEND):
                top = 14 + row * 36
                if kind in ("attack_x", "ghost_enemy"):
                    draw_demo_cell(canvas, 20, top, size, "enemy")
                draw_demo_cell(canvas, 20, top, size, kind)
                canvas.create_text(
                    62, top + size / 2, text=text, anchor="w",
                    fill=TEXT, font=("Segoe UI", 10),
                )

        def tick():
            frames = pages[state["page"]][2]
            state["frame"] = (state["frame"] + 1) % len(frames)
            draw_board(frames[state["frame"]])
            state["after"] = window.after(450, tick)

        def render():
            stop_animation()
            name, text, frames = pages[state["page"]]
            title.configure(text=name.upper())
            progress.configure(text=f"Page {state['page'] + 1} of {len(pages)}")
            back_button.configure(state="normal" if state["page"] else "disabled")
            next_button.configure(
                text="Got it!" if state["page"] == len(pages) - 1 else "Next"
            )
            if frames is None:
                body.configure(
                    text=(
                        "Keys: Space = submit turn, E or Shift = eraser, "
                        "G = preview on/off, H = open this guide. "
                        "Use the emoji and chat buttons to talk to other players."
                    )
                )
                draw_legend()
                return
            body.configure(text=text)
            state["frame"] = 0
            draw_board(frames[0])
            if len(frames) > 1:
                state["after"] = window.after(450, tick)

        def go(delta):
            new_page = state["page"] + delta
            if new_page >= len(pages):
                self._unlock("ready_to_play")
                close()
                return
            state["page"] = max(0, new_page)
            render()

        def close():
            stop_animation()
            window.destroy()
            self.how_to_window = None

        close_button = ttk.Button(
            footer, text="Close", style="Game.TButton", command=close
        )
        close_button.pack(side="right")
        next_button = ttk.Button(
            footer, text="Next", style="Game.TButton", command=lambda: go(1)
        )
        next_button.pack(side="right", padx=(0, 6))
        back_button = ttk.Button(
            footer, text="Back", style="Game.TButton", command=lambda: go(-1)
        )
        back_button.pack(side="right", padx=(0, 6))
        window.bind("<Right>", lambda _event: go(1))
        window.bind("<Left>", lambda _event: go(-1))
        window.bind("<Escape>", lambda _event: close())
        window.protocol("WM_DELETE_WINDOW", close)
        render()
        window.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - window.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - window.winfo_height()) // 2
        window.geometry(f"+{max(0, x)}+{max(0, y)}")

    def _show_how_to_play_once(self):
        """Open the guide automatically the first time someone plays online."""
        if TUTORIAL_SEEN_PATH.exists():
            return
        try:
            TUTORIAL_SEEN_PATH.write_text("seen\n", encoding="utf-8")
        except OSError:
            LOGGER.exception("Could not remember that the tutorial was shown.")
        self._show_how_to_play()

    def _on_help_key(self, event=None):
        if event is not None and isinstance(event.widget, (tk.Entry, ttk.Entry)):
            return None  # The user is typing, e.g. a name containing "h".
        if self.current_screen in ("multiplayer_game", "menu"):
            self._show_how_to_play()
            return "break"
        return None

    def _show_multiplayer_options(self):
        if self.options_window is not None and self.options_window.winfo_exists():
            self.options_window.lift()
            return

        window = tk.Toplevel(self.root)
        self.options_window = window
        window.title("Multiplayer Options")
        window.configure(background=BACKGROUND)
        window.resizable(False, False)
        window.transient(self.root)

        content = ttk.Frame(window, style="Game.TFrame", padding=18)
        content.pack(fill="both", expand=True)
        ttk.Label(
            content,
            text="MULTIPLAYER OPTIONS",
            style="Title.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        options = (
            (
                "Starting cells (max)",
                self.mp_setup_cells_var,
                MIN_SETUP_CELLS,
                MAX_STARTING_CELLS,
            ),
            (
                "Drawing time (sec.)",
                self.mp_round_time_var,
                MIN_ROUND_TIME_SECONDS,
                MAX_ROUND_TIME_SECONDS,
            ),
            (
                "Match length (min.)",
                self.mp_game_time_var,
                MIN_GAME_TIME_SECONDS // 60,
                MAX_GAME_TIME_SECONDS // 60,
            ),
            (
                "Cells allowed per turn",
                self.mp_turn_cells_var,
                MIN_TURN_CELLS,
                MAX_TURN_CELLS,
            ),
            (
                "Generations per turn",
                self.mp_generations_var,
                MIN_GENERATIONS_PER_ROUND,
                MAX_GENERATIONS_PER_ROUND,
            ),
        )
        for row, (label, variable, lower, upper) in enumerate(options, start=1):
            ttk.Label(
                content, text=label, style="Hint.TLabel"
            ).grid(row=row, column=0, sticky="w", padx=(0, 18), pady=5)
            ttk.Spinbox(
                content,
                textvariable=variable,
                from_=lower,
                to=upper,
                width=9,
            ).grid(row=row, column=1, sticky="e", pady=5)

        def close_window():
            window.destroy()
            self.options_window = None

        ttk.Button(
            content,
            text="Close",
            style="Game.TButton",
            command=close_window,
        ).grid(row=8, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Label(
            content, text="Card draft (pick cards)", style="Hint.TLabel"
        ).grid(row=6, column=0, sticky="w", padx=(0, 18), pady=5)
        tk.Checkbutton(
            content,
            variable=self.mp_draft_var,
            text="On",
            background=BACKGROUND,
            foreground=TEXT,
            selectcolor=GRID,
            activebackground=BACKGROUND,
            activeforeground=TEXT,
            highlightthickness=0,
        ).grid(row=6, column=1, sticky="e", pady=5)
        ttk.Label(
            content, text="Robot difficulty (Test server)", style="Hint.TLabel"
        ).grid(row=7, column=0, sticky="w", padx=(0, 18), pady=5)
        ttk.Combobox(
            content,
            textvariable=self.mp_difficulty_var,
            values=tuple(BOT_DIFFICULTIES),
            state="readonly",
            width=9,
        ).grid(row=7, column=1, sticky="e", pady=5)
        window.protocol("WM_DELETE_WINDOW", close_window)
        window.geometry("420x470")
        window.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - 420) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - 470) // 2
        window.geometry(f"+{max(0, x)}+{max(0, y)}")

    def _unlock(self, key):
        achievements = self.settings.setdefault("achievements", {})
        if key in achievements or key not in ACHIEVEMENTS:
            return
        achievements[key] = datetime.datetime.now().strftime("%Y-%m-%d")
        save_settings(self.settings)
        title, description = ACHIEVEMENTS[key]
        self._show_toast(f"Achievement unlocked: {title}", description)

    def _show_toast(self, title, text):
        try:
            toast = tk.Toplevel(self.root)
            toast.overrideredirect(True)
            toast.configure(background="#ffd166")
            frame = tk.Frame(toast, background=BACKGROUND, padx=16, pady=10)
            frame.pack(padx=2, pady=2)
            tk.Label(
                frame, text=title, background=BACKGROUND, foreground="#ffd166",
                font=("Segoe UI", 12, "bold"),
            ).pack(anchor="w")
            tk.Label(
                frame, text=text, background=BACKGROUND, foreground=TEXT,
                font=("Segoe UI", 10),
            ).pack(anchor="w")
            toast.update_idletasks()
            x = self.root.winfo_rootx() + (self.root.winfo_width() - toast.winfo_width()) // 2
            y = self.root.winfo_rooty() + 20
            toast.geometry(f"+{max(0, x)}+{max(0, y)}")
            toast.after(3500, toast.destroy)
        except tk.TclError:
            return
        self._play_sound("event")

    def _show_achievements(self):
        window = tk.Toplevel(self.root)
        window.title("Achievements")
        window.configure(background=BACKGROUND)
        window.transient(self.root)
        content = ttk.Frame(window, style="Game.TFrame", padding=18)
        content.pack(fill="both", expand=True)
        unlocked = self.settings.get("achievements", {})
        ttk.Label(content, text="ACHIEVEMENTS", style="Title.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        ttk.Label(
            content,
            text=f"{len(unlocked)} of {len(ACHIEVEMENTS)} unlocked",
            style="Stats.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 10))
        for row, (key, (title, description)) in enumerate(ACHIEVEMENTS.items(), start=2):
            done = key in unlocked
            tk.Label(
                content,
                text="★" if done else "☆",
                background=BACKGROUND,
                foreground="#ffd166" if done else MUTED,
                font=("Segoe UI", 14),
            ).grid(row=row, column=0, padx=(0, 10))
            ttk.Label(
                content,
                text=f"{title} - {description}"
                + (f"  ({unlocked[key]})" if done else ""),
                style="Stats.TLabel" if done else "Hint.TLabel",
            ).grid(row=row, column=1, sticky="w")
        ttk.Button(
            content, text="Close", style="Game.TButton", command=window.destroy
        ).grid(row=len(ACHIEVEMENTS) + 2, column=0, columnspan=2, sticky="e", pady=(12, 0))

    def _toggle_colorblind(self):
        self.settings["colorblind"] = bool(self.colorblind_var.get())
        save_settings(self.settings)
        self.mp_draw_signature = None

    def _show_replay(self, replay):
        self.mp_replay_button.configure(state="normal")
        self.mp_result_wait_label.configure(text="")
        frames = replay.get("frames") or []
        if not frames:
            self.mp_result_wait_label.configure(text="Nothing to replay yet.")
            return
        if self.replay_window is not None and self.replay_window.winfo_exists():
            self.replay_window.destroy()
        window = tk.Toplevel(self.root)
        self.replay_window = window
        window.title("Replay")
        window.configure(background=BACKGROUND)
        window.transient(self.root)
        content = ttk.Frame(window, style="Game.TFrame", padding=14)
        content.pack(fill="both", expand=True)
        width, height = replay["width"], replay["height"]
        cell = min(700 / width, 460 / height)
        canvas = tk.Canvas(
            content, width=int(width * cell), height=int(height * cell),
            background=BACKGROUND, highlightthickness=1, highlightbackground=GRID,
        )
        canvas.pack()
        names = "   ".join(
            f"{player['name']}" for player in replay.get("players", [])
        )
        legend = ttk.Label(content, text=names, style="Stats.TLabel")
        legend.pack(pady=(6, 0))
        controls = ttk.Frame(content, style="Game.TFrame")
        controls.pack(fill="x", pady=(8, 0))
        position = tk.DoubleVar(value=0)
        label = ttk.Label(controls, text="", style="Hint.TLabel", width=18)
        state = {"index": 0, "playing": True, "after": None}
        zone = replay.get("neutral_zone")
        symbol_owner = {
            player["color"]: player["index"] for player in replay.get("players", [])
        }
        symbol_owner[VIRUS_COLOR] = "virus"

        def draw(index):
            canvas.delete("all")
            if replay["mode"] == "1v1":
                canvas.create_line(
                    width / 2 * cell, 0, width / 2 * cell, height * cell,
                    fill=TEXT, width=2,
                )
            else:
                canvas.create_line(width / 2 * cell, 0, width / 2 * cell, height * cell, fill=TEXT)
                canvas.create_line(0, height / 2 * cell, width * cell, height / 2 * cell, fill=TEXT)
            if zone:
                canvas.create_rectangle(
                    zone[0] * cell, zone[1] * cell, zone[2] * cell, zone[3] * cell,
                    outline=HILL_COLOR, dash=(6, 3), width=2,
                )
            margins = replay.get("margins") or []
            margin = margins[index] if index < len(margins) else 0
            if margin:
                inner = (margin * cell, margin * cell,
                         (width - margin) * cell, (height - margin) * cell)
                for x1, y1, x2, y2 in (
                    (0, 0, width * cell, inner[1]),
                    (0, inner[3], width * cell, height * cell),
                    (0, inner[1], inner[0], inner[3]),
                    (inner[2], inner[1], width * cell, inner[3]),
                ):
                    canvas.create_rectangle(x1, y1, x2, y2, fill=DEAD_ZONE_COLOR, outline="")
                canvas.create_rectangle(*inner, outline=ATTACK_COLOR, width=2)
            for x, y, color in frames[index]:
                canvas.create_rectangle(
                    x * cell + 0.5, y * cell + 0.5,
                    (x + 1) * cell - 0.5, (y + 1) * cell - 0.5,
                    fill=color, outline="",
                )
                if self.settings.get("colorblind") and cell >= 6:
                    owner = symbol_owner.get(color)
                    if owner is not None:
                        self._draw_cell_symbol(canvas, x * cell, y * cell, cell, owner)
            for flag_cells in replay.get("flags") or []:
                xs = [x for x, _y in flag_cells]
                ys = [y for _x, y in flag_cells]
                canvas.create_rectangle(
                    min(xs) * cell - 2, min(ys) * cell - 2,
                    (max(xs) + 1) * cell + 2, (max(ys) + 1) * cell + 2,
                    outline=FLAG_OUTLINE, width=2,
                )
            label.configure(text=f"Frame {index + 1} / {len(frames)}")

        def show(index):
            state["index"] = max(0, min(len(frames) - 1, int(index)))
            position.set(state["index"])
            draw(state["index"])

        def tick():
            state["after"] = None
            if not state["playing"]:
                return
            if state["index"] >= len(frames) - 1:
                state["playing"] = False
                play_button.configure(text="Play")
                return
            show(state["index"] + 1)
            state["after"] = window.after(ANIMATION_FRAME_MS, tick)

        def toggle():
            state["playing"] = not state["playing"]
            play_button.configure(text="Pause" if state["playing"] else "Play")
            if state["playing"]:
                if state["index"] >= len(frames) - 1:
                    show(0)
                tick()

        def step(delta):
            state["playing"] = False
            play_button.configure(text="Play")
            show(state["index"] + delta)

        def close():
            state["playing"] = False
            if state["after"] is not None:
                try:
                    window.after_cancel(state["after"])
                except tk.TclError:
                    pass
            window.destroy()
            self.replay_window = None

        play_button = ttk.Button(controls, text="Pause", style="Game.TButton", command=toggle)
        play_button.pack(side="left")
        ttk.Button(controls, text="<", style="Game.TButton", width=3,
                   command=lambda: step(-1)).pack(side="left", padx=(6, 0))
        ttk.Button(controls, text=">", style="Game.TButton", width=3,
                   command=lambda: step(1)).pack(side="left", padx=(4, 8))
        ttk.Scale(
            controls, from_=0, to=len(frames) - 1, variable=position,
            orient="horizontal", length=320,
            command=lambda value: step(float(value) - state["index"]),
        ).pack(side="left", fill="x", expand=True)
        label.pack(side="left", padx=(8, 0))
        ttk.Button(controls, text="Close", style="Game.TButton",
                   command=close).pack(side="right")
        window.protocol("WM_DELETE_WINDOW", close)
        show(0)
        state["after"] = window.after(ANIMATION_FRAME_MS, tick)

    def _show_play_vs_robot(self):
        """Quick start: a local game against robots, no setup needed."""
        if self._existing_hosted_game():
            return
        window = tk.Toplevel(self.root)
        window.title("Play vs robot")
        window.configure(background=BACKGROUND)
        window.resizable(False, False)
        window.transient(self.root)
        content = ttk.Frame(window, style="Game.TFrame", padding=18)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text="PLAY VS ROBOT", style="Title.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 12)
        )
        type_var = tk.StringVar(value=GAME_TYPES["classic"])
        board_var = tk.StringVar(value="Solo (1 vs 1)")
        difficulty_var = tk.StringVar(value=DEFAULT_BOT_DIFFICULTY)
        draft_var = tk.BooleanVar(value=False)
        rows = (
            ("Game type", ttk.Combobox(
                content, textvariable=type_var, values=tuple(GAME_TYPES.values()),
                state="readonly", width=20,
            )),
            ("Board", ttk.Combobox(
                content, textvariable=board_var,
                values=("Solo (1 vs 1)", "Duo (2 vs 2, robot teammate)"),
                state="readonly", width=20,
            )),
            ("Difficulty", ttk.Combobox(
                content, textvariable=difficulty_var,
                values=tuple(BOT_DIFFICULTIES), state="readonly", width=20,
            )),
        )
        for row, (label, widget) in enumerate(rows, start=1):
            ttk.Label(content, text=label, style="Hint.TLabel").grid(
                row=row, column=0, sticky="w", padx=(0, 14), pady=5
            )
            widget.grid(row=row, column=1, sticky="w", pady=5)
        tk.Checkbutton(
            content,
            text="Card draft (easier for beginners)",
            variable=draft_var,
            background=BACKGROUND,
            foreground=TEXT,
            selectcolor=GRID,
            activebackground=BACKGROUND,
            activeforeground=TEXT,
            highlightthickness=0,
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=5)
        description = ttk.Label(
            content, text=GAME_TYPE_DESCRIPTIONS["classic"], style="Hint.TLabel",
            wraplength=340, justify="left",
        )
        description.grid(row=5, column=0, columnspan=2, sticky="w", pady=(6, 10))
        rows[0][1].bind(
            "<<ComboboxSelected>>",
            lambda _event: description.configure(
                text=GAME_TYPE_DESCRIPTIONS[GAME_TYPE_BY_LABEL[type_var.get()]]
            ),
        )

        def start():
            name = self._mp_entry_value(self.mp_name_entry, self.mp_name_var) or "Player"
            color = self._selected_player_color() or PLAYER_COLORS[0]
            mode = "2v2" if board_var.get().startswith("Duo") else "1v1"
            window.destroy()
            self._start_hosting(
                mode, name, color, True, MAX_SETUP_CELLS, ROUND_TIME_LIMIT_SECONDS,
                GAME_TIME_LIMIT_SECONDS, DEFAULT_TURN_CELLS,
                DEFAULT_GENERATIONS_PER_ROUND,
                {
                    "game_type": GAME_TYPE_BY_LABEL[type_var.get()],
                    "draft": bool(draft_var.get()),
                    "bot_difficulty": difficulty_var.get(),
                },
            )

        buttons = ttk.Frame(content, style="Game.TFrame")
        buttons.grid(row=6, column=0, columnspan=2, sticky="e")
        ttk.Button(buttons, text="Cancel", style="Game.TButton",
                   command=window.destroy).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="Start", style="Game.TButton",
                   command=start).grid(row=0, column=1, padx=4)

    def _show_match_history(self):
        window = tk.Toplevel(self.root)
        window.title("Match history")
        window.configure(background=BACKGROUND)
        window.transient(self.root)
        content = ttk.Frame(window, style="Game.TFrame", padding=18)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text="MATCH HISTORY", style="Title.TLabel").pack(
            anchor="w", pady=(0, 10)
        )
        history = load_match_history()
        wins = sum(1 for entry in history if entry.get("result") == "win")
        losses = sum(1 for entry in history if entry.get("result") == "loss")
        ttk.Label(
            content,
            text=f"Wins: {wins}    Losses: {losses}    Games: {len(history)}",
            style="Stats.TLabel",
        ).pack(anchor="w", pady=(0, 10))
        if not history:
            text = "No multiplayer games played yet."
        else:
            rows = []
            for entry in reversed(history[-15:]):
                opponents = ", ".join(entry.get("players", []))
                robots = " (vs robots)" if entry.get("vs_robots") else ""
                rows.append(
                    f"{entry.get('date', '?')}  {entry.get('mode', '?')}{robots}  "
                    f"{'WIN ' if entry.get('result') == 'win' else 'LOSS'}  "
                    f"winner: {entry.get('winner', '?')}  "
                    f"rounds: {entry.get('rounds', '?')}\n    players: {opponents}"
                )
            text = "\n".join(rows)
        ttk.Label(
            content, text=text, style="Hint.TLabel", justify="left", wraplength=560
        ).pack(anchor="w", fill="both", expand=True)
        ttk.Button(
            content, text="Close", style="Game.TButton", command=window.destroy
        ).pack(anchor="e", pady=(12, 0))
