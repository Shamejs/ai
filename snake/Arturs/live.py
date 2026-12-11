from __future__ import annotations

import random
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from snake_env import SnakeEnv

if __package__:
    from .learning import QTable, train_episode
else:
    from learning import QTable, train_episode


EPISODES = 1000
CELL = 26


class LearningWindow:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Čūska, kas mācās — Q-learning")
        self.events: queue.Queue = queue.Queue()
        self.view_lock = threading.Lock()
        self.latest_view = None
        self.scores: list[int] = []
        self.best = 0
        self.delay = 120
        self.step_delay = 0.05
        self.batch = 1
        self.running = False

        controls = ttk.Frame(root, padding=8)
        controls.pack(fill="x")
        ttk.Label(controls, text="Karte:").pack(side="left")
        self.map_name = tk.StringVar(value="karte_1")
        self.map_picker = ttk.Combobox(
            controls, textvariable=self.map_name,
            values=("karte_1", "karte_2", "karte_3", "karte_4"),
            state="readonly", width=12,
        )
        self.map_picker.pack(side="left", padx=5)
        self.start_button = ttk.Button(controls, text="Sākt 1000 spēļu treniņu", command=self.start)
        self.start_button.pack(side="left", padx=8)
        ttk.Button(controls, text="Lēni", command=self.set_slow).pack(side="left", padx=3)
        ttk.Button(controls, text="Ātri", command=self.set_fast).pack(side="left", padx=3)
        self.status = ttk.Label(controls, text="Gatavs")
        self.status.pack(side="right")

        body = ttk.Frame(root, padding=8)
        body.pack(fill="both", expand=True)
        self.board = tk.Canvas(body, width=16 * CELL, height=12 * CELL, background="#f8fafc")
        self.board.grid(row=0, column=0, padx=(0, 12), sticky="n")
        self.graph = tk.Canvas(body, width=550, height=320, background="white", highlightthickness=1,
                               highlightbackground="#cbd5e1")
        self.graph.grid(row=0, column=1, sticky="n")
        self.message = ttk.Label(root, text="Zaļā līnija: 50 spēļu slīdošais vidējais.", padding=8)
        self.message.pack(anchor="w")
        self.draw_board(None)
        root.after(self.delay, self.poll)

    def set_slow(self) -> None:
        self.delay, self.batch = 120, 1
        self.step_delay = 0.05

    def set_fast(self) -> None:
        self.delay, self.batch = 15, 250
        self.step_delay = 0.0007

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        self.scores = []
        self.best = 0
        self.map_picker.configure(state="disabled")
        self.start_button.configure(state="disabled")
        self.status.configure(text="Trenē...")
        threading.Thread(target=self.worker, args=(self.map_name.get(),), daemon=True).start()

    def worker(self, map_name: str) -> None:
        table = QTable()
        rng = random.Random(42)
        for episode in range(EPISODES):
            env = SnakeEnv(map_name, 1000 + episode)
            epsilon = max(0.04, 1.0 * 0.997 ** episode)
            train_episode(
                env, table, "enhanced", epsilon, 0.1, 0.95, rng,
                shaped_reward=True, on_step=self.publish_view,
            )
            self.events.put(("episode", episode + 1, env.score, epsilon))
        table.save(Path(__file__).with_name("live_q_table.json"), "enhanced", {
            "episodes": EPISODES, "training_map": map_name, "seed": 42,
        })
        self.events.put(("finished",))

    def publish_view(self, view) -> None:
        with self.view_lock:
            self.latest_view = view
        time.sleep(self.step_delay)

    def poll(self) -> None:
        with self.view_lock:
            latest_view = self.latest_view
        if latest_view is not None:
            self.draw_board(latest_view)
        processed = 0
        while processed < self.batch:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            processed += 1
            if event[0] == "episode":
                _, number, score, epsilon = event
                self.scores.append(score)
                self.best = max(self.best, score)
                average = sum(self.scores[-50:]) / len(self.scores[-50:])
                self.status.configure(
                    text=f"Spēle {number}/{EPISODES} | ε={epsilon:.3f} | labākais={self.best}"
                )
                self.draw_graph()
                self.message.configure(text=f"Āboli šajā spēlē: {score}; pēdējo 50 spēļu vidējais: {average:.2f}")
            elif event[0] == "finished":
                self.running = False
                self.map_picker.configure(state="readonly")
                self.start_button.configure(state="normal")
                self.status.configure(text="Pabeigts — saglabāts live_q_table.json")
        self.root.after(self.delay, self.poll)

    def draw_board(self, view) -> None:
        self.board.delete("all")
        height = view.height if view else 12
        width = view.width if view else 16
        walls = view.walls if view else frozenset()
        for r in range(height):
            for c in range(width):
                fill = "#334155" if (r, c) in walls else "#f8fafc"
                self.board.create_rectangle(c * CELL, r * CELL, (c + 1) * CELL, (r + 1) * CELL,
                                            fill=fill, outline="#cbd5e1")
        if view is None:
            return
        for index, (r, c) in enumerate(view.snake):
            fill = "#166534" if index == 0 else "#4ade80"
            self.board.create_rectangle(c * CELL + 2, r * CELL + 2, (c + 1) * CELL - 2,
                                        (r + 1) * CELL - 2, fill=fill, outline="")
        if view.food:
            r, c = view.food
            self.board.create_oval(c * CELL + 5, r * CELL + 5, (c + 1) * CELL - 5,
                                   (r + 1) * CELL - 5, fill="#ef4444", outline="")

    def draw_graph(self) -> None:
        self.graph.delete("all")
        width = int(self.graph["width"])
        height = int(self.graph["height"])
        left, top, plot_w, plot_h = 45, 20, width - 65, height - 55
        self.graph.create_text(left, 8, anchor="w", text="Āboli katrā spēlē un 50 spēļu slīdošais vidējais")
        if not self.scores:
            return
        maximum = max(1, max(self.scores))
        raw_points = []
        mean_points = []
        for index, score in enumerate(self.scores):
            x = left + plot_w * index / max(1, EPISODES - 1)
            y = top + plot_h * (1 - score / maximum)
            raw_points.extend((x, y))
            window = self.scores[max(0, index - 49):index + 1]
            mean = sum(window) / len(window)
            mean_points.extend((x, top + plot_h * (1 - mean / maximum)))
        for index in range(0, len(raw_points), 2):
            self.graph.create_oval(raw_points[index] - 1, raw_points[index + 1] - 1,
                                   raw_points[index] + 1, raw_points[index + 1] + 1,
                                   fill="#94a3b8", outline="")
        if len(mean_points) >= 4:
            self.graph.create_line(*mean_points, fill="#16a34a", width=2)
        self.graph.create_text(left, height - 12, anchor="w", text="1. spēle")
        self.graph.create_text(left + plot_w, height - 12, anchor="e", text=f"{len(self.scores)}. spēle")


def main() -> None:
    root = tk.Tk()
    LearningWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
