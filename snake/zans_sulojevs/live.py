"""Animated learning: a window that shows how the snake learns.

    python snake/zans_sulojevs/live.py

The training starts at once. The window shows the field, the learning curve,
the game number, epsilon and the best result. You can change the speed and the map.
This is a quick sample. It does not save a table and it does not use the tournament seeds.
Only the Python standard library (Tkinter).
"""
import sys
import time
import tkinter as tk
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from ui_kit import (FONT_MONO, FONT_SMALL, FONT_TITLE, Button, Line, LineChart, Panel,  # noqa: E402
                    Segmented, StatRow, Text, Theme)
from zans_core import ALL_MAPS, MAP_TITLES, SEED, QTable, Trainer  # noqa: E402

GAMES = 3000                 # Games in one live training.
AVERAGE_WINDOW = 50
SPEEDS = (("slow", "Lēni"), ("fast", "Vidēji"), ("max", "Ātri"))
SLOW_DELAY_MS = 70           # One step for each tick in the slow mode.
FAST_STEPS = 40              # Steps for each tick in the medium mode.
MAX_BUDGET_S = 0.03          # Work time for each tick in the fast mode.
TICK_MS = 15


class LiveApp:
    def __init__(self, root):
        self.root = root
        self.theme = Theme("dark")
        self.map_name = ALL_MAPS[0]
        self.speed = "max"
        self.running = True
        self.job = None
        root.title("Čūska, kas mācās")
        root.geometry("1040x640")
        root.minsize(680, 520)
        self._build()
        self.theme.bind(self._restyle)
        self.restart()

    # ------------------------------------------------------------ layout

    def _build(self):
        th = self.theme
        top = Panel(self.root, th, "bg")
        top.pack(fill="x")
        Text(top, th, "Čūska, kas mācās", bg="bg", font=FONT_TITLE).pack(side="left", padx=(16, 8),
                                                                         pady=12)
        self.subtitle = Text(top, th, "", color="muted", bg="bg")
        self.subtitle.pack(side="left")
        self.run_button = Button(top, th, "Pauze", self.toggle_run, "primary")
        self.run_button.pack(side="right", padx=(6, 16))
        Button(top, th, "Sākt no jauna", self.restart, "outline").pack(side="right", padx=6)
        self.theme_button = Button(top, th, "Gaišs", self.toggle_theme, "ghost")
        self.theme_button.pack(side="right", padx=6)
        Line(self.root, th).pack(fill="x")

        body = Panel(self.root, th, "stage")
        body.pack(fill="both", expand=True)
        inspector = Panel(body, th, "panel", width=304)
        inspector.pack(side="right", fill="y")
        inspector.pack_propagate(False)
        Line(body, th, vertical=True).pack(side="right", fill="y")
        self.field = tk.Canvas(body, bd=0, highlightthickness=0)
        self.field.pack(side="left", fill="both", expand=True, padx=16, pady=16)
        self.field.bind("<Configure>", lambda e: self.draw_field(force=True))

        self.stats = StatRow(inspector, th, ("Spēle", "ε", "Labākais"))
        self.stats.pack(fill="x")
        Line(inspector, th).pack(fill="x")
        self.stats2 = StatRow(inspector, th, ("Pēdējā", f"Vidēji {AVERAGE_WINDOW}", "Stāvokļi"))
        self.stats2.pack(fill="x")
        Line(inspector, th).pack(fill="x")

        Text(inspector, th, "Ātrums", color="text-2").pack(anchor="w", padx=14, pady=(12, 6))
        self.speed_control = Segmented(inspector, th, SPEEDS, self.speed, self.set_speed)
        self.speed_control.pack(fill="x", padx=14)
        Text(inspector, th, "Lēni: redzams katrs gājiens. Ātri: treniņš beidzas 1–2 minūtēs.",
             color="faint", font=FONT_SMALL, wraplength=270, justify="left").pack(
            anchor="w", padx=14, pady=(4, 0))

        Text(inspector, th, "Karte", color="text-2").pack(anchor="w", padx=14, pady=(12, 6))
        self.map_control = Segmented(inspector, th, [(name, MAP_TITLES[name]) for name in ALL_MAPS],
                                     self.map_name, self.set_map)
        self.map_control.pack(fill="x", padx=14)
        Text(inspector, th, "Kartes maiņa sāk treniņu no jauna.", color="faint",
             font=FONT_SMALL).pack(anchor="w", padx=14, pady=(4, 10))
        Line(inspector, th).pack(fill="x")

        Text(inspector, th, "Mācīšanās līkne", font=FONT_TITLE).pack(anchor="w", padx=14,
                                                                     pady=(12, 0))
        self.chart = LineChart(inspector, th, height=210, x_label="spēles")
        self.chart.pack(fill="both", expand=True, padx=8, pady=(4, 4))
        Line(inspector, th).pack(fill="x")
        self.status = Text(inspector, th, "", color="faint", font=FONT_SMALL)
        self.status.pack(anchor="e", padx=14, pady=8)

    def _restyle(self):
        self.root.configure(bg=self.theme["bg"])
        self.field.configure(bg=self.theme["stage"])
        self.theme_button.configure(text="Gaišs" if self.theme.name == "dark" else "Tumšs")
        self.draw_field(force=True)

    # ------------------------------------------------------------ actions

    def toggle_theme(self):
        self.theme.toggle()

    def toggle_run(self):
        if self.trainer.finished:
            self.restart()
            return
        self.running = not self.running
        self.run_button.configure(text="Pauze" if self.running else "Turpināt")

    def set_speed(self, speed):
        self.speed = speed

    def set_map(self, map_name):
        self.map_name = map_name
        self.restart()

    def restart(self):
        """Start a new training with empty tables on the selected map."""
        tables = [QTable("smart", 0.1, 0.9), QTable("relative", 0.1, 0.9)]
        self.trainer = Trainer(tables, [self.map_name], GAMES, seed=SEED)
        self.started = time.perf_counter()
        self.running = True
        self.run_button.configure(text="Pauze")
        self.subtitle.configure(text=f"{MAP_TITLES[self.map_name]} · {GAMES} spēles · seed {SEED}")
        self.cell_items = {}
        self.draw_field(force=True)
        self.update_stats()
        if self.job is None:
            self.job = self.root.after(TICK_MS, self.tick)

    # ------------------------------------------------------------ loop

    def tick(self):
        """Do some training steps, then draw. The window calls this again and again."""
        self.job = None
        delay = TICK_MS
        if self.running and not self.trainer.finished:
            game_ended = False
            if self.speed == "slow":
                game_ended = self.trainer.step()
                delay = SLOW_DELAY_MS
            elif self.speed == "fast":
                for _ in range(FAST_STEPS):
                    game_ended |= self.trainer.step()
                    if self.trainer.finished:
                        break
            else:
                deadline = time.perf_counter() + MAX_BUDGET_S
                while time.perf_counter() < deadline and not self.trainer.finished:
                    game_ended |= self.trainer.step()
            self.draw_field()
            if game_ended or self.speed == "slow":
                self.update_stats()
            if self.trainer.finished:
                self.run_button.configure(text="Vēlreiz")
                self.update_stats()
        self.job = self.root.after(delay, self.tick)

    # ------------------------------------------------------------ drawing

    def draw_field(self, force=False):
        """Draw walls, snake and apple. Scale the cells to the canvas."""
        if not hasattr(self, "trainer"):
            return
        t, env = self.theme, self.trainer.env
        width, height = self.field.winfo_width(), self.field.winfo_height()
        if width < 40 or height < 40:
            return
        cell = max(4, min(width // env.width, height // env.height))
        x0 = (width - cell * env.width) // 2
        y0 = (height - cell * env.height) // 2
        if force:
            self.field.delete("all")
            for r, c in env.walls:
                self.field.create_rectangle(x0 + c * cell, y0 + r * cell, x0 + (c + 1) * cell,
                                            y0 + (r + 1) * cell, fill=t["line-strong"], outline="")
        self.field.delete("moving")
        gap = max(1, cell // 12)
        if env.food:
            r, c = env.food
            pad = max(2, cell // 5)
            self.field.create_oval(x0 + c * cell + pad, y0 + r * cell + pad,
                                   x0 + (c + 1) * cell - pad, y0 + (r + 1) * cell - pad,
                                   fill=t["danger"], outline="", tags="moving")
        for index, (r, c) in enumerate(env.snake):
            color = t["accent-strong"] if index == 0 else t["accent"]
            self.field.create_rectangle(x0 + c * cell + gap, y0 + r * cell + gap,
                                        x0 + (c + 1) * cell - gap, y0 + (r + 1) * cell - gap,
                                        fill=color, outline="", tags="moving")

    def update_stats(self):
        tr = self.trainer
        scores = tr.scores
        recent = scores[-AVERAGE_WINDOW:]
        self.stats.set(0, f"{tr.game} / {tr.games}")
        self.stats.set(1, f"{tr.epsilon:.2f}".replace(".", ","))
        self.stats.set(2, str(tr.best))
        self.stats2.set(0, str(scores[-1]) if scores else "–")
        self.stats2.set(1, f"{sum(recent) / len(recent):.1f}".replace(".", ",") if recent else "–")
        self.stats2.set(2, str(len(tr.tables[0].q)))
        seconds = time.perf_counter() - self.started
        self.status.configure(text=("Treniņš pabeigts" if tr.finished else "Mācās")
                              + f" · {seconds:.0f} s")
        if not scores:
            self.chart.set_series([])
            return
        step = max(1, len(scores) // 400)        # Draw at most about 400 points.
        dots = [(i + 1, scores[i]) for i in range(0, len(scores), step)]
        average, total = [], 0.0
        for i, score in enumerate(scores):
            total += score
            if i >= AVERAGE_WINDOW:
                total -= scores[i - AVERAGE_WINDOW]
            if i % step == 0 or i == len(scores) - 1:
                average.append((i + 1, total / min(i + 1, AVERAGE_WINDOW)))
        self.chart.set_series([
            {"name": "āboli spēlē", "token": "faint", "points": dots, "dots": True},
            {"name": f"slīdošais vidējais ({AVERAGE_WINDOW})", "token": "accent",
             "points": average, "width": 2},
        ])


def main():
    root = tk.Tk()
    LiveApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
