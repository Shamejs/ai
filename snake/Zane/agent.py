"""Turnīra aģents: darbību izvēlas apmācītā Q-tabula."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for search_path in (ROOT, HERE):
    if str(search_path) in sys.path:
        sys.path.remove(str(search_path))
    sys.path.insert(0, str(search_path))

from snake import QTable

AGENT_NAME: str = "Zane Q-learning"
TABLE_PATH = Path(__file__).with_name("q_table.json")

_data = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
_table = QTable.from_json_data(_data)


def act(view) -> int:
    """Return a greedy table action; importing this module never starts training."""
    return _table.choose(view)
