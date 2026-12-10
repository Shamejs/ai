"""Graphic environment: a window that shows how the network learns.

    python "signs/Zane Goldmane/live.py"

The window opens at once and updates itself during the training. It shows the loss
curve, the validation accuracy curve, the epoch number, and 12 validation signs with
the guess of the model and its confidence (green frame: correct, red frame: wrong).
This is a quick sample: each 8th training image and some epochs.
It does not use the test set, and its numbers do not go into the experiment table.
"""
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from ui_kit import (FONT_SMALL, FONT_TITLE, Button, Line, LineChart, Panel, StatRow,  # noqa: E402
                    Text, Theme)

EPOCHS = 6
STEP = 8                    # Use each 8th image: train_df.iloc[::8].
GRID_ROWS, GRID_COLS = 3, 4
THUMB = 92
CONFIG = {"batch_norm": True, "dropout": 0.4, "roi": True, "batch_size": 64}
POLL_MS = 40


def worker(events, stop):
    """Load the data and train the model. Send progress events to the window."""
    try:
        events.put(("status", "Ielādē bibliotēkas ..."))
        import numpy as np
        import torch
        from signs import (CLASS_NAMES, SEED, channel_stats, get_device, get_gtsrb_data,
                                load_image, load_images, predict_logits, split_train_val,
                                to_tensor, train_model)
        device = get_device()
        events.put(("status", "Ielādē attēlus (katrs 8. attēls) ..."))
        train_all, _ = get_gtsrb_data()                      # The test set is not used.
        train_df, val_df = split_train_val(train_all)
        train_df = train_df.iloc[::STEP].reset_index(drop=True)
        val_df = val_df.iloc[::STEP].reset_index(drop=True)
        roi = CONFIG["roi"]
        x_train = to_tensor(load_images(train_df, 32, roi, "live_train"), device)
        x_val = to_tensor(load_images(val_df, 32, roi, "live_val"), device)
        mean, std = channel_stats(x_train)
        data = {"x_train": x_train, "x_val": x_val, "mean": mean, "std": std,
                "y_train": torch.tensor(train_df["ClassId"].values, device=device),
                "y_val": torch.tensor(val_df["ClassId"].values, device=device)}
        rng = np.random.default_rng(SEED)
        shown = sorted(int(i) for i in rng.choice(len(val_df), GRID_ROWS * GRID_COLS,
                                                  replace=False))
        rows = val_df.iloc[shown].to_dict("records")
        events.put(("ready", {
            "thumbs": [load_image(row, THUMB) for row in rows],
            "truth": [CLASS_NAMES[row["ClassId"]] for row in rows],
            "info": f"{len(train_df)} treniņa un {len(val_df)} validācijas attēli · {device}"}))
        labels = [row["ClassId"] for row in rows]

        def on_batch(epoch, step, steps, loss):
            events.put(("batch", epoch - 1 + step / steps, loss))

        def on_epoch(record, model):
            probs = torch.softmax(predict_logits(model, x_val[shown], mean, std), dim=1)
            confidence, guess = probs.max(dim=1)
            events.put(("epoch", record, [
                (CLASS_NAMES[int(g)], float(c), int(g) == label)
                for g, c, label in zip(guess, confidence, labels)]))

        train_model(CONFIG, data, EPOCHS, device, on_epoch=on_epoch, on_batch=on_batch,
                    should_stop=stop.is_set)
        events.put(("done", None))
    except Exception as error:                       # Show the problem in the window.
        events.put(("error", f"{type(error).__name__}: {error}"))


class LiveApp:
    def __init__(self, root):
        self.root = root
        self.theme = Theme("dark")
        self.photos, self.guesses, self.truth = [], [], []
        self.thread = None
        self.stop = threading.Event()
        self.events = queue.Queue()
        root.title("Ceļa zīmes: treniņš tiešraidē")
        root.geometry("1080x660")
        root.minsize(760, 560)
        self._build()
        self.theme.bind(self._restyle)
        self.start()
        self.root.after(POLL_MS, self.poll)
        root.protocol("WM_DELETE_WINDOW", self.close)

    # ------------------------------------------------------------ layout

    def _build(self):
        th = self.theme
        top = Panel(self.root, th, "bg")
        top.pack(fill="x")
        Text(top, th, "Ceļa zīmes: treniņš tiešraidē", bg="bg", font=FONT_TITLE).pack(
            side="left", padx=(16, 8), pady=12)
        self.subtitle = Text(top, th, "", color="muted", bg="bg")
        self.subtitle.pack(side="left")
        self.run_button = Button(top, th, "Apturēt", self.toggle_run, "primary")
        self.run_button.pack(side="right", padx=(6, 16))
        self.theme_button = Button(top, th, "Gaišs", self.theme.toggle, "ghost")
        self.theme_button.pack(side="right", padx=6)
        Line(self.root, th).pack(fill="x")

        body = Panel(self.root, th, "stage")
        body.pack(fill="both", expand=True)
        inspector = Panel(body, th, "panel", width=340)
        inspector.pack(side="right", fill="y")
        inspector.pack_propagate(False)
        Line(body, th, vertical=True).pack(side="right", fill="y")
        self.grid = tk.Canvas(body, bd=0, highlightthickness=0)
        self.grid.pack(side="left", fill="both", expand=True, padx=16, pady=16)
        self.grid.bind("<Configure>", lambda e: self.draw_grid())

        self.stats = StatRow(inspector, th, ("Epoha", "Loss", "Val. accuracy"))
        self.stats.pack(fill="x")
        Line(inspector, th).pack(fill="x")
        Text(inspector, th, "Loss", font=FONT_TITLE).pack(anchor="w", padx=14, pady=(10, 0))
        self.loss_chart = LineChart(inspector, th, height=190, x_label="epohas")
        self.loss_chart.pack(fill="both", expand=True, padx=8, pady=(2, 2))
        Line(inspector, th).pack(fill="x")
        Text(inspector, th, "Accuracy", font=FONT_TITLE).pack(anchor="w", padx=14, pady=(10, 0))
        self.acc_chart = LineChart(inspector, th, height=190, x_label="epohas")
        self.acc_chart.pack(fill="both", expand=True, padx=8, pady=(2, 2))
        Line(inspector, th).pack(fill="x")
        Text(inspector, th, "Zaļš rāmītis: pareizi. Sarkans: kļūda. Testa kopa šeit netiek lietota.",
             color="faint", font=FONT_SMALL, wraplength=310, justify="left").pack(
            anchor="w", padx=14, pady=(8, 2))
        self.status = Text(inspector, th, "", color="faint", font=FONT_SMALL)
        self.status.pack(anchor="e", padx=14, pady=(0, 8))

    def _restyle(self):
        self.root.configure(bg=self.theme["bg"])
        self.grid.configure(bg=self.theme["stage"])
        self.theme_button.configure(text="Gaišs" if self.theme.name == "dark" else "Tumšs")
        self.draw_grid()

    # ------------------------------------------------------------ actions

    def start(self):
        """Start a new training in a background thread."""
        self.stop = threading.Event()
        self.events = queue.Queue()
        self.batches, self.history, self.guesses = [], [], []
        self.finished = False
        self.started = time.perf_counter()
        self.stats.set(0, f"0 / {EPOCHS}")
        self.stats.set(1, "–")
        self.stats.set(2, "–")
        self.run_button.configure(text="Apturēt")
        self.update_charts()
        self.draw_grid()
        self.thread = threading.Thread(target=worker, args=(self.events, self.stop), daemon=True)
        self.thread.start()

    def toggle_run(self):
        if self.finished:
            self.start()
        else:
            self.stop.set()
            self.finish("Apturēts")

    def finish(self, text):
        self.finished = True
        self.run_button.configure(text="Vēlreiz")
        self.status.configure(text=f"{text} · {time.perf_counter() - self.started:.0f} s")

    def close(self):
        self.stop.set()
        self.root.destroy()

    # ------------------------------------------------------------ events

    def poll(self):
        """Read the events of the training thread and update the window."""
        new_batches = False
        try:
            while True:
                kind, *payload = self.events.get_nowait()
                if kind == "status":
                    self.status.configure(text=payload[0])
                elif kind == "ready":
                    try:
                        self.show_images(payload[0])
                    except Exception as error:
                        self.stop.set()
                        message = f"Attēlu kļūda: {type(error).__name__}: {error}"
                        print(message, file=sys.stderr, flush=True)
                        self.finish("Attēlu kļūda")
                        self.status.configure(text=message)
                elif kind == "batch" and not self.finished:
                    self.batches.append((payload[0], payload[1]))
                    new_batches = True
                elif kind == "epoch" and not self.finished:
                    record, self.guesses = payload
                    self.history.append(record)
                    self.stats.set(0, f"{record['epoch']} / {EPOCHS}")
                    self.stats.set(1, f"{record['train_loss']:.3f}".replace(".", ","))
                    self.stats.set(2, f"{record['val_acc'] * 100:.1f} %".replace(".", ","))
                    self.draw_grid()
                elif kind == "done" and not self.finished:
                    self.finish("Treniņš pabeigts")
                elif kind == "error":
                    self.finish("Kļūda")
                    self.status.configure(text=payload[0])
                    print(payload[0], file=sys.stderr, flush=True)
        except queue.Empty:
            pass
        if new_batches or self.history:
            if not self.finished:
                self.status.configure(text=f"Mācās · {time.perf_counter() - self.started:.0f} s")
            self.update_charts()
        self.root.after(POLL_MS, self.poll)

    def show_images(self, data):
        from PIL import Image, ImageTk
        self.photos = [ImageTk.PhotoImage(Image.fromarray(array)) for array in data["thumbs"]]
        self.truth = data["truth"]
        self.subtitle.configure(text=data["info"])
        self.draw_grid()

    # ------------------------------------------------------------ drawing

    def update_charts(self):
        if getattr(self, "_drawn", None) == (len(self.batches), len(self.history)):
            return
        self._drawn = (len(self.batches), len(self.history))
        smooth, value = [], None
        for x, loss in self.batches:               # Exponential average of the batch loss.
            value = loss if value is None else 0.9 * value + 0.1 * loss
            smooth.append((x, value))
        step = max(1, len(smooth) // 300)
        val_loss = [(r["epoch"], r["val_loss"]) for r in self.history]
        self.loss_chart.set_series([
            {"name": "treniņš", "token": "series-1", "points": smooth[::step]},
            {"name": "validācija", "token": "series-2", "points": val_loss},
        ])
        self.acc_chart.set_series([
            {"name": "treniņš", "token": "series-1",
             "points": [(r["epoch"], r["train_acc"]) for r in self.history]},
            {"name": "validācija", "token": "series-2",
             "points": [(r["epoch"], r["val_acc"]) for r in self.history]},
        ], y_range=(0, 1))

    def draw_grid(self):
        """Draw the validation signs with a frame and the guess of the model."""
        t = self.theme
        canvas = self.grid
        canvas.delete("all")
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if width < 80 or height < 80:
            return
        if not self.photos:
            canvas.create_text(width / 2, height / 2, text="Ielādē attēlus ...", fill=t["muted"],
                               font=FONT_TITLE)
            return
        cell_w, cell_h = width / GRID_COLS, height / GRID_ROWS
        for index, photo in enumerate(self.photos):
            cx = (index % GRID_COLS + 0.5) * cell_w
            cy = (index // GRID_COLS) * cell_h + cell_h / 2 - 22
            canvas.create_image(cx, cy, image=photo)
            half = THUMB / 2 + 4
            color, caption = t["line-strong"], "–"
            if self.guesses:
                name, confidence, ok = self.guesses[index]
                color = t["ok"] if ok else t["danger"]
                caption = f"{name[:24]}: {confidence * 100:.0f} %"
            canvas.create_rectangle(cx - half, cy - half, cx + half, cy + half, outline=color,
                                    width=3)
            canvas.create_text(cx, cy + half + 12, text=caption, fill=t["text"], font=FONT_SMALL)
            canvas.create_text(cx, cy + half + 27, text=f"īstā: {self.truth[index][:26]}",
                               fill=t["faint"], font=FONT_SMALL)


def main():
    root = tk.Tk()
    LiveApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
