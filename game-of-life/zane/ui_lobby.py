"""Multiplayer setup: the Host/Join form, hosting a game, joining and LAN search.

LobbyMixin is part of MultiplayerMixin (ui_multiplayer.py).
"""
import threading
import tkinter as tk
from tkinter import messagebox
from tkinter import ttk

from game_core import *  # noqa: F401,F403
from ui_theme import *  # noqa: F401,F403
from game_server import GameClient, GameServer, discover_games, local_ipv4_address

class LobbyMixin:
    def _build_lobby_screen(self):
        """The Host / Join form shown before a multiplayer game."""
        self.multiplayer_frame = ttk.Frame(
            self.root, style="Game.TFrame", padding=24
        )
        self.multiplayer_frame.grid(row=0, column=0, sticky="nsew")
        self.multiplayer_frame.grid_remove()
        self.multiplayer_frame.columnconfigure(0, weight=1)
        self.multiplayer_frame.rowconfigure(0, weight=1)
        multiplayer_content = ttk.Frame(self.multiplayer_frame, style="Game.TFrame")
        multiplayer_content.grid(row=0, column=0)
        for column in range(4):
            multiplayer_content.columnconfigure(column, weight=1)
        self.mp_title_canvas = tk.Canvas(
            multiplayer_content,
            width=620,
            height=82,
            background=BACKGROUND,
            highlightthickness=0,
        )
        self.mp_title_canvas.grid(
            row=0, column=0, columnspan=4, pady=(0, 8)
        )
        self.mp_title_canvas.bind(
            "<Configure>",
            lambda _event: self._draw_pixel_text(
                self.mp_title_canvas, "MULTIPLAYER", ALIVE, 9
            ),
        )
        self.mp_description_label = ttk.Label(
            multiplayer_content,
            text="Wi-Fi/LAN only.",
            style="MultiplayerHint.TLabel",
            wraplength=520,
            justify="center",
        )
        self.mp_description_label.grid(
            row=1, column=0, columnspan=4, pady=(0, 20)
        )
        self.mp_disclaimer_label = ttk.Label(
            self.multiplayer_frame,
            text=(
                "* Share the room code only with people you trust.\n"
                "* Allow Python through Windows Firewall if asked.\n"
                "* Public internet play is not included yet."
            ),
            style="Hint.TLabel",
            justify="left",
            wraplength=320,
        )

        self.mp_name_label = ttk.Label(
            multiplayer_content, text="Your name", style="Hint.TLabel"
        )
        self.mp_name_var = tk.StringVar()
        self.mp_name_entry = ttk.Entry(
            multiplayer_content, textvariable=self.mp_name_var, width=22
        )
        self.mp_name_entry.grid(
            row=2, column=1, columnspan=2, sticky="w", pady=5
        )
        self.mp_mode_label = ttk.Label(
            multiplayer_content, text="Game mode", style="Hint.TLabel"
        )
        self.mp_mode_label.grid(
            row=3, column=0, columnspan=4, sticky="", pady=(8, 0)
        )
        self.mp_mode_var = tk.StringVar(value="Solo")
        self.mp_mode_menu = ttk.Combobox(
            multiplayer_content,
            textvariable=self.mp_mode_var,
            values=("Solo", "Duo", "Test server"),
            state="readonly",
            width=19,
        )
        self.mp_mode_menu.grid(
            row=4, column=0, columnspan=4, sticky="", pady=5
        )
        self.mp_game_type_label = ttk.Label(
            multiplayer_content, text="Game type", style="Hint.TLabel"
        )
        self.mp_game_type_var = tk.StringVar(value=GAME_TYPES["classic"])
        self.mp_game_type_menu = ttk.Combobox(
            multiplayer_content,
            textvariable=self.mp_game_type_var,
            values=tuple(GAME_TYPES.values()),
            state="readonly",
            width=19,
        )
        self.mp_game_type_menu.bind(
            "<<ComboboxSelected>>", lambda _event: self._update_game_type_description()
        )
        self.mp_game_type_description = ttk.Label(
            multiplayer_content,
            text=GAME_TYPE_DESCRIPTIONS["classic"],
            style="Hint.TLabel",
            wraplength=420,
            justify="center",
        )
        self.mp_draft_var = tk.BooleanVar(value=False)
        self.mp_difficulty_var = tk.StringVar(value=DEFAULT_BOT_DIFFICULTY)

        self.mp_color_label = ttk.Label(
            multiplayer_content, text="Your color", style="Hint.TLabel"
        )
        self.mp_color_var = tk.StringVar(value=PLAYER_COLOR_OPTIONS[0][0])
        self.mp_color_display_var = tk.StringVar()
        self.mp_color_menu = tk.Menubutton(
            multiplayer_content,
            textvariable=self.mp_color_display_var,
            width=23,
            anchor="center",
            background=PLAYER_COLOR_OPTIONS[0][1],
            foreground=BACKGROUND,
            activebackground=PLAYER_COLOR_OPTIONS[0][1],
            activeforeground=BACKGROUND,
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI", 8, "bold"),
            padx=0,
            pady=4,
            cursor="hand2",
        )
        self.mp_color_dropdown = tk.Menu(
            self.mp_color_menu, tearoff=False, activeborderwidth=0
        )
        self.mp_color_menu.configure(menu=self.mp_color_dropdown)
        for color_name, color_value in PLAYER_COLOR_OPTIONS:
            self.mp_color_dropdown.add_command(
                label=color_name,
                background=color_value,
                foreground=BACKGROUND,
                activebackground=color_value,
                activeforeground=BACKGROUND,
                command=lambda name=color_name: self._select_mp_color(name),
            )
        self.mp_color_menu.grid(
            row=6, column=0, columnspan=4, sticky="", pady=5
        )

        self.mp_color_label.grid(
            row=5, column=0, columnspan=4, sticky="", pady=(8, 0)
        )
        self.mp_setup_cells_var = tk.StringVar(value=str(MAX_SETUP_CELLS))
        self.mp_round_time_var = tk.StringVar(value=str(ROUND_TIME_LIMIT_SECONDS))
        self.mp_game_time_var = tk.StringVar(
            value=str(GAME_TIME_LIMIT_SECONDS // 60)
        )
        self.mp_turn_cells_var = tk.StringVar(value=str(DEFAULT_TURN_CELLS))
        self.mp_generations_var = tk.StringVar(
            value=str(DEFAULT_GENERATIONS_PER_ROUND)
        )

        self.mp_host_label = ttk.Label(
            multiplayer_content, text="Host address", style="Hint.TLabel"
        )
        self.mp_host_label.grid(row=6, column=0, sticky="e", padx=8, pady=5)
        self.mp_host_var = tk.StringVar()
        self.mp_host_entry = ttk.Entry(
            multiplayer_content, textvariable=self.mp_host_var, width=22
        )
        self.mp_host_entry.grid(row=6, column=1, columnspan=2, sticky="w", pady=5)
        self.mp_code_label = ttk.Label(
            multiplayer_content, text="Room code", style="Hint.TLabel"
        )
        self.mp_code_label.grid(row=7, column=0, sticky="e", padx=8, pady=5)
        self.mp_code_var = tk.StringVar()
        self.mp_code_entry = ttk.Entry(
            multiplayer_content, textvariable=self.mp_code_var, width=22
        )
        self.mp_code_entry.grid(row=7, column=1, columnspan=2, sticky="w", pady=5)
        self.mp_entry_placeholders = {}
        self._set_mp_entry_placeholder(
            self.mp_name_entry, self.mp_name_var, "Your name"
        )
        self._set_mp_entry_placeholder(
            self.mp_host_entry, self.mp_host_var, "Host address"
        )
        self._set_mp_entry_placeholder(
            self.mp_code_entry, self.mp_code_var, "Room code"
        )
        self.current_multiplayer_form = "host"
        self._update_mp_color_button()
        self.mp_host_actions = ttk.Frame(
            multiplayer_content, style="Game.TFrame"
        )
        self.mp_host_button = ttk.Button(
            self.mp_host_actions,
            text="Host game",
            style="Game.TButton",
            command=self._host_multiplayer_game,
        )
        self.mp_host_button.grid(row=0, column=0, padx=5)
        self.mp_options_button = ttk.Button(
            self.mp_host_actions,
            text="Options",
            style="Game.TButton",
            command=self._show_multiplayer_options,
        )
        self.mp_options_button.grid(row=0, column=1, padx=5)
        self.mp_host_actions.grid(
            row=8, column=0, columnspan=4, pady=(14, 5)
        )
        self.mp_join_button = tk.Button(
            multiplayer_content,
            text="Join game",
            command=self._join_multiplayer_game,
            background=ALIVE,
            foreground=BACKGROUND,
            activebackground=ALIVE,
            activeforeground=BACKGROUND,
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI", 10, "bold"),
            padx=14,
            pady=8,
            cursor="hand2",
        )
        self.mp_join_button.grid(row=8, column=2, sticky="w", pady=(14, 5))
        self.mp_find_button = ttk.Button(
            multiplayer_content,
            text="Find games on this Wi-Fi",
            style="Game.TButton",
            command=self._find_lan_games,
        )
        self.mp_found_frame = ttk.Frame(multiplayer_content, style="Game.TFrame")
        self.mp_back_button = ttk.Button(
            self.multiplayer_frame,
            text="Back to mode selection",
            style="Game.TButton",
            command=self.show_mode_selection,
        )
        self.mp_back_button.place(
            relx=0, rely=1, x=20, y=-16, anchor="sw"
        )
        ttk.Button(
            self.multiplayer_frame,
            text="How to play",
            style="Game.TButton",
            command=self._show_how_to_play,
        ).place(relx=0.5, rely=1, y=-16, anchor="s")


    def _toggle_main_multiplayer_choices(self):
        self.main_multiplayer_expanded = not self.main_multiplayer_expanded
        if self.main_multiplayer_expanded:
            self.main_multiplayer_choices.grid()
        else:
            self.main_multiplayer_choices.grid_remove()

    def _set_mp_entry_placeholder(self, entry, variable, placeholder):
        self.mp_entry_placeholders[entry] = placeholder
        variable.set(placeholder)
        entry.configure(foreground=MUTED)
        entry.bind(
            "<FocusIn>", self._clear_mp_entry_placeholder, add="+"
        )
        entry.bind(
            "<FocusOut>", self._restore_mp_entry_placeholder, add="+"
        )

    def _clear_mp_entry_placeholder(self, event):
        entry = event.widget
        if entry.get() == self.mp_entry_placeholders.get(entry):
            entry.delete(0, tk.END)
            entry.configure(foreground=TEXT)

    def _restore_mp_entry_placeholder(self, event):
        entry = event.widget
        if not entry.get().strip():
            entry.insert(0, self.mp_entry_placeholders[entry])
            entry.configure(foreground=MUTED)

    def _mp_entry_value(self, entry, variable):
        value = variable.get().strip()
        if value == self.mp_entry_placeholders.get(entry):
            return ""
        return value

    def _select_mp_color(self, color_name):
        self.mp_color_var.set(color_name)
        self._update_mp_color_button()

    def _update_mp_color_button(self):
        color_name = self.mp_color_var.get()
        color_value = PLAYER_COLOR_BY_NAME[color_name]
        if self.current_multiplayer_form == "join":
            display_text = f"Your color: {color_name}"
        else:
            display_text = color_name
        self.mp_color_display_var.set(display_text)
        self.mp_color_menu.configure(
            background=color_value,
            foreground=BACKGROUND,
            activebackground=color_value,
            activeforeground=BACKGROUND,
        )

    def _open_multiplayer_form(self, form):
        self.main_multiplayer_expanded = False
        self.main_multiplayer_choices.grid_remove()
        self.mp_description_label.configure(text="Wi-Fi/LAN only.")
        self._show_multiplayer_form(form)
        self._show_screen(self.multiplayer_frame, "multiplayer")

    def _hide_multiplayer_form(self):
        self.mp_disclaimer_label.place_forget()
        self.mp_back_button.place_forget()
        for widget in (
            self.mp_name_label,
            self.mp_name_entry,
            self.mp_mode_label,
            self.mp_mode_menu,
            self.mp_game_type_label,
            self.mp_game_type_menu,
            self.mp_game_type_description,
            self.mp_color_label,
            self.mp_color_menu,
            self.mp_host_label,
            self.mp_host_entry,
            self.mp_code_label,
            self.mp_code_entry,
            self.mp_join_button,
            self.mp_host_actions,
            self.mp_find_button,
            self.mp_found_frame,
        ):
            widget.grid_remove()

    def _show_multiplayer_form(self, form):
        self._hide_multiplayer_form()
        self.current_multiplayer_form = form
        self._update_mp_color_button()

        self.mp_back_button.place(
            relx=0, rely=1, x=20, y=-16, anchor="sw"
        )
        self.mp_name_entry.grid(
            row=2, column=0, columnspan=4, sticky="", pady=5
        )

        if form == "host":
            self.mp_mode_label.grid(
                row=3, column=0, columnspan=4, sticky="", pady=(8, 0)
            )
            self.mp_mode_menu.grid(
                row=4, column=0, columnspan=4, sticky="", pady=5
            )
            self.mp_game_type_label.grid(
                row=5, column=0, columnspan=4, sticky="", pady=(8, 0)
            )
            self.mp_game_type_menu.grid(
                row=6, column=0, columnspan=4, sticky="", pady=5
            )
            self.mp_game_type_description.grid(
                row=7, column=0, columnspan=4, sticky="", pady=(0, 4)
            )
            self.mp_color_label.grid(
                row=8, column=0, columnspan=4, sticky="", pady=(8, 0)
            )
            self.mp_color_menu.grid(
                row=9, column=0, columnspan=4, sticky="", pady=5
            )
            self.mp_host_actions.grid(
                row=10, column=0, columnspan=4, pady=(14, 5)
            )
        else:
            self.mp_color_menu.grid(
                row=3, column=0, columnspan=4, sticky="", pady=5
            )
            self.mp_host_entry.grid(
                row=4, column=0, columnspan=4, sticky="", pady=5
            )
            self.mp_code_entry.grid(
                row=5, column=0, columnspan=4, sticky="", pady=5
            )
            self.mp_join_button.grid(
                row=6, column=1, columnspan=2, sticky="", pady=(14, 5)
            )
            self.mp_find_button.grid(
                row=7, column=0, columnspan=4, sticky="", pady=(10, 2)
            )
            self.mp_found_frame.grid(
                row=8, column=0, columnspan=4, sticky="", pady=(2, 0)
            )
            self.mp_disclaimer_label.place(
                relx=1, rely=1, x=-20, y=-16, anchor="se"
            )

    def _host_multiplayer_game(self):
        name = self._mp_entry_value(
            self.mp_name_entry, self.mp_name_var
        ) or "Player"
        color = self._selected_player_color()
        if color is None or self._existing_hosted_game():
            return
        settings = self._read_host_settings()
        if settings is None:
            return
        (
            mode,
            setup_cells,
            round_seconds,
            game_seconds,
            turn_cells,
            test_server,
            generations,
            extra_options,
        ) = settings
        self._start_hosting(
            mode, name, color, test_server, setup_cells, round_seconds,
            game_seconds, turn_cells, generations, extra_options,
        )

    def _start_hosting(
        self, mode, name, color, test_server, setup_cells, round_seconds,
        game_seconds, turn_cells, generations, extra_options,
    ):
        self._set_multiplayer_connecting(True)
        self.mp_connection_label.configure(
            text=(
                "Starting local test server..."
                if test_server
                else "Starting game host..."
            )
        )
        threading.Thread(
            target=self._host_worker,
            args=(
                mode,
                name,
                color,
                test_server,
                setup_cells,
                round_seconds,
                game_seconds,
                turn_cells,
                generations,
                extra_options,
            ),
            daemon=True,
        ).start()

    def _update_game_type_description(self):
        game_type = GAME_TYPE_BY_LABEL.get(self.mp_game_type_var.get(), "classic")
        self.mp_game_type_description.configure(
            text=GAME_TYPE_DESCRIPTIONS[game_type]
        )
        self.root.focus_set()

    def _selected_player_color(self):
        color = PLAYER_COLOR_BY_NAME.get(self.mp_color_var.get())
        if color is None:
            messagebox.showerror(
                "Player color", "Choose one of the 10 available colors.", parent=self.root
            )
        return color

    def _existing_hosted_game(self):
        if self.hosted_server is None or not self.hosted_server.thread.is_alive():
            return False
        with self.hosted_server.room.lock:
            finished = self.hosted_server.room.phase == "finished"
        if finished:
            # The old game is over, so it is safe to shut it down and host anew.
            # Close it synchronously so the port is free before re-binding.
            old_server = self.hosted_server
            self.hosted_server = None
            try:
                old_server.close()
            except OSError:
                LOGGER.exception("Could not close the previous game host.")
            return False
        messagebox.showerror(
            "Game already hosted",
            "This app is still hosting your previous game. Rejoin it with the "
            "saved host address and room code, or close and reopen the app to "
            "start a new game.",
            parent=self.root,
        )
        return True

    def _read_host_settings(self):
        selected_mode = self.mp_mode_var.get()
        try:
            setup_cells = int(self.mp_setup_cells_var.get())
            round_seconds = int(self.mp_round_time_var.get())
            game_minutes = int(self.mp_game_time_var.get())
            turn_cells = int(self.mp_turn_cells_var.get())
            generations = int(self.mp_generations_var.get())
        except ValueError:
            messagebox.showerror(
                "Game settings",
                "Enter whole numbers for all game settings.",
                parent=self.root,
            )
            return None

        if selected_mode not in ("Solo", "Duo", "Test server"):
            messagebox.showerror(
                "Game settings",
                "Choose Solo, Duo, or Test server.",
                parent=self.root,
            )
            return None
        if not MIN_SETUP_CELLS <= setup_cells <= MAX_STARTING_CELLS:
            messagebox.showerror(
                "Game settings",
                f"Starting cells must be between {MIN_SETUP_CELLS} and "
                f"{MAX_STARTING_CELLS}.",
                parent=self.root,
            )
            return None
        if not MIN_ROUND_TIME_SECONDS <= round_seconds <= MAX_ROUND_TIME_SECONDS:
            messagebox.showerror(
                "Game settings",
                f"Drawing time must be between {MIN_ROUND_TIME_SECONDS} and "
                f"{MAX_ROUND_TIME_SECONDS} seconds.",
                parent=self.root,
            )
            return None
        min_game_minutes = MIN_GAME_TIME_SECONDS // 60
        max_game_minutes = MAX_GAME_TIME_SECONDS // 60
        if not min_game_minutes <= game_minutes <= max_game_minutes:
            messagebox.showerror(
                "Game settings",
                f"Game length must be between {min_game_minutes} and "
                f"{max_game_minutes} minutes.",
                parent=self.root,
            )
            return None
        if not MIN_TURN_CELLS <= turn_cells <= MAX_TURN_CELLS:
            messagebox.showerror(
                "Game settings",
                f"Cells per turn must be between {MIN_TURN_CELLS} and "
                f"{MAX_TURN_CELLS}.",
                parent=self.root,
            )
            return None
        if not (
            MIN_GENERATIONS_PER_ROUND <= generations <= MAX_GENERATIONS_PER_ROUND
        ):
            messagebox.showerror(
                "Game settings",
                f"Generations per turn must be between "
                f"{MIN_GENERATIONS_PER_ROUND} and {MAX_GENERATIONS_PER_ROUND}.",
                parent=self.root,
            )
            return None
        game_type = GAME_TYPE_BY_LABEL.get(self.mp_game_type_var.get())
        if game_type is None:
            messagebox.showerror(
                "Game settings", "Choose a game type.", parent=self.root
            )
            return None
        difficulty = self.mp_difficulty_var.get()
        if difficulty not in BOT_DIFFICULTIES:
            difficulty = DEFAULT_BOT_DIFFICULTY
        mode = "2v2" if selected_mode == "Duo" else "1v1"
        test_server = selected_mode == "Test server"
        return (
            mode,
            setup_cells,
            round_seconds,
            game_minutes * 60,
            turn_cells,
            test_server,
            generations,
            {
                "game_type": game_type,
                "draft": bool(self.mp_draft_var.get()),
                "bot_difficulty": difficulty,
            },
        )

    def _host_worker(
        self,
        mode,
        name,
        color,
        test_server=False,
        setup_cells=MAX_SETUP_CELLS,
        round_seconds=ROUND_TIME_LIMIT_SECONDS,
        game_seconds=GAME_TIME_LIMIT_SECONDS,
        turn_cells=DEFAULT_TURN_CELLS,
        generations=DEFAULT_GENERATIONS_PER_ROUND,
        extra_options=None,
    ):
        extra_options = extra_options or {}
        server = None
        try:
            host_address = "127.0.0.1" if test_server else local_ipv4_address()
            server = GameServer(
                mode,
                generations_per_round=generations,
                host_name=name,
                announce=not test_server,
                game_type=extra_options.get("game_type", "classic"),
                draft=extra_options.get("draft", False),
                bot_difficulty=extra_options.get(
                    "bot_difficulty", DEFAULT_BOT_DIFFICULTY
                ),
                bind_address=host_address,
                bot_enabled=test_server,
                max_setup_cells=setup_cells,
                round_time_limit_seconds=round_seconds,
                game_time_limit_seconds=game_seconds,
                max_turn_cells=turn_cells,
            )
            server.start()
            client = GameClient(host_address, name, server.room_code, color)
            state = client.join()
            self.multiplayer_queue.put(
                (
                    "connected",
                    {
                        "server": server,
                        "client": client,
                        "state": state,
                        "host_address": host_address,
                        "room_code": server.room_code,
                        "connection": (
                            ""
                            if test_server
                            else (
                                f"Host address: {host_address}  "
                                f"Room code: {server.room_code}"
                            )
                        ),
                    },
                )
            )
        except (OSError, ValueError, ConnectionError) as error:
            if server is not None:
                server.close()
            self.multiplayer_queue.put(("error", f"Could not host game: {error}"))

    def _join_multiplayer_game(self):
        host = self._mp_entry_value(self.mp_host_entry, self.mp_host_var)
        room_code = self._mp_entry_value(self.mp_code_entry, self.mp_code_var)
        name = self._mp_entry_value(
            self.mp_name_entry, self.mp_name_var
        ) or "Player"
        color = self._selected_player_color()
        if color is None:
            return
        if not host or not room_code:
            messagebox.showerror(
                "Multiplayer",
                "Enter the host address and room code.",
                parent=self.root,
            )
            return
        self._set_multiplayer_connecting(True)
        self.mp_connection_label.configure(text=f"Connecting to {host}...")
        threading.Thread(
            target=self._join_worker,
            args=(host, name, room_code, color),
            daemon=True,
        ).start()

    def _join_worker(self, host, name, room_code, color):
        try:
            client = GameClient(host, name, room_code, color)
            state = client.join()
            self.multiplayer_queue.put(
                (
                    "connected",
                    {
                        "server": None,
                        "client": client,
                        "state": state,
                        "host_address": host,
                        "room_code": room_code,
                        "connection": f"Connected to {host}",
                    },
                )
            )
        except (OSError, ValueError, ConnectionError) as error:
            self.multiplayer_queue.put(("error", f"Could not join game: {error}"))

    def _set_multiplayer_connecting(self, connecting):
        self.multiplayer_connecting = connecting
        state = "disabled" if connecting else "normal"
        self.mp_host_button.configure(state=state)
        self.mp_join_button.configure(state=state)
        self.mp_options_button.configure(state=state)
        self.mp_back_button.configure(state=state)

    def _find_lan_games(self):
        if self.mp_discovering:
            return
        self.mp_discovering = True
        self.mp_find_button.configure(state="disabled", text="Searching...")

        def worker():
            try:
                games = discover_games()
            except OSError as error:
                self.multiplayer_queue.put(("discovered", {"error": str(error)}))
                return
            self.multiplayer_queue.put(("discovered", {"games": games}))

        threading.Thread(target=worker, daemon=True).start()

    def _show_discovered_games(self, result):
        self.mp_discovering = False
        self.mp_find_button.configure(state="normal", text="Find games on this Wi-Fi")
        for child in self.mp_found_frame.winfo_children():
            child.destroy()
        games = result.get("games", [])
        if "error" in result:
            message = f"Search failed: {result['error']}"
        elif not games:
            message = "No games found. Ask the host for their address."
        else:
            message = "Click a game to fill in its address, then enter the room code:"
        ttk.Label(self.mp_found_frame, text=message, style="Hint.TLabel").grid(
            row=0, column=0, pady=(0, 4)
        )
        for row, game in enumerate(games, start=1):
            full = game["players"] >= game["capacity"] or game["phase"] not in (
                "lobby",
            )
            label = (
                f"{game['name']}'s {game['mode']} {game.get('game_type', 'Classic')} game  "
                f"({game['players']}/{game['capacity']})  {game['host']}"
                + ("  - in progress" if full else "")
            )
            ttk.Button(
                self.mp_found_frame,
                text=label,
                style="Game.TButton",
                command=lambda host=game["host"]: self._use_discovered_host(host),
            ).grid(row=row, column=0, sticky="ew", pady=2)

    def _use_discovered_host(self, host):
        self.mp_host_var.set(host)
        self.mp_host_entry.configure(foreground=TEXT)
        self.mp_code_entry.focus_set()
