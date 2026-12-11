from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from snake_env import ACTIONS, SnakeEnv, next_cell

if __package__:
    from .agent import state_key
    from .learning import QTable, train_episode
    from .reporting import write_report
else:
    from agent import state_key
    from learning import QTable, train_episode
    from reporting import write_report


EPISODE_COUNTS = {"Bāzes Q-tabula": 1000, "Uzlabotas pazīmes": 1000, "Vairākas kartes": 2000}
MAPS = ("karte_1", "karte_2", "karte_3", "karte_4")


def epsilon_for(config: dict, episode: int) -> float:
    if config["decay"] is None:
        return config["epsilon"]
    return max(config["epsilon_min"], config["epsilon"] * config["decay"] ** episode)


def greedy_episode(table: QTable, mode: str, map_name: str, seed: int,
                   max_steps: int = 2500) -> dict:
    env = SnakeEnv(map_name, seed)
    view = env.view()
    for _ in range(max_steps):
        state = state_key(view, mode)
        values = table.values.get(state, [0.0, 0.0, 0.0])
        action = max(ACTIONS, key=lambda item: values[item])
        view, _, done = env.step(action)
        if done:
            break
    return {
        "score": env.score,
        "view": {
            "height": view.height,
            "width": view.width,
            "walls": [list(cell) for cell in sorted(view.walls)],
            "snake": [list(cell) for cell in view.snake],
            "food": list(view.food) if view.food is not None else None,
        },
    }


def train_experiment(config: dict, count: int, master_rng: random.Random,
                     snapshots: dict | None = None) -> tuple[QTable, list[int]]:
    table = QTable()
    scores = []
    map_rng = random.Random(42)
    for episode in range(count):
        map_name = map_rng.choice(config["maps"])
        env_seed = 1000 + config["seed_offset"] + episode
        env = SnakeEnv(map_name, env_seed)
        epsilon = epsilon_for(config, episode)
        score, _, _ = train_episode(
            env, table, config["feature_mode"], epsilon, config["alpha"], config["gamma"],
            master_rng, shaped_reward=config["shaped_reward"],
        )
        scores.append(score)
        if snapshots is not None and episode + 1 in (10, 100, 1000):
            snapshots[str(episode + 1)] = greedy_episode(
                table, config["feature_mode"], "karte_1", 100000 + episode + 1
            )
    return table, scores


def _death_reason(env: SnakeEnv, old_view, action: int, done: bool) -> tuple[str | None, tuple[int, int] | None]:
    if not done:
        return None, None
    if env.food is None:
        return None, None
    if env.hunger > len(env.free):
        return "Riņķošana", old_view.snake[0]
    target = next_cell(old_view, action)
    r, c = target
    if not (0 <= r < env.height and 0 <= c < env.width) or target in env.walls:
        heat_cell = (min(max(r, 0), env.height - 1), min(max(c, 0), env.width - 1))
        return "Siena/mala", heat_cell
    if target in old_view.snake[:-1]:
        return "Ķermenis", target
    return "Riņķošana", old_view.snake[0]


def evaluate(table: QTable | None, mode: str, random_policy: bool = False) -> dict:
    by_map = {}
    deaths = {}
    heatmaps = {}
    labels = ("Siena/mala", "Ķermenis", "Riņķošana")
    for map_name in MAPS:
        scores = []
        wins = 0
        reason_counts = {label: 0 for label in labels}
        heat = {}
        env_template = SnakeEnv(map_name, 42)
        for seed in range(42, 62):
            env = SnakeEnv(map_name, seed)
            rng = random.Random(seed)
            view = env.view()
            for _ in range(4000):
                old_view = view
                if random_policy:
                    action = rng.choice(ACTIONS)
                else:
                    if table is None:
                        raise ValueError("A Q table is required for a non-random policy")
                    values = table.values.get(state_key(view, mode), [0.0, 0.0, 0.0])
                    action = max(ACTIONS, key=lambda item: values[item])
                view, _, done = env.step(action)
                reason, cell = _death_reason(env, old_view, action, done)
                if done:
                    if reason is None:
                        wins += 1
                    else:
                        reason_counts[reason] += 1
                        key = f"{cell[0]},{cell[1]}"
                        heat[key] = heat.get(key, 0) + 1
                    break
            else:
                reason_counts["Riņķošana"] += 1
                r, c = view.snake[0]
                key = f"{r},{c}"
                heat[key] = heat.get(key, 0) + 1
            scores.append(env.score)
        by_map[map_name] = {
            "mean": sum(scores) / len(scores),
            "scores": scores,
            "wins": wins,
        }
        deaths[map_name] = reason_counts
        heatmaps[map_name] = {
            "height": env_template.height,
            "width": env_template.width,
            "walls": [list(cell) for cell in sorted(env_template.walls)],
            "counts": heat,
        }
    return {"by_map": by_map, "deaths": deaths, "heatmaps": heatmaps}


def run(output_dir: Path) -> dict:
    experiments = {
        "Bāzes Q-tabula": {
            "feature_mode": "basic", "maps": ["karte_1"], "alpha": 0.2, "gamma": 0.9,
            "epsilon": 0.2, "epsilon_min": 0.2, "decay": None, "shaped_reward": False,
            "seed_offset": 0,
        },
        "Uzlabotas pazīmes": {
            "feature_mode": "enhanced", "maps": ["karte_1"], "alpha": 0.12, "gamma": 0.95,
            "epsilon": 1.0, "epsilon_min": 0.05, "decay": 0.995, "shaped_reward": False,
            "seed_offset": 10000,
        },
        "Vairākas kartes": {
            "feature_mode": "enhanced", "maps": ["karte_1", "karte_2", "karte_3"],
            "alpha": 0.1, "gamma": 0.95, "epsilon": 1.0, "epsilon_min": 0.04,
            "decay": 0.997, "shaped_reward": True, "seed_offset": 20000,
        },
    }
    master_rng = random.Random(42)
    curves = {}
    tables = {}
    snapshots = {}
    best_config = experiments["Vairākas kartes"]
    for name, config in experiments.items():
        count = EPISODE_COUNTS[name]
        experiment_snapshots = snapshots if name == "Vairākas kartes" else None
        table, scores = train_experiment(config, count, master_rng, experiment_snapshots)
        tables[name] = table
        curves[name] = {"apples": scores, "episodes": count}
        print(f"{name}: {count} spēles; pēdējo 100 vidējais = {sum(scores[-100:]) / min(100, len(scores)):.2f}")

    best_table = tables["Vairākas kartes"]
    q_path = Path(__file__).with_name("q_table.json")
    best_table.save(q_path, best_config["feature_mode"], {
        "algorithm": "Q-learning",
        "episodes": EPISODE_COUNTS["Vairākas kartes"],
        "training_maps": best_config["maps"],
        "alpha": best_config["alpha"],
        "gamma": best_config["gamma"],
        "epsilon_schedule": "max(0.04, 1.0 * 0.997**episode)",
        "shaped_reward": True,
        "seed": 42,
    })

    baseline = tables["Bāzes Q-tabula"]
    agents = {
        "Nejaušais": evaluate(None, "basic", random_policy=True),
        "Bāzes Q": evaluate(baseline, "basic"),
        "Labākais Q": evaluate(best_table, "enhanced"),
    }
    results = {
        "maps": list(MAPS),
        "agents": {name: data["by_map"] for name, data in agents.items()},
        "deaths": agents["Labākais Q"]["deaths"],
        "death_labels": ["Siena/mala", "Ķermenis", "Riņķošana"],
        "heatmaps": agents["Labākais Q"]["heatmaps"],
        "evaluation_seeds": list(range(42, 62)),
    }
    write_report(output_dir / "report", curves, results, snapshots)
    for name, map_results in results["agents"].items():
        overall = sum(map_results[map_name]["mean"] for map_name in MAPS) / len(MAPS)
        print(f"{name}: kopējais vidējais = {overall:.2f}")
    print(f"Q-tabula: {q_path}")
    print(f"Atskaite: {output_dir / 'report' / 'report.html'}")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Apmāca Snake Q-learning aģentu un izveido atskaiti.")
    parser.add_argument("--output", type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    run(args.output.resolve())
