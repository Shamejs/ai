"""Čūsku turnīrs: katrs aģents spēlē vienas un tās pašas spēles visās kartēs."""
import importlib.util
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from snake_env import ACTIONS, SEED, SnakeEnv, map_names

GAMES_PER_MAP = 20
MAX_STEPS = 5000
MOVE_LIMIT = 0.05  # sekundes vienam gājienam


def load_agents():
    agents = []
    agent_paths = list(ROOT.glob("*/agent.py")) + list(ROOT.glob("*/*/agent.py"))
    for path in sorted(agent_paths):
        try:
            spec = importlib.util.spec_from_file_location(f"snake_{path.parent.name}", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            agents.append((str(getattr(module, "AGENT_NAME", path.parent.name)), module.act))
        except Exception as exc:
            print(f"[IZLAISTS] {path.parent.name}: {type(exc).__name__}: {exc}")
    return agents


def play(act, map_name, seed):
    """Izspēlē vienu spēli. Atgriež (āboli, kļūda vai None)."""
    env = SnakeEnv(map_name, seed)
    for _ in range(MAX_STEPS):
        started = time.perf_counter()
        try:
            action = act(env.view())
        except Exception as exc:
            return env.score, f"{type(exc).__name__}: {exc}"
        if time.perf_counter() - started > MOVE_LIMIT:
            return env.score, "pārsniegts laiks"
        if action not in ACTIONS:
            return env.score, f"nederīga darbība {action!r}"
        if env.step(action)[2]:
            break
    return env.score, None


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # vecāka konsole var nemācēt ā, ē, ķ
    maps, table = map_names(), []
    for name, act in load_agents():
        means, errors = [], []
        for map_name in maps:
            results = [play(act, map_name, SEED + game) for game in range(GAMES_PER_MAP)]
            means.append(sum(score for score, _ in results) / GAMES_PER_MAP)
            errors += [error for _, error in results if error]
        table.append((sum(means) / len(means), name, means, errors))
    print(f"{'Aģents':<24}" + "".join(f"{m:>10}" for m in maps) + f"{'Vidēji':>10}")
    for total, name, means, errors in sorted(table, key=lambda row: row[0], reverse=True):
        print(f"{name[:23]:<24}" + "".join(f"{m:>10.1f}" for m in means) + f"{total:>10.1f}")
        if errors:
            print(f"    kļūdas: {len(errors)}, pirmā: {errors[0]}")


if __name__ == "__main__":
    main()
