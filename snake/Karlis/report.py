"""Build the self-contained HTML report and its relative SVG images."""
import html
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPORT_DIR = HERE / "report"
COLORS = ("#20a77a", "#e7a43b", "#e05c62", "#6486ed")


def save_svg(name, contents):
    (REPORT_DIR / name).write_text(contents, encoding="utf-8")


def polyline(values, width, height, maximum, color, stroke=2, opacity=1.0):
    if not values:
        return ""
    points = []
    for index, value in enumerate(values):
        x = 56 + index * (width - 76) / max(1, len(values) - 1)
        y = height - 34 - value * (height - 54) / max(1, maximum)
        points.append(f"{x:.1f},{y:.1f}")
    return (f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" '
            f'stroke-width="{stroke}" opacity="{opacity}" stroke-linejoin="round"/>')


def moving_average(values, window=50):
    total = 0.0
    result = []
    for index, value in enumerate(values):
        total += value
        if index >= window:
            total -= values[index - window]
        result.append(total / min(index + 1, window))
    return result


def learning_svg(experiments):
    width, height, maximum = 960, 320, max(
        5, max((max(row["scores"], default=0) for row in experiments), default=0))
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="#fff"/>']
    for tick in range(0, int(maximum) + 1, max(1, int(maximum) // 5)):
        y = height - 34 - tick * (height - 54) / maximum
        parts.append(f'<path d="M56 {y:.1f}H{width-20}" stroke="#e6e9ef"/>')
        parts.append(f'<text x="44" y="{y+4:.1f}" text-anchor="end" '
                     f'font-size="12" fill="#657080">{tick}</text>')
    for index, row in enumerate(experiments):
        scores = row["scores"]
        color = COLORS[index % len(COLORS)]
        smooth = moving_average(scores)
        parts.append(polyline(scores[::max(1, len(scores) // 500)], width, height,
                              maximum, color, 1, 0.16))
        parts.append(polyline(smooth[::max(1, len(smooth) // 500)], width, height,
                              maximum, color, 2.5))
        parts.append(f'<text x="{70+index*210}" y="22" fill="{color}" '
                     f'font-size="13">{html.escape(row["id"])}: '
                     f'{html.escape(row["title"])}</text>')
    parts.extend([f'<text x="{width/2}" y="{height-7}" text-anchor="middle" '
                  'font-size="12" fill="#657080">Spēļu numurs</text>', '</svg>'])
    return "".join(parts)


def bar_svg(labels, series, title):
    width, height = 900, 330
    top, bottom = 38, 270
    maximum = max(1, max((value for values in series.values() for value in values), default=1))
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="#fff"/>',
             f'<text x="20" y="24" font-size="14" fill="#253044">{html.escape(title)}</text>']
    group = (width - 80) / max(1, len(labels))
    bar_width = min(36, group / (len(series) + 1))
    for ix, label in enumerate(labels):
        xbase = 54 + ix * group
        for jx, (name, values) in enumerate(series.items()):
            value = values[ix]
            bar_height = value / maximum * (bottom - top)
            x = xbase + jx * (bar_width + 5)
            y = bottom - bar_height
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width}" '
                         f'height="{bar_height:.1f}" rx="3" fill="{COLORS[jx%len(COLORS)]}"/>')
            parts.append(f'<text x="{x+bar_width/2:.1f}" y="{y-4:.1f}" text-anchor="middle" '
                         f'font-size="10" fill="#425066">{value:.1f}</text>')
        parts.append(f'<text x="{xbase+group/2:.1f}" y="{bottom+20}" text-anchor="middle" '
                     f'font-size="11" fill="#425066">{html.escape(label)}</text>')
    legend_y = height - 8
    for ix, name in enumerate(series):
        x = 50 + ix * 170
        parts.append(f'<rect x="{x}" y="{legend_y-10}" width="10" height="10" '
                     f'fill="{COLORS[ix%len(COLORS)]}"/>')
        parts.append(f'<text x="{x+15}" y="{legend_y}" font-size="11" '
                     f'fill="#425066">{html.escape(name)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def read_map(name):
    path = HERE / "karte.txt" if name == "sava" else ROOT / "maps" / f"{name}.txt"
    rows = path.read_text(encoding="utf-8").split()
    return rows


def board_svg(name, snake=None, food=None, heat=None, caption=""):
    rows = read_map(name)
    cell, margin, header = 22, 24, 34
    width, height = len(rows[0]) * cell + margin * 2, len(rows) * cell + header + margin
    snake_map = {tuple(pos): index for index, pos in enumerate(snake or [])}
    heat_map = {(r, c): value for r, c, value in (heat or [])}
    max_heat = max(heat_map.values(), default=1)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
             f'<rect width="{width}" height="{height}" rx="10" fill="#fff"/>',
             f'<text x="{margin}" y="23" font-size="14" fill="#253044">'
             f'{html.escape(caption or name)}</text>']
    for r, row in enumerate(rows):
        for c, mark in enumerate(row):
            x, y = margin + c * cell, header + r * cell
            if mark == "#":
                fill = "#344256"
            elif (r, c) in snake_map:
                fill = "#20a77a" if snake_map[(r, c)] == 0 else "#75c9a8"
            elif food == [r, c] or food == (r, c):
                fill = "#e05c62"
            elif (r, c) in heat_map:
                opacity = 0.22 + 0.78 * heat_map[(r, c)] / max_heat
                fill = f"rgba(225,82,72,{opacity:.2f})"
            else:
                fill = "#f0f3f7"
            parts.append(f'<rect x="{x}" y="{y}" width="{cell-1}" height="{cell-1}" '
                         f'rx="3" fill="{fill}"/>')
    parts.append("</svg>")
    return "".join(parts)


def build(data):
    REPORT_DIR.mkdir(exist_ok=True)
    experiments = data["experiments"]
    best_id = experiments[-1]["id"]
    save_svg("learning_curve.svg", learning_svg(experiments))
    labels = [*data["maps"], "sava"]
    baseline = next(row["means"] for row in experiments if row["id"] == "E1")
    series = {
        "Nejaušais": [data["random_means"][name] for name in labels],
        "Bāzes (E1)": [baseline[name] for name in labels],
        f"Q-learning ({best_id})": [data["final_means"][name] for name in labels],
    }
    if "cycle_results" in data:
        series["Drošais cikls"] = [
            data["cycle_results"][name]["mean"] for name in labels]
    save_svg("comparison.svg", bar_svg(labels, series, "Vidējais ābolu skaits (20 spēles)"))

    causes = data["causes"]
    categories = ("siena/ķermenis", "riņķošana", "uzvara", "soļu limits")
    cause_series = {category: [causes[name].get(category, 0) for name in labels]
                    for category in categories}
    save_svg("deaths.svg", bar_svg(labels, cause_series, "Spēļu beigu iemesli (20 spēles)"))

    for name in labels:
        save_svg(f"heat_{name}.svg", board_svg(name, heat=data["heat"][name],
                                               caption=f"Nāves vietas: {name}"))
    for stage in data["stages"]:
        final = stage["trajectory"][-1] if stage["trajectory"] else {"snake": [], "food": None}
        save_svg(f"stage_{stage['game']}.svg",
                 board_svg("karte_1", final["snake"], final["food"],
                           caption=f"Pēc {stage['game']} apmācības spēlēm "
                                   f"(attēlotā testa spēle: {stage['score']} āboli)"))

    experiment_rows = []
    for row in experiments:
        means = row["means"]
        avg = sum(means[name] for name in data["maps"]) / len(data["maps"])
        experiment_rows.append(
            f"<tr><td>{html.escape(row['id'])}</td><td>{html.escape(row['title'])}</td>"
            f"<td>{row['episodes']}</td><td>{means['karte_1']:.1f}</td>"
            f"<td>{means['karte_2']:.1f}</td><td>{means['karte_3']:.1f}</td>"
            f"<td>{avg:.1f}</td><td>{means['sava']:.1f}</td></tr>")
    stage_cards = "".join(
        f'<figure><img src="stage_{stage["game"]}.svg" alt="Stāvoklis pēc '
        f'{stage["game"]} spēlēm"><figcaption>Pēc {stage["game"]} spēlēm</figcaption></figure>'
        for stage in data["stages"])
    heat_cards = "".join(
        f'<figure><img src="heat_{name}.svg" alt="Nāves vietu siltumkarte {name}">'
        f'<figcaption>{html.escape(name)} — biežākās nāves vietas</figcaption></figure>'
        for name in labels)
    cycle_rows = "".join(
        f'<tr><td>{html.escape(name)}</td><td>{result["wins"]}/{result["games"]}</td>'
        f'<td>{result["mean"]:.1f}</td><td>{result["max_steps"]}</td></tr>'
        for name, result in data.get("cycle_results", {}).items())
    cycle_table = (f"<table><thead><tr><th>Karte</th><th>Uzvaras</th>"
                   f"<th>Āboli</th><th>Maks. gājieni</th></tr></thead>"
                   f"<tbody>{cycle_rows}</tbody></table>" if cycle_rows else "")
    page = f"""<!doctype html>
<html lang="lv"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Čūska, kas mācās — atskaite</title>
<style>
body{{font:16px/1.55 system-ui,sans-serif;max-width:1080px;margin:32px auto;padding:0 20px;color:#253044}}
h1,h2{{line-height:1.2}}h2{{margin-top:42px}}figure{{margin:12px 0 24px}}
img{{max-width:100%;height:auto;border:1px solid #e6e9ef;border-radius:10px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px}}
table{{border-collapse:collapse;width:100%;font-size:14px}}th,td{{padding:8px;border-bottom:1px solid #e6e9ef;text-align:left}}
th{{background:#f4f6f9}}.note{{background:#f4f6f9;padding:14px;border-radius:8px}}
</style></head><body>
<h1>Čūska, kas mācās — Q-learning</h1>
<p>Eksperimenti atkārtojami ar <code>seed=42</code>. Vērtēšanas spēlēm lietoti seed 42–61,
bet apmācības vide izmanto atsevišķus seed no 100000. E5 tabulu izvēlējās pēc atsevišķas
validācijas (seed 200–219), nevis turnīra rezultātiem. Q-learning apmācības spēlēs
reģistrētas {data["training_wins"]} uzvaras. Atsevišķi pārbaudīta programmēta Hamiltona
cikla politika, kas, sekojot maršrutam, aizpilda visu karti.</p>
<h2>1. Mācīšanās līkne</h2>
<p>Līnijas rāda slīdošo vidējo 50 spēlēm; blāvās līnijas rāda katras spēles rezultātu.</p>
<img src="learning_curve.svg" alt="Mācīšanās līkne ar slīdošo vidējo">
<h2>2. Pirms un pēc</h2>
<p>Attēlotas testa spēles pēc attiecīgā apmācības posma, nevis apmācības trajektorijas.</p>
<div class="cards">{stage_cards}</div>
<h2>3. Aģentu salīdzinājums</h2>
<p>Q-learning kolonna rāda iemācītās politikas rezultātu. Drošā cikla kolonna ir
atsevišķa, programmēta politika (20 seed), nevis Q-learning sniegums.</p>
<img src="comparison.svg" alt="Nejaušā, bāzes un labākā aģenta salīdzinājums">
{cycle_table}
{"<p>Drošais cikls uzvarēja " + str(sum(row["wins"] for row in data["cycle_results"].values())) + " no " + str(sum(row["games"] for row in data["cycle_results"].values())) + " pilnas spēles. Šīm pilnajām spēlēm nav kopējā gājienu limita; turnīra izpildītājs spēli pārtrauc pēc 5000 gājieniem.</p>" if "cycle_results" in data else ""}
<h2>4. Spēļu beigu iemesli</h2>
<p>E5 biežākie spēļu beigu iemesli katrā kartē; uzvara ir atsevišķi uzskaitīta.</p>
<img src="deaths.svg" alt="Nāves iemesli kartēs">
<h2>5. Nāves vietu siltumkartes</h2>
<p>Sarkans tonis atbilst vietām, kurās E5 aģents sadūrās 20 vērtēšanas spēlēs.</p>
<div class="cards">{heat_cards}</div>
<h2>Eksperimentu kopsavilkums</h2>
<table><thead><tr><th>Nr.</th><th>Izmaiņa</th><th>Spēles</th><th>karte_1</th>
<th>karte_2</th><th>karte_3</th><th>Vidēji</th><th>Sava karte</th></tr></thead>
<tbody>{''.join(experiment_rows)}</tbody></table>
<h2>Secinājumi</h2>
<div class="note"><p><b>Vairākas izmaiņas:</b> E2 samazina ε, E3 pievieno tuvāko šķēršļu
attālumu un pieejamo izeju skaitu, E4 trenējas trīs kartēs, bet E5 izmanto atmiņu par
šūnām kopš ābola, īsāku lokālo risku un progresīvu atalgojumu. Nevienā eksperimentā
netiek lietots BFS vai gatavs maršruts. Turnīra hibrīda aģents papildus Q-learning
izmanto iepriekš aprēķinātu Hamiltona ciklu kartēm, kuram tas ir saglabāts.</p>
<p><b>E3 rezultāts:</b> ar papildu pazīmēm stāvokļu kombināciju skaits aug, un 1000 spēļu
nepietika, lai šī tabula iemācītos drošu politiku. E5 papildus izmanto mazāku relatīvo
rezerves tabulu gadījumiem, kad detalizētā stāvoklī pieredzes vēl ir maz.</p>
<p><b>Sienas:</b> bāzes stāvoklis redz tikai tiešo sadursmes risku, čūskas virzienu un
ābola debespusi. Tas nespēj atšķirt situācijas, kurās ābolu aizšķērso siena, tāpēc
kartēs ar šķēršļiem vajadzīga pieredze tieši šajās kartēs.</p>
<p><b>Pārnese:</b> sava karte netika izmantota E5 apmācībā. Tās rezultāts tabulā rāda,
cik labi apgūtās pazīmes pārnesas uz nepazīstamu šķēršļu izvietojumu.</p>
<p><b>Q-learning pret maršrutu:</b> Q-learning darbību vērtības apgūst no izmēģinājumiem
un atalgojuma. Hamiltona cikls ir skaidri programmēta droša rezerve; tā nav iemācīta
politika un netiek izmantota Q-learning eksperimentu rezultātu apgalvošanai.</p>
</div></body></html>"""
    (REPORT_DIR / "report.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    import json
    build(json.loads((REPORT_DIR / "data.json").read_text(encoding="utf-8")))
