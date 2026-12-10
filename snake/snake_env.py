"""Čūskas spēles vide. Kopīga visiem, to nemaina.

    env = SnakeEnv("karte_2", seed=42)
    view = env.reset()
    view, reward, done = env.step(STRAIGHT)

Tikai Python standarta bibliotēka.
"""
import random
from dataclasses import dataclass
from pathlib import Path

SEED = 42
MAPS_DIR = Path(__file__).resolve().parent / "maps"

# Darbības ir relatīvas pret čūskas kustības virzienu
STRAIGHT, RIGHT, LEFT = 0, 1, 2
ACTIONS = (STRAIGHT, RIGHT, LEFT)

# Virzieni (rinda, kolonna) pulksteņrādītāja secībā
DIRECTIONS = ((-1, 0), (0, 1), (1, 0), (0, -1))  # augšup, pa labi, lejup, pa kreisi

REWARD_FOOD = 10.0
REWARD_DEATH = -10.0
REWARD_STEP = -0.01


@dataclass(frozen=True)
class View:
    """Viss, ko čūska redz. Nemaināms."""
    height: int
    width: int
    walls: frozenset   # {(rinda, kolonna), ...}
    snake: tuple       # ((rinda, kolonna), ...), galva ir pirmā
    food: tuple        # (rinda, kolonna) vai None, ja laukums ir pilns
    direction: int     # indekss sarakstā DIRECTIONS


def map_names():
    return sorted(path.stem for path in MAPS_DIR.glob("*.txt"))


def load_map(name):
    """Nolasa karti: # siena, . brīvs, S čūskas galvas sākums (čūska skatās pa labi)."""
    path = MAPS_DIR / f"{name}.txt"
    rows = path.read_text(encoding="utf-8").split()
    if not rows or len({len(row) for row in rows}) != 1:
        raise ValueError(f"{path.name}: visām rindām jābūt vienāda garuma")
    cells = {(r, c): mark for r, row in enumerate(rows) for c, mark in enumerate(row)}
    if set(cells.values()) - set("#.S"):
        raise ValueError(f"{path.name}: atļauti tikai simboli # . S")
    starts = [cell for cell, mark in cells.items() if mark == "S"]
    if len(starts) != 1:
        raise ValueError(f"{path.name}: jābūt tieši vienam S")
    walls = frozenset(cell for cell, mark in cells.items() if mark == "#")
    r, c = starts[0]
    body = ((r, c), (r, c - 1), (r, c - 2))
    if any(cell not in cells or cell in walls for cell in body):
        raise ValueError(f"{path.name}: pa kreisi no S vajag 2 brīvas šūnas")
    return len(rows), len(rows[0]), walls, body


def next_cell(view, action):
    """Šūna, kurā galva nonāktu pēc darbības."""
    turn = {STRAIGHT: 0, RIGHT: 1, LEFT: -1}[action]
    dr, dc = DIRECTIONS[(view.direction + turn) % 4]
    return view.snake[0][0] + dr, view.snake[0][1] + dc


def is_deadly(view, cell):
    """Vai šūnā ir siena, kartes mala vai čūskas ķermenis (aste pavirzīsies, tā nav bīstama)."""
    r, c = cell
    return (not (0 <= r < view.height and 0 <= c < view.width)
            or cell in view.walls or cell in view.snake[:-1])


def basic_features(view):
    """11 jā/nē pazīmes: 3 briesmas, 4 virzieni, 4 ābola puses."""
    (hr, hc), (fr, fc) = view.snake[0], view.food or view.snake[0]
    danger = [is_deadly(view, next_cell(view, action)) for action in ACTIONS]
    heading = [view.direction == i for i in range(4)]
    food = [fr < hr, fc > hc, fr > hr, fc < hc]
    return tuple(int(x) for x in danger + heading + food)


class SnakeEnv:
    def __init__(self, map_name="karte_1", seed=SEED):
        self.height, self.width, self.walls, self.start = load_map(map_name)
        self.rng = random.Random(seed)
        self.free = [(r, c) for r in range(self.height) for c in range(self.width)
                     if (r, c) not in self.walls]
        self.reset()

    def reset(self):
        self.snake = list(self.start)
        self.direction = 1
        self.score = 0          # apēstie āboli
        self.hunger = 0         # soļi kopš pēdējā ābola
        self.done = False
        self._place_food()
        return self.view()

    def view(self):
        return View(self.height, self.width, self.walls, tuple(self.snake), self.food, self.direction)

    def _place_food(self):
        body = set(self.snake)
        empty = [cell for cell in self.free if cell not in body]
        self.food = self.rng.choice(empty) if empty else None

    def step(self, action):
        """Veic darbību. Atgriež (view, reward, done)."""
        if self.done:
            raise RuntimeError("Spēle beigusies, izsauc reset()")
        if action not in ACTIONS:
            raise ValueError(f"nederīga darbība: {action!r}")
        view = self.view()
        head = next_cell(view, action)
        self.direction = DIRECTIONS.index((head[0] - self.snake[0][0], head[1] - self.snake[0][1]))
        if is_deadly(view, head):
            self.done = True
            return self.view(), REWARD_DEATH, True

        self.snake.insert(0, head)
        if head == self.food:
            self.score += 1
            self.hunger = 0
            self._place_food()
            self.done = self.food is None   # laukums pilns: uzvara
            return self.view(), REWARD_FOOD, self.done

        self.snake.pop()
        self.hunger += 1
        if self.hunger > len(self.free):    # riņķo bez ābola: bada nāve
            self.done = True
            return self.view(), REWARD_DEATH, True
        return self.view(), REWARD_STEP, False
