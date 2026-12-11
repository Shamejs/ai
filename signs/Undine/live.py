"""Ātrs grafiskās demonstrācijas treniņš bez testa kopas izmantošanas."""
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

EPOCHS = 8


def worker(events, stop):
    try:
        import numpy as np
        import torch
        from PIL import Image, ImageTk

        from signs.Undine.mans_projekts_signs import (
            CLASS_NAMES, SEED, channel_stats, get_device, get_gtsrb_data,
            load_images, predict, split_train_val, train_model,
        )

        device = get_device()
        all_train, _ = get_gtsrb_data()
        train_df, val_df = split_train_val(all_train, seed=SEED)
        train_df = train_df.iloc[::8].reset_index(drop=True)
        val_df = val_df.iloc[::8].reset_index(drop=True)
        x_train = load_images(train_df, 32, roi=True)
        x_val = load_images(val_df, 32, roi=True)
        y_train = train_df["ClassId"].to_numpy()
        y_val = val_df["ClassId"].to_numpy()
        mean, std = channel_stats(x_train)
        mean, std = mean.to(device), std.to(device)

        rng = np.random.default_rng(SEED)
        shown = np.sort(rng.choice(len(val_df), size=9, replace=False))
        thumbs = [load_images(val_df.iloc[[i]], 96, roi=True)[0] for i in shown]
        events.put(("ready", thumbs, [CLASS_NAMES[int(y_val[i])] for i in shown], str(device)))

        def epoch_done(record, model):
            probabilities = predict(model, x_val[shown], mean, std, device)
            guesses = []
            for probability, true_id in zip(probabilities, y_val[shown]):
                guess = int(probability.argmax())
                guesses.append((CLASS_NAMES[guess], float(probability[guess]), guess == int(true_id)))
            events.put(("epoch", record, guesses))

        train_model(
            {"batch_norm": True, "dropout": 0.25, "batch_size": 64},
            x_train, y_train, x_val, y_val, mean, std,
            EPOCHS, device, on_epoch=epoch_done, should_stop=stop.is_set,
        )
        events.put(("done",))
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
        self.history = []
        root.title("GTSRB CNN — tiešraides treniņš")
        root.geometry("950x680")
        tk.Label(root, text="Ceļa zīmju atpazīšana", font=("Segoe UI", 18, "bold")).pack(pady=8)
        self.status = tk.StringVar(value="Ielādē datus...")
        tk.Label(root, textvariable=self.status).pack()
        self.canvas = tk.Canvas(root, bg="#f6f6f6", height=500)
        self.canvas.pack(fill="both", expand=True, padx=12, pady=10)
        root.protocol("WM_DELETE_WINDOW", self.close)
        threading.Thread(target=worker, args=(self.events, self.stop), daemon=True).start()
        root.after(100, self.poll)

    def poll(self):
        try:
            while True:
                message = self.events.get_nowait()
                kind = message[0]
                if kind == "ready":
                    from PIL import Image, ImageTk
                    self.images = [ImageTk.PhotoImage(Image.fromarray(image)) for image in message[1]]
                    self.truth = message[2]
                    self.status.set("Ierīce: " + message[3])
                    self.draw()
                elif kind == "epoch":
                    record, self.guesses = message[1], message[2]
                    self.history.append(record)
                    self.status.set(
                        f"Epoha {record['epoch']}/{EPOCHS} · loss {record['train_loss']:.3f}/{record['val_loss']:.3f} · "
                        f"accuracy {record['train_acc']:.1%}/{record['val_acc']:.1%}"
                    )
                    self.draw()
                elif kind == "done":
                    self.status.set("Parauga treniņš pabeigts; testa kopa netika izmantota.")
                elif kind == "error":
                    self.status.set("Kļūda: " + message[1])
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def draw(self):
        self.canvas.delete("all")
        width, height = max(self.canvas.winfo_width(), 760), max(self.canvas.winfo_height(), 400)
        if not self.images:
            self.canvas.create_text(width/2, height/2, text="Ielādē 9 validācijas zīmes...")
            return
        cw, ch = width/3, height/3
        for i, image in enumerate(self.images):
            x, y = (i%3+0.5)*cw, (i//3+0.5)*ch
            self.canvas.create_image(x, y-20, image=image)
            color, caption = "#777777", "gaida minējumu"
            if self.guesses:
                name, confidence, correct = self.guesses[i]
                color = "#198754" if correct else "#c62828"
                caption = f"{name}: {confidence:.0%}"
            self.canvas.create_rectangle(x-48, y-68, x+48, y+28, outline=color, width=3)
            self.canvas.create_text(x, y+42, text=caption, width=cw-10)
            self.canvas.create_text(x, y+60, text="īstā: " + self.truth[i], width=cw-10)

    def close(self):
        self.stop.set()
        self.root.destroy()


def main():
    root = tk.Tk()
    LiveApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
