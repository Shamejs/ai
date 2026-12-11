import random
import tkinter as tk
from tkinter import ttk


def next_generation(live_cells):
    live_cells = set(live_cells)
    neighbor_counts = {}

    for row, column in live_cells:
        for row_offset in (-1, 0, 1):
            for column_offset in (-1, 0, 1):
                if row_offset or column_offset:
                    neighbor = (row + row_offset, column + column_offset)
                    neighbor_counts[neighbor] = neighbor_counts.get(neighbor, 0) + 1

    return {
        cell
        for cell, neighbors in neighbor_counts.items()
        if neighbors == 3 or (neighbors == 2 and cell in live_cells)
    }


class GameOfLife:
    def __init__(self, rows=30, columns=50, delay=180):
        self.rows = rows
        self.columns = columns
        self.delay = delay
        self.live_cells = set()
        self.generation = 0
        self.running = False
        self.after_id = None

        self.root = tk.Tk()
        self.root.title("DZIVIBA")
        self.root.configure(bg="#eef1f4")
        self.root.resizable(False, False)

        self._create_widgets()
        self.draw()

    def _create_widgets(self):
        main = tk.Frame(self.root, bg="#eef1f4")
        main.pack(padx=18, pady=16)

        title = tk.Label(
            main,
            text="DZIVIBA",
            font=("Arial", 22, "bold"),
            fg="#263238",
            bg="#eef1f4",
        )
        title.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        self.canvas = tk.Canvas(
            main,
            width=600,
            height=420,
            bg="#0f1a23",
            highlightthickness=0,
        )
        self.canvas.grid(row=1, column=0, rowspan=5, padx=(0, 18))
        self.canvas.bind("<Button-1>", self.toggle_cell)
        self.canvas.bind("<B1-Motion>", self.toggle_cell)

        side = tk.Frame(main, bg="#eef1f4")
        side.grid(row=1, column=1, sticky="n")

        stats = tk.Frame(side, bg="white", padx=12, pady=12)
        stats.pack(fill="x")
        tk.Label(
            stats,
            text="TAVAS IEDARBĪBA",
            font=("Arial", 8, "bold"),
            fg="#6bc2a6",
            bg="white",
        ).pack(anchor="w")

        self.generation_label = tk.Label(
            stats,
            text="PAĒDĪJAS: 0",
            font=("Arial", 9, "bold"),
            fg="#263238",
            bg="white",
        )
        self.generation_label.pack(anchor="w", pady=(8, 4))

        self.population_label = tk.Label(
            stats,
            text=f"POPULĀCIJA: {len(self.live_cells)}",
            font=("Arial", 9, "bold"),
            fg="#263238",
            bg="white",
        )
        self.population_label.pack(anchor="w")

        controls = tk.Frame(side, bg="#eef1f4")
        controls.pack(fill="x", pady=12)

        self.start_button = ttk.Button(controls, text="Sākt", command=self.toggle_running)
        self.start_button.pack(fill="x", pady=3)
        ttk.Button(controls, text="Solis", command=self.step).pack(fill="x", pady=3)
        ttk.Button(controls, text="Jauns", command=self.randomize).pack(fill="x", pady=3)
        ttk.Button(controls, text="Notīrīt", command=self.clear).pack(fill="x", pady=3)

        tk.Label(
            side,
            text="Ātrums",
            font=("Arial", 9),
            fg="#263238",
            bg="#eef1f4",
        ).pack(anchor="w", pady=(8, 2))

        self.speed = tk.Scale(
            side,
            from_=50,
            to=500,
            orient="horizontal",
            length=175,
            command=self.change_speed,
            bg="#eef1f4",
            highlightthickness=0,
        )
        self.speed.set(self.delay)
        self.speed.pack(anchor="w", pady=(0, 8))

    def change_speed(self, value):
        self.delay = int(value)

    def toggle_running(self):
        self.running = not self.running
        self.start_button.configure(text="Pauze" if self.running else "Sākt")
        if self.running:
            self.animate()

    def animate(self):
        if not self.running:
            return
        self.step()
        self.after_id = self.root.after(self.delay, self.animate)

    def step(self):
        self.live_cells = next_generation(self.live_cells)
        self.generation += 1
        self.draw()

    def randomize(self):
        self.clear(stop=False)
        for row in range(self.rows):
            for column in range(self.columns):
                if random.random() < 0.25:
                    self.live_cells.add((row, column))
        self.draw()

    def clear(self, stop=True):
        if stop:
            self.running = False
            self.start_button.configure(text="Sākt")
        self.live_cells.clear()
        self.generation = 0
        self.draw()

    def toggle_cell(self, event):
        cell_width = self.canvas.winfo_width() / self.columns
        cell_height = self.canvas.winfo_height() / self.rows
        column = int(event.x // cell_width)
        row = int(event.y // cell_height)
        cell = (row, column)
        if cell in self.live_cells:
            self.live_cells.remove(cell)
        else:
            self.live_cells.add(cell)
        self.draw()

    def draw(self):
        self.canvas.delete("all")
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        if width <= 1:
            width = 600
        if height <= 1:
            height = 420

        cell_width = width / self.columns
        cell_height = height / self.rows

        for row in range(self.rows):
            y1 = row * cell_height
            y2 = y1 + cell_height
            for column in range(self.columns):
                x1 = column * cell_width
                x2 = x1 + cell_width
                if (row, column) in self.live_cells:
                    color = "#35d2c2"
                else:
                    color = "#101f29"
                self.canvas.create_rectangle(
                    x1,
                    y1,
                    x2,
                    y2,
                    fill=color,
                    outline="#1b3040",
                    width=1,
                )

        self.generation_label.configure(text=f"PAĒDĪJAS: {self.generation}")
        self.population_label.configure(text=f"POPULĀCIJA: {len(self.live_cells)}")

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    GameOfLife().run()
