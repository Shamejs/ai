"""Q-learning agent submitted to the shared snake tournament."""

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for import_path in (HERE, ROOT):
    if str(import_path) not in sys.path:
        sys.path.insert(0, str(import_path))

from snake_env import ACTIONS, View
from ance_features import VisitMemory, state_key
from learning import build_q_backoff, ensemble_q_values

AGENT_NAME: str = "Ance — Nokia Q"
TABLE_PATH = Path(__file__).with_name("q_table.json")
CHECKPOINT_PATH = Path(__file__).with_name("q_table_90k.json")
FEATURE_MODE = "enhanced"
CHECKPOINT_WEIGHT = 0.30


def _load_table(path: Path) -> tuple[str, dict[str, list[float]]]:
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing trained Q-table: {path}. Run train.py first."
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("format_version") != 1:
        raise ValueError(f"Unsupported Q-table format: {path}")
    mode = data.get("feature_mode")
    if mode not in {"basic", "enhanced"}:
        raise ValueError(f"Invalid feature mode in Q-table: {mode!r}")
    values = data.get("q_values")
    if not isinstance(values, dict):
        raise ValueError(f"Invalid Q values in Q-table: {path}")
    for key, row in values.items():
        if (
            not isinstance(key, str)
            or not isinstance(row, list)
            or len(row) != len(ACTIONS)
            or any(
                not isinstance(value, (int, float))
                or not math.isfinite(value)
                for value in row
            )
        ):
            raise ValueError(f"Invalid Q-table row for state {key!r}")
    return mode, values


_FEATURE_MODE, _Q_VALUES = _load_table(TABLE_PATH)
_CHECKPOINT_MODE, _CHECKPOINT_VALUES = _load_table(CHECKPOINT_PATH)
if _CHECKPOINT_MODE != _FEATURE_MODE:
    raise ValueError("Checkpoint and final Q-tables must use the same features.")
_MEMORY = VisitMemory()
_Q_MODELS = (
    (
        _CHECKPOINT_VALUES,
        build_q_backoff(_CHECKPOINT_VALUES),
        CHECKPOINT_WEIGHT,
    ),
    (
        _Q_VALUES,
        build_q_backoff(_Q_VALUES),
        1.0 - CHECKPOINT_WEIGHT,
    ),
)


def act(view: View) -> int:
    """Choose the greedy action; importing this module never starts training."""
    _MEMORY.observe(view)
    values = ensemble_q_values(
        state_key(view, _FEATURE_MODE, _MEMORY), _Q_MODELS
    )
    return max(ACTIONS, key=lambda action: values[action])
