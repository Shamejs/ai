import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))

from snake_env import ACTIONS, SnakeEnv, View, is_deadly, next_cell

ALPHA = 0.5
GAMMA = 0.97
EPSILON_START = 1.0
EPSILON_END = 0.02
EPISODES = 300000
PARALLEL_ENVS = 256
MAPS = ("karte_1", "karte_2", "karte_3", "karte_klavs")
SEED = 42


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
    head_r, head_c = view.snake[0]
    tail_r, tail_c = view.snake[-1]
    tail_distance = min(9, abs(tail_r - head_r) + abs(tail_c - head_c))
    free_adjacent = sum(
        1
        for dr, dc in ((-1, 0), (0, 1), (1, 0), (0, -1))
        if (head_r + dr, head_c + dc) not in view.walls
        and (head_r + dr, head_c + dc) not in view.snake
        and 0 <= head_r + dr < view.height
        and 0 <= head_c + dc < view.width
    )
    free_space = free_ratio(view)
    return danger + heading + food + (
        distance,
        length_bucket,
        tail_distance,
        free_adjacent,
        free_space,
    )


def lookup_values(q_table, state):
    values = q_table.get(state)
    if values is None and state[-1] != 0:
        return q_table.get(state[:-1] + (0,))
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


def shaped_reward(view, next_view, reward, done):
    if done:
        if reward > 0 and next_view.food is None:
            return 500.0
        return reward
    if reward > 0:
        return 12.0
    if not next_view.food:
        return reward
    old_distance = abs(view.snake[0][0] - view.food[0]) + abs(view.snake[0][1] - view.food[1])
    new_distance = abs(next_view.snake[0][0] - next_view.food[0]) + abs(next_view.snake[0][1] - next_view.food[1])
    if new_distance < old_distance:
        return 1.0
    if new_distance > old_distance:
        return -0.25
    return -0.02


def train(episodes=EPISODES, maps=MAPS, seed=SEED):
    rng = random.Random(seed)
    q_table = {}

    for episode in range(episodes):
        epsilon = EPSILON_END + (EPSILON_START - EPSILON_END) * (
            1 - episode / max(1, episodes - 1)
        )
        env = SnakeEnv(rng.choice(maps), seed + episode)
        view = env.reset()

        while True:
            state = features(view)
            values = q_table.get(state)
            if values is None:
                previous = lookup_values(q_table, state)
                values = q_table.setdefault(
                    state, previous[:] if previous is not None else [0.0, 0.0, 0.0]
                )

            legal_actions = safe_actions(view)
            if rng.random() < epsilon:
                action = rng.choice(legal_actions)
            else:
                action = max(legal_actions, key=lambda item: (values[item], -item))

            next_view, reward, done = env.step(action)
            next_state = features(next_view)
            reward = shaped_reward(view, next_view, reward, done)
            if done:
                target = reward
            else:
                next_values = lookup_values(q_table, next_state) or [0.0, 0.0, 0.0]
                target = reward + GAMMA * max(
                    next_values[action] for action in safe_actions(next_view)
                )
            values[action] += ALPHA * (target - values[action])
            view = next_view

            if done:
                break

    return q_table


def train_parallel(
    episodes=EPISODES,
    maps=MAPS,
    seed=SEED,
    parallel=PARALLEL_ENVS,
    initial_q_table=None,
    epsilon_start=EPSILON_START,
    epsilon_end=EPSILON_END,
):
    rng = random.Random(seed)
    q_table = {
        state: list(values)
        for state, values in (initial_q_table or {}).items()
    }
    environments = [
        SnakeEnv(rng.choice(maps), seed + index)
        for index in range(parallel)
    ]
    views = [env.reset() for env in environments]
    epsilon = epsilon_start
    completed = 0

    while completed < episodes:
        epsilon = epsilon_end + (epsilon_start - epsilon_end) * (
            1 - completed / episodes
        )
        for index, env in enumerate(environments):
            view = views[index]
            state = features(view)
            values = q_table.get(state)
            if values is None:
                previous = lookup_values(q_table, state)
                values = q_table.setdefault(
                    state, previous[:] if previous is not None else [0.0, 0.0, 0.0]
                )
            legal_actions = safe_actions(view)
            if rng.random() < epsilon:
                action = rng.choice(legal_actions)
            else:
                action = max(legal_actions, key=lambda item: (values[item], -item))

            next_view, reward, done = env.step(action)
            next_state = features(next_view)
            reward = shaped_reward(view, next_view, reward, done)
            if done:
                target = reward
            else:
                next_values = lookup_values(q_table, next_state) or [0.0, 0.0, 0.0]
                target = reward + GAMMA * max(
                    next_values[action] for action in safe_actions(next_view)
                )
            values[action] += ALPHA * (target - values[action])
            views[index] = next_view

            if done:
                completed += 1
                if completed >= episodes:
                    break
                environments[index] = SnakeEnv(
                    rng.choice(maps),
                    seed + 1000 + completed,
                )
                views[index] = environments[index].reset()

    return q_table


def save_q_table(q_table):
    serializable = {
        ",".join(str(value) for value in state): values
        for state, values in q_table.items()
    }
    path = HERE / "q_table.json"
    path.write_text(json.dumps(serializable, indent=2), encoding="utf-8")


def load_q_table():
    path = HERE / "q_table.json"
    if not path.is_file():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        serialized = json.load(handle)
    return {
        tuple(int(value) for value in key.split(",")): values
        for key, values in serialized.items()
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--sequential", action="store_true")
    parser.add_argument("--continue-training", action="store_true")
    parser.add_argument("--episodes", type=int, default=EPISODES)
    args = parser.parse_args()
    if not args.sequential or args.continue_training:
        table = train_parallel(
            episodes=args.episodes,
            initial_q_table=load_q_table() if args.continue_training else None,
            epsilon_start=0.015 if args.continue_training else EPSILON_START,
            epsilon_end=0.001 if args.continue_training else EPSILON_END,
        )
    else:
        table = train(episodes=args.episodes)
    save_q_table(table)
    print(f"Saved {len(table)} state Q table.")
