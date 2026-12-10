"""Tournament entry point for Klavs Snake V2."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent))

from core import load_model, make_policy  # noqa: E402

AGENT_NAME = "Klavs V2"
MODEL_PATH = HERE / "q_table.json"

if MODEL_PATH.is_file():
    _q_table, _metadata = load_model(MODEL_PATH)
else:
    _q_table, _metadata = {}, {}

_policy = make_policy(_q_table)


def act(view):
    return _policy(view)
