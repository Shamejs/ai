"""Reproducible Q-learning experiments and report-data generation.

Run from the repository root with: python snake/Karlis/train.py
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from snake_env import (ACTIONS, DIRECTIONS, REWARD_DEATH, REWARD_FOOD, REWARD_STEP, SEED,
                       SnakeEnv, View, is_deadly, next_cell)
from cuska import (Q_TABLE_PATH, VisitMemory, choose_action, choose_model_action,
                   new_model, save_q_table, shaped_reward, state_key, update_model,
                   update_q)
from cycle import cycle_action, find_cycle, route_key

REPORT_DIR = HERE / "report"
DATA_PATH = REPORT_DIR / "data.json"
MAX_STEPS = 5000
MAPS = ("karte_1", "karte_2", "karte_3")
EVAL_SEEDS = tuple(range(42, 62))
CYCLE_SEARCH_TIMEOUT = 3.0
EXPERIMENTS = (
    {"id": "E1", "title": "Bāzes pazīmes", "episodes": 1000, "maps": ("karte_1",),
     "extended": False, "epsilon": (0.1, 0.1)},
    {"id": "E2", "title": "ε samazināšana", "episodes": 1000, "maps": ("karte_1",),
     "extended": False, "epsilon": (1.0, 0.02)},
    {"id": "E3", "title": "Papildu lokālās pazīmes", "episodes": 1000, "maps": ("karte_1",),
     "extended": True, "epsilon": (1.0, 0.02)},
    {"id": "E4", "title": "Treniņš vairākās kartēs", "episodes": 6000, "maps": MAPS,
     "extended": False, "epsilon": (1.0, 0.02)},
)
MODEL_EXPERIMENTS = {
    "id": "E5", "title": "Atmiņa un progresīvs atalgojums",
    "episodes": 30000, "maps": MAPS, "alpha": 0.1, "gamma": 0.99,
}


class OwnMapEnv:
    """SnakeEnv-compatible environment for the submitted, untrained map."""

    def __init__(self, path, seed):
        rows = path.read_text(encoding="utf-8").split()
        if not rows or len({len(row) for row in rows}) != 1:
            raise ValueError(f"{path.name}: kartes rindām jābūt vienāda garuma")
        if any(set(row) - set("#.S") for row in rows):
            raise ValueError(f"{path.name}: atļauti tikai simboli # . S")
        starts = [(r, c) for r, row in enumerate(rows) for c, mark in enumerate(row)
                  if mark == "S"]
        if len(starts) != 1:
            raise ValueError(f"{path.name}: jābūt tieši vienam S")
        self.height, self.width = len(rows), len(rows[0])
        self.walls = frozenset((r, c) for r, row in enumerate(rows)
                               for c, mark in enumerate(row) if mark == "#")
        r, c = starts[0]
        self.start = ((r, c), (r, c - 1), (r, c - 2))
        if any(not (0 <= rr < self.height and 0 <= cc < self.width)
               or (rr, cc) in self.walls for rr, cc in self.start):
            raise ValueError(f"{path.name}: pa kreisi no S vajag 2 brīvas šūnas")
        self.free = [(r, c) for r in range(self.height) for c in range(self.width)
                     if (r, c) not in self.walls]
        self.rng = random.Random(seed)
        self.reset()

    def view(self):
        return View(self.height, self.width, self.walls, tuple(self.snake),
                    self.food, self.direction)

    def reset(self):
        self.snake = list(self.start)
        self.direction = 1
        self.score = 0
        self.hunger = 0
        self.done = False
        self._place_food()
        return self.view()

    def _place_food(self):
        empty = [cell for cell in self.free if cell not in self.snake]
        self.food = self.rng.choice(empty) if empty else None

    def step(self, action):
        if self.done:
            raise RuntimeError("Spēle beigusies, izsauc reset()")
        if action not in ACTIONS:
            raise ValueError(f"nederīga darbība: {action!r}")
        view = self.view()
        head = next_cell(view, action)
        self.direction = DIRECTIONS.index((head[0] - self.snake[0][0],
                                           head[1] - self.snake[0][1]))
        if is_deadly(view, head):
            self.done = True
            return self.view(), REWARD_DEATH, True
        self.snake.insert(0, head)
        if head == self.food:
            self.score += 1
            self.hunger = 0
            self._place_food()
            self.done = self.food is None
            return self.view(), REWARD_FOOD, self.done
        self.snake.pop()
        self.hunger += 1
        if self.hunger > len(self.free):
            self.done = True
            return self.view(), REWARD_DEATH, True
        return self.view(), REWARD_STEP, False


def new_env(map_name, seed):
    if map_name == "sava":
        return OwnMapEnv(HERE / "karte.txt", seed)
    return SnakeEnv(map_name, seed)


def episode(env, q_table=None, rng=None, epsilon=0.0, extended=True, learn=False,
            alpha=0.1, gamma=0.9, record=False, random_agent=False):
    view = env.reset()
    trajectory = []
    for _ in range(MAX_STEPS):
        if record:
            trajectory.append({"snake": [list(cell) for cell in view.snake],
                               "food": list(view.food) if view.food else None})
        if random_agent:
            action = rng.choice(ACTIONS)
        else:
            action = choose_action(view, q_table, rng, epsilon, extended)
        old_key = state_key(view, extended) if learn else None
        target = next_cell(view, action)
        view, reward, done = env.step(action)
        if learn:
            update_q(q_table, old_key, action, reward, state_key(view, extended), done,
                     alpha, gamma)
        if done:
            if reward == REWARD_FOOD:
                cause = "uzvara"
            elif is_deadly(env.view(), target):
                cause = "siena/ķermenis"
            else:
                cause = "riņķošana"
            if record:
                trajectory.append({"snake": [list(cell) for cell in view.snake],
                                   "food": list(view.food) if view.food else None})
            return {"score": env.score, "cause": cause, "cell": list(target),
                    "trajectory": trajectory}
    return {"score": env.score, "cause": "soļu limits", "cell": list(view.snake[0]),
            "trajectory": trajectory}


def train(config, offset):
    q_table = {}
    rng = random.Random(SEED)
    scores = []
    snapshots = {}
    for game in range(1, config["episodes"] + 1):
        map_name = config["maps"][(game - 1) % len(config["maps"])]
        env = new_env(map_name, 100000 + offset + game)
        start_epsilon, end_epsilon = config["epsilon"]
        fraction = (game - 1) / max(1, config["episodes"] - 1)
        epsilon = start_epsilon + (end_epsilon - start_epsilon) * fraction
        result = episode(env, q_table, rng, epsilon, config["extended"], True)
        scores.append(result["score"])
        if game in (10, 100, 1000):
            snapshots[game] = {key: values[:] for key, values in q_table.items()}
    return q_table, scores, snapshots


def episode_model(env, model, rng, epsilon=0.0, learn=False, record=False):
    view = env.reset()
    memory = VisitMemory()
    memory.observe(view)
    trajectory = []
    for _ in range(MAX_STEPS):
        if record:
            trajectory.append({"snake": [list(cell) for cell in view.snake],
                               "food": list(view.food) if view.food else None})
        action = choose_model_action(view, model, memory, rng, epsilon if learn else 0.0)
        old_view = view
        old_memory = memory.copy()
        target = next_cell(view, action)
        view, reward, done = env.step(action)
        if learn:
            reward = shaped_reward(old_view, view, reward, done, memory)
        if not done:
            memory.observe(view)
        if learn:
            update_model(model, old_view, old_memory, action, reward, view,
                         memory, done, MODEL_EXPERIMENTS["alpha"],
                         MODEL_EXPERIMENTS["gamma"])
        if done:
            if env.food is None and reward > 0:
                cause = "uzvara"
            elif is_deadly(env.view(), target):
                cause = "siena/ķermenis"
            else:
                cause = "riņķošana"
            if record:
                trajectory.append({"snake": [list(cell) for cell in view.snake],
                                   "food": list(view.food) if view.food else None})
            return {"score": env.score, "cause": cause, "cell": list(target),
                    "trajectory": trajectory}
    return {"score": env.score, "cause": "soļu limits", "cell": list(view.snake[0]),
            "trajectory": trajectory}


def copy_model(model):
    return {name: ({key: value[:] for key, value in table.items()}
                   if name != "smart_visits" else table.copy())
            for name, table in model.items()}


def train_model():
    model = new_model()
    rng = random.Random(SEED)
    scores = []
    training_wins = 0
    snapshots = {}
    episodes = MODEL_EXPERIMENTS["episodes"]
    decay_games = int(episodes * 0.65)
    best_model, best_wins, best_mean, selected_game = None, -1, -1.0, 0
    for game in range(1, episodes + 1):
        map_name = MODEL_EXPERIMENTS["maps"][(game - 1) % len(MODEL_EXPERIMENTS["maps"])]
        env = new_env(map_name, 800000 + game)
        progress = min(1.0, (game - 1) / max(1, decay_games - 1))
        epsilon = 1.0 + (0.01 - 1.0) * progress
        result = episode_model(env, model, rng, epsilon=epsilon, learn=True)
        scores.append(result["score"])
        training_wins += result["cause"] == "uzvara"
        if game in (10, 100, 1000):
            snapshots[game] = copy_model(model)
        if game >= decay_games and game % 1000 == 0:
            validation = [result for map_name in MAPS
                          for result in evaluate_model(model, map_name, range(200, 220))]
            validation_wins = sum(result["cause"] == "uzvara" for result in validation)
            score = mean(validation)
            if validation_wins > best_wins or \
                    (validation_wins == best_wins and score > best_mean):
                best_model = copy_model(model)
                best_wins, best_mean, selected_game = validation_wins, score, game
            print(f"  Validācija pēc {game} spēlēm: {validation_wins} uzvaras, "
                  f"vidēji {score:.1f} āboli", flush=True)
        if game % 10000 == 0:
            recent = scores[-1000:]
            print(f"  E5 {game}/{episodes}: pēdējo 1000 spēļu vidējais "
                  f"{sum(recent) / len(recent):.1f}, labākais {max(scores)}",
                  flush=True)
    return best_model or model, scores, snapshots, selected_game, training_wins


def evaluate_agent(q_table, extended, map_name, seeds, random_agent=False):
    results = []
    for seed in seeds:
        rng = random.Random(seed)
        result = episode(new_env(map_name, seed), q_table, rng, extended=extended,
                         random_agent=random_agent)
        results.append(result)
    return results


def evaluate_model(model, map_name, seeds):
    return [episode_model(new_env(map_name, seed), model, random.Random(seed))
            for seed in seeds]


def mean(results):
    return sum(result["score"] for result in results) / len(results)


def build_cycles():
    cycles, cycle_maps = {}, {}
    for map_name in (*MAPS, "sava"):
        path = HERE / "karte.txt" if map_name == "sava" else ROOT / "maps" / f"{map_name}.txt"
        rows = path.read_text(encoding="utf-8").split()
        env = new_env(map_name, SEED)
        key = route_key(env.height, env.width, env.walls)
        last_error = None
        for cycle_seed in range(SEED, SEED + 10):
            try:
                cycle = find_cycle(rows, seed=cycle_seed, timeout=CYCLE_SEARCH_TIMEOUT)
                break
            except TimeoutError as error:
                last_error = error
            except ValueError as error:
                if "Hamiltona cikls nav atrasts" not in str(error):
                    raise
                last_error = error
        else:
            raise RuntimeError(f"{map_name}: ciklu neizdevās atrast") from last_error
        candidates = cycles.setdefault(key, [])
        if cycle not in candidates:
            candidates.append(cycle)
        cycle_maps[map_name] = {
            "key": key, "seed": cycle_seed, "cycle_index": candidates.index(cycle),
            "cells": len(cycle),
        }
    return cycles, cycle_maps


def evaluate_cycle(env, cycle, max_steps):
    env.reset()
    for steps in range(1, max_steps + 1):
        action = cycle_action(env.view(), cycle)
        if action is None:
            raise RuntimeError("Čūska vairs neatbilst drošā cikla maršrutam")
        _, _, done = env.step(action)
        if done:
            return {"score": env.score, "won": env.food is None, "steps": steps}
    raise RuntimeError("Drošā cikla spēle pārsniedza teorētisko soļu robežu")


def evaluate_cycles(cycles, cycle_maps):
    results = {}
    for map_name, route in cycle_maps.items():
        cycle = cycles[route["key"]][route["cycle_index"]]
        per_game = []
        for seed in EVAL_SEEDS:
            env = new_env(map_name, seed)
            per_game.append(evaluate_cycle(env, cycle, len(env.free) ** 2))
        results[map_name] = {
            "games": len(per_game), "wins": sum(game["won"] for game in per_game),
            "mean": round(mean(per_game), 2),
            "max_steps": max(game["steps"] for game in per_game),
        }
    return results


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    REPORT_DIR.mkdir(exist_ok=True)
    experiment_rows = []
    stages = []

    for index, config in enumerate(EXPERIMENTS):
        print(f"{config['id']}: {config['title']} ({config['episodes']} spēles)", flush=True)
        q_table, scores, snapshots = train(config, index * 10000)
        means = {}
        for map_name in (*MAPS, "sava"):
            results = evaluate_agent(q_table, config["extended"], map_name, EVAL_SEEDS)
            means[map_name] = round(mean(results), 2)
        row = {
            "id": config["id"], "title": config["title"],
            "episodes": config["episodes"], "maps": list(config["maps"]),
            "epsilon": list(config["epsilon"]), "extended": config["extended"],
            "states": len(q_table), "scores": scores, "means": means,
        }
        experiment_rows.append(row)
        print("  " + ", ".join(f"{name}: {score:.1f}" for name, score in means.items()),
              flush=True)
        if config["id"] == "E4":
            for game in (10, 100, 1000):
                if game in snapshots:
                    result = episode(new_env("karte_1", 300000 + game), snapshots[game],
                                     random.Random(SEED), extended=config["extended"], record=True)
                    stages.append({"game": game, "score": result["score"],
                                   "trajectory": result["trajectory"]})

    print(f"{MODEL_EXPERIMENTS['id']}: {MODEL_EXPERIMENTS['title']} "
          f"({MODEL_EXPERIMENTS['episodes']} spēles)", flush=True)
    final_model, model_scores, model_snapshots, selected_game, training_wins = train_model()
    model_means = {}
    for map_name in (*MAPS, "sava"):
        model_means[map_name] = round(mean(evaluate_model(
            final_model, map_name, EVAL_SEEDS)), 2)
    experiment_rows.append({
        "id": MODEL_EXPERIMENTS["id"], "title": MODEL_EXPERIMENTS["title"],
        "episodes": MODEL_EXPERIMENTS["episodes"], "maps": list(MODEL_EXPERIMENTS["maps"]),
        "epsilon": [1.0, 0.01], "extended": True,
        "states": len(final_model["smart"]), "scores": model_scores,
        "means": model_means, "selected_game": selected_game,
        "training_wins": training_wins,
    })
    for game in (10, 100, 1000):
        result = episode_model(new_env("karte_1", 900000 + game),
                               model_snapshots[game], random.Random(SEED), record=True)
        stages.append({"game": game, "score": result["score"],
                       "trajectory": result["trajectory"]})

    random_means = {}
    for map_name in (*MAPS, "sava"):
        random_means[map_name] = round(mean(evaluate_agent(
            {}, False, map_name, EVAL_SEEDS, random_agent=True)), 2)

    causes, heat = {}, {}
    for map_name in (*MAPS, "sava"):
        results = evaluate_model(final_model, map_name, EVAL_SEEDS)
        causes[map_name] = dict(Counter(result["cause"] for result in results))
        cells = Counter(tuple(result["cell"]) for result in results
                        if result["cause"] == "siena/ķermenis")
        heat[map_name] = [[r, c, n] for (r, c), n in sorted(cells.items())]

    cycles, cycle_maps = build_cycles()
    cycle_results = evaluate_cycles(cycles, cycle_maps)
    save_q_table(final_model, {
        "agent": "Karlis Q-learning + drošais cikls",
        "experiment": MODEL_EXPERIMENTS["id"],
        "episodes": MODEL_EXPERIMENTS["episodes"],
        "alpha": MODEL_EXPERIMENTS["alpha"], "gamma": MODEL_EXPERIMENTS["gamma"],
        "seed": SEED, "trained_maps": list(MAPS),
        "controller": "safe_cycle_with_memory_q_fallback",
        "selected_game": selected_game,
        "policy": "Hamiltona cikls ar Q-learning rezerves politiku",
        "cycles": {key: candidates for key, candidates in cycles.items()},
        "cycle_maps": cycle_maps,
    })
    data = {
        "seed": SEED, "evaluation_seeds": [EVAL_SEEDS[0], EVAL_SEEDS[-1]],
        "maps": list(MAPS), "own_map": "sava",
        "random_means": random_means, "experiments": experiment_rows,
        "final_means": model_means, "causes": causes,
        "heat": heat, "stages": stages, "training_wins": training_wins,
        "selected_game": selected_game, "cycle_results": cycle_results,
    }
    DATA_PATH.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")),
                         encoding="utf-8")
    import report
    report.build(data)
    print(f"Q tabula: {Q_TABLE_PATH}")
    print(f"Atskaite: {REPORT_DIR / 'report.html'}")


if __name__ == "__main__":
    main()
