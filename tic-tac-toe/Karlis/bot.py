"""Turnira ieejas modulis Karlis bota failam."""

try:
    from .TicTacToe5 import (
        BOT_NAME,
        get_move,
        swap2_final_choice,
        swap2_propose,
        swap2_respond,
    )
except ImportError:
    import importlib.util
    from pathlib import Path

    module_path = Path(__file__).with_name("TicTacToe5.py")
    spec = importlib.util.spec_from_file_location("_karlis_tictactoe5", module_path)
    _implementation = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(_implementation)
    BOT_NAME = _implementation.BOT_NAME
    get_move = _implementation.get_move
    swap2_propose = _implementation.swap2_propose
    swap2_respond = _implementation.swap2_respond
    swap2_final_choice = _implementation.swap2_final_choice

__all__ = [
    "BOT_NAME",
    "get_move",
    "swap2_propose",
    "swap2_respond",
    "swap2_final_choice",
]
