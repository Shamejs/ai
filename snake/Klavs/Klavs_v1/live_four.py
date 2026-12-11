import json
import math
import random
import sys
import tkinter as tk
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))

from snake_env import ACTIONS, SnakeEnv, is_deadly, next_cell
from train import ALPHA, GAMMA, EPSILON_END, EPSILON_START, features, shaped_reward


MAPS = ("karte_1", "karte_2", "karte_3", "karte_klavs")


class FourSnakeLive:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Četras čūskas — vienlaicīga Q-learning")
        self.speed = tk.IntVar(value=100)
        self.rng = random.Random(42)
        self.q_table = {}
        self.epsilon = EPSILON_START
        self.started_at = time.perf_counter()
        self.total_steps = 0
        self.states = {}
        self.canvases = {}
        self.labels = {}
        self.report_dir = HERE / "report"
        self.report_dir.mkdir(exist_ok=True)

        controls = tk.Frame(self.root)
        controls.pack(fill="x", padx=12, pady=(8, 4))
        tk.Label(controls, text="Ātrums").pack(side="left")
        tk.Scale(
            controls,
            variable=self.speed,
            from_=1,
            to=100,
            orient="horizontal",
            length=400,
        ).pack(side="left")

        self.chart = tk.Canvas(
            controls.master,
            width=760,
            height=180,
            bg="#101827",
            highlightthickness=0,
        )
        self.chart.pack(pady=(4, 8))

        grid = tk.Frame(self.root)
        grid.pack(padx=12, pady=8)

        for index, map_name in enumerate(MAPS):
            frame = tk.Frame(grid)
            row, column = divmod(index, 2)
            frame.grid(row=row * 2, column=column, padx=8, pady=8)
            canvas = tk.Canvas(frame, width=360, height=360, bg="#172238")
            canvas.pack()
            label = tk.Label(frame, text="", font=("Arial", 11), justify="left")
            label.pack(anchor="w")
            self.canvases[map_name] = canvas
            self.labels[map_name] = label
            env = SnakeEnv(map_name, 42)
            view = env.reset()
            self.states[map_name] = {
                "env": env,
                "view": view,
                "game": 1,
                "scores": [],
                "steps": 0,
            }

        self.root.after(1, self.update)

    def draw(self, map_name):
        state = self.states[map_name]
        env = state["env"]
        view = state["view"]
        canvas = self.canvases[map_name]
        canvas.delete("all")
        width = int(canvas["width"])
        height = int(canvas["height"])
        cell_width = width / env.width
        cell_height = height / env.height

        for row, column in env.walls:
            canvas.create_rectangle(
                column * cell_width, row * cell_height,
                (column + 1) * cell_width, (row + 1) * cell_height,
                fill="#62748a", outline="#62748a",
            )
        if view.food:
            row, column = view.food
            canvas.create_oval(
                column * cell_width + 4, row * cell_height + 4,
                (column + 1) * cell_width - 4, (row + 1) * cell_height - 4,
                fill="#ff6868",
            )
        for row, column in reversed(view.snake):
            canvas.create_rectangle(
                column * cell_width + 2, row * cell_height + 2,
                (column + 1) * cell_width - 2, (row + 1) * cell_height - 2,
                fill="#55c9a5",
            )

    def update_status(self, map_name):
        state = self.states[map_name]
        scores = state["scores"]
        elapsed = max(0.001, time.perf_counter() - self.started_at)
        total_games = sum(len(item["scores"]) for item in self.states.values())
        games_per_second = total_games / elapsed
        state["epsilon"] = self.epsilon
        self.labels[map_name].configure(
            text=(
                f"{map_name} | spēle {state['game']} | āboli {state['env'].score}\n"
                f"Vidēji {sum(scores) / len(scores) if scores else 0:.2f} | "
                f"Labākais {max(scores, default=0)} | epsilon {self.epsilon:.3f}\n"
                f"{games_per_second:.1f} spēles/s | "
                f"{self.total_steps / elapsed:.0f} gājieni/s | "
                f"kopā {total_games} spēles"
            )
        )

    def save_four_report(self):
        data = {}
        for map_name, state in self.states.items():
            scores = state["scores"]
            data[map_name] = {
                "games": len(scores),
                "scores": scores[-1000:],
                "average": sum(scores) / len(scores) if scores else 0,
                "best": max(scores, default=0),
            }
        data["q_states"] = len(self.q_table)
        data["epsilon"] = self.epsilon
        elapsed = max(0.001, time.perf_counter() - self.started_at)
        data["games_per_second"] = sum(
            len(state["scores"]) for state in self.states.values()
        ) / elapsed
        data["steps_per_second"] = self.total_steps / elapsed
        data["total_steps"] = self.total_steps
        data["elapsed_seconds"] = elapsed
        (self.report_dir / "data.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        sections = []
        for map_name, state in self.states.items():
            scores = state["scores"]
            sections.append(
                f"<div class='card'><h2>{map_name}</h2>"
                f"<p>Spēles: {len(scores)} | Vidēji: "
                f"{sum(scores) / len(scores) if scores else 0:.2f} | "
                f"Labākais: {max(scores, default=0)}</p>"
                f"<p>Āboli: {scores[-50:]}</p></div>"
            )
        html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Čūskas mācīšanās reporta</title>
<style>
body {{ background:#101827; color:#edf3ff; font-family:Arial; padding:24px }}
.card {{ background:#172238; border-radius:12px; padding:16px; margin:12px 0 }}
</style></head><body>
<h1>Čūskas mācīšanās reporta</h1>
<div class="card">
<b>Gājieni/s:</b> {data['steps_per_second']:.0f}<br>
<b>Spēles/s:</b> {data['games_per_second']:.1f}<br>
<b>Kopā gājieni:</b> {self.total_steps}<br>
<b>Q stāvokļi:</b> {len(self.q_table)}<br>
<b>Epsilon:</b> {self.epsilon:.4f}<br>
<b>Laiks:</b> {elapsed:.1f} sekundes
</div>
{''.join(sections)}
</body></html>"""
        (self.report_dir / "report.html").write_text(html, encoding="utf-8")

    def draw_chart(self):
        self.chart.delete("all")
        width = int(self.chart["width"])
        height = int(self.chart["height"])
        colors = {
            "karte_1": "#55c9a5",
            "karte_2": "#ffb44a",
            "karte_3": "#6b8cff",
            "karte_klavs": "#ff6868",
        }
        all_scores = [
            score
            for state in self.states.values()
            for score in state["scores"]
        ]
        maximum = max(10, max(all_scores, default=10))
        legend_x = 10
        for map_name, state in self.states.items():
            scores = state["scores"][-100:]
            if not scores:
                continue
            points = []
            for index, score in enumerate(scores):
                x = 10 + index * (width - 20) / max(1, len(scores) - 1)
                y = height - 18 - score * (height - 28) / maximum
                points.append((x, y))
            if len(points) > 1:
                self.chart.create_line(
                    points,
                    fill=colors[map_name],
                    width=2,
                )
            self.chart.create_text(
                legend_x,
                10,
                anchor="w",
                fill=colors[map_name],
                text=f"{map_name}: {scores[-1]}",
                font=("Arial", 9, "bold"),
            )
            legend_x += 150
        self.chart.create_text(
            width - 10,
            height - 8,
            anchor="e",
            fill="#aab7cc",
            text=f"gājieni/s: {self.total_steps / max(0.001, time.perf_counter() - self.started_at):.0f}",
            font=("Arial", 9),
        )

    def update(self):
        steps_per_map = self.speed.get()
        for _ in range(steps_per_map):
          for map_name in MAPS:
            state = self.states[map_name]
            env = state["env"]
            view = state["view"]

            if env.done:
                state["scores"].append(env.score)
                state["game"] += 1
                env = SnakeEnv(map_name, 42 + state["game"])
                view = env.reset()
                state["env"] = env
                state["view"] = view
            else:
                state_value = features(view)
                values = self.q_table.setdefault(state_value, [0.0, 0.0, 0.0])
                safe_actions = [
                    action
                    for action in ACTIONS
                    if not is_deadly(view, next_cell(view, action))
                ]
                if self.rng.random() < self.epsilon:
                    action = self.rng.choice(safe_actions or list(ACTIONS))
                else:
                    choices = safe_actions or list(ACTIONS)
                    action = max(choices, key=lambda item: (values[item], -item))

                previous_view = view
                view, reward, done = env.step(action)
                state["view"] = view
                next_state = features(view)
                next_values = self.q_table.get(next_state, [0.0, 0.0, 0.0])
                reward = shaped_reward(previous_view, view, reward, done)
                target = reward if done else reward + GAMMA * max(next_values)
                values[action] += ALPHA * (target - values[action])
                state["steps"] += 1
                self.total_steps += 1

            self.draw(map_name)
            self.update_status(map_name)

        total_games = sum(len(state["scores"]) for state in self.states.values())
        self.epsilon = EPSILON_END + (EPSILON_START - EPSILON_END) * math.exp(
            -total_games / 400
        )
        if total_games % 20 == 0:
            self.save_four_report()
        self.draw_chart()
        self.root.after(max(1, 101 - self.speed.get()), self.update)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    FourSnakeLive().run()
