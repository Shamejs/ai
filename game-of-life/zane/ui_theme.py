"""Colours, sizes and other settings shared by all the UI files."""
from pathlib import Path

COLUMNS = 60
ROWS = 40
INITIAL_CELL_SIZE = 14
MIN_CELL_SIZE = 4
MAX_CELL_SIZE = 40
SCROLL_PADDING_CELLS = 100
BACKGROUND = "#0b1220"
GRID = "#26354c"
ALIVE = "#59e1a5"
TEXT = "#e7edf7"
MUTED = "#91a0b7"
TOOL_SELECTED_BACKGROUND = "#2563eb"
TOOL_HOVER_BACKGROUND = "#3b82f6"
SP_HISTORY_MAX_STEPS = 200
SP_HISTORY_CELL_BUDGET = 400_000
CRASH_LOG_PATH = Path.home() / "conway_life_crash_log.txt"
