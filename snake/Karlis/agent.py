"""Turnīra aģents: saglabātais drošais cikls ar Q-learning rezerves politiku."""
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cuska import VisitMemory, choose_model_action, load_q_table
from cycle import cycle_action, route_key

AGENT_NAME: str = "Karlis Q-learning + drošais cikls"

_model, _metadata = load_q_table()
_rng = random.Random(42)
_memory = VisitMemory()
_cycles = {
    key: tuple(tuple(tuple(cell) for cell in cycle) for cycle in candidates)
    for key, candidates in _metadata.get("cycles", {}).items()
}


def act(view) -> int:
    _memory.observe(view)
    key = route_key(view.height, view.width, view.walls)
    for cycle in _cycles.get(key, ()):
        action = cycle_action(view, cycle)
        if action is not None:
            return action
    return choose_model_action(view, _model, _memory, _rng)
