"""Q-learning helpers shared by Karlis' training and tournament agent."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from snake_env import (ACTIONS, DIRECTIONS, REWARD_DEATH, REWARD_FOOD,
                       basic_features, is_deadly, next_cell)

Q_TABLE_PATH = HERE / "q_table.json"
SMART_MIN_VISITS = 4
TURN = (0, 1, -1)


class VisitMemory:
    """Track cells visited since the last apple, resetting between games."""

    def __init__(self):
        self.visited = set()
        self.head = None
        self.length = 0
        self.start_snake = None

    def reset(self):
        self.visited.clear()
        self.head = None
        self.length = 0
        self.start_snake = None

    def observe(self, view):
        snake = tuple(view.snake)
        head = snake[0]
        initial = self.start_snake is not None and snake == self.start_snake
        discontinuity = (self.head is not None and
                         abs(head[0] - self.head[0]) + abs(head[1] - self.head[1]) != 1)
        grew = self.head is not None and len(snake) > self.length
        if self.head is None:
            self.start_snake = snake
        if initial or discontinuity:
            self.visited.clear()
        elif grew:
            self.visited.clear()
        self.visited.add(head)
        self.head = head
        self.length = len(snake)

    def copy(self):
        memory = VisitMemory()
        memory.visited = self.visited.copy()
        memory.head = self.head
        memory.length = self.length
        memory.start_snake = self.start_snake
        return memory


def features(view, extended=True):
    """Encode basic danger/heading/food features and optional local geometry."""
    result = list(basic_features(view))
    if not extended:
        return tuple(result)

    for action in ACTIONS:
        cell = next_cell(view, action)
        direction = (view.direction + (0 if action == 0 else 1 if action == 1 else -1)) % 4
        dr, dc = DIRECTIONS[direction]
        distance = 0
        row, col = cell
        for _ in range(3):
            probe = row + dr, col + dc
            if is_deadly(view, probe):
                break
            distance += 1
            row, col = probe
        result.append(distance)

        if is_deadly(view, cell):
            result.append(0)
            continue
        exits = 0
        for exit_direction, (er, ec) in enumerate(DIRECTIONS):
            if exit_direction == (direction + 2) % 4:
                continue
            if not is_deadly(view, (cell[0] + er, cell[1] + ec)):
                exits += 1
        result.append(min(exits, 3))
    return tuple(result)


def state_key(view, extended=True):
    return ",".join(map(str, features(view, extended)))


def relative_features(view):
    """A compact, rotation-independent description used as a fallback table."""
    danger = tuple(int(is_deadly(view, next_cell(view, action))) for action in ACTIONS)
    (hr, hc), (fr, fc) = view.snake[0], view.food or view.snake[0]
    dr, dc = DIRECTIONS[view.direction]
    rr, rc = DIRECTIONS[(view.direction + 1) % 4]
    ahead = (fr - hr) * dr + (fc - hc) * dc
    right = (fr - hr) * rr + (fc - hc) * rc
    return danger + ((ahead > 0) - (ahead < 0) + 1,
                     (right > 0) - (right < 0) + 1)


def smart_features(view, memory):
    """Relative food, local continuation space, visits, and growth stage."""
    distances, visited, traps = [], [], []
    for action, turn in zip(ACTIONS, TURN):
        direction = (view.direction + turn) % 4
        dr, dc = DIRECTIONS[direction]
        row, col = view.snake[0]
        distance = 0
        for _ in range(3):
            probe = row + dr, col + dc
            if is_deadly(view, probe):
                break
            row, col = probe
            distance += 1
        distances.append(distance)
        target = next_cell(view, action)
        visited.append(int(target in memory.visited))
        if distance == 0:
            traps.append(1)
            continue
        exits = 0
        for exit_direction, (er, ec) in enumerate(DIRECTIONS):
            if exit_direction == (direction + 2) % 4:
                continue
            if not is_deadly(view, (target[0] + er, target[1] + ec)):
                exits += 1
        traps.append(int(exits <= 1))
    length = len(view.snake)
    growth_stage = 0 if length < 6 else 1 if length < 12 else \
        2 if length < 24 else 3 if length < 48 else 4
    return tuple(distances + visited + traps) + relative_features(view)[3:] + (growth_stage,)


def q_key(features_value):
    return ",".join(map(str, features_value))


def new_model():
    return {"smart": {}, "relative": {}, "basic": {}, "smart_visits": {}}


def choose_model_action(view, model, memory, rng, epsilon=0.0):
    if rng.random() < epsilon:
        return rng.choice(ACTIONS)
    smart_key = q_key(smart_features(view, memory))
    relative_key = q_key(relative_features(view))
    basic_key = q_key(basic_features(view))
    candidates = []
    if model["smart_visits"].get(smart_key, 0) >= SMART_MIN_VISITS:
        candidates.append(model["smart"].get(smart_key))
    candidates.extend((model["relative"].get(relative_key),
                       model["basic"].get(basic_key)))
    values = next((row for row in candidates if row is not None),
                  (0.0, 0.0, 0.0))
    best = max(values)
    return rng.choice([action for action, value in enumerate(values) if value == best])


def update_model(model, view, memory, action, reward, next_view, next_memory,
                 done, alpha, gamma):
    keys = (
        ("smart", q_key(smart_features(view, memory)),
         q_key(smart_features(next_view, next_memory))),
        ("relative", q_key(relative_features(view)),
         q_key(relative_features(next_view))),
        ("basic", q_key(basic_features(view)), q_key(basic_features(next_view))),
    )
    for name, key, next_key in keys:
        row = model[name].setdefault(key, [0.0, 0.0, 0.0])
        future = 0.0 if done else max(model[name].get(next_key, (0.0, 0.0, 0.0)))
        row[action] += alpha * (reward + gamma * future - row[action])
    smart_key = keys[0][1]
    model["smart_visits"][smart_key] = model["smart_visits"].get(smart_key, 0) + 1


def shaped_reward(old_view, new_view, reward, done, memory):
    """Training-only reward for terminal success, food progress, and exploration."""
    if reward == REWARD_DEATH:
        return -20.0
    if reward == REWARD_FOOD:
        reward += 0.1 * len(new_view.snake)
        if done:
            reward += 100.0
        return reward
    old_head, new_head = old_view.snake[0], new_view.snake[0]
    food = old_view.food
    before = abs(old_head[0] - food[0]) + abs(old_head[1] - food[1])
    after = abs(new_head[0] - food[0]) + abs(new_head[1] - food[1])
    reward += 0.05 * (before - after)
    reward += 0.05 if new_head not in memory.visited else -0.02
    return reward

def choose_action(view, q_table, rng, epsilon=0.0, extended=True):
    if rng.random() < epsilon:
        return rng.choice(ACTIONS)
    values = q_table.get(state_key(view, extended), (0.0, 0.0, 0.0))
    best = max(values)
    return rng.choice([action for action, value in enumerate(values) if value == best])


def update_q(q_table, state, action, reward, next_state, done, alpha, gamma):
    values = q_table.setdefault(state, [0.0, 0.0, 0.0])
    future = 0.0 if done else max(q_table.get(next_state, (0.0, 0.0, 0.0)))
    values[action] += alpha * (reward + gamma * future - values[action])


def load_q_table(path=Q_TABLE_PATH):
    with path.open(encoding="utf-8") as file:
        payload = json.load(file)
    if payload.get("format") not in (1, 2) or not isinstance(payload.get("q"), dict):
        raise ValueError(f"Nederīgs Q tabulas formāts: {path}")
    return payload["q"], payload.get("metadata", {})


def save_q_table(q_table, metadata, path=Q_TABLE_PATH):
    payload = {"format": 1, "metadata": metadata, "q": q_table}
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                    encoding="utf-8")
