"""Nokia-inspired Tkinter window for watching an agent learn Snake."""

from __future__ import annotations

import queue
import random
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from learning import QTable, linear_epsilon, train_episode
from train import make_env


EPISODES = 1000
ALPHA = 0.10
GAMMA = 0.90
EPSILON_START = 1.0
EPSILON_END = 0.01
EPSILON_DECAY_EPISODES = int(EPISODES * 0.65)
CELL = 22
LCD = "#9bbc0f"
LCD_GRID = "#8bac0f"
LCD_DARK = "#0f380f"
LCD_MID = "#306230"
CASE = "#24342d"
BUTTON = "#a9b5a6"


class NokiaLearningWindow:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("Snake — 2000")
        root.configure(bg=CASE)
        root.resizable(False, False)

        self.events: queue.Queue = queue.Queue()
        self.view_lock = threading.Lock()
        self.latest_view = None
        self.scores: list[int] = []
        self.best_score = 0
        self.current_score = 0
        self.step_delay = 0.0007
        self.running = False
        self.map_name = tk.StringVar(value="karte_1")
        self.status_text = tk.StringVar(value="AUTO START")

        shell = tk.Frame(root, bg=CASE, padx=24, pady=18)
        shell.pack()
        tk.Label(
            shell,
            text="NOKIA",
            font=("Arial", 19, "bold"),
            fg="#e1e7dc",
            bg=CASE,
        ).pack(anchor="w", padx=12, pady=(0, 7))

        bezel = tk.Frame(shell, bg="#111a16", padx=12, pady=12)
        bezel.pack()
        screen = tk.Frame(bezel, bg=LCD, padx=8, pady=8)
        screen.pack()

        display = tk.Frame(screen, bg=LCD)
        display.pack()
        self.board = tk.Canvas(
            display,
            width=16 * CELL,
            height=16 * CELL + 34,
            bg=LCD,
            highlightthickness=0,
        )
        self.board.grid(row=0, column=0, padx=(0, 12))
        self.graph = tk.Canvas(
            display,
            width=340,
            height=16 * CELL + 34,
            bg=LCD,
            highlightthickness=0,
        )
        self.graph.grid(row=0, column=1)

        controls = tk.Frame(shell, bg=CASE, pady=13)
        controls.pack(fill="x")
        tk.Label(
            controls,
            text="MAP",
            font=("Courier New", 10, "bold"),
            fg="#e1e7dc",
            bg=CASE,
        ).pack(side="left", padx=(8, 4))
        self.map_menu = tk.OptionMenu(
            controls,
            self.map_name,
            "karte_1",
            "karte_2",
            "karte_3",
            "karte_klavs",
            "karte",
            command=self.change_map,
        )
        self.map_menu.configure(
            font=("Courier New", 10, "bold"),
            bg=BUTTON,
            fg="#152018",
            activebackground="#d2dccb",
            relief="raised",
            width=10,
        )
        self.map_menu["menu"].configure(font=("Courier New", 10))
        self.map_menu.pack(side="left", padx=4)

        self.start_button = tk.Button(
            controls,
            text="START 1000",
            command=self.start,
            font=("Courier New", 10, "bold"),
            bg=BUTTON,
            fg="#152018",
            activebackground="#d2dccb",
            relief="raised",
            padx=10,
        )
        self.start_button.pack(side="left", padx=(10, 4))
        self.slow_button = tk.Button(
            controls,
            text="SLOW",
            command=lambda: self.set_speed(0.075),
            font=("Courier New", 10, "bold"),
            bg=BUTTON,
            fg="#152018",
            relief="raised",
            padx=9,
        )
        self.slow_button.pack(side="left", padx=4)
        self.fast_button = tk.Button(
            controls,
            text="FAST",
            command=lambda: self.set_speed(0.0007),
            font=("Courier New", 10, "bold"),
            bg=BUTTON,
            fg="#152018",
            relief="raised",
            padx=9,
        )
        self.fast_button.pack(side="left", padx=4)
        self.status_label = tk.Label(
            controls,
            textvariable=self.status_text,
            font=("Courier New", 10, "bold"),
            fg="#e1e7dc",
            bg=CASE,
        )
        self.status_label.pack(side="right", padx=8)

        keypad = tk.Frame(shell, bg=CASE, pady=3)
        keypad.pack()
        for label in ("MENU", "▲", "OK", "▼", "BACK"):
            tk.Label(
                keypad,
                text=label,
                font=("Courier New", 9, "bold"),
                fg="#d7dfd1",
                bg="#34453c",
                padx=13,
                pady=8,
                relief="raised",
                bd=3,
            ).pack(side="left", padx=5)

        initial = make_env(self.map_name.get(), 42).view()
        self.latest_view = initial
        self.draw_board(initial)
        self.draw_graph()
        self.root.after(35, self.poll)
        self.root.after(1800, self.start)

    def change_map(self, selected: str) -> None:
        if self.running:
            return
        self.map_name.set(selected)
        self.scores.clear()
        self.best_score = 0
        self.current_score = 0
        view = make_env(self.map_name.get(), 42).view()
        with self.view_lock:
            self.latest_view = view
        self.draw_board(view)
        self.draw_graph()

    def set_speed(self, delay: float) -> None:
        self.step_delay = delay
        self.status_text.set("SLOW MODE" if delay > 0.01 else "FAST MODE")

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        self.scores.clear()
        self.best_score = 0
        self.current_score = 0
        self.map_menu.configure(state="disabled")
        self.start_button.configure(state="disabled")
        self.status_text.set("TRAINING")
        thread = threading.Thread(
            target=self.worker,
            args=(self.map_name.get(),),
            name="snake-learning",
            daemon=True,
        )
        thread.start()

    def worker(self, map_name: str) -> None:
        try:
            table = QTable()
            rng = random.Random(42)
            for episode in range(EPISODES):
                env = make_env(map_name, 1000 + episode)
                epsilon = linear_epsilon(
                    episode,
                    EPSILON_START,
                    EPSILON_END,
                    EPSILON_DECAY_EPISODES,
                )

                def publish(view, step: int) -> None:
                    delay = self.step_delay
                    if delay > 0.01 or step % 3 == 0:
                        with self.view_lock:
                            self.latest_view = view
                    if delay:
                        time.sleep(delay)

                score, _, _ = train_episode(
                    env,
                    table,
                    "enhanced",
                    epsilon,
                    ALPHA,
                    GAMMA,
                    rng,
                    on_step=publish,
                )
                self.events.put(("episode", episode + 1, score, epsilon))

            table.save(
                HERE / "live_q_table.json",
                "enhanced",
                {
                    "algorithm": "Q-learning",
                    "episodes": EPISODES,
                    "training_maps": [map_name],
                    "alpha": ALPHA,
                    "gamma": GAMMA,
                    "epsilon_schedule": (
                        f"linear {EPSILON_START} -> {EPSILON_END} over "
                        f"{EPSILON_DECAY_EPISODES} episodes"
                    ),
                    "shaped_reward": False,
                    "seed": 42,
                },
            )
            self.events.put(("finished",))
        except Exception as error:
            self.events.put(
                ("error", f"{type(error).__name__}: {error}")
            )

    def poll(self) -> None:
        with self.view_lock:
            view = self.latest_view
        if view is not None:
            self.draw_board(view)

        changed = False
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            if event[0] == "episode":
                _, number, score, epsilon = event
                self.scores.append(score)
                self.current_score = score
                self.best_score = max(self.best_score, score)
                average = sum(self.scores[-50:]) / len(self.scores[-50:])
                self.status_text.set(
                    f"{number:04d}/{EPISODES}  ε={epsilon:.2f}  AVG={average:.1f}"
                )
                changed = True
            elif event[0] == "finished":
                self.running = False
                self.map_menu.configure(state="normal")
                self.start_button.configure(state="normal")
                self.status_text.set("SAVED live_q_table.json")
            elif event[0] == "error":
                self.running = False
                self.map_menu.configure(state="normal")
                self.start_button.configure(state="normal")
                self.status_text.set("TRAINING ERROR")
                messagebox.showerror("Training failed", event[1], parent=self.root)
        if changed:
            self.draw_graph()
        self.root.after(35, self.poll)

    def draw_board(self, view) -> None:
        width = view.width * CELL
        height = view.height * CELL + 34
        self.board.configure(width=width, height=height)
        self.board.delete("all")
        self.board.create_text(
            4,
            10,
            anchor="w",
            text=f"SNAKE  {self.map_name.get().upper()}",
            fill=LCD_DARK,
            font=("Courier New", 9, "bold"),
        )
        self.board.create_text(
            width - 4,
            10,
            anchor="e",
            text=f"SCORE {self.current_score:03d}  BEST {self.best_score:03d}",
            fill=LCD_DARK,
            font=("Courier New", 9, "bold"),
        )
        for row in range(view.height):
            for column in range(view.width):
                x0, y0 = column * CELL, 24 + row * CELL
                fill = LCD_DARK if (row, column) in view.walls else LCD
                self.board.create_rectangle(
                    x0,
                    y0,
                    x0 + CELL,
                    y0 + CELL,
                    fill=fill,
                    outline=LCD_GRID,
                    width=1,
                )

        for index, (row, column) in enumerate(view.snake):
            inset = 2 if index else 1
            x0, y0 = column * CELL + inset, 24 + row * CELL + inset
            shade = LCD_MID if index else LCD_DARK
            self.board.create_rectangle(
                x0,
                y0,
                (column + 1) * CELL - inset,
                24 + (row + 1) * CELL - inset,
                fill=shade,
                outline=shade,
            )
            if index == 0:
                self._draw_eyes(view.direction, x0, y0)

        if view.food is not None:
            row, column = view.food
            x0, y0 = column * CELL, 24 + row * CELL
            self.board.create_rectangle(
                x0 + 7,
                y0 + 7,
                x0 + CELL - 7,
                y0 + CELL - 7,
                fill=LCD_DARK,
                outline=LCD_DARK,
            )
            self.board.create_rectangle(
                x0 + 11,
                y0 + 4,
                x0 + 14,
                y0 + 8,
                fill=LCD_DARK,
                outline=LCD_DARK,
            )

    def _draw_eyes(self, direction: int, x0: int, y0: int) -> None:
        positions = {
            0: ((x0 + 6, y0 + 4), (x0 + 13, y0 + 4)),
            1: ((x0 + 14, y0 + 6), (x0 + 14, y0 + 13)),
            2: ((x0 + 6, y0 + 14), (x0 + 13, y0 + 14)),
            3: ((x0 + 4, y0 + 6), (x0 + 4, y0 + 13)),
        }
        for x, y in positions[direction]:
            self.board.create_rectangle(
                x, y, x + 2, y + 2, fill=LCD, outline=LCD
            )

    def draw_graph(self) -> None:
        self.graph.delete("all")
        width = int(self.graph["width"])
        height = int(self.graph["height"])
        left, top, plot_width, plot_height = 42, 44, width - 58, height - 90
        self.graph.create_text(
            left,
            17,
            anchor="w",
            text="APPLES / 50-GAME AVG",
            fill=LCD_DARK,
            font=("Courier New", 9, "bold"),
        )
        for step in range(5):
            y = top + plot_height * step / 4
            self.graph.create_line(
                left, y, left + plot_width, y, fill=LCD_GRID, dash=(2, 3)
            )
        if not self.scores:
            self.graph.create_text(
                width // 2,
                height // 2,
                text="PRESS START",
                fill=LCD_DARK,
                font=("Courier New", 11, "bold"),
            )
            return

        maximum = max(1, max(self.scores))
        raw_points = []
        average_points = []
        for index, score in enumerate(self.scores):
            x = left + plot_width * index / max(1, EPISODES - 1)
            raw_y = top + plot_height * (1 - score / maximum)
            raw_points.extend((x, raw_y))
            window = self.scores[max(0, index - 49):index + 1]
            average = sum(window) / len(window)
            mean_y = top + plot_height * (1 - average / maximum)
            average_points.extend((x, mean_y))
        for index in range(0, len(raw_points), 2):
            x, y = raw_points[index:index + 2]
            self.graph.create_rectangle(
                x, y, x + 2, y + 2, fill=LCD_MID, outline=LCD_MID
            )
        if len(average_points) >= 4:
            self.graph.create_line(
                *average_points, fill=LCD_DARK, width=2, smooth=False
            )
        self.graph.create_text(
            left,
            height - 12,
            anchor="w",
            text="GAME 001",
            fill=LCD_DARK,
            font=("Courier New", 8),
        )
        self.graph.create_text(
            left + plot_width,
            height - 12,
            anchor="e",
            text=f"GAME {len(self.scores):03d}",
            fill=LCD_DARK,
            font=("Courier New", 8),
        )


def main() -> None:
    root = tk.Tk()
    NokiaLearningWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
