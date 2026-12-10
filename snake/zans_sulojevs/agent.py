"""Tournament agent: a snake that plays with the learned Q table.

The import of this file does not start a training. The table comes from q_table.json.
The agent has no path search and no hand-written strategy. It reads learned values only.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from zans_core import Q_TABLE_PATH, load_tables, make_policy  # noqa: E402

AGENT_NAME = "Zans"

_tables, _meta = load_tables(Q_TABLE_PATH)
_policy = make_policy(_tables)


def act(view):
    """Return the action 0 (straight), 1 (right) or 2 (left) for this view."""
    return _policy(view)
