"""Write a self-contained HTML report with local SVG charts."""

from __future__ import annotations

import html
import json
from pathlib import Path


COLORS = ("#31572c", "#6a994e", "#bc6c25")
BACKGROUND = "#f3f6e8"
INK = "#26331e"
GRID = "#d8dfc7"


def _text(value: object) -> str:
    return html.escape(str(value), quote=True)


def _epsilon_schedule(experiment: dict) -> str:
    decay_episodes = experiment["epsilon_decay_episodes"]
    if decay_episodes is None:
        return "nemainīgs"
    return f"{decay_episodes} epizožu lineāra samazināšana"


def _svg_start(width: int, height: int, title: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{_text(title)}">',
        f'<rect width="{width}" height="{height}" fill="{BACKGROUND}"/>',
        f'<text x="24" y="28" fill="{INK}" font-family="monospace" font-size="17" font-weight="bold">{_text(title)}</text>',
    ]


def _line_chart(learning: dict) -> str:
    width, height = 980, 440
    left, top, plot_width, plot_height = 72, 54, 870, 300
    all_scores = [
        score
        for experiment in learning.values()
        for score in experiment["apples"]
    ]
    maximum = max(1, max(all_scores, default=1))
    maximum *= 1.08
    parts = _svg_start(width, height, "Āboli katrā spēlē un 50 spēļu vidējais")
    for tick in range(5):
        y = top + plot_height * tick / 4
        value = maximum * (1 - tick / 4)
        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_width}" y2="{y:.1f}" stroke="{GRID}"/>'
        )
        parts.append(
            f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" fill="{INK}" font-family="monospace" font-size="11">{value:.0f}</text>'
        )
    parts.append(
        f'<text x="{left}" y="{top + plot_height + 25}" fill="{INK}" font-family="monospace" font-size="11">1. spēle</text>'
    )
    max_episodes = max(
        (len(data["apples"]) for data in learning.values()), default=1
    )
    parts.append(
        f'<text x="{left + plot_width}" y="{top + plot_height + 25}" text-anchor="end" fill="{INK}" font-family="monospace" font-size="11">{max_episodes}. spēle</text>'
    )
    for index, (name, experiment) in enumerate(learning.items()):
        scores = experiment["apples"]
        color = COLORS[index % len(COLORS)]
        raw_points = []
        average_points = []
        for episode, score in enumerate(scores):
            x = left + plot_width * episode / max(1, len(scores) - 1)
            y = top + plot_height * (1 - score / maximum)
            raw_points.append(f"{x:.1f},{y:.1f}")
            window = scores[max(0, episode - 49):episode + 1]
            average = sum(window) / len(window)
            mean_y = top + plot_height * (1 - average / maximum)
            average_points.append(f"{x:.1f},{mean_y:.1f}")
        if raw_points:
            parts.append(
                f'<polyline points="{" ".join(raw_points)}" fill="none" stroke="{color}" stroke-opacity=".20" stroke-width="1"/>'
            )
            parts.append(
                f'<polyline points="{" ".join(average_points)}" fill="none" stroke="{color}" stroke-width="3"/>'
            )
        legend_x = left + index * 270
        parts.append(
            f'<line x1="{legend_x}" y1="402" x2="{legend_x + 25}" y2="402" stroke="{color}" stroke-width="3"/>'
        )
        parts.append(
            f'<text x="{legend_x + 33}" y="406" fill="{INK}" font-family="monospace" font-size="12">{_text(name)}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _comparison_chart(results: dict) -> str:
    width, height = 980, 430
    left, top, plot_width, plot_height = 78, 56, 860, 290
    maps = results["maps"]
    agents = results["agents"]
    highest = max(
        (
            item["mean"]
            for map_results in agents.values()
            for item in map_results.values()
        ),
        default=1,
    )
    maximum = max(1, highest * 1.15)
    parts = _svg_start(width, height, "Vidēji apēstie āboli — 20 spēles katrā kartē")
    for tick in range(5):
        y = top + plot_height * tick / 4
        value = maximum * (1 - tick / 4)
        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_width}" y2="{y:.1f}" stroke="{GRID}"/>'
        )
        parts.append(
            f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" fill="{INK}" font-family="monospace" font-size="11">{value:.1f}</text>'
        )
    group_width = plot_width / max(1, len(maps))
    agent_names = list(agents)
    bar_width = min(45, group_width / (len(agent_names) * 1.5))
    for map_index, map_name in enumerate(maps):
        center = left + (map_index + 0.5) * group_width
        parts.append(
            f'<text x="{center:.1f}" y="{top + plot_height + 23}" text-anchor="middle" fill="{INK}" font-family="monospace" font-size="12">{_text(map_name)}</text>'
        )
        for agent_index, agent_name in enumerate(agent_names):
            mean = agents[agent_name][map_name]["mean"]
            x = center + (
                agent_index - (len(agent_names) - 1) / 2
            ) * bar_width * 1.2 - bar_width / 2
            bar_height = plot_height * mean / maximum
            y = top + plot_height - bar_height
            parts.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width:.1f}" height="{bar_height:.1f}" fill="{COLORS[agent_index % len(COLORS)]}"/>'
            )
    for index, agent_name in enumerate(agent_names):
        x = left + index * 225
        parts.append(
            f'<rect x="{x}" y="390" width="14" height="14" fill="{COLORS[index % len(COLORS)]}"/>'
        )
        parts.append(
            f'<text x="{x + 21}" y="402" fill="{INK}" font-family="monospace" font-size="12">{_text(agent_name)}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _death_chart(results: dict) -> str:
    width, height = 980, 380
    left, top, plot_width, plot_height = 78, 56, 860, 230
    maps = results["maps"]
    labels = results["death_labels"]
    maximum = max(
        1,
        max(
            (
                sum(results["deaths"][name].get(label, 0) for label in labels)
                for name in maps
            ),
            default=1,
        ),
    )
    parts = _svg_start(width, height, "Labākā aģenta nāves iemesli")
    for tick in range(5):
        y = top + plot_height * tick / 4
        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_width}" y2="{y:.1f}" stroke="{GRID}"/>'
        )
    group_width = plot_width / max(1, len(maps))
    for map_index, map_name in enumerate(maps):
        center = left + (map_index + 0.5) * group_width
        y_bottom = top + plot_height
        for index, label in enumerate(labels):
            count = results["deaths"][map_name].get(label, 0)
            bar_height = plot_height * count / maximum
            y_bottom -= bar_height
            parts.append(
                f'<rect x="{center - 26:.1f}" y="{y_bottom:.1f}" width="52" height="{bar_height:.1f}" fill="{COLORS[index % len(COLORS)]}"/>'
            )
        parts.append(
            f'<text x="{center:.1f}" y="{top + plot_height + 21}" text-anchor="middle" fill="{INK}" font-family="monospace" font-size="12">{_text(map_name)}</text>'
        )
    for index, label in enumerate(labels):
        x = left + index * 225
        parts.append(
            f'<rect x="{x}" y="335" width="13" height="13" fill="{COLORS[index % len(COLORS)]}"/>'
        )
        parts.append(
            f'<text x="{x + 20}" y="347" fill="{INK}" font-family="monospace" font-size="12">{_text(label)}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _board_svg(view: dict, title: str) -> str:
    cell = 26
    width, height = view["width"] * cell, view["height"] * cell + 36
    walls = {tuple(point) for point in view["walls"]}
    snake = [tuple(point) for point in view["snake"]]
    food = tuple(view["food"]) if view["food"] is not None else None
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{_text(title)}">',
        f'<rect width="{width}" height="{height}" fill="{BACKGROUND}"/>',
        f'<text x="8" y="24" fill="{INK}" font-family="monospace" font-size="14" font-weight="bold">{_text(title)}</text>',
    ]
    for row in range(view["height"]):
        for column in range(view["width"]):
            fill = "#26331e" if (row, column) in walls else "#dce8b0"
            parts.append(
                f'<rect x="{column * cell}" y="{36 + row * cell}" width="{cell}" height="{cell}" fill="{fill}" stroke="#c1d08d" stroke-width=".6"/>'
            )
    for index, (row, column) in enumerate(snake):
        color = "#0f380f" if index == 0 else "#306230"
        parts.append(
            f'<rect x="{column * cell + 2}" y="{36 + row * cell + 2}" width="{cell - 4}" height="{cell - 4}" fill="{color}"/>'
        )
    if food is not None:
        row, column = food
        parts.append(
            f'<rect x="{column * cell + 7}" y="{36 + row * cell + 7}" width="12" height="12" fill="#31572c"/>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _heatmap_svg(data: dict, map_name: str) -> str:
    cell = 30
    width = data["width"] * cell
    height = data["height"] * cell
    walls = {tuple(point) for point in data["walls"]}
    counts = data["counts"]
    maximum = max(counts.values(), default=0)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{_text(map_name)} nāves siltumkarte">',
        f'<rect width="{width}" height="{height}" fill="{BACKGROUND}"/>',
    ]
    for row in range(data["height"]):
        for column in range(data["width"]):
            count = counts.get(f"{row},{column}", 0)
            intensity = count / maximum if maximum else 0
            green = int(232 - 150 * intensity)
            blue = int(176 - 130 * intensity)
            fill = (
                "#26331e"
                if (row, column) in walls
                else f"rgb(255,{green},{blue})"
            )
            x, y = column * cell, row * cell
            parts.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="{fill}" stroke="#c1d08d" stroke-width=".7"/>'
            )
            if count:
                parts.append(
                    f'<text x="{x + cell / 2}" y="{y + cell / 2 + 4}" text-anchor="middle" fill="{INK}" font-family="monospace" font-size="11">{count}</text>'
                )
    parts.append("</svg>")
    return "\n".join(parts)


def write_report(
    directory: Path, learning: dict, results: dict, snapshots: dict
) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "learning_curve.svg").write_text(
        _line_chart(learning), encoding="utf-8"
    )
    (directory / "comparison.svg").write_text(
        _comparison_chart(results), encoding="utf-8"
    )
    (directory / "death_reasons.svg").write_text(
        _death_chart(results), encoding="utf-8"
    )

    snapshot_figures = []
    for episode in (10, 100, 1000):
        filename = f"snapshot_{episode}.svg"
        snapshot = snapshots[str(episode)]
        (directory / filename).write_text(
            _board_svg(snapshot["view"], f"Pēc {episode} treniņa spēlēm"),
            encoding="utf-8",
        )
        snapshot_figures.append(
            f'<figure><img src="{filename}" alt="Čūska pēc {episode} spēlēm">'
            f"<figcaption>Q-tabulas mantkārīgā demonstrācijas spēle pēc {episode} apmācības epizodēm.</figcaption></figure>"
        )

    heatmap_figures = []
    for map_name in results["maps"]:
        filename = f"heatmap_{map_name}.svg"
        (directory / filename).write_text(
            _heatmap_svg(results["heatmaps"][map_name], map_name),
            encoding="utf-8",
        )
        heatmap_figures.append(
            f'<figure><img src="{filename}" alt="{_text(map_name)} nāves siltumkarte">'
            f"<figcaption>{_text(map_name)}: skaitlis un krāsas intensitāte rāda nāves gadījumus šūnā.</figcaption></figure>"
        )

    rows = []
    for agent_name, maps in results["agents"].items():
        overall = sum(maps[name]["mean"] for name in results["maps"]) / len(
            results["maps"]
        )
        for map_name in results["maps"]:
            metric = maps[map_name]
            rows.append(
                "<tr>"
                f"<td>{_text(agent_name)}</td><td>{_text(map_name)}</td>"
                f"<td>{metric['mean']:.2f}</td><td>{metric['wins']}</td>"
                f"<td>{overall:.2f}</td></tr>"
            )

    learning_means = {
        name: sum(data["apples"][-50:]) / len(data["apples"][-50:])
        for name, data in learning.items()
    }
    baseline_mean = sum(
        results["agents"]["Bāzes Q"][name]["mean"] for name in results["maps"]
    ) / len(results["maps"])
    best_mean = sum(
        results["agents"]["Labākais Q"][name]["mean"] for name in results["maps"]
    ) / len(results["maps"])
    learning_conclusion = (
        "Pēdējo 50 apmācības spēļu vidējais: "
        + "; ".join(
            f"{_text(name)} — {value:.2f}"
            for name, value in learning_means.items()
        )
        + ". Vairāku karšu eksperiments pret bāzi "
        + (
            "uzrādīja augstāku"
            if learning_means["Vairāku karšu Q"] > learning_means["Bāzes Q"]
            else "neuzrādīja augstāku"
        )
        + " vidējo apmācības rezultātu."
    )
    snapshot_scores = ", ".join(
        f"{episode} spēles — {snapshots[str(episode)]['score']} āboli"
        for episode in (10, 100, 1000)
    )
    map_improvements = [
        name
        for name in results["maps"]
        if results["agents"]["Labākais Q"][name]["mean"]
        > results["agents"]["Bāzes Q"][name]["mean"]
    ]
    comparison_conclusion = (
        f"Labākais Q sasniedza {best_mean:.2f} ābolus vidēji, "
        f"salīdzinot ar bāzes Q {baseline_mean:.2f}. "
        f"Labākais Q pārspēja bāzi kartēs: "
        f"{_text(', '.join(map_improvements) or 'nevienā')}."
    )
    death_totals = {
        label: sum(results["deaths"][name].get(label, 0) for name in results["maps"])
        for label in results["death_labels"]
    }
    most_common_death = max(death_totals, key=death_totals.get)
    death_conclusion = (
        f"Kopā biežākais nāves iemesls bija “{_text(most_common_death)}” "
        f"({death_totals[most_common_death]} gadījumi). "
        + "; ".join(
            f"{_text(name)}: "
            + ", ".join(
                f"{_text(label)} {results['deaths'][name].get(label, 0)}"
                for label in results["death_labels"]
            )
            for name in results["maps"]
        )
        + "."
    )
    hotspot_descriptions = []
    for map_name in results["maps"]:
        counts = results["heatmaps"][map_name]["counts"]
        if counts:
            cell, count = max(counts.items(), key=lambda item: item[1])
            hotspot_descriptions.append(
                f"{_text(map_name)} — šūna ({cell.replace(',', ', ')}) "
                f"ar {count} nāvēm"
            )
        else:
            hotspot_descriptions.append(f"{_text(map_name)} — nāvju nav")
    heatmap_conclusion = (
        "Biežākie nāves punkti: " + "; ".join(hotspot_descriptions) + "."
    )

    report = f"""<!doctype html>
<html lang="lv">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ances Q-learning čūskas atskaite</title>
<style>
body{{font:16px/1.55 system-ui,sans-serif;max-width:1120px;margin:2rem auto;padding:0 1.2rem;background:#f7f8f2;color:#26331e}}
h1,h2{{line-height:1.2}} section{{margin:2.6rem 0}} img{{max-width:100%;height:auto;border:1px solid #c1d08d;background:#f3f6e8}}
figure{{display:inline-block;vertical-align:top;margin:1rem 1rem 1rem 0;max-width:47%}}figcaption{{font-size:.9rem}}
table{{border-collapse:collapse}}td,th{{border:1px solid #c1d08d;padding:.45rem .7rem;text-align:left}}th{{background:#e5ebd6}}
.note{{background:#eaf0dc;padding:.8rem 1rem;border-left:4px solid #6a994e}}
</style>
</head>
<body>
<h1>Ances čūska: Q-learning</h1>
<p>Treniņā lietotas sēklas, sākot no 1000, bet novērtēšanā — turnīra sēklas 42–61 (20 spēles katrā kartē).
Neapmeklētam stāvoklim darbības vērtības tiek pārnestas no līdzīgu, apmācītu stāvokļu vidējām Q-vērtībām.
90 000 epizožu kontrolpunkta un galīgās tabulas Q-vērtības apvieno attiecībā 30/70.
Politika izvēlas darbības no Q-tabulas; aģentā nav BFS/A* vai ar roku rakstīta ābola ķeršanas maršruta.</p>
<p class="note">karte ir Ances paštaisītā pārneses karte: tā netika izmantota nevienā treniņa eksperimentā.</p>
<section><h2>1. Mācīšanās līkne</h2><img src="learning_curve.svg" alt="Mācīšanās līkne">
<p>Blāvās līnijas rāda ābolus katrā spēlē, bet košās — 50 spēļu slīdošo vidējo. {learning_conclusion}</p></section>
<section><h2>2. Pirms un pēc</h2>{''.join(snapshot_figures)}
<p>Greedy demonstrāciju rezultāti: {snapshot_scores}. Tās ir atsevišķas spēles, tāpēc salīdzināmas kā ilustrācija, nevis stabila vidējā metrika.</p></section>
<section><h2>3. Nejaušā, bāzes un labākā aģenta salīdzinājums</h2><img src="comparison.svg" alt="Aģentu salīdzinājums">
<p>Katrā kartē katrs aģents spēlē 20 spēles ar vienādām sēklām. {comparison_conclusion} Ances karte mēra pārnesi uz neredzētu karti.</p>
<table><thead><tr><th>Aģents</th><th>Karte</th><th>Vidēji āboli</th><th>Uzvaras</th><th>Visu karšu vidējais</th></tr></thead><tbody>{''.join(rows)}</tbody></table></section>
<section><h2>4. Labākā aģenta nāves iemesli</h2><img src="death_reasons.svg" alt="Nāves iemesli pa kartēm">
<p>Stabiņi apkopo nāves iemeslus 20 novērtēšanas spēlēs katrā kartē; uzvara, aizpildot laukumu, nav nāve. {death_conclusion}</p></section>
<section><h2>5. Nāves siltumkartes</h2>{''.join(heatmap_figures)}
<p>Tumšās šūnas ir sienas, bet siltāka krāsa nozīmē biežāku nāves vietu. {heatmap_conclusion}</p></section>
<section><h2>Eksperimentu iestatījumi</h2><ul>
{''.join(f"<li><b>{_text(name)}</b>: {data['episodes']} spēles, pazīmes={_text(data['feature_mode'])}, kartes={_text(', '.join(data['training_maps']))}, α={data['alpha']}, γ={data['gamma']}, ε={data['epsilon_start']}→{data['epsilon_min']} ({_text(_epsilon_schedule(data))}), shaped reward={_text(data['shaped_reward'])}.</li>" for name, data in results['experiments'].items())}
</ul><p>Pilnie rezultāti un eksperimentu dati ir pievienoti <code>results.json</code>.</p></section>
</body>
</html>
"""
    (directory / "report.html").write_text(report, encoding="utf-8")
    (directory / "results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
