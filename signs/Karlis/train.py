"""Run validation-selected experiments and train the final GTSRB CNN.

Run from the repository root with: python signs/Karlis/train.py
The test set is intentionally not read in this script.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import torch

from karlis_signs import (
    HISTORY_PATH, REPORT_DIR, SEED, WEIGHTS_PATH, channel_stats, get_device,
    get_gtsrb_data, load_images, split_train_val, train_model,
)

EXPERIMENT_EPOCHS = 5
FINAL_EPOCHS = 18
EXPERIMENTS = [
    {
        "id": "E1", "title": "Bāzes CNN",
        "note": "3 Conv2D slāņi, pilns attēls 32×32",
        "config": {},
    },
    {
        "id": "E2", "title": "+ BatchNorm",
        "note": "normalizācija pēc katra konvolūcijas slāņa",
        "config": {"batch_norm": True},
    },
    {
        "id": "E3", "title": "+ Dropout",
        "note": "Dropout 0,35 pilnībā savienotajā slānī",
        "config": {"batch_norm": True, "dropout": 0.35},
    },
    {
        "id": "E4", "title": "+ Roi izgriešana",
        "note": "izmanto zīmes reģionu, nevis visu fonu",
        "config": {"batch_norm": True, "dropout": 0.35, "roi": True},
    },
]


class ImageCache:
    def __init__(self, train_df, val_df):
        self.train_df = train_df
        self.val_df = val_df
        self.cache = {}

    def get(self, config, device):
        size = config.get("size", 32)
        roi = bool(config.get("roi", False))
        key = (size, roi)
        if key not in self.cache:
            print(f"Attēlu ielāde: {size}x{size}, {'Roi' if roi else 'pilns attēls'} ...",
                  flush=True)
            x_train = load_images(self.train_df, size, roi)
            x_val = load_images(self.val_df, size, roi)
            mean, std = channel_stats(x_train)
            self.cache[key] = (x_train, x_val, mean.to(device), std.to(device))
        x_train, x_val, mean, std = self.cache[key]
        return (
            x_train, self.train_df["ClassId"].to_numpy(),
            x_val, self.val_df["ClassId"].to_numpy(), mean, std,
        )


def main():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    device = get_device()
    all_train, _ = get_gtsrb_data()
    train_df, val_df = split_train_val(all_train, seed=SEED)
    print(f"Ierīce: {device}; treniņam {len(train_df)}, validācijai {len(val_df)} attēli.")
    cache = ImageCache(train_df, val_df)
    results = []
    best_config = None
    best_accuracy = -1.0

    for experiment in EXPERIMENTS:
        config = {**experiment["config"], "batch_size": 128}
        x_train, y_train, x_val, y_val, mean, std = cache.get(config, device)
        print(f"{experiment['id']}: {experiment['title']} ({EXPERIMENT_EPOCHS} epohas)")
        _, history = train_model(
            config, x_train, y_train, x_val, y_val, mean, std,
            EXPERIMENT_EPOCHS, device,
        )
        accuracy = max(row["val_acc"] for row in history)
        results.append({
            "id": experiment["id"],
            "title": experiment["title"],
            "note": experiment["note"],
            "config": config,
            "val_acc": accuracy,
            "train_acc": max(row["train_acc"] for row in history),
            "history": history,
        })
        print(f"  labākā validācijas accuracy: {accuracy:.4%}")
        if accuracy > best_accuracy:
            best_accuracy = accuracy
            best_config = config

    x_train, y_train, x_val, y_val, mean, std = cache.get(best_config, device)
    final_history = []

    def report_epoch(record, _):
        final_history.append(record)
        print(
            f"Epohā {record['epoch']:02d}/{FINAL_EPOCHS}: "
            f"loss {record['train_loss']:.4f}/{record['val_loss']:.4f}; "
            f"accuracy {record['train_acc']:.2%}/{record['val_acc']:.2%}",
            flush=True,
        )
        _save_curves(final_history)

    model, final_history = train_model(
        best_config, x_train, y_train, x_val, y_val, mean, std,
        FINAL_EPOCHS, device, on_epoch=report_epoch,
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
    HISTORY_PATH.write_text(json.dumps({
        "seed": SEED,
        "device": str(device),
        "split": {"train": len(train_df), "validation": len(val_df)},
        "experiment_epochs": EXPERIMENT_EPOCHS,
        "experiments": results,
        "final": {
            "config": best_config,
            "epochs": FINAL_EPOCHS,
            "history": final_history,
            "best_epoch": best_epoch["epoch"],
            "val_acc": best_epoch["val_acc"],
        },
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saglabāti svari: {WEIGHTS_PATH}")
    print(f"Labākā validācijas accuracy: {best_epoch['val_acc']:.4%}")


def _save_curves(history):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    epochs = [item["epoch"] for item in history]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for axis, key, title in (
        (axes[0], "loss", "Loss"),
        (axes[1], "acc", "Accuracy"),
    ):
        axis.plot(epochs, [item[f"train_{key}"] for item in history],
                  marker="o", label="treniņš")
        axis.plot(epochs, [item[f"val_{key}"] for item in history],
                  marker="o", label="validācija")
        axis.set(title=title, xlabel="epoha")
        axis.legend()
        axis.grid(alpha=0.25)
    if len(history) > 2:
        best_loss = min(item["val_loss"] for item in history)
        start = next(
            item["epoch"] for item in history if item["val_loss"] <= best_loss * 1.2
        )
        for axis in axes:
            axis.axvline(start, color="#b44343", linestyle="--")
        axes[0].annotate(
            f"iespējamā pārmācīšanās no {start}. epohas",
            xy=(start, history[start - 1]["val_loss"]),
            xytext=(8, 12), textcoords="offset points", fontsize=8,
        )
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "training_curves.png", dpi=140, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
