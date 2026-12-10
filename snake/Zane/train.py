"""Reproducible Q-learning experiments and report generation."""
from __future__ import annotations

import html
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
for search_path in (ROOT, HERE):
    if str(search_path) in sys.path:
        sys.path.remove(str(search_path))
    sys.path.insert(0, str(search_path))

from snake import QTable, epsilon_greedy
from snake_env import ACTIONS, SnakeEnv, next_cell

MAPS = ("karte_1", "karte_2", "karte_3", "karte_klavs", "zane")
TRAIN_EPISODES = {
    "Bāzes Q-tabula": 1000,
    "Uzlabotas pazīmes": 1000,
    "Treniņš vairākās kartēs": 2000,
}


def make_env(map_name: str, seed: int) -> SnakeEnv:
    if map_name != "zane":
        return SnakeEnv(map_name, seed)
    map_path = HERE / "karte.txt"
    rows = map_path.read_text(encoding="utf-8").split()
    if not rows or len({len(row) for row in rows}) != 1:
        raise ValueError("karte.txt must be a non-empty rectangular map")
    if any(set(row) - set("#.S") for row in rows):
        raise ValueError("karte.txt may contain only #, . and S")
    starts = [(r, c) for r, row in enumerate(rows) for c, mark in enumerate(row) if mark == "S"]
    if len(starts) != 1:
        raise ValueError("karte.txt must contain exactly one S")
    start = starts[0]
    walls = frozenset((r, c) for r, row in enumerate(rows)
                      for c, mark in enumerate(row) if mark == "#")
    initial_body = (start, (start[0], start[1] - 1), (start[0], start[1] - 2))
    if any(r < 0 or c < 0 or r >= len(rows) or c >= len(rows[0]) or (r, c) in walls
           for r, c in initial_body):
        raise ValueError("karte.txt needs two free cells left of S")

    env = SnakeEnv("karte_1", seed)
    env.height, env.width = len(rows), len(rows[0])
    env.walls, env.start = walls, initial_body
    env.free = [(r, c) for r in range(env.height) for c in range(env.width)
                if (r, c) not in walls]
    env.reset()
    return env


def train_episode(env: SnakeEnv, table: QTable, rng: random.Random, epsilon: float,
                  alpha: float, gamma: float, shaped: bool = False,
                  max_steps: int = 3000) -> int:
    view = env.view()
    for _ in range(max_steps):
        state = table.state_key(view)
        action = epsilon_greedy(table, view, epsilon, rng)
        old_distance = None
        if shaped and view.food is not None:
            old_distance = abs(view.food[0] - view.snake[0][0]) + abs(view.food[1] - view.snake[0][1])
        next_view, reward, done = env.step(action)
        if old_distance is not None and not done and next_view.food == view.food:
            new_distance = abs(view.food[0] - next_view.snake[0][0]) + abs(view.food[1] - next_view.snake[0][1])
            if new_distance < old_distance:
                reward += 0.02
            elif new_distance > old_distance:
                reward -= 0.02
        table.update(state, action, reward, table.state_key(next_view), done, alpha, gamma)
        view = next_view
        if done:
            break
    return env.score


def greedy_snapshot(table: QTable, map_name: str, seed: int) -> dict:
    env = make_env(map_name, seed)
    view = env.view()
    for _ in range(3000):
        view, _, done = env.step(table.choose(view))
        if done:
            break
    return {
        "score": env.score,
        "height": view.height,
        "width": view.width,
        "walls": [list(cell) for cell in sorted(view.walls)],
        "snake": [list(cell) for cell in view.snake],
        "food": list(view.food) if view.food is not None else None,
    }


def _draw_board(snapshot: dict, title: str) -> str:
    cell = 24
    width, height = snapshot["width"] * cell, snapshot["height"] * cell + 32
    walls = {tuple(point) for point in snapshot["walls"]}
    snake = [tuple(point) for point in snapshot["snake"]]
    snake_cells = set(snake)
    food = tuple(snapshot["food"]) if snapshot["food"] is not None else None
    pieces = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
              '<rect width="100%" height="100%" rx="12" fill="#fffafd"/>',
              f'<text x="8" y="22" font-family="sans-serif" font-size="14" font-weight="700" fill="#79516a">{html.escape(title)}</text>']
    for r in range(snapshot["height"]):
        for c in range(snapshot["width"]):
            x, y = c * cell, r * cell + 32
            if (r, c) in walls:
                pieces.append(f'<rect x="{x+2}" y="{y+2}" width="{cell-4}" height="{cell-4}" rx="5" fill="#cbb9df"/>')
            else:
                pieces.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="#f4faef" stroke="#e5efdf"/>')
            if (r, c) in snake_cells and (r, c) != snake[0]:
                pieces.append(f'<circle cx="{x+cell/2}" cy="{y+cell/2}" r="9" fill="#8bd0aa" stroke="#65b68a"/>')
            if food == (r, c):
                pieces.append(f'<circle cx="{x+cell/2}" cy="{y+cell*0.58}" r="7" fill="#f28b9b" stroke="#df647a"/>')
                pieces.append(f'<path d="M{x+cell*0.52} {y+cell*0.34} q3 -6 8 -4 q-1 5 -8 4" fill="#8bd09b"/>')
    if snake:
        row, col = snake[0]
        x, y = col * cell, row * cell + 32
        pieces.append(f'<circle cx="{x+cell/2}" cy="{y+cell/2}" r="9" fill="#8bd6b1" stroke="#58ad82" stroke-width="2"/>')
        pieces.append(f'<circle cx="{x+cell*0.38}" cy="{y+cell*0.4}" r="1.5" fill="#425b59"/>')
        pieces.append(f'<circle cx="{x+cell*0.62}" cy="{y+cell*0.4}" r="1.5" fill="#425b59"/>')
        pieces.append(f'<path d="M{x+cell*0.43} {y+cell*0.59} q3 3 6 0" fill="none" stroke="#587467" stroke-width="1.3" stroke-linecap="round"/>')
    return "".join(pieces) + "</svg>"


def _write_svg(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def _learning_svg(curves: dict) -> str:
    width, height = 900, 360
    left, top, plot_w, plot_h = 60, 30, 800, 270
    colors = ("#8b6bb1", "#e58aa5", "#68ae89")
    maximum = max(1, max((max(values) for values in curves.values() if values), default=1))
    maximum = max(5, min(30, maximum))
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
           '<rect width="100%" height="100%" rx="14" fill="#fffafd"/>',
           f'<path d="M{left} {top}V{top+plot_h}H{left+plot_w}" fill="none" stroke="#cbb8c6"/>']
    for tick in range(0, maximum + 1, max(1, maximum // 5)):
        y = top + plot_h - tick / maximum * plot_h
        svg.append(f'<path d="M{left} {y:.1f}H{left+plot_w}" stroke="#f0e5ec" stroke-dasharray="3 5"/>')
        svg.append(f'<text x="24" y="{y+4:.1f}" font-size="12" fill="#8c7784">{tick}</text>')
    for index, (name, scores) in enumerate(curves.items()):
        if not scores:
            continue
        window = 50
        averages = [sum(scores[max(0, i - window + 1):i + 1]) / len(scores[max(0, i - window + 1):i + 1])
                    for i in range(len(scores))]
        stride = max(1, len(scores) // 500)
        raw_coords, average_coords = [], []
        for i in range(0, len(scores), stride):
            x = left + i / max(1, len(scores) - 1) * plot_w
            raw_y = top + plot_h - min(maximum, scores[i]) / maximum * plot_h
            average_y = top + plot_h - min(maximum, averages[i]) / maximum * plot_h
            raw_coords.append(f"{x:.1f},{raw_y:.1f}")
            average_coords.append(f"{x:.1f},{average_y:.1f}")
        svg.append(f'<polyline points="{" ".join(raw_coords)}" fill="none" stroke="{colors[index%len(colors)]}" stroke-opacity="0.18" stroke-width="1"/>')
        svg.append(f'<polyline points="{" ".join(average_coords)}" fill="none" stroke="{colors[index%len(colors)]}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>')
        lx = left + 10 + index * 250
        svg.append(f'<text x="{lx}" y="340" fill="{colors[index%len(colors)]}" font-size="13">{html.escape(name)} (50 spēļu vid.)</text>')
    return "".join(svg) + "</svg>"


def _bar_svg(series: dict[str, dict[str, float]], maps: list[str]) -> str:
    width, height = 900, 360
    colors = ("#9b91a1", "#8b6bb1", "#e58aa5")
    labels = list(series)
    maximum = max(1.0, max((series[label][m] for label in labels for m in maps), default=1.0))
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
           '<rect width="100%" height="100%" rx="14" fill="#fffafd"/>']
    for tick in range(0, int(maximum) + 1, max(1, int(maximum) // 5)):
        y = 295 - 245 * tick / maximum
        svg.append(f'<path d="M65 {y:.1f}H860" stroke="#f0e5ec" stroke-dasharray="3 5"/>')
        svg.append(f'<text x="55" y="{y+4:.1f}" text-anchor="end" font-size="11" fill="#8c7784">{tick}</text>')
    group_w = 760 / max(1, len(maps))
    for i, map_name in enumerate(maps):
        base_x = 80 + i * group_w
        for j, label in enumerate(labels):
            value = series[label][map_name]
            bar_h = 245 * value / maximum
            x, y = base_x + j * 52, 295 - bar_h
            svg.append(f'<rect x="{x}" y="{y:.1f}" width="42" height="{bar_h:.1f}" rx="7" fill="{colors[j%len(colors)]}"/>')
            svg.append(f'<text x="{x+21}" y="{y-5:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="#6b5968">{value:.1f}</text>')
        svg.append(f'<text x="{base_x+55}" y="320" text-anchor="middle" font-size="12" fill="#715f6d">{html.escape(map_name)}</text>')
    for j, label in enumerate(labels):
        svg.append(f'<rect x="{90+j*210}" y="340" width="12" height="12" fill="{colors[j%len(colors)]}"/>')
        svg.append(f'<text x="{106+j*210}" y="351" font-size="12">{html.escape(label)}</text>')
    return "".join(svg) + "</svg>"


def _deaths_svg(deaths: dict, maps: list[str]) -> str:
    labels = ("Siena/mala", "Ķermenis", "Riņķošana")
    colors = ("#ef4444", "#f59e0b", "#64748b")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 360">',
           '<rect width="100%" height="100%" rx="14" fill="#fffafd"/>']
    for i, map_name in enumerate(maps):
        y, x, total = 60 + i * 55, 190, max(1, sum(deaths[map_name].values()))
        svg.append(f'<text x="10" y="{y+17}" font-size="13">{html.escape(map_name)}</text>')
        for label, color in zip(labels, colors):
            count = deaths[map_name][label]
            size = 640 * count / total
            svg.append(f'<rect x="{x}" y="{y}" width="{size:.1f}" height="24" fill="{color}"/>')
            x += size
    for i, (label, color) in enumerate(zip(labels, colors)):
        x = 20 + i * 220
        svg.append(f'<rect x="{x}" y="320" width="13" height="13" fill="{color}"/>')
        svg.append(f'<text x="{x+18}" y="331" font-size="12">{label}</text>')
    return "".join(svg) + "</svg>"


def _heatmap_svg(data: dict, title: str) -> str:
    cell = 25
    counts = {tuple(map(int, key.split(","))): value for key, value in data["counts"].items()}
    walls = {tuple(cell_pos) for cell_pos in data["walls"]}
    maximum = max(counts.values(), default=1)
    width, height = data["width"] * cell, data["height"] * cell + 30
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
           '<rect width="100%" height="100%" rx="12" fill="#fffafd"/>',
           f'<text x="4" y="20" font-family="sans-serif" font-weight="700" fill="#79516a" font-size="14">{html.escape(title)}</text>']
    for r in range(data["height"]):
        for c in range(data["width"]):
            count = counts.get((r, c), 0)
            shade = int(245 - count / maximum * 100)
            color = "#cbb9df" if (r, c) in walls else f"rgb(255,{shade},{shade})"
            svg.append(f'<rect x="{c*cell}" y="{r*cell+30}" width="{cell}" height="{cell}" fill="{color}" stroke="#fffafd"/>')
    return "".join(svg) + "</svg>"


def write_report(curves: dict, results: dict, snapshots: dict) -> None:
    report_dir = HERE / "report"
    report_dir.mkdir(exist_ok=True)
    _write_svg(report_dir / "learning.svg", _learning_svg(curves))
    _write_svg(report_dir / "comparison.svg", _bar_svg(results["agents"], results["maps"]))
    _write_svg(report_dir / "deaths.svg", _deaths_svg(results["deaths"], results["maps"]))
    agents = results["agents"]
    overall = {
        name: sum(per_map.values()) / len(per_map)
        for name, per_map in agents.items()
    }
    best_name = max(overall, key=overall.get)
    test_games = len(results["maps"]) * 20
    sections = [
        '<section class="report-card" id="learning"><div class="section-title"><span class="step">01</span><div><p class="eyebrow">Mācīšanās procesā</p><h2>Mācīšanās līkne</h2></div></div><p class="lede">Spēļu rezultāti ir viegli svārstīgi, tāpēc treknā līnija rāda pēdējo 50 spēļu slīdošo vidējo. Salīdzini, kā uzlabotas pazīmes un treniņš vairākās kartēs maina progresu.</p><figure><img src="learning.svg" alt="Mācīšanās līknes ar 50 spēļu slīdošo vidējo"><figcaption>Plānā līnija: atsevišķas spēles. Treknā līnija: 50 spēļu vidējais.</figcaption></figure></section>',
        '<section class="report-card" id="snapshots"><div class="section-title"><span class="step">02</span><div><p class="eyebrow">Pirms un pēc</p><h2>Kā politika mainās</h2></div></div><p class="lede">Vienā un tajā pašā atklātajā kartē redzama labākā modeļa izvēle pēc dažāda treniņa ilguma.</p><div class="boards">',
    ]
    for episodes in ("10", "100", "1000"):
        filename = f"snapshot_{episodes}.svg"
        _write_svg(report_dir / filename, _draw_board(snapshots[episodes], f"Pēc {episodes} spēlēm; āboli: {snapshots[episodes]['score']}"))
        sections.append(f'<figure><img src="{filename}" alt="Čūska pēc {episodes} spēlēm"><figcaption><strong>{episodes} spēles</strong><br>{snapshots[episodes]["score"]} āboli testa spēlē</figcaption></figure>')
    sections.extend([
        '</div></section>',
        '<section class="report-card" id="comparison"><div class="section-title"><span class="step">03</span><div><p class="eyebrow">Godīgs salīdzinājums</p><h2>Kurš apēd visvairāk?</h2></div></div><p class="lede">Vidējais ābolu skaits katrā kartē 20 vienādās testa spēlēs. Visas spēles izmanto sēklas 42–61.</p><figure><img src="comparison.svg" alt="Nejaušā, bāzes Q un labākā Q aģenta rezultātu salīdzinājums"><figcaption>Augstāks stabiņš nozīmē vairāk apēstu ābolu vienā spēlē.</figcaption></figure></section>',
        '<section class="report-card" id="deaths"><div class="section-title"><span class="step">04</span><div><p class="eyebrow">Kas aptur čūsku?</p><h2>Spēļu beigu iemesli</h2></div></div><p class="lede">Labākā Q aģenta nāves iemesli pa kartēm. Riņķošanā ieskaitīta arī bada nāve — pārāk ilga spēle bez ābola.</p><figure><img src="deaths.svg" alt="Labākā aģenta nāves iemesli katrā kartē"><figcaption>Joslas ir sadalītas proporcionāli katras kartes spēļu beigām.</figcaption></figure></section>',
        '<section class="report-card" id="heatmaps"><div class="section-title"><span class="step">05</span><div><p class="eyebrow">Karstie punkti</p><h2>Kur notiek sadursmes?</h2></div></div><p class="lede">Tumšāks rozā tonis apzīmē biežāku nāves vietu; violetās šūnas ir sienas. Kartes mala atzīmēta pie tuvākās kartes šūnas.</p><div class="heat-grid">',
    ])
    for map_name in results["maps"]:
        filename = f"heat_{map_name}.svg"
        _write_svg(report_dir / filename, _heatmap_svg(results["heatmaps"][map_name], map_name))
        sections.append(f'<figure><figcaption><strong>{html.escape(map_name)}</strong></figcaption><img src="{filename}" alt="{html.escape(map_name)} nāves siltumkarte"></figure>')
    sections.append('</div></section>')
    metrics = (
        ("Labākais vidējais", f"{overall[best_name]:.2f}", "āboli spēlē"),
        ("Labākais aģents", best_name, "visās kartēs vidēji"),
        ("Salīdzinājuma spēles", str(test_games), "20 spēles × karšu skaits"),
    )
    metric_cards = "".join(
        f'<article class="metric"><span>{html.escape(label)}</span><strong>{html.escape(value)}</strong><small>{html.escape(note)}</small></article>'
        for label, value, note in metrics
    )
    document = f"""<!doctype html>
<html lang="lv"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta name="theme-color" content="#fff5f8">
<title>Čūskiņas laboratorija — Q-learning</title>
<style>
:root{{--ink:#493846;--muted:#806d7b;--pink:#e58aa5;--pink-soft:#fff0f5;--purple:#8b6bb1;--mint:#68ae89;--line:#f0dfe8;--paper:#fffafd}}
*{{box-sizing:border-box}}html{{scroll-behavior:smooth;scroll-padding-top:84px}}
body{{margin:0;background:radial-gradient(ellipse at 10% 0%,#ffe8f0 0,transparent 34rem),radial-gradient(ellipse at 100% 12%,#eee5f7 0,transparent 32rem),#fff8fb;color:var(--ink);font:16px/1.65 system-ui,-apple-system,"Segoe UI",sans-serif}}
a{{color:inherit}}.shell{{max-width:1120px;margin:auto;padding:28px 24px 70px}}
.hero{{position:relative;overflow:hidden;padding:clamp(28px,6vw,64px);border:1px solid #f4dce7;border-radius:30px;background:linear-gradient(135deg,#fffafd 0%,#fff0f5 54%,#f3edfa 100%);box-shadow:0 18px 55px #82536c12}}
.hero:after{{content:"";position:absolute;width:220px;height:220px;right:5%;top:-90px;border:28px solid #e8b3c72a;border-radius:50%;box-shadow:0 0 0 22px #fff8,0 0 0 45px #cdb9e122}}
.brand{{display:inline-flex;gap:8px;align-items:center;padding:6px 12px;border-radius:99px;background:#fff;color:#9e6681;font-size:12px;font-weight:800;letter-spacing:.11em;text-transform:uppercase}}
h1{{max-width:700px;margin:18px 0 10px;font-size:clamp(34px,6vw,62px);line-height:1.04;letter-spacing:-.045em}}
.hero p{{max-width:680px;margin:0;color:var(--muted);font-size:18px}}
.pills{{display:flex;flex-wrap:wrap;gap:9px;margin-top:24px}}.pill{{padding:7px 12px;border:1px solid #efd9e4;border-radius:99px;background:#ffffffb8;color:#77566c;font-size:13px;font-weight:650}}
.nav{{position:sticky;top:10px;z-index:5;display:flex;gap:6px;overflow-x:auto;margin:18px 0 24px;padding:8px;border:1px solid #f0dfe8;border-radius:18px;background:#fffdfde8;backdrop-filter:blur(14px);box-shadow:0 8px 26px #6742580b}}
.nav a{{flex:none;padding:8px 12px;border-radius:12px;text-decoration:none;color:#795f70;font-size:13px;font-weight:700}}.nav a:hover{{background:var(--pink-soft);color:#a75377}}
.metrics{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin:0 0 20px}}
.metric{{display:flex;min-height:130px;flex-direction:column;justify-content:center;padding:19px 22px;border:1px solid var(--line);border-radius:20px;background:#fffdfd;box-shadow:0 9px 28px #82536c0a}}
.metric span,.metric small{{color:var(--muted);font-size:13px}}.metric strong{{margin:3px 0;font-size:clamp(20px,3vw,30px);line-height:1.2;overflow-wrap:anywhere}}.metric:first-child strong{{color:#bf6687}}
.report-card{{margin:18px 0;padding:clamp(20px,4vw,36px);border:1px solid var(--line);border-radius:24px;background:#fffdfd;box-shadow:0 12px 38px #82536c0a;scroll-margin-top:90px}}
.section-title{{display:flex;gap:15px;align-items:center;margin-bottom:8px}}.section-title h2{{margin:0;font-size:clamp(23px,3vw,32px);line-height:1.2;letter-spacing:-.025em}}
.step{{display:grid;width:44px;height:44px;flex:none;place-items:center;border-radius:15px;background:linear-gradient(145deg,#ffe4ed,#eee5f7);color:#986683;font-size:14px;font-weight:850}}
.eyebrow{{margin:0 0 2px;color:#b27691;font-size:11px;font-weight:850;letter-spacing:.13em;text-transform:uppercase}}
.lede{{max-width:820px;margin:10px 0 22px;color:var(--muted)}}figure{{margin:0;padding:10px;border:1px solid #f3e6ec;border-radius:17px;background:#fffafd}}
figure img{{display:block;width:100%;height:auto;border-radius:10px}}figcaption{{padding:9px 6px 2px;color:var(--muted);font-size:13px}}
.boards{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}}.boards figure img{{aspect-ratio:1.2;object-fit:contain;background:#fffafd}}
.heat-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}}.heat-grid figure img{{width:min(100%,360px);margin:auto}}
.footer{{padding:26px 8px 0;text-align:center;color:#907d8b;font-size:13px}}
@media(max-width:700px){{.shell{{padding:14px 12px 40px}}.hero{{border-radius:22px}}.metrics{{grid-template-columns:1fr}}.metric{{min-height:100px}}.boards{{grid-template-columns:1fr}}.nav{{top:4px}}}}
@media(prefers-reduced-motion:reduce){{html{{scroll-behavior:auto}}}}
</style></head>
<body><main class="shell">
<header class="hero"><span class="brand">● Q-learning laboratorija</span>
<h1>Čūska, kas mācās</h1>
<p>Vai neliela Q-tabula var iemācīties atrast ābolus un izvairīties no sienām? Te ir treniņa gaita, salīdzinājums un vietas, kur čūskai nepaveicās.</p>
<div class="pills"><span class="pill">ε-greedy izpēte</span><span class="pill">Sēklas 42–61</span><span class="pill">{len(results["maps"])} kartes</span><span class="pill">50 spēļu slīdošais vidējais</span></div></header>
<nav class="nav" aria-label="Atskaites sadaļas"><a href="#learning">Mācīšanās</a><a href="#snapshots">Pirms / pēc</a><a href="#comparison">Salīdzinājums</a><a href="#deaths">Nāves iemesli</a><a href="#heatmaps">Siltumkartes</a></nav>
<section class="metrics" aria-label="Galvenie rezultāti">{metric_cards}</section>
<p class="lede">Q-tabula izmanto 11 pamata pazīmes, šķēršļu attālumus trīs virzienos un ābola attāluma grupu. Atskaites attēli ir blakus failos un tiek ielādēti ar relatīviem ceļiem.</p>
{"".join(sections)}
<footer class="footer">Radīts ar zinātkāri, āboliem un mazliet Q-learning. ♡</footer>
</main></body></html>"""
    (report_dir / "report.html").write_text(document, encoding="utf-8")


def evaluate(tables: dict[str, QTable]) -> dict:
    maps = ["karte_1", "karte_2", "karte_3", "karte_klavs", "zane"]
    agents = {"Nejaušais": {}, "Bāzes Q": {}, "Labākais Q": {}}
    death_reasons = {name: {reason: 0 for reason in ("Siena/mala", "Ķermenis", "Riņķošana")}
                     for name in maps}
    heatmaps = {}
    for map_name in maps:
        template = make_env(map_name, 42)
        heat = {}
        for label, agent in agents.items():
            scores = []
            for seed in range(42, 62):
                env = make_env(map_name, seed)
                rng = random.Random(seed)
                view = env.view()
                for _ in range(3000):
                    old_view = view
                    if label == "Nejaušais":
                        action = rng.choice(ACTIONS)
                    else:
                        table = tables["Bāzes Q"] if label == "Bāzes Q" else tables["Labākais Q"]
                        action = table.choose(view)
                    view, _, done = env.step(action)
                    if not done:
                        continue
                    if env.food is None:
                        break
                    target = next_cell(old_view, action)
                    row, col = target
                    if not (0 <= row < env.height and 0 <= col < env.width) or target in env.walls:
                        reason = "Siena/mala"
                        cell = (min(max(row, 0), env.height - 1), min(max(col, 0), env.width - 1))
                    elif target in old_view.snake[:-1]:
                        reason, cell = "Ķermenis", target
                    else:
                        reason, cell = "Riņķošana", old_view.snake[0]
                    if label == "Labākais Q":
                        death_reasons[map_name][reason] += 1
                        key = f"{cell[0]},{cell[1]}"
                        heat[key] = heat.get(key, 0) + 1
                    break
                scores.append(env.score)
            agents[label][map_name] = sum(scores) / len(scores)
        heatmaps[map_name] = {
            "height": template.height, "width": template.width,
            "walls": [list(cell) for cell in sorted(template.walls)],
            "counts": heat,
        }
    return {"maps": maps, "agents": agents, "deaths": death_reasons, "heatmaps": heatmaps}


def run() -> None:
    rng = random.Random(42)
    curves = {}
    tables = {}
    configs = {
        "Bāzes Q-tabula": ("basic", ["karte_1"], 0.2, 0.9, 0.15, 0.15, None, False),
        "Uzlabotas pazīmes": ("enhanced", ["karte_1"], 0.12, 0.95, 1.0, 0.05, 0.995, False),
        "Treniņš vairākās kartēs": ("enhanced", ["karte_1", "karte_2", "karte_3"],
                                    0.1, 0.95, 1.0, 0.04, 0.997, True),
    }
    for index, (name, config) in enumerate(configs.items()):
        feature_mode, train_maps, alpha, gamma, epsilon, epsilon_min, decay, shaped = config
        table = QTable(feature_mode=feature_mode)
        scores = []
        map_rng = random.Random(42)
        if name == "Treniņš vairākās kartēs":
            snapshots = {}
        for episode in range(TRAIN_EPISODES[name]):
            map_name = map_rng.choice(train_maps)
            env = make_env(map_name, 1000 + index * 10000 + episode)
            current_epsilon = epsilon if decay is None else max(epsilon_min, epsilon * decay ** episode)
            scores.append(train_episode(env, table, rng, current_epsilon, alpha, gamma, shaped))
            if name == "Treniņš vairākās kartēs" and episode + 1 in (10, 100, 1000):
                snapshots[str(episode + 1)] = greedy_snapshot(table, "karte_1", 20000 + episode)
        tables[name] = table
        curves[name] = scores
        trailing = scores[-100:]
        print(f"{name}: {len(scores)} spēles; pēdējo 100 vidējais = {sum(trailing)/len(trailing):.2f}")

    best = tables["Treniņš vairākās kartēs"]
    table_path = HERE / "q_table.json"
    table_path.write_text(json.dumps(best.to_json_data({
        "algorithm": "Q-learning",
        "episodes": TRAIN_EPISODES["Treniņš vairākās kartēs"],
        "training_maps": configs["Treniņš vairākās kartēs"][1],
        "alpha": 0.1,
        "gamma": 0.95,
        "epsilon_schedule": "max(0.04, 1.0 * 0.997**episode)",
        "seed": 42,
    }), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    results = evaluate({"Bāzes Q": tables["Bāzes Q-tabula"], "Labākais Q": best})
    write_report(curves, results, snapshots)
    print("Vidējais ābolu skaits (sēklas 42–61):")
    for name, per_map in results["agents"].items():
        overall = sum(per_map.values()) / len(per_map)
        print(f"  {name}: {overall:.2f} ({', '.join(f'{key}={value:.2f}' for key, value in per_map.items())})")
    print(f"Tabula: {table_path}")
    print(f"Atskaite: {HERE / 'report' / 'report.html'}")


if __name__ == "__main__":
    run()
