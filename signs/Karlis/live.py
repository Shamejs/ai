"""Live Tkinter training demo. Opens without command-line arguments."""
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

EPOCHS = 8
STEP = 12
POLL_MS = 100

COLORS = {
    "background": "#edf2f7",
    "card": "#ffffff",
    "primary": "#1d4ed8",
    "primary_dark": "#1e3a8a",
    "text": "#172033",
    "muted": "#64748b",
    "success": "#198754",
    "error": "#c62828",
    "train": "#2563eb",
    "val": "#a855f7",
    "train_loss": "#f97316",
    "val_loss": "#14b8a6",
}


def train(events, stop):
    try:
        import numpy as np
        import torch

        from karlis_signs import (
            CLASS_NAMES, SEED, channel_stats, get_device, get_gtsrb_data,
            load_images, predict, split_train_val, train_model,
        )

        device = get_device()
        all_train, _ = get_gtsrb_data()
        train_df, val_df = split_train_val(all_train, seed=SEED)
        train_df = train_df.iloc[::STEP].reset_index(drop=True)
        val_df = val_df.iloc[::STEP].reset_index(drop=True)
        config = {"batch_norm": True, "dropout": 0.25, "roi": True, "batch_size": 64}
        train_images = load_images(train_df, 32, True)
        val_images = load_images(val_df, 32, True)
        mean, std = channel_stats(train_images)
        mean, std = mean.to(device), std.to(device)
        train_labels = train_df["ClassId"].to_numpy()
        val_labels = val_df["ClassId"].to_numpy()
        rng = np.random.default_rng(SEED)
        shown = np.sort(rng.choice(len(val_df), size=9, replace=False))
        thumbs = [load_images(val_df.iloc[[index]], 88, True)[0] for index in shown]
        events.put(("ready", {
            "thumbs": thumbs,
            "truth": [CLASS_NAMES[int(val_labels[index])] for index in shown],
            "info": f"{len(train_df)} treniņa, {len(val_df)} validācijas attēli · {device}",
        }))

        def epoch_done(record, model):
            logits = predict(model, val_images[shown], mean, std, device)
            probabilities = torch.softmax(torch.from_numpy(logits), dim=1).numpy()
            guesses = []
            for row, label in zip(probabilities, val_labels[shown]):
                guess = int(row.argmax())
                guesses.append((CLASS_NAMES[guess], float(row[guess]), guess == int(label)))
            events.put(("epoch", record, guesses))

        train_model(
            config, train_images, train_labels, val_images, val_labels,
            mean, std, EPOCHS, device, on_epoch=epoch_done, should_stop=stop.is_set,
        )
        events.put(("done", None))
    except Exception as error:
        events.put(("error", f"{type(error).__name__}: {error}"))


class LiveApp:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.images = []
        self.truth = []
        self.guesses = []
        root.title("Ceļa zīmes — modeļa apmācība tiešraidē")
        root.geometry("1120x780")
        root.minsize(900, 680)
        root.configure(bg=COLORS["background"])

        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("Horizontal.TProgressbar",
                        troughcolor="#dbe5f1",
                        background=COLORS["primary"],
                        thickness=10)

        header = tk.Frame(root, bg=COLORS["primary_dark"], height=92)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(
            header,
            text="Ceļa zīmju atpazīšana",
            bg=COLORS["primary_dark"],
            fg="white",
            font=("Segoe UI", 22, "bold"),
        ).pack(anchor="w", padx=24, pady=(12, 0))
        self.status = tk.StringVar(value="Ielādē datus...")
        tk.Label(
            header,
            textvariable=self.status,
            bg=COLORS["primary_dark"],
            fg="#dbeafe",
            font=("Segoe UI", 10),
        ).pack(anchor="w", padx=24)

        content = tk.Frame(root, bg=COLORS["background"])
        content.pack(fill="both", expand=True, padx=18, pady=14)
        content.grid_columnconfigure(0, weight=3)
        content.grid_columnconfigure(1, weight=2)
        content.grid_rowconfigure(0, weight=1)

        left = tk.Frame(content, bg=COLORS["background"])
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        right = tk.Frame(content, bg=COLORS["background"])
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        self.subtitle = tk.StringVar(value="")
        subtitle_label = tk.Label(
            left,
            textvariable=self.subtitle,
            bg=COLORS["background"],
            fg=COLORS["muted"],
            font=("Segoe UI", 9),
        )
        subtitle_label.pack(anchor="w", pady=(0, 6))

        self.canvas = tk.Canvas(
            left,
            bg=COLORS["background"],
            highlightthickness=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _: self.draw())

        metrics = tk.Frame(right, bg=COLORS["background"])
        metrics.pack(fill="x")
        self.epoch_value = tk.StringVar(value="—")
        self.loss_value = tk.StringVar(value="—")
        self.accuracy_value = tk.StringVar(value="—")
        self.make_metric(metrics, "EPOHA", self.epoch_value, 0)
        self.make_metric(metrics, "VALIDĀCIJAS LOSS", self.loss_value, 1)
        self.make_metric(metrics, "VALIDĀCIJAS ACC", self.accuracy_value, 2)

        chart_card = tk.Frame(right, bg=COLORS["card"], highlightthickness=1,
                              highlightbackground="#dce4ef")
        chart_card.pack(fill="both", expand=True, pady=(12, 10))
        tk.Label(
            chart_card,
            text="Apmācības līknes",
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", padx=12, pady=(10, 0))
        self.chart = tk.Canvas(
            chart_card,
            bg=COLORS["card"],
            highlightthickness=0,
        )
        self.chart.pack(fill="both", expand=True, padx=8, pady=8)

        self.progress = ttk.Progressbar(
            right,
            style="Horizontal.TProgressbar",
            maximum=EPOCHS,
            value=0,
        )
        self.progress.pack(fill="x", pady=(0, 10))

        self.history = []
        self.thread = threading.Thread(target=train, args=(self.events, self.stop), daemon=True)
        self.thread.start()
        root.after(POLL_MS, self.poll)
        root.protocol("WM_DELETE_WINDOW", self.close)

    def make_metric(self, parent, title, variable, column):
        parent.grid_columnconfigure(column, weight=1)
        card = tk.Frame(
            parent,
            bg=COLORS["card"],
            highlightthickness=1,
            highlightbackground="#dce4ef",
        )
        card.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 6, 0))
        tk.Label(
            card,
            text=title,
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=("Segoe UI", 8, "bold"),
        ).pack(pady=(8, 0))
        tk.Label(
            card,
            textvariable=variable,
            bg=COLORS["card"],
            fg=COLORS["primary_dark"],
            font=("Segoe UI", 16, "bold"),
        ).pack(pady=(0, 8))

    def poll(self):
        try:
            while True:
                kind, *payload = self.events.get_nowait()
                if kind == "ready":
                    data = payload[0]
                    from PIL import Image, ImageTk
                    self.images = [
                        ImageTk.PhotoImage(Image.fromarray(image)) for image in data["thumbs"]
                    ]
                    self.truth = data["truth"]
                    self.subtitle.set(data["info"])
                    self.draw()
                elif kind == "epoch":
                    record, self.guesses = payload
                    self.history.append(record)
                    self.epoch_value.set(f"{record['epoch']}/{EPOCHS}")
                    self.loss_value.set(f"{record['val_loss']:.3f}")
                    self.accuracy_value.set(f"{record['val_acc']:.1%}")
                    self.progress.configure(value=record["epoch"])
                    self.status.set(
                        f"Epoha {record['epoch']}/{EPOCHS} · "
                        f"loss {record['train_loss']:.3f}/{record['val_loss']:.3f} · "
                        f"validācijas accuracy {record['val_acc']:.1%}"
                    )
                    self.draw_chart()
                    self.draw()
                elif kind == "done":
                    self.status.set("Parauga apmācība pabeigta; testa kopa netika izmantota.")
                elif kind == "error":
                    self.status.set("Kļūda: " + payload[0])
        except queue.Empty:
            pass
        self.root.after(POLL_MS, self.poll)

    def draw(self):
        self.canvas.delete("all")
        width = max(self.canvas.winfo_width(), 620)
        height = max(self.canvas.winfo_height(), 430)
        if not self.images:
            self.canvas.create_text(
                width / 2,
                height / 2,
                text="Ielādē 9 validācijas zīmes...",
                fill=COLORS["muted"],
                font=("Segoe UI", 12),
            )
            return
        gap = 10
        cell_w = (width - 2 * gap) / 3
        cell_h = (height - 2 * gap) / 3
        for index, image in enumerate(self.images):
            column = index % 3
            row = index // 3
            left = column * (cell_w + gap)
            top = row * (cell_h + gap)
            x = left + cell_w / 2
            y = top + min(cell_h * 0.44, 78)
            self.canvas.create_rectangle(
                left,
                top,
                left + cell_w,
                top + cell_h,
                fill=COLORS["card"],
                outline="#dce4ef",
                width=1,
            )
            self.canvas.create_image(x, y, image=image)
            color, guess = COLORS["muted"], "Gaida minējumu"
            result_text = "Vērtē"
            if self.guesses:
                name, confidence, correct = self.guesses[index]
                color = COLORS["success"] if correct else COLORS["error"]
                guess = f"{name}: {confidence:.0%}"
                result_text = "Pareizi" if correct else "Kļūda"
            self.canvas.create_rectangle(
                x - 46,
                y - 46,
                x + 46,
                y + 46,
                outline=color,
                width=4,
            )
            self.canvas.create_text(
                x,
                top + cell_h - 46,
                text=guess,
                fill=COLORS["text"],
                font=("Segoe UI", 8, "bold"),
                width=int(cell_w - 16),
            )
            self.canvas.create_text(
                x,
                top + cell_h - 27,
                text="Īstā: " + self.truth[index],
                fill=COLORS["muted"],
                font=("Segoe UI", 8),
                width=int(cell_w - 16),
            )
            if self.guesses:
                tag_width = 48
                self.canvas.create_rectangle(
                    left + 8,
                    top + 8,
                    left + 8 + tag_width,
                    top + 27,
                    fill=color,
                    outline=color,
                )
                self.canvas.create_text(
                    left + 8 + tag_width / 2,
                    top + 17,
                    text=result_text,
                    fill="white",
                    font=("Segoe UI", 8, "bold"),
                )

    def draw_chart(self):
        self.chart.delete("all")
        width = max(self.chart.winfo_width(), 360)
        height = max(self.chart.winfo_height(), 220)
        if not self.history:
            return
        panel_height = (height - 20) / 2
        panels = (
            (
                "Loss",
                (
                    ("Treniņš", [row["train_loss"] for row in self.history],
                     COLORS["train_loss"]),
                    ("Validācija", [row["val_loss"] for row in self.history],
                     COLORS["val_loss"]),
                ),
                0,
            ),
            (
                "Accuracy",
                (
                    ("Treniņš", [row["train_acc"] for row in self.history],
                     COLORS["train"]),
                    ("Validācija", [row["val_acc"] for row in self.history],
                     COLORS["val"]),
                ),
                panel_height + 10,
            ),
        )
        for panel_title, series, top in panels:
            left, right = 34, width - 12
            bottom = top + panel_height - 24
            plot_top = top + 30
            self.chart.create_text(
                left,
                top + 12,
                text=panel_title,
                fill=COLORS["text"],
                font=("Segoe UI", 9, "bold"),
                anchor="w",
            )
            for series_index, (name, values, color) in enumerate(series):
                legend_x = left + 75 + series_index * 100
                self.chart.create_line(
                    legend_x,
                    top + 12,
                    legend_x + 18,
                    top + 12,
                    fill=color,
                    width=3,
                )
                self.chart.create_text(
                    legend_x + 23,
                    top + 12,
                    text=name,
                    fill=COLORS["muted"],
                    font=("Segoe UI", 8),
                    anchor="w",
                )
            all_values = [value for _, values, _ in series for value in values]
            low = min(all_values)
            high = max(all_values)
            if high - low < 1e-5:
                low -= 0.5
                high += 0.5
            for index in range(len(self.history) + 1):
                x = left + (right - left) * index / max(EPOCHS, 1)
                self.chart.create_line(
                    x,
                    plot_top,
                    x,
                    bottom,
                    fill="#edf1f5",
                    width=1,
                )
            self.chart.create_line(left, bottom, right, bottom, fill="#cbd5e1")
            for _, values, color in series:
                points = []
                for index, value in enumerate(values):
                    x = left + (right - left) * (index + 1) / max(EPOCHS, 1)
                    normalized = (value - low) / (high - low)
                    y = bottom - normalized * (bottom - plot_top)
                    points.extend((x, y))
                if len(points) >= 4:
                    self.chart.create_line(
                        *points,
                        fill=color,
                        width=3,
                        smooth=True,
                    )

    def close(self):
        self.stop.set()
        self.root.destroy()


def main():
    root = tk.Tk()
    LiveApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
