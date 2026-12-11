"""Train, evaluate, and report the Ance Q-learning snake."""

from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import snake_env
from snake_env import ACTIONS, SnakeEnv, next_cell

from ance_features import VisitMemory, state_key
from learning import (
    QTable,
    build_q_backoff,
    ensemble_q_values,
    linear_epsilon,
    q_values_for_state,
    train_episode,
)
from reporting import write_report


MAPS = tuple(snake_env.map_names()) + ("karte",)
EVALUATION_SEEDS = tuple(range(42, 62))
SNAPSHOT_EPISODES = (10, 100, 1000)
EXPERIMENTS = {
    "Bāzes Q": {
        "episodes": 1000,
        "feature_mode": "basic",
        "maps": ("karte_1",),
        "alpha": 0.20,
        "gamma": 0.90,
        "epsilon": 0.20,
        "epsilon_min": 0.20,
        "epsilon_decay_episodes": None,
        "shaped_reward": False,
        "seed_offset": 0,
    },
    "Uzlabotas pazīmes": {
        "episodes": 3000,
        "feature_mode": "enhanced",
        "maps": ("karte_1",),
        "alpha": 0.12,
        "gamma": 0.95,
        "epsilon": 1.0,
        "epsilon_min": 0.02,
        "epsilon_decay_episodes": 1950,
        "shaped_reward": False,
        "seed_offset": 10000,
    },
    "Vairāku karšu Q": {
        "episodes": 180000,
        "feature_mode": "enhanced",
        "maps": tuple(snake_env.map_names()),
        "alpha": 0.10,
        "gamma": 0.90,
        "epsilon": 1.0,
        "epsilon_min": 0.01,
        "epsilon_decay_episodes": 58500,
        "shaped_reward": False,
        "seed_offset": 20000,
    },
}
DEATH_LABELS = ("Siena/mala", "Ķermenis", "Riņķošana")


def make_env(map_name: str, seed: int) -> SnakeEnv:
    """Create the personal-map environment without adding it to shared maps."""
    if map_name != "karte":
        return SnakeEnv(map_name, seed)
    original_maps_dir = snake_env.MAPS_DIR
    try:
        snake_env.MAPS_DIR = HERE
        return SnakeEnv(map_name, seed)
    finally:
        snake_env.MAPS_DIR = original_maps_dir


def epsilon_for(config: dict, episode: int) -> float:
    decay_episodes = config["epsilon_decay_episodes"]
    if decay_episodes is None:
        return config["epsilon"]
    return linear_epsilon(
        episode, config["epsilon"], config["epsilon_min"], decay_episodes
    )


def _view_data(view) -> dict:
    return {
        "height": view.height,
        "width": view.width,
        "walls": [list(cell) for cell in sorted(view.walls)],
        "snake": [list(cell) for cell in view.snake],
        "food": list(view.food) if view.food is not None else None,
    }


def greedy_episode(
    table: QTable,
    feature_mode: str,
    map_name: str,
    seed: int,
    max_steps: int = 5000,
) -> dict:
    env = make_env(map_name, seed)
    view = env.view()
    memory = VisitMemory()
    memory.observe(view)
    backoff = build_q_backoff(table.values)
    for _ in range(max_steps):
        values = q_values_for_state(
            state_key(view, feature_mode, memory), table.values, backoff
        )
        action = max(ACTIONS, key=lambda candidate: values[candidate])
        view, _, done = env.step(action)
        if done:
            break
        memory.observe(view)
    return {"score": env.score, "view": _view_data(view)}


def train_experiment(
    name: str,
    config: dict,
    rng: random.Random,
    capture_snapshots: bool = False,
    checkpoint_episode: int | None = None,
    on_checkpoint: Callable[[QTable], None] | None = None,
) -> tuple[QTable, list[int], dict]:
    table = QTable()
    scores: list[int] = []
    snapshots = {}
    for episode in range(config["episodes"]):
        map_name = config["maps"][episode % len(config["maps"])]
        env = make_env(map_name, 1000 + config["seed_offset"] + episode)
        epsilon = epsilon_for(config, episode)
        score, _, _ = train_episode(
            env,
            table,
            config["feature_mode"],
            epsilon,
            config["alpha"],
            config["gamma"],
            rng,
            shaped_reward=config["shaped_reward"],
        )
        scores.append(score)

        episode_number = episode + 1
        if episode_number == checkpoint_episode and on_checkpoint is not None:
            on_checkpoint(table)
        if capture_snapshots and episode_number in SNAPSHOT_EPISODES:
            snapshots[str(episode_number)] = greedy_episode(
                table,
                config["feature_mode"],
                "karte_1",
                100000 + episode_number,
            )
        if episode_number % 100 == 0:
            recent = scores[-100:]
            print(
                f"{name}: {episode_number}/{config['episodes']} spēles, "
                f"pēdējo 100 vidējais {sum(recent) / len(recent):.2f}"
            )

    return table, scores, snapshots


def _death_result(env: SnakeEnv, old_view, action: int) -> tuple[str | None, tuple[int, int] | None]:
    if env.food is None:
        return None, None
    if env.hunger > len(env.free):
        return "Riņķošana", old_view.snake[0]

    target = next_cell(old_view, action)
    row, column = target
    if not (0 <= row < env.height and 0 <= column < env.width) or target in env.walls:
        cell = (
            min(max(row, 0), env.height - 1),
            min(max(column, 0), env.width - 1),
        )
        return "Siena/mala", cell
    if target in old_view.snake[:-1]:
        return "Ķermenis", target
    return "Riņķošana", old_view.snake[0]


def evaluate_agent(
    table: QTable | None,
    feature_mode: str,
    random_policy: bool = False,
    ensemble_tables: tuple[tuple[QTable, float], ...] | None = None,
) -> dict:
    map_results = {}
    deaths = {}
    heatmaps = {}
    models = ensemble_tables or (((table, 1.0),) if table is not None else ())
    q_models = [
        (model.values, build_q_backoff(model.values), weight)
        for model, weight in models
    ]

    for map_name in MAPS:
        template = make_env(map_name, 42)
        scores = []
        wins = 0
        death_counts = {label: 0 for label in DEATH_LABELS}
        heat_counts: dict[str, int] = {}

        for seed in EVALUATION_SEEDS:
            env = make_env(map_name, seed)
            rng = random.Random(seed)
            memory = VisitMemory()
            memory.observe(env.view())
            for _ in range(5000):
                old_view = env.view()
                if random_policy:
                    action = rng.choice(ACTIONS)
                else:
                    if table is None:
                        raise ValueError("A Q-table is required for a learned agent.")
                    values = ensemble_q_values(
                        state_key(old_view, feature_mode, memory), q_models
                    )
                    action = max(ACTIONS, key=lambda candidate: values[candidate])

                next_view, _, done = env.step(action)
                if not done:
                    memory.observe(next_view)
                if done:
                    cause, cell = _death_result(env, old_view, action)
                    if cause is None:
                        wins += 1
                    elif cell is not None:
                        death_counts[cause] += 1
                        key = f"{cell[0]},{cell[1]}"
                        heat_counts[key] = heat_counts.get(key, 0) + 1
                    break
            scores.append(env.score)

        map_results[map_name] = {
            "mean": sum(scores) / len(scores),
            "scores": scores,
            "wins": wins,
        }
        deaths[map_name] = death_counts
        heatmaps[map_name] = {
            "height": template.height,
            "width": template.width,
            "walls": [list(cell) for cell in sorted(template.walls)],
            "counts": heat_counts,
        }

    return {"by_map": map_results, "deaths": deaths, "heatmaps": heatmaps}


def run() -> dict:
    output_dir = HERE
    output_dir.mkdir(parents=True, exist_ok=True)
    tables = {}
    curves = {}
    snapshots = {}
    checkpoint_tables: dict[str, QTable] = {}

    def save_checkpoint(table: QTable) -> None:
        checkpoint = QTable()
        checkpoint.values = {
            state: list(row) for state, row in table.values.items()
        }
        config = EXPERIMENTS["Vairāku karšu Q"]
        checkpoint.save(
            output_dir / "q_table_90k.json",
            "enhanced",
            {
                "algorithm": "Q-learning checkpoint",
                "episodes": 90000,
                "training_maps": list(config["maps"]),
                "alpha": config["alpha"],
                "gamma": config["gamma"],
                "epsilon_schedule": "linear 1.0 -> 0.01 over 58,500 episodes",
                "shaped_reward": config["shaped_reward"],
                "ensemble_weight": 0.30,
                "random_seed": 42,
            },
        )
        checkpoint_tables["early"] = checkpoint

    for name, config in EXPERIMENTS.items():
        table, scores, episode_snapshots = train_experiment(
            name,
            config,
            random.Random(42),
            capture_snapshots=(name == "Vairāku karšu Q"),
            checkpoint_episode=(
                90000 if name == "Vairāku karšu Q" else None
            ),
            on_checkpoint=(
                save_checkpoint if name == "Vairāku karšu Q" else None
            ),
        )
        tables[name] = table
        curves[name] = {"apples": scores, "episodes": len(scores)}
        if episode_snapshots:
            snapshots = episode_snapshots

    selected = tables["Vairāku karšu Q"]
    if "early" not in checkpoint_tables:
        raise RuntimeError("The 90,000-episode ensemble checkpoint was not saved.")
    early_checkpoint = checkpoint_tables["early"]
    selected.save(
        output_dir / "q_table.json",
        "enhanced",
        {
            "algorithm": "Q-learning",
            "episodes": EXPERIMENTS["Vairāku karšu Q"]["episodes"],
            "training_maps": list(EXPERIMENTS["Vairāku karšu Q"]["maps"]),
            "alpha": EXPERIMENTS["Vairāku karšu Q"]["alpha"],
            "gamma": EXPERIMENTS["Vairāku karšu Q"]["gamma"],
            "epsilon_schedule": (
                f"linear 1.0 -> 0.01 over "
                f"{EXPERIMENTS['Vairāku karšu Q']['epsilon_decay_episodes']:,} "
                "episodes"
            ),
            "shaped_reward": EXPERIMENTS["Vairāku karšu Q"]["shaped_reward"],
            "unseen_state_fallback": (
                "mean Q by first 14 features, then first 12"
            ),
            "ensemble_checkpoint": "q_table_90k.json",
            "checkpoint_weight": 0.30,
            "training_environment_seed_start": 21000,
            "random_seed": 42,
        },
    )

    evaluated = {
        "Nejaušais": evaluate_agent(None, "basic", random_policy=True),
        "Bāzes Q": evaluate_agent(tables["Bāzes Q"], "basic"),
        "Labākais Q": evaluate_agent(
            selected,
            "enhanced",
            ensemble_tables=(
                (early_checkpoint, 0.30),
                (selected, 0.70),
            ),
        ),
    }
    results = {
        "maps": list(MAPS),
        "agents": {
            name: result["by_map"] for name, result in evaluated.items()
        },
        "deaths": evaluated["Labākais Q"]["deaths"],
        "death_labels": list(DEATH_LABELS),
        "heatmaps": evaluated["Labākais Q"]["heatmaps"],
        "evaluation_seeds": list(EVALUATION_SEEDS),
        "unseen_state_fallback": (
            "Mean Q-values over matching first 14 features, then first 12."
        ),
        "ensemble_weights": {
            "q_table_90k.json": 0.30,
            "q_table.json": 0.70,
        },
        "experiments": {
            name: {
                "episodes": config["episodes"],
                "feature_mode": config["feature_mode"],
                "training_maps": list(config["maps"]),
                "alpha": config["alpha"],
                "gamma": config["gamma"],
                "epsilon_start": config["epsilon"],
                "epsilon_min": config["epsilon_min"],
                "epsilon_decay_episodes": config["epsilon_decay_episodes"],
                "shaped_reward": config["shaped_reward"],
            }
            for name, config in EXPERIMENTS.items()
        },
        "learning_curves": {
            name: curve["apples"] for name, curve in curves.items()
        },
        "snapshot_scores": {
            episode: snapshot["score"]
            for episode, snapshot in snapshots.items()
        },
    }
    write_report(output_dir / "report", curves, results, snapshots)

    for agent_name, maps in results["agents"].items():
        overall = sum(maps[name]["mean"] for name in MAPS) / len(MAPS)
        print(f"{agent_name}: visu karšu vidējais = {overall:.2f}")
    print(f"Q-tabula saglabāta: {output_dir / 'q_table.json'}")
    print(f"Atskaite saglabāta: {output_dir / 'report' / 'report.html'}")
    return results


if __name__ == "__main__":
    run()
