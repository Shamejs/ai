"""Shared Q-learning helpers for Zane's Snake submission."""
from __future__ import annotations

import random

from snake_env import ACTIONS, DIRECTIONS, basic_features, is_deadly


class QTable:
    def __init__(self, values: dict[str, list[float]] | None = None,
                 feature_mode: str = "enhanced"):
        if feature_mode not in {"basic", "enhanced"}:
            raise ValueError(f"Unknown feature mode: {feature_mode}")
        self.values = values if values is not None else {}
        self.feature_mode = feature_mode

    def state_key(self, view) -> str:
        base = basic_features(view)
        if self.feature_mode == "basic":
            return ",".join(str(value) for value in base)
        head = view.snake[0]
        distances = []
        turns = {0: 0, 1: 1, 2: -1}
        for action in ACTIONS:
            direction = (view.direction + turns[action]) % 4
            dr, dc = DIRECTIONS[direction]
            row, col = head
            distance = 0
            for _ in range(3):
                row, col = row + dr, col + dc
                if is_deadly(view, (row, col)):
                    break
                distance += 1
            distances.append(distance)

        food = view.food or head
        manhattan = abs(food[0] - head[0]) + abs(food[1] - head[1])
        food_distance = 0 if manhattan <= 2 else 1 if manhattan <= 5 else 2
        return ",".join(str(value) for value in base + tuple(distances) + (food_distance,))

    def row(self, state: str) -> list[float]:
        return self.values.setdefault(state, [0.0, 0.0, 0.0])

    def update(self, state: str, action: int, reward: float,
               next_state: str, done: bool, alpha: float, gamma: float) -> None:
        current = self.row(state)
        future = 0.0 if done else gamma * max(self.row(next_state))
        current[action] += alpha * (reward + future - current[action])

    def choose(self, view, rng: random.Random | None = None, epsilon: float = 0.0) -> int:
        state = self.state_key(view)
        values = self.values.get(state, [0.0, 0.0, 0.0])
        if rng is not None and rng.random() < epsilon:
            return rng.choice(ACTIONS)
        best = max(values)
        options = [action for action in ACTIONS if values[action] == best]
        return rng.choice(options) if rng is not None else options[0]

    def to_json_data(self, metadata: dict) -> dict:
        return {
            "format_version": 1,
            "feature_mode": self.feature_mode,
            "metadata": metadata,
            "q_values": self.values,
        }

    @classmethod
    def from_json_data(cls, data: dict) -> "QTable":
        if data.get("format_version") != 1:
            raise ValueError("Unsupported Q-table format version")
        values = data.get("q_values")
        if not isinstance(values, dict):
            raise ValueError("Q-table is missing q_values")
        feature_mode = data.get("feature_mode")
        if feature_mode not in {"basic", "enhanced"}:
            raise ValueError(f"Unsupported Q-table feature mode: {feature_mode!r}")
        for key, row in values.items():
            if (not isinstance(key, str) or not isinstance(row, list) or len(row) != 3
                    or any(type(value) not in (int, float) for value in row)):
                raise ValueError(f"Invalid Q-table entry: {key!r}")
        return cls(values, feature_mode)


def epsilon_greedy(table: QTable, view, epsilon: float, rng: random.Random) -> int:
    return table.choose(view, rng=rng, epsilon=epsilon)