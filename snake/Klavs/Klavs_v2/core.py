"""Tabular Q-learning primitives for Klavs V2."""
import json
import random
from pathlib import Path

from snake_env import ACTIONS, DIRECTIONS, SnakeEnv, View, is_deadly, next_cell

MAX_RAY = 3
MAX_STEPS = 5000
ALPHA = 0.3
GAMMA = 0.97
TURN = (0, 1, -1)
FEATURE_SCHEMA = "local-rays-neighborhood-progress-visited-relative-food-safe"
LOCAL_RADIUS = 2


def _sign(value):
    return (value > 0) - (value < 0)


def legal_actions(view):
    return [
        action for action in ACTIONS
        if not is_deadly(view, next_cell(view, action))
    ]


def safe_actions(view):
    legal = legal_actions(view)
    with_continuation = []
    for action in legal:
        following_view = _view_after_action(view, action)
        if legal_actions(following_view):
            with_continuation.append(action)
    return with_continuation or legal or list(ACTIONS)


def _view_after_action(view, action):
    cell = next_cell(view, action)
    snake = (cell,) + (view.snake if cell == view.food else view.snake[:-1])
    direction = (view.direction + TURN[action]) % 4
    return View(view.height, view.width, view.walls, snake, view.food, direction)


class VisitMemory:
    """Track head revisits since the last apple; reset at each new game."""

    def __init__(self):
        self.visits = {}
        self.start_states = {}
        self.last_head = None
        self.last_food = None
        self.last_snake = None
        self.last_board = None

    def update(self, view):
        head = view.snake[0]
        board = (view.height, view.width, view.walls)
        start_state = self.start_states.setdefault(
            board, (view.snake, view.direction)
        )
        at_start = (
            self.last_head is not None
            and (view.snake, view.direction) == start_state
        )
        new_game = (
            self.last_head is None
            or board != self.last_board
            or at_start
            or abs(head[0] - self.last_head[0]) + abs(head[1] - self.last_head[1]) != 1
            or len(view.snake) < len(self.last_snake)
        )
        new_apple = self.last_head is not None and view.food != self.last_food
        if new_game or new_apple:
            self.visits.clear()
        self.visits[head] = self.visits.get(head, 0) + 1
        self.last_head = head
        self.last_food = view.food
        self.last_snake = view.snake
        self.last_board = board


def state_features(view, memory):
    """Encode local action safety, local room, revisits, and relative food."""
    head_row, head_column = view.snake[0]
    food_row, food_column = view.food or view.snake[0]
    current_food_distance = abs(food_row - head_row) + abs(food_column - head_column)
    local = []

    for action in ACTIONS:
        target = next_cell(view, action)
        grows = target == view.food
        body = set(view.snake if grows else view.snake[:-1])
        blocked = set(view.walls) | body
        direction = DIRECTIONS[(view.direction + TURN[action]) % 4]

        ray = 0
        row, column = target
        for _ in range(MAX_RAY):
            cell = (row, column)
            if not (0 <= row < view.height and 0 <= column < view.width):
                break
            if cell in blocked:
                break
            ray += 1
            row += direction[0]
            column += direction[1]

        local_space = 0
        for row_offset in range(-LOCAL_RADIUS, LOCAL_RADIUS + 1):
            for column_offset in range(-LOCAL_RADIUS, LOCAL_RADIUS + 1):
                if abs(row_offset) + abs(column_offset) > LOCAL_RADIUS:
                    continue
                row = target[0] + row_offset
                column = target[1] + column_offset
                if (
                    0 <= row < view.height
                    and 0 <= column < view.width
                    and (row, column) not in blocked
                ):
                    local_space += 1
        local_space = min(3, local_space // 4)
        next_food_distance = (
            abs(food_row - target[0]) + abs(food_column - target[1])
        )
        food_progress = _sign(current_food_distance - next_food_distance) + 1
        revisits = int(memory.visits.get(target, 0) > 0)
        local.extend((ray, local_space, food_progress, revisits))

    dr = food_row - head_row
    dc = food_column - head_column
    forward_row, forward_column = DIRECTIONS[view.direction]
    right_row, right_column = DIRECTIONS[(view.direction + 1) % 4]
    ahead = _sign(dr * forward_row + dc * forward_column)
    right = _sign(dr * right_row + dc * right_column)
    return tuple(local + [ahead + 1, right + 1])


def _row(table, state):
    return table.get(state, (0.0, 0.0, 0.0))


def _greedy_action(state, actions, q_table):
    actions = actions or ACTIONS
    values = _row(q_table, state)
    best = max(values[action] for action in actions)
    tied = [action for action in actions if values[action] == best]
    tie_key = sum((index + 1) * value for index, value in enumerate(state))
    return tied[tie_key % len(tied)]


def make_policy(q_table):
    memory = VisitMemory()

    def act(view):
        memory.update(view)
        state = state_features(view, memory)
        return _greedy_action(state, safe_actions(view), q_table)

    return act


class QTrainer:
    """Incremental Q-learning trainer shared by CLI and live demo."""

    def __init__(self, q_table=None, seed=42, alpha=ALPHA, gamma=GAMMA):
        self.q_table = q_table if q_table is not None else {}
        self.rng = random.Random(seed)
        self.alpha = alpha
        self.gamma = gamma
        self.start_episode("karte_1", seed)

    def start_episode(self, map_name, seed):
        self.env = SnakeEnv(map_name, seed)
        self.view = self.env.view()
        self.memory = VisitMemory()
        self.memory.update(self.view)
        self.steps = 0
        self.finished = False
        self.cause = None

    def step(self, epsilon):
        if self.finished:
            raise RuntimeError("Episode is finished; call start_episode first.")
        state = state_features(self.view, self.memory)
        actions = safe_actions(self.view)
        choices = actions or ACTIONS
        if self.rng.random() < epsilon:
            action = self.rng.choice(choices)
        else:
            action = _greedy_action(state, choices, self.q_table)

        previous_view = self.view
        next_view, reward, done = self.env.step(action)
        self.steps += 1
        if not done and self.steps >= MAX_STEPS:
            done = True
            self.cause = "step_limit"
        elif done:
            self.cause = _death_cause(self.env, previous_view, action)

        reward = shaped_reward(previous_view, next_view, reward, done)
        next_actions = []
        if not done:
            self.memory.update(next_view)
            next_actions = safe_actions(next_view)
        terminal = done or not next_actions
        next_state = state_features(next_view, self.memory)

        current = self.q_table.setdefault(state, [0.0, 0.0, 0.0])
        if terminal:
            target = reward
        else:
            next_best = max(
                next_actions,
                key=lambda candidate: _row(self.q_table, next_state)[candidate],
            )
            target = reward + self.gamma * _row(self.q_table, next_state)[next_best]
        current[action] += self.alpha * (target - current[action])

        self.view = next_view
        self.finished = done
        return done


def shaped_reward(view, next_view, reward, done):
    if done:
        if reward > 0 and next_view.food is None:
            return 500.0
        return reward
    if reward > 0:
        return 12.0
    if next_view.food is None:
        return reward
    old_distance = (
        abs(view.snake[0][0] - view.food[0])
        + abs(view.snake[0][1] - view.food[1])
    )
    new_distance = (
        abs(next_view.snake[0][0] - next_view.food[0])
        + abs(next_view.snake[0][1] - next_view.food[1])
    )
    if new_distance < old_distance:
        return 1.0
    if new_distance > old_distance:
        return -0.25
    return -0.02


def _death_cause(env, view, action):
    if env.food is None:
        return "win"
    if env.hunger > len(env.free):
        return "loop"
    row, column = next_cell(view, action)
    if not (0 <= row < env.height and 0 <= column < env.width) or (row, column) in env.walls:
        return "wall"
    return "body"


def play_game(q_table, map_name, seed):
    env = SnakeEnv(map_name, seed)
    policy = make_policy(q_table)
    for _ in range(MAX_STEPS):
        view = env.view()
        action = policy(view)
        _, _, done = env.step(action)
        if done:
            return {
                "score": env.score,
                "cause": _death_cause(env, view, action),
                "cell": next_cell(view, action),
            }
    return {"score": env.score, "cause": "step_limit", "cell": env.snake[0]}


def copy_table(table):
    return {state: list(values) for state, values in table.items()}


def save_model(path, q_table, metadata):
    def serialized(table):
        return {
            ",".join(str(value) for value in state): [round(value, 6) for value in row]
            for state, row in table.items()
        }

    payload = {
        "version": 3,
        "features": FEATURE_SCHEMA,
        "metadata": metadata,
        "q": serialized(q_table),
    }
    Path(path).write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")


def load_model(path):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("version") != 3:
        raise ValueError(f"Unsupported V2 model version: {payload.get('version')!r}")
    if payload.get("features") != FEATURE_SCHEMA:
        raise ValueError("Q-table feature schema does not match the V2 agent.")

    def deserialize(table):
        return {
            tuple(int(value) for value in key.split(",")): row
            for key, row in table.items()
        }

    return deserialize(payload["q"]), payload.get("metadata", {})
