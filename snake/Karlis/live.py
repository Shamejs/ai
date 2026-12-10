"""Tkinter learning viewer; starts a fresh, unsaved training run on launch."""
import random
import sys
import time
import tkinter as tk
from collections import deque
from pathlib import Path
from tkinter import ttk

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from snake_env import SEED, map_names
from cuska import (VisitMemory, choose_model_action, new_model, shaped_reward,
                   update_model)
from train import new_env

GAMES = 10000
EXPLORATION_DECAY_GAMES = 3000
ALPHA, GAMMA = 0.1, 0.99


def epsilon_for_game(completed_games):
    return max(0.02, 1.0 - completed_games / EXPLORATION_DECAY_GAMES)


class LearningWindow:
    def __init__(self, root):
        self.root = root
        self.root.title("Karlis — čūska, kas mācās")
        self.root.geometry("1020x660")
        self.map_name = tk.StringVar(value=map_names()[0])
        self.speed = tk.StringVar(value="Ātri")
        self.running = True
        self.rng = random.Random(SEED)
        self.q_table = new_model()
        self.memory = VisitMemory()
        self.scores = []
        self.window_scores = deque(maxlen=50)
        self.best = 0
        self.game = 0
        self.learning_updates = 0
        self._layout()
        self.restart()
        self.root.after(30, self.tick)

    def _layout(self):
        bar = ttk.Frame(self.root, padding=10)
        bar.pack(fill="x")
        ttk.Label(bar, text="Čūska, kas mācās", font=("Segoe UI", 18, "bold")).pack(side="left")
        ttk.Label(bar, text=" Karte").pack(side="left", padx=(24, 4))
        ttk.OptionMenu(bar, self.map_name, self.map_name.get(),
                       *map_names(), "sava", command=self.change_map).pack(side="left")
        ttk.Label(bar, text=" Ātrums").pack(side="left", padx=(18, 4))
        ttk.OptionMenu(bar, self.speed, self.speed.get(), "Lēni", "Vidēji", "Ātri").pack(side="left")
        self.pause_button = ttk.Button(bar, text="Pauze", command=self.toggle)
        self.pause_button.pack(side="right", padx=4)
        ttk.Button(bar, text="Sākt no jauna", command=self.restart).pack(side="right", padx=4)

        self.stats = ttk.Label(self.root, text="", padding=(12, 4))
        self.stats.pack(fill="x")
        body = ttk.Frame(self.root, padding=10)
        body.pack(fill="both", expand=True)
        self.board = tk.Canvas(body, width=520, height=520, background="#f7f9fc",
                               highlightthickness=0)
        self.board.pack(side="left", fill="both", expand=True, padx=(0, 10))
        right = ttk.Frame(body, width=420)
        right.pack(side="right", fill="both", expand=True)
        ttk.Label(right, text="Āboli visā apmācībā un vidējais (50)",
                  font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(8, 4))
        self.chart = tk.Canvas(right, background="white", highlightthickness=1,
                               highlightbackground="#dce2ea")
        self.chart.pack(fill="both", expand=True)

    def restart(self):
        self.running = True
        self.pause_button.configure(text="Pauze")
        self.q_table = new_model()
        self.memory = VisitMemory()
        self.scores = []
        self.window_scores.clear()
        self.best = 0
        self.game = 0
        self.learning_updates = 0
        self.rng = random.Random(SEED)
        self.env = new_env(self.map_name.get(), 100000)
        self.view = self.env.reset()
        self.memory.observe(self.view)
        self.epsilon = 1.0
        self.update_view()

    def change_map(self, *_):
        self.restart()

    def toggle(self):
        self.running = not self.running
        self.pause_button.configure(text="Pauze" if self.running else "Turpināt")

    def _steps_per_tick(self):
        return {"Lēni": (1, 75), "Vidēji": (12, 8), "Ātri": (80, 1)}[self.speed.get()]

    def tick(self):
        if self.running:
            steps, delay = self._steps_per_tick()
            started = time.perf_counter()
            for _ in range(steps):
                self.step()
                if time.perf_counter() - started > 0.025:
                    break
            self.update_view()
            self.root.after(delay, self.tick)
        else:
            self.root.after(100, self.tick)

    def step(self):
        self.epsilon = epsilon_for_game(self.game)
        action = choose_model_action(self.view, self.q_table, self.memory,
                                     self.rng, self.epsilon)
        old_view = self.view
        old_memory = self.memory.copy()
        self.view, reward, done = self.env.step(action)
        reward = shaped_reward(old_view, self.view, reward, done, self.memory)
        if not done:
            self.memory.observe(self.view)
        update_model(self.q_table, old_view, old_memory, action, reward, self.view,
                     self.memory, done, ALPHA, GAMMA)
        self.learning_updates += 1
        if done:
            score = self.env.score
            self.scores.append(score)
            self.window_scores.append(score)
            self.best = max(self.best, score)
            self.game += 1
            if self.game >= GAMES:
                self.running = False
                self.pause_button.configure(text="Apmācība pabeigta")
                return
            self.env = new_env(self.map_name.get(), 100000 + self.game)
            self.view = self.env.reset()
            self.memory.reset()
            self.memory.observe(self.view)

    def update_view(self):
        self.draw_board()
        self.draw_chart()
        average = sum(self.window_scores) / len(self.window_scores) if self.window_scores else 0
        q_entries = sum(len(self.q_table[name]) for name in ("smart", "relative", "basic"))
        self.stats.configure(text=f"Spēle: {self.game + 1}/{GAMES}    "
                                  f"ε: {self.epsilon:.3f}    "
                                  f"Labākais: {self.best}    "
                                  f"Pēdējā: {self.scores[-1] if self.scores else 0}    "
                                  f"Vidēji 50: {average:.1f}    Q ieraksti: {q_entries}    "
                                  f"Q atjauninājumi: {self.learning_updates}")

    def draw_board(self):
        self.board.delete("all")
        h, w = self.view.height, self.view.width
        cell = min((self.board.winfo_width() - 24) / w,
                   (self.board.winfo_height() - 24) / h)
        cell = max(8, cell)
        ox, oy = 12, 12
        for r in range(h):
            for c in range(w):
                fill = "#344256" if (r, c) in self.view.walls else "#edf1f6"
                if (r, c) in self.view.walls or r in (0, h - 1) or c in (0, w - 1):
                    self.board.create_rectangle(ox+c*cell, oy+r*cell,
                                                ox+(c+1)*cell-1, oy+(r+1)*cell-1,
                                                fill=fill, outline="")
        for index, (r, c) in enumerate(self.view.snake):
            self.board.create_rectangle(ox+c*cell+1, oy+r*cell+1,
                                        ox+(c+1)*cell-2, oy+(r+1)*cell-2,
                                        fill="#15966b" if index == 0 else "#75c9a8",
                                        outline="")
        if self.view.food:
            r, c = self.view.food
            inset = cell * 0.18
            self.board.create_oval(ox+c*cell+inset, oy+r*cell+inset,
                                   ox+(c+1)*cell-inset, oy+(r+1)*cell-inset,
                                   fill="#e05c62", outline="")

    def draw_chart(self):
        self.chart.delete("all")
        width, height = max(200, self.chart.winfo_width()), max(150, self.chart.winfo_height())
        left, top, bottom = 38, 18, height - 28
        self.chart.create_line(left, top, left, bottom, fill="#9aa5b3")
        self.chart.create_line(left, bottom, width - 8, bottom, fill="#9aa5b3")
        if not self.scores:
            return
        stride = max(1, (len(self.scores) + 299) // 300)
        indices = list(range(0, len(self.scores), stride))
        if indices[-1] != len(self.scores) - 1:
            indices.append(len(self.scores) - 1)
        maximum = max(1, max(self.scores))
        raw_points, avg_points = [], []
        for i in indices:
            value = self.scores[i]
            x = left + i * (width - left - 12) / max(1, len(self.scores) - 1)
            raw_y = bottom - value * (bottom - top) / maximum
            recent = self.scores[max(0, i - 49):i + 1]
            avg = sum(recent) / len(recent)
            avg_y = bottom - avg * (bottom - top) / maximum
            raw_points.extend((x, raw_y))
            avg_points.extend((x, avg_y))
        if len(raw_points) >= 4:
            self.chart.create_line(*raw_points, fill="#c6d0dc", width=1)
            self.chart.create_line(*avg_points, fill="#20a77a", width=2)


def main():
    root = tk.Tk()
    LearningWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
