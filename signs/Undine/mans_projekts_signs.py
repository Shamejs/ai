"""Undines GTSRB projekta kopīgie PyTorch palīgfunkcijas."""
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

from load_data import CLASS_NAMES, DATA_DIR, NUM_CLASSES, get_gtsrb_data, split_train_val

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
                            int(row["Roi.X2"]) + 1, int(row["Roi.Y2"]) + 1))
    image = image.resize((size, size), Image.Resampling.BILINEAR)
    return np.asarray(image, dtype=np.uint8)


def load_images(df, size=32, roi=False):
    return np.stack([load_image(row, size, roi) for row in df.to_dict("records")]).astype(np.uint8)


def channel_stats(images):
    pixels = images.astype(np.float32) / 255.0
    mean = torch.from_numpy(pixels.reshape(-1, 3).mean(axis=0).astype(np.float32))
    std = torch.from_numpy(pixels.reshape(-1, 3).std(axis=0).astype(np.float32).clip(min=1e-6))
    return mean, std


class GTSRBCNN(nn.Module):
    def __init__(self, num_classes=NUM_CLASSES, dropout=0.25, batch_norm=True):
        super().__init__()

        def conv(in_channels, out_channels):
            layers = [nn.Conv2d(in_channels, out_channels, 3, padding=1)]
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
            nn.Flatten(), nn.Linear(128 * 4 * 4, 256),
            nn.ReLU(inplace=True), nn.Dropout(dropout), nn.Linear(256, num_classes),
        )

    def forward(self, x):
        return self.classifier(self.features(x))

    def first_layer_maps(self, x):
        return self.features[0](x)


def preprocess(images, mean, std, device):
    x = torch.from_numpy(images).float().permute(0, 3, 1, 2).div_(255.0)
    x = (x - mean.view(1, 3, 1, 1)) / std.view(1, 3, 1, 1)
    return x.to(device)


def train_model(config, x_train, y_train, x_val, y_val, mean, std,
                epochs, device, on_epoch=None, should_stop=None):
    seed_everything(SEED)
    model = GTSRBCNN(dropout=config.get("dropout", 0.25),
                     batch_norm=config.get("batch_norm", True)).to(device)
    train_tensor = preprocess(x_train, mean.cpu(), std.cpu(), torch.device("cpu"))
    val_tensor = preprocess(x_val, mean.cpu(), std.cpu(), torch.device("cpu"))
    loader = DataLoader(
        TensorDataset(train_tensor, torch.as_tensor(y_train, dtype=torch.long)),
        batch_size=config.get("batch_size", 128), shuffle=True,
        generator=torch.Generator().manual_seed(SEED),
    )
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    history = []

    for epoch in range(1, epochs + 1):
        if should_stop and should_stop():
            break
        model.train()
        loss_sum = correct = 0
        for xb, yb in loader:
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
            val_y = torch.as_tensor(y_val, dtype=torch.long, device=device)
            val_loss = criterion(val_logits, val_y).item()
            val_correct = (val_logits.argmax(1) == val_y).sum().item()
        record = {
            "epoch": epoch,
            "train_loss": loss_sum / len(x_train),
            "train_acc": correct / len(x_train),
            "val_loss": val_loss,
            "val_acc": val_correct / len(x_val),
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
