"""Tabular Q-learning routines shared by offline and live training."""

import json
import random
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for import_path in (HERE, ROOT):
    if str(import_path) not in sys.path:
        sys.path.insert(0, str(import_path))

from snake_env import ACTIONS, View

from ance_features import VisitMemory, state_key


class QTable:
    def __init__(self) -> None:
        self.values: dict[str, list[float]] = {}

    def row(self, state: str) -> list[float]:
        return self.values.setdefault(state, [0.0] * len(ACTIONS))

    def save(self, path: Path, feature_mode: str, metadata: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "format_version": 1,
            "feature_mode": feature_mode,
            "metadata": metadata,
            "q_values": {
                state: self.values[state] for state in sorted(self.values)
            },
        }
        path.write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )


def build_q_backoff(
    values: dict[str, list[float]],
) -> dict[int, dict[str, list[float]]]:
    widths = (14, 12)
    sums: dict[int, dict[str, list[float]]] = {width: {} for width in widths}
    for state, row in values.items():
        features = state.split(",")
        for width in widths:
            if len(features) < width:
                continue
            prefix = ",".join(features[:width])
            totals = sums[width].setdefault(
                prefix, [0.0] * (len(ACTIONS) + 1)
            )
            for action, value in enumerate(row):
                totals[action] += value
            totals[-1] += 1

    return {
        width: {
            prefix: [total / totals[-1] for total in totals[:-1]]
            for prefix, totals in buckets.items()
        }
        for width, buckets in sums.items()
    }


def q_values_for_state(
    state: str,
    values: dict[str, list[float]],
    backoff: dict[int, dict[str, list[float]]],
) -> list[float]:
    exact = values.get(state)
    if exact is not None:
        return exact

    features = state.split(",")
    # First omit growth stage, then also omit relative food direction.
    for width in (14, 12):
        if len(features) >= width:
            fallback = backoff[width].get(",".join(features[:width]))
            if fallback is not None:
                return fallback
    return [0.0] * len(ACTIONS)


def ensemble_q_values(
    state: str,
    models: Sequence[
        tuple[
            dict[str, list[float]],
            dict[int, dict[str, list[float]]],
            float,
        ]
    ],
) -> list[float]:
    total_weight = sum(weight for _, _, weight in models)
    if total_weight <= 0:
        raise ValueError("At least one model must have positive weight.")

    combined = [0.0] * len(ACTIONS)
    for values, backoff, weight in models:
        row = q_values_for_state(state, values, backoff)
        for action, value in enumerate(row):
            combined[action] += weight * value
    return [value / total_weight for value in combined]


def linear_epsilon(
    episode: int, start: float, end: float, decay_episodes: int
) -> float:
    if decay_episodes < 1:
        raise ValueError("decay_episodes must be positive")
    progress = min(1.0, max(0.0, episode / decay_episodes))
    return start + (end - start) * progress


def train_episode(
    env,
    table: QTable,
    feature_mode: str,
    epsilon: float,
    alpha: float,
    gamma: float,
    rng: random.Random,
    shaped_reward: bool = False,
    on_step: Callable[[View, int], None] | None = None,
    max_steps: int = 5000,
) -> tuple[int, float, int]:
    view = env.view()
    memory = VisitMemory()
    memory.observe(view)
    total_reward = 0.0
    steps = 0

    while not env.done and steps < max_steps:
        state = state_key(view, feature_mode, memory)
        current_values = table.row(state)
        if rng.random() < epsilon:
            action = rng.choice(ACTIONS)
        else:
            best_value = max(current_values)
            best_actions = [
                candidate
                for candidate, value in zip(ACTIONS, current_values)
                if value == best_value
            ]
            action = rng.choice(best_actions)

        old_food = view.food
        old_head = view.snake[0]
        next_view, reward, done = env.step(action)
        if shaped_reward:
            reward = shape_reward(
                next_view, reward, done, memory, old_food, old_head
            )

        if not done:
            memory.observe(next_view)
        next_values = (
            [0.0] * len(ACTIONS)
            if done
            else table.row(state_key(next_view, feature_mode, memory))
        )
        target = reward + (gamma * max(next_values) if not done else 0.0)
        current_values[action] += alpha * (target - current_values[action])
        total_reward += reward
        steps += 1
        view = next_view

        if on_step is not None:
            on_step(view, steps)

    return env.score, total_reward, steps


def shape_reward(
    next_view: View,
    reward: float,
    done: bool,
    memory: VisitMemory,
    old_food,
    old_head: tuple[int, int],
) -> float:
    if reward < 0:
        return reward
    if reward > 0:
        return reward + min(2.0, 0.1 * len(next_view.snake)) + (
            100.0 if done and next_view.food is None else 0.0
        )
    if old_food is None:
        return reward

    old_distance = abs(old_food[0] - old_head[0]) + abs(
        old_food[1] - old_head[1]
    )
    next_head = next_view.snake[0]
    new_distance = abs(old_food[0] - next_head[0]) + abs(
        old_food[1] - next_head[1]
    )
    novelty = 0.02 if memory.visits.get(next_head, 0) == 0 else -0.04
    return reward + 0.10 * (old_distance - new_distance) + novelty
