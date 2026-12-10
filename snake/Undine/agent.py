"""Tournament agent for the trained, loop-aware snake."""
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from snake_env import ACTIONS, DIRECTIONS, is_deadly, next_cell

AGENT_NAME = "Undine — gudrā čūska"
SEED = 42
LOOP_PENALTY = 0.6
STEP_COST = 0.02
PROGRESS_REWARD = 0.2
FEATURE_SCHEMA = "direction, wall distances, dangers, relative apple distance"
Q_TABLE_PATH = Path(__file__).with_name("q_table.json")


def state_features(view):
    """Encode wall distances, immediate danger, heading, and relative apple position."""
    head_r, head_c = view.snake[0]
    wall_distances = []
    for dr, dc in DIRECTIONS:
        r, c, distance = head_r, head_c, 0
        while True:
            r += dr
            c += dc
            distance += 1
            if not (0 <= r < view.height and 0 <= c < view.width) or (r, c) in view.walls:
                break
        wall_distances.append(distance)

    dangers = tuple(int(is_deadly(view, next_cell(view, action))) for action in ACTIONS)
    if view.food is None:
        food_forward = food_right = 0
    else:
        food_dr = view.food[0] - head_r
        food_dc = view.food[1] - head_c
        forward = DIRECTIONS[view.direction]
        right = DIRECTIONS[(view.direction + 1) % 4]
        food_forward = food_dr * forward[0] + food_dc * forward[1]
        food_right = food_dr * right[0] + food_dc * right[1]

    return (
        view.direction,
        *wall_distances,
        *dangers,
        max(-15, min(15, food_forward)),
        max(-15, min(15, food_right)),
    )


def choose_action(view, q_table, rng, epsilon, visited=None):
    if visited is None:
        visited = set()
    safe_actions = [
        action for action in ACTIONS
        if not is_deadly(view, next_cell(view, action))
    ]
    candidates = safe_actions or list(ACTIONS)
    unexplored = [
        action for action in candidates
        if next_cell(view, action) not in visited
    ]
    if rng.random() < epsilon:
        return rng.choice(unexplored or candidates)

    values = q_table.get(state_features(view), (0.0, 0.0, 0.0))
    scores = [
        values[action] - (LOOP_PENALTY if next_cell(view, action) in visited else 0.0)
        for action in candidates
    ]
    best = max(scores)
    return rng.choice([
        action for action, score in zip(candidates, scores) if score == best
    ])


def update_visit_memory(old_view, new_view, visited):
    if old_view.food != new_view.food:
        visited.clear()
    head = new_view.snake[0]
    revisited = new_view.food == old_view.food and head in visited
    visited.add(head)
    return revisited


def load_q_table(path=Q_TABLE_PATH, allow_missing=True):
    path = Path(path)
    if not path.exists():
        if allow_missing:
            return {}, {}
        raise FileNotFoundError(f"{path.name} nav atrasts; vispirms palaid live.py apmācību")

    with path.open(encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, dict) or data.get("features") != FEATURE_SCHEMA:
        raise ValueError(f"{path.name}: Q tabulas pazīmju formāts nav atbalstīts")

    entries = data.get("q_table")
    if not isinstance(entries, list):
        raise ValueError(f"{path.name}: nav atrasta Q tabula")
    table = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError(f"{path.name}: nederīgs Q tabulas ieraksts")
        state = entry.get("state")
        values = entry.get("values")
        if (not isinstance(state, list) or len(state) != 10
                or any(type(value) is not int for value in state)):
            raise ValueError(f"{path.name}: nederīgs Q tabulas stāvoklis")
        if (not isinstance(values, list) or len(values) != len(ACTIONS)
                or any(not isinstance(value, (int, float)) or not math.isfinite(value)
                       for value in values)):
            raise ValueError(f"{path.name}: nederīgas Q vērtības")
        table[tuple(state)] = [float(value) for value in values]
    metadata = {
        "games": int(data.get("games", 0)),
        "map": data.get("map", "Nav norādīta"),
        "seed": data.get("seed"),
    }
    return table, metadata


class SnakeAgent:
    def __init__(self, q_table, seed=SEED):
        self.q_table = q_table
        self.rng = random.Random(seed)
        self.reset()

    def reset(self):
        self.visited = set()
        self.last_view = None

    def act(self, view):
        if self.last_view is not None:
            previous = self.last_view
            previous_head = previous.snake[0]
            head = view.snake[0]
            continued = (
                view.height == previous.height
                and view.width == previous.width
                and view.walls == previous.walls
                and abs(head[0] - previous_head[0]) + abs(head[1] - previous_head[1]) == 1
                and len(view.snake) in (len(previous.snake), len(previous.snake) + 1)
                and len(view.snake) > 1
                and view.snake[1] == previous_head
            )
            if not continued or view.food != previous.food:
                self.visited.clear()

        self.visited.add(view.snake[0])
        action = choose_action(view, self.q_table, self.rng, 0.0, self.visited)
        self.last_view = view
        return action


_agent = None


def act(view):
    global _agent
    if _agent is None:
        q_table, _ = load_q_table(allow_missing=False)
        _agent = SnakeAgent(q_table)
    return _agent.act(view)


def reset():
    if _agent is not None:
        _agent.reset()
