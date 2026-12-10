"""Train, validate, and save Klavs V2 with tabular Q-learning."""
import argparse
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))

from core import QTrainer, copy_table, play_game, save_model  # noqa: E402
from snake_env import SEED, map_names  # noqa: E402

COURSE_MAPS = ("karte_1", "karte_2", "karte_3")
TRAIN_SEED_BASE = 100_000
VALIDATION_SEEDS = tuple(range(200, 220))
TOURNAMENT_SEEDS = tuple(range(SEED, SEED + 20))
MODEL_PATH = HERE / "q_table.json"
RESULTS_PATH = HERE / "results.json"
EPSILON_START = 1.0
EPSILON_END = 0.02


def evaluate(q_table, maps, seeds):
    per_map = {}
    for map_name in maps:
        games = [play_game(q_table, map_name, seed) for seed in seeds]
        per_map[map_name] = {
            "scores": [game["score"] for game in games],
            "mean": sum(game["score"] for game in games) / len(games),
            "causes": {},
            "death_cells": {},
        }
        for game in games:
            cause = game["cause"]
            per_map[map_name]["causes"][cause] = (
                per_map[map_name]["causes"].get(cause, 0) + 1
            )
            if cause in ("wall", "body"):
                cell = ",".join(str(value) for value in game["cell"])
                per_map[map_name]["death_cells"][cell] = (
                    per_map[map_name]["death_cells"].get(cell, 0) + 1
                )
    return per_map


def course_average(scores):
    return sum(scores[map_name]["mean"] for map_name in COURSE_MAPS) / len(COURSE_MAPS)


def train(episodes=20_000, checkpoint_every=5_000, seed=SEED):
    if episodes < 1 or checkpoint_every < 1:
        raise ValueError("episodes and checkpoint_every must be positive.")
    rng = random.Random(seed)
    trainer = QTrainer(seed=seed)
    training_scores = []
    checkpoints = []
    best_q, best_validation = {}, -1.0
    started = time.perf_counter()

    for episode in range(episodes):
        map_name = COURSE_MAPS[episode % len(COURSE_MAPS)]
        trainer.start_episode(map_name, TRAIN_SEED_BASE + episode)
        epsilon_progress = min(1.0, episode / max(1, int(episodes * 0.8)))
        epsilon = EPSILON_START + (EPSILON_END - EPSILON_START) * epsilon_progress
        while not trainer.finished:
            trainer.step(epsilon)
        training_scores.append(trainer.env.score)

        finished_count = episode + 1
        if finished_count % checkpoint_every and finished_count != episodes:
            continue

        validation = evaluate(trainer.q_table, COURSE_MAPS, VALIDATION_SEEDS)
        validation_mean = course_average(validation)
        checkpoints.append({
            "episode": finished_count,
            "course_mean": validation_mean,
            "maps": {name: row["mean"] for name, row in validation.items()},
        })
        print(
            f"{finished_count:>7} epizodes: validācijas vidējais "
            f"{validation_mean:.2f} āboli; stāvokļi {len(trainer.q_table)}",
            flush=True,
        )
        if validation_mean > best_validation:
            best_validation = validation_mean
            best_q = copy_table(trainer.q_table)
            save_model(MODEL_PATH, best_q, {
                "selected_episode": finished_count,
                "validation_mean": round(best_validation, 4),
                "alpha": trainer.alpha,
                "gamma": trainer.gamma,
                "training_seed": seed,
                "training_maps": list(COURSE_MAPS),
                "validation_seeds": [VALIDATION_SEEDS[0], VALIDATION_SEEDS[-1]],
            })

    final_scores = evaluate(best_q, map_names(), TOURNAMENT_SEEDS)
    metadata = {
        "selected_episode": max(
            checkpoints,
            key=lambda row: row["course_mean"],
        )["episode"],
        "validation_mean": round(best_validation, 4),
        "alpha": trainer.alpha,
        "gamma": trainer.gamma,
        "training_episodes": episodes,
        "training_seed": seed,
        "training_maps": list(COURSE_MAPS),
        "validation_seeds": [VALIDATION_SEEDS[0], VALIDATION_SEEDS[-1]],
        "tournament_seeds": [TOURNAMENT_SEEDS[0], TOURNAMENT_SEEDS[-1]],
        "elapsed_seconds": round(time.perf_counter() - started, 1),
    }
    save_model(MODEL_PATH, best_q, metadata)
    results = {
        "metadata": metadata,
        "training_scores": training_scores,
        "checkpoints": checkpoints,
        "final": final_scores,
    }
    RESULTS_PATH.write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    from report import build

    build()
    for map_name, row in final_scores.items():
        print(f"Turnīrs {map_name}: {row['mean']:.2f} āboli")
    total = sum(row["mean"] for row in final_scores.values()) / len(final_scores)
    print(f"Oficiālais vidējais visās kartēs: {total:.2f} āboli")
    print(f"Modelis izvēlēts validācijā: {best_validation:.2f} āboli")
    print(f"Atskaite: {HERE / 'report' / 'report.html'}")
    return results


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=int, default=20_000)
    parser.add_argument("--checkpoint-every", type=int, default=5_000)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    train(args.episodes, args.checkpoint_every, args.seed)


if __name__ == "__main__":
    main()
