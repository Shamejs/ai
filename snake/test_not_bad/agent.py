"""Turnīra aģents: iemācītā Q tabula no q_table.json, ε = 0. Importējot neko netrenē."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eduards_core import FEATURES, Q_PATH, QAgent  # noqa: E402

AGENT_NAME = "Eduards (test_not_bad)"
_agent = QAgent.load(Q_PATH)
_features = FEATURES[_agent.features][0]


def act(view):
    q = _agent.q.get("".join(map(str, _features(view))), (0.0, 0.0, 0.0))
    return max(range(3), key=lambda a: q[a])
