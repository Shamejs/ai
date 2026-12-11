"""Conway's Game of Life - start the game from here.

    python game_of_life.py

The code is split into these files, which must all be in the SAME folder:
    game_of_life.py     this file (starts the game)
    game_core.py        rules, patterns, game types, challenges, saved files
    game_server.py      multiplayer rules (GameRoom), LAN server and client
    game_ui.py          the main window (combines the ui_* parts below)
    ui_theme.py         colours and sizes
    ui_singleplayer.py  singleplayer sandbox, tutorial, challenges
    ui_lobby.py         multiplayer Host / Join form
    ui_multiplayer.py   multiplayer board, cards, preview, results
    ui_dialogs.py       rules, guide, options, achievements, replay
See README.md for details.
"""
import sys
from pathlib import Path

REQUIRED_FILES = (
    "game_core.py",
    "game_server.py",
    "game_ui.py",
    "ui_theme.py",
    "ui_singleplayer.py",
    "ui_lobby.py",
    "ui_multiplayer.py",
    "ui_dialogs.py",
)


def _check_files():
    folder = Path(__file__).resolve().parent
    missing = [name for name in REQUIRED_FILES if not (folder / name).exists()]
    if missing:
        print("Cannot start: these files are missing from the game folder:")
        for name in missing:
            print(f"    {name}")
        print(f"\nPut all of them in the same folder as game_of_life.py:\n    {folder}")
        sys.exit(1)


if __name__ == "__main__":
    _check_files()
    from game_ui import main

    main()
