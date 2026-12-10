"""Testa aģents: kustas nejauši. Atskaites punkts, ko jāpārspēj."""
import random

AGENT_NAME = "Nejausais"
_rng = random.Random(42)


def act(view):
    return _rng.choice((0, 1, 2))
