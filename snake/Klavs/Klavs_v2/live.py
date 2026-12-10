"""Animated, from-scratch Q-learning demo for Klavs V2."""
import sys
import tkinter as tk
from tkinter import ttk
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))

from core import QTrainer
from train import COURSE_MAPS


class LiveDemo:
    def __init__(self, episodes=1000):
        self.episodes = episodes
        self.completed = 0
        self.scores = []
        self.trainer = QTrainer(seed=42)
        self.paused = True
        self.delay = 40
        self.root = tk.Tk()
        self.root.title("Klāvs V2 — čūskas Q-learning")
        self.root.configure(bg="#18212b")

        self.canvas = tk.Canvas(
            self.root, width=640, height=400, bg="#101820", highlightthickness=0
        )
        self.canvas.grid(row=0, column=0, rowspan=5, padx=14, pady=14)
        side = ttk.Frame(self.root, padding=12)
        side.grid(row=0, column=1, sticky="n")

        self.status = tk.StringVar(value="Pauzēts — spied Sākt")
        ttk.Label(side, textvariable=self.status, wraplength=250).pack(anchor="w")
        self.progress = tk.StringVar(value=f"Spēle 0/{episodes} · labākais: 0")
        ttk.Label(side, textvariable=self.progress).pack(anchor="w", pady=8)
        self.map_name = tk.StringVar(value=COURSE_MAPS[0])
        ttk.Label(side, text="Treniņa karte").pack(anchor="w")
        ttk.Combobox(
            side, textvariable=self.map_name, values=COURSE_MAPS, state="readonly"
        ).pack(fill="x")

        controls = ttk.Frame(side)
        controls.pack(fill="x", pady=10)
        self.button = ttk.Button(controls, text="Sākt", command=self.toggle)
        self.button.pack(side="left")
        ttk.Label(side, text="Ātrums (ms/gājiens)").pack(anchor="w")
        self.speed = tk.Scale(
            side, from_=1, to=250, orient="horizontal",
            command=self.change_speed, length=230
        )
        self.speed.set(self.delay)
        self.speed.pack(fill="x")
        self.chart = tk.Canvas(side, width=250, height=120, bg="#f5f7fa")
        self.chart.pack(pady=8)
        self.trainer.start_episode(self.map_name.get(), 100_000)
        self.draw()

    def change_speed(self, value):
        self.delay = int(float(value))

    def toggle(self):
        self.paused = not self.paused
        self.button.configure(text="Turpināt" if self.paused else "Pauze")
        if not self.paused:
            self.tick()

    def tick(self):
        if self.paused or self.completed >= self.episodes:
            return
        progress = min(1.0, self.completed / max(1, int(self.episodes * 0.8)))
        epsilon = 1.0 + (0.02 - 1.0) * progress
        finished = self.trainer.step(epsilon)
        self.draw()
        if finished:
            self.completed += 1
            self.scores.append(self.trainer.env.score)
            self.progress.set(
                f"Spēle {self.completed}/{self.episodes} · "
                f"šī: {self.trainer.env.score} · labākais: {max(self.scores)}"
            )
            if self.completed >= self.episodes:
                self.status.set("Treniņš pabeigts")
                self.paused = True
                self.button.configure(text="Pabeigts")
                self.draw_chart()
                return
            map_name = self.map_name.get()
            seed = 100_000 + self.completed
            self.trainer.start_episode(map_name, seed)
            if self.completed % 10 == 0:
                self.draw_chart()
        self.root.after(self.delay, self.tick)

    def draw(self):
        view = self.trainer.view
        self.canvas.delete("all")
        cell_width = 640 / view.width
        cell_height = 400 / view.height
        snake = set(view.snake)
        for row in range(view.height):
            for column in range(view.width):
                cell = (row, column)
                color = "#334155" if cell in view.walls else "#14212c"
                if cell in snake:
                    color = "#42d392" if cell == view.snake[0] else "#238b68"
                elif cell == view.food:
                    color = "#ff5d73"
                x1, y1 = column * cell_width, row * cell_height
                self.canvas.create_rectangle(
                    x1, y1, x1 + cell_width, y1 + cell_height,
                    fill=color, outline="#1c2b38"
                )
        if not self.paused:
            self.status.set(f"ε = {1.0 + (0.02 - 1.0) * min(1, self.completed / max(1, int(self.episodes * .8))):.3f}")

    def draw_chart(self):
        self.chart.delete("all")
        sample = self.scores[-100:]
        if not sample:
            return
        maximum = max(1, max(sample))
        width, height = 250, 120
        points = []
        for index, score in enumerate(sample):
            x = 5 + index * (width - 10) / max(1, len(sample) - 1)
            y = height - 8 - score * (height - 20) / maximum
            points.extend((x, y))
        if len(points) >= 4:
            self.chart.create_line(*points, fill="#147d64", width=2)
        self.chart.create_text(
            8, 8, anchor="nw", text=f"Pēdējās {len(sample)} spēles · max {maximum}"
        )

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    LiveDemo().run()
