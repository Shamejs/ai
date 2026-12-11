"""Multiplayer game screen: the shared board, cards, preview, animation, results.

MultiplayerMixin is combined into the main GameOfLife window (game_ui.py).
"""
import datetime
import queue
import random
import threading
import time
import tkinter as tk
from tkinter import messagebox
from tkinter import ttk

from game_core import *  # noqa: F401,F403
from ui_theme import *  # noqa: F401,F403

from ui_lobby import LobbyMixin


class MultiplayerMixin(LobbyMixin):
    def _build_multiplayer_screens(self):
        """The multiplayer board and the results screen."""
        self._build_lobby_screen()
        self.multiplayer_game_frame = ttk.Frame(
            self.root, style="Game.TFrame", padding=(14, 12)
        )
        self.multiplayer_game_frame.grid(row=0, column=0, sticky="nsew")
        self.multiplayer_game_frame.grid_remove()
        self.multiplayer_game_frame.columnconfigure(0, weight=1)
        self.multiplayer_game_frame.rowconfigure(1, weight=1)
        self.mp_status_label = ttk.Label(
            self.multiplayer_game_frame,
            style="Title.TLabel",
            text="Connecting...",
        )
        self.mp_status_label.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.mp_canvas = tk.Canvas(
            self.multiplayer_game_frame,
            background=BACKGROUND,
            highlightthickness=1,
            highlightbackground=GRID,
        )
        self.mp_canvas.grid(row=1, column=0, sticky="nsew")
        self.mp_canvas.bind("<Configure>", lambda _event: self._draw_multiplayer_board())
        self.mp_canvas.bind("<Button-1>", self._multiplayer_canvas_click)
        self.mp_canvas.bind("<B1-Motion>", self._multiplayer_canvas_drag)
        self.mp_canvas.bind("<ButtonRelease-1>", self._multiplayer_canvas_release)
        reactions_frame = ttk.Frame(
            self.multiplayer_game_frame, style="Game.TFrame"
        )
        reactions_frame.grid(row=2, column=0, sticky="e", pady=(8, 0))
        self.mp_card_frame = ttk.Frame(
            self.multiplayer_game_frame, style="Game.TFrame"
        )
        self.mp_card_frame.grid(row=2, column=0, sticky="w", pady=(8, 0))
        ttk.Label(self.mp_card_frame, text="Your cards:", style="Stats.TLabel").grid(
            row=0, column=0, padx=(0, 8)
        )
        self.mp_card_buttons = []
        for slot in range(DRAFT_HAND_SIZE):
            button = tk.Button(
                self.mp_card_frame,
                text="",
                command=lambda index=slot: self._select_card(index),
                background=GRID,
                foreground=TEXT,
                activebackground=TOOL_HOVER_BACKGROUND,
                activeforeground=TEXT,
                relief=tk.FLAT,
                borderwidth=0,
                highlightthickness=0,
                font=("Segoe UI", 9, "bold"),
                padx=10,
                pady=4,
                justify="center",
                cursor="hand2",
            )
            button.grid(row=0, column=1 + slot, padx=3)
            self.mp_card_buttons.append(button)
        ttk.Button(
            self.mp_card_frame,
            text="Rotate (T)",
            style="Game.TButton",
            command=self._rotate_card,
        ).grid(row=0, column=1 + DRAFT_HAND_SIZE, padx=(8, 0))
        self.mp_card_frame.grid_remove()
        for column, reaction in enumerate(("happy", "sad", "angry")):
            tk.Button(
                reactions_frame,
                text=REACTION_EMOJIS[reaction],
                command=lambda selected=reaction: self._send_multiplayer_reaction(
                    selected
                ),
                background=BACKGROUND,
                foreground=TEXT,
                activebackground=BACKGROUND,
                activeforeground=TEXT,
                relief=tk.FLAT,
                borderwidth=0,
                highlightthickness=0,
                font=("Segoe UI Emoji", 20),
                padx=4,
                pady=2,
                cursor="hand2",
            ).grid(row=0, column=column, padx=4)
        for offset, (chat_key, chat_text) in enumerate(QUICK_CHAT.items()):
            tk.Button(
                reactions_frame,
                text=chat_text,
                command=lambda selected=chat_key: self._send_multiplayer_reaction(
                    selected
                ),
                background=GRID,
                foreground=TEXT,
                activebackground=TOOL_HOVER_BACKGROUND,
                activeforeground=TEXT,
                relief=tk.FLAT,
                borderwidth=0,
                highlightthickness=0,
                font=("Segoe UI", 9, "bold"),
                padx=8,
                pady=4,
                cursor="hand2",
            ).grid(row=0, column=3 + offset, padx=(12 if offset == 0 else 4, 4))
        mp_controls = ttk.Frame(self.multiplayer_game_frame, style="Game.TFrame")
        mp_controls.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        mp_controls.columnconfigure(0, weight=1)
        mp_actions = ttk.Frame(mp_controls, style="Game.TFrame")
        mp_actions.grid(row=0, column=0, sticky="w")
        self.mp_submit_turn_button = ttk.Button(
            mp_actions,
            text="Submit turn (Space)",
            style="Game.TButton",
            command=self._submit_multiplayer_turn,
            state="disabled",
        )
        self.mp_submit_turn_button.grid(row=0, column=0, padx=(0, 8))
        self.mp_erase_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            mp_actions,
            text="Eraser",
            variable=self.mp_erase_var,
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
            padx=12,
            pady=6,
        ).grid(row=0, column=1, padx=(0, 8))
        self.mp_preview_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            mp_actions,
            text="Preview (G)",
            variable=self.mp_preview_var,
            command=self._redraw_multiplayer_board,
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
            padx=12,
            pady=6,
        ).grid(row=0, column=2, padx=(0, 8))
        self.mp_score_label = ttk.Label(
            mp_actions, style="Stats.TLabel", text=""
        )
        self.mp_score_label.grid(row=0, column=3, padx=(8, 0))
        self.mp_navigation_frame = ttk.Frame(mp_controls, style="Game.TFrame")
        self.mp_navigation_frame.grid(row=0, column=1, sticky="e")
        self.mp_start_button = ttk.Button(
            self.mp_navigation_frame,
            text="Start game",
            style="Game.TButton",
            command=self._start_multiplayer_game,
        )
        self.mp_start_button.grid(row=0, column=0, padx=(0, 8))
        self.mp_leave_button = ttk.Button(
            self.mp_navigation_frame,
            text="Leave game",
            style="Game.TButton",
            command=self._leave_multiplayer_game,
        )
        self.mp_leave_button.grid(row=0, column=1)
        ttk.Button(
            self.mp_navigation_frame,
            text="How to play (H)",
            style="Game.TButton",
            command=self._show_how_to_play,
        ).grid(row=0, column=2, padx=(8, 0))
        self.mp_connection_label = ttk.Label(
            self.multiplayer_game_frame, style="Hint.TLabel", text=""
        )
        self.mp_connection_label.grid(row=5, column=0, sticky="w", pady=(8, 0))
        self.mp_instruction_label = ttk.Label(
            self.multiplayer_game_frame,
            text=(
                "Setup: draw in your territory. Each turn: add cells at home or "
                "draw red cells on an enemy to destroy theirs; Space submits. "
                "E/Shift: eraser.  G: preview.  H: how to play."
            ),
            style="Hint.TLabel",
            anchor="center",
        )
        self.mp_instruction_label.grid(
            row=4, column=0, sticky="ew", pady=(6, 0)
        )

        self.multiplayer_result_frame = ttk.Frame(
            self.root, style="Game.TFrame", padding=32
        )
        self.multiplayer_result_frame.grid(row=0, column=0, sticky="nsew")
        self.multiplayer_result_frame.grid_remove()
        self.multiplayer_result_frame.columnconfigure(0, weight=1)
        self.multiplayer_result_frame.rowconfigure(0, weight=1)
        result_content = ttk.Frame(
            self.multiplayer_result_frame, style="Game.TFrame"
        )
        result_content.grid(row=0, column=0)
        self.mp_result_outcome = ttk.Label(
            result_content, style="Title.TLabel", text=""
        )
        self.mp_result_outcome.grid(row=0, column=0, pady=(0, 12))
        self.mp_result_heading = ttk.Label(
            result_content,
            style="Celebration.TLabel",
            text="",
            justify="center",
            wraplength=700,
        )
        self.mp_result_heading.grid(row=1, column=0, pady=(0, 12))
        self.mp_result_fact = ttk.Label(
            result_content,
            style="Hint.TLabel",
            text="",
            justify="center",
            wraplength=600,
        )
        self.mp_result_fact.grid(row=3, column=0, pady=(0, 24))
        self.mp_result_stats = ttk.Label(
            result_content,
            style="Stats.TLabel",
            text="",
            justify="center",
        )
        self.mp_result_stats.grid(row=2, column=0, pady=(0, 16))
        result_buttons = ttk.Frame(result_content, style="Game.TFrame")
        result_buttons.grid(row=4, column=0)
        self.mp_rematch_button = ttk.Button(
            result_buttons,
            text="Rematch",
            style="Game.TButton",
            command=self._request_rematch,
        )
        self.mp_rematch_button.grid(row=0, column=0, padx=6)
        self.mp_replay_button = ttk.Button(
            result_buttons,
            text="Watch replay",
            style="Game.TButton",
            command=self._request_replay,
        )
        self.mp_replay_button.grid(row=0, column=2, padx=6)
        ttk.Button(
            result_buttons,
            text="Back to start",
            style="Game.TButton",
            command=self._leave_multiplayer_game,
        ).grid(row=0, column=1, padx=6)
        self.mp_result_wait_label = ttk.Label(
            result_content, style="Hint.TLabel", text=""
        )
        self.mp_result_wait_label.grid(row=5, column=0, pady=(10, 0))
        self.root.after(100, self._process_multiplayer_queue)


    def _leave_multiplayer_game(self):
        client = self.multiplayer_client
        server = self.multiplayer_server
        finished = (
            self.multiplayer_state is not None
            and self.multiplayer_state["phase"] == "finished"
        )
        if server is not None and not finished:
            # Keep hosting a game that is still running so others can play on.
            self.hosted_server = server
        self._stop_multiplayer_animation()
        self.mp_banner_text = ""
        self.multiplayer_stop.set()
        self.multiplayer_poll_started = False
        self.multiplayer_client = None
        self.multiplayer_server = None
        self.multiplayer_state = None
        self.mp_erase_var.set(False)
        self.mp_shift_erasing = False
        self.multiplayer_busy = False
        self._set_multiplayer_connecting(False)
        self._show_screen(self.mode_frame, "menu")

        def cleanup():
            if client is not None:
                try:
                    client.leave_game()
                except (OSError, ValueError, ConnectionError) as error:
                    self.multiplayer_queue.put(
                        ("error", f"Could not notify the host that you left: {error}")
                    )
            if server is not None and finished:
                try:
                    server.close()
                except OSError:
                    LOGGER.exception("Could not close the finished game host.")
                if self.hosted_server is server:
                    self.hosted_server = None
        threading.Thread(target=cleanup, daemon=True).start()

    def _request_replay(self):
        client = self.multiplayer_client
        if client is None:
            return
        self.mp_replay_button.configure(state="disabled")
        self.mp_result_wait_label.configure(text="Loading replay...")

        def worker():
            try:
                replay = client.get_replay()
            except (OSError, ValueError, ConnectionError) as error:
                self.multiplayer_queue.put(("replay_error", str(error)))
                return
            self.multiplayer_queue.put(("replay", replay))

        threading.Thread(target=worker, daemon=True).start()

    def _start_multiplayer_polling(self):
        if self.multiplayer_poll_started:
            return
        client = self.multiplayer_client
        if client is None:
            return
        self.multiplayer_poll_started = True
        self.multiplayer_stop = threading.Event()
        threading.Thread(
            target=self._multiplayer_poll_worker,
            args=(client, self.multiplayer_stop),
            daemon=True,
        ).start()

    def _multiplayer_poll_worker(self, client, stop_event):
        while not stop_event.is_set():
            try:
                state = client.get_state(self.mp_frames_id)
                self.multiplayer_queue.put(("state", state))
            except (OSError, ValueError, ConnectionError) as error:
                self.multiplayer_queue.put(("error", f"Connection lost: {error}"))
                return
            stop_event.wait(0.5)

    def _process_multiplayer_queue(self):
        try:
            while True:
                kind, payload = self.multiplayer_queue.get_nowait()
                if kind == "connected":
                    self.multiplayer_server = payload["server"]
                    if self.multiplayer_server is not None:
                        self.hosted_server = self.multiplayer_server
                    self.multiplayer_client = payload["client"]
                    self.multiplayer_state = payload["state"]
                    # Don't replay animations from before we joined.
                    self.mp_frames_id = payload["state"].get("frames_id")
                    self.mp_last_event_id = payload["state"].get("event", {}).get("id")
                    self.mp_draw_signature = None
                    self.mp_recorded_match = None
                    self.mp_host_var.set(payload["host_address"])
                    self.mp_code_var.set(payload["room_code"])
                    self._set_multiplayer_connecting(False)
                    self.mp_connection_label.configure(text=payload["connection"])
                    self.mp_start_button.configure(state="normal")
                    self._show_screen(self.multiplayer_game_frame, "multiplayer_game")
                    self._start_multiplayer_polling()
                    self._draw_multiplayer_board()
                    self._show_how_to_play_once()
                elif kind == "state":
                    if self.multiplayer_client is None:
                        continue
                    self._receive_multiplayer_state(payload)
                elif kind == "action_done":
                    if self.multiplayer_client is None:
                        continue
                    self.multiplayer_busy = False
                    self.mp_stroke.clear()
                    self.mp_last_cell = None
                    self.mp_card = None
                    self._receive_multiplayer_state(payload)
                elif kind == "discovered":
                    self._show_discovered_games(payload)
                elif kind == "replay":
                    self._show_replay(payload)
                elif kind == "replay_error":
                    self.mp_result_wait_label.configure(
                        text=f"Could not load the replay: {payload}"
                    )
                elif kind == "action_error":
                    self.multiplayer_busy = False
                    if self.current_screen == "multiplayer_result":
                        self.mp_rematch_button.configure(state="normal")
                        self.mp_result_wait_label.configure(
                            text=f"Rematch failed: {payload}"
                        )
                    self.mp_connection_label.configure(
                        text=f"Action failed: {payload}"
                    )
                    self._draw_multiplayer_board()
                elif kind == "reaction_error":
                    self.mp_connection_label.configure(
                        text=f"Reaction failed: {payload}"
                    )
                elif kind == "error":
                    if self.current_screen == "multiplayer_game":
                        self.multiplayer_busy = False
                        self.mp_connection_label.configure(text=str(payload))
                        self._draw_multiplayer_board()
                    else:
                        self._set_multiplayer_connecting(False)
                        self.mp_connection_label.configure(text=str(payload))
                        if self.current_screen in ("menu", "multiplayer"):
                            messagebox.showerror(
                                "Multiplayer", str(payload), parent=self.root
                            )
        except queue.Empty:
            pass
        self.root.after(100, self._process_multiplayer_queue)

    def _send_multiplayer_action(self, action, cells=None, round_number=None,
                                 card=None):
        if self.multiplayer_busy or self.multiplayer_client is None:
            return
        self.multiplayer_busy = True
        self.mp_start_button.configure(state="disabled")
        self.mp_submit_turn_button.configure(state="disabled")
        client = self.multiplayer_client

        def send():
            try:
                if action == "start":
                    state = client.start_game()
                elif action == "rematch":
                    state = client.rematch()
                elif action == "erase":
                    state = client.erase_cells(cells, round_number)
                else:
                    state = client.submit_stroke(cells, round_number, card)
                self.multiplayer_queue.put(("action_done", state))
            except (OSError, ValueError, ConnectionError) as error:
                self.multiplayer_queue.put(("action_error", str(error)))

        threading.Thread(target=send, daemon=True).start()

    def _send_multiplayer_reaction(self, reaction):
        if (
            self.multiplayer_client is None
            or self.multiplayer_state is None
            or self.multiplayer_state["phase"] not in ("setup", "action")
        ):
            return
        client = self.multiplayer_client

        def send():
            try:
                client.react(reaction)
            except (OSError, ValueError, ConnectionError) as error:
                self.multiplayer_queue.put(("reaction_error", str(error)))

        threading.Thread(target=send, daemon=True).start()

    def _start_multiplayer_game(self):
        if (
            self.multiplayer_state is None
            or self.multiplayer_client is None
            or self.multiplayer_client.player_index != 0
        ):
            return
        self._send_multiplayer_action("start")

    @staticmethod
    def _team_for_player(player_index, mode):
        return player_index if mode == "1v1" else player_index % 2

    def _mp_territory_at(self, x, y):
        state = self.multiplayer_state
        zone = state.get("neutral_zone")
        return board_territory(
            state["mode"], state["width"], state["height"], x, y,
            tuple(zone) if zone else None,
        )

    def _mp_playable(self, x, y):
        state = self.multiplayer_state
        return in_play(
            state["width"], state["height"], state.get("dead_margin", 0), x, y
        )

    def _mp_team_of(self, player_index):
        players = self.multiplayer_state["players"]
        if 0 <= player_index < len(players):
            return players[player_index]["team"]
        return None

    def _mp_flag_cells(self, own_team_only=False):
        state = self.multiplayer_state
        my_team = self._mp_team_of(self.multiplayer_client.player_index)
        cells = set()
        for owner, flag in state.get("flags", {}).items():
            if flag["hp"] <= 0:
                continue
            if own_team_only and self._mp_team_of(int(owner)) != my_team:
                continue
            cells.update(tuple(point) for point in flag["cells"])
        return cells

    def _mp_can_draw_cell(self, cell):
        state = self.multiplayer_state
        player_index = self.multiplayer_client.player_index
        target = self._mp_territory_at(*cell)
        if not self._mp_playable(*cell) or target == NEUTRAL_AREA:
            return False
        if cell in self._mp_flag_cells(own_team_only=True):
            return False
        if state["phase"] == "setup":
            return target == player_index
        if (
            state["phase"] != "action"
            or player_index in state["submitted_players"]
        ):
            return False
        if target == player_index:
            return True
        return self._mp_team_of(target) != self._mp_team_of(player_index)

    def _mp_draft_active(self):
        state = self.multiplayer_state
        return (
            state is not None
            and state.get("draft")
            and state["phase"] == "action"
        )

    def _mp_hand(self):
        state = self.multiplayer_state
        if state is None:
            return []
        return state.get("draft_hands", {}).get(
            str(self.multiplayer_client.player_index), []
        )

    def _select_card(self, index):
        hand = self._mp_hand()
        if index >= len(hand):
            return
        self.mp_card_name = hand[index]
        self.mp_card = None
        self.mp_stroke.clear()
        self._update_card_bar()
        self._redraw_multiplayer_board()

    def _rotate_card(self):
        self.mp_card_rotation = (self.mp_card_rotation + 1) % 4
        if self.mp_card is not None:
            self._place_card(tuple(self.mp_card["anchor"]))
        self._update_card_bar()

    def _place_card(self, anchor):
        """Preview the selected card at `anchor` (sent when the turn is submitted)."""
        state = self.multiplayer_state
        player_index = self.multiplayer_client.player_index
        name = self.mp_card_name
        if name is None or name not in self._mp_hand():
            return
        cells = card_cells(
            name, anchor, self.mp_card_rotation,
            self._mp_territory_at, self._mp_playable,
        )
        if not cells:
            return
        areas = {self._mp_territory_at(*point) for point in cells}
        if len(areas) != 1:
            self.mp_connection_label.configure(
                text="The card must fit inside one territory."
            )
            return
        area = areas.pop()
        if any(
            not (0 <= x < state["width"] and 0 <= y < state["height"])
            or not self._mp_playable(x, y)
            for x, y in cells
        ):
            self.mp_connection_label.configure(text="The card doesn't fit there.")
            return
        if name == BOMB_CARD:
            allowed = area != player_index or state.get("game_type") == "coop"
            allowed = allowed and area != NEUTRAL_AREA and (
                area == player_index
                or self._mp_team_of(area) != self._mp_team_of(player_index)
            )
        else:
            allowed = area == player_index and not (
                cells & self._mp_flag_cells(own_team_only=True)
            )
        if not allowed:
            self.mp_connection_label.configure(
                text=(
                    "Bombs go on an enemy territory."
                    if name == BOMB_CARD
                    else "Pattern cards go in your own territory."
                )
            )
            return
        self.mp_card = {
            "name": name,
            "anchor": list(anchor),
            "rotation": self.mp_card_rotation,
        }
        self.mp_stroke = set(cells)
        self.mp_connection_label.configure(
            text=f"{name} placed - press Space to submit, or click to move it."
        )
        self._redraw_multiplayer_board()

    def _update_card_bar(self):
        if not hasattr(self, "mp_card_frame"):
            return
        if not self._mp_draft_active():
            self.mp_card_frame.grid_remove()
            return
        self.mp_card_frame.grid()
        hand = self._mp_hand()
        if self.mp_card_name not in hand:
            self.mp_card_name = hand[0] if hand else None
            self.mp_card = None
        for index, button in enumerate(self.mp_card_buttons):
            if index < len(hand):
                name = hand[index]
                selected = name == self.mp_card_name
                button.configure(
                    text=f"{name}\n{CARD_DESCRIPTIONS.get(name, '')}",
                    background=TOOL_SELECTED_BACKGROUND if selected else GRID,
                    state="normal",
                )
            else:
                button.configure(text="", background=GRID, state="disabled")

    def _mp_drawing_area(self):
        if not self.mp_stroke:
            return None
        return self._mp_territory_at(*next(iter(self.mp_stroke)))

    def _mp_setup_cells(self):
        state = self.multiplayer_state
        player_index = self.multiplayer_client.player_index
        return {
            (x, y)
            for x, y, _color in state["cells"]
            if self._mp_territory_at(x, y) == player_index
        }

    def _mp_setup_cell_count(self):
        return len(self._mp_setup_cells() | self.mp_stroke)

    def _mp_cell_at(self, event):
        if self.multiplayer_state is None or self.mp_cell_size <= 0:
            return None
        x = int((event.x - self.mp_board_left) // self.mp_cell_size)
        y = int((event.y - self.mp_board_top) // self.mp_cell_size)
        if (
            0 <= x < self.multiplayer_state["width"]
            and 0 <= y < self.multiplayer_state["height"]
        ):
            return x, y
        return None

    def _multiplayer_canvas_click(self, event):
        if (
            self.multiplayer_state is None
            or self.multiplayer_busy
            or self.mp_anim_frames
        ):
            return
        if not self.multiplayer_state["players"][
            self.multiplayer_client.player_index
        ]["alive"]:
            return
        player_index = self.multiplayer_client.player_index
        state = self.multiplayer_state
        if state["phase"] == "lobby":
            return
        if (
            state["phase"] == "action"
            and player_index in state["submitted_players"]
        ):
            return
        cell = self._mp_cell_at(event)
        if cell is None:
            return
        if state["phase"] == "action" and state.get("draft"):
            self._place_card(cell)
            return
        if not self._mp_can_draw_cell(cell):
            return
        shift_held = self._shift_held(event)
        self.mp_shift_erasing = shift_held
        if self.mp_erase_var.get() or shift_held:
            if state["phase"] == "setup":
                if cell in self.mp_stroke:
                    self.mp_stroke.discard(cell)
                elif cell in self._mp_setup_cells():
                    self.mp_stroke.add(cell)
            else:
                self.mp_stroke.discard(cell)
            self.mp_last_cell = cell
            self._draw_multiplayer_board()
            return
        if cell in self.mp_stroke:
            self.mp_last_cell = cell
            return
        state = self.multiplayer_state
        if state["phase"] == "setup":
            if (
                len(self._mp_setup_cells() | self.mp_stroke | {cell})
                > self.multiplayer_state["max_setup_cells"]
            ):
                return
            self.mp_stroke.add(cell)
            self.mp_last_cell = cell
            self._draw_multiplayer_board()
            return
        if (
            len(self.mp_stroke) >= state["max_turn_cells"]
            or (
                self._mp_drawing_area() is not None
                and self._mp_territory_at(*cell) != self._mp_drawing_area()
            )
        ):
            return
        self.mp_stroke.add(cell)
        self.mp_last_cell = cell
        self._draw_multiplayer_board()

    def _multiplayer_canvas_drag(self, event):
        if self._mp_draft_active():
            return
        if self.multiplayer_busy or (
            not self.mp_stroke
            and not self.mp_erase_var.get()
            and not self.mp_shift_erasing
        ):
            return
        cell = self._mp_cell_at(event)
        if self.mp_erase_var.get() or self.mp_shift_erasing:
            if (
                cell is None
                or cell == self.mp_last_cell
                or not self._mp_can_draw_cell(cell)
            ):
                return
            if self.multiplayer_state["phase"] == "setup":
                if cell in self._mp_setup_cells():
                    self.mp_stroke.add(cell)
            else:
                self.mp_stroke.discard(cell)
            self.mp_last_cell = cell
            self._draw_multiplayer_board()
            return
        if (
            cell is None
            or cell == self.mp_last_cell
            or cell in self.mp_stroke
            or not self._mp_can_draw_cell(cell)
            or (
                self._mp_drawing_area() is not None
                and self._mp_territory_at(*cell) != self._mp_drawing_area()
            )
            or (
                self.multiplayer_state["phase"] == "setup"
                and self._mp_setup_cell_count()
                >= self.multiplayer_state["max_setup_cells"]
            )
            or (
                self.multiplayer_state["phase"] == "action"
                and len(self.mp_stroke)
                >= self.multiplayer_state["max_turn_cells"]
            )
        ):
            return
        self.mp_stroke.add(cell)
        self.mp_last_cell = cell
        self._draw_multiplayer_board()

    def _multiplayer_canvas_release(self, _event):
        erase_stroke = self.mp_erase_var.get() or self.mp_shift_erasing
        self.mp_shift_erasing = False
        if not self.mp_stroke:
            return
        self.mp_last_cell = None
        if self._mp_draft_active():
            return
        if self.multiplayer_state["phase"] == "setup":
            cells = [[x, y] for x, y in self.mp_stroke]
            self.mp_stroke.clear()
            self._send_multiplayer_action(
                "erase" if erase_stroke else "stroke",
                cells,
                self.multiplayer_state["round"],
            )
        elif self.mp_stroke:
            self.mp_submit_turn_button.configure(state="normal")

    def _submit_multiplayer_turn(self):
        if (
            self.multiplayer_busy
            or self.multiplayer_state is None
            or self.multiplayer_client is None
            or self.multiplayer_state["phase"] != "action"
            or self.multiplayer_client.player_index
            in self.multiplayer_state["submitted_players"]
        ):
            return
        if self.multiplayer_state.get("draft"):
            card = self.mp_card
            self._send_multiplayer_action(
                "stroke", [], self.multiplayer_state["round"], card=card
            )
            return
        cells = [[x, y] for x, y in self.mp_stroke]
        self._send_multiplayer_action(
            "stroke", cells, self.multiplayer_state["round"]
        )

    def _receive_multiplayer_state(self, payload):
        previous = self.multiplayer_state
        previous_phase = previous["phase"] if previous is not None else None
        previous_round = previous["round"] if previous is not None else None
        player_index = self.multiplayer_client.player_index
        if (
            payload["phase"] != previous_phase
            or payload["round"] != previous_round
            or (
                payload["phase"] == "action"
                and player_index in payload["submitted_players"]
            )
        ):
            self.mp_stroke.clear()
            self.mp_last_cell = None
            self.mp_card = None

        frames = payload.get("frames")
        frames_id = payload.get("frames_id")
        start_animation = (
            frames is not None
            and frames_id != self.mp_frames_id
            and len(frames) > 1
        )
        if frames is not None:
            self.mp_frames_id = frames_id

        event = payload.get("event") or {}
        if event.get("id") != self.mp_last_event_id:
            self.mp_last_event_id = event.get("id")
            if event.get("text"):
                self._show_multiplayer_banner(event["text"])
                self._play_sound(
                    "eliminated" if "eliminated" in event["text"] else "event"
                )

        self.multiplayer_state = payload
        if (
            self.current_screen == "multiplayer_result"
            and payload["phase"] != "finished"
        ):
            # The host started a rematch: go back to the board.
            self.mp_draw_signature = None
            self.mp_recorded_match = None
            self._show_screen(self.multiplayer_game_frame, "multiplayer_game")
        if start_animation:
            self._start_multiplayer_animation(frames)
        self._maybe_countdown_beep(payload)
        self._draw_multiplayer_board()

    def _start_multiplayer_animation(self, frames):
        self._stop_multiplayer_animation()
        self.mp_anim_frames = frames
        self.mp_anim_index = 0
        # Linger on the first frame so players can see what was drawn/attacked.
        self.mp_anim_after_id = self.root.after(
            ANIMATION_FRAME_MS * 5, self._advance_multiplayer_animation
        )

    def _advance_multiplayer_animation(self):
        self.mp_anim_after_id = None
        self.mp_anim_index += 1
        if self.mp_anim_index >= len(self.mp_anim_frames):
            self.mp_anim_frames = []
            self.mp_anim_index = 0
        else:
            self.mp_anim_after_id = self.root.after(
                ANIMATION_FRAME_MS, self._advance_multiplayer_animation
            )
        self._draw_multiplayer_board()

    def _stop_multiplayer_animation(self):
        if self.mp_anim_after_id is not None:
            try:
                self.root.after_cancel(self.mp_anim_after_id)
            except tk.TclError:
                pass
        self.mp_anim_after_id = None
        self.mp_anim_frames = []
        self.mp_anim_index = 0

    def _mp_display_cells(self):
        if self.mp_anim_frames:
            return self.mp_anim_frames[self.mp_anim_index]
        return self.multiplayer_state["cells"]

    def _show_multiplayer_banner(self, text):
        self.mp_banner_text = text
        self.mp_banner_until = time.monotonic() + BANNER_DISPLAY_SECONDS
        if self.mp_banner_after_id is not None:
            try:
                self.root.after_cancel(self.mp_banner_after_id)
            except tk.TclError:
                pass
        self.mp_banner_after_id = self.root.after(
            int(BANNER_DISPLAY_SECONDS * 1000) + 50, self._clear_multiplayer_banner
        )

    def _clear_multiplayer_banner(self):
        self.mp_banner_after_id = None
        self._redraw_multiplayer_board()

    def _redraw_multiplayer_board(self):
        self.mp_draw_signature = None
        self._draw_multiplayer_board()

    def _toggle_preview(self, _event=None):
        if self.current_screen != "multiplayer_game":
            return None
        self.mp_preview_var.set(not self.mp_preview_var.get())
        self._redraw_multiplayer_board()
        return "break"

    def _maybe_countdown_beep(self, state):
        player_index = self.multiplayer_client.player_index
        seconds = state.get("round_time_remaining")
        if (
            state["phase"] != "action"
            or seconds not in (1, 2, 3)
            or player_index in state["submitted_players"]
            or not state["players"][player_index]["alive"]
        ):
            self.mp_last_beep_second = None
            return
        if seconds != self.mp_last_beep_second:
            self.mp_last_beep_second = seconds
            self._play_sound("tick")

    def _mp_ghost_layers(self, state):
        """Predict the board after this turn, using the server's exact rules.

        Returns a list of (cells, colour) to draw as dashed boxes: your own
        cells anywhere on the board, plus - when attacking - what is left of
        the targeted territory. Other players' moves are not known, so the
        preview assumes they do nothing.
        """
        if (
            not self.mp_preview_var.get()
            or state["phase"] != "action"
            or self.mp_anim_frames
        ):
            return []
        player_index = self.multiplayer_client.player_index
        me = state["players"][player_index]
        if not me["alive"]:
            return []
        my_color = me["color"]
        area = self._mp_drawing_area()
        attacking = area is not None and area != player_index
        destroy_only = (
            self.mp_card is not None and self.mp_card["name"] == BOMB_CARD
            and not attacking
        )
        cells = {(x, y): color for x, y, color in state["cells"]}
        flag_colors = {}
        for owner, flag in state.get("flags", {}).items():
            if flag["hp"] > 0:
                color = state["players"][int(owner)]["color"]
                for point in flag["cells"]:
                    flag_colors[tuple(point)] = color
        for point in self.mp_stroke:
            if attacking:
                if point not in flag_colors:
                    cells.pop(point, None)
            elif cells.get(point) == VIRUS_COLOR:
                del cells[point]
            elif not destroy_only and point not in flag_colors:
                cells[point] = my_color

        width, height = state["width"], state["height"]
        margin = state.get("dead_margin", 0)
        if (
            state.get("game_type") == "royale"
            and state["round"] % ROYALE_SHRINK_EVERY == 0
        ):
            margin = min(min(width, height) // 2 - 2, margin + ROYALE_SHRINK_STEP)
            cells = {
                point: color for point, color in cells.items()
                if in_play(width, height, margin, *point)
            }

        def playable(x, y):
            return in_play(width, height, margin, x, y)

        for _ in range(state["generations_per_round"]):
            cells = board_life_step(
                cells, width, height, self._mp_territory_at, playable,
                state.get("game_type", "classic"), flag_colors,
            )
            if not cells:
                break
        layers = [({point for point, color in cells.items() if color == my_color}, my_color)]
        if attacking:
            layers.append((
                {point for point in cells if self._mp_territory_at(*point) == area},
                ATTACK_COLOR,
            ))
        return layers

    def _draw_multiplayer_board(self):
        if self.multiplayer_state is None or not hasattr(self, "mp_canvas"):
            return
        state = self.multiplayer_state
        if state["phase"] == "finished" and not self.mp_anim_frames:
            self._show_multiplayer_result(state)
            return
        if self.current_screen != "multiplayer_game":
            return
        canvas = self.mp_canvas
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width <= 1 or height <= 1:
            return
        board_columns = state["width"]
        board_rows = state["height"]
        self.mp_cell_size = min(width / board_columns, height / board_rows)
        board_width = self.mp_cell_size * board_columns
        board_height = self.mp_cell_size * board_rows
        self.mp_board_left = (width - board_width) / 2
        self.mp_board_top = (height - board_height) / 2
        display_cells = self._mp_display_cells()
        banner_active = time.monotonic() < self.mp_banner_until
        draw_signature = (
            width,
            height,
            board_columns,
            board_rows,
            state["mode"],
            state["phase"],
            tuple(map(tuple, display_cells)),
            tuple(sorted(state.get("player_cells", {}).items())),
            tuple(
                (
                    player["index"],
                    player["name"],
                    player["team"],
                    player["alive"],
                    player.get("connected", True),
                    player["color"],
                )
                for player in state["players"]
            ),
            tuple(
                (reaction["player_index"], reaction["emoji"])
                for reaction in state["reactions"]
            ),
            tuple(sorted(self.mp_stroke)),
            self.mp_erase_var.get(),
            self.mp_shift_erasing,
            self.mp_preview_var.get(),
            self.mp_banner_text if banner_active else "",
            state.get("dead_margin", 0),
            tuple(
                (owner, flag["hp"])
                for owner, flag in sorted(state.get("flags", {}).items())
            ),
            self.settings.get("colorblind", False),
        )
        if draw_signature == self.mp_draw_signature:
            self._update_multiplayer_status(state)
            return
        self.mp_draw_signature = draw_signature
        canvas.delete("all")

        for column in range(board_columns + 1):
            x = self.mp_board_left + column * self.mp_cell_size
            boundary = column == board_columns // 2
            canvas.create_line(
                x,
                self.mp_board_top,
                x,
                self.mp_board_top + board_height,
                fill=TEXT if boundary else GRID,
                width=2 if boundary else 1,
            )
        for row in range(board_rows + 1):
            y = self.mp_board_top + row * self.mp_cell_size
            boundary = state["mode"] == "2v2" and row == board_rows // 2
            canvas.create_line(
                self.mp_board_left,
                y,
                self.mp_board_left + board_width,
                y,
                fill=TEXT if boundary else GRID,
                width=2 if boundary else 1,
            )

        cell_size = self.mp_cell_size
        margin = state.get("dead_margin", 0)
        if margin:
            # Collapsed edges in "Shrinking board".
            outer = (
                self.mp_board_left,
                self.mp_board_top,
                self.mp_board_left + board_width,
                self.mp_board_top + board_height,
            )
            inner = (
                self.mp_board_left + margin * cell_size,
                self.mp_board_top + margin * cell_size,
                self.mp_board_left + (board_columns - margin) * cell_size,
                self.mp_board_top + (board_rows - margin) * cell_size,
            )
            for x1, y1, x2, y2 in (
                (outer[0], outer[1], outer[2], inner[1]),
                (outer[0], inner[3], outer[2], outer[3]),
                (outer[0], inner[1], inner[0], inner[3]),
                (inner[2], inner[1], outer[2], inner[3]),
            ):
                canvas.create_rectangle(
                    x1, y1, x2, y2, fill=DEAD_ZONE_COLOR, outline=""
                )
            canvas.create_rectangle(*inner, outline=ATTACK_COLOR, width=2)
        zone = state.get("neutral_zone")
        if zone:
            x1, y1, x2, y2 = zone
            canvas.create_rectangle(
                self.mp_board_left + x1 * cell_size,
                self.mp_board_top + y1 * cell_size,
                self.mp_board_left + x2 * cell_size,
                self.mp_board_top + y2 * cell_size,
                outline=HILL_COLOR,
                width=2,
                dash=(6, 3),
            )
            canvas.create_text(
                self.mp_board_left + (x1 + x2) / 2 * cell_size,
                self.mp_board_top + y1 * cell_size - 8,
                text="HILL",
                fill=HILL_COLOR,
                font=("Segoe UI", 9, "bold"),
            )

        inset = min(1.5, self.mp_cell_size * 0.12)
        for x, y, color in display_cells:
            left = self.mp_board_left + x * self.mp_cell_size + inset
            top = self.mp_board_top + y * self.mp_cell_size + inset
            canvas.create_rectangle(
                left,
                top,
                left + self.mp_cell_size - 2 * inset,
                top + self.mp_cell_size - 2 * inset,
                fill=color,
                outline="",
            )

        if self.settings.get("colorblind") and cell_size >= 6:
            symbol_owner = {
                player["color"]: player["index"] for player in state["players"]
            }
            symbol_owner[VIRUS_COLOR] = "virus"
            for x, y, color in display_cells:
                owner = symbol_owner.get(color)
                if owner is not None:
                    self._draw_cell_symbol(
                        canvas,
                        self.mp_board_left + x * cell_size,
                        self.mp_board_top + y * cell_size,
                        cell_size,
                        owner,
                    )

        for owner, flag in state.get("flags", {}).items():
            if flag["hp"] <= 0:
                continue
            xs = [x for x, _y in flag["cells"]]
            ys = [y for _x, y in flag["cells"]]
            left = self.mp_board_left + min(xs) * cell_size
            top = self.mp_board_top + min(ys) * cell_size
            right = self.mp_board_left + (max(xs) + 1) * cell_size
            bottom = self.mp_board_top + (max(ys) + 1) * cell_size
            canvas.create_rectangle(
                left - 2, top - 2, right + 2, bottom + 2,
                outline=FLAG_OUTLINE, width=3,
            )
            canvas.create_text(
                (left + right) / 2, bottom + 10,
                text="FLAG " + "♥" * flag["hp"],
                fill=FLAG_OUTLINE,
                font=("Segoe UI", 9, "bold"),
            )

        player_index = self.multiplayer_client.player_index
        for ghost_cells, ghost_color in self._mp_ghost_layers(state):
            for x, y in ghost_cells:
                left = self.mp_board_left + x * self.mp_cell_size + inset
                top = self.mp_board_top + y * self.mp_cell_size + inset
                canvas.create_rectangle(
                    left + 1,
                    top + 1,
                    left + self.mp_cell_size - 2 * inset - 1,
                    top + self.mp_cell_size - 2 * inset - 1,
                    outline=ghost_color,
                    dash=(2, 2),
                    width=1,
                )

        for x, y in self.mp_stroke:
            target = self._mp_territory_at(x, y)
            left = self.mp_board_left + x * self.mp_cell_size + inset
            top = self.mp_board_top + y * self.mp_cell_size + inset
            if (
                (self.mp_erase_var.get() or self.mp_shift_erasing)
                and state["phase"] == "setup"
            ):
                canvas.create_rectangle(
                    left,
                    top,
                    left + self.mp_cell_size - 2 * inset,
                    top + self.mp_cell_size - 2 * inset,
                    fill=BACKGROUND,
                    outline=ATTACK_COLOR,
                    width=2,
                )
            elif target != player_index or (
                self.mp_card is not None and self.mp_card["name"] == BOMB_CARD
            ):
                # Attack marker: a red X over the targeted cell.
                canvas.create_rectangle(
                    left,
                    top,
                    left + self.mp_cell_size - 2 * inset,
                    top + self.mp_cell_size - 2 * inset,
                    outline=ATTACK_COLOR,
                    width=2,
                )
                canvas.create_line(
                    left, top,
                    left + self.mp_cell_size - 2 * inset,
                    top + self.mp_cell_size - 2 * inset,
                    fill=ATTACK_COLOR, width=2,
                )
                canvas.create_line(
                    left + self.mp_cell_size - 2 * inset, top,
                    left, top + self.mp_cell_size - 2 * inset,
                    fill=ATTACK_COLOR, width=2,
                )
            else:
                canvas.create_rectangle(
                    left,
                    top,
                    left + self.mp_cell_size - 2 * inset,
                    top + self.mp_cell_size - 2 * inset,
                    fill=state["players"][player_index]["color"],
                    outline="#ffffff",
                    width=1,
                )

        area_centers = (
            ((board_columns // 4, board_rows // 2), (3 * board_columns // 4, board_rows // 2))
            if state["mode"] == "1v1"
            else (
                (board_columns // 4, board_rows // 4),
                (3 * board_columns // 4, board_rows // 4),
                (board_columns // 4, 3 * board_rows // 4),
                (3 * board_columns // 4, 3 * board_rows // 4),
            )
        )
        player_cells = state.get("player_cells", {})
        for player in state["players"]:
            center_x, center_y = area_centers[player["index"]]
            label = f"{player['name']}  (Team {player['team'] + 1})"
            if player["alive"]:
                label += f"  {player_cells.get(str(player['index']), 0)} cells"
            else:
                label += " - OUT"
            if not player.get("connected", True):
                label += " - OFFLINE"
            canvas.create_text(
                self.mp_board_left + center_x * self.mp_cell_size,
                self.mp_board_top + center_y * self.mp_cell_size,
                text=label,
                fill=player["color"],
                font=("Segoe UI", 10, "bold"),
            )
        for reaction in state["reactions"]:
            center_x, center_y = area_centers[reaction["player_index"]]
            is_chat = reaction.get("kind") == "chat"
            canvas.create_text(
                self.mp_board_left + center_x * self.mp_cell_size,
                self.mp_board_top + (center_y - 3) * self.mp_cell_size,
                text=reaction["emoji"],
                fill=TEXT,
                font=("Segoe UI", 14, "bold") if is_chat else ("Segoe UI Emoji", 20, "bold"),
            )

        if banner_active and self.mp_banner_text:
            center_x = width / 2
            center_y = height / 2
            text_id = canvas.create_text(
                center_x,
                center_y,
                text=self.mp_banner_text,
                fill="#ffd166",
                font=("Segoe UI", 22, "bold"),
                width=max(200, width - 80),
                justify="center",
            )
            x1, y1, x2, y2 = canvas.bbox(text_id)
            background_id = canvas.create_rectangle(
                x1 - 24, y1 - 14, x2 + 24, y2 + 14,
                fill=BACKGROUND, outline="#ffd166", width=2,
            )
            canvas.tag_lower(background_id, text_id)

        self._update_multiplayer_status(state)

    def _update_multiplayer_status(self, state):
        player_index = self.multiplayer_client.player_index
        me = state["players"][player_index]
        parts = [state["message"]]
        if state["phase"] == "setup":
            parts.append(
                f"Starting cells: {self._mp_setup_cell_count()}/"
                f"{state['max_setup_cells']}."
            )
            if state.get("setup_time_remaining") is not None:
                parts.append(f"Setup ends in {state['setup_time_remaining']}s.")
        elif state["phase"] == "action":
            submitted_count = len(state["submitted_players"])
            active_count = sum(player["alive"] for player in state["players"])
            if not me["alive"]:
                parts.append("You're out - spectating.")
            elif player_index in state["submitted_players"]:
                parts.append("Turn submitted.")
            else:
                parts.append(
                    f"My cells: {len(self.mp_stroke)}/{state['max_turn_cells']}."
                )
            parts.append(f"Submitted: {submitted_count}/{active_count}.")
            parts.append(f"Turn: {state['round_time_remaining']}s.")
        if state["time_remaining"] is not None:
            minutes, seconds = divmod(state["time_remaining"], 60)
            parts.append(f"Match: {minutes:02d}:{seconds:02d}")
        self.mp_status_label.configure(text="  ".join(parts))

        self.mp_score_label.configure(text=self._mp_score_text(state))
        self._update_card_bar()

        self.mp_submit_turn_button.configure(
            state="normal"
            if state["phase"] == "action"
            and me["alive"]
            and player_index not in state["submitted_players"]
            and not self.multiplayer_busy
            else "disabled"
        )
        if state["phase"] == "setup":
            self.mp_start_button.configure(
                state="normal"
                if player_index == 0 and not self.multiplayer_busy
                else "disabled",
                text="Start game (host)",
            )
        elif state["phase"] == "lobby":
            self.mp_start_button.configure(
                state="disabled", text="Waiting for players"
            )
        else:
            self.mp_start_button.configure(state="disabled", text="Game in progress")

    def _mp_score_text(self, state):
        game_type = state.get("game_type", "classic")
        scores = state.get("scores", {})
        label = GAME_TYPES.get(game_type, "Classic")
        if state.get("draft"):
            label += " + cards"
        if game_type == "coop":
            survived = (
                state["round"] if state["phase"] == "finished"
                else max(0, state["round"] - 1)
            )
            return (
                f"{label}:  survive {survived}/{state.get('coop_rounds', 20)} turns"
                f"   |   your cells: {scores.get('0', 0)}"
            )
        names = [self._mp_team_label(state, team) for team in (0, 1)]
        if game_type == "koth":
            points = state.get("koth_scores", {})
            return f"{label} (first to {state.get('koth_target', 10)}):  " + "   vs   ".join(
                f"{names[team]}: {points.get(str(team), 0)} pts" for team in (0, 1)
            )
        if game_type == "flag":
            flags = state.get("flags", {})
            parts = []
            for player in state["players"]:
                hp = flags.get(str(player["index"]), {}).get("hp", 0)
                parts.append(f"{player['name']}: {'♥' * hp or 'X'}")
            return f"{label}:  " + "   ".join(parts)
        text = f"{label}:  " + "   vs   ".join(
            f"{names[team]}: {scores.get(str(team), 0)}" for team in (0, 1)
        )
        if game_type == "royale":
            rounds_left = ROYALE_SHRINK_EVERY - (state["round"] - 1) % ROYALE_SHRINK_EVERY
            text += f"   |   shrinks in {rounds_left} turn(s)"
        return text

    @staticmethod
    def _draw_cell_symbol(canvas, left, top, size, owner):
        """Colourblind mode: a different shape per player, a cross for virus."""
        pad = size * 0.3
        x1, y1 = left + pad, top + pad
        x2, y2 = left + size - pad, top + size - pad
        ink = "#0b1220"
        if owner == "virus":
            canvas.create_line(x1, y1, x2, y2, fill="#ffffff", width=2)
            canvas.create_line(x2, y1, x1, y2, fill="#ffffff", width=2)
        elif owner == 0:
            canvas.create_oval(x1, y1, x2, y2, fill=ink, outline="")
        elif owner == 1:
            canvas.create_rectangle(x1, y1, x2, y2, fill=ink, outline="")
        elif owner == 2:
            canvas.create_polygon(
                (x1 + x2) / 2, y1, x2, y2, x1, y2, fill=ink, outline=""
            )
        else:
            canvas.create_polygon(
                (x1 + x2) / 2, y1, x2, (y1 + y2) / 2, (x1 + x2) / 2, y2,
                x1, (y1 + y2) / 2, fill=ink, outline="",
            )

    def _next_multiplayer_fact(self):
        if not self.mp_fact_bag:
            self.mp_fact_bag = random.sample(
                MULTIPLAYER_FACTS, len(MULTIPLAYER_FACTS)
            )
        return self.mp_fact_bag.pop()

    def _mp_team_label(self, state, team):
        if state["mode"] == "1v1":
            for player in state["players"]:
                if player["team"] == team:
                    return player["name"]
        return f"Team {team + 1}"

    def _show_multiplayer_result(self, state):
        if self.current_screen == "multiplayer_result":
            return

        winner = state["winner"]
        players = state["players"]
        player_index = self.multiplayer_client.player_index
        is_winner = winner is not None and any(
            player["index"] == player_index and player["team"] == winner
            for player in players
        )
        outcome_text = "YOU WIN!" if is_winner else "YOU LOSE!"
        result_messages = (
            MULTIPLAYER_WIN_MESSAGES if is_winner else MULTIPLAYER_LOSS_MESSAGES
        )

        stats = state.get("stats", {})
        scores = state.get("scores", {})
        peaks = stats.get("peak_cells", {})
        hits = stats.get("attack_hits", {})
        mode_label = GAME_TYPES.get(state.get("game_type", "classic"), "Classic")
        if state.get("draft"):
            mode_label += " + card draft"
        if state.get("bot_difficulty"):
            mode_label += f"  (robots: {state['bot_difficulty']})"
        lines = [
            state["message"],
            mode_label,
            f"Rounds: {state['round']}    Generations: {state['generation']}",
            "Final cells:  " + "   ".join(
                f"{self._mp_team_label(state, team)} {scores.get(str(team), 0)}"
                for team in (0, 1)
            ),
            "Peak cells:  " + "   ".join(
                f"{self._mp_team_label(state, team)} {peaks.get(str(team), 0)}"
                for team in (0, 1)
            ),
        ]
        attack_parts = [
            f"{player['name']} {hits.get(str(player['index']), 0)}"
            for player in players
        ]
        lines.append("Enemy cells destroyed:  " + "   ".join(attack_parts))

        self.mp_result_outcome.configure(text=outcome_text)
        self.mp_result_heading.configure(text=random.choice(result_messages))
        self.mp_result_stats.configure(text="\n".join(lines))
        self.mp_result_fact.configure(
            text=f"Random fact: {self._next_multiplayer_fact()}"
        )
        if player_index == 0:
            self.mp_rematch_button.grid()
            self.mp_rematch_button.configure(state="normal")
            self.mp_result_wait_label.configure(text="")
        else:
            self.mp_rematch_button.grid_remove()
            self.mp_result_wait_label.configure(
                text="Stay on this screen if the host starts a rematch."
            )
        self._play_sound("win" if is_winner else "lose")
        first_record = self.mp_recorded_match != (
            id(self.multiplayer_client), state.get("match_number")
        )
        self._record_match_result(state, is_winner)
        if first_record:
            for key in match_achievements(state, player_index, is_winner):
                self._unlock(key)
        self._show_screen(self.multiplayer_result_frame, "multiplayer_result")

    def _record_match_result(self, state, is_winner):
        key = (id(self.multiplayer_client), state.get("match_number"))
        if self.mp_recorded_match == key:
            return
        self.mp_recorded_match = key
        winner = state["winner"]
        save_match_result(
            {
                "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
                "mode": "Duo" if state["mode"] == "2v2" else "Solo",
                "players": [player["name"] for player in state["players"]],
                "winner": (
                    self._mp_team_label(state, winner) if winner is not None else "-"
                ),
                "result": "win" if is_winner else "loss",
                "rounds": state["round"],
                "generations": state["generation"],
                "vs_robots": any(player.get("is_bot") for player in state["players"]),
                "game_type": GAME_TYPES.get(state.get("game_type", "classic")),
            }
        )

    def _request_rematch(self):
        if (
            self.multiplayer_client is None
            or self.multiplayer_client.player_index != 0
        ):
            return
        self.mp_rematch_button.configure(state="disabled")
        self.mp_result_wait_label.configure(text="Starting rematch...")
        self._send_multiplayer_action("rematch")
