import json
import random
import sys
import tkinter as tk
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))

from snake_env import ACTIONS, SnakeEnv, is_deadly, next_cell
from train import ALPHA, GAMMA, EPSILON_END, EPSILON_START, features, shaped_reward


class SnakeLive:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Klavs Q-learning čūska")
        self.map_name = tk.StringVar(value="karte_1")
        self.speed = tk.IntVar(value=100)
        self.rng = random.Random(42)
        self.q_table = {}
        self.game = 1
        self.scores = []
        self.report_dir = HERE / "report"
        self.report_dir.mkdir(exist_ok=True)
        self.history = []
        self.epsilon = EPSILON_START
        self.env = SnakeEnv(self.map_name.get(), 42)
        self.view = self.env.reset()
        main = tk.Frame(self.root)
        main.pack(padx=12, pady=12)
        left = tk.Frame(main)
        left.grid(row=0, column=0)
        right = tk.Frame(main)
        right.grid(row=0, column=1, sticky="n", padx=(12, 0))

        self.canvas = tk.Canvas(left, width=600, height=600, bg="#172238")
        self.canvas.pack()
        self.chart = tk.Canvas(left, width=600, height=140, bg="#101827", highlightthickness=0)
        self.chart.pack(pady=(8, 0))
        controls = tk.Frame(left)
        controls.pack(fill="x", pady=(8, 0))
        tk.Label(controls, text="Karte").pack(side="left")
        tk.OptionMenu(
            controls,
            self.map_name,
            "karte_1",
            "karte_2",
            "karte_3",
            "karte_klavs",
            command=self.change_map,
        ).pack(side="left", padx=(6, 18))
        tk.Label(controls, text="Ātrums").pack(side="left")
        tk.Scale(
            controls,
            variable=self.speed,
            from_=1,
            to=100,
            orient="horizontal",
            length=240,
        ).pack(side="left")

        self.status = tk.Label(right, text="", font=("Arial", 12), justify="left")
        self.status.pack(anchor="n")
        self.root.after(1, self.update)

    def change_map(self, _value):
        self.game = 1
        self.scores = []
        self.history = []
        self.env = SnakeEnv(self.map_name.get(), 42)
        self.view = self.env.reset()
        self.draw()

    def save_report(self):
        (self.report_dir / "data.json").write_text(
            json.dumps(
                {
                    "map": self.map_name.get(),
                    "scores": self.history,
                    "best": max(self.history, default=0),
                    "average": (
                        sum(self.history) / len(self.history) if self.history else 0
                    ),
                    "states": len(self.q_table),
                    "epsilon": self.epsilon,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        scores = self.history[-200:]
        width, height = 720, 240
        maximum = max(10, max(scores, default=10))
        points = []
        for index, score in enumerate(scores):
            x = 20 + index * (width - 40) / max(1, len(scores) - 1)
            y = height - 20 - score * (height - 40) / maximum
            points.append(f"{x:.1f},{y:.1f}")
        polyline = " ".join(points)
        html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Klava čūskas reporta</title>
<style>
body {{ background:#101827; color:#edf3ff; font-family:Arial; padding:24px }}
.card {{ background:#172238; border-radius:12px; padding:16px; margin-bottom:16px }}
svg {{ background:#0b1220; border-radius:8px }}
</style></head><body>
<h1>Klava čūskas mācīšanās reporta</h1>
<div class="card">
<b>Karte:</b> {self.map_name.get()} &nbsp;
<b>Spēles:</b> {len(self.history)} &nbsp;
<b>Vidēji āboli:</b> {sum(self.history) / len(self.history) if self.history else 0:.2f} &nbsp;
<b>Labākais:</b> {max(self.history, default=0)} &nbsp;
<b>Q stāvokļi:</b> {len(self.q_table)} &nbsp;
<b>Epsilon:</b> {self.epsilon:.3f}
</div>
<div class="card"><h2>Aboli pa spēlēm</h2>
<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<polyline fill="none" stroke="#55c9a5" stroke-width="3" points="{polyline}"/>
</svg></div>
</body></html>"""
        (self.report_dir / "report.html").write_text(html, encoding="utf-8")

    def draw(self):
        self.canvas.delete("all")
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        cell_width = width / self.env.width
        cell_height = height / self.env.height

        for row, column in self.env.walls:
            self.canvas.create_rectangle(
                column * cell_width, row * cell_height,
                (column + 1) * cell_width, (row + 1) * cell_height,
                fill="#62748a", outline="#62748a",
            )
        if self.view.food:
            row, column = self.view.food
            self.canvas.create_oval(
                column * cell_width + 5, row * cell_height + 5,
                (column + 1) * cell_width - 5, (row + 1) * cell_height - 5,
                fill="#ff6868",
            )
        for row, column in reversed(self.view.snake):
            self.canvas.create_rectangle(
                column * cell_width + 2, row * cell_height + 2,
                (column + 1) * cell_width - 2, (row + 1) * cell_height - 2,
                fill="#55c9a5",
            )

    def draw_chart(self):
        self.chart.delete("all")
        if not self.scores:
            return
        width = int(self.chart["width"])
        height = int(self.chart["height"])
        maximum = max(10, max(self.scores))
        points = []
        for index, score in enumerate(self.scores[-100:]):
            x = 10 + index * (width - 20) / max(1, len(self.scores[-100:]) - 1)
            y = height - 10 - score * (height - 20) / maximum
            points.append((x, y))
        if len(points) > 1:
            self.chart.create_line(points, fill="#55c9a5", width=2)
        for window in (10, 50):
            if len(self.scores) >= window:
                averages = [
                    sum(self.scores[max(0, index - window + 1):index + 1]) / min(window, index + 1)
                    for index in range(len(self.scores[-100:]))
                ]
                smooth_points = [
                    (
                        10 + index * (width - 20) / max(1, len(averages) - 1),
                        height - 10 - value * (height - 20) / maximum,
                    )
                    for index, value in enumerate(averages)
                ]
                color = "#ffb44a" if window == 10 else "#6b8cff"
                if len(smooth_points) > 1:
                    self.chart.create_line(smooth_points, fill=color, width=2)

    def update(self):
        if self.env.done:
            self.scores.append(self.env.score)
            self.history.append(self.env.score)
            if len(self.history) % 10 == 0:
                self.save_report()
            best = max(self.scores)
            average = sum(self.scores) / len(self.scores)
            self.status.configure(
                text=(
                    f"Karte: {self.map_name.get()}\n"
                    f"Spēle: {self.game}\n"
                    f"Aboli: {self.env.score}\n"
                    f"Vidēji: {average:.2f}\n"
                    f"Labākais: {best}\n"
                    f"Epsilon: {self.epsilon:.3f}\n"
                    f"Q stāvokļi: {len(self.q_table)}"
                )
            )
            self.game += 1
            self.epsilon = EPSILON_END + (EPSILON_START - EPSILON_END) * (
                max(0.0, 1 - self.game / 5000)
            )
            self.env = SnakeEnv(self.map_name.get(), 42 + self.game)
            self.view = self.env.reset()
        else:
            state = features(self.view)
            values = self.q_table.setdefault(state, [0.0, 0.0, 0.0])
            safe_actions = [
                action
                for action in ACTIONS
                if not is_deadly(self.view, next_cell(self.view, action))
            ]
            if self.rng.random() < self.epsilon:
                action = self.rng.choice(safe_actions or list(ACTIONS))
            else:
                choices = safe_actions or list(ACTIONS)
                action = max(choices, key=lambda item: (values[item], -item))
            previous_view = self.view
            self.view, reward, done = self.env.step(action)
            next_state = features(self.view)
            next_values = self.q_table.get(next_state, [0.0, 0.0, 0.0])
            reward = shaped_reward(previous_view, self.view, reward, done)
            target = reward if done else reward + GAMMA * max(next_values)
            values[action] += ALPHA * (target - values[action])
            average = (
                sum(self.scores) / len(self.scores) if self.scores else 0.0
            )
            self.status.configure(
                text=(
                    f"Karte: {self.map_name.get()}\n"
                    f"Spēle: {self.game}\n"
                    f"Aboli: {self.env.score}\n"
                    f"Vidēji: {average:.2f}\n"
                    f"Labākais: {max(self.scores, default=0)}\n"
                    f"Epsilon: {self.epsilon:.3f}\n"
                    f"Q stāvokļi: {len(self.q_table)}"
                )
            )
        self.draw()
        self.draw_chart()
        self.root.after(max(1, 101 - self.speed.get()), self.update)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    SnakeLive().run()
