"""Find and follow a Hamiltonian cycle for a submitted map."""
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from snake_env import DIRECTIONS


def route_key(height, width, walls):
    wall_key = ";".join(f"{r},{c}" for r, c in sorted(walls))
    return f"{height}x{width}:{wall_key}"


def find_cycle(rows, seed=42, timeout=15.0):
    free = {(r, c) for r, row in enumerate(rows) for c, mark in enumerate(row)
            if mark != "#"}
    starts = [(r, c) for r, row in enumerate(rows) for c, mark in enumerate(row)
              if mark == "S"]
    if len(starts) != 1:
        raise ValueError("Kartei jābūt tieši vienam S")
    head = starts[0]
    route = [(head[0], head[1] - 2), (head[0], head[1] - 1), head]
    if any(cell not in free for cell in route):
        raise ValueError("Sākuma čūskai nav trīs brīvas šūnas")
    neighbors = {
        cell: tuple((cell[0] + dr, cell[1] + dc) for dr, dc in DIRECTIONS
                    if (cell[0] + dr, cell[1] + dc) in free)
        for cell in free
    }
    used = set(route)
    rng = random.Random(seed)
    deadline = time.monotonic() + timeout
    visited_nodes = 0

    def viable(current):
        remaining = free - used
        if not remaining:
            return route[0] in neighbors[current]
        if not (set(neighbors[route[0]]) & remaining):
            return False
        for cell in remaining:
            available = (sum(neighbor in remaining for neighbor in neighbors[cell])
                         + (current in neighbors[cell])
                         + (route[0] in neighbors[cell]))
            if available < 2:
                return False

        connected = remaining | {current, route[0]}
        reached, pending = {current}, [current]
        while pending:
            cell = pending.pop()
            for neighbor in neighbors[cell]:
                if neighbor in connected and neighbor not in reached:
                    reached.add(neighbor)
                    pending.append(neighbor)
        return len(reached) == len(connected)

    def search(current):
        nonlocal visited_nodes
        visited_nodes += 1
        if visited_nodes % 256 == 0 and time.monotonic() > deadline:
            raise TimeoutError("Hamiltona cikla meklēšanai pārsniegts laika limits")
        if len(route) == len(free):
            return route.copy() if route[0] in neighbors[current] else None
        candidates = [cell for cell in neighbors[current] if cell not in used]
        rng.shuffle(candidates)
        candidates.sort(key=lambda cell: sum(neighbor not in used
                                             for neighbor in neighbors[cell]))
        for cell in candidates:
            used.add(cell)
            route.append(cell)
            result = search(cell) if viable(cell) else None
            if result is not None:
                return result
            route.pop()
            used.remove(cell)
        return None

    cycle = search(route[-1])
    if cycle is None:
        raise ValueError("Šai kartei ar sākuma čūskas virzienu Hamiltona cikls nav atrasts")
    if len(cycle) != len(free) or set(cycle) != free:
        raise RuntimeError("Atrasts nederīgs Hamiltona cikls")
    return cycle


def cycle_action(view, cycle):
    """Choose the next edge of the cycle as a relative snake action."""
    head = view.snake[0]
    try:
        index = cycle.index(head)
    except ValueError:
        return None
    if any(cycle[(index - offset) % len(cycle)] != cell
           for offset, cell in enumerate(view.snake)):
        return None
    target = cycle[(index + 1) % len(cycle)]
    delta = target[0] - head[0], target[1] - head[1]
    try:
        direction = DIRECTIONS.index(delta)
    except ValueError:
        return None
    turn = (direction - view.direction) % 4
    return 0 if turn == 0 else 1 if turn == 1 else 2 if turn == 3 else None
