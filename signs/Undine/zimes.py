"""Ceļa zīmju projekta kopīgie PyTorch palīgfunkcijas."""
from pathlib import Path
import random
import sys

import numpy as np
import torch
from PIL import Image
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

HERE = Path(__file__).resolve().parent
SIGNS_DIR = HERE.parents[0]
sys.path.insert(0, str(SIGNS_DIR))

from load_data import (
    CLASS_NAMES,
    DATA_DIR,
    NUM_CLASSES,
    get_gtsrb_data,
    split_train_val,
)

SEED = 42
WEIGHTS_PATH = HERE / "model.pt"
HISTORY_PATH = HERE / "history.json"
REPORT_DIR = HERE / "report"


def seed_everything(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def get_device():
    if torch.cuda.is_available():
        return torch.device("cuda")
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def load_image(row, size=32, roi=False):
    image = Image.open(DATA_DIR / row["Path"]).convert("RGB")
    if roi:
        image = image.crop((int(row["Roi.X1"]), int(row["Roi.Y1"]),
                            int(row["Roi.X2"]) + 1, int(row["Roi.Y2"])+1))
    image = image.resize((size, size), Image.Resampling.BILINEAR)
    return np.asarray(image, dtype=np.uint8)


def load_images(df, size=32, roi=False):
    return np.stack([load_image(row, size, roi)
                     for row in df.to_dict("records")]).astype(np.uint8)


def channel_stats(images):
    pixels = images.astype(np.float32) / 255.0
    mean = torch.from_numpy(pixels.reshape(-1, 3).mean(axis=0).astype(np.float32))
    std = torch.from_numpy(pixels.reshape(-1, 3).std(axis=0).astype(np.float32).clip(min=1e-6))
    return mean, std


class GTSRBCNN(nn.Module):
    def __init__(self, num_classes=NUM_CLASSES, dropout=0.25, batch_norm=True):
        super().__init__()
        def conv(in_channels, out_channels):
            layers = [nn.Conv2d(in_channels, out_channels, kernel_size=3, padding=1)]
            if batch_norm:
                layers.append(nn.BatchNorm2d(out_channels))
            layers.append(nn.ReLU(inplace=True))
            return nn.Sequential(*layers)

        self.features = nn.Sequential(
            conv(3, 32), nn.MaxPool2d(2),
            conv(32, 64), nn.MaxPool2d(2),
            conv(64, 128), nn.MaxPool2d(2),
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(128 * 4 * 4, 256),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout),
            nn.Linear(256, num_classes),
        )

    def forward(self, x):
        return self.classifier(self.features(x))

    def first_layer_maps(self, x):
        first = self.features[0]
        return first(x)


def preprocess(images, mean, std, device):
    x = torch.from_numpy(images).float().permute(0, 3, 1, 2).div_(255.0)
    x = (x - mean.view(1, 3, 1, 1)) / std.view(1, 3, 1, 1)
    return x.to(device)


def train_model(config, x_train, y_train, x_val, y_val, mean, std,
                epochs, device, on_epoch=None, should_stop=None):
    seed_everything(SEED)
    model = GTSRBCNN(
        dropout=config.get("dropout", 0.25),
        batch_norm=config.get("batch_norm", True),
    ).to(device)

    batch_size = config.get("batch_size", 128)
    generator = torch.Generator().manual_seed(SEED)
    train_tensor = preprocess(x_train, mean.cpu(), std.cpu(), torch.device("cpu"))
    val_tensor = preprocess(x_val, mean.cpu(), std.cpu(), torch.device("cpu"))
    train_loader = DataLoader(
        TensorDataset(train_tensor, torch.as_tensor(y_train, dtype=torch.long)),
        batch_size=batch_size, shuffle=True, generator=generator,
    )

    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    history = []

    for epoch in range(1, epochs + 1):
        if should_stop and should_stop():
            break
        model.train()
        loss_sum = correct = 0
        for xb, yb in train_loader:
            xb, yb = xb.to(device), yb.to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(xb)
            loss = criterion(logits, yb)
            loss.backward()
            optimizer.step()
            loss_sum += loss.item() * len(yb)
            correct += (logits.argmax(1) == yb).sum().item()

        model.eval()
        with torch.no_grad():
            val_logits = model(val_tensor.to(device))
            val_loss = criterion(val_logits, torch.as_tensor(y_val, dtype=torch.long, device=device)).item()
            val_correct = (val_logits.argmax(1).cpu().numpy() == y_val).sum()

        record = {
            "epoch": epoch,
            "train_loss": loss_sum / len(x_train),
            "train_acc": correct / len(x_train),
            "val_loss": val_loss,
            "val_acc": float(val_correct / len(x_val)),
        }
        history.append(record)
        if on_epoch:
            on_epoch(record, model)

    return model, history


def predict(model, images, mean, std, device):
    model.eval()
    with torch.no_grad():
        logits = model(preprocess(images, mean, std, device))
        return logits.softmax(dim=1).cpu().numpy()

# --- Tiešraides GUI ---
import queue
import threading
import tkinter as tk


class GTSRBLiveApp:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.images = []
        self.truth = []
        self.guesses = []

        root.title("GTSRB — tiešraides treniņš")
        root.geometry("950x680")
        tk.Label(root, text="Ceļa zīmju atpazīšana", font=("Segoe UI", 18, "bold")).pack(pady=8)
        self.status = tk.StringVar(value="Ielādē datus...")
        tk.Label(root, textvariable=self.status).pack()
        self.canvas = tk.Canvas(root, bg="#f6f6f6", height=500)
        self.canvas.pack(fill="both", expand=True, padx=12, pady=10)
        root.protocol("WM_DELETE_WINDOW", self.close)

        threading.Thread(target=self.worker, args=(self.events, self.stop), daemon=True).start()
        root.after(100, self.poll)

    def worker(self, events, stop):
        try:
            device = get_device()
            all_train, _ = get_gtsrb_data()
            train_df, val_df = split_train_val(all_train, seed=SEED)
            train_df = train_df.iloc[::8].reset_index(drop=True)
            val_df = val_df.iloc[::8].reset_index(drop=True)

            x_train = load_images(train_df, 32, True)
            x_val = load_images(val_df, 32, True)
            y_train = train_df["ClassId"].to_numpy()
            y_val = val_df["ClassId"].to_numpy()
            mean, std = channel_stats(x_train)
            mean, std = mean.to(device), std.to(device)

            rng = np.random.default_rng(SEED)
            shown = np.sort(rng.choice(len(val_df), size=9, replace=False))
            thumbs = [load_images(val_df.iloc[[i]], 96, True)[0] for i in shown]
            events.put(("ready", thumbs,
                        [CLASS_NAMES[int(y_val[i])] for i in shown], str(device)))

            def on_epoch(record, model):
                probabilities = predict(model, x_val[shown], mean, std, device)
                guesses = []
                for probability, true_id in zip(probabilities, y_val[shown]):
                    guess = int(probability.argmax())
                    guesses.append((CLASS_NAMES[guess], float(probability[guess]), guess == int(true_id)))
                events.put(("epoch", record, guesses))

            train_model(
                {"batch_norm": True, "dropout": 0.25, "batch_size": 64},
                x_train, y_train, x_val, y_val, mean, std,
                epochs=8, device=device,
                on_epoch=on_epoch, should_stop=stop.is_set,
            )
            events.put(("done",))
        except Exception as error:
            events.put(("error", f"{type(error).__name__}: {error}"))

    def poll(self):
        try:
            while True:
                message = self.events.get_nowait()
                if message[0] == "ready":
                    from PIL import Image, ImageTk
                    self.images = [ImageTk.PhotoImage(Image.fromarray(item)) for item in message[1]]
                    self.truth = message[2]
                    self.status.set("Ierīce: " + message[3])
                    self.draw()
                elif message[0] == "epoch":
                    record, self.guesses = message[1], message[2]
                    self.status.set(
                        f"Epoha {record['epoch']}/8 · "
                        f"loss {record['train_loss']:.3f}/{record['val_loss']:.3f} · "
                        f"accuracy {record['train_acc']:.1%}/{record['val_acc']:.1%}"
                    )
                    self.draw()
                elif message[0] == "done":
                    self.status.set("Parauga treniņš pabeigts; testa kopa netika izmantota.")
                elif message[0] == "error":
                    self.status.set("Kļūda: " + message[1])
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def draw(self):
        self.canvas.delete("all")
        width = max(self.canvas.winfo_width(), 760)
        height = max(self.canvas.winfo_height(), 400)
        if not self.images:
            self.canvas.create_text(width / 2, height / 2, text="Ielādē 9 validācijas zīmes...")
            return

        cell_width, cell_height = width / 3, height / 3
        for index, image in enumerate(self.images):
            x = (index % 3 + 0.5) * cell_width
            y = (index // 3 + 0.5) * cell_height
            self.canvas.create_image(x, y - 20, image=image)

            color, caption = "#777777", "gaida minējumu"
            if self.guesses:
                name, confidence, correct = self.guesses[index]
                color = "#198754" if correct else "#c62828"
                caption = f"{name}: {confidence:.0%}"

            self.canvas.create_rectangle(x - 48, y - 68, x + 48, y + 28,
                                         outline=color, width=3)
            self.canvas.create_text(x, y + 42, text=caption, width=cell_width - 10)
            self.canvas.create_text(x, y + 60, text="īstā: " + self.truth[index],
                                    width=cell_width - 10)

    def close(self):
        self.stop.set()
        self.root.destroy()


def main():
    root = tk.Tk()
    GTSRBLiveApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
