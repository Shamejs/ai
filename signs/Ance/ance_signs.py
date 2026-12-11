"""Shared GTSRB model, preprocessing, and reproducible training helpers."""
import math
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch import nn
from torch.nn import functional as F

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from load_data import CLASS_NAMES, DATA_DIR, NUM_CLASSES, SEED, get_gtsrb_data, split_train_val

__all__ = [
    "CLASS_NAMES", "DATA_DIR", "NUM_CLASSES", "SEED", "get_gtsrb_data",
    "split_train_val", "REPORT_DIR", "WEIGHTS_PATH", "HISTORY_PATH", "set_seed",
    "get_device", "load_image", "load_images", "channel_stats", "SignNet",
    "build_model", "predict", "train_model",
]

REPORT_DIR = HERE / "report"
WEIGHTS_PATH = HERE / "best_model.pt"
HISTORY_PATH = REPORT_DIR / "history.json"


def set_seed(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def get_device():
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def load_image(row, size=32, roi=False):
    """Load an RGB image and optionally crop its annotated sign region."""
    with Image.open(DATA_DIR / row["Path"]) as image:
        image = image.convert("RGB")
        if roi:
            image = image.crop((
                int(row["Roi.X1"]), int(row["Roi.Y1"]),
                int(row["Roi.X2"]) + 1, int(row["Roi.Y2"]) + 1,
            ))
        return np.asarray(image.resize((size, size), Image.Resampling.BILINEAR), dtype=np.uint8)


def load_images(frame, size=32, roi=False):
    rows = frame.to_dict("records")
    with ThreadPoolExecutor(max_workers=8) as pool:
        images = list(pool.map(lambda row: load_image(row, size, roi), rows))
    return np.stack(images)


def channel_stats(images):
    values = torch.from_numpy(images.copy()).float().div_(255.0)
    mean = values.mean(dim=(0, 1, 2)).view(1, 3, 1, 1)
    std = values.std(dim=(0, 1, 2)).clamp_min(1e-6).view(1, 3, 1, 1)
    return mean, std


class SignNet(nn.Module):
    """CNN initialized from scratch; configurable for the controlled experiments."""

    def __init__(self, batch_norm=False, dropout=0.0, image_size=32):
        super().__init__()
        layers = []
        channels = 3
        for width in (32, 64, 128):
            layers.append(nn.Conv2d(channels, width, kernel_size=3, padding=1))
            if batch_norm:
                layers.append(nn.BatchNorm2d(width))
            layers.append(nn.ReLU(inplace=True))
            layers.append(nn.MaxPool2d(2))
            if dropout:
                layers.append(nn.Dropout2d(dropout / 2))
            channels = width
        self.features = nn.Sequential(*layers)
        side = image_size // 8
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(channels * side * side, 256),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout) if dropout else nn.Identity(),
            nn.Linear(256, NUM_CLASSES),
        )

    def forward(self, image):
        return self.classifier(self.features(image))

    def first_layer_maps(self, image):
        for layer in self.features:
            image = layer(image)
            if isinstance(layer, nn.ReLU):
                break
        return image


def build_model(config):
    return SignNet(
        batch_norm=config.get("batch_norm", False),
        dropout=config.get("dropout", 0.0),
        image_size=config.get("size", 32),
    )


def _augment(batch, generator):
    """Small geometric and brightness changes; deliberately never mirror signs."""
    count = batch.shape[0]
    device = batch.device

    def uniform(low, high):
        return torch.rand(count, device=device, generator=generator) * (high - low) + low

    angle = uniform(-math.radians(10), math.radians(10))
    scale = uniform(0.9, 1.1)
    cosine, sine = torch.cos(angle) * scale, torch.sin(angle) * scale
    theta = torch.stack((
        torch.stack((cosine, -sine, uniform(-0.08, 0.08)), dim=1),
        torch.stack((sine, cosine, uniform(-0.08, 0.08)), dim=1),
    ), dim=1)
    grid = F.affine_grid(theta, batch.shape, align_corners=False)
    batch = F.grid_sample(batch, grid, padding_mode="border", align_corners=False)
    gain = uniform(0.8, 1.2).view(count, 1, 1, 1)
    offset = uniform(-0.15, 0.15).view(count, 1, 1, 1)
    return (batch * gain + offset).clamp(0, 1)


def _batch(images, indices, device, mean, std):
    array = np.ascontiguousarray(images[indices])
    tensor = torch.from_numpy(array).to(device=device, dtype=torch.float32)
    tensor = tensor.permute(0, 3, 1, 2).div_(255.0)
    return (tensor - mean) / std


@torch.no_grad()
def predict(model, images, mean, std, device, batch_size=256):
    model.eval()
    outputs = []
    for start in range(0, len(images), batch_size):
        indexes = np.arange(start, min(start + batch_size, len(images)))
        outputs.append(model(_batch(images, indexes, device, mean, std)).cpu())
    return torch.cat(outputs).numpy()


def train_model(config, train_images, train_labels, val_images, val_labels, mean, std,
                epochs, device, on_epoch=None, on_batch=None, should_stop=None):
    set_seed()
    model = build_model(config).to(device)
    optimizer = torch.optim.Adam(
        model.parameters(), lr=config.get("learning_rate", 0.001), weight_decay=1e-4
    )
    batch_size = config.get("batch_size", 128)
    steps = math.ceil(len(train_images) / batch_size)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs * steps)
    generator = torch.Generator(device=device).manual_seed(SEED)
    labels = torch.tensor(np.asarray(train_labels).copy(), dtype=torch.long, device=device)
    val_targets = torch.tensor(np.asarray(val_labels).copy(), dtype=torch.long)
    history = []
    best_accuracy = -1.0
    best_state = None

    for epoch in range(1, epochs + 1):
        model.train()
        order = torch.randperm(len(train_images), generator=generator).cpu().numpy()
        total_loss = 0.0
        correct = 0
        for step, start in enumerate(range(0, len(order), batch_size), start=1):
            indexes = order[start:start + batch_size]
            inputs = _batch(train_images, indexes, device, mean, std)
            if config.get("augment"):
                inputs = _augment(inputs, generator)
            targets = labels[indexes]
            logits = model(inputs)
            loss = F.cross_entropy(logits, targets)
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
            scheduler.step()
            total_loss += loss.item() * len(indexes)
            correct += int((logits.argmax(dim=1) == targets).sum().item())
            if on_batch:
                on_batch(epoch, step, steps, loss.item())
            if should_stop and should_stop():
                return model, history

        logits = torch.from_numpy(predict(model, val_images, mean, std, device))
        val_loss = F.cross_entropy(logits, val_targets).item()
        record = {
            "epoch": epoch,
            "train_loss": total_loss / len(train_images),
            "train_acc": correct / len(train_images),
            "val_loss": val_loss,
            "val_acc": float((logits.argmax(dim=1) == val_targets).float().mean()),
        }
        history.append(record)
        if record["val_acc"] > best_accuracy:
            best_accuracy = record["val_acc"]
            best_state = {key: value.detach().cpu().clone()
                          for key, value in model.state_dict().items()}
        if on_epoch:
            on_epoch(record, model)

    if best_state is not None:
        model.load_state_dict(best_state)
    return model, history
