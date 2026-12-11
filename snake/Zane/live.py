"""Tkinter visual Q-learning trainer; opens its window immediately."""
from __future__ import annotations

import random
import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
for search_path in (ROOT, HERE):
    if str(search_path) in sys.path:
        sys.path.remove(str(search_path))
    sys.path.insert(0, str(search_path))

from snake import QTable, epsilon_greedy
from snake_env import DIRECTIONS
from train import make_env


class LiveTrainer:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Čūskiņas mācības")
        self.root.configure(bg="#fff5f8")
        self.table = QTable()
        self.rng = random.Random(42)
        self.game = 0
        self.moves_in_game = 0
        self.scores = []
        self.best = 0
        self.fast_mode = False
        self.alpha, self.gamma = 0.12, 0.95
        self.map_name = tk.StringVar(value="karte_1")
        self.speed = tk.IntVar(value=180)
        self.games_limit = tk.IntVar(value=1000)
        self.moves_limit = tk.IntVar(value=500)
        self.target_average = tk.DoubleVar(value=0.0)

        toolbar = tk.Frame(root, bg="#fff5f8")
        toolbar.pack(fill="x", padx=8, pady=6)
        tk.Label(toolbar, text="Karte:", bg="#fff5f8", fg="#70465c").pack(side="left")
        map_menu = tk.OptionMenu(toolbar, self.map_name, "karte_1", "karte_2", "karte_3",
                                 "karte_klavs", "zane", command=self.change_map)
        map_menu.config(bg="#ffe1eb", fg="#70465c", activebackground="#ffd0df",
                        highlightthickness=0, relief="flat")
        map_menu.pack(side="left")
        map_menu["menu"].config(bg="#fff5f8", fg="#70465c")
        settings = tk.Frame(root, bg="#fff5f8")
        settings.pack(fill="x", padx=8)
        for text, variable, start, end, width, increment in (
            ("Spēļu limits:", self.games_limit, 1, 1000000, 8, 1),
            ("Gājienu limits/spēlē:", self.moves_limit, 1, 1000000, 8, 1),
            ("Vidējā ābolu mērķis (50 spēles; 0=izslēgts):",
             self.target_average, 0, 1000, 6, 0.5),
        ):
            tk.Label(settings, text=text, bg="#fff5f8", fg="#70465c").pack(side="left")
            tk.Spinbox(settings, from_=start, to=end, increment=increment,
                       textvariable=variable, width=width, bg="#ffffff",
                       fg="#503748", buttonbackground="#ffd0df",
                       relief="flat", highlightthickness=1,
                       highlightbackground="#f2c4d2").pack(side="left", padx=(3, 10))
        speed_row = tk.Frame(root, bg="#fff5f8")
        speed_row.pack(fill="x", padx=8)
        tk.Label(speed_row, text="Ātrums (ms/gājiens):", bg="#fff5f8",
                 fg="#70465c").pack(side="left")
        tk.Scale(speed_row, from_=5, to=500, orient="horizontal", variable=self.speed,
                 length=220, bg="#fff5f8", fg="#70465c", troughcolor="#ffdce7",
                 activebackground="#e9a6bc", highlightthickness=0).pack(side="left")
        self.fast_button = tk.Button(toolbar, text="Ātrā apmācība: izslēgta",
                                     bg="#ffe1eb", fg="#70465c", activebackground="#ffd0df",
                                     relief="flat", padx=8,
                                     command=self.toggle_speed)
        self.fast_button.pack(side="left", padx=8)
        self.info = tk.Label(toolbar, text="", bg="#fff5f8", fg="#70465c")
        self.info.pack(side="right")

        self.board = tk.Canvas(root, width=500, height=500, bg="#fffafd",
                               highlightthickness=1, highlightbackground="#f2c4d2")
        self.board.pack(padx=8)
        self.curve = tk.Canvas(root, width=500, height=150, bg="#fffafd",
                               highlightthickness=1, highlightbackground="#f2c4d2")
        self.curve.pack(padx=8, pady=8)
        self.env = make_env(self.map_name.get(), 10000)
        self.view = self.env.view()
        self.draw()
        self.root.after(200, self.step)

    def change_map(self, _value=None):
        self.env = make_env(self.map_name.get(), 10000 + self.game)
        self.view = self.env.view()
        self.moves_in_game = 0
        self.draw()

    def toggle_speed(self):
        self.fast_mode = not self.fast_mode
        label = "ieslēgta" if self.fast_mode else "izslēgta"
        self.fast_button.config(text=f"Ātrā apmācība: {label}")

    def step(self):
        epsilon = max(0.04, 1.0 * 0.997 ** self.game)
        steps = 100 if self.fast_mode else 1
        for _ in range(steps):
            state = self.table.state_key(self.view)
            action = epsilon_greedy(self.table, self.view, epsilon, self.rng)
            next_view, reward, done = self.env.step(action)
            self.table.update(state, action, reward, self.table.state_key(next_view),
                              done, self.alpha, self.gamma)
            self.view = next_view
            self.moves_in_game += 1
            episode_done = done or self.moves_in_game >= max(1, self.moves_limit.get())
            if episode_done:
                self.finish_episode()
                if self.game >= max(1, self.games_limit.get()):
                    break
                if self.target_reached():
                    break
                epsilon = max(0.04, 1.0 * 0.997 ** self.game)
            if not self.fast_mode and episode_done:
                break
        if self.game >= max(1, self.games_limit.get()) or self.target_reached():
            average = self.recent_average()
            self.draw_curve()
            self.draw()
            reason = "sasniegts vidējais mērķis" if self.target_reached() else "sasniegts spēļu limits"
            self.info.config(
                text=f"Pabeigts: {self.game} spēles; vidēji {average:.2f} āboli ({reason}); labākais: {self.best}"
            )
            return
        average = self.recent_average()
        self.info.config(
            text=f"Spēle {self.game + 1}/{max(1, self.games_limit.get())}  "
                 f"Gājiens {self.moves_in_game}/{max(1, self.moves_limit.get())}  "
                 f"ε={epsilon:.3f}  Vidēji: {average:.2f}  Labākais: {self.best}"
        )
        self.draw()
        delay = 1 if self.fast_mode else max(1, self.speed.get())
        self.root.after(delay, self.step)

    def finish_episode(self):
        self.scores.append(self.env.score)
        self.best = max(self.best, self.env.score)
        self.game += 1
        self.moves_in_game = 0
        if self.game < max(1, self.games_limit.get()) and not self.target_reached():
            self.env = make_env(self.map_name.get(), 10000 + self.game)
            self.view = self.env.view()
        self.draw_curve()

    def recent_average(self) -> float:
        recent = self.scores[-50:]
        return sum(recent) / len(recent) if recent else 0.0

    def target_reached(self) -> bool:
        target = self.target_average.get()
        return target > 0 and len(self.scores) >= 50 and self.recent_average() >= target

    def draw(self):
        canvas = self.board
        canvas.delete("all")
        canvas.create_text(250, 13, text="uwu garden", fill="#b87591",
                           font=("TkDefaultFont", 10, "bold"))
        cell = min(470 // self.view.height, 470 // self.view.width)
        x_offset = (500 - self.view.width * cell) // 2
        y_offset = 28 + (455 - self.view.height * cell) // 2
        walls, snake = self.view.walls, self.view.snake
        snake_cells = set(snake)
        for row in range(self.view.height):
            for col in range(self.view.width):
                x1 = x_offset + col * cell
                y1 = y_offset + row * cell
                if (row, col) in walls:
                    canvas.create_rectangle(x1 + 2, y1 + 2, x1 + cell - 2, y1 + cell - 2,
                                            fill="#c9b9df", outline="#b6a2d0", width=1)
                    canvas.create_oval(x1 + cell * 0.34, y1 + cell * 0.34,
                                       x1 + cell * 0.66, y1 + cell * 0.66,
                                       fill="#e9def4", outline="")
                else:
                    canvas.create_rectangle(x1, y1, x1 + cell, y1 + cell,
                                            fill="#f3faed", outline="#e5f0df")
                if (row, col) in snake_cells and (row, col) != snake[0]:
                    segment = snake.index((row, col))
                    color = "#83c9a5" if segment % 2 else "#9bd8b8"
                    inset = max(2, cell * 0.12)
                    canvas.create_oval(x1 + inset, y1 + inset,
                                       x1 + cell - inset, y1 + cell - inset,
                                       fill=color, outline="#68b58d", width=1)

        head_row, head_col = snake[0]
        x1 = x_offset + head_col * cell
        y1 = y_offset + head_row * cell
        inset = max(2, cell * 0.08)
        canvas.create_oval(x1 + inset, y1 + inset, x1 + cell - inset, y1 + cell - inset,
                           fill="#8bd6b1", outline="#58ad82", width=2)
        dr, dc = DIRECTIONS[self.view.direction]
        cx, cy = x1 + cell / 2, y1 + cell / 2
        forward_x, forward_y = dc * cell * 0.13, dr * cell * 0.13
        side_x, side_y = -dr * cell * 0.17, dc * cell * 0.17
        eye_radius = max(1.5, cell * 0.07)
        for side in (-1, 1):
            ex = cx + forward_x + side * side_x
            ey = cy + forward_y + side * side_y
            canvas.create_oval(ex - eye_radius, ey - eye_radius,
                               ex + eye_radius, ey + eye_radius,
                               fill="#ffffff", outline="")
            pupil = eye_radius * 0.58
            canvas.create_oval(ex - pupil, ey - pupil, ex + pupil, ey + pupil,
                               fill="#425b59", outline="")
        blush_x, blush_y = -dr * cell * 0.22, dc * cell * 0.22
        for side in (-1, 1):
            bx = cx - forward_x * 0.35 + side * blush_x
            by = cy - forward_y * 0.35 + side * blush_y
            radius = max(1, cell * 0.055)
            canvas.create_oval(bx - radius, by - radius, bx + radius, by + radius,
                               fill="#f4a8ba", outline="")

        if self.view.food is not None:
            food_row, food_col = self.view.food
            fx = x_offset + food_col * cell
            fy = y_offset + food_row * cell
            canvas.create_oval(fx + cell * 0.2, fy + cell * 0.24,
                               fx + cell * 0.8, fy + cell * 0.84,
                               fill="#f28b9b", outline="#df647a", width=1)
            canvas.create_oval(fx + cell * 0.3, fy + cell * 0.36,
                               fx + cell * 0.42, fy + cell * 0.49,
                               fill="#ffdce1", outline="")
            canvas.create_line(fx + cell * 0.51, fy + cell * 0.29,
                               fx + cell * 0.54, fy + cell * 0.12,
                               fill="#8b6545", width=max(1, cell // 12))
            canvas.create_oval(fx + cell * 0.52, fy + cell * 0.1,
                               fx + cell * 0.78, fy + cell * 0.28,
                               fill="#8bd09b", outline="#67b57d")

    def draw_curve(self):
        canvas = self.curve
        canvas.delete("all")
        canvas.create_text(8, 12, anchor="w", text="Āboli spēlē un 50 spēļu slīdošais vidējais",
                           fill="#9d6680", font=("TkDefaultFont", 9, "bold"))
        if len(self.scores) < 2:
            return
        maximum = max(1, max(self.scores))
        points = []
        averages = []
        for i in range(len(self.scores)):
            averages.append(sum(self.scores[max(0, i - 49):i + 1]) /
                            len(self.scores[max(0, i - 49):i + 1]))
            x = 10 + 480 * i / max(1, len(self.scores) - 1)
            points.extend((x, 135 - 110 * self.scores[i] / maximum))
        if len(points) >= 4:
            canvas.create_line(*points, fill="#efb8ca", width=1)
        smooth = []
        for i, value in enumerate(averages):
            smooth.extend((10 + 480 * i / max(1, len(averages) - 1),
                           135 - 110 * value / maximum))
        if len(smooth) >= 4:
            canvas.create_line(*smooth, fill="#b879d1", width=3, smooth=True)


def main() -> None:
    root = tk.Tk()
    LiveTrainer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
