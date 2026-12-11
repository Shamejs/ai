"""Live Tkinter training demo. Opens without command-line arguments."""
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

EPOCHS = 8
STEP = 12
POLL_MS = 100


def train(events, stop):
    try:
        import numpy as np
        import torch

        from ance_signs import (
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
        root.geometry("980x680")
        root.minsize(760, 560)
        self.status = tk.StringVar(value="Ielādē datus...")
        tk.Label(root, text="GTSRB ceļa zīmju CNN", font=("Segoe UI", 18, "bold")).pack(pady=8)
        self.subtitle = tk.Label(root, text="", font=("Segoe UI", 9))
        self.subtitle.pack()
        self.canvas = tk.Canvas(root, bg="#f5f5f5", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=12, pady=10)
        self.canvas.bind("<Configure>", lambda _: self.draw())
        self.status_label = tk.Label(root, textvariable=self.status, anchor="w")
        self.status_label.pack(fill="x", padx=14, pady=8)
        self.chart = tk.Canvas(root, height=150, bg="white", highlightthickness=1)
        self.chart.pack(fill="x", padx=12, pady=(0, 10))
        self.history = []
        self.thread = threading.Thread(target=train, args=(self.events, self.stop), daemon=True)
        self.thread.start()
        root.after(POLL_MS, self.poll)
        root.protocol("WM_DELETE_WINDOW", self.close)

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
                    self.subtitle.configure(text=data["info"])
                    self.draw()
                elif kind == "epoch":
                    record, self.guesses = payload
                    self.history.append(record)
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
        width = max(self.canvas.winfo_width(), 760)
        height = max(self.canvas.winfo_height(), 400)
        if not self.images:
            self.canvas.create_text(width / 2, height / 2, text="Ielādē 9 validācijas zīmes...")
            return
        cell_w, cell_h = width / 3, height / 3
        for index, image in enumerate(self.images):
            x = (index % 3 + 0.5) * cell_w
            y = (index // 3 + 0.5) * cell_h - 12
            self.canvas.create_image(x, y, image=image)
            color, guess = "#808080", "gaida minējumu"
            if self.guesses:
                name, confidence, correct = self.guesses[index]
                color = "#198754" if correct else "#c62828"
                guess = f"{name}: {confidence:.0%}"
            self.canvas.create_rectangle(x - 50, y - 50, x + 50, y + 50, outline=color, width=3)
            self.canvas.create_text(x, y + 65, text=guess, width=cell_w - 12)
            self.canvas.create_text(x, y + 82, text="īstā: " + self.truth[index], width=cell_w - 12)

    def draw_chart(self):
        self.chart.delete("all")
        width = max(self.chart.winfo_width(), 700)
        height = 150
        if not self.history:
            return
        series = (
            ("train loss", [row["train_loss"] for row in self.history], "#2767b1"),
            ("val loss", [row["val_loss"] for row in self.history], "#d55e00"),
            ("train acc", [row["train_acc"] for row in self.history], "#2a9d55"),
            ("val acc", [row["val_acc"] for row in self.history], "#8d58a8"),
        )
        for series_index, (name, values, color) in enumerate(series):
            self.chart.create_text(12 + series_index * 145, 12, text=name, fill=color, anchor="w")
            low, high = min(values), max(values)
            points = []
            for index, value in enumerate(values):
                x = 35 + (width - 65) * index / max(len(values) - 1, 1)
                normalized = (value - low) / max(high - low, 1e-5)
                y = 35 + (height - 55) * (1 - normalized)
                points.extend((x, y))
            if len(points) >= 4:
                self.chart.create_line(*points, fill=color, width=2)

    def close(self):
        self.stop.set()
        self.root.destroy()


def main():
    root = tk.Tk()
    LiveApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
