"""A quick, live preview of training without touching the test split."""
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from arturciks_signs import (CLASS_NAMES, SEED, get_device, get_gtsrb_data, load_image,
                   predict, set_seed, split_train_val, to_tensor, train_model)
from train import build_data

EPOCHS = 5
THUMBNAIL = 112
SAMPLE_CONFIG = {
    "roi": True,
    "batch_norm": True,
    "dropout": 0.25,
    "augment": True,
    "batch_size": 64,
    "seed": SEED,
}


def training_worker(events, stop_event):
    try:
        set_seed(SEED)
        device = get_device()
        train_all, _test_frame = get_gtsrb_data()
        train_frame, validation_frame = split_train_val(train_all, seed=SEED)
        train_frame = train_frame.iloc[::8].reset_index(drop=True)
        validation_frame = validation_frame.iloc[::8].reset_index(drop=True)
        data = build_data(train_frame, validation_frame, SAMPLE_CONFIG, device)
        sample_count = min(9, len(validation_frame))
        shown = list(range(sample_count))
        thumbs = [
            load_image(validation_frame.iloc[index], THUMBNAIL, roi=False)
            for index in shown
        ]
        truths = [
            CLASS_NAMES[int(validation_frame.iloc[index]["ClassId"])]
            for index in shown
        ]
        events.put(("ready", {
            "images": thumbs,
            "truths": truths,
            "details": (
                f"{len(train_frame)} treniņa / {len(validation_frame)} validācijas "
                f"attēli · {device}"
            ),
        }))

        def on_epoch(record, model):
            logits = predict(
                model,
                data["x_val"][shown],
                data["mean"],
                data["std"],
            )
            probabilities = logits.softmax(dim=1)
            confidences, predictions = probabilities.max(dim=1)
            guesses = [
                (
                    CLASS_NAMES[int(prediction)],
                    float(confidence),
                    int(prediction) == truth,
                )
                for prediction, confidence, truth in zip(
                    predictions, confidences, data["y_val"][shown].cpu()
                )
            ]
            events.put(("epoch", record, guesses))

        train_model(
            SAMPLE_CONFIG,
            data,
            EPOCHS,
            device,
            on_epoch=on_epoch,
            should_stop=stop_event.is_set,
        )
        events.put(("done",))
    except Exception as error:
        events.put(("error", f"{type(error).__name__}: {error}"))


class LiveApp:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.stop_event = threading.Event()
        self.photos = []
        self.truths = []
        self.guesses = []
        self.history = []
        self.started = time.perf_counter()
        self.finished = False

        root.title("Arturciks — ceļa zīmju CNN treniņš")
        root.geometry("1100x760")
        root.minsize(850, 620)
        root.configure(bg="#111318")
        self.canvas = tk.Canvas(
            root, bg="#111318", highlightthickness=0, bd=0
        )
        self.canvas.pack(fill="both", expand=True, padx=12, pady=12)
        self.canvas.bind("<Configure>", lambda _event: self.draw())
        root.protocol("WM_DELETE_WINDOW", self.close)

        self.worker = threading.Thread(
            target=training_worker,
            args=(self.events, self.stop_event),
            daemon=True,
        )
        self.worker.start()
        root.after(100, self.poll)

    def close(self):
        self.stop_event.set()
        self.root.destroy()

    def poll(self):
        changed = False
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "ready":
                    from PIL import Image, ImageTk
                    payload = event[1]
                    self.photos = [
                        ImageTk.PhotoImage(Image.fromarray(image))
                        for image in payload["images"]
                    ]
                    self.truths = payload["truths"]
                    self.details = payload["details"]
                    changed = True
                elif event[0] == "epoch":
                    self.history.append(event[1])
                    self.guesses = event[2]
                    changed = True
                elif event[0] == "done":
                    self.finished = True
                    changed = True
                elif event[0] == "error":
                    self.finished = True
                    self.error = event[1]
                    changed = True
        except queue.Empty:
            pass
        if changed:
            self.draw()
        self.root.after(100, self.poll)

    def draw_chart(self, x0, y0, width, height, values, color, maximum=1.0):
        self.canvas.create_rectangle(
            x0, y0, x0 + width, y0 + height, outline="#444953"
        )
        if len(values) < 2:
            return
        points = []
        for index, value in enumerate(values):
            x = x0 + index * width / max(1, len(values) - 1)
            y = y0 + height - min(1.0, value / maximum) * height
            points.extend((x, y))
        self.canvas.create_line(*points, fill=color, width=2, smooth=True)

    def draw(self):
        canvas = self.canvas
        canvas.delete("all")
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width < 100:
            return
        canvas.create_text(
            18, 18, anchor="nw", text="Arturciks — ceļa zīmju atpazīšana",
            fill="#f3f4f6", font=("Segoe UI", 19, "bold"),
        )
        details = getattr(self, "details", "Ielādē GTSRB datus un sagatavo treniņu ...")
        canvas.create_text(
            20, 52, anchor="nw", text=details, fill="#aab1bd",
            font=("Segoe UI", 10),
        )
        side_width = max(300, int(width * 0.37))
        chart_x = width - side_width + 20
        chart_width = side_width - 44
        loss_values = [row["train_loss"] for row in self.history]
        accuracy_values = [row["validation_accuracy"] for row in self.history]
        canvas.create_text(
            chart_x, 92, anchor="nw",
            text=f"Epohas: {len(self.history)} / {EPOCHS}    "
                 + (self.error if hasattr(self, "error") else ""),
            fill="#f3f4f6", font=("Segoe UI", 11, "bold"),
        )
        canvas.create_text(chart_x, 126, anchor="nw", text="Treniņa loss",
                           fill="#aab1bd", font=("Segoe UI", 10))
        self.draw_chart(chart_x, 148, chart_width, 110, loss_values, "#f29e4c",
                        max(loss_values, default=1.0))
        canvas.create_text(chart_x, 278, anchor="nw", text="Validācijas accuracy",
                           fill="#aab1bd", font=("Segoe UI", 10))
        self.draw_chart(chart_x, 300, chart_width, 110, accuracy_values, "#46c2a8")
        if self.history:
            current = self.history[-1]
            canvas.create_text(
                chart_x, 428, anchor="nw",
                text=f"Loss {current['train_loss']:.3f} · "
                     f"validācija {current['validation_accuracy'] * 100:.1f}%",
                fill="#f3f4f6", font=("Segoe UI", 11),
            )
        canvas.create_text(
            chart_x, 478, anchor="nw",
            text="Testa kopa tiešraides treniņā netiek izmantota.",
            fill="#aab1bd", font=("Segoe UI", 9),
        )

        cell_width = (width - side_width - 30) / 3
        cell_height = max(150, (height - 110) / 3)
        for index, photo in enumerate(self.photos):
            row, column = divmod(index, 3)
            x = 14 + column * cell_width
            y = 82 + row * cell_height
            canvas.create_image(x + cell_width / 2, y + 58, image=photo)
            correct = self.guesses[index][2] if index < len(self.guesses) else None
            color = "#37c98b" if correct is True else (
                "#ef5b5b" if correct is False else "#515865"
            )
            canvas.create_rectangle(
                x + cell_width / 2 - 60, y - 2,
                x + cell_width / 2 + 60, y + 118,
                outline=color, width=3,
            )
            truth = self.truths[index] if index < len(self.truths) else ""
            guess = "gaida minējumu"
            if index < len(self.guesses):
                name, confidence, _ok = self.guesses[index]
                guess = f"{name}: {confidence * 100:.0f}%"
            canvas.create_text(
                x + cell_width / 2, y + 130, text=f"Īstā: {truth}",
                fill="#f3f4f6", font=("Segoe UI", 9),
            )
            canvas.create_text(
                x + cell_width / 2, y + 148, text=guess,
                fill=color, font=("Segoe UI", 9),
            )
        if self.finished and not hasattr(self, "error"):
            canvas.create_text(
                chart_x, 530, anchor="nw", text="Ātrais treniņš pabeigts.",
                fill="#37c98b", font=("Segoe UI", 11, "bold"),
            )


def main():
    root = tk.Tk()
    LiveApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
