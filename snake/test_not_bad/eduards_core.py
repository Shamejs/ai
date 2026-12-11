"""Kopīgais kods: kartes, pazīmes, Q tabulas aģents un viena soļa mācīšanās.

Lieto live.py, train.py un agent.py. Tikai Python standarta bibliotēka.
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snake_env import (ACTIONS, REWARD_DEATH, SEED, SnakeEnv, basic_features,  # noqa: E402
                       is_deadly, map_names, next_cell)

OWN_MAP = "mana_karte"
OWN_MAP_PATH = HERE / "karte.txt"
Q_PATH = HERE / "q_table.json"
ACTION_NAMES = ("Taisni", "Pa labi", "Pa kreisi")
TRAIN_SEED0 = 1000      # treniņa spēles: 1000, 1001, ... (turnīrs lieto 42–61)
VALID_SEEDS = range(500, 520)
TOURNAMENT_SEEDS = range(SEED, SEED + 20)


# ---------- kartes ----------

def all_maps():
    return map_names() + [OWN_MAP]


def _load_own_map():
    """Tā pati loģika kā snake_env.load_map, bet fails ir šajā mapē."""
    rows = OWN_MAP_PATH.read_text(encoding="utf-8").split()
    cells = {(r, c): mark for r, row in enumerate(rows) for c, mark in enumerate(row)}
    walls = frozenset(cell for cell, mark in cells.items() if mark == "#")
    (r, c), = [cell for cell, mark in cells.items() if mark == "S"]
    return len(rows), len(rows[0]), walls, ((r, c), (r, c - 1), (r, c - 2))


class OwnMapEnv(SnakeEnv):
    def __init__(self, seed=SEED):
        self.height, self.width, self.walls, self.start = _load_own_map()
        self.rng = random.Random(seed)
        self.free = [(r, c) for r in range(self.height) for c in range(self.width)
                     if (r, c) not in self.walls]
        self.reset()


def make_env(map_name, seed):
    return OwnMapEnv(seed) if map_name == OWN_MAP else SnakeEnv(map_name, seed)


# ---------- pazīmes ----------

BASIC_LABELS = ("Briesmas taisni", "Briesmas pa labi", "Briesmas pa kreisi",
                "Iet augšup", "Iet pa labi", "Iet lejup", "Iet pa kreisi",
                "Ābols augšā", "Ābols pa labi", "Ābols lejā", "Ābols pa kreisi")
TRAP_LABELS = ("Strupceļš taisni", "Strupceļš pa labi", "Strupceļš pa kreisi")


def _reachable(view, start, limit):
    """Cik brīvu šūnu var sasniegt no start (apstājas pie limit). Tā ir pazīme, nevis ceļa meklēšana."""
    blocked = set(view.walls) | set(view.snake[:-1])
    blocked.add(start)
    stack, seen = [start], 1
    while stack and seen < limit:
        r, c = stack.pop()
        for cell in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if (cell not in blocked and 0 <= cell[0] < view.height
                    and 0 <= cell[1] < view.width):
                blocked.add(cell)
                stack.append(cell)
                seen += 1
    return seen


def trap_features(view):
    """Katrai darbībai: 1, ja pēc tās čūskai paliek mazāk vietas nekā tās garums."""
    out = []
    for action in ACTIONS:
        cell = next_cell(view, action)
        if is_deadly(view, cell):
            out.append(0)            # to jau saka "briesmas"
        else:
            out.append(int(_reachable(view, cell, len(view.snake)) < len(view.snake)))
    return tuple(out)


def extended_features(view):
    return basic_features(view) + trap_features(view)


FEATURES = {
    "basic": (basic_features, BASIC_LABELS),
    "extended": (extended_features, BASIC_LABELS + TRAP_LABELS),
}


def state_key(bits):
    return "".join(map(str, bits))


# ---------- aģents ----------

class QAgent:
    def __init__(self, features="basic", alpha=0.1, gamma=0.9, eps_start=1.0,
                 eps_min=0.01, eps_decay=0.995, seed=SEED):
        self.features = features
        self.alpha, self.gamma = alpha, gamma
        self.eps, self.eps_min, self.eps_decay = eps_start, eps_min, eps_decay
        self.q = {}
        self.rng = random.Random(seed)

    def state(self, view):
        return state_key(FEATURES[self.features][0](view))

    def values(self, s):
        return self.q.get(s, [0.0, 0.0, 0.0])

    def choose(self, s, greedy=False):
        """Atgriež (darbība, vai_tā_bija_nejauša)."""
        if not greedy and self.rng.random() < self.eps:
            return self.rng.choice(ACTIONS), True
        q = self.values(s)
        return max(ACTIONS, key=lambda a: q[a]), False

    def update(self, s, a, r, s2, done):
        """Q(s,a) ← Q(s,a) + α·(r + γ·max Q(s',a') − Q(s,a)). Atgriež (vecā, jaunā, mērķis)."""
        q = self.q.setdefault(s, [0.0, 0.0, 0.0])
        target = r if done else r + self.gamma * max(self.values(s2))
        old = q[a]
        q[a] = old + self.alpha * (target - old)
        return old, q[a], target

    def end_game(self):
        self.eps = max(self.eps_min, self.eps * self.eps_decay)

    def to_json(self):
        return {"features": self.features, "alpha": self.alpha, "gamma": self.gamma,
                "q": self.q}

    def save(self, path=Q_PATH):
        Path(path).write_text(json.dumps(self.to_json(), separators=(",", ":")), encoding="utf-8")

    @classmethod
    def load(cls, path=Q_PATH):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        agent = cls(data["features"], data["alpha"], data["gamma"], eps_start=0.0, eps_min=0.0)
        agent.q = {k: list(v) for k, v in data["q"].items()}
        return agent


# ---------- viena spēle soli pa solim ----------

def death_cause(view, action, hunger_death):
    if hunger_death:
        return "riņķošana"
    cell = next_cell(view, action)
    r, c = cell
    if not (0 <= r < view.height and 0 <= c < view.width) or cell in view.walls:
        return "siena"
    return "ķermenis"


def shaped_reward(view, view2, r, done):
    """Treniņa atalgojums E6: +0,1 tuvāk ābolam, −0,1 tālāk (turnīrā neietekmē)."""
    if done or r > 0 or view.food is None:
        return r
    dist = lambda v: abs(v.snake[0][0] - v.food[0]) + abs(v.snake[0][1] - v.food[1])  # noqa: E731
    return r + (0.1 if dist(view2) < dist(view) else -0.1)


class Game:
    """Viena spēle, ko var spēlēt pa vienam solim. Mācās, ja learn=True."""

    def __init__(self, agent, map_name, seed, learn=True, greedy=False, shaping=False):
        self.agent, self.map_name, self.learn, self.greedy = agent, map_name, learn, greedy
        self.shaping = shaping
        self.env = make_env(map_name, seed)
        self.view = self.env.view()
        self.s = agent.state(self.view)
        self.steps = 0
        self.done = False
        self.cause = None          # "siena", "ķermenis", "riņķošana", "uzvara"
        self.death_cell = None
        self.last = None           # pēdējā soļa informācija attēlošanai

    def step(self):
        agent, view, s = self.agent, self.view, self.s
        q_before = list(agent.values(s))
        a, explored = agent.choose(s, self.greedy)
        view2, r, done = self.env.step(a)
        s2 = None if done else agent.state(view2)
        upd = None
        if self.learn:
            reward = shaped_reward(view, view2, r, done) if self.shaping else r
            upd = agent.update(s, a, reward, s2, done)
        self.steps += 1
        if done:
            self.done = True
            if r == REWARD_DEATH:
                hunger = not is_deadly(view, next_cell(view, a))
                self.cause = death_cause(view, a, hunger)
                self.death_cell = view.snake[0] if hunger else next_cell(view, a)
            else:
                self.cause = "uzvara"
        self.last = {"state": s, "q": q_before, "action": a, "explored": explored,
                     "reward": r, "update": upd}
        self.view, self.s = view2, s2
        return r, done

    def play(self, max_steps=20000):
        while not self.done and self.steps < max_steps:
            self.step()
        return self.env.score


def evaluate(agent, map_name, seeds):
    """Spēlē bez mācīšanās un bez izpētes. Atgriež sarakstu ar (āboli, nāves iemesls, nāves šūna)."""
    out = []
    for seed in seeds:
        game = Game(agent, map_name, seed, learn=False, greedy=True)
        game.play()
        out.append((game.env.score, game.cause, game.death_cell))
    return out
