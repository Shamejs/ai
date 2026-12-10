from __future__ import annotations

from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "imdb.parquet"


def get_imdb_data() -> tuple[list[str], list[int], list[str], list[int]]:
    """Load the official 25k/25k IMDB split, caching it as a local Parquet file."""
    if DATA_PATH.exists():
        frame = pd.read_parquet(DATA_PATH)
    else:
        from datasets import load_dataset

        frames = []
        for split in ("train", "test"):
            part = load_dataset("stanfordnlp/imdb", split=split).to_pandas()[["text", "label"]].copy()
            part["split"] = split
            frames.append(part)
        frame = pd.concat(frames, ignore_index=True)
        DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(DATA_PATH, index=False)

    required = {"text", "label", "split"}
    if not required.issubset(frame.columns):
        raise ValueError(f"{DATA_PATH} must contain columns: {', '.join(sorted(required))}")
    if set(frame["split"].unique()) != {"train", "test"}:
        raise ValueError(f"{DATA_PATH} must contain the official train and test splits")

    train = frame.loc[frame["split"] == "train", ["text", "label"]]
    test = frame.loc[frame["split"] == "test", ["text", "label"]]
    if len(train) != 25_000 or len(test) != 25_000:
        raise ValueError(
            f"Expected 25,000 train and test reviews; found {len(train)} and {len(test)}"
        )
    if set(frame["label"].unique()) != {0, 1}:
        raise ValueError("IMDB labels must be binary 0/1")

    return (
        train["text"].astype(str).tolist(),
        train["label"].astype(int).tolist(),
        test["text"].astype(str).tolist(),
        test["label"].astype(int).tolist(),
    )
