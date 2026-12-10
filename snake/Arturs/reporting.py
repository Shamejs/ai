from __future__ import annotations

import html
import json
from pathlib import Path


COLORS = ("#64748b", "#f59e0b", "#10b981")


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def _svg_chart(title: str, series: list[tuple[str, list[float], str]], y_label: str) -> str:
    width, height = 900, 390
    left, top, plot_w, plot_h = 70, 38, 790, 280
    values = [value for _, data, _ in series for value in data]
    maximum = max(values, default=1)
    maximum = max(1, maximum * 1.08)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title)}">',
        '<rect width="100%" height="100%" fill="#fff"/>',
        f'<text x="{left}" y="22" font-size="16" font-family="sans-serif" font-weight="bold">{html.escape(title)}</text>',
    ]
    for i in range(5):
        y = top + plot_h * i / 4
        tick = maximum * (1 - i / 4)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="#e2e8f0"/>')
        parts.append(f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#475569">{tick:.1f}</text>')
    parts.extend((
        f'<text x="16" y="{top + plot_h / 2}" transform="rotate(-90 16 {top + plot_h / 2})" text-anchor="middle" font-size="12">{html.escape(y_label)}</text>',
        f'<text x="{left}" y="{top + plot_h + 23}" font-size="11" fill="#475569">1. spēle</text>',
        f'<text x="{left + plot_w}" y="{top + plot_h + 23}" text-anchor="end" font-size="11" fill="#475569">{max((len(data) for _, data, _ in series), default=0)}. spēle</text>',
    ))
    for name, data, color in series:
        if not data:
            continue
        smooth = [sum(data[max(0, i - 49):i + 1]) / len(data[max(0, i - 49):i + 1]) for i in range(len(data))]
        raw_points = []
        average_points = []
        for i, value in enumerate(smooth):
            x = left + (plot_w * i / max(1, len(smooth) - 1))
            raw_y = top + plot_h * (1 - data[i] / maximum)
            mean_y = top + plot_h * (1 - value / maximum)
            raw_points.append(f"{x:.1f},{raw_y:.1f}")
            average_points.append(f"{x:.1f},{mean_y:.1f}")
        parts.append(f'<polyline points="{" ".join(raw_points)}" fill="none" stroke="{color}" stroke-opacity=".22" stroke-width="1"/>')
        parts.append(f'<polyline points="{" ".join(average_points)}" fill="none" stroke="{color}" stroke-width="2.5"/>')
    legend_x = left
    for name, _, color in series:
        parts.append(f'<line x1="{legend_x}" y1="357" x2="{legend_x + 24}" y2="357" stroke="{color}" stroke-width="3"/>')
        parts.append(f'<text x="{legend_x + 30}" y="361" font-size="12">{html.escape(name)}</text>')
        legend_x += min(270, 45 + len(name) * 7)
    parts.append("</svg>")
    return "\n".join(parts)


def _bar_chart(results: dict) -> str:
    maps = results["maps"]
    agents = results["agents"]
    width, height = 900, 390
    left, top, plot_w, plot_h = 75, 42, 790, 270
    maximum = max(
        (agent["mean"] for agent_data in agents.values() for agent in agent_data.values()),
        default=1,
    )
    maximum = max(1, maximum * 1.15)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="Ābolu vidējais skaits pa kartēm">',
        '<rect width="100%" height="100%" fill="#fff"/>',
        '<text x="75" y="23" font-size="16" font-family="sans-serif" font-weight="bold">Vidējais ābolu skaits (20 spēles katrā kartē)</text>',
    ]
    for i in range(5):
        y = top + plot_h * i / 4
        tick = maximum * (1 - i / 4)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="#e2e8f0"/>')
        parts.append(f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" font-size="11">{tick:.1f}</text>')
    agent_names = list(agents)
    group_w = plot_w / max(1, len(maps))
    bar_w = min(42, group_w / (len(agent_names) * 1.5))
    for map_index, map_name in enumerate(maps):
        center = left + (map_index + 0.5) * group_w
        parts.append(f'<text x="{center:.1f}" y="{top + plot_h + 22}" text-anchor="middle" font-size="12">{html.escape(map_name)}</text>')
        for agent_index, agent_name in enumerate(agent_names):
            mean = agents[agent_name][map_name]["mean"]
            x = center + (agent_index - (len(agent_names) - 1) / 2) * bar_w * 1.15 - bar_w / 2
            bar_h = plot_h * mean / maximum
            y = top + plot_h - bar_h
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" fill="{COLORS[agent_index]}"/>')
    legend_x = left
    for i, agent_name in enumerate(agent_names):
        parts.append(f'<rect x="{legend_x}" y="352" width="13" height="13" fill="{COLORS[i]}"/>')
        parts.append(f'<text x="{legend_x + 19}" y="363" font-size="12">{html.escape(agent_name)}</text>')
        legend_x += 190
    parts.append("</svg>")
    return "\n".join(parts)


def _death_chart(results: dict) -> str:
    labels = results["death_labels"]
    maps = results["maps"]
    width, height = 900, 340
    left, top, plot_w, plot_h = 75, 38, 790, 230
    maximum = max(1, max((sum(results["deaths"][name].get(label, 0) for label in labels) for name in maps), default=1))
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="Uzlabotā aģenta nāves iemesli">',
        '<rect width="100%" height="100%" fill="#fff"/>',
        '<text x="75" y="22" font-size="16" font-family="sans-serif" font-weight="bold">Uzlabotā aģenta nāves iemesli (20 spēles)</text>',
    ]
    for i in range(5):
        y = top + plot_h * i / 4
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="#e2e8f0"/>')
    group_w = plot_w / max(1, len(maps))
    for map_index, map_name in enumerate(maps):
        x = left + (map_index + 0.5) * group_w
        y_bottom = top + plot_h
        for label_index, label in enumerate(labels):
            count = results["deaths"][map_name].get(label, 0)
            bar_h = plot_h * count / maximum
            y_bottom -= bar_h
            parts.append(f'<rect x="{x - 24:.1f}" y="{y_bottom:.1f}" width="48" height="{bar_h:.1f}" fill="{COLORS[label_index % len(COLORS)]}"/>')
        parts.append(f'<text x="{x:.1f}" y="{top + plot_h + 20}" text-anchor="middle" font-size="12">{html.escape(map_name)}</text>')
    legend_x = left
    for index, label in enumerate(labels):
        parts.append(f'<rect x="{legend_x}" y="305" width="12" height="12" fill="{COLORS[index % len(COLORS)]}"/>')
        parts.append(f'<text x="{legend_x + 17}" y="316" font-size="11">{html.escape(label)}</text>')
        legend_x += 150
    parts.append("</svg>")
    return "\n".join(parts)


def _snapshot_svg(snapshot: dict, map_name: str, episode: int) -> str:
    cell = 28
    view = snapshot["view"]
    width, height = view["width"] * cell, view["height"] * cell
    walls = {tuple(point) for point in view["walls"]}
    snake = [tuple(point) for point in view["snake"]]
    food = tuple(view["food"]) if view["food"] is not None else None
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{episode}. spēles mācīšanās momentuzņēmums">',
        '<rect width="100%" height="100%" fill="#f8fafc"/>',
    ]
    for r in range(view["height"]):
        for c in range(view["width"]):
            fill = "#334155" if (r, c) in walls else "#f8fafc"
            parts.append(f'<rect x="{c * cell}" y="{r * cell}" width="{cell}" height="{cell}" fill="{fill}" stroke="#cbd5e1" stroke-width="0.6"/>')
    for index, (r, c) in enumerate(snake):
        fill = "#166534" if index == 0 else "#4ade80"
        parts.append(f'<rect x="{c * cell + 2}" y="{r * cell + 2}" width="{cell - 4}" height="{cell - 4}" rx="7" fill="{fill}"/>')
    if food is not None:
        r, c = food
        parts.append(f'<circle cx="{c * cell + cell / 2}" cy="{r * cell + cell / 2}" r="8" fill="#ef4444"/>')
    parts.append("</svg>")
    return "\n".join(parts)


def write_report(directory: Path, learning: dict, results: dict, snapshots: dict) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    curves = []
    for index, (name, data) in enumerate(learning.items()):
        curves.append((name, data["apples"], COLORS[index % len(COLORS)]))
    _write(directory / "learning_curve.svg", _svg_chart("Āboli spēlē; līnija ir 50 spēļu slīdošais vidējais", curves, "Āboli"))
    _write(directory / "comparison.svg", _bar_chart(results))
    _write(directory / "death_reasons.svg", _death_chart(results))

    snapshot_sections = []
    for episode in (10, 100, 1000):
        filename = f"snapshot_{episode}.svg"
        snapshot = snapshots[str(episode)]
        _write(directory / filename, _snapshot_svg(snapshot, "karte_1", episode))
        snapshot_sections.append(
            f'<figure><img src="{filename}" alt="Čūska pēc {episode} treniņa spēlēm">'
            f'<figcaption>Pēc {episode} spēlēm: viena mantkārīga demonstrācijas spēle kartē karte_1.</figcaption></figure>'
        )

    heatmap_sections = []
    for map_name in results["maps"]:
        filename = f"heatmap_{map_name}.svg"
        heat = results["heatmaps"][map_name]
        height, width = heat["height"], heat["width"]
        counts = heat["counts"]
        maximum = max(counts.values(), default=0)
        cell = 30
        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width * cell} {height * cell}" role="img" aria-label="{html.escape(map_name)} nāves karte">',
            '<rect width="100%" height="100%" fill="#f8fafc"/>',
        ]
        walls = {tuple(point) for point in heat["walls"]}
        for r in range(height):
            for c in range(width):
                count = counts.get(f"{r},{c}", 0)
                intensity = count / maximum if maximum else 0
                red = 255
                green = int(245 - 150 * intensity)
                blue = int(220 - 180 * intensity)
                fill = "#334155" if (r, c) in walls else f"rgb({red},{green},{blue})"
                parts.append(f'<rect x="{c * cell}" y="{r * cell}" width="{cell}" height="{cell}" fill="{fill}" stroke="#cbd5e1" stroke-width="0.7"/>')
                if count:
                    parts.append(f'<text x="{c * cell + cell / 2}" y="{r * cell + cell / 2 + 4}" text-anchor="middle" font-size="11">{count}</text>')
        parts.append("</svg>")
        _write(directory / filename, "\n".join(parts))
        heatmap_sections.append(f'<figure><img src="{filename}" alt="{html.escape(map_name)} nāves siltumkarte"><figcaption>{html.escape(map_name)}: sarkanāka šūna norāda uz biežāku sadursmes vietu.</figcaption></figure>')

    summary_rows = []
    for agent_name, maps in results["agents"].items():
        for map_name in results["maps"]:
            metric = maps[map_name]
            summary_rows.append(
                f"<tr><td>{html.escape(agent_name)}</td><td>{html.escape(map_name)}</td>"
                f"<td>{metric['mean']:.2f}</td><td>{metric['wins']}</td></tr>"
            )
    report = f"""<!doctype html>
<html lang="lv"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Q-learning čūskas atskaite</title>
<style>
body{{font:16px/1.5 system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#172033}}
h1,h2{{line-height:1.2}} section{{margin:2.5rem 0}} img{{max-width:100%;height:auto;border:1px solid #cbd5e1}}
figure{{display:inline-block;vertical-align:top;margin:1rem 1rem 1rem 0;max-width:48%}} figcaption{{font-size:.9rem}}
table{{border-collapse:collapse}}td,th{{border:1px solid #cbd5e1;padding:.4rem .7rem;text-align:left}}
</style></head><body>
<h1>Čūska, kas mācās: Q-learning</h1>
<p>Novērtēšanā izmantotas sēklas 42–61 (20 spēles katrā kartē); tās nav izmantotas apmācībai.
Apmācības nejaušo ģeneratoru sākuma sēkla ir 42, bet spēļu sēklas ir ārpus turnīra diapazona.</p>
<section><h2>1. Mācīšanās līkne</h2><img src="learning_curve.svg" alt="Mācīšanās līkne">
<p>Blāvā līnija rāda ābolus katrā spēlē, bet košā līnija — 50 spēļu slīdošo vidējo katram eksperimentam. Slīdošā vidējā ļauj salīdzināt mācīšanās tendences, nevis paļauties uz vienu nejaušu epizodi.</p></section>
<section><h2>2. Pirms un pēc</h2>{''.join(snapshot_sections)}
<p>Attēli rāda aģenta mantkārīgo demonstrācijas spēli pēc norādītā apmācības spēļu skaita, nevis iepriekš ierakstītu trajektoriju.</p></section>
<section><h2>3. Aģentu salīdzinājums</h2><img src="comparison.svg" alt="Aģentu salīdzinājums">
<p>Vidējais ābolu skaits ir aprēķināts 20 deterministiskās spēlēs katrā kartē. karte_4 ir pārneses karte, kas nav izmantota apmācībā.</p>
<table><thead><tr><th>Aģents</th><th>Karte</th><th>Vidēji āboli</th><th>Uzvaras</th></tr></thead><tbody>{''.join(summary_rows)}</tbody></table></section>
<section><h2>4. Nāves iemesli</h2><img src="death_reasons.svg" alt="Nāves iemesli pa kartēm">
<p>Siena/mala apzīmē sadursmi ar šķērsli vai robežu, ķermenis — ar savu ķermeni, riņķošana — bada/soļu limitu.</p></section>
<section><h2>5. Nāves siltumkartes</h2>{''.join(heatmap_sections)}
<p>Siltumkartē atzīmētas uzlabotā aģenta pēdējās/liktenīgās šūnas novērtēšanas spēlēs.</p></section>
</body></html>"""
    _write(directory / "report.html", report)
    _write(directory / "results.json", json.dumps(results, ensure_ascii=False, indent=2) + "\n")
