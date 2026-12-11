"""Pilnais treniņš: izpilda 3 uzlabojumus un saglabā labāko modeli."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import torch

from signs.Undine.mans_projekts_signs import (
    HISTORY_PATH, REPORT_DIR, SEED, WEIGHTS_PATH, channel_stats,
    get_device, get_gtsrb_data, load_images, split_train_val, train_model,
)

EXPERIMENTS = [
    ("E1", "Bāzes CNN", {"batch_norm": False, "dropout": 0.0, "batch_size": 128}),
    ("E2", "+ BatchNorm", {"batch_norm": True, "dropout": 0.0, "batch_size": 128}),
    ("E3", "+ Dropout", {"batch_norm": True, "dropout": 0.35, "batch_size": 128}),
]


def save_curves(history):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    epochs = [row["epoch"] for row in history]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    axes[0].plot(epochs, [row["train_loss"] for row in history], label="treniņš")
    axes[0].plot(epochs, [row["val_loss"] for row in history], label="validācija")
    axes[0].set_title("Loss")
    axes[1].plot(epochs, [row["train_acc"] for row in history], label="treniņš")
    axes[1].plot(epochs, [row["val_acc"] for row in history], label="validācija")
    axes[1].set_title("Accuracy")
    for axis in axes:
        axis.set_xlabel("epoha")
        axis.grid(alpha=0.25)
        axis.legend()
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "training_curves.png", dpi=140, bbox_inches="tight")
    plt.close(fig)


def main():
    device = get_device()
    train_full, _ = get_gtsrb_data()
    train_df, val_df = split_train_val(train_full, seed=SEED)
    print(f"Ierīce: {device}; treniņš: {len(train_df)}, validācija: {len(val_df)}")

    x_train = load_images(train_df, 32, roi=False)
    x_val = load_images(val_df, 32, roi=False)
    y_train = train_df["ClassId"].to_numpy()
    y_val = val_df["ClassId"].to_numpy()
    mean, std = channel_stats(x_train)
    mean, std = mean.to(device), std.to(device)

    results = []
    best_config = None
    best_val_acc = -1
    best_history = None

    for experiment_id, title, config in EXPERIMENTS:
        print(f"{experiment_id}: {title}")
        model, history = train_model(
            config, x_train, y_train, x_val, y_val, mean, std,
            epochs=5, device=device,
        )
        accuracy = max(row["val_acc"] for row in history)
        results.append({"id": experiment_id, "title": title, "val_acc": accuracy,
                        "history": history, "config": config})
        print(f"Labākā validācijas accuracy: {accuracy:.2%}")
        if accuracy > best_val_acc:
            best_val_acc = accuracy
            best_config = config

    print("Trenē gala modeli ...")
    model, final_history = train_model(
        best_config, x_train, y_train, x_val, y_val, mean, std,
        epochs=18, device=device, on_epoch=lambda row, _: print(
            f"{row['epoch']:02d}: val acc {row['val_acc']:.2%}, val loss {row['val_loss']:.4f}"
        ),
    )
    best_epoch = max(final_history, key=lambda row: row["val_acc"])
    torch.save({
        "state_dict": model.state_dict(),
        "config": best_config,
        "mean": mean.cpu(),
        "std": std.cpu(),
        "best_epoch": best_epoch["epoch"],
        "val_acc": best_epoch["val_acc"],
    }, WEIGHTS_PATH)
    save_curves(final_history)
    HISTORY_PATH.write_text(json.dumps({
        "seed": SEED,
        "device": str(device),
        "experiments": results,
        "final": {"config": best_config, "history": final_history,
                  "best_epoch": best_epoch["epoch"], "val_acc": best_epoch["val_acc"]},
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saglabāti: {WEIGHTS_PATH}")


if __name__ == "__main__":
    main()
