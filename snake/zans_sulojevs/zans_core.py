"""Shared code for the snake that learns: features, Q table, trainer, evaluation.

The files agent.py, train.py, live.py and report.py import this module.
The module uses only the Python standard library.
"""
import json
import random
import sys
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import snake_env  # noqa: E402
from snake_env import (ACTIONS, DIRECTIONS, SEED, SnakeEnv, basic_features,  # noqa: E402
                       is_deadly, next_cell)

OWN_MAP = "karte"                 # The map file karte.txt next to this module.
COURSE_MAPS = ("karte_1", "karte_2", "karte_3")
ALL_MAPS = COURSE_MAPS + (OWN_MAP,)
MAP_TITLES = {"karte_1": "karte_1", "karte_2": "karte_2", "karte_3": "karte_3",
              OWN_MAP: "sava karte"}
EVAL_SEEDS = tuple(range(SEED, SEED + 20))   # The tournament uses seeds 42 to 61.
TRAIN_SEED_BASE = 100_000                    # Training seeds do not overlap them.
MAX_STEPS = 5000
Q_TABLE_PATH = HERE / "q_table.json"

TURN = (0, 1, -1)  # Change of the direction index for each action.
RUN_CAP = 3        # The free distance feature stops at this value.


def make_env(map_name, seed):
    """Make an environment for a course map or for the own map.

    The loader of the course reads maps from one folder only.
    For the own map this function points the loader at this folder for one call.
    """
    if map_name != OWN_MAP:
        return SnakeEnv(map_name, seed)
    saved = snake_env.MAPS_DIR
    snake_env.MAPS_DIR = HERE
    try:
        return SnakeEnv(OWN_MAP, seed)
    finally:
        snake_env.MAPS_DIR = saved


# ---------------------------------------------------------------- memory

class Memory:
    """Short memory of the agent: the cells that the head visited after the last apple.

    The environment does not give this data, so the agent counts it.
    The memory resets itself when a new game starts.
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.visits = {}
        self.length = 0
        self.head = None

    def update(self, view):
        """Record the new position of the head. Call this once for each new view."""
        head, length = view.snake[0], len(view.snake)
        if self.head is None or length < self.length or                 abs(head[0] - self.head[0]) + abs(head[1] - self.head[1]) != 1:
            self.visits = {}                 # A new game started.
        elif length > self.length:
            self.visits = {}                 # The snake ate an apple.
        self.visits[head] = self.visits.get(head, 0) + 1
        self.head, self.length = head, length


# ---------------------------------------------------------------- features

def _sign(value):
    return (value > 0) - (value < 0)


def _room(view, start, body, limit):
    """Count the free cells that the snake can reach from start, up to limit."""
    height, width, walls = view.height, view.width, view.walls
    seen = {start}
    queue = deque((start,))
    while queue and len(seen) < limit:
        r, c = queue.popleft()
        for dr, dc in DIRECTIONS:
            cell = (r + dr, c + dc)
            if (cell not in seen and 0 <= cell[0] < height and 0 <= cell[1] < width
                    and cell not in walls and cell not in body):
                seen.add(cell)
                queue.append(cell)
    return len(seen)


def _relative_food(view):
    """Give the food position relative to the head: (ahead, to the right), each -1, 0 or 1."""
    (hr, hc), (fr, fc) = view.snake[0], view.food or view.snake[0]
    dr, dc = DIRECTIONS[view.direction]
    rr, rc = DIRECTIONS[(view.direction + 1) % 4]
    ahead = _sign((fr - hr) * dr + (fc - hc) * dc)
    right = _sign((fr - hr) * rr + (fc - hc) * rc)
    return ahead, right


def relative_features(view, memory=None):
    """Small state: 3 danger flags and the food position relative to the head.

    The state does not depend on the compass direction of the snake.
    One learned rule then applies to all four directions.
    """
    danger = tuple(int(is_deadly(view, next_cell(view, action))) for action in ACTIONS)
    ahead, right = _relative_food(view)
    return danger + (ahead + 1, right + 1)


def smart_features(view, memory=None, visit_levels=1):
    """Full state for the best agent.

    For each of the 3 actions:
      - the free distance in that direction (0 to 3, where 0 means death),
      - a "tight" flag: the reachable area behind the move is smaller than the snake.
      - a "visited" level: how many times the head was in that cell after the last apple.
    Then the food position relative to the head (ahead, to the right).
    """
    height, width, walls = view.height, view.width, view.walls
    visits = memory.visits if memory else {}
    snake = view.snake
    hr, hc = snake[0]
    body = set(snake[:-1])
    length = len(snake)
    runs, tight, seen = [], [], []
    for action in ACTIONS:
        dr, dc = DIRECTIONS[(view.direction + TURN[action]) % 4]
        r, c = hr + dr, hc + dc
        run = 0
        while (run < RUN_CAP and 0 <= r < height and 0 <= c < width
               and (r, c) not in walls and (r, c) not in body):
            run += 1
            r += dr
            c += dc
        runs.append(run)
        if run == 0:
            tight.append(0)
            seen.append(0)
        else:
            tight.append(int(_room(view, (hr + dr, hc + dc), body, length) < length))
            seen.append(min(visit_levels, visits.get((hr + dr, hc + dc), 0)))
    ahead, right = _relative_food(view)
    return tuple(runs) + tuple(tight) + tuple(seen) + (ahead + 1, right + 1)


def _basic(view, memory=None):
    return basic_features(view)


def _smart_no_memory(view, memory=None):
    return smart_features(view, None)


def _smart_two_levels(view, memory=None):
    return smart_features(view, memory, 2)


FEATURES = {"basic": _basic, "relative": relative_features, "smart": smart_features,
            "smart_nomem": _smart_no_memory, "smart2": _smart_two_levels}


def state_key(state):
    """Turn a state tuple into a short text key for JSON."""
    return "".join(str(value) for value in state)


# ---------------------------------------------------------------- Q table

class QTable:
    """Q table in a dictionary: state key -> list of 3 action values."""

    def __init__(self, feature_name, alpha=0.1, gamma=0.9):
        self.feature_name = feature_name
        self.feature_fn = FEATURES[feature_name]
        self.alpha = alpha
        self.gamma = gamma
        self.q = {}

    def key(self, view, memory=None):
        return state_key(self.feature_fn(view, memory))

    def values(self, key):
        row = self.q.get(key)
        if row is None:
            row = self.q[key] = [0.0, 0.0, 0.0]
        return row

    def greedy(self, key, rng=None):
        """Give the best action. With rng, break ties at random."""
        row = self.q.get(key)
        if row is None:
            return rng.choice(ACTIONS) if rng else 0
        best = max(row)
        if rng is None:
            return row.index(best)
        return rng.choice([a for a in ACTIONS if row[a] == best])

    def update(self, key, action, reward, next_key, done):
        """Q(s,a) <- Q(s,a) + alpha * (r + gamma * max Q(s',a') - Q(s,a))."""
        row = self.values(key)
        target = reward if done else reward + self.gamma * max(self.values(next_key))
        row[action] += self.alpha * (target - row[action])

    def copy_q(self):
        return {key: list(row) for key, row in self.q.items()}


def save_tables(path, tables, meta):
    """Save one or more Q tables to a JSON file."""
    data = {"meta": meta,
            "tables": [{"features": t.feature_name,
                        "q": {k: [round(v, 4) for v in row] for k, row in sorted(t.q.items())}}
                       for t in tables]}
    Path(path).write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")


def load_tables(path=Q_TABLE_PATH):
    """Load the Q tables. The first table is the main table."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    tables = []
    for item in data["tables"]:
        table = QTable(item["features"])
        table.q = item["q"]
        tables.append(table)
    return tables, data.get("meta", {})


def make_policy(tables):
    """Make act(view) from learned tables.

    The policy reads the main table.
    If the main table does not have the state, the policy reads the next (smaller) table.
    All tables are learned. The policy has no hand-written rules.
    """
    memory = Memory()

    def act(view):
        memory.update(view)
        for table in tables:
            row = table.q.get(table.key(view, memory))
            if row is not None:
                return row.index(max(row))
        return 0
    return act


# ---------------------------------------------------------------- training

class Trainer:
    """Q-learning, one environment step for each call of step().

    live.py calls step() from the window loop. train.py calls it in a fast loop.
    The first table selects the actions. Other tables learn from the same steps.
    """

    def __init__(self, tables, maps, games, eps_start=1.0, eps_end=0.01, eps_decay_share=0.6,
                 shaping=0.0, seed=SEED):
        self.tables = tables
        self.maps = tuple(maps)
        self.games = games
        self.eps_start = eps_start
        self.eps_end = eps_end
        self.eps_decay_games = max(1, int(games * eps_decay_share))
        self.shaping = shaping
        self.rng = random.Random(seed)
        self.game = 0            # Number of finished games.
        self.scores = []         # Apples for each finished game.
        self.best = 0
        self.env = None
        self.map_name = None
        self.memory = Memory()
        self._start_game()

    @property
    def epsilon(self):
        share = min(1.0, self.game / self.eps_decay_games)
        return self.eps_start + (self.eps_end - self.eps_start) * share

    @property
    def finished(self):
        return self.game >= self.games

    def _start_game(self):
        self.map_name = self.maps[self.game % len(self.maps)]
        self.env = make_env(self.map_name, TRAIN_SEED_BASE + self.game)
        self.view = self.env.view()
        self.memory.reset()
        self.memory.update(self.view)
        self.keys = [table.key(self.view, self.memory) for table in self.tables]
        self.steps = 0

    def step(self):
        """Do one step. Return True when the step ends a game."""
        main = self.tables[0]
        if self.rng.random() < self.epsilon:
            action = self.rng.choice(ACTIONS)
        else:
            action = main.greedy(self.keys[0], self.rng)
        old_view = self.view
        view, reward, done = self.env.step(action)
        self.steps += 1
        if self.steps >= MAX_STEPS:
            done = True
        if self.shaping and not done and reward < 1 and old_view.food:
            # Extra training reward: a step toward the food is good, a step away is bad.
            (r0, c0), (r1, c1), (fr, fc) = old_view.snake[0], view.snake[0], old_view.food
            closer = (abs(r0 - fr) + abs(c0 - fc)) - (abs(r1 - fr) + abs(c1 - fc))
            reward += self.shaping if closer > 0 else -1.5 * self.shaping
        if not done:
            self.memory.update(view)
        next_keys = [table.key(view, self.memory) for table in self.tables]
        for table, key, next_key in zip(self.tables, self.keys, next_keys):
            table.update(key, action, reward, next_key, done)
        self.view, self.keys = view, next_keys
        if not done:
            return False
        self.scores.append(self.env.score)
        self.best = max(self.best, self.env.score)
        self.game += 1
        if not self.finished:
            self._start_game()
        return True

    def run(self, on_game=None):
        """Train until all games end. Call on_game(trainer) after each game."""
        while not self.finished:
            if self.step() and on_game:
                on_game(self)
        return self.scores


# ---------------------------------------------------------------- evaluation

def death_cause(env, view_before, action):
    """Name the reason of the end of a game: wall, body, loop or win."""
    if env.food is None:
        return "win"
    if env.hunger > len(env.free):
        return "loop"
    r, c = next_cell(view_before, action)
    if (not (0 <= r < env.height and 0 <= c < env.width)) or (r, c) in env.walls:
        return "wall"
    return "body"


def play_game(act, map_name, seed, record=False):
    """Play one game without learning.

    Return a dictionary: score, cause, cell (place of death) and frames (if record is set).
    """
    env = make_env(map_name, seed)
    frames = []
    cause, cell = "steps", env.snake[0]
    for _ in range(MAX_STEPS):
        view = env.view()
        if record:
            frames.append((view.snake, view.food))
        action = act(view)
        if env.step(action)[2]:
            cause = death_cause(env, view, action)
            cell = next_cell(view, action) if cause in ("wall", "body") else env.snake[0]
            break
    return {"score": env.score, "cause": cause, "cell": cell, "frames": frames}


def evaluate(act, map_name, seeds=EVAL_SEEDS):
    """Play the tournament games of one map. Return the list of game results."""
    return [play_game(act, map_name, seed) for seed in seeds]


def mean_score(results):
    return sum(result["score"] for result in results) / len(results)


def random_policy(seed=SEED):
    rng = random.Random(seed)
    return lambda view: rng.choice(ACTIONS)
