"""Shared code for the road sign task: image loading, the CNN, and the training loop.

live.py, train.py and evaluate.py import this module.
Libraries: torch, numpy, pandas, pillow.
"""
import math
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from load_data import (CLASS_NAMES, DATA_DIR, NUM_CLASSES, SEED, get_gtsrb_data,  # noqa: E402,F401
                       split_train_val)

CACHE_DIR = DATA_DIR.parent / "zane_cache"      # Inside signs/data/, which Git ignores.
WEIGHTS_PATH = HERE / "best_model.pt"           # Git ignores *.pt files.
REPORT_DIR = HERE / "report"
HISTORY_PATH = REPORT_DIR / "history.json"


def set_seed(seed=SEED):
    """Make the run repeatable: Python, NumPy and PyTorch use the same seed."""
    import random
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def get_device():
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


# ---------------------------------------------------------------- images

def load_image(row, size=32, roi=False):
    """Read one image, crop the sign frame if roi is set, and resize it to size x size."""
    with Image.open(DATA_DIR / row["Path"]) as image:
        image = image.convert("RGB")
        if roi:
            image = image.crop((row["Roi.X1"], row["Roi.Y1"], row["Roi.X2"] + 1, row["Roi.Y2"] + 1))
        return np.asarray(image.resize((size, size), Image.BILINEAR), dtype=np.uint8)


def load_images(df, size=32, roi=False, cache_name=None):
    """Return a uint8 array (N, size, size, 3) for all rows of df.

    With cache_name the function saves the array to disk, and the next run reads the file.
    """
    path = None
    if cache_name:
        path = CACHE_DIR / f"{cache_name}_{size}_{'roi' if roi else 'full'}_{len(df)}.npy"
        if path.exists():
            return np.load(path)
    rows = df.to_dict("records")
    with ThreadPoolExecutor(max_workers=8) as pool:
        images = list(pool.map(lambda row: load_image(row, size, roi), rows))
    array = np.stack(images)
    if path:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        np.save(path, array)
    return array


def to_tensor(array, device):
    """Change (N, H, W, 3) uint8 to a float tensor (N, 3, H, W) with values 0 to 1."""
    if not array.flags.writeable:
        array = array.copy()
    return torch.from_numpy(array).to(device).permute(0, 3, 1, 2).float().div_(255.0)


def channel_stats(x):
    """Mean and standard deviation of each color channel of the training images."""
    return x.mean(dim=(0, 2, 3), keepdim=True), x.std(dim=(0, 2, 3), keepdim=True)


def augment(x, generator):
    """Random small rotation, zoom, shift, and brightness change for a batch.

    There is no mirror flip: a flipped "turn right" sign becomes a "turn left" sign.
    """
    n, device = x.size(0), x.device

    def rand(low, high):
        return torch.rand(n, device=device, generator=generator) * (high - low) + low

    angle = rand(-math.radians(12), math.radians(12))
    scale = rand(0.88, 1.12)
    cos, sin = torch.cos(angle) * scale, torch.sin(angle) * scale
    theta = torch.stack([torch.stack([cos, -sin, rand(-0.1, 0.1)], dim=1),
                         torch.stack([sin, cos, rand(-0.1, 0.1)], dim=1)], dim=1)
    grid = F.affine_grid(theta, list(x.shape), align_corners=False)
    x = F.grid_sample(x, grid, padding_mode="border", align_corners=False)
    gain = rand(0.7, 1.3).view(n, 1, 1, 1)
    shift = rand(-0.3, 0.3).view(n, 1, 1, 1)
    return x * gain + shift


# ---------------------------------------------------------------- model

class SignNet(nn.Module):
    """Small CNN built from zero: conv blocks with max pooling, then two linear layers.

    conv_per_block=1 gives the baseline with 3 Conv2D layers.
    """

    def __init__(self, batch_norm=False, dropout=0.0, widths=(32, 64, 128), conv_per_block=1,
                 image_size=32):
        super().__init__()
        layers, channels = [], 3
        for width in widths:
            for _ in range(conv_per_block):
                layers.append(nn.Conv2d(channels, width, 3, padding=1))
                if batch_norm:
                    layers.append(nn.BatchNorm2d(width))
                layers.append(nn.ReLU(inplace=True))
                channels = width
            layers.append(nn.MaxPool2d(2))
            if dropout:
                layers.append(nn.Dropout2d(dropout / 2))
        self.features = nn.Sequential(*layers)
        side = image_size // (2 ** len(widths))
        self.classifier = nn.Sequential(
            nn.Flatten(), nn.Linear(channels * side * side, 256), nn.ReLU(inplace=True),
            nn.Dropout(dropout) if dropout else nn.Identity(), nn.Linear(256, NUM_CLASSES))

    def forward(self, x):
        return self.classifier(self.features(x))

    def first_layer_maps(self, x):
        """Output of the first Conv2D layer after BatchNorm (if present) and ReLU."""
        for layer in self.features:
            x = layer(x)
            if isinstance(layer, nn.ReLU):
                break
        return x


def build_model(config):
    return SignNet(batch_norm=config.get("batch_norm", False), dropout=config.get("dropout", 0.0),
                   conv_per_block=config.get("conv_per_block", 1),
                   image_size=config.get("size", 32))


@torch.no_grad()
def predict_logits(model, x, mean, std, batch=1024):
    """Run the model on all images. Return the logits on the CPU."""
    model.eval()
    out = [model((x[i:i + batch] - mean) / std).cpu() for i in range(0, x.size(0), batch)]
    return torch.cat(out)


def class_weights(labels, device):
    """Weight of a class is larger when the class has fewer images. The mean weight is 1."""
    counts = torch.bincount(labels, minlength=NUM_CLASSES).float()
    weights = counts.sum() / (NUM_CLASSES * counts.clamp(min=1))
    return (weights / weights.mean()).to(device)


def train_model(config, data, epochs, device, on_epoch=None, on_batch=None, should_stop=None,
                seed=SEED):
    """Train one model. Return (model with the best validation weights, history).

    data holds x_train, y_train, x_val, y_val (tensors on the device), mean and std.
    history is a list with one dictionary for each epoch.
    The function keeps the weights of the epoch with the best validation accuracy.
    """
    set_seed(seed)
    model = build_model(config).to(device)
    generator = torch.Generator(device=device).manual_seed(seed)
    optimizer = torch.optim.Adam(model.parameters(), lr=config.get("lr", 1e-3),
                                 weight_decay=config.get("weight_decay", 0.0))
    batch_size = config.get("batch_size", 128)
    x_train, y_train = data["x_train"], data["y_train"]
    mean, std = data["mean"], data["std"]
    steps = math.ceil(x_train.size(0) / batch_size)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs * steps)
    weights = class_weights(y_train, device) if config.get("class_weights") else None
    history, best_acc, best_state = [], -1.0, None
    for epoch in range(1, epochs + 1):
        started = time.perf_counter()
        model.train()
        order = torch.randperm(x_train.size(0), device=device, generator=generator)
        loss_sum, correct = 0.0, 0
        for step in range(steps):
            index = order[step * batch_size:(step + 1) * batch_size]
            x = (x_train[index] - mean) / std
            if config.get("augment"):
                x = augment(x, generator)
            logits = model(x)
            loss = F.cross_entropy(logits, y_train[index], weight=weights)
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
            scheduler.step()
            loss_sum += loss.item() * index.numel()
            correct += (logits.argmax(1) == y_train[index]).sum().item()
            if on_batch:
                on_batch(epoch, step + 1, steps, loss.item())
            if should_stop and should_stop():
                return model, history
        val_logits = predict_logits(model, data["x_val"], mean, std)
        val_labels = data["y_val"].cpu()
        record = {
            "epoch": epoch,
            "train_loss": loss_sum / x_train.size(0),
            "train_acc": correct / x_train.size(0),
            "val_loss": F.cross_entropy(val_logits, val_labels).item(),
            "val_acc": (val_logits.argmax(1) == val_labels).float().mean().item(),
            "seconds": round(time.perf_counter() - started, 2),
        }
        history.append(record)
        if record["val_acc"] > best_acc:
            best_acc = record["val_acc"]
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        if on_epoch:
            on_epoch(record, model)
    if best_state is not None:
        model.load_state_dict(best_state)
    return model, history
