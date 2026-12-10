"""Full training: all experiments, the final Q table, and the data for the report.

    python snake/zans_sulojevs/train.py

The program writes q_table.json and report/data.json, then it builds report/report.html.
Training games use seeds from 100000 up. Model selection uses seeds 200 to 219.
The tournament seeds 42 to 61 serve only for the final numbers.
"""
import json
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from zans_core import (ALL_MAPS, COURSE_MAPS, EVAL_SEEDS, OWN_MAP, Q_TABLE_PATH, SEED,  # noqa: E402
                       QTable, Trainer, evaluate, make_policy, mean_score, play_game,
                       random_policy, save_tables)

REPORT_DIR = HERE / "report"
DATA_PATH = REPORT_DIR / "data.json"
VALIDATION_SEEDS = tuple(range(200, 220))
HEATMAP_SEEDS = tuple(range(1000, 1200))
SNAPSHOT_GAMES = (10, 100, 1000)
SNAPSHOT_MAP = "karte_2"
GIF_FRAME_LIMIT = 260
CHECKPOINT_EVERY = 500

# Each experiment changes one thing from the experiment before it.
EXPERIMENTS = [
    {"id": "E1", "title": "Bāzes aģents", "change": "basic_features, karte_1, ε = 0,1 nemainīgs",
     "features": ["basic"], "maps": ["karte_1"], "games": 1000,
     "eps": (0.1, 0.1), "alpha": 0.1, "gamma": 0.9, "shaping": 0.0},
    {"id": "E2", "title": "+ ε samazināšana", "change": "ε no 1,0 līdz 0,01 pirmajos 60 % spēļu",
     "features": ["basic"], "maps": ["karte_1"], "games": 1000,
     "eps": (1.0, 0.01), "alpha": 0.1, "gamma": 0.9, "shaping": 0.0},
    {"id": "E3", "title": "+ relatīvās pazīmes",
     "change": "ābola puse pret galvu, nevis debespuses (64 stāvokļi)",
     "features": ["relative"], "maps": ["karte_1"], "games": 1000,
     "eps": (1.0, 0.01), "alpha": 0.1, "gamma": 0.9, "shaping": 0.0},
    {"id": "E4", "title": "+ attālums un strupceļš",
     "change": "brīvais attālums 3 virzienos un pazīme “aiz gājiena ir par maz vietas”",
     "features": ["smart_nomem", "relative"], "maps": ["karte_1"], "games": 1000,
     "eps": (1.0, 0.01), "alpha": 0.1, "gamma": 0.9, "shaping": 0.0},
    {"id": "E5", "title": "+ treniņš 3 kartēs", "change": "karte_1, karte_2 un karte_3 pēc kārtas",
     "features": ["smart_nomem", "relative"], "maps": list(COURSE_MAPS), "games": 3000,
     "eps": (1.0, 0.01), "alpha": 0.1, "gamma": 0.9, "shaping": 0.0},
    {"id": "E6", "title": "+ apmeklēto šūnu atmiņa",
     "change": "pazīme “šajā šūnā jau biju kopš pēdējā ābola”, 12 000 spēļu",
     "features": ["smart", "relative"], "maps": list(COURSE_MAPS), "games": 12000,
     "eps": (1.0, 0.01), "alpha": 0.1, "gamma": 0.9, "shaping": 0.0, "best": True},
    {"id": "E7", "title": "E6 + cits atalgojums",
     "change": "treniņā +0,1 par soli tuvāk ābolam un −0,15 par soli tālāk",
     "features": ["smart", "relative"], "maps": list(COURSE_MAPS), "games": 12000,
     "eps": (1.0, 0.01), "alpha": 0.1, "gamma": 0.9, "shaping": 0.1},
]


def log(text):
    print(text, flush=True)


def course_average(scores):
    return sum(scores[name] for name in COURSE_MAPS) / len(COURSE_MAPS)


def evaluate_all(act_factory, seeds=EVAL_SEEDS):
    """Play all maps. Return mean scores and death causes for each map."""
    means, causes = {}, {}
    for map_name in ALL_MAPS:
        results = evaluate(act_factory(), map_name, seeds)
        means[map_name] = mean_score(results)
        causes[map_name] = dict(Counter(result["cause"] for result in results))
    return means, causes


def death_cells(act_factory, map_name):
    """Collect the cells where the snake died in many extra games."""
    cells = Counter()
    for seed in HEATMAP_SEEDS:
        result = play_game(act_factory(), map_name, seed)
        if result["cause"] in ("wall", "body", "loop"):
            cells[result["cell"]] += 1
    return [[r, c, n] for (r, c), n in sorted(cells.items())]


def record_game(tables, map_name=SNAPSHOT_MAP, seed=SEED):
    """Play one game and keep its first frames for a GIF."""
    result = play_game(make_policy(tables), map_name, seed, record=True)
    frames = [[[list(cell) for cell in snake], list(food) if food else None]
              for snake, food in result["frames"][:GIF_FRAME_LIMIT]]
    return {"score": result["score"], "cause": result["cause"], "frames": frames,
            "steps": len(result["frames"])}


def frozen(tables):
    """Copy the tables so that later training does not change them."""
    copies = []
    for table in tables:
        copy = QTable(table.feature_name, table.alpha, table.gamma)
        copy.q = table.copy_q()
        copies.append(copy)
    return copies


def run_experiment(config):
    """Train one experiment. Return (tables, record for the report)."""
    started = time.perf_counter()
    tables = [QTable(name, config["alpha"], config["gamma"]) for name in config["features"]]
    trainer = Trainer(tables, config["maps"], config["games"], config["eps"][0],
                      config["eps"][1], shaping=config["shaping"], seed=SEED)
    snapshots = {}
    best = {"score": -1.0, "tables": None, "game": 0}
    decay_end = trainer.eps_decay_games

    def on_game(tr):
        if config.get("best") and tr.game in SNAPSHOT_GAMES:
            snapshots[tr.game] = frozen(tables)
        # Model selection: keep the table with the best score in the validation games.
        if config.get("best") and tr.game >= decay_end and tr.game % CHECKPOINT_EVERY == 0:
            copy = frozen(tables)
            score = sum(mean_score(evaluate(make_policy(copy), name, VALIDATION_SEEDS))
                        for name in COURSE_MAPS) / len(COURSE_MAPS)
            log(f"    spēle {tr.game:>6}: validācijā vidēji {score:.1f} āboli")
            if score > best["score"]:
                best.update(score=score, tables=copy, game=tr.game)

    trainer.run(on_game)
    if best["tables"] is not None:
        tables = best["tables"]
    means, causes = evaluate_all(lambda: make_policy(tables))
    record = {key: config[key] for key in ("id", "title", "change", "games", "alpha", "gamma")}
    record.update(maps=", ".join(config["maps"]), eps=list(config["eps"]),
                  shaping=config["shaping"], scores=trainer.scores, means=means, causes=causes,
                  states=len(tables[0].q), seconds=round(time.perf_counter() - started, 1),
                  best=bool(config.get("best")), selected_game=best["game"],
                  validation=round(best["score"], 2) if best["tables"] else None)
    log(f"{config['id']} {config['title']:<28} "
        + "  ".join(f"{name}: {value:5.1f}" for name, value in means.items())
        + f"   kursa kartēs vidēji {course_average(means):.1f}   ({record['seconds']} s)")
    return tables, record, snapshots


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    REPORT_DIR.mkdir(exist_ok=True)
    log("Vērtēšana: 20 spēles katrā kartē, seed 42–61 (kā turnīrā).")

    random_means, random_causes = evaluate_all(lambda: random_policy(SEED))
    log("E0 Nejaušais aģents             "
        + "  ".join(f"{name}: {value:5.1f}" for name, value in random_means.items()))

    records, best_tables, baseline_tables, snapshots = [], None, None, {}
    for config in EXPERIMENTS:
        tables, record, snaps = run_experiment(config)
        records.append(record)
        if config["id"] == "E1":
            baseline_tables = tables
        if config.get("best"):
            best_tables, snapshots = tables, snaps

    best_record = next(record for record in records if record["best"])
    save_tables(Q_TABLE_PATH, best_tables, {
        "agent": "Zans", "experiment": best_record["id"], "games": best_record["games"],
        "selected_after_game": best_record["selected_game"], "alpha": best_record["alpha"],
        "gamma": best_record["gamma"], "seed": SEED, "trained_on": best_record["maps"]})
    log(f"Saglabāts {Q_TABLE_PATH.name}: {len(best_tables[0].q)} stāvokļi.")

    log("Ieraksta spēles “pirms un pēc” un bojāejas vietas ...")
    stages = [{"label": f"pēc {games} spēlēm", **record_game(snapshots[games])}
              for games in SNAPSHOT_GAMES]
    stages.append({"label": f"gala aģents ({best_record['selected_game']} spēles)",
                   **record_game(best_tables)})
    agents = {"random": lambda: random_policy(SEED),
              "baseline": lambda: make_policy(baseline_tables),
              "best": lambda: make_policy(best_tables)}
    heat = {name: {map_name: death_cells(factory, map_name) for map_name in ALL_MAPS}
            for name, factory in agents.items() if name != "random"}

    data = {
        "seed": SEED, "eval_seeds": [EVAL_SEEDS[0], EVAL_SEEDS[-1]],
        "validation_seeds": [VALIDATION_SEEDS[0], VALIDATION_SEEDS[-1]],
        "heatmap_games": len(HEATMAP_SEEDS), "maps": list(ALL_MAPS), "own_map": OWN_MAP,
        "random": {"means": random_means, "causes": random_causes},
        "experiments": records, "snapshot_map": SNAPSHOT_MAP, "stages": stages, "heat": heat,
    }
    DATA_PATH.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False),
                         encoding="utf-8")
    log(f"Saglabāts {DATA_PATH.relative_to(HERE)}.")

    import report
    report.build()


if __name__ == "__main__":
    main()
