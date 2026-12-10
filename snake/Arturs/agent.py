import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import json

from snake_env import ACTIONS, DIRECTIONS, View, basic_features, is_deadly

AGENT_NAME: str = "Q-learning: uzlabots"
TABLE_PATH = Path(__file__).with_name("q_table.json")


def features(view: View, mode: str = "enhanced") -> tuple[int, ...]:
    base = basic_features(view)
    if mode == "basic":
        return base
    if mode != "enhanced":
        raise ValueError(f"Unknown feature mode: {mode}")

    distances = []
    for action in ACTIONS:
        direction = (view.direction + {0: 0, 1: 1, 2: -1}[action]) % 4
        dr, dc = DIRECTIONS[direction]
        r, c = view.snake[0]
        distance = 0
        for _ in range(3):
            r, c = r + dr, c + dc
            if is_deadly(view, (r, c)):
                break
            distance += 1
        distances.append(distance)

    food = view.food or view.snake[0]
    manhattan = abs(food[0] - view.snake[0][0]) + abs(food[1] - view.snake[0][1])
    return base + tuple(distances) + (
        int(manhattan <= 2), int(3 <= manhattan <= 5), int(manhattan > 5)
    )


def state_key(view: View, mode: str = "enhanced") -> str:
    return ",".join(str(value) for value in features(view, mode))


_DATA = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
if _DATA.get("format_version") != 1 or _DATA.get("feature_mode") not in {"basic", "enhanced"}:
    raise ValueError(f"Unsupported Q-table format: {TABLE_PATH}")
_TABLE = _DATA.get("q_values")
if not isinstance(_TABLE, dict) or any(
    not isinstance(key, str)
    or not isinstance(row, list)
    or len(row) != 3
    or any(not isinstance(value, (int, float)) for value in row)
    for key, row in _TABLE.items()
):
    raise ValueError(f"Invalid Q-table data: {TABLE_PATH}")
_FEATURE_MODE = _DATA["feature_mode"]


def act(view: View) -> int:
    """Choose a greedy action from the saved Q table; training never runs on import."""
    scores = _TABLE.get(state_key(view, _FEATURE_MODE), [0.0, 0.0, 0.0])
    return max(ACTIONS, key=lambda action: scores[action])
