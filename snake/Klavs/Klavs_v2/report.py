"""Build the V2 training and official-tournament report."""
import html
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))

from snake_env import load_map  # noqa: E402

REPORT_DIR = HERE / "report"
MAPS = ("karte_1", "karte_2", "karte_3", "karte_klavs")
BASELINES = {
    "Žans": (46.5, 41.9, 39.0, 27.5),
    "Klāvs V1": (22.1, 11.8, 9.8, 15.8),
    "Nejaušais": (0.0, 0.1, 0.0, 0.1),
}


def _save(fig, name):
    fig.tight_layout()
    fig.savefig(REPORT_DIR / name, dpi=150, bbox_inches="tight")
    plt.close(fig)


def _learning_curve(scores):
    window = 100
    means = [
        float(np.mean(scores[start:start + window]))
        for start in range(0, len(scores), window)
    ]
    x = np.arange(1, len(means) + 1) * window
    fig, axis = plt.subplots(figsize=(10, 5))
    axis.plot(x, means, color="#4472c4", linewidth=1.5)
    axis.set(title="V2 apmācība: vidējie āboli katrās 100 spēlēs",
             xlabel="Pabeigtās treniņa spēles", ylabel="Āboli spēlē")
    axis.grid(alpha=0.25)
    _save(fig, "learning_curve.png")


def _tournament_chart(final):
    x = np.arange(len(MAPS))
    width = 0.19
    fig, axis = plt.subplots(figsize=(10, 5))
    for offset, (agent, scores) in enumerate(BASELINES.items()):
        axis.bar(x + (offset - 1) * width, scores, width, label=agent)
    v2_scores = [final[name]["mean"] for name in MAPS]
    axis.bar(x + 2 * width, v2_scores, width, label="Klāvs V2", color="#6baed6")
    axis.set_xticks(x, MAPS)
    axis.set_ylabel("Vidējais ābolu skaits")
    axis.set_title("Oficiālais turnīrs, 20 sēklas katrā kartē")
    axis.legend()
    axis.grid(axis="y", alpha=0.2)
    _save(fig, "tournament.png")


def _death_chart(final):
    causes = ("wall", "body", "loop", "win", "step_limit")
    labels = {"wall": "Siena", "body": "Ķermenis", "loop": "Riņķošana",
              "win": "Uzvara", "step_limit": "Soļu limits"}
    fig, axis = plt.subplots(figsize=(10, 5))
    bottom = np.zeros(len(MAPS))
    for cause in causes:
        counts = [final[name]["causes"].get(cause, 0) for name in MAPS]
        if any(counts):
            axis.bar(MAPS, counts, bottom=bottom, label=labels[cause])
            bottom += np.asarray(counts)
    axis.set(title="Gala spēļu beigu iemesli", ylabel="Spēļu skaits")
    axis.legend()
    _save(fig, "death_causes.png")


def _death_heatmaps(final):
    fig, axes = plt.subplots(2, 2, figsize=(10, 9))
    for axis, map_name in zip(axes.flat, MAPS):
        height, width, walls, _ = load_map(map_name)
        grid = np.zeros((height, width))
        for row, column in walls:
            grid[row, column] = -1
        for key, count in final[map_name]["death_cells"].items():
            row, column = (int(value) for value in key.split(","))
            if 0 <= row < height and 0 <= column < width:
                grid[row, column] += count
        axis.imshow(grid, cmap="magma", interpolation="nearest")
        axis.set_title(map_name)
        axis.set_xticks([])
        axis.set_yticks([])
    fig.suptitle("V2 bojāejas vietas turnīra spēlēs (sienas tumšas)")
    _save(fig, "death_heatmaps.png")


def build():
    REPORT_DIR.mkdir(exist_ok=True)
    data = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    _learning_curve(data["training_scores"])
    _tournament_chart(data["final"])
    _death_chart(data["final"])
    _death_heatmaps(data["final"])

    final = data["final"]
    total = sum(final[name]["mean"] for name in MAPS) / len(MAPS)
    comparison = {
        agent: sum(scores) / len(scores) for agent, scores in BASELINES.items()
    }
    comparison["Klāvs V2"] = total
    rows = []
    for map_name in MAPS:
        values = {agent: scores[index] for index, (agent, scores) in enumerate(BASELINES.items())}
        values["Klāvs V2"] = final[map_name]["mean"]
        row = "<tr><th>" + html.escape(map_name) + "</th>"
        row += "".join(f"<td>{values[agent]:.2f}</td>" for agent in comparison)
        rows.append(row + "</tr>")
    average_row = "<tr><th>Visu karšu vidēji</th>"
    average_row += "".join(f"<td>{value:.2f}</td>" for value in comparison.values())
    rows.append(average_row + "</tr>")
    header = "".join(f"<th>{html.escape(agent)}</th>" for agent in comparison)
    checkpoint_rows = "".join(
        f"<tr><td>{item['episode']:,}</td><td>{item['course_mean']:.2f}</td></tr>"
        for item in data["checkpoints"]
    )
    beats_zans = total > comparison["Žans"]
    result_line = (
        f"V2 pārspēja Žanu par {total - comparison['Žans']:.2f} āboliem."
        if beats_zans else
        f"V2 vēl atpaliek no Žana par {comparison['Žans'] - total:.2f} āboliem."
    )
    page = f"""<!doctype html>
<html lang="lv"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Klāvs V2 — Snake Q-learning</title>
<style>
body{{font:16px/1.55 system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#20242a}}
h1,h2{{color:#17365d}} img{{max-width:100%;height:auto}} table{{border-collapse:collapse;width:100%}}
th,td{{border:1px solid #ccd2da;padding:.45rem;text-align:right}} th:first-child,td:first-child{{text-align:left}}
th{{background:#eef2f7}} .result{{padding:1rem;background:#eef5ee;font-weight:700}}
</style><body>
<h1>Klāvs V2 — mācīšanās rezultāti</h1>
<p>Tabulārs Q-learning; apmācība tikai karte_1, karte_2 un karte_3.
Modelis izvēlēts validācijas sēklās 200–219. Gala turnīrs izmanto atsevišķās
sēklas 42–61, 20 spēles katrā no četrām kartēm.</p>
<p class="result">V2: {total:.2f} āboli vidēji visās kartēs.
Žans: {comparison['Žans']:.2f}. {result_line}</p>
<h2>Apmācības līkne</h2><img src="learning_curve.png" alt="Treniņa rezultāti">
<h2>Oficiālā turnīra salīdzinājums</h2>
<table><thead><tr><th>Karte</th>{header}</tr></thead><tbody>{''.join(rows)}</tbody></table>
<img src="tournament.png" alt="Turnīra vidējie rezultāti">
<h2>Validācijas kontrolpunkti</h2>
<table><thead><tr><th>Treniņa epizodes</th><th>Vidējais kursa kartēs</th></tr></thead>
<tbody>{checkpoint_rows}</tbody></table>
<h2>Bojāejas iemesli un vietas</h2><img src="death_causes.png" alt="Bojāejas iemesli">
<img src="death_heatmaps.png" alt="Bojāejas vietu siltumkartes">
<p>Precīzie spēļu dati: <a href="../results.json">results.json</a>.</p>
</body></html>"""
    (REPORT_DIR / "report.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    build()
