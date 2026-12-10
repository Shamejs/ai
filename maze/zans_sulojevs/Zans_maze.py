"""Maze solver with four search algorithms and a Tkinter window.

Run "python Zans_maze.py" to open the window.
Run "python Zans_maze.py --text" to print the comparison table and exit.

The first part of this file has no Tkinter code. Tests can import it.
"""

from __future__ import annotations

import argparse
import heapq
import sys
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import ttk
except ImportError:  # The search logic works without Tkinter.
    tk = None
    ttk = None


# ---------------------------------------------------------------------------
# Map format
# ---------------------------------------------------------------------------

# The program folder is maze/zans_sulojevs. The maps are one level up.
MAZE_DIR = Path(__file__).resolve().parent.parent

WALL_MARKS = "#X1"
OPEN_MARKS = " .0"
START_MARKS = "AS"
GOAL_MARKS = "BEG"
MAX_FILE_BYTES = 4_000_000


class MazeError(ValueError):
    """Tell the user why a text is not a valid maze map."""


class Maze:
    """Hold one validated map.

    The public data uses (row, column) pairs.
    The search uses a flat grid with a wall frame around the map.
    The frame removes all border checks from the search loops.
    """

    def __init__(self, name, grid, start, goal, notes=(), path=None):
        self.name = name
        self.path = path
        self.grid = grid
        self.rows = len(grid)
        self.cols = len(grid[0])
        self.start = start
        self.goal = goal
        self.notes = list(notes)
        self.open_count = sum(len(line) - line.count("#") for line in grid)
        self._stride = self.cols + 2
        self._cells = bytearray([1]) * (self._stride * (self.rows + 2))
        for row, line in enumerate(grid):
            offset = (row + 1) * self._stride + 1
            for col, mark in enumerate(line):
                if mark != "#":
                    self._cells[offset + col] = 0
        self._start_index = self._index(start)
        self._goal_index = self._index(goal)

    def _index(self, point):
        """Change a (row, column) pair to an index in the framed grid."""
        return (point[0] + 1) * self._stride + point[1] + 1

    def _point(self, index):
        """Change an index in the framed grid to a (row, column) pair."""
        row, col = divmod(index, self._stride)
        return row - 1, col - 1

    def is_wall(self, row, col):
        """Return True for a wall and for each cell outside the map."""
        if 0 <= row < self.rows and 0 <= col < self.cols:
            return self.grid[row][col] == "#"
        return True

    def to_text(self):
        """Return the map in the common course format."""
        return "\n".join(self.grid) + "\n"


def parse_maze(text, name="karte", path=None):
    """Make a Maze from text. Raise MazeError if the text is not a map."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    while lines and lines[-1] == "":
        lines.pop()
    while lines and lines[0] == "":
        lines.pop(0)
    if not lines:
        raise MazeError("fails ir tukšs")

    width = max(len(line) for line in lines)
    grid = []
    starts = []
    goals = []
    padded_rows = 0
    for row, line in enumerate(lines):
        marks = []
        for col, raw_mark in enumerate(line):
            mark = raw_mark.upper()
            if mark in WALL_MARKS:
                marks.append("#")
            elif mark in OPEN_MARKS:
                marks.append(" ")
            elif mark in START_MARKS:
                marks.append("A")
                starts.append((row, col))
            elif mark in GOAL_MARKS:
                marks.append("B")
                goals.append((row, col))
            else:
                shown = raw_mark if raw_mark.isprintable() else f"U+{ord(raw_mark):04X}"
                raise MazeError(
                    f'nav labirinta karte: neatpazīts simbols "{shown}" '
                    f"({row + 1}. rinda, {col + 1}. kolonna)"
                )
        if len(marks) < width:
            padded_rows += 1
            marks.extend("#" * (width - len(marks)))
        grid.append("".join(marks))

    if not starts:
        raise MazeError("nav sākuma (A vai S)")
    if len(starts) > 1:
        raise MazeError(f"sākumu (A vai S) skaits ir {len(starts)}, jābūt tieši vienam")
    if not goals:
        raise MazeError("nav mērķa (B, E vai G)")
    if len(goals) > 1:
        raise MazeError(f"mērķu (B, E vai G) skaits ir {len(goals)}, jābūt tieši vienam")

    notes = []
    if padded_rows:
        notes.append(f"īsās rindas papildinātas ar sienām: {padded_rows}")
    return Maze(name, grid, starts[0], goals[0], notes, path)


def load_maze(path):
    """Read one file and make a Maze. Raise MazeError with a clear reason."""
    path = Path(path)
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise MazeError("fails ir par lielu")
        data = path.read_bytes()
    except OSError as error:
        raise MazeError(f"failu nevar nolasīt: {error}") from error
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    return parse_maze(text, path.name, path)


def find_maps(folder=None):
    """Find all maps in the folder.

    Return a list of valid maps and a list of (file name, reason) pairs.
    The file content decides if a ".txt" file is a map. The name does not.
    """
    folder = Path(folder) if folder is not None else MAZE_DIR
    maps = []
    skipped = []
    try:
        files = sorted(folder.iterdir(), key=lambda item: item.name.casefold())
    except OSError as error:
        return maps, [(str(folder), f"mapi nevar nolasīt: {error}")]
    for path in files:
        if not path.is_file() or path.suffix.lower() != ".txt":
            continue
        try:
            maps.append(load_maze(path))
        except MazeError as error:
            skipped.append((path.name, str(error)))
    return maps, skipped


# ---------------------------------------------------------------------------
# Search algorithms
# ---------------------------------------------------------------------------
# Each search function gets the framed grid, the row stride, the start index
# and the goal index. It returns the path and the visit order as index lists.
# A cell is "visited" when the algorithm takes it from the frontier.
# The neighbor order is the same for all algorithms: up, right, down, left.


def _trace(parent, start, goal):
    """Follow the parent links from the goal back to the start."""
    path = [goal]
    while path[-1] != start:
        path.append(parent[path[-1]])
    path.reverse()
    return path


def _bfs(cells, stride, start, goal):
    """Breadth-first search. It finds a shortest path."""
    parent = [-1] * len(cells)
    parent[start] = start
    order = []
    queue = deque([start])
    steps = (-stride, 1, stride, -1)
    while queue:
        cell = queue.popleft()
        order.append(cell)
        if cell == goal:
            return _trace(parent, start, goal), order
        for step in steps:
            neighbor = cell + step
            if not cells[neighbor] and parent[neighbor] < 0:
                parent[neighbor] = cell
                queue.append(neighbor)
    return [], order


def _dfs(cells, stride, start, goal):
    """Depth-first search. It finds a path, but the path can be long."""
    parent = [-1] * len(cells)
    order = []
    stack = [(start, start)]
    # The stack gives back the last item first, so the order is reversed here.
    steps = (-1, stride, 1, -stride)
    while stack:
        cell, came_from = stack.pop()
        if parent[cell] >= 0:
            continue
        parent[cell] = came_from
        order.append(cell)
        if cell == goal:
            return _trace(parent, start, goal), order
        for step in steps:
            neighbor = cell + step
            if not cells[neighbor] and parent[neighbor] < 0:
                stack.append((neighbor, cell))
    return [], order


def _astar(cells, stride, start, goal):
    """A* search with the Manhattan distance. It finds a shortest path."""
    goal_row, goal_col = divmod(goal, stride)

    def estimate(cell):
        row, col = divmod(cell, stride)
        return abs(row - goal_row) + abs(col - goal_col)

    parent = [-1] * len(cells)
    parent[start] = start
    cost = [-1] * len(cells)
    cost[start] = 0
    closed = bytearray(len(cells))
    order = []
    first = estimate(start)
    # A heap item is (cost + estimate, estimate, cell).
    # If two items have the same sum, the item nearer to the goal goes first.
    heap = [(first, first, start)]
    steps = (-stride, 1, stride, -1)
    while heap:
        cell = heapq.heappop(heap)[2]
        if closed[cell]:
            continue
        closed[cell] = 1
        order.append(cell)
        if cell == goal:
            return _trace(parent, start, goal), order
        new_cost = cost[cell] + 1
        for step in steps:
            neighbor = cell + step
            if cells[neighbor] or closed[neighbor]:
                continue
            if cost[neighbor] < 0 or new_cost < cost[neighbor]:
                cost[neighbor] = new_cost
                parent[neighbor] = cell
                distance = estimate(neighbor)
                heapq.heappush(heap, (new_cost + distance, distance, neighbor))
    return [], order


def _greedy(cells, stride, start, goal):
    """Greedy best-first search. It uses only the distance to the goal."""
    goal_row, goal_col = divmod(goal, stride)

    def estimate(cell):
        row, col = divmod(cell, stride)
        return abs(row - goal_row) + abs(col - goal_col)

    parent = [-1] * len(cells)
    parent[start] = start
    order = []
    # A heap item is (estimate, age, cell). The newest item wins a tie.
    heap = [(estimate(start), 0, start)]
    age = 0
    steps = (-stride, 1, stride, -1)
    while heap:
        cell = heapq.heappop(heap)[2]
        order.append(cell)
        if cell == goal:
            return _trace(parent, start, goal), order
        for step in steps:
            neighbor = cell + step
            if not cells[neighbor] and parent[neighbor] < 0:
                parent[neighbor] = cell
                age -= 1
                heapq.heappush(heap, (estimate(neighbor), age, neighbor))
    return [], order


@dataclass(frozen=True)
class Algorithm:
    """Describe one search algorithm for the logic and for the window."""

    key: str
    label: str
    function: object
    hint: str


ALGORITHMS = {
    "bfs": Algorithm(
        "bfs", "BFS", _bfs,
        "Meklē pa slāņiem visos virzienos. Vienmēr atrod īsāko ceļu.",
    ),
    "dfs": Algorithm(
        "dfs", "DFS", _dfs,
        "Iet dziļumā līdz strupceļam. Ceļš var būt garš.",
    ),
    "astar": Algorithm(
        "astar", "A*", _astar,
        "Skaita soļus un Manhetenas attālumu līdz mērķim. Atrod īsāko ceļu.",
    ),
    "greedy": Algorithm(
        "greedy", "Greedy", _greedy,
        "Skatās tikai attālumu līdz mērķim. Ātrs, bet ceļš var būt garāks.",
    ),
}


@dataclass
class SearchResult:
    """Hold the result of one algorithm on one map."""

    algorithm: str
    found: bool
    path: list  # (row, column) pairs from start to goal. Empty if no path.
    visited: list  # (row, column) pairs in visit order.
    time_ms: float
    runs: int = 1

    @property
    def steps(self):
        """Return the path length in steps, or None if there is no path."""
        return len(self.path) - 1 if self.found else None

    @property
    def visited_count(self):
        return len(self.visited)


def solve(maze, key, max_runs=7, budget_s=0.1):
    """Run one algorithm on one map and measure the time.

    The function repeats the search and keeps the best time.
    It stops after max_runs runs or when the runs use the time budget.
    Thus a small map gets several runs and a large map gets few runs.
    """
    function = ALGORITHMS[key].function
    arguments = (maze._cells, maze._stride, maze._start_index, maze._goal_index)
    best = None
    spent = 0.0
    runs = 0
    path = order = []
    while runs < max(1, max_runs):
        started = time.perf_counter()
        path, order = function(*arguments)
        elapsed = time.perf_counter() - started
        runs += 1
        spent += elapsed
        best = elapsed if best is None else min(best, elapsed)
        if spent >= budget_s:
            break
    return SearchResult(
        algorithm=key,
        found=bool(path),
        path=[maze._point(index) for index in path],
        visited=[maze._point(index) for index in order],
        time_ms=best * 1000.0,
        runs=runs,
    )


def compare(maze, max_runs=7, budget_s=0.1):
    """Run all algorithms on one map. Return a dictionary of results."""
    return {key: solve(maze, key, max_runs, budget_s) for key in ALGORITHMS}


def totals(all_results):
    """Add the results of each algorithm for all maps.

    Return a dictionary: key -> (shortest path count, steps, visited, time).
    """
    summary = {}
    for key in ALGORITHMS:
        shortest = steps = visited = 0
        time_ms = 0.0
        for results in all_results:
            result = results[key]
            best = results["bfs"].steps
            visited += result.visited_count
            time_ms += result.time_ms
            if result.found:
                steps += result.steps
                if result.steps == best:
                    shortest += 1
        summary[key] = (shortest, steps, visited, time_ms)
    return summary


# ---------------------------------------------------------------------------
# Text mode
# ---------------------------------------------------------------------------


def _table(header, rows, right_from=1):
    """Format a text table. Columns from right_from are right-aligned."""
    widths = [len(title) for title in header]
    for row in rows:
        for column, value in enumerate(row):
            widths[column] = max(widths[column], len(value))
    lines = []
    for row in [header, ["-" * width for width in widths]] + rows:
        parts = []
        for column, value in enumerate(row):
            if column >= right_from:
                parts.append(value.rjust(widths[column]))
            else:
                parts.append(value.ljust(widths[column]))
        lines.append("  ".join(parts).rstrip())
    return lines


def _number(value):
    """Format a count. Show a dash if there is no value."""
    return "-" if value is None else str(value)


def format_report(maps, skipped, all_results, folder=None):
    """Return the comparison of all maps as text for the terminal."""
    lines = ["Labirintu algoritmu salīdzinājums"]
    if folder is not None:
        lines.append(f"Mape: {folder}")
    lines.append(f"Derīgas kartes: {len(maps)}. Izlaisti faili: {len(skipped)}.")
    lines.append("")

    rows = []
    for maze, results in zip(maps, all_results):
        for position, key in enumerate(ALGORITHMS):
            result = results[key]
            rows.append([
                maze.name if position == 0 else "",
                f"{maze.rows}x{maze.cols}" if position == 0 else "",
                ALGORITHMS[key].label,
                _number(result.steps),
                str(result.visited_count),
                f"{result.time_ms:.3f}",
            ])
    header = ["Karte", "Izmērs", "Algoritms", "Ceļš (soļi)", "Apmeklētās šūnas", "Laiks (ms)"]
    lines.extend(_table(header, rows, right_from=3))
    lines.append("")

    lines.append("Kopā visām kartēm")
    rows = []
    for key, (shortest, steps, visited, time_ms) in totals(all_results).items():
        rows.append([
            ALGORITHMS[key].label,
            f"{shortest} no {len(maps)}",
            str(steps),
            str(visited),
            f"{time_ms:.3f}",
        ])
    header = ["Algoritms", "Īsākais ceļš", "Soļi kopā", "Apmeklēts kopā", "Laiks kopā (ms)"]
    lines.extend(_table(header, rows))

    notes = [(maze.name, note) for maze in maps for note in maze.notes]
    if notes:
        lines.append("")
        lines.append("Piezīmes par kartēm")
        lines.extend(f"  {name}: {note}" for name, note in notes)
    if skipped:
        lines.append("")
        lines.append("Izlaistie faili")
        lines.extend(f"  {name}: {reason}" for name, reason in skipped)
    lines.append("")
    lines.append("Ceļš = soļu skaits no A līdz B. Laiks = labākais no vairākiem mērījumiem.")
    return "\n".join(lines)


def prepare_output():
    """Do not stop if the terminal cannot show a Latvian letter."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")


def run_text(folder=None):
    """Print the comparison of all maps. Return the process exit code."""
    prepare_output()
    folder = Path(folder) if folder is not None else MAZE_DIR
    maps, skipped = find_maps(folder)
    all_results = [compare(maze) for maze in maps]
    print(format_report(maps, skipped, all_results, folder))
    return 0 if maps else 1


# ---------------------------------------------------------------------------
# Window: design tokens
# ---------------------------------------------------------------------------
# All colors are in this dictionary. No other code has a color value.
# The values come from the tool UI guide (dark theme and light theme).

THEMES = {
    "dark": {
        "bg": "#111214",
        "stage": "#0d0e10",
        "panel": "#16171a",
        "raised": "#1d1e22",
        "raised-2": "#24252a",
        "line": "#26272c",
        "line-strong": "#33343a",
        "text": "#e6e6e9",
        "text-2": "#b4b5bc",
        "muted": "#84868f",
        "faint": "#5d5f68",
        "accent": "#8f80f5",
        "accent-strong": "#a395ff",
        "accent-ink": "#0f0d1f",
        "accent-soft-alpha": 0.16,
        "ok": "#5fc48a",
        "warn": "#e3b55b",
        "danger": "#ec6a6a",
    },
    "light": {
        "bg": "#f5f5f6",
        "stage": "#ececee",
        "panel": "#ffffff",
        "raised": "#f2f2f4",
        "raised-2": "#e9e9ec",
        "line": "#e4e4e8",
        "line-strong": "#d4d4da",
        "text": "#18181b",
        "text-2": "#3f4047",
        "muted": "#6b6d76",
        "faint": "#9a9ca4",
        "accent": "#6553d6",
        "accent-strong": "#5442c4",
        "accent-ink": "#ffffff",
        "accent-soft-alpha": 0.11,
        "ok": "#2f9a5e",
        "warn": "#b7841f",
        "danger": "#cf4040",
    },
}

FONT_UI = ("Segoe UI", 9)
FONT_UI_MD = ("Segoe UI", 10)
FONT_UI_BOLD = ("Segoe UI Semibold", 10)
FONT_SMALL = ("Segoe UI", 8)
FONT_MONO = ("Consolas", 10)
FONT_MONO_SMALL = ("Consolas", 9)

# Cell states on the stage. The number is an index in the stage palette.
OPEN, WALL, VISITED, ROUTE, START, GOAL = range(6)

# Tk has no alpha for a cell color. The stage shows many small cells, so the
# visited tint uses the accent-soft alpha multiplied by this value.
VISITED_STRENGTH = 2.5

INSPECTOR_WIDTH = 288
MAP_LIST_WIDTH = 232
TOP_BAR_HEIGHT = 50
STAGE_PADDING = 16
MAX_CELL_SIZE = 36
OWN_MAP_NAME = "maze_Zans_41x61.txt"
SPEED_MIN, SPEED_MAX, SPEED_DEFAULT = 1, 10, 5


def blend(front, back, alpha):
    """Mix two "#rrggbb" colors. Alpha 1.0 gives the front color."""
    parts = []
    for offset in (1, 3, 5):
        top = int(front[offset:offset + 2], 16)
        bottom = int(back[offset:offset + 2], 16)
        parts.append(round(bottom + (top - bottom) * alpha))
    return "#{:02x}{:02x}{:02x}".format(*parts)


def stage_palette(tokens):
    """Return the stage colors. The list index is the cell state."""
    alpha = min(1.0, tokens["accent-soft-alpha"] * VISITED_STRENGTH)
    return [
        tokens["stage"],
        tokens["line-strong"],
        blend(tokens["accent"], tokens["stage"], alpha),
        tokens["accent"],
        tokens["ok"],
        tokens["danger"],
    ]


def animation_seconds(speed):
    """Return the time of the search animation for a speed from 1 to 10."""
    return 24.0 / (1.6 ** (speed - 1))


# ---------------------------------------------------------------------------
# Window: small controls
# ---------------------------------------------------------------------------


class Button:
    """A flat button made from a label. Kinds: primary, outline, ghost."""

    def __init__(self, app, parent, text, command, kind="outline", surface="bg"):
        self.app = app
        self.command = command
        self.kind = kind
        self.surface = surface
        self.hover = False
        font = FONT_UI_BOLD if kind == "primary" else FONT_UI_MD
        self.widget = tk.Label(
            parent, text=text, font=font, padx=app.px(12), pady=app.px(4),
            bd=0, highlightthickness=1, takefocus=1, cursor="hand2",
        )
        self.widget.bind("<Button-1>", self._press)
        self.widget.bind("<Return>", self._press)
        self.widget.bind("<space>", self._press)
        self.widget.bind("<Enter>", lambda event: self._set_hover(True))
        self.widget.bind("<Leave>", lambda event: self._set_hover(False))
        app.add_restyle(self.restyle)

    def _press(self, event=None):
        self.widget.focus_set()
        self.command()
        return "break"

    def _set_hover(self, value):
        self.hover = value
        self.restyle()

    def set_text(self, text):
        self.widget.configure(text=text)

    def restyle(self):
        tokens = self.app.tokens
        surface = tokens[self.surface]
        if self.kind == "primary":
            fill = tokens["accent-strong"] if self.hover else tokens["accent"]
            ink, border, focus = tokens["accent-ink"], fill, tokens["text"]
        elif self.kind == "outline":
            fill, ink, focus = surface, tokens["text"], tokens["accent"]
            border = tokens["faint"] if self.hover else tokens["line-strong"]
        else:
            fill = tokens["raised"] if self.hover else surface
            ink = tokens["text"] if self.hover else tokens["muted"]
            border, focus = fill, tokens["accent"]
        self.widget.configure(
            bg=fill, fg=ink, highlightbackground=border, highlightcolor=focus,
        )


class Segmented:
    """A segmented control. One of the options is active."""

    def __init__(self, app, parent, options, command):
        self.app = app
        self.command = command
        self.value = options[0][0]
        self.items = {}
        self.widget = tk.Frame(parent, bd=0, highlightthickness=1, padx=2, pady=2)
        for column, (key, label) in enumerate(options):
            item = tk.Label(
                self.widget, text=label, font=FONT_UI, pady=app.px(3), bd=0,
                highlightthickness=1, takefocus=1, cursor="hand2",
            )
            item.grid(row=0, column=column, sticky="ew", padx=(2 if column else 0, 0))
            item.bind("<Button-1>", lambda event, key=key: self._press(key))
            item.bind("<Return>", lambda event, key=key: self._press(key))
            item.bind("<space>", lambda event, key=key: self._press(key))
            self.widget.columnconfigure(column, weight=1, uniform="segment")
            self.items[key] = item
        app.add_restyle(self.restyle)

    def _press(self, key):
        self.items[key].focus_set()
        self.command(key)
        return "break"

    def set(self, key):
        self.value = key
        self.restyle()

    def restyle(self):
        tokens = self.app.tokens
        self.widget.configure(bg=tokens["raised"], highlightbackground=tokens["line"])
        for key, item in self.items.items():
            active = key == self.value
            item.configure(
                bg=tokens["panel"] if active else tokens["raised"],
                fg=tokens["text"] if active else tokens["muted"],
                highlightbackground=tokens["line-strong"] if active else tokens["raised"],
                highlightcolor=tokens["accent"],
            )


class Slider:
    """A slider for a whole number. The fill uses the accent color."""

    def __init__(self, app, parent, low, high, value, command):
        self.app = app
        self.low = low
        self.high = high
        self.value = value
        self.command = command
        self.widget = tk.Canvas(
            parent, height=app.px(24), width=app.px(120), bd=0,
            highlightthickness=1, takefocus=1, cursor="hand2",
        )
        self.widget.bind("<Configure>", lambda event: self.restyle())
        self.widget.bind("<Button-1>", self._drag)
        self.widget.bind("<B1-Motion>", self._drag)
        self.widget.bind("<Left>", lambda event: self._step(-1))
        self.widget.bind("<Right>", lambda event: self._step(1))
        app.add_restyle(self.restyle)

    def _drag(self, event):
        self.widget.focus_set()
        margin = self.app.px(9)
        span = max(1, self.widget.winfo_width() - 2 * margin)
        share = min(1.0, max(0.0, (event.x - margin) / span))
        self.set(self.low + round(share * (self.high - self.low)))

    def _step(self, change):
        self.set(self.value + change)
        return "break"

    def set(self, value):
        value = min(self.high, max(self.low, int(value)))
        if value != self.value:
            self.value = value
            self.command(value)
        self.restyle()

    def restyle(self):
        tokens = self.app.tokens
        canvas = self.widget
        canvas.configure(
            bg=tokens["panel"], highlightbackground=tokens["panel"],
            highlightcolor=tokens["accent"],
        )
        width = max(canvas.winfo_width(), self.app.px(40))
        middle = canvas.winfo_height() // 2
        margin = self.app.px(9)
        knob = self.app.px(6)
        share = (self.value - self.low) / (self.high - self.low)
        position = margin + (width - 2 * margin) * share
        canvas.delete("all")
        canvas.create_rectangle(
            margin, middle - 2, width - margin, middle + 2,
            fill=tokens["raised-2"], width=0,
        )
        canvas.create_rectangle(
            margin, middle - 2, position, middle + 2, fill=tokens["accent"], width=0,
        )
        canvas.create_oval(
            position - knob, middle - knob, position + knob, middle + knob,
            fill=tokens["text"], outline=tokens["line-strong"],
        )


# ---------------------------------------------------------------------------
# Window: application
# ---------------------------------------------------------------------------


class MazeApp:
    """Build the window and connect the controls to the search logic."""

    def __init__(self, root, folder=None):
        self.root = root
        self.theme = "dark"
        self.tokens = THEMES[self.theme]
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96.0)
        self._paints = []
        self._restyles = []

        self.maps, self.skipped = find_maps(folder)
        self.results = {}
        self.map_index = None
        self.maze = None
        self.algorithm = "bfs"
        self.speed = SPEED_DEFAULT

        # Animation state. The mode is idle, search, route or done.
        self.mode = "idle"
        self.states = bytearray()
        self.anim_visited = []
        self.anim_route = []
        self.anim_index = 0
        self.anim_carry = 0.0
        self.anim_job = None
        self.anim_clock = 0.0
        self.resize_job = None
        self.image = None
        self.cell_size = 1
        self.all_window = None
        self.all_tree = None

        root.title("Labirinta risinātājs — Žans Sulojevs")
        # The window must fit on a small display, so the screen size is a limit.
        free_width = root.winfo_screenwidth() - self.px(40)
        free_height = root.winfo_screenheight() - self.px(110)
        width = min(self.px(1240), free_width)
        height = min(self.px(740), free_height)
        root.geometry(f"{width}x{height}")
        root.minsize(min(self.px(960), width), min(self.px(600), height))
        self._build()
        self._bind_keys()
        self.apply_theme()
        if self.maps:
            names = [maze.name for maze in self.maps]
            first = names.index(OWN_MAP_NAME) if OWN_MAP_NAME in names else 0
            self.select_map(first)
        else:
            self._draw_empty_state()
            self._set_status("Mapē nav derīgu karšu.")

    # -- helpers ------------------------------------------------------------

    def px(self, value):
        """Scale a pixel value for a display with a high pixel density."""
        return int(round(value * self.scale))

    def paint(self, widget, **options):
        """Connect widget options to token names. Return the widget."""
        self._paints.append((widget, options))
        return widget

    def add_restyle(self, function):
        """Register a function that the theme change calls."""
        self._restyles.append(function)

    def apply_theme(self):
        """Set all colors again from the tokens of the current theme."""
        tokens = self.tokens
        self.root.configure(bg=tokens["bg"])
        for widget, options in self._paints:
            widget.configure(**{name: tokens[token] for name, token in options.items()})
        for function in self._restyles:
            function()
        self._style_table()

    def _line(self, parent, vertical=False):
        """Make a 1 px separator line."""
        if vertical:
            return self.paint(tk.Frame(parent, width=1, bd=0), bg="line")
        return self.paint(tk.Frame(parent, height=1, bd=0), bg="line")

    def _label(self, parent, text, font=FONT_UI, color="text", surface="panel", **options):
        label = tk.Label(parent, text=text, font=font, bd=0, **options)
        return self.paint(label, fg=color, bg=surface)

    # -- layout -------------------------------------------------------------

    def _build(self):
        self._build_top_bar()
        self._line(self.root).pack(side="top", fill="x")
        body = self.paint(tk.Frame(self.root, bd=0), bg="bg")
        body.pack(side="top", fill="both", expand=True)
        self._build_map_list(body)
        self._line(body, vertical=True).pack(side="left", fill="y")
        self._build_inspector(body)
        self._line(body, vertical=True).pack(side="right", fill="y")
        center = self.paint(tk.Frame(body, bd=0), bg="stage")
        center.pack(side="left", fill="both", expand=True)
        self._build_legend(center)
        self._line(center).pack(side="bottom", fill="x")
        self.stage = self.paint(tk.Canvas(center, bd=0, highlightthickness=0), bg="stage")
        self.stage.pack(side="top", fill="both", expand=True)
        self.stage.bind("<Configure>", self._on_resize)

    def _build_legend(self, center):
        """Add a bar below the stage that explains the cell colors."""
        bar = self.paint(tk.Frame(center, bd=0), bg="bg")
        bar.pack(side="bottom", fill="x")
        self.legend_marks = []
        entries = ((START, "Sākums (A)"), (GOAL, "Mērķis (B)"),
                   (VISITED, "Apmeklēts"), (ROUTE, "Ceļš"))
        for position, (state, title) in enumerate(entries):
            mark = tk.Frame(bar, width=self.px(10), height=self.px(10), bd=0,
                            highlightthickness=1)
            mark.pack(side="left", padx=(self.px(16 if position == 0 else 14), self.px(6)),
                      pady=self.px(9))
            self.legend_marks.append((mark, state))
            self._label(bar, title, FONT_UI, "muted", "bg").pack(side="left")
        self.add_restyle(self._restyle_legend)

    def _build_top_bar(self):
        bar = self.paint(tk.Frame(self.root, height=self.px(TOP_BAR_HEIGHT), bd=0), bg="bg")
        bar.pack(side="top", fill="x")
        bar.pack_propagate(False)
        side = self.px(16)
        self._label(bar, "Labirinta risinātājs", FONT_UI_BOLD, "text", "bg").pack(
            side="left", padx=(side, self.px(12)))
        self.map_name_label = self._label(bar, "", FONT_UI_MD, "muted", "bg")
        self.map_name_label.pack(side="left")
        self.map_size_label = self._label(bar, "", FONT_MONO_SMALL, "faint", "bg")
        self.map_size_label.pack(side="left", padx=(self.px(10), 0))

        self.solve_button = Button(self, bar, "Risināt", self.solve, "primary")
        self.solve_button.widget.pack(side="right", padx=(self.px(8), side))
        self.all_button = Button(self, bar, "Visas kartes", self.show_all_maps, "outline")
        self.all_button.widget.pack(side="right", padx=(self.px(8), 0))
        self.theme_button = Button(self, bar, "Gaišā tēma", self.toggle_theme, "ghost")
        self.theme_button.widget.pack(side="right")

    def _build_map_list(self, body):
        panel = self.paint(tk.Frame(body, width=self.px(MAP_LIST_WIDTH), bd=0), bg="panel")
        panel.pack(side="left", fill="y")
        panel.pack_propagate(False)
        head = self.paint(tk.Frame(panel, bd=0), bg="panel")
        head.pack(side="top", fill="x", padx=self.px(14), pady=(self.px(12), self.px(8)))
        self._label(head, "Kartes", FONT_UI_BOLD).pack(side="left")
        self._label(head, str(len(self.maps)), FONT_MONO_SMALL, "faint").pack(side="right")
        self._line(panel).pack(side="top", fill="x")

        if self.skipped:
            foot = self.paint(tk.Frame(panel, bd=0), bg="panel")
            foot.pack(side="bottom", fill="x", padx=self.px(14), pady=self.px(10))
            self._label(foot, f"Izlaistie faili: {len(self.skipped)}", FONT_UI, "text-2").pack(
                anchor="w")
            wrap = self.px(MAP_LIST_WIDTH - 28)
            for name, reason in self.skipped[:6]:
                self._label(
                    foot, f"{name}: {reason}", FONT_SMALL, "faint",
                    wraplength=wrap, justify="left",
                ).pack(anchor="w", pady=(self.px(4), 0))
            self._line(panel).pack(side="bottom", fill="x")

        # The rows are in a canvas so that a long list can scroll.
        self.list_canvas = self.paint(tk.Canvas(panel, bd=0, highlightthickness=0), bg="panel")
        self.list_canvas.pack(side="top", fill="both", expand=True)
        self.list_frame = self.paint(tk.Frame(self.list_canvas, bd=0), bg="panel")
        window = self.list_canvas.create_window(0, 0, window=self.list_frame, anchor="nw")
        self.list_frame.bind("<Configure>", lambda event: self.list_canvas.configure(
            scrollregion=self.list_canvas.bbox("all")))
        self.list_canvas.bind("<Configure>", lambda event: self.list_canvas.itemconfigure(
            window, width=event.width))
        self.list_canvas.bind("<MouseWheel>", self._scroll_list)

        self.map_rows = []
        for index, maze in enumerate(self.maps):
            row = tk.Frame(self.list_frame, bd=0, cursor="hand2")
            row.pack(side="top", fill="x")
            name = maze.name if len(maze.name) <= 24 else maze.name[:23] + "…"
            name_label = tk.Label(row, text=name, font=FONT_UI, bd=0, anchor="w")
            name_label.pack(side="left", padx=(self.px(14), 0), pady=self.px(6))
            size_label = tk.Label(
                row, text=f"{maze.rows}×{maze.cols}", font=FONT_MONO_SMALL, bd=0, anchor="e")
            size_label.pack(side="right", padx=(0, self.px(12)))
            for widget in (row, name_label, size_label):
                widget.bind("<Button-1>", lambda event, index=index: self.select_map(index))
                widget.bind("<MouseWheel>", self._scroll_list)
            self.map_rows.append((row, name_label, size_label))
        self.add_restyle(self._restyle_map_rows)

    def _scroll_list(self, event):
        if self.list_canvas.yview() != (0.0, 1.0):
            self.list_canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
        return "break"

    def _restyle_map_rows(self):
        tokens = self.tokens
        for index, (row, name_label, size_label) in enumerate(self.map_rows):
            active = index == self.map_index
            fill = tokens["raised"] if active else tokens["panel"]
            row.configure(bg=fill)
            name_label.configure(bg=fill, fg=tokens["text"] if active else tokens["text-2"])
            size_label.configure(bg=fill, fg=tokens["muted"] if active else tokens["faint"])

    def _build_inspector(self, body):
        panel = self.paint(tk.Frame(body, width=self.px(INSPECTOR_WIDTH), bd=0), bg="panel")
        panel.pack(side="right", fill="y")
        panel.pack_propagate(False)
        side = self.px(14)

        # Stat row: three cells with a small label above a value.
        stats = self.paint(tk.Frame(panel, bd=0), bg="panel")
        stats.pack(side="top", fill="x")
        self.stat_values = {}
        for column, (key, title) in enumerate(
                (("steps", "Ceļš, soļi"), ("visited", "Apmeklēts"), ("time", "Laiks, ms"))):
            if column:
                self._line(stats, vertical=True).grid(row=0, column=2 * column - 1, sticky="ns")
            cell = self.paint(tk.Frame(stats, bd=0), bg="panel")
            cell.grid(row=0, column=2 * column, sticky="ew", padx=self.px(10), pady=self.px(7))
            stats.columnconfigure(2 * column, weight=1, uniform="stat")
            self._label(cell, title, FONT_SMALL, "faint").pack(anchor="w")
            value = self._label(cell, "–", FONT_MONO)
            value.pack(anchor="w")
            self.stat_values[key] = value
        self._line(panel).pack(side="top", fill="x")

        # Footer: the status text.
        self.status_label = self._label(
            panel, "", FONT_SMALL, "faint", anchor="w", justify="left",
            wraplength=self.px(INSPECTOR_WIDTH - 28))
        self.status_label.pack(side="bottom", fill="x", padx=side, pady=self.px(8))
        self._line(panel).pack(side="bottom", fill="x")

        # Section: algorithm.
        section = self._section(panel, "Algoritms")
        options = [(key, item.label) for key, item in ALGORITHMS.items()]
        self.algorithm_control = Segmented(self, section, options, self.select_algorithm)
        self.algorithm_control.widget.pack(fill="x")
        self.hint_label = self._label(
            section, "", FONT_SMALL, "faint", anchor="w", justify="left",
            wraplength=self.px(INSPECTOR_WIDTH - 28))
        self.hint_label.pack(fill="x", pady=(self.px(6), 0))

        # Section: animation.
        section = self._section(panel, "Animācija")
        self._label(section, "Ātrums", FONT_UI, "text-2").pack(anchor="w")
        row = self.paint(tk.Frame(section, bd=0), bg="panel")
        row.pack(fill="x", pady=(self.px(4), 0))
        self.speed_value = tk.Label(
            row, text=str(self.speed), font=FONT_MONO_SMALL, bd=0, width=4,
            pady=self.px(3), highlightthickness=1)
        self.paint(self.speed_value, bg="bg", fg="text", highlightbackground="line")
        self.speed_value.pack(side="right", padx=(self.px(8), 0))
        self.speed_slider = Slider(self, row, SPEED_MIN, SPEED_MAX, self.speed, self.set_speed)
        self.speed_slider.widget.pack(side="left", fill="x", expand=True)
        self._label(
            section, "1 ir lēni, 10 ir ātri.", FONT_SMALL, "faint", anchor="w",
        ).pack(fill="x", pady=(self.px(4), self.px(8)))
        row = self.paint(tk.Frame(section, bd=0), bg="panel")
        row.pack(fill="x")
        self.skip_button = Button(
            self, row, "Izlaist līdz beigām", self.skip_to_end, "outline", "panel")
        self.skip_button.widget.pack(side="left")
        self.clear_button = Button(self, row, "Notīrīt", self.clear, "ghost", "panel")
        self.clear_button.widget.pack(side="left", padx=(self.px(6), 0))

        # Section: comparison table for the current map.
        section = self._section(panel, "Salīdzinājums šai kartei")
        table = self.paint(tk.Frame(section, bd=0), bg="panel")
        table.pack(fill="x")
        for column, title in enumerate(("Algoritms", "Ceļš", "Apmeklēts", "Laiks, ms")):
            self._label(
                table, title, FONT_SMALL, "faint", anchor="w" if column == 0 else "e",
            ).grid(row=0, column=column, sticky="ew", pady=(0, self.px(4)))
            table.columnconfigure(column, weight=1)
        self.table_rows = {}
        for row_number, (key, item) in enumerate(ALGORITHMS.items(), start=1):
            cells = [tk.Label(table, text=item.label, font=FONT_UI, bd=0, anchor="w",
                              padx=self.px(4), pady=self.px(3))]
            for _ in range(3):
                cells.append(tk.Label(table, text="–", font=FONT_MONO_SMALL, bd=0, anchor="e",
                                      padx=self.px(4), pady=self.px(3)))
            for column, cell in enumerate(cells):
                cell.grid(row=row_number, column=column, sticky="ew")
                cell.bind("<Button-1>", lambda event, key=key: self.select_algorithm(key))
            self.table_rows[key] = cells
        self.add_restyle(self._restyle_table_rows)
        self._label(
            section, "Ceļš ir soļu skaits. Laiks ir labākais no vairākiem mērījumiem.",
            FONT_SMALL, "faint", anchor="w", justify="left",
            wraplength=self.px(INSPECTOR_WIDTH - 28),
        ).pack(fill="x", pady=(self.px(6), 0))

    def _section(self, panel, title):
        """Add a section with a title and a line below. Return the body."""
        side = self.px(14)
        box = self.paint(tk.Frame(panel, bd=0), bg="panel")
        box.pack(side="top", fill="x")
        self._label(box, title, FONT_UI_BOLD, anchor="w").pack(
            fill="x", padx=side, pady=(self.px(12), self.px(8)))
        content = self.paint(tk.Frame(box, bd=0), bg="panel")
        content.pack(fill="x", padx=side, pady=(0, self.px(12)))
        self._line(box).pack(fill="x")
        return content

    def _restyle_table_rows(self):
        tokens = self.tokens
        for key, cells in self.table_rows.items():
            active = key == self.algorithm
            for cell in cells:
                cell.configure(
                    bg=tokens["raised"] if active else tokens["panel"],
                    fg=tokens["text"] if active else tokens["text-2"],
                )

    def _restyle_legend(self):
        palette = stage_palette(self.tokens)
        for mark, state in self.legend_marks:
            mark.configure(bg=palette[state], highlightbackground=self.tokens["line-strong"])

    def _bind_keys(self):
        root = self.root
        root.bind("<Return>", lambda event: self.solve())
        root.bind("<End>", lambda event: self.skip_to_end())
        root.bind("<Escape>", lambda event: self.clear())
        root.bind("<Up>", lambda event: self._step_map(-1))
        root.bind("<Down>", lambda event: self._step_map(1))
        root.bind("<Left>", lambda event: self.speed_slider.set(self.speed - 1))
        root.bind("<Right>", lambda event: self.speed_slider.set(self.speed + 1))
        root.bind("<Key-t>", lambda event: self.toggle_theme())
        root.bind("<Key-v>", lambda event: self.show_all_maps())
        for number, key in enumerate(ALGORITHMS, start=1):
            root.bind(f"<Key-{number}>", lambda event, key=key: self.select_algorithm(key))

    # -- actions ------------------------------------------------------------

    def _results_for(self, index):
        """Return the results of all algorithms for one map. Use the cache."""
        if index not in self.results:
            self.results[index] = compare(self.maps[index])
        return self.results[index]

    def _step_map(self, change):
        if self.maps and self.map_index is not None:
            self.select_map((self.map_index + change) % len(self.maps))

    def select_map(self, index):
        """Show a map and measure all algorithms on it."""
        self._stop_animation()
        self.map_index = index
        self.maze = self.maps[index]
        self.map_name_label.configure(text=self.maze.name)
        self.map_size_label.configure(text=f"{self.maze.rows}×{self.maze.cols}")
        self._restyle_map_rows()
        self._show_row(index)
        self._reset_states()
        self.mode = "idle"
        self._redraw()
        self._set_status("Mēra algoritmus…")
        self.root.update_idletasks()
        self._results_for(index)
        self._update_numbers()
        self._set_idle_status()

    def _show_row(self, index):
        """Scroll the map list so that the active row is visible."""
        self.list_canvas.update_idletasks()
        total = max(1, self.list_frame.winfo_height())
        row = self.map_rows[index][0]
        top, bottom = self.list_canvas.yview()
        start = row.winfo_y() / total
        end = (row.winfo_y() + row.winfo_height()) / total
        if start < top:
            self.list_canvas.yview_moveto(start)
        elif end > bottom:
            self.list_canvas.yview_moveto(top + end - bottom)

    def select_algorithm(self, key):
        """Change the algorithm. Show its result at once if a result is shown."""
        self.algorithm = key
        self.algorithm_control.set(key)
        self.hint_label.configure(text=ALGORITHMS[key].hint)
        self._restyle_table_rows()
        if self.maze is None:
            return
        self._update_numbers()
        if self.mode == "idle":
            self._set_idle_status()
        else:
            self._load_animation()
            self._finish_animation()

    def set_speed(self, value):
        self.speed = value
        self.speed_value.configure(text=str(value))

    def solve(self):
        """Start the animation of the search for the current algorithm."""
        if self.maze is None:
            return
        self._load_animation()
        self.mode = "search"
        self._redraw()
        self.anim_clock = time.perf_counter()
        self.anim_job = self.root.after(16, self._tick)

    def skip_to_end(self):
        """Stop the animation and show the final result."""
        if self.maze is None or self.mode == "idle":
            return
        self._finish_animation()

    def clear(self):
        """Remove the search marks from the stage."""
        if self.maze is None:
            return
        self._stop_animation()
        self._reset_states()
        self.mode = "idle"
        self._redraw()
        self._set_idle_status()

    def toggle_theme(self):
        self.theme = "light" if self.theme == "dark" else "dark"
        self.tokens = THEMES[self.theme]
        self.theme_button.set_text("Tumšā tēma" if self.theme == "light" else "Gaišā tēma")
        self.apply_theme()
        if self.maze is None:
            self._draw_empty_state()
        else:
            self._redraw()
        if self.all_window is not None and self.all_window.winfo_exists():
            self.show_all_maps()

    # -- numbers and status -------------------------------------------------

    def _update_numbers(self):
        results = self._results_for(self.map_index)
        current = results[self.algorithm]
        self.stat_values["steps"].configure(text=_number(current.steps).replace("-", "–"))
        self.stat_values["visited"].configure(text=str(current.visited_count))
        self.stat_values["time"].configure(text=f"{current.time_ms:.3f}")
        for key, cells in self.table_rows.items():
            result = results[key]
            cells[1].configure(text=_number(result.steps).replace("-", "–"))
            cells[2].configure(text=str(result.visited_count))
            cells[3].configure(text=f"{result.time_ms:.3f}")

    def _set_status(self, text):
        self.status_label.configure(text=text)

    def _set_idle_status(self):
        notes = " ".join(note.capitalize() + "." for note in self.maze.notes)
        self._set_status(("Gatavs. Nospied «Risināt» vai Enter. " + notes).strip())

    def _set_done_status(self):
        result = self._results_for(self.map_index)[self.algorithm]
        label = ALGORITHMS[self.algorithm].label
        if result.found:
            self._set_status(
                f"{label}: ceļš atrasts. Soļi: {result.steps}. "
                f"Apmeklētās šūnas: {result.visited_count}.")
        else:
            self._set_status(
                f"{label}: ceļš nav atrasts. Apmeklētās šūnas: {result.visited_count}.")

    # -- stage --------------------------------------------------------------

    def _reset_states(self):
        """Set each cell state from the map: wall, corridor, start or goal."""
        maze = self.maze
        states = bytearray(maze.rows * maze.cols)
        for row, line in enumerate(maze.grid):
            offset = row * maze.cols
            for col, mark in enumerate(line):
                if mark == "#":
                    states[offset + col] = WALL
        states[maze.start[0] * maze.cols + maze.start[1]] = START
        states[maze.goal[0] * maze.cols + maze.goal[1]] = GOAL
        self.states = states

    def _stage_size(self):
        self.stage.update_idletasks()
        width, height = self.stage.winfo_width(), self.stage.winfo_height()
        if width < 10 or height < 10:
            width, height = self.px(700), self.px(660)
        return width, height

    def _redraw(self):
        """Draw the complete stage as one image.

        The image has one pixel for each cell. Then Tk makes it larger.
        This is fast for a large map because the canvas has only one item.
        """
        maze = self.maze
        width, height = self._stage_size()
        padding = self.px(STAGE_PADDING)
        size = min((width - 2 * padding) // maze.cols, (height - 2 * padding) // maze.rows)
        self.cell_size = max(1, min(size, self.px(MAX_CELL_SIZE)))

        palette = stage_palette(self.tokens)
        cols = maze.cols
        lines = []
        for row in range(maze.rows):
            line = self.states[row * cols:(row + 1) * cols]
            lines.append("{" + " ".join([palette[state] for state in line]) + "}")
        image = tk.PhotoImage(master=self.root, width=cols, height=maze.rows)
        image.put(" ".join(lines))
        if self.cell_size > 1:
            image = image.zoom(self.cell_size, self.cell_size)
        self.image = image
        self.stage.delete("all")
        self.stage.create_image(width // 2, height // 2, image=image, anchor="center")

    def _draw_empty_state(self):
        width, height = self._stage_size()
        self.stage.delete("all")
        self.stage.create_text(
            width // 2, height // 2, font=FONT_UI_MD, fill=self.tokens["muted"],
            text="Mapē maze/ nav derīgu karšu (.txt).", justify="center")

    def _on_resize(self, event):
        """Draw the stage again a short time after the window size changes."""
        if self.resize_job is not None:
            self.root.after_cancel(self.resize_job)
        self.resize_job = self.root.after(60, self._after_resize)

    def _after_resize(self):
        self.resize_job = None
        if self.maze is None:
            self._draw_empty_state()
        else:
            self._redraw()

    # -- animation ----------------------------------------------------------

    def _load_animation(self):
        """Prepare the cell lists of the current result and reset the stage."""
        self._stop_animation()
        self._reset_states()
        result = self._results_for(self.map_index)[self.algorithm]
        cols = self.maze.cols
        self.anim_visited = [row * cols + col for row, col in result.visited]
        self.anim_route = [row * cols + col for row, col in result.path]
        self.anim_index = 0
        self.anim_carry = 0.0

    def _stop_animation(self):
        if self.anim_job is not None:
            self.root.after_cancel(self.anim_job)
            self.anim_job = None

    def _finish_animation(self):
        """Mark all cells of the result and draw the stage one time."""
        self._stop_animation()
        states = self.states
        for cells, state in ((self.anim_visited, VISITED), (self.anim_route, ROUTE)):
            for cell in cells:
                if states[cell] < START:
                    states[cell] = state
        self.mode = "done"
        self._redraw()
        self._set_done_status()

    def _advance(self, count):
        """Show the next cells of the animation. Count is the cell number.

        One image change for each cell is slow for a large count.
        Then the function changes only the states and draws the stage one time.
        """
        palette = stage_palette(self.tokens)
        size = self.cell_size
        cols = self.maze.cols
        states = self.states
        draw_all = count > max(8, len(states) // 100)
        while count > 0 and self.mode in ("search", "route"):
            searching = self.mode == "search"
            cells = self.anim_visited if searching else self.anim_route
            state = VISITED if searching else ROUTE
            end = min(len(cells), self.anim_index + count)
            for cell in cells[self.anim_index:end]:
                if states[cell] < START:
                    states[cell] = state
                    if not draw_all:
                        row, col = divmod(cell, cols)
                        self.image.put(palette[state], to=(
                            col * size, row * size, col * size + size, row * size + size))
            count -= end - self.anim_index
            self.anim_index = end
            if end == len(cells):
                self.anim_index = 0
                if searching and self.anim_route:
                    self.mode = "route"
                else:
                    self.mode = "done"
        if draw_all:
            self._redraw()
        if self.mode == "search":
            self._set_status(
                f"Meklē. Apmeklētās šūnas: {self.anim_index} no {len(self.anim_visited)}.")
        elif self.mode == "route":
            self._set_status("Zīmē atrasto ceļu.")
        else:
            self._set_done_status()

    def _tick(self):
        """Advance the animation by the time that passed since the last tick."""
        self.anim_job = None
        if self.mode not in ("search", "route"):
            return
        now = time.perf_counter()
        passed = min(0.1, now - self.anim_clock)
        self.anim_clock = now
        seconds = animation_seconds(self.speed)
        if self.mode == "search":
            rate = len(self.anim_visited) / seconds
        else:
            rate = 3.0 * len(self.anim_route) / seconds
        self.anim_carry += passed * max(rate, 4.0)
        count = int(self.anim_carry)
        if count:
            self.anim_carry -= count
            self._advance(count)
        if self.mode in ("search", "route"):
            self.anim_job = self.root.after(16, self._tick)

    # -- table for all maps -------------------------------------------------

    def _style_table(self):
        """Set the colors of the ttk table from the tokens."""
        tokens = self.tokens
        style = ttk.Style(self.root)
        if style.theme_use() != "clam":
            style.theme_use("clam")
        style.configure(
            "Maze.Treeview", background=tokens["panel"], fieldbackground=tokens["panel"],
            foreground=tokens["text-2"], bordercolor=tokens["line"],
            lightcolor=tokens["line"], darkcolor=tokens["line"],
            font=FONT_MONO_SMALL, rowheight=self.px(24), borderwidth=0)
        style.map(
            "Maze.Treeview", background=[("selected", tokens["raised-2"])],
            foreground=[("selected", tokens["text"])])
        style.configure(
            "Maze.Treeview.Heading", background=tokens["panel"], foreground=tokens["faint"],
            bordercolor=tokens["line"], lightcolor=tokens["panel"],
            darkcolor=tokens["panel"], font=FONT_UI, relief="flat", padding=self.px(4))
        style.map("Maze.Treeview.Heading", background=[("active", tokens["raised"])])
        style.configure(
            "Maze.Vertical.TScrollbar", background=tokens["line-strong"],
            troughcolor=tokens["panel"], bordercolor=tokens["panel"],
            lightcolor=tokens["line-strong"], darkcolor=tokens["line-strong"],
            arrowcolor=tokens["muted"], relief="flat")
        style.map("Maze.Vertical.TScrollbar", background=[("active", tokens["faint"])])

    def show_all_maps(self):
        """Open a window with the comparison table for all maps."""
        if not self.maps:
            return
        self._set_status("Mēra visas kartes…")
        self.root.update_idletasks()
        all_results = [self._results_for(index) for index in range(len(self.maps))]
        if self.all_window is not None and self.all_window.winfo_exists():
            self.all_window.destroy()

        tokens = self.tokens
        window = tk.Toplevel(self.root, bg=tokens["panel"])
        window.title("Visas kartes — salīdzinājums")
        window.geometry(f"{self.px(780)}x{self.px(600)}")
        window.minsize(self.px(560), self.px(320))
        window.bind("<Escape>", lambda event: window.destroy())
        self.all_window = window

        side = self.px(14)
        tk.Label(
            window, text="Visu karšu salīdzinājums", font=FONT_UI_BOLD, bd=0, anchor="w",
            bg=tokens["panel"], fg=tokens["text"],
        ).pack(fill="x", padx=side, pady=(self.px(12), self.px(2)))
        tk.Label(
            window, font=FONT_SMALL, bd=0, anchor="w", bg=tokens["panel"], fg=tokens["faint"],
            text="Ceļš ir soļu skaits. Laiks ir labākais no vairākiem mērījumiem.",
        ).pack(fill="x", padx=side, pady=(0, self.px(10)))
        tk.Frame(window, height=1, bd=0, bg=tokens["line"]).pack(fill="x")

        frame = tk.Frame(window, bd=0, bg=tokens["panel"])
        frame.pack(fill="both", expand=True)
        columns = ("map", "size", "algorithm", "steps", "visited", "time")
        titles = ("Karte", "Izmērs", "Algoritms", "Ceļš", "Apmeklēts", "Laiks, ms")
        widths = (230, 90, 100, 90, 110, 110)
        tree = ttk.Treeview(
            frame, columns=columns, show="headings", style="Maze.Treeview",
            selectmode="browse")
        for position, column in enumerate(columns):
            anchor = "w" if position < 3 else "e"
            tree.heading(column, text=titles[position], anchor=anchor)
            tree.column(column, width=self.px(widths[position]), anchor=anchor,
                        stretch=position == 0)
        tree.tag_configure("plain", background=tokens["panel"])
        tree.tag_configure("band", background=tokens["raised"])
        tree.tag_configure("total", background=tokens["panel"], foreground=tokens["text"])

        for number, (maze, results) in enumerate(zip(self.maps, all_results)):
            tag = "band" if number % 2 else "plain"
            for position, key in enumerate(ALGORITHMS):
                result = results[key]
                tree.insert("", "end", tags=(tag,), values=(
                    maze.name if position == 0 else "",
                    f"{maze.rows}×{maze.cols}" if position == 0 else "",
                    ALGORITHMS[key].label,
                    _number(result.steps).replace("-", "–"),
                    result.visited_count,
                    f"{result.time_ms:.3f}",
                ))
        summary = totals(all_results)
        for position, key in enumerate(ALGORITHMS):
            shortest, steps, visited, time_ms = summary[key]
            tree.insert("", "end", tags=("total",), values=(
                "Kopā visām kartēm" if position == 0 else "",
                f"īsākais {shortest}/{len(self.maps)}",
                ALGORITHMS[key].label, steps, visited, f"{time_ms:.3f}",
            ))

        scrollbar = ttk.Scrollbar(
            frame, orient="vertical", command=tree.yview, style="Maze.Vertical.TScrollbar")
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        self.all_tree = tree
        # A running animation writes its own status at the next tick.
        if self.mode == "idle":
            self._set_idle_status()
        elif self.mode == "done":
            self._set_done_status()


def run_gui(folder=None):
    """Open the window and wait until the user closes it."""
    if tk is None:
        print("Tkinter nav pieejams. Lieto: python Zans_maze.py --text")
        return 1
    if sys.platform == "win32":
        # Ask Windows for sharp text on a display with a high pixel density.
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (ImportError, AttributeError, OSError):
            pass
    root = tk.Tk()
    MazeApp(root, folder)
    root.mainloop()
    return 0


def main(arguments=None):
    """Read the command line and start the text mode or the window."""
    prepare_output()
    parser = argparse.ArgumentParser(description="Labirinta risinātājs: BFS, DFS, A* un Greedy.")
    parser.add_argument(
        "--text", action="store_true",
        help="izdrukā visu karšu salīdzinājuma tabulu terminālī un beidz darbu")
    options = parser.parse_args(arguments)
    if options.text:
        return run_text()
    return run_gui()


if __name__ == "__main__":
    sys.exit(main())
