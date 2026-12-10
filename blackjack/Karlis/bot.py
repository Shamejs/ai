"""Tournament entry point; strategy implementation lives in MonteCarloBot.py."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


_implementation_path = Path(__file__).with_name("MonteCarloBot.py")
_spec = spec_from_file_location("_karlis_monte_carlo_bot", _implementation_path)
if _spec is None or _spec.loader is None:
    raise ImportError(f"Cannot load blackjack strategy from {_implementation_path}")
_implementation = module_from_spec(_spec)
_spec.loader.exec_module(_implementation)

BOT_NAME = _implementation.BOT_NAME
place_bet = _implementation.place_bet
decide_action = _implementation.decide_action
