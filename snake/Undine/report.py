"""Generate a self-contained HTML report for Undine's trained snake."""
import html
import json
import statistics
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for import_path in (HERE, ROOT):
    if str(import_path) not in sys.path:
        sys.path.insert(0, str(import_path))

from agent import SnakeAgent, load_q_table
from snake_env import SnakeEnv, is_deadly, map_names, next_cell

REPORT_DIR = HERE / "report"
REPORT_PATH = REPORT_DIR / "report.html"
HISTORY_PATH = HERE / "training_history.json"
GAMES_PER_MAP = 20
MAX_STEPS = 400
EVALUATION_SEED = 700_000
CAUSE_LABELS = {
    "wall": "Siena vai kartes mala",
    "body": "Pašas ķermenis",
    "hunger": "Pārāk ilgi bez ābola",
    "board_full": "Aizpildīts viss laukums",
    "step_limit": "Sasniegts gājienu limits",
}


def play_game(map_name, seed, q_table):
    env = SnakeEnv(map_name, seed)
    agent = SnakeAgent(q_table, seed)
    view = env.view()
    for step_number in range(1, MAX_STEPS + 1):
        action = agent.act(view)
        old_view = view
        target = next_cell(old_view, action)
        view, _, done = env.step(action)
        if not done:
            continue
        if view.food is None:
            cause = "board_full"
        elif not (0 <= target[0] < view.height and 0 <= target[1] < view.width) or target in view.walls:
            cause = "wall"
        elif target in old_view.snake[:-1]:
            cause = "body"
        elif env.hunger > len(env.free):
            cause = "hunger"
        else:
            cause = "step_limit"
        return env.score, step_number, cause
    return env.score, MAX_STEPS, "step_limit"


def load_history():
    if not HISTORY_PATH.exists():
        return None
    with HISTORY_PATH.open(encoding="utf-8") as file:
        history = json.load(file)
    scores = history.get("scores")
    if not isinstance(scores, list) or any(type(score) is not int for score in scores):
        raise ValueError(f"{HISTORY_PATH.name}: nederīgs spēļu rezultātu saraksts")
    return history


def learning_chart(scores):
    if not scores:
        return (
            '<p class="notice">Apmācības rezultātu vēsture vēl nav saglabāta. '
            "Tā tiks pievienota pēc nākamās 10 000 spēļu apmācības.</p>"
        )

    width, height = 840, 280
    left, right, top, bottom = 54, 18, 24, 42
    max_score = max(1, max(scores))
    stride = max(1, len(scores) // 500)
    points = []
    for index in range(0, len(scores), stride):
        x = left + index * (width - left - right) / max(1, len(scores) - 1)
        window = scores[max(0, index - 49):index + 1]
        average = statistics.mean(window)
        y = top + (max_score - average) * (height - top - bottom) / max_score
        points.append(f"{x:.1f},{y:.1f}")
    polyline = " ".join(points)
    return (
        f'<svg viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="Pēdējo 50 spēļu vidējais ābolu skaits">'
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{height-bottom}" class="axis"/>'
        f'<line x1="{left}" y1="{height-bottom}" x2="{width-right}" y2="{height-bottom}" class="axis"/>'
        f'<polyline points="{polyline}" class="learning-line"/>'
        f'<text x="{left}" y="{height-12}">1. spēle</text>'
        f'<text x="{width-right}" y="{height-12}" text-anchor="end">{len(scores):,}. spēle</text>'
        f'<text x="8" y="{top+4}">{max_score}</text>'
        f'<text x="8" y="{height-bottom}">0</text></svg>'
    )


def evaluation_chart(results):
    width, height = 840, max(180, 90 + len(results) * 54)
    label_width, plot_width = 150, 620
    max_score = max(1.0, max(row["average"] for row in results))
    rows = []
    for index, row in enumerate(results):
        y = 34 + index * 54
        bar_width = row["average"] * plot_width / max_score
        rows.append(
            f'<text x="8" y="{y+19}">{html.escape(row["map"])}</text>'
            f'<rect x="{label_width}" y="{y}" width="{bar_width:.1f}" height="28" rx="5" class="bar"/>'
            f'<text x="{label_width+bar_width+8:.1f}" y="{y+19}">{row["average"]:.2f}</text>'
        )
    return (
        f'<svg viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="Vidējais ābolu skaits katrā kartē">{"".join(rows)}</svg>'
    )


def build_report():
    q_table, metadata = load_q_table(allow_missing=False)
    training_games = metadata.get("games", 0)
    history = load_history()
    maps = map_names()
    results = []
    for map_index, map_name in enumerate(maps):
        scores, steps, causes = [], [], Counter()
        for game in range(GAMES_PER_MAP):
            score, step_count, cause = play_game(
                map_name, EVALUATION_SEED + map_index * GAMES_PER_MAP + game, q_table
            )
            scores.append(score)
            steps.append(step_count)
            causes[cause] += 1
        results.append({
            "map": map_name,
            "scores": scores,
            "average": statistics.mean(scores),
            "best": max(scores),
            "average_steps": statistics.mean(steps),
            "causes": causes,
        })

    rows = []
    for row in results:
        cause_text = ", ".join(
            f"{CAUSE_LABELS[cause]}: {count}"
            for cause, count in sorted(row["causes"].items())
        )
        rows.append(
            "<tr>"
            f"<td>{html.escape(row['map'])}</td>"
            f"<td>{row['average']:.2f}</td>"
            f"<td>{row['best']}</td>"
            f"<td>{row['average_steps']:.1f}</td>"
            f"<td>{html.escape(cause_text)}</td>"
            "</tr>"
        )

    history_text = "Nav saglabāta"
    training_map = str(metadata.get("map", "Nav norādīta"))
    history_scores = []
    if history is not None:
        history_text = f"{history.get('games', len(history['scores'])):,} spēles"
        training_map = str(history.get("map", training_map))
        history_scores = history["scores"]

    generated = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
    eval_games = len(maps) * GAMES_PER_MAP
    document = f"""<!doctype html>
<html lang="lv">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Undine — čūskas atskaite</title>
<style>
body {{ margin: 0; background: #f3f6f4; color: #20302a; font: 16px/1.55 "Segoe UI", sans-serif; }}
main {{ max-width: 1050px; margin: 36px auto; padding: 34px 42px; background: white; border-radius: 16px; box-shadow: 0 8px 32px #18352a18; }}
h1, h2 {{ color: #175b37; }} h1 {{ margin-bottom: 4px; }} h2 {{ margin-top: 34px; }}
.meta {{ color: #68766f; }} .cards {{ display: flex; flex-wrap: wrap; gap: 12px; }}
.card {{ min-width: 170px; padding: 14px 18px; border-radius: 10px; background: #eef6ef; }}
.card strong {{ display: block; color: #175b37; font-size: 22px; }}
svg {{ width: 100%; max-height: 340px; margin: 8px 0 18px; overflow: visible; }}
svg text {{ fill: #586760; font: 13px "Segoe UI", sans-serif; }}
.axis {{ stroke: #cbd6cf; stroke-width: 1; }} .learning-line {{ fill: none; stroke: #218c50; stroke-width: 3; }}
.bar {{ fill: #3b9b61; }} table {{ width: 100%; border-collapse: collapse; }}
th, td {{ padding: 10px; border-bottom: 1px solid #e3e9e5; text-align: left; vertical-align: top; }}
th {{ background: #eef6ef; color: #175b37; }} .notice {{ padding: 12px; background: #fff7df; border-radius: 8px; }}
code {{ background: #f1f4f2; padding: 2px 5px; border-radius: 4px; }}
@media(max-width:700px) {{ main {{ margin: 0; padding: 22px 16px; border-radius: 0; }} }}
</style>
</head>
<body><main>
<h1>Undine — čūska, kas mācās</h1>
<p class="meta">Atskaite ģenerēta {html.escape(generated)}. Novērtējumā izmantots fiksēts sēklu diapazons.</p>
<div class="cards">
<div class="card"><strong>{training_games:,}</strong>apmācības spēles Q tabulā</div>
<div class="card"><strong>{len(q_table):,}</strong>Q stāvokļi</div>
<div class="card"><strong>{eval_games}</strong>novērtēšanas spēles</div>
<div class="card"><strong>{html.escape(training_map)}</strong>pēdējā apmācības karte</div>
</div>
<h2>Apmācības gaita</h2>
{learning_chart(history_scores)}
<h2>Novērtējums pa kartēm</h2>
<p>Katrs rezultāts ir vidējais no {GAMES_PER_MAP} spēlēm, izmantojot apmācīto aģentu bez nejaušas izpētes.</p>
{evaluation_chart(results)}
<table><thead><tr><th>Karte</th><th>Vidēji āboli</th><th>Labākais</th><th>Vidēji gājieni</th><th>Spēles beigu iemesli</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table>
<h2>Metode</h2>
<p>Aģents izvēlas tikai tūlītēji drošus gājienus, dod priekšroku iepriekš neapmeklētām šūnām un izmanto Q tabulu.
Apmācībā par atkārtotām šūnām tiek piemērots sods, bet par virzību uz ābolu — papildu atlīdzība.
Skatīt <code>../agent.py</code> un palaist turnīrā ar <code>python snake\\tournament.py</code>.</p>
</main></body></html>"""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(document, encoding="utf-8")
    return results


if __name__ == "__main__":
    summaries = build_report()
    for row in summaries:
        print(f"{row['map']}: avg={row['average']:.2f}, best={row['best']}")
    print(f"Atskaite saglabāta: {REPORT_PATH}")
