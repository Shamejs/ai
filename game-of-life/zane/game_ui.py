"""Tkinter user interface for Conway's Game of Life.

GameOfLife is the main window. Its features live in three mixin classes:
    ui_singleplayer.py  SingleplayerMixin
    ui_multiplayer.py   MultiplayerMixin
    ui_dialogs.py       DialogsMixin
"""
import datetime
import faulthandler
import queue
import sys
import threading
import tkinter as tk
import traceback
from tkinter import messagebox
from tkinter import ttk

from game_core import *  # noqa: F401,F403
from ui_theme import *  # noqa: F401,F403
from ui_dialogs import DialogsMixin
from ui_multiplayer import MultiplayerMixin
from ui_singleplayer import SingleplayerMixin

try:
    import winsound
except ImportError:  # Not on Windows: fall back to the Tk bell.
    winsound = None


class GameOfLife(SingleplayerMixin, MultiplayerMixin, DialogsMixin):
    def __init__(self, root):
        self.root = root
        self.root.title("Conway's Game of Life")
        self.root.geometry("1120x800")
        self.root.minsize(680, 520)
        self.root.configure(bg=BACKGROUND)

        self.selected_color = ALIVE
        self.live_cells = self.glider()
        self.cell_colors = {cell: self.selected_color for cell in self.live_cells}
        self.generation = 0
        self.running = False
        self.after_id = None
        self.last_painted_cell = None
        self.cell_size = INITIAL_CELL_SIZE
        self.board_left = 0
        self.board_top = 0
        self.scroll_region_update_id = None
        self.updating_scroll_region = False
        self.scroll_region = None
        self.current_screen = "menu"
        self.main_multiplayer_expanded = False
        self.rules_window = None
        self.options_window = None
        self.multiplayer_server = None
        self.hosted_server = None
        self.multiplayer_client = None
        self.multiplayer_state = None
        self.mp_fact_bag = []
        self.multiplayer_stop = threading.Event()
        self.multiplayer_queue = queue.Queue()
        self.multiplayer_poll_started = False
        self.multiplayer_busy = False
        self.multiplayer_connecting = False
        self.mp_cell_size = 1
        self.mp_board_left = 0
        self.mp_board_top = 0
        self.mp_stroke = set()
        self.mp_last_cell = None
        self.mp_shift_erasing = False
        self.mp_draw_signature = None
        self.mp_frames_id = None
        self.mp_anim_frames = []
        self.mp_anim_index = 0
        self.mp_anim_after_id = None
        self.mp_banner_text = ""
        self.mp_banner_until = 0.0
        self.mp_banner_after_id = None
        self.mp_last_event_id = None
        self.mp_last_beep_second = None
        self.mp_recorded_match = None
        self.mp_discovering = False
        self.how_to_window = None
        self.mp_card_name = None
        self.mp_card = None
        self.mp_card_rotation = 0
        self.settings = load_settings()
        self.replay_window = None
        self._init_singleplayer_state()
        self._build_ui()

        self.root.bind("<space>", self._on_space)
        self.root.bind("<KeyPress-e>", self._toggle_eraser)
        self.root.bind("<KeyPress-E>", self._toggle_eraser)
        self.root.bind("<Escape>", lambda _event: self._on_escape())
        self.root.bind("<KeyPress-g>", self._toggle_preview)
        self.root.bind("<KeyPress-G>", self._toggle_preview)
        self.root.bind("<KeyPress-h>", self._on_help_key)
        self.root.bind("<KeyPress-H>", self._on_help_key)
        self.root.bind("<F1>", self._on_help_key)
        self.root.bind("<KeyPress-n>", lambda _event: self._run_game_action(self.step))
        self.root.bind("<KeyPress-N>", lambda _event: self._run_game_action(self.step))
        self.root.bind("<KeyPress-c>", lambda _event: self._run_game_action(self.clear))
        self.root.bind("<KeyPress-C>", lambda _event: self._run_game_action(self.clear))
        self.root.bind("<KeyPress-r>", lambda _event: self._run_game_action(self.randomize))
        self.root.bind("<KeyPress-R>", lambda _event: self._run_game_action(self.randomize))
        self.root.bind("<KeyPress-t>", lambda _event: self._on_rotate_key())
        self.root.bind("<KeyPress-T>", lambda _event: self._on_rotate_key())
        self.root.bind("<KeyPress-b>", lambda _event: self._run_game_action(self.step_back))
        self.root.bind("<KeyPress-B>", lambda _event: self._run_game_action(self.step_back))
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    @staticmethod
    def _draw_pixel_text(canvas, text, color, pixel_size):
        canvas.delete("all")
        text = text.upper()
        character_widths = [4 if character == " " else 6 for character in text]
        text_width = (sum(character_widths) - 1) * pixel_size
        canvas_width = int(canvas.winfo_width())
        canvas_height = int(canvas.winfo_height())
        if canvas_width <= 1 or canvas_height <= 1:
            return

        x_offset = max(0, (canvas_width - text_width) // 2)
        y_offset = max(0, (canvas_height - 7 * pixel_size) // 2)
        for character, character_width in zip(text, character_widths):
            glyph = PIXEL_FONT.get(character)
            if glyph is not None:
                for row, pattern in enumerate(glyph):
                    for column, pixel in enumerate(pattern):
                        if pixel == "1":
                            left = x_offset + column * pixel_size
                            top = y_offset + row * pixel_size
                            canvas.create_rectangle(
                                left,
                                top,
                                left + pixel_size - 1,
                                top + pixel_size - 1,
                                fill=color,
                                outline="",
                            )
            x_offset += character_width * pixel_size

    def _build_ui(self):
        style = ttk.Style()
        style.configure("Game.TFrame", background=BACKGROUND)
        style.configure(
            "Title.TLabel",
            background=BACKGROUND,
            foreground=TEXT,
            font=("Segoe UI", 19, "bold"),
        )
        style.configure(
            "Hint.TLabel",
            background=BACKGROUND,
            foreground=MUTED,
            font=("Segoe UI", 10),
        )
        style.configure(
            "MultiplayerHint.TLabel",
            background=BACKGROUND,
            foreground=TEXT,
            font=("Segoe UI", 15, "bold"),
        )
        style.configure(
            "Stats.TLabel",
            background=BACKGROUND,
            foreground=TEXT,
            font=("Segoe UI", 10, "bold"),
        )
        style.configure(
            "Celebration.TLabel",
            background=BACKGROUND,
            foreground="#ffd166",
            font=("Segoe UI", 25, "bold"),
        )
        style.configure(
            "Game.TButton",
            font=("Segoe UI", 10),
            padding=(10, 6),
        )
        style.configure(
            "Mode.TButton",
            font=("Segoe UI", 12, "bold"),
            padding=(18, 12),
        )
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        self.mode_frame = ttk.Frame(self.root, style="Game.TFrame", padding=24)
        self.mode_frame.grid(row=0, column=0, sticky="nsew")
        self.mode_frame.columnconfigure(0, weight=1)
        self.mode_frame.rowconfigure(0, weight=1)
        mode_content = ttk.Frame(self.mode_frame, style="Game.TFrame")
        mode_content.grid(row=0, column=0)
        title_canvas = tk.Canvas(
            mode_content,
            width=940,
            height=64,
            background=BACKGROUND,
            highlightthickness=0,
        )
        title_canvas.grid(row=0, column=0, columnspan=2, pady=(0, 8))
        title_canvas.bind(
            "<Configure>",
            lambda _event: self._draw_pixel_text(
                title_canvas, "CONWAY'S GAME OF LIFE", ALIVE, 7
            ),
        )
        subtitle_canvas = tk.Canvas(
            mode_content,
            width=940,
            height=56,
            background=BACKGROUND,
            highlightthickness=0,
        )
        subtitle_canvas.grid(row=1, column=0, columnspan=2, pady=(0, 24))
        subtitle_canvas.bind(
            "<Configure>",
            lambda _event: self._draw_pixel_text(
                subtitle_canvas, "CHOOSE HOW YOU WANT TO PLAY", TEXT, 5
            ),
        )
        mode_buttons = ttk.Frame(mode_content, style="Game.TFrame")
        mode_buttons.grid(row=2, column=0, columnspan=2)
        ttk.Button(
            mode_buttons,
            text="Singleplayer",
            style="Mode.TButton",
            command=self.start_singleplayer,
            width=18,
        ).grid(row=0, column=0, padx=10, ipadx=12, ipady=6)
        ttk.Button(
            mode_buttons,
            text="Multiplayer",
            style="Mode.TButton",
            command=self._toggle_main_multiplayer_choices,
            width=18,
        ).grid(row=0, column=1, padx=10, ipadx=12, ipady=6)
        ttk.Button(
            mode_buttons,
            text="Play vs robot",
            style="Mode.TButton",
            command=self._show_play_vs_robot,
            width=18,
        ).grid(row=0, column=2, padx=10, ipadx=12, ipady=6)
        self.main_multiplayer_choices = ttk.Frame(
            mode_buttons, style="Game.TFrame"
        )
        self.main_multiplayer_choices.grid(
            row=1, column=1, pady=(8, 0)
        )
        tk.Button(
            self.main_multiplayer_choices,
            text="Host",
            command=lambda: self._open_multiplayer_form("host"),
            width=12,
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
        ).grid(row=0, column=0, padx=5)
        tk.Button(
            self.main_multiplayer_choices,
            text="Join",
            command=lambda: self._open_multiplayer_form("join"),
            width=12,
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
        ).grid(row=0, column=1, padx=5)
        self.main_multiplayer_choices.grid_remove()

        ttk.Button(
            self.mode_frame,
            text="Rules",
            style="Game.TButton",
            command=self._show_rules,
        ).place(relx=1, rely=1, x=-24, y=-24, anchor="se")
        tk.Button(
            self.mode_frame,
            text="How to play multiplayer",
            command=self._show_how_to_play,
            background="#ffd166",
            foreground=BACKGROUND,
            activebackground="#ffe29a",
            activeforeground=BACKGROUND,
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI", 10, "bold"),
            padx=14,
            pady=8,
            cursor="hand2",
        ).place(relx=1, rely=1, x=-116, y=-24, anchor="se")
        ttk.Button(
            self.mode_frame,
            text="Match history",
            style="Game.TButton",
            command=self._show_match_history,
        ).place(relx=0, rely=1, x=24, y=-24, anchor="sw")
        ttk.Button(
            self.mode_frame,
            text="Achievements",
            style="Game.TButton",
            command=self._show_achievements,
        ).place(relx=0, rely=1, x=150, y=-24, anchor="sw")
        self.colorblind_var = tk.BooleanVar(value=self.settings.get("colorblind", False))
        tk.Checkbutton(
            self.mode_frame,
            text="Colorblind symbols",
            variable=self.colorblind_var,
            command=self._toggle_colorblind,
            background=BACKGROUND,
            foreground=TEXT,
            selectcolor=GRID,
            activebackground=BACKGROUND,
            activeforeground=TEXT,
            highlightthickness=0,
            font=("Segoe UI", 10),
        ).place(relx=0, rely=1, x=24, y=-64, anchor="sw")
        self._build_multiplayer_screens()
        self._build_singleplayer_screen()


    def _show_screen(self, frame, name):
        for screen in (
            self.mode_frame,
            self.multiplayer_frame,
            self.game_frame,
            self.multiplayer_game_frame,
            self.multiplayer_result_frame,
        ):
            screen.grid_remove()
        frame.grid(row=0, column=0, sticky="nsew")
        self.current_screen = name

    def show_mode_selection(self):
        if self.running:
            self.toggle_running()
        self.main_multiplayer_expanded = False
        self.main_multiplayer_choices.grid_remove()
        self._show_screen(self.mode_frame, "menu")

    def _run_game_action(self, action):
        if self.current_screen == "game":
            action()

    def _on_escape(self):
        if self.current_screen == "multiplayer" and not self.multiplayer_connecting:
            self.show_mode_selection()

    def _on_rotate_key(self):
        if self.current_screen == "game":
            self._rotate_stamp()
        elif self.current_screen == "multiplayer_game" and self._mp_draft_active():
            self._rotate_card()

    def _play_sound(self, kind):
        tones = {
            "tick": ((880, 70),),
            "event": ((660, 110),),
            "eliminated": ((440, 140), (330, 240)),
            "win": ((523, 120), (659, 120), (784, 260)),
            "lose": ((392, 180), (330, 300)),
        }
        if winsound is None:
            try:
                self.root.bell()
            except tk.TclError:
                pass
            return

        def play():
            for frequency, duration in tones.get(kind, ()):
                try:
                    winsound.Beep(frequency, duration)
                except RuntimeError:
                    return

        threading.Thread(target=play, daemon=True).start()

    def _toggle_eraser(self, _event=None):
        if self.current_screen == "game":
            self.tool_var.set(
                "pencil" if self.tool_var.get() == "eraser" else "eraser"
            )
            self._set_tool()
        elif self.current_screen == "multiplayer_game":
            self.mp_erase_var.set(not self.mp_erase_var.get())
            self._draw_multiplayer_board()
        return "break"

    @staticmethod
    def _shift_held(event):
        return bool(event.state & 0x0001)

    def _on_space(self, _event):
        if self.current_screen == "game":
            self.toggle_running()
            return "break"
        if (
            self.current_screen == "multiplayer_game"
            and self.multiplayer_state is not None
            and self.multiplayer_state["phase"] == "action"
        ):
            self._submit_multiplayer_turn()
            return "break"
        return None

    def _on_close(self):
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
        if self.scroll_region_update_id is not None:
            self.root.after_cancel(self.scroll_region_update_id)
        self.multiplayer_stop.set()
        client = self.multiplayer_client
        server = self.hosted_server or self.multiplayer_server
        if client is not None or server is not None:
            threading.Thread(
                target=self._cleanup_multiplayer_on_close,
                args=(client, server),
                daemon=True,
            ).start()
        self.root.destroy()

    @staticmethod
    def _cleanup_multiplayer_on_close(client, server):
        if client is not None:
            try:
                client.leave_game()
            except (OSError, ValueError, ConnectionError):
                LOGGER.exception("Could not notify the multiplayer host on exit.")
        if server is not None:
            try:
                server.close()
            except OSError:
                LOGGER.exception("Could not close the multiplayer game host.")


def _install_crash_logging(root):
    """Write any error to a log file instead of failing silently.

    faulthandler also records hard crashes inside Tk itself, which normally
    close the program without any message.
    """
    try:
        log_file = CRASH_LOG_PATH.open("a", encoding="utf-8")
    except OSError:
        return
    log_file.write(f"\n=== Started {datetime.datetime.now():%Y-%m-%d %H:%M:%S} "
                   f"(Python {sys.version.split()[0]}, Tk {tk.TkVersion}) ===\n")
    log_file.flush()
    faulthandler.enable(log_file)
    shown = []

    def report(exc_type, exc_value, exc_traceback):
        log_file.write("".join(
            traceback.format_exception(exc_type, exc_value, exc_traceback)
        ))
        log_file.flush()
        traceback.print_exception(exc_type, exc_value, exc_traceback)
        if not shown:
            shown.append(True)
            messagebox.showerror(
                "Something went wrong",
                f"{exc_type.__name__}: {exc_value}\n\n"
                f"The details were saved to:\n{CRASH_LOG_PATH}",
                parent=root,
            )

    root.report_callback_exception = report


def main():
    root = tk.Tk()
    _install_crash_logging(root)
    GameOfLife(root)
    root.mainloop()
