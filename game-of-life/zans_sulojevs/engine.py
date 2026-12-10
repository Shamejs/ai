"""Simulation engine for Conway's Game of Life.

This module has no user interface code.
The tests and the Tkinter program both use it.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from dataclasses import dataclass
from itertools import chain

DEFAULT_WIDTH = 120
DEFAULT_HEIGHT = 80
MIN_SIZE = 3
MAX_SIZE = 500
FILE_FORMAT = "game-of-life"
FILE_VERSION = 1

# The eight neighbor offsets of a cell.
_OFFSETS = (
    (-1, -1), (0, -1), (1, -1),
    (-1, 0), (1, 0),
    (-1, 1), (0, 1), (1, 1),
)


# ---------------------------------------------------------------- rules

@dataclass(frozen=True)
class Rule:
    """A birth and survival rule, for example B3/S23."""

    birth: frozenset
    survive: frozenset

    @classmethod
    def parse(cls, text):
        """Make a rule from text such as "B36/S23".

        The text can use lower-case letters and spaces.
        The two parts can be in the order S/B.
        A ValueError shows that the text is not a rule.
        """
        if isinstance(text, Rule):
            return text
        if not isinstance(text, str):
            raise ValueError("A rule must be text such as B3/S23.")
        parts = "".join(text.split()).upper().split("/")
        if len(parts) != 2:
            raise ValueError("A rule needs two parts with a slash: B3/S23.")
        found = {}
        for part in parts:
            letter, digits = part[:1], part[1:]
            if letter not in ("B", "S") or letter in found:
                raise ValueError("A rule needs one B part and one S part.")
            if any(char not in "012345678" for char in digits):
                raise ValueError("A rule can only use the digits 0 to 8.")
            found[letter] = frozenset(int(char) for char in digits)
        return cls(found["B"], found["S"])

    def __str__(self):
        birth = "".join(str(number) for number in sorted(self.birth))
        survive = "".join(str(number) for number in sorted(self.survive))
        return f"B{birth}/S{survive}"


# Name and rule text of each preset rule.
RULE_PRESETS = (
    ("Conway", "B3/S23"),
    ("HighLife", "B36/S23"),
    ("Seeds", "B2/S"),
    ("Day & Night", "B3678/S34678"),
    ("Maze", "B3/S12345"),
)


# --------------------------------------------------------------- engine

class _NeighborTable(dict):
    """Give the neighbor cells of a cell and remember each answer."""

    def __init__(self, width, height, wrap):
        super().__init__()
        self._width = width
        self._height = height
        self._wrap = wrap

    def __missing__(self, cell):
        x, y = cell
        width, height = self._width, self._height
        if self._wrap:
            result = tuple(
                ((x + dx) % width, (y + dy) % height) for dx, dy in _OFFSETS
            )
        else:
            result = tuple(
                (x + dx, y + dy)
                for dx, dy in _OFFSETS
                if 0 <= x + dx < width and 0 <= y + dy < height
            )
        self[cell] = result
        return result


class LifeEngine:
    """A Game of Life grid that keeps only the live cells.

    The dictionary `cells` maps (x, y) to the age of a live cell.
    A new cell has age 1. The age grows by 1 in each generation.
    """

    def __init__(self, width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT,
                 wrap=True, rule="B3/S23"):
        for size in (width, height):
            if type(size) is not int or not MIN_SIZE <= size <= MAX_SIZE:
                raise ValueError(
                    f"The grid size must be from {MIN_SIZE} to {MAX_SIZE}."
                )
        self.width = width
        self.height = height
        self.cells = {}
        self.generation = 0
        self._rule = Rule.parse(rule)
        self._wrap = bool(wrap)
        self._neighbors = _NeighborTable(width, height, self._wrap)

    # -- properties

    @property
    def population(self):
        """The number of live cells."""
        return len(self.cells)

    @property
    def rule(self):
        return self._rule

    @rule.setter
    def rule(self, value):
        self._rule = Rule.parse(value)

    @property
    def wrap(self):
        """True if the edges of the grid connect to the opposite edges."""
        return self._wrap

    @wrap.setter
    def wrap(self, value):
        value = bool(value)
        if value != self._wrap:
            self._wrap = value
            self._neighbors = _NeighborTable(self.width, self.height, value)

    # -- single cells

    def in_bounds(self, x, y):
        return 0 <= x < self.width and 0 <= y < self.height

    def is_alive(self, x, y):
        return (x, y) in self.cells

    def age(self, x, y):
        """Return the age of a cell. A dead cell has age 0."""
        return self.cells.get((x, y), 0)

    def live_cells(self):
        """Return a set with the (x, y) position of each live cell."""
        return set(self.cells)

    def set_cell(self, x, y, alive=True):
        """Make one cell live or dead. Return True if the cell changed."""
        if not self.in_bounds(x, y):
            return False
        cell = (x, y)
        if alive:
            if cell in self.cells:
                return False
            self.cells[cell] = 1
            return True
        return self.cells.pop(cell, None) is not None

    # -- whole grid

    def clear(self):
        """Remove all cells and set the generation to 0."""
        self.cells = {}
        self.generation = 0

    def randomize(self, density=0.25, seed=None):
        """Fill the grid at random. The density is the live part, 0 to 1."""
        rng = random.Random(seed)
        self.cells = {
            (x, y): 1
            for y in range(self.height)
            for x in range(self.width)
            if rng.random() < density
        }
        self.generation = 0

    def target_cells(self, cells, x, y):
        """Move pattern cells to (x, y) and return the grid positions.

        With wrap on, a cell past an edge goes to the opposite edge.
        With wrap off, a cell past an edge is not in the result.
        """
        result = []
        for cell_x, cell_y in cells:
            target_x, target_y = x + cell_x, y + cell_y
            if self._wrap:
                result.append((target_x % self.width, target_y % self.height))
            elif self.in_bounds(target_x, target_y):
                result.append((target_x, target_y))
        return result

    def stamp(self, cells, x, y):
        """Put a pattern on the grid. Return the cells that became live."""
        changed = []
        for target_x, target_y in self.target_cells(cells, x, y):
            if self.set_cell(target_x, target_y, True):
                changed.append((target_x, target_y))
        return changed

    def step(self):
        """Go to the next generation.

        Return two lists: the cells that were born and the cells that died.
        """
        cells = self.cells
        # Count the live neighbors of each cell that has one or more.
        counts = Counter(
            chain.from_iterable(map(self._neighbors.__getitem__, cells))
        )
        birth = self._rule.birth
        survive = self._rule.survive
        next_cells = {}
        died = []
        for cell, age in cells.items():
            if counts.get(cell, 0) in survive:
                next_cells[cell] = age + 1
            else:
                died.append(cell)
        born = [
            cell for cell, count in counts.items()
            if count in birth and cell not in cells
        ]
        if 0 in birth:
            # A rule with B0 also gives life to cells with no neighbors.
            born.extend(
                (x, y)
                for y in range(self.height)
                for x in range(self.width)
                if (x, y) not in counts and (x, y) not in cells
            )
        for cell in born:
            next_cells[cell] = 1
        self.cells = next_cells
        self.generation += 1
        return born, died

    # -- save and load

    def to_dict(self):
        """Return the full state as plain data for JSON."""
        return {
            "format": FILE_FORMAT,
            "version": FILE_VERSION,
            "width": self.width,
            "height": self.height,
            "wrap": self._wrap,
            "rule": str(self._rule),
            "generation": self.generation,
            "cells": [[x, y, age] for (x, y), age in sorted(self.cells.items())],
        }

    @classmethod
    def from_dict(cls, data):
        """Make an engine from saved data. Bad data gives a ValueError."""
        if not isinstance(data, dict) or data.get("format") != FILE_FORMAT:
            raise ValueError("The data is not a Game of Life grid.")
        try:
            engine = cls(
                data["width"], data["height"],
                wrap=bool(data.get("wrap", True)),
                rule=data.get("rule", "B3/S23"),
            )
            generation = data.get("generation", 0)
            cells = data["cells"]
        except KeyError as error:
            raise ValueError(f"The data has no field {error}.") from None
        if type(generation) is not int or generation < 0:
            raise ValueError("The generation must be a whole number.")
        if not isinstance(cells, list):
            raise ValueError("The cells must be a list.")
        for entry in cells:
            if (not isinstance(entry, (list, tuple)) or len(entry) not in (2, 3)
                    or any(type(value) is not int for value in entry)):
                raise ValueError("A cell must be [x, y] or [x, y, age].")
            x, y = entry[0], entry[1]
            age = entry[2] if len(entry) == 3 else 1
            if not engine.in_bounds(x, y) or age < 1:
                raise ValueError("A cell is outside the grid or has a bad age.")
            engine.cells[(x, y)] = age
        engine.generation = generation
        return engine

    def save(self, path):
        """Write the grid to a JSON file."""
        with open(path, "w", encoding="utf-8") as file:
            json.dump(self.to_dict(), file, ensure_ascii=False)

    @classmethod
    def load(cls, path):
        """Read a grid from a JSON file. A bad file gives a ValueError."""
        try:
            with open(path, "r", encoding="utf-8") as file:
                data = json.load(file)
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ValueError(f"The file is not valid JSON: {error}") from None
        return cls.from_dict(data)


# ------------------------------------------------------------- patterns

@dataclass(frozen=True)
class Pattern:
    """A ready pattern. In the rows, "O" is a live cell."""

    key: str
    name: str
    rows: tuple

    def cells(self):
        """Return the (x, y) position of each live cell."""
        return [
            (x, y)
            for y, row in enumerate(self.rows)
            for x, char in enumerate(row)
            if char == "O"
        ]


# The names are in Latvian because the user sees them.
_PATTERN_LIST = (
    Pattern("glider", "Planieris", (
        ".O.",
        "..O",
        "OOO",
    )),
    Pattern("lwss", "Vieglais kosmosa kuģis (LWSS)", (
        ".O..O",
        "O....",
        "O...O",
        "OOOO.",
    )),
    Pattern("mwss", "Vidējais kosmosa kuģis (MWSS)", (
        "...O..",
        ".O...O",
        "O.....",
        "O....O",
        "OOOOO.",
    )),
    Pattern("hwss", "Smagais kosmosa kuģis (HWSS)", (
        "...OO..",
        ".O....O",
        "O......",
        "O.....O",
        "OOOOOO.",
    )),
    Pattern("pulsar", "Pulsārs", (
        "..OOO...OOO..",
        ".............",
        "O....O.O....O",
        "O....O.O....O",
        "O....O.O....O",
        "..OOO...OOO..",
        ".............",
        "..OOO...OOO..",
        "O....O.O....O",
        "O....O.O....O",
        "O....O.O....O",
        ".............",
        "..OOO...OOO..",
    )),
    Pattern("gosper_gun", "Gospera planieru lielgabals", (
        "........................O...........",
        "......................O.O...........",
        "............OO......OO............OO",
        "...........O...O....OO............OO",
        "OO........O.....O...OO..............",
        "OO........O...O.OO....O.O...........",
        "..........O.....O.......O...........",
        "...........O...O....................",
        "............OO......................",
    )),
    Pattern("r_pentomino", "R-pentomino", (
        ".OO",
        "OO.",
        ".O.",
    )),
    Pattern("acorn", "Zīle", (
        ".O.....",
        "...O...",
        "OO..OOO",
    )),
    Pattern("diehard", "Sīkstulis (Diehard)", (
        "......O.",
        "OO......",
        ".O...OOO",
    )),
    Pattern("pentadecathlon", "Pentadekatlons", (
        "..O....O..",
        "OO.OOOO.OO",
        "..O....O..",
    )),
    Pattern("blinker", "Mirkšķinātājs", (
        "OOO",
    )),
    Pattern("toad", "Krupis", (
        ".OOO",
        "OOO.",
    )),
    Pattern("beacon", "Bāka", (
        "OO..",
        "OO..",
        "..OO",
        "..OO",
    )),
    Pattern("block", "Bloks", (
        "OO",
        "OO",
    )),
    Pattern("beehive", "Bišu strops", (
        ".OO.",
        "O..O",
        ".OO.",
    )),
)

PATTERNS = {pattern.key: pattern for pattern in _PATTERN_LIST}


def normalize_cells(cells):
    """Move the cells so that the smallest x and y are 0. Sort them."""
    cells = list(cells)
    if not cells:
        return []
    min_x = min(x for x, _ in cells)
    min_y = min(y for _, y in cells)
    return sorted((x - min_x, y - min_y) for x, y in cells)


def cells_size(cells):
    """Return the width and height of the box around the cells."""
    cells = list(cells)
    if not cells:
        return 0, 0
    xs = [x for x, _ in cells]
    ys = [y for _, y in cells]
    return max(xs) - min(xs) + 1, max(ys) - min(ys) + 1


def rotate_cells(cells, turns=1):
    """Turn the cells clockwise by 90 degrees, `turns` times."""
    cells = normalize_cells(cells)
    for _ in range(turns % 4):
        _, height = cells_size(cells)
        cells = normalize_cells((height - 1 - y, x) for x, y in cells)
    return cells


def flip_cells(cells):
    """Mirror the cells from left to right."""
    cells = normalize_cells(cells)
    width, _ = cells_size(cells)
    return normalize_cells((width - 1 - x, y) for x, y in cells)
