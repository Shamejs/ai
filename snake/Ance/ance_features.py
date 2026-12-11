"""Rotation-independent state features and short-term visit memory."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from snake_env import ACTIONS, DIRECTIONS, View, basic_features, next_cell

RAY_LIMIT = 4
TURN = (0, 1, -1)


def _sign(value: int) -> int:
    return (value > 0) - (value < 0)


class VisitMemory:
    """Track head visits since the last apple, resetting at game boundaries."""

    def __init__(self) -> None:
        self.visits: dict[tuple[int, int], int] = {}
        self.last_head = None
        self.last_food = None
        self.last_length = 0
        self.board = None
        self.start_snake = None
        self.start_direction = None

    def reset(self) -> None:
        self.visits.clear()
        self.last_head = None
        self.last_food = None
        self.last_length = 0
        self.board = None
        self.start_snake = None
        self.start_direction = None

    def observe(self, view: View) -> None:
        snake = tuple(view.snake)
        head = snake[0]
        board = (view.height, view.width, view.walls)
        new_game = self.last_head is None or board != self.board
        if self.last_head is not None:
            discontinuity = (
                abs(head[0] - self.last_head[0])
                + abs(head[1] - self.last_head[1])
                != 1
            )
            at_start = (
                snake == self.start_snake
                and view.direction == self.start_direction
            )
            new_game = new_game or discontinuity or at_start

        if new_game:
            self.visits.clear()
            self.start_snake = snake
            self.start_direction = view.direction
        elif len(snake) > self.last_length or view.food != self.last_food:
            self.visits.clear()

        self.visits[head] = self.visits.get(head, 0) + 1
        self.last_head = head
        self.last_food = view.food
        self.last_length = len(snake)
        self.board = board


def _open_cell(view: View, cell: tuple[int, int], body: set) -> bool:
    row, column = cell
    return (
        0 <= row < view.height
        and 0 <= column < view.width
        and cell not in view.walls
        and cell not in body
    )


def features(
    view: View, mode: str = "enhanced", memory: VisitMemory | None = None
) -> tuple[int, ...]:
    """Describe each action's local room, food progress, and recent revisits."""
    if mode == "basic":
        return basic_features(view)
    if mode != "enhanced":
        raise ValueError(f"Unknown feature mode: {mode}")

    head = view.snake[0]
    food = view.food or head
    current_distance = abs(food[0] - head[0]) + abs(food[1] - head[1])
    visited = memory.visits if memory is not None else {}
    action_features = []

    for action, turn in zip(ACTIONS, TURN):
        direction = (view.direction + turn) % 4
        dr, dc = DIRECTIONS[direction]
        target = next_cell(view, action)
        grows = target == view.food
        body = set(view.snake if grows else view.snake[:-1])
        target_is_open = _open_cell(view, target, body)

        clearance = 0
        if target_is_open:
            for distance in range(RAY_LIMIT):
                cell = (target[0] + dr * distance, target[1] + dc * distance)
                if not _open_cell(view, cell, body):
                    break
                clearance += 1
            clearance = min(3, clearance)

        exits = 0
        if target_is_open:
            post_snake = (
                (target,) + tuple(view.snake)
                if grows
                else (target,) + tuple(view.snake[:-1])
            )
            post_body = set(post_snake[:-1])
            reverse_direction = (direction + 2) % 4
            for next_direction, (next_dr, next_dc) in enumerate(DIRECTIONS):
                if next_direction == reverse_direction:
                    continue
                next_cell_position = (
                    target[0] + next_dr,
                    target[1] + next_dc,
                )
                exits += int(_open_cell(view, next_cell_position, post_body))
            exits = min(2, exits)

        target_distance = abs(food[0] - target[0]) + abs(food[1] - target[1])
        progress = (
            2 if target_distance < current_distance
            else 0 if target_distance > current_distance
            else 1
        )
        revisit_level = int(visited.get(target, 0) > 0)
        action_features.extend(
            (clearance, exits, revisit_level, progress)
        )

    dr_food, dc_food = food[0] - head[0], food[1] - head[1]
    forward_dr, forward_dc = DIRECTIONS[view.direction]
    right_dr, right_dc = DIRECTIONS[(view.direction + 1) % 4]
    food_relative = (
        _sign(dr_food * forward_dr + dc_food * forward_dc) + 1,
        _sign(dr_food * right_dr + dc_food * right_dc) + 1,
    )
    growth_stage = min(2, len(view.snake) // 12)
    return tuple(action_features) + food_relative + (growth_stage,)


def state_key(
    view: View,
    mode: str = "enhanced",
    memory: VisitMemory | None = None,
) -> str:
    return ",".join(str(value) for value in features(view, mode, memory))
