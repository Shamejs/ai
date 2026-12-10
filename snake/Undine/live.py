"""Animēta čūskas apmācība ar Q-learning."""
import json
import queue
import random
import sys
import threading
import tkinter as tk
from collections import deque
from pathlib import Path
from tkinter import ttk

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for import_path in (HERE, ROOT):
    if str(import_path) not in sys.path:
        sys.path.insert(0, str(import_path))

from agent import (
    FEATURE_SCHEMA, LOOP_PENALTY, PROGRESS_REWARD, STEP_COST, choose_action,
    load_q_table, state_features, update_visit_memory,
)
from snake_env import ACTIONS, DIRECTIONS, SnakeEnv, is_deadly, map_names, next_cell

GAMES = 10_000
MAX_STEPS = 400
ALPHA = 0.12
GAMMA = 0.95
SEED = 42


def learn_step(q_table, action, old_view, reward, new_view, done, revisited=False):
    old_state = state_features(old_view)
    new_state = state_features(new_view)
    old_values = q_table.setdefault(old_state, [0.0, 0.0, 0.0])
    next_values = q_table.setdefault(new_state, [0.0, 0.0, 0.0])

    if not done and old_view.food is not None and new_view.food == old_view.food:
        old_distance = abs(old_view.food[0] - old_view.snake[0][0]) + abs(
            old_view.food[1] - old_view.snake[0][1]
        )
        new_distance = abs(old_view.food[0] - new_view.snake[0][0]) + abs(
            old_view.food[1] - new_view.snake[0][1]
        )
        reward -= STEP_COST
        reward += PROGRESS_REWARD * (old_distance - new_distance)
        if revisited:
            reward -= LOOP_PENALTY

    safe_next = [
        next_action for next_action in ACTIONS
        if not is_deadly(new_view, next_cell(new_view, next_action))
    ]
    best_next = max(next_values[action] for action in (safe_next or list(ACTIONS)))
    target = reward if done else reward + GAMMA * best_next
    old_values[action] += ALPHA * (target - old_values[action])


class LearningWindow:
    def __init__(self, root):
        self.root = root
        self.root.title("Undine — čūska, kas mācās")
        self.root.geometry("1120x720")
        self.root.minsize(900, 600)
        self.events = queue.Queue()
        self.view_lock = threading.Lock()
        self.latest_view = None
        self.scores = []
        self.recent_scores = deque(maxlen=50)
        self.q_table = {}
        self.training = False
        self.demo_running = False
        self.demo_generation = 0
        self.paused = threading.Event()
        self.cancel = threading.Event()
        available_maps = map_names()
        default_map = "karte_3" if "karte_3" in available_maps else available_maps[0]
        self.map_name = tk.StringVar(value=default_map)
        self.speed = tk.StringVar(value="Vidēji")
        self.game_number = 0
        self.best_score = 0
        self.demo_number = 0

        self._layout()
        self._set_view(SnakeEnv(self.map_name.get(), SEED).view())
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(40, self.poll)

    def _layout(self):
        controls = ttk.Frame(self.root, padding=(12, 10))
        controls.pack(fill="x")
        ttk.Label(controls, text="Čūska, kas mācās",
                  font=("Segoe UI", 19, "bold")).pack(side="left")
        ttk.Label(controls, text=" Karte").pack(side="left", padx=(24, 5))
        self.map_picker = ttk.Combobox(
            controls, textvariable=self.map_name, values=map_names(),
            state="readonly", width=13,
        )
        self.map_picker.pack(side="left")
        self.map_picker.bind("<<ComboboxSelected>>", self.change_map)
        ttk.Label(controls, text=" Ātrums").pack(side="left", padx=(14, 5))
        ttk.Combobox(
            controls, textvariable=self.speed, values=("Lēni", "Vidēji", "Ātri"),
            state="readonly", width=9,
        ).pack(side="left")
        self.start_button = ttk.Button(
            controls, text="Sākt 10 000 spēļu apmācību", command=self.start_training
        )
        self.start_button.pack(side="right", padx=(6, 0))
        self.pause_button = ttk.Button(controls, text="Pauze", command=self.toggle_pause)
        self.pause_button.pack(side="right")

        self.status = ttk.Label(self.root, text="Gatavs apmācībai", padding=(12, 3))
        self.status.pack(fill="x")

        body = ttk.Frame(self.root, padding=(12, 8))
        body.pack(fill="both", expand=True)
        self.board = tk.Canvas(
            body, width=600, height=560, background="#10271d",
            highlightthickness=0,
        )
        self.board.pack(side="left", fill="both", expand=True, padx=(0, 12))

        right = ttk.Frame(body, width=410)
        right.pack(side="right", fill="both", expand=True)
        ttk.Label(right, text="Āboli katrā spēlē · vidējais no 50",
                  font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(8, 6))
        self.chart = tk.Canvas(
            right, background="#fbfcfd", highlightthickness=1,
            highlightbackground="#dce3e8",
        )
        self.chart.pack(fill="both", expand=True)
        ttk.Label(
            right,
            text="Zaļā līnija rāda pēdējo 50 spēļu vidējo. "
                 "Atkārtotas šūnas tiek sodītas, un čūska izvēlas drošus gājienus. "
                 "Pēc apmācības tā demonstrē apgūto.",
            wraplength=390, padding=(0, 10),
        ).pack(anchor="w")

    def _set_view(self, view):
        with self.view_lock:
            self.latest_view = view

    def change_map(self, *_):
        env = SnakeEnv(self.map_name.get(), SEED)
        self._set_view(env.view())
        self.draw_board(env.view())
        self.draw_chart()
        if self.demo_running:
            self.start_demo()

    def start_training(self):
        if self.training:
            return
        self.cancel.clear()
        self.paused.clear()
        self.training = True
        self.demo_running = False
        self.demo_generation += 1
        self.scores = []
        self.recent_scores.clear()
        self.q_table = {}
        self.game_number = 0
        self.best_score = 0
        self.start_button.configure(state="disabled")
        self.map_picker.configure(state="disabled")
        self.pause_button.configure(text="Pauze", state="normal")
        self.status.configure(text="Sākas apmācība...")
        self.draw_chart()
        worker = threading.Thread(target=self.train, args=(self.map_name.get(),), daemon=True)
        worker.start()

    def train(self, map_name):
        rng = random.Random(SEED)
        table = {}
        try:
            table_path = Path(__file__).with_name("q_table.json")
            table, metadata = load_q_table(table_path)
            previous_games = metadata.get("games", 0)
            epsilon_start = 0.8 if previous_games == 0 else 0.25
            history_scores = []
            for game in range(GAMES):
                if self.cancel.is_set():
                    return
                while self.paused.is_set() and not self.cancel.is_set():
                    self.cancel.wait(0.05)

                env = SnakeEnv(map_name, 100_000 + game)
                view = env.view()
                epsilon = max(0.04, epsilon_start - game * (epsilon_start - 0.04) / 5000)
                visited = {view.snake[0]}
                for _ in range(MAX_STEPS):
                    if self.cancel.is_set():
                        return
                    while self.paused.is_set() and not self.cancel.is_set():
                        self.cancel.wait(0.05)
                    action = choose_action(view, table, rng, epsilon, visited)
                    old_view = view
                    view, reward, done = env.step(action)
                    revisited = update_visit_memory(old_view, view, visited)
                    learn_step(table, action, old_view, reward, view, done, revisited)
                    self._set_view(view)
                    if done:
                        break

                history_scores.append(env.score)
                self.events.put(("episode", game + 1, env.score, epsilon, len(table)))
            with table_path.open("w", encoding="utf-8") as file:
                json.dump(
                    {
                        "games": previous_games + GAMES,
                        "map": map_name,
                        "seed": SEED,
                        "features": FEATURE_SCHEMA,
                        "q_table": [
                            {"state": list(state), "values": values}
                            for state, values in table.items()
                        ],
                    },
                    file,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
            history_path = Path(__file__).with_name("training_history.json")
            with history_path.open("w", encoding="utf-8") as file:
                json.dump(
                    {
                        "games": previous_games + GAMES,
                        "training_games": GAMES,
                        "previous_games": previous_games,
                        "map": map_name,
                        "seed": SEED,
                        "scores": history_scores,
                    },
                    file,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
            self.events.put(("finished", table, None))
        except Exception as exc:
            self.events.put(("finished", table, f"{type(exc).__name__}: {exc}"))

    def toggle_pause(self):
        if self.paused.is_set():
            self.paused.clear()
            self.pause_button.configure(text="Pauze")
        else:
            self.paused.set()
            self.pause_button.configure(text="Turpināt")

    def poll(self):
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
                _, number, score, epsilon, states = event
                self.game_number = number
                self.scores.append(score)
                self.recent_scores.append(score)
                self.best_score = max(self.best_score, score)
                average = sum(self.recent_scores) / len(self.recent_scores)
                self.status.configure(
                    text=f"Apmācība {number:,}/{GAMES:,}  ·  "
                         f"ε {epsilon:.2f}  ·  labākais {self.best_score} āboli  ·  "
                         f"vidēji pēdējās 50: {average:.1f}  ·  Q stāvokļi {states}"
                )
                changed = True
            else:
                _, table, error = event
                self.training = False
                self.q_table = table
                self.map_picker.configure(state="readonly")
                self.start_button.configure(state="normal")
                self.pause_button.configure(state="normal", text="Pauze")
                self.paused.clear()
                if error:
                    self.status.configure(text=f"Apmācības kļūda: {error}")
                    self.pause_button.configure(state="disabled")
                else:
                    self.status.configure(text="Apmācība pabeigta; Q tabula saglabāta q_table.json")
                    self.start_demo()
                changed = True

        if changed:
            self.draw_chart()
        self.root.after(40, self.poll)

    def start_demo(self):
        self.demo_running = True
        self.demo_generation += 1
        self.demo_number += 1
        self.demo_rng = random.Random(SEED + self.demo_number)
        self.demo_env = SnakeEnv(self.map_name.get(), 9_000_000 + self.demo_number)
        self.demo_view = self.demo_env.view()
        self.demo_visited = {self.demo_view.snake[0]}
        self._set_view(self.demo_view)
        self.demo_tick(self.demo_generation)

    def demo_tick(self, generation):
        if generation != self.demo_generation:
            return
        if not self.demo_running or self.training or self.paused.is_set():
            self.root.after(100, self.demo_tick, generation)
            return
        action = choose_action(
            self.demo_view, self.q_table, self.demo_rng, 0.0, self.demo_visited
        )
        old_view = self.demo_view
        self.demo_view, _, done = self.demo_env.step(action)
        update_visit_memory(old_view, self.demo_view, self.demo_visited)
        self._set_view(self.demo_view)
        if done:
            score = self.demo_env.score
            self.status.configure(text=f"Apmācība pabeigta · demonstrācijas spēle: {score} āboli")
            self.demo_number += 1
            self.demo_rng = random.Random(SEED + self.demo_number)
            self.demo_env = SnakeEnv(self.map_name.get(), 9_000_000 + self.demo_number)
            self.demo_view = self.demo_env.view()
            self.demo_visited = {self.demo_view.snake[0]}
        delay = {"Lēni": 180, "Vidēji": 80, "Ātri": 25}[self.speed.get()]
        self.root.after(delay, self.demo_tick, generation)

    def draw_board(self, view):
        self.board.delete("all")
        width = max(1, self.board.winfo_width())
        height = max(1, self.board.winfo_height())
        cell = min((width - 24) / view.width, (height - 24) / view.height)
        cell = max(8, cell)
        ox = (width - cell * view.width) / 2
        oy = (height - cell * view.height) / 2

        for r in range(view.height):
            for c in range(view.width):
                x1, y1 = ox + c * cell, oy + r * cell
                x2, y2 = x1 + cell, y1 + cell
                if (r, c) in view.walls:
                    self.board.create_rectangle(
                        x1, y1, x2, y2, fill="#293d38", outline="#142721", width=1
                    )
                    self.board.create_rectangle(
                        x1 + cell * 0.17, y1 + cell * 0.17,
                        x2 - cell * 0.17, y2 - cell * 0.17,
                        fill="#486158", outline="#567064", width=1,
                    )
                else:
                    grass = "#193b2b" if (r + c) % 2 else "#1c422f"
                    self.board.create_rectangle(
                        x1, y1, x2, y2, fill=grass, outline="#204632", width=1
                    )

        centers = [(ox + (c + 0.5) * cell, oy + (r + 0.5) * cell)
                   for r, c in view.snake]
        for index in range(len(centers) - 1):
            x1, y1 = centers[index]
            x2, y2 = centers[index + 1]
            shade = "#347f46" if index % 2 else "#3d914f"
            self.board.create_line(
                x1, y1, x2, y2, fill="#12512f", width=cell * 0.78,
                capstyle=tk.ROUND,
            )
            self.board.create_line(
                x1, y1, x2, y2, fill=shade, width=cell * 0.63,
                capstyle=tk.ROUND,
            )
        for index, (cx, cy) in enumerate(centers[1:]):
            radius = cell * (0.32 if index % 2 else 0.34)
            color = "#3d914f" if index % 2 else "#347f46"
            self.board.create_oval(
                cx - radius, cy - radius, cx + radius, cy + radius,
                fill=color, outline="#12512f", width=1,
            )
            self.board.create_arc(
                cx - radius * 0.55, cy - radius * 0.65,
                cx + radius * 0.55, cy + radius * 0.35,
                start=25, extent=125, style=tk.ARC, outline="#a0d17b", width=2,
            )

        if centers:
            self.draw_head(centers[0], cell, view.direction)
        if view.food is not None:
            self.draw_apple(ox + (view.food[1] + 0.5) * cell,
                            oy + (view.food[0] + 0.5) * cell, cell)

    def draw_head(self, center, cell, direction):
        cx, cy = center
        radius = cell * 0.4
        self.board.create_oval(
            cx - radius, cy - radius, cx + radius, cy + radius,
            fill="#54a85a", outline="#12512f", width=2,
        )
        dr, dc = DIRECTIONS[direction]
        side_r, side_c = DIRECTIONS[(direction + 1) % 4]
        for side in (-1, 1):
            ex = cx + dc * cell * 0.17 + side_c * cell * 0.18 * side
            ey = cy + dr * cell * 0.17 + side_r * cell * 0.18 * side
            eye = cell * 0.115
            self.board.create_oval(
                ex - eye, ey - eye, ex + eye, ey + eye,
                fill="#f3f1dc", outline="#173c27", width=1,
            )
            pupil = cell * 0.055
            px, py = ex + dc * cell * 0.035, ey + dr * cell * 0.035
            self.board.create_oval(
                px - pupil, py - pupil, px + pupil, py + pupil,
                fill="#12241b", outline="",
            )

    def draw_apple(self, cx, cy, cell):
        radius = cell * 0.34
        self.board.create_oval(
            cx - radius, cy - radius * 0.85, cx + radius, cy + radius,
            fill="#c52d32", outline="#762126", width=2,
        )
        self.board.create_oval(
            cx - radius * 0.58, cy - radius * 0.62,
            cx - radius * 0.1, cy - radius * 0.15,
            fill="#f17458", outline="",
        )
        self.board.create_line(
            cx, cy - radius * 0.65, cx + cell * 0.04, cy - radius * 1.15,
            fill="#624326", width=max(2, cell * 0.07),
        )
        self.board.create_oval(
            cx + cell * 0.02, cy - radius * 1.12,
            cx + cell * 0.25, cy - radius * 0.83,
            fill="#70a94b", outline="#47733a",
        )

    def draw_chart(self):
        self.chart.delete("all")
        width = max(240, self.chart.winfo_width())
        height = max(200, self.chart.winfo_height())
        left, top, bottom = 42, 24, height - 34
        right = width - 14
        self.chart.create_line(left, top, left, bottom, fill="#aeb8bf")
        self.chart.create_line(left, bottom, right, bottom, fill="#aeb8bf")
        self.chart.create_text(left, 9, anchor="w", text="Āboli", fill="#66727b")
        self.chart.create_text(left, height - 12, anchor="w", text="1. spēle", fill="#66727b")
        if not self.scores:
            self.chart.create_text(
                (left + right) / 2, (top + bottom) / 2,
                text="Grafiks parādīsies apmācības laikā", fill="#78858c",
            )
            return

        maximum = max(1, max(self.scores))
        stride = max(1, len(self.scores) // 500)
        raw_points, average_points = [], []
        for index in range(0, len(self.scores), stride):
            x = left + index * (right - left) / max(1, GAMES - 1)
            y = bottom - self.scores[index] * (bottom - top) / maximum
            raw_points.extend((x, y))
            window = self.scores[max(0, index - 49):index + 1]
            average = sum(window) / len(window)
            avg_y = bottom - average * (bottom - top) / maximum
            average_points.extend((x, avg_y))
        if len(raw_points) >= 4:
            self.chart.create_line(*raw_points, fill="#c4ccd1", width=1)
            self.chart.create_line(*average_points, fill="#218c50", width=3)
        self.chart.create_text(
            right, height - 12, anchor="e",
            text=f"{len(self.scores):,}. spēle", fill="#66727b",
        )

    def close(self):
        self.cancel.set()
        self.demo_running = False
        self.root.destroy()


def main():
    root = tk.Tk()
    LearningWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
