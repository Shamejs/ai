"""Train, compare configurations on validation data, and save the best CNN."""
import json
import sys
import time
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from arturciks_signs import (HISTORY_PATH, WEIGHTS_PATH, SEED, get_device, get_gtsrb_data,
                   load_images, make_model, predict, set_seed, split_train_val,
                   to_tensor, train_model)

REPORT_DIR = HERE / "report"
EXPERIMENT_EPOCHS = 3
FINAL_EPOCHS = 18
EXPERIMENTS = (
    {
        "id": "E1",
        "name": "Bāzes CNN",
        "note": "Pilns attēls, bez BatchNorm un Dropout",
        "config": {"roi": False, "batch_norm": False, "dropout": 0.0},
    },
    {
        "id": "E2",
        "name": "+ BatchNorm",
        "note": "BatchNorm stabilizē konvolūciju slāņu mācīšanos",
        "config": {"roi": False, "batch_norm": True, "dropout": 0.0},
    },
    {
        "id": "E3",
        "name": "+ Dropout",
        "note": "Dropout mazina pārmācīšanos",
        "config": {"roi": False, "batch_norm": True, "dropout": 0.25},
    },
    {
        "id": "E4",
        "name": "+ ROI",
        "note": "Izgriezta zīmes zona, bez fona",
        "config": {"roi": True, "batch_norm": True, "dropout": 0.25},
    },
    {
        "id": "E5",
        "name": "+ Augmentācija",
        "note": "Nelieli pagriezieni un spilgtuma maiņa, bez spoguļošanas",
        "config": {"roi": True, "batch_norm": True, "dropout": 0.25, "augment": True},
    },
)


def build_data(train_frame, validation_frame, config, device):
    roi = config.get("roi", False)
    train_images = load_images(train_frame, roi=roi, cache_name="train")
    validation_images = load_images(
        validation_frame, roi=roi, cache_name="validation"
    )
    x_train = to_tensor(train_images, device)
    x_validation = to_tensor(validation_images, device)
    mean = x_train.mean(dim=(0, 2, 3), keepdim=True)
    std = x_train.std(dim=(0, 2, 3), keepdim=True).clamp_min(1e-5)
    return {
        "x_train": x_train,
        "y_train": torch.tensor(
            train_frame["ClassId"].to_numpy(), dtype=torch.long, device=device
        ),
        "x_val": x_validation,
        "y_val": torch.tensor(
            validation_frame["ClassId"].to_numpy(), dtype=torch.long, device=device
        ),
        "mean": mean,
        "std": std,
    }


def run_experiments(train_frame, validation_frame, device):
    results = []
    best_config = None
    best_accuracy = -1.0
    for experiment in EXPERIMENTS:
        config = {**experiment["config"], "seed": SEED, "batch_size": 256}
        data = build_data(train_frame, validation_frame, config, device)
        started = time.perf_counter()
        def log_epoch(record, _model):
            print(
                f"  {experiment['id']} epoha {record['epoch']}: "
                f"loss {record['train_loss']:.3f}, "
                f"validācija {record['validation_accuracy'] * 100:.2f}%",
                flush=True,
            )

        model, history = train_model(
            config, data, EXPERIMENT_EPOCHS, device, on_epoch=log_epoch
        )
        best_epoch = max(history, key=lambda row: row["validation_accuracy"])
        kept = best_epoch["validation_accuracy"] > best_accuracy
        results.append({
            **experiment,
            "config": config,
            "epochs": history,
            "best_validation_accuracy": best_epoch["validation_accuracy"],
            "train_accuracy": best_epoch["train_accuracy"],
            "seconds": round(time.perf_counter() - started, 1),
            "kept": kept,
        })
        if kept:
            best_accuracy = best_epoch["validation_accuracy"]
            best_config = config
        del model, data
        if device.type == "cuda":
            torch.cuda.empty_cache()
        print(
            f"{experiment['id']} {experiment['name']}: "
            f"val {best_epoch['validation_accuracy'] * 100:.2f}% "
            f"({'paturēts' if kept else 'atmests'})",
            flush=True,
        )
    return best_config, results


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    set_seed(SEED)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    device = get_device()
    train_all, _ = get_gtsrb_data()
    train_frame, validation_frame = split_train_val(train_all, seed=SEED)
    print(
        f"Ierīce: {device}; treniņam {len(train_frame)}, "
        f"validācijai {len(validation_frame)} attēli."
    )

    best_config, experiments = run_experiments(
        train_frame, validation_frame, device
    )
    if best_config is None:
        raise RuntimeError("Eksperimenti neatgrieza nevienu modeli.")

    final_config = {**best_config, "seed": SEED, "batch_size": 256}
    final_data = build_data(train_frame, validation_frame, final_config, device)
    best_epoch_accuracy = -1.0

    def save_best_epoch(record, model):
        nonlocal best_epoch_accuracy
        print(
            f"Gala epoha {record['epoch']}: treniņš "
            f"{record['train_accuracy'] * 100:.2f}%, validācija "
            f"{record['validation_accuracy'] * 100:.2f}%",
            flush=True,
        )
        if record["validation_accuracy"] <= best_epoch_accuracy:
            return
        best_epoch_accuracy = record["validation_accuracy"]
        torch.save(
            {
                "state_dict": model.state_dict(),
                "config": final_config,
                "mean": final_data["mean"].cpu(),
                "std": final_data["std"].cpu(),
                "epoch": record["epoch"],
                "validation_accuracy": record["validation_accuracy"],
            },
            WEIGHTS_PATH,
        )

    model, final_history = train_model(
        final_config,
        final_data,
        FINAL_EPOCHS,
        device,
        on_epoch=save_best_epoch,
    )
    history = {
        "seed": SEED,
        "device": str(device),
        "train_count": len(train_frame),
        "validation_count": len(validation_frame),
        "experiments": experiments,
        "final": {
            "config": final_config,
            "epochs": final_history,
            "best_validation_accuracy": best_epoch_accuracy,
        },
    }
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_PATH.write_text(
        json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"Labākais validācijas accuracy: {best_epoch_accuracy * 100:.2f}%; "
        f"svari saglabāti {WEIGHTS_PATH.name}."
    )


if __name__ == "__main__":
    main()
