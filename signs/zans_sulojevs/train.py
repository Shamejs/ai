"""Full training: the baseline, the experiments, and the final model.

    python signs/zans_sulojevs/train.py

The program uses all training data. It selects the model and the epoch on the
validation set only. It saves the weights to best_model.pt (Git ignores this file),
the curves to report/history.json, and it draws report/fig3_trenina_liknes.png
again at the end of each epoch of the final model.
Run evaluate.py after it for the test result and the report.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import torch  # noqa: E402

from charts import plot_curves  # noqa: E402
from zans_signs import (HISTORY_PATH, REPORT_DIR, SEED, WEIGHTS_PATH, channel_stats,  # noqa: E402
                        get_device, get_gtsrb_data, load_images, split_train_val, to_tensor,
                        train_model)

EXPERIMENT_EPOCHS = 12
FINAL_EPOCHS = 30

# Each step adds one change to the best configuration so far.
# The change stays only if the validation accuracy becomes better.
STEPS = [
    {"id": "E1", "title": "Bāzes modelis", "note": "3 Conv2D slāņi, viss attēls 32×32", "change": {}},
    {"id": "E2", "title": "+ BatchNorm", "note": "BatchNorm2d pēc katra Conv2D",
     "change": {"batch_norm": True}},
    {"id": "E3", "title": "+ Dropout", "note": "Dropout 0,4 pirms pēdējā slāņa, 0,2 pēc blokiem",
     "change": {"dropout": 0.4}},
    {"id": "E4", "title": "+ augmentācija", "note": "pagrieziens ±12°, mērogs, nobīde, gaišums (bez spoguļa)",
     "change": {"augment": True}},
    {"id": "E5", "title": "+ Roi izgriešana", "note": "zīme izgriezta pēc Roi, tad 32×32",
     "change": {"roi": True}},
    {"id": "E6", "title": "+ klašu svari", "note": "retāka klase dod lielāku loss svaru",
     "change": {"class_weights": True}},
    {"id": "E7", "title": "+ dziļāks tīkls", "note": "2 Conv2D katrā blokā (6 Conv2D slāņi)",
     "change": {"conv_per_block": 2}},
]


def log(text):
    print(text, flush=True)


class Data:
    """Load and keep the image tensors for the full-image and the Roi variant."""

    def __init__(self, train_df, val_df, device):
        self.train_df, self.val_df, self.device = train_df, val_df, device
        self.cache = {}

    def get(self, config):
        roi, size = bool(config.get("roi")), config.get("size", 32)
        if (roi, size) not in self.cache:
            log(f"  Sagatavo attēlus: {size}×{size}, {'Roi' if roi else 'viss attēls'} ...")
            x_train = to_tensor(load_images(self.train_df, size, roi, "train"), self.device)
            x_val = to_tensor(load_images(self.val_df, size, roi, "val"), self.device)
            mean, std = channel_stats(x_train)
            self.cache[(roi, size)] = {
                "x_train": x_train, "x_val": x_val, "mean": mean, "std": std,
                "y_train": torch.tensor(self.train_df["ClassId"].values, device=self.device),
                "y_val": torch.tensor(self.val_df["ClassId"].values, device=self.device)}
        return self.cache[(roi, size)]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    REPORT_DIR.mkdir(exist_ok=True)
    device = get_device()
    train_all, _ = get_gtsrb_data()                 # The test set is not used here.
    train_df, val_df = split_train_val(train_all)   # Split by tracks, seed 42.
    log(f"Ierīce: {device}. Treniņam {len(train_df)}, validācijai {len(val_df)} attēli.")
    data = Data(train_df, val_df, device)

    best_config, best_acc, records = {}, -1.0, []
    for step in STEPS:
        config = {**best_config, **step["change"]}
        started = time.perf_counter()
        _, history = train_model(config, data.get(config), EXPERIMENT_EPOCHS, device)
        val_acc = max(record["val_acc"] for record in history)
        kept = val_acc > best_acc
        records.append({"id": step["id"], "title": step["title"], "note": step["note"],
                        "config": config, "val_acc": val_acc, "kept": kept,
                        "train_acc": history[-1]["train_acc"], "history": history,
                        "seconds": round(time.perf_counter() - started, 1)})
        log(f"{step['id']} {step['title']:<18} validācijas accuracy {val_acc * 100:6.2f} %  "
            f"({'paturēts' if kept else 'atmests'}, {records[-1]['seconds']} s)")
        if kept:
            best_config, best_acc = config, val_acc

    log(f"=== Gala modelis: {best_config}, {FINAL_EPOCHS} epohas ===")
    final_history = []

    def on_epoch(record, model):
        final_history.append(record)
        log(f"  epoha {record['epoch']:>2}: loss {record['train_loss']:.4f} / {record['val_loss']:.4f}"
            f"   accuracy {record['train_acc'] * 100:.2f} % / {record['val_acc'] * 100:.2f} %")
        plot_curves(final_history, REPORT_DIR / "fig3_trenina_liknes.png")

    final_data = data.get(best_config)
    model, history = train_model(best_config, final_data, FINAL_EPOCHS, device, on_epoch=on_epoch)
    best_epoch = max(history, key=lambda record: record["val_acc"])
    torch.save({"state": model.state_dict(), "config": best_config,
                "mean": final_data["mean"].cpu(), "std": final_data["std"].cpu(),
                "epoch": best_epoch["epoch"], "val_acc": best_epoch["val_acc"]}, WEIGHTS_PATH)
    HISTORY_PATH.write_text(json.dumps({
        "seed": SEED, "device": str(device), "experiment_epochs": EXPERIMENT_EPOCHS,
        "experiments": records,
        "final": {"config": best_config, "epochs": FINAL_EPOCHS, "history": history,
                  "best_epoch": best_epoch["epoch"], "val_acc": best_epoch["val_acc"]},
    }, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"Labākā epoha: {best_epoch['epoch']}, validācijas accuracy "
        f"{best_epoch['val_acc'] * 100:.2f} %. Svari: {WEIGHTS_PATH.name}")


if __name__ == "__main__":
    main()
