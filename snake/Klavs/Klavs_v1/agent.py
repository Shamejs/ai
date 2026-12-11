import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))

from snake_env import ACTIONS, View, is_deadly, next_cell

AGENT_NAME = "Klavs"
Q_TABLE_PATH = HERE / "q_table.json"


def load_q_table():
    if not Q_TABLE_PATH.is_file():
        return {}
    with Q_TABLE_PATH.open("r", encoding="utf-8") as handle:
        return {tuple(int(value) for value in key.split(",")): values
                for key, values in json.load(handle).items()}


_q_table = load_q_table()


def lookup_values(table, state):
    values = table.get(state)
    if values is None and state[-1] != 0:
        # Older tables were trained while the reachable-area feature was zero.
        return table.get(state[:-1] + (0,))
    return values


def free_ratio(view):
    width = view.width
    size = view.height * width
    divisor = max(1, size // 10)
    limit = 9 * divisor
    blocked = bytearray(size)
    for row, column in view.walls:
        blocked[row * width + column] = 1
    for row, column in view.snake[1:-1]:
        blocked[row * width + column] = 1

    start = view.snake[0][0] * width + view.snake[0][1]
    blocked[start] = 2
    stack = [start]
    count = 0
    while stack and count < limit:
        cell = stack.pop()
        count += 1
        row, column = divmod(cell, width)
        if row > 0 and not blocked[cell - width]:
            blocked[cell - width] = 2
            stack.append(cell - width)
        if row + 1 < view.height and not blocked[cell + width]:
            blocked[cell + width] = 2
            stack.append(cell + width)
        if column > 0 and not blocked[cell - 1]:
            blocked[cell - 1] = 2
            stack.append(cell - 1)
        if column + 1 < width and not blocked[cell + 1]:
            blocked[cell + 1] = 2
            stack.append(cell + 1)
    return min(9, count // divisor)


def features(view):
    head_row, head_column = view.snake[0]
    food_row, food_column = view.food or view.snake[0]
    danger = tuple(int(is_deadly(view, next_cell(view, action))) for action in ACTIONS)
    heading = tuple(int(view.direction == direction) for direction in range(4))
    food = (
        int(food_row < head_row),
        int(food_column > head_column),
        int(food_row > head_row),
        int(food_column < head_column),
    )
    distance = min(9, abs(food_row - head_row) + abs(food_column - head_column))
    length_bucket = min(9, len(view.snake) // 3)
    tail_r, tail_c = view.snake[-1]
    tail_distance = min(9, abs(tail_r - head_row) + abs(tail_c - head_column))
    free_adjacent = sum(
        1
        for dr, dc in ((-1, 0), (0, 1), (1, 0), (0, -1))
        if (head_row + dr, head_column + dc) not in view.walls
        and (head_row + dr, head_column + dc) not in view.snake
        and 0 <= head_row + dr < view.height
        and 0 <= head_column + dc < view.width
    )
    free_space = free_ratio(view)
    return danger + heading + food + (
        distance,
        length_bucket,
        tail_distance,
        free_adjacent,
        free_space,
    )


def safe_actions(view):
    legal = [action for action in ACTIONS
             if not is_deadly(view, next_cell(view, action))]
    with_continuation = []
    for action in legal:
        cell = next_cell(view, action)
        snake = (cell,) + (view.snake if cell == view.food else view.snake[:-1])
        direction = (view.direction + (0, 1, -1)[action]) % 4
        following_view = View(
            view.height, view.width, view.walls, snake, view.food, direction
        )
        if any(not is_deadly(following_view, next_cell(following_view, following))
               for following in ACTIONS):
            with_continuation.append(action)
    return with_continuation or legal or list(ACTIONS)


def act(view):
    state = features(view)
    values = lookup_values(_q_table, state)
    choices = safe_actions(view)
    if values is None:
        return choices[0]
    return max(choices, key=lambda action: (values[action], -action))
