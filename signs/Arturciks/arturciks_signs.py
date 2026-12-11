"""Data preparation and a from-scratch CNN for GTSRB."""
import math
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

HERE = Path(__file__).resolve().parent
SIGNS_DIR = HERE.parent
sys.path.insert(0, str(SIGNS_DIR))

from load_data import (CLASS_NAMES, DATA_DIR, NUM_CLASSES, SEED, get_gtsrb_data,
                       split_train_val)

CACHE_DIR = DATA_DIR.parent / "arturciks_cache"
WEIGHTS_PATH = HERE / "best_model.pt"
HISTORY_PATH = HERE / "report" / "history.json"
IMAGE_SIZE = 32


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


def load_image(row, size=IMAGE_SIZE, roi=True):
    with Image.open(DATA_DIR / row["Path"]) as source:
        image = source.convert("RGB")
        if roi:
            left = max(0, int(row["Roi.X1"]))
            top = max(0, int(row["Roi.Y1"]))
            right = min(image.width, int(row["Roi.X2"]) + 1)
            bottom = min(image.height, int(row["Roi.Y2"]) + 1)
            if left < right and top < bottom:
                image = image.crop((left, top, right, bottom))
        image = image.resize((size, size), Image.Resampling.BILINEAR)
        return np.asarray(image, dtype=np.uint8)


def load_images(frame, size=IMAGE_SIZE, roi=True, cache_name=None):
    cache_path = None
    if cache_name:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_path = CACHE_DIR / (
            f"{cache_name}_{size}_{'roi' if roi else 'full'}_{len(frame)}.npy"
        )
        if cache_path.is_file():
            return np.load(cache_path, mmap_mode=None)
    rows = frame.to_dict("records")
    with ThreadPoolExecutor(max_workers=8) as pool:
        images = list(pool.map(lambda row: load_image(row, size, roi), rows))
    result = np.stack(images)
    if cache_path is not None:
        np.save(cache_path, result)
    return result


def to_tensor(images, device):
    if not images.flags.writeable:
        images = images.copy()
    return torch.from_numpy(images).to(device).permute(0, 3, 1, 2).float().div_(255.0)


def channel_stats(images):
    mean = images.mean(dim=(0, 2, 3), keepdim=True)
    std = images.std(dim=(0, 2, 3), keepdim=True).clamp_min(1e-5)
    return mean, std


class SignNet(nn.Module):
    """Three convolution blocks, initialized from scratch."""

    def __init__(self, batch_norm=True, dropout=0.25, width=32):
        super().__init__()
        channels = (width, width * 2, width * 4)
        layers = []
        input_channels = 3
        for output_channels in channels:
            layers.append(nn.Conv2d(input_channels, output_channels, 3, padding=1))
            if batch_norm:
                layers.append(nn.BatchNorm2d(output_channels))
            layers.extend((nn.ReLU(inplace=True), nn.MaxPool2d(2)))
            input_channels = output_channels
        self.features = nn.Sequential(*layers)
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(channels[-1] * (IMAGE_SIZE // 8) ** 2, 256),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout),
            nn.Linear(256, NUM_CLASSES),
        )

    def forward(self, images):
        return self.classifier(self.features(images))

    def first_layer_maps(self, images):
        output = images
        for layer in self.features:
            output = layer(output)
            if isinstance(layer, nn.ReLU):
                break
        return output


def augment(images, generator):
    batch = images.size(0)
    device = images.device

    def random_between(low, high):
        return torch.rand(batch, device=device, generator=generator) * (high - low) + low

    angle = random_between(-math.radians(10), math.radians(10))
    scale = random_between(0.9, 1.1)
    cos = torch.cos(angle) * scale
    sin = torch.sin(angle) * scale
    theta = torch.stack(
        (
            torch.stack((cos, -sin, random_between(-0.08, 0.08)), dim=1),
            torch.stack((sin, cos, random_between(-0.08, 0.08)), dim=1),
        ),
        dim=1,
    )
    grid = F.affine_grid(theta, images.shape, align_corners=False)
    transformed = F.grid_sample(
        images, grid, padding_mode="border", align_corners=False
    )
    brightness = random_between(0.8, 1.2).view(batch, 1, 1, 1)
    return (transformed * brightness).clamp(0, 1)


@torch.no_grad()
def predict(model, images, mean, std, batch_size=256):
    model.eval()
    outputs = []
    for start in range(0, len(images), batch_size):
        batch = (images[start:start + batch_size] - mean) / std
        outputs.append(model(batch).cpu())
    return torch.cat(outputs)


def make_model(config):
    return SignNet(
        batch_norm=config.get("batch_norm", True),
        dropout=config.get("dropout", 0.25),
        width=config.get("width", 32),
    )


def train_model(config, data, epochs, device, on_epoch=None, should_stop=None):
    set_seed(config.get("seed", SEED))
    model = make_model(config).to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=config.get("learning_rate", 0.001),
        weight_decay=config.get("weight_decay", 1e-4),
    )
    batch_size = config.get("batch_size", 128)
    x_train, y_train = data["x_train"], data["y_train"]
    x_val, y_val = data["x_val"], data["y_val"]
    mean, std = data["mean"], data["std"]
    generator = torch.Generator(device=device).manual_seed(config.get("seed", SEED))
    steps = math.ceil(len(x_train) / batch_size)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=max(1, epochs * steps)
    )
    history = []
    best_accuracy = -1.0
    best_weights = None

    for epoch in range(1, epochs + 1):
        model.train()
        permutation = torch.randperm(len(x_train), device=device, generator=generator)
        loss_total = 0.0
        correct = 0
        for start in range(0, len(x_train), batch_size):
            indices = permutation[start:start + batch_size]
            inputs = x_train[indices]
            if config.get("augment", False):
                inputs = augment(inputs, generator)
            inputs = (inputs - mean) / std
            logits = model(inputs)
            loss = F.cross_entropy(logits, y_train[indices])
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
            scheduler.step()
            loss_total += loss.item() * len(indices)
            correct += (logits.argmax(dim=1) == y_train[indices]).sum().item()
            if should_stop and should_stop():
                return model, history

        validation_logits = predict(model, x_val, mean, std)
        validation_loss = F.cross_entropy(validation_logits, y_val.cpu()).item()
        validation_accuracy = (
            validation_logits.argmax(dim=1) == y_val.cpu()
        ).float().mean().item()
        record = {
            "epoch": epoch,
            "train_loss": loss_total / len(x_train),
            "train_accuracy": correct / len(x_train),
            "validation_loss": validation_loss,
            "validation_accuracy": validation_accuracy,
        }
        history.append(record)
        if validation_accuracy > best_accuracy:
            best_accuracy = validation_accuracy
            best_weights = {
                name: value.detach().clone()
                for name, value in model.state_dict().items()
            }
        if on_epoch:
            on_epoch(record, model)

    if best_weights is not None:
        model.load_state_dict(best_weights)
    return model, history
