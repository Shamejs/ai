from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Callable

if __package__ == "snake.q_learning":
    from ..snake_env import ACTIONS, SnakeEnv
    from .agent import state_key
elif __package__:
    from snake_env import ACTIONS, SnakeEnv
    from .agent import state_key
else:
    from snake_env import ACTIONS, SnakeEnv
    from agent import state_key


class QTable:
    def __init__(self, values: dict[str, list[float]] | None = None):
        self.values = values or {}

    def values_for(self, state: str) -> list[float]:
        return self.values.setdefault(state, [0.0, 0.0, 0.0])

    def choose(self, state: str, epsilon: float, rng: random.Random) -> int:
        if rng.random() < epsilon:
            return rng.choice(ACTIONS)
        scores = self.values_for(state)
        best = max(scores)
        tied = [action for action, score in enumerate(scores) if score == best]
        return rng.choice(tied)

    def update(self, state: str, action: int, reward: float, next_state: str | None,
               alpha: float, gamma: float) -> None:
        scores = self.values_for(state)
        future = max(self.values_for(next_state)) if next_state is not None else 0.0
        scores[action] += alpha * (reward + gamma * future - scores[action])

    def save(self, path: Path, feature_mode: str, metadata: dict) -> None:
        path.write_text(
            json.dumps(
                {"format_version": 1, "feature_mode": feature_mode,
                 "q_values": self.values, "training": metadata},
                ensure_ascii=False, indent=2,
            ) + "\n",
            encoding="utf-8",
        )

    @classmethod
    def load(cls, path: Path) -> tuple["QTable", str]:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("format_version") != 1 or data.get("feature_mode") not in {"basic", "enhanced"}:
            raise ValueError(f"Unsupported Q-table format: {path}")
        values = data.get("q_values")
        if not isinstance(values, dict) or any(
            not isinstance(key, str) or not isinstance(row, list) or len(row) != 3
            or any(not isinstance(value, (int, float)) for value in row)
            for key, row in values.items()
        ):
            raise ValueError(f"Invalid Q-table data: {path}")
        return cls(values), data["feature_mode"]


def train_episode(env: SnakeEnv, table: QTable, mode: str, epsilon: float,
                  alpha: float, gamma: float, rng: random.Random,
                  shaped_reward: bool = False, max_steps: int = 4000,
                  on_step: Callable[[object], None] | None = None) -> tuple[int, int, str]:
    view = env.reset()
    steps = 0
    reason = "body"
    last_state = None
    last_action = None
    while not env.done and steps < max_steps:
        old_view = view
        state = state_key(view, mode)
        action = table.choose(state, epsilon, rng)
        last_state, last_action = state, action
        view, reward, done = env.step(action)
        steps += 1
        if shaped_reward and reward == -0.01:
            old_food = old_view.food or old_view.snake[0]
            new_food = view.food or view.snake[0]
            old_distance = abs(old_food[0] - old_view.snake[0][0]) + abs(old_food[1] - old_view.snake[0][1])
            new_distance = abs(new_food[0] - view.snake[0][0]) + abs(new_food[1] - view.snake[0][1])
            reward += 0.05 * (old_distance - new_distance)
        next_state = None if done else state_key(view, mode)
        table.update(state, action, reward, next_state, alpha, gamma)
        if on_step is not None:
            on_step(view)
    if steps >= max_steps and not env.done:
        reason = "timeout"
        if last_state is not None and last_action is not None:
            table.update(last_state, last_action, -10.0, None, alpha, gamma)
    elif env.done and env.food is None:
        reason = "win"
    elif env.done and env.hunger > len(env.free):
        reason = "starvation"
    elif env.done:
        reason = "collision"
    return env.score, steps, reason
