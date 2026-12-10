import sys
import time
import tkinter as tk
import random
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
UI_KIT_ROOT = ROOT / "zans_sulojevs"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(UI_KIT_ROOT))

from ui_kit import (  # noqa: E402
    FONT_MONO,
    FONT_SMALL,
    FONT_TITLE,
    Button,
    Line,
    LineChart,
    Panel,
    Segmented,
    StatRow,
    Text,
    Theme,
)
from snake_env import ACTIONS, SnakeEnv, is_deadly, next_cell  # noqa: E402
import importlib.util

TRAIN_SPEC = importlib.util.spec_from_file_location(
    "klavs_snake_train",
    HERE / "train.py",
)
TRAIN_MODULE = importlib.util.module_from_spec(TRAIN_SPEC)
TRAIN_SPEC.loader.exec_module(TRAIN_MODULE)
ALPHA = TRAIN_MODULE.ALPHA
GAMMA = TRAIN_MODULE.GAMMA
EPSILON_END = TRAIN_MODULE.EPSILON_END
EPSILON_START = TRAIN_MODULE.EPSILON_START
features = TRAIN_MODULE.features
shaped_reward = TRAIN_MODULE.shaped_reward
policy_safe_actions = TRAIN_MODULE.safe_actions

MAP_NAMES = ("karte_1", "karte_2", "karte_3", "karte_klavs")
MAPS = tuple(
    (f"slot_{index}", f"Čūska {index}")
    for index in range(1, 17)
)
SPEEDS = (("slow", "Lēni"), ("fast", "Vidēji"), ("max", "Ātri"))


class LiveLab:
    def __init__(self, root):
        self.root = root
        self.theme = Theme("dark")
        self.speed = "max"
        self.report_every = tk.IntVar(value=100)
        self.target_games = 3000
        self.running = True
        self.epsilon = EPSILON_START
        self.best_population = None
        self.population = []
        self.replay_window = None
        self.replay_canvas = None
        self.replay_label = None
        self.best_replay_score = -1
        self.best_replay_frames = []
        self.best_replay_map = ""
        self.report_dir = HERE / "report"
        self.report_dir.mkdir(exist_ok=True)
        self.last_report_games = 0
        self.rng = random.Random(42)
        self.q_table = {}
        self.started = time.perf_counter()
        self.total_steps = 0
        self.q_updates = 0
        self.best_replay_score = -1
        self.q_updates = 0
        self.states = {}
        self.fields = {}
        self.labels = {}
        root.title("Čūska — Klava 4 karšu laboratorija")
        root.geometry("1500x920")
        root.minsize(1100, 720)
        self._build()
        self.theme.bind(self._restyle)
        self.restart()

    def _build(self):
        th = self.theme
        top = Panel(self.root, th, "bg")
        top.pack(fill="x")
        Text(top, th, "Čūska — 4 karšu laboratorija", bg="bg", font=FONT_TITLE).pack(
            side="left", padx=(16, 8), pady=12
        )
        self.subtitle = Text(top, th, "", color="muted", bg="bg")
        self.subtitle.pack(side="left")
        self.run_button = Button(top, th, "Pauze", self.toggle_run, "primary")
        self.run_button.pack(side="right", padx=(6, 16))
        Button(
            top,
            th,
            "Labākais gājiens",
            self.show_best_replay,
            "outline",
        ).pack(side="right", padx=6)
        Button(top, th, "Sākt no jauna", self.restart, "outline").pack(side="right", padx=6)
        self.theme_button = Button(top, th, "Gaišs", self.toggle_theme, "ghost")
        self.theme_button.pack(side="right", padx=6)
        Line(self.root, th).pack(fill="x")

        body = Panel(self.root, th, "stage")
        body.pack(fill="both", expand=True)
        inspector = Panel(body, th, "panel", width=310)
        inspector.pack(side="right", fill="y")
        inspector.pack_propagate(False)
        Line(body, th, vertical=True).pack(side="right", fill="y")

        fields_grid = tk.Frame(body, bg=th["stage"], bd=0, highlightthickness=0)
        fields_grid.pack(side="left", fill="both", expand=True, padx=12, pady=12)
        for column in range(4):
            fields_grid.columnconfigure(column, weight=1)
        for row in range(4):
            fields_grid.rowconfigure(row, weight=1)

        for index, (map_name, title) in enumerate(MAPS):
            frame = tk.Frame(fields_grid, bg=th["panel"], bd=0, highlightthickness=1)
            frame.grid(
                row=index // 4,
                column=index % 4,
                sticky="nsew",
                padx=5,
                pady=5,
            )
            Text(frame, th, title, font=FONT_TITLE).pack(anchor="w", padx=8, pady=(6, 2))
            field = tk.Canvas(frame, bd=0, highlightthickness=0)
            field.pack(fill="both", expand=True, padx=6, pady=(0, 4))
            label = Text(frame, th, "", color="muted", font=FONT_SMALL)
            label.pack(anchor="w", padx=8, pady=(0, 6))
            self.fields[map_name] = field
            self.labels[map_name] = label

        self.stats = StatRow(inspector, th, ("Spēles", "ε", "Labākais"))
        self.stats.pack(fill="x")
        Line(inspector, th).pack(fill="x")
        self.stats2 = StatRow(inspector, th, ("Gājieni/s", "Vidējie", "Q ieraksti"))
        self.stats2.pack(fill="x")
        Line(inspector, th).pack(fill="x")

        Text(inspector, th, "Ātrums", color="text-2").pack(
            anchor="w", padx=14, pady=(12, 6)
        )
        self.speed_control = Segmented(
            inspector, th, SPEEDS, self.speed, self.set_speed
        )
        self.speed_control.pack(fill="x", padx=14)

        Text(inspector, th, "Reporta atjaunošana", color="text-2").pack(
            anchor="w", padx=14, pady=(12, 6)
        )
        report_options = tk.Spinbox(
            inspector,
            from_=10,
            to=10000,
            increment=10,
            textvariable=self.report_every,
            width=8,
        )
        report_options.pack(anchor="w", padx=14)

        Text(inspector, th, "Mācīšanās līknes", font=FONT_TITLE).pack(
            anchor="w", padx=14, pady=(12, 0)
        )
        self.chart = LineChart(inspector, th, height=220, y_label="āboli", x_label="spēle")
        self.chart.pack(fill="both", expand=True, padx=8, pady=(4, 4))
        Text(inspector, th, "Nāves iemesli", font=FONT_TITLE).pack(
            anchor="w", padx=14, pady=(4, 0)
        )
        self.cause_chart = tk.Canvas(
            inspector,
            height=110,
            bd=0,
            highlightthickness=0,
        )
        self.cause_chart.pack(fill="x", padx=10, pady=(2, 4))
        Line(inspector, th).pack(fill="x")
        self.status = Text(inspector, th, "", color="faint", font=FONT_SMALL)
        self.status.pack(anchor="e", padx=14, pady=8)

    def _restyle(self):
        self.root.configure(bg=self.theme["bg"])
        self.theme_button.configure(text="Gaišs" if self.theme.name == "dark" else "Tumšs")
        for field in self.fields.values():
            field.configure(bg=self.theme["stage"])

    def toggle_theme(self):
        self.theme.toggle()

    def show_best_replay(self):
        if not self.best_replay_frames:
            self.subtitle.configure(text="Labākais gājiens vēl nav izveidots")
            return
        self.open_replay(
            self.best_replay_map,
            self.best_replay_frames,
            self.best_replay_score,
        )

    def toggle_run(self):
        if not self.running and sum(len(state["scores"]) for state in self.states.values()) >= self.target_games:
            self.restart()
            return
        self.running = not self.running
        self.run_button.configure(text="Pauze" if self.running else "Turpināt")

    def set_speed(self, speed):
        self.speed = speed

    def open_replay(self, map_name, frame_states, score):
        replay_alive = False
        if self.replay_window is not None:
            try:
                replay_alive = bool(self.replay_window.winfo_exists())
            except tk.TclError:
                replay_alive = False
        if not replay_alive:
            self.replay_window = tk.Toplevel(self.root)
            self.replay_window.title("Labākais čūskas gājiens")
            self.replay_window.geometry("620x680")
            self.replay_canvas = tk.Canvas(
                self.replay_window,
                width=600,
                height=600,
                bg=self.theme["stage"],
                bd=0,
                highlightthickness=0,
            )
            self.replay_canvas.pack(padx=10, pady=10)
            self.replay_label = tk.Label(
                self.replay_window,
                text="",
                font=FONT_MONO,
                bg=self.theme["panel"],
                fg=self.theme["text"],
            )
            self.replay_label.pack(fill="x", padx=10, pady=(0, 10))
        self.replay_window.attributes("-topmost", True)
        self.replay_window.after(3000, lambda: self.replay_window.attributes("-topmost", False))
        self.run_replay(map_name, frame_states, score)

    def run_replay(self, map_name, frame_states, score, index=0):
        try:
            if self.replay_window is None or not self.replay_window.winfo_exists():
                return
        except tk.TclError:
            return
        if index >= len(frame_states):
            self.replay_label.configure(
                text=f"{map_name} | labākais rezultāts: {score} āboli"
            )
            return
        frame = frame_states[index]
        canvas = self.replay_canvas
        canvas.delete("all")
        env_width = frame["width"]
        env_height = frame["height"]
        width = int(canvas["width"])
        height = int(canvas["height"])
        cell_width = width / env_width
        cell_height = height / env_height
        for row, column in frame["walls"]:
            canvas.create_rectangle(
                column * cell_width,
                row * cell_height,
                (column + 1) * cell_width,
                (row + 1) * cell_height,
                fill=self.theme["line-strong"],
                outline="",
            )
        if frame["food"] is not None:
            row, column = frame["food"]
            canvas.create_oval(
                column * cell_width + 4,
                row * cell_height + 4,
                (column + 1) * cell_width - 4,
                (row + 1) * cell_height - 4,
                fill=self.theme["danger"],
                outline="",
            )
        for snake_index, (row, column) in enumerate(frame["snake"]):
            canvas.create_rectangle(
                column * cell_width + 1,
                row * cell_height + 1,
                (column + 1) * cell_width - 1,
                (row + 1) * cell_height - 1,
                fill=self.theme["accent-strong"] if snake_index == 0 else self.theme["accent"],
                outline="",
            )
        self.replay_label.configure(
            text=f"{map_name} | gājiens {index + 1}/{len(frame_states)} | āboli {score}"
        )
        self.replay_window.after(
            90,
            lambda: self.run_replay(map_name, frame_states, score, index + 1),
        )

    def restart(self):
        self.q_table = {}
        self.epsilon = EPSILON_START
        self.started = time.perf_counter()
        self.total_steps = 0
        for map_name, _title in MAPS:
            current_map = self.rng.choice(MAP_NAMES)
            env = SnakeEnv(current_map, 100000 + len(self.states))
            self.states[map_name] = {
                "env": env,
                "view": env.reset(),
                "game": 1,
                "scores": [],
                "causes": {"siena": 0, "ķermenis": 0, "riņķošana": 0, "uzvara": 0},
                "map_name": current_map,
                "games_on_map": 0,
                "q_table": {},
                "mistakes": set(),
                "wins": [],
                "generation": 1,
                "mutation": 0.02,
                "episode_frames": [],
            }
        self.subtitle.configure(text="16 čūskas · 4 kartes · mērķis 3000 spēles · seed 42")
        self.running = True
        self.run_button.configure(text="Pauze")
        self.root.after(15, self.tick)

    def draw_field(self, map_name):
        state = self.states[map_name]
        env = state["env"]
        view = state["view"]
        field = self.fields[map_name]
        th = self.theme
        width = field.winfo_width()
        height = field.winfo_height()
        if width < 40 or height < 40:
            return
        field.delete("all")
        cell = max(4, min(width // env.width, height // env.height))
        x0 = (width - cell * env.width) // 2
        y0 = (height - cell * env.height) // 2
        for row, column in env.walls:
            field.create_rectangle(
                x0 + column * cell,
                y0 + row * cell,
                x0 + (column + 1) * cell,
                y0 + (row + 1) * cell,
                fill=th["line-strong"],
                outline="",
            )
        if view.food:
            row, column = view.food
            field.create_oval(
                x0 + column * cell + 3,
                y0 + row * cell + 3,
                x0 + (column + 1) * cell - 3,
                y0 + (row + 1) * cell - 3,
                fill=th["danger"],
                outline="",
            )
        for index, (row, column) in enumerate(view.snake):
            field.create_rectangle(
                x0 + column * cell + 1,
                y0 + row * cell + 1,
                x0 + (column + 1) * cell - 1,
                y0 + (row + 1) * cell - 1,
                fill=th["accent-strong"] if index == 0 else th["accent"],
                outline="",
            )

    def update_stats(self):
        all_scores = [
            score
            for state in self.states.values()
            for score in state["scores"]
        ]
        games = len(all_scores)
        best = max(all_scores, default=0)
        recent = [
            score
            for state in self.states.values()
            for score in state["scores"][-50:]
        ]
        average = sum(recent) / len(recent) if recent else 0
        q_entries = sum(len(state["q_table"]) for state in self.states.values())
        elapsed = max(0.001, time.perf_counter() - self.started)

        self.stats.set(0, str(games))
        self.stats.set(1, f"{self.epsilon:.3f}".replace(".", ","))
        self.stats.set(2, str(best))
        self.stats2.set(0, f"{self.total_steps / elapsed:.0f}")
        self.stats2.set(1, f"{average:.1f}".replace(".", ","))
        self.stats2.set(2, str(q_entries))
        self.status.configure(
            text=(
                f"{'Mācās' if self.running else 'Pauze'} · "
                f"{elapsed:.0f} s · "
                f"{self.q_updates / elapsed:.0f} Q atjauninājumi/s"
            )
        )

        series = []
        for index, (map_name, title) in enumerate(MAPS):
            scores = self.states[map_name]["scores"]
            if not scores:
                continue
            step = max(1, len(scores) // 400)
            points = [(i + 1, scores[i]) for i in range(0, len(scores), step)]
            series.append({
                "name": title,
                "token": f"series-{index % 4 + 1}",
                "points": points,
            })
        self.chart.set_series(series)
        self.draw_cause_chart()

        for map_name, title in MAPS:
            state = self.states[map_name]
            scores = state["scores"]
            recent_average = sum(scores[-50:]) / len(scores[-50:]) if scores[-50:] else 0
            self.labels[map_name].configure(
                text=(
                    f"{state['map_name']} | {state['game']} spēles | pēdējais "
                    f"{scores[-1] if scores else 0} | vidēji "
                    f"{recent_average:.1f} | labākais {max(scores, default=0)}"
                )
            )
            self.draw_field(map_name)

    def save_report(self):
        elapsed = max(0.001, time.perf_counter() - self.started)
        map_data = {}
        all_scores = []
        for map_name, state in self.states.items():
            scores = state["scores"]
            all_scores.extend(scores)
            map_data[map_name] = {
                "games": len(scores),
                "scores": scores[-1000:],
                "average": sum(scores) / len(scores) if scores else 0,
                "best": max(scores, default=0),
                "map": state["map_name"],
                "generation": state["generation"],
                "mistakes": len(state["mistakes"]),
                "wins": len(state["wins"]),
            }
        ranked = sorted(
            (
                (
                    sum(state["scores"][-100:]) / max(1, len(state["scores"][-100:])),
                    max(state["scores"], default=0),
                    map_name,
                    state["generation"],
                )
                for map_name, state in self.states.items()
            ),
            reverse=True,
        )
        q_entries = sum(len(state["q_table"]) for state in self.states.values())
        data = {
            "total_games": sum(len(state["scores"]) for state in self.states.values()),
            "total_steps": self.total_steps,
            "steps_per_second": self.total_steps / elapsed,
            "q_updates_per_second": self.q_updates / elapsed,
            "q_entries": q_entries,
            "epsilon": self.epsilon,
            "elapsed_seconds": elapsed,
            "best_slot": ranked[0] if ranked else None,
            "maps": map_data,
        }
        self.report_dir.mkdir(exist_ok=True)
        (self.report_dir / "data.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        width, height = 900, 260
        colors = ("#338ced", "#e76624", "#00a888", "#d28e05")
        maximum = max(10, max(all_scores, default=10))
        polylines = []
        for index, (map_name, record) in enumerate(map_data.items()):
            scores = record["scores"][-200:]
            points = []
            for point_index, score in enumerate(scores):
                x = 30 + point_index * (width - 60) / max(1, len(scores) - 1)
                y = height - 25 - score * (height - 50) / maximum
                points.append(f"{x:.1f},{y:.1f}")
            if points:
                polylines.append(
                    f'<polyline fill="none" stroke="{colors[index % 4]}" '
                    f'stroke-width="2.5" points="{" ".join(points)}">'
                    f'<title>{map_name}</title></polyline>'
                )
        cards = "".join(
            f"<div class='card'><h2>{name} ({record['map']})</h2>"
            f"<b>Labākais:</b> {record['best']} &nbsp;"
            f"<b>Vidējais:</b> {record['average']:.2f}<br>"
            f"<b>Spēles:</b> {record['games']} &nbsp;"
            f"<b>Generācija:</b> {record['generation']} &nbsp;"
            f"<b>Kļūdas:</b> {record['mistakes']} &nbsp;"
            f"<b>Uzvaras:</b> {record['wins']}</div>"
            for name, record in map_data.items()
        )
        html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Klava čūskas mācīšanās reporta</title>
<style>
body {{background:#111214;color:#e6e6e9;font-family:"Segoe UI",Arial;padding:24px}}
.top,.card {{background:#16171a;border:1px solid #26272c;border-radius:10px;padding:14px;margin:10px 0}}
svg {{background:#0d0e10;border-radius:8px}}
</style></head><body>
<h1>Klava čūska — automātisks mācīšanās reporta</h1>
<div class="top">
<b>Labākais slots pēdējās 100 spēlēs:</b> {ranked[0][2] if ranked else "-"} |
<b>Vidējais:</b> {ranked[0][0]:.2f} |
<b>Labākais rezultāts:</b> {ranked[0][1]} |
<b>Q ieraksti:</b> {q_entries} |
<b>Gājieni/s:</b> {data['steps_per_second']:.0f} |
<b>Q atjauninājumi/s:</b> {data['q_updates_per_second']:.0f}
</div>
<div class="card"><svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">
{''.join(polylines)}</svg></div>
{cards}
</body></html>"""
        (self.report_dir / "report.html").write_text(html, encoding="utf-8")

    def draw_cause_chart(self):
        self.cause_chart.delete("all")
        width = self.cause_chart.winfo_width()
        height = self.cause_chart.winfo_height()
        if width < 60 or height < 60:
            return
        causes = ("siena", "ķermenis", "riņķošana", "uzvara")
        colors = ("#338ced", "#e76624", "#00a888", "#d28e05")
        totals = {
            cause: sum(state["causes"][cause] for state in self.states.values())
            for cause in causes
        }
        maximum = max(1, max(totals.values()))
        left, right, top, bottom = 8, 8, 8, 22
        plot_width = width - left - right
        plot_height = height - top - bottom
        bar_width = plot_width / len(causes)
        for index, (cause, color) in enumerate(zip(causes, colors)):
            value = totals[cause]
            x0 = left + index * bar_width + 5
            x1 = left + (index + 1) * bar_width - 5
            bar_height = value * plot_height / maximum
            y1 = height - bottom
            self.cause_chart.create_rectangle(
                x0,
                y1 - bar_height,
                x1,
                y1,
                fill=color,
                outline="",
            )
            self.cause_chart.create_text(
                (x0 + x1) / 2,
                y1 - bar_height - 9,
                text=str(value),
                fill=self.theme["text"],
                font=FONT_MONO,
            )
            self.cause_chart.create_text(
                (x0 + x1) / 2,
                height - 8,
                text=cause,
                fill=self.theme["muted"],
                font=FONT_SMALL,
            )

    def tick(self):
        if self.running:
            budget = 0.20 if self.speed == "max" else (0.01 if self.speed == "fast" else 0)
            deadline = time.perf_counter() + budget
            repeats = 1 if self.speed == "slow" else (100 if self.speed == "fast" else 500)

            for _ in range(repeats):
                for map_name, _title in MAPS:
                    state = self.states[map_name]
                    env = state["env"]
                    view = state["view"]

                    if env.done:
                        state["scores"].append(env.score)
                        state["game"] += 1
                        state["games_on_map"] += 1
                        if env.score > self.best_replay_score:
                            self.best_replay_score = env.score
                            frames = state["episode_frames"][-3000:]
                            self.best_replay_frames = list(frames)
                            self.best_replay_map = state["map_name"]
                        if state["games_on_map"] >= 50:
                            new_map = self.rng.choice(MAP_NAMES)
                            state["map_name"] = new_map
                            state["games_on_map"] = 0
                        env = SnakeEnv(state["map_name"], 100000 + state["game"])
                        state["env"] = env
                        state["view"] = env.reset()
                        state["episode_frames"] = []
                    else:
                        state_value = features(view)
                        table = state["q_table"]
                        values = table.setdefault(state_value, [0.0, 0.0, 0.0])
                        safe_actions = policy_safe_actions(view, state_value)
                        if self.rng.random() < self.epsilon:
                            action = self.rng.choice(safe_actions or list(ACTIONS))
                        else:
                            choices = safe_actions or list(ACTIONS)
                            mistakes = state["mistakes"]
                            choices = [
                                item
                                for item in choices
                                if (state_value, item) not in mistakes
                            ] or choices
                            action = max(choices, key=lambda item: (values[item], -item))

                        previous_view = view
                        attempted_cell = next_cell(previous_view, action)
                        view, reward, done = env.step(action)
                        state["view"] = view
                        state["episode_frames"].append({
                            "width": env.width,
                            "height": env.height,
                            "walls": sorted(env.walls),
                            "snake": list(view.snake),
                            "food": view.food,
                        })
                        reward = shaped_reward(previous_view, view, reward, done)
                        if done:
                            target = reward
                        else:
                            next_state = features(view)
                            next_values = table.get(next_state, [0.0, 0.0, 0.0])
                            next_actions = policy_safe_actions(view, next_state)
                            target = reward + GAMMA * max(
                                next_values[item] for item in next_actions
                            )
                        values[action] += ALPHA * (target - values[action])
                        self.total_steps += 1
                        self.q_updates += 1
                        if done:
                            if env.food is None:
                                cause = "uzvara"
                                state["wins"].append(state_value)
                            elif env.hunger > len(env.free):
                                cause = "riņķošana"
                            else:
                                if attempted_cell in env.walls or not (
                                    0 <= attempted_cell[0] < env.height
                                    and 0 <= attempted_cell[1] < env.width
                                ):
                                    cause = "siena"
                                else:
                                    cause = "ķermenis"
                            state["causes"][cause] += 1
                            state["mistakes"].add((state_value, action))

                if self.speed == "slow":
                    break
                if self.speed == "max" and time.perf_counter() >= deadline:
                    break

            total_games = sum(
                len(state["scores"]) for state in self.states.values()
            )
            if total_games >= self.target_games and self.running:
                self.running = False
                self.save_report()
                self.run_button.configure(text="Vēlreiz")
            try:
                report_interval = max(10, int(self.report_every.get()))
            except (TypeError, tk.TclError):
                report_interval = 100
            if total_games - self.last_report_games >= report_interval:
                self.save_report()
                self.last_report_games = total_games
            if total_games > 0 and total_games % 1600 < 16:
                ranked = sorted(
                    self.states.values(),
                    key=lambda state: (
                        sum(state["scores"][-100:]) / max(1, len(state["scores"][-100:])),
                        max(state["scores"], default=0),
                    ),
                    reverse=True,
                )
                source = ranked[0]["q_table"]
                source_copy = {
                    state: values[:]
                    for state, values in source.items()
                }
                for state in ranked[8:]:
                    state["q_table"] = {
                        position: [
                            value + self.rng.uniform(-0.02, 0.02)
                            for value in values
                        ]
                        for position, values in source_copy.items()
                    }
                    state["generation"] += 1
                    state["scores"] = []
                    state["mistakes"].clear()
                    state["wins"].clear()
            self.epsilon = EPSILON_END + (EPSILON_START - EPSILON_END) * (
                2.718281828459045 ** (-total_games / 400)
            )

        self.update_stats()
        delay = 180 if self.speed == "slow" else 15
        self.root.after(delay, self.tick)


if __name__ == "__main__":
    root = tk.Tk()
    app = LiveLab(root)
    root.mainloop()
