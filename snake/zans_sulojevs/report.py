"""Build report/report.html and its images from report/data.json.

train.py calls build() after the training. You can also run this file alone:

    python snake/zans_sulojevs/report.py

Libraries: matplotlib and pillow.
"""
import html
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from ui_kit import DARK as T  # noqa: E402
from zans_core import MAP_TITLES, make_env  # noqa: E402

REPORT_DIR = HERE / "report"
DATA_PATH = REPORT_DIR / "data.json"

SERIES = [T["series-1"], T["series-2"], T["series-3"], T["series-4"]]
CAUSES = [("wall", "siena", SERIES[0]), ("body", "ķermenis", SERIES[1]),
          ("loop", "riņķošana (bads)", SERIES[2]), ("win", "uzvara", SERIES[3])]
# One hue from dark to light. A light cell means many deaths on the dark map.
HEAT = LinearSegmentedColormap.from_list("heat", ["#0e3d7e", "#338ced", "#cce3fd"])

plt.rcParams.update({
    "figure.facecolor": T["panel"], "axes.facecolor": T["panel"], "savefig.facecolor": T["panel"],
    "text.color": T["text"], "axes.labelcolor": T["muted"], "axes.edgecolor": T["line-strong"],
    "xtick.color": T["muted"], "ytick.color": T["muted"], "grid.color": T["line"],
    "axes.grid": True, "axes.axisbelow": True, "axes.spines.top": False,
    "axes.spines.right": False, "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 9,
    "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlecolor": T["text"],
    "legend.frameon": False, "legend.labelcolor": T["text-2"], "figure.dpi": 130,
})


def lv(value, digits=1):
    """Format a number with a decimal comma."""
    return f"{value:.{digits}f}".replace(".", ",")


def moving_average(values, window):
    out, total = [], 0.0
    for index, value in enumerate(values):
        total += value
        if index >= window:
            total -= values[index - window]
        out.append(total / min(index + 1, window))
    return out


def course_average(means):
    names = ("karte_1", "karte_2", "karte_3")
    return sum(means[name] for name in names) / len(names)


def save(fig, name):
    fig.savefig(REPORT_DIR / name, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- figures

def figure_learning(data):
    """Small multiples: one panel for each experiment, points and moving average."""
    experiments = data["experiments"]
    cols = 4
    rows = -(-len(experiments) // cols)
    top = max(max(e["scores"]) for e in experiments)
    fig, axes = plt.subplots(rows, cols, figsize=(12, 2.9 * rows), sharey=True)
    axes = list(axes.flat)
    for ax, e in zip(axes, experiments):
        scores = e["scores"]
        window = 50 if len(scores) <= 1000 else 200
        step = max(1, len(scores) // 1500)
        ax.plot(range(0, len(scores), step), scores[::step], ".", ms=2, color=T["faint"],
                alpha=0.55, label="āboli spēlē")
        ax.plot(moving_average(scores, window), color=SERIES[0], lw=2,
                label="slīdošais vidējais")
        ax.set_title(f"{e['id']}  {e['title']}", loc="left")
        ax.set_ylim(0, top * 1.05)
        ax.set_xlabel(f"spēle (vidējais pa {window})")
    axes[0].set_ylabel("āboli")
    axes[cols].set_ylabel("āboli")
    for ax in axes[len(experiments):]:
        ax.axis("off")
    handles, labels = axes[0].get_legend_handles_labels()
    axes[-1].legend(handles, labels, loc="center", markerscale=5)
    fig.tight_layout()
    save(fig, "fig1_macisanas_likne.png")


def draw_frame(env, snake, food, cell=18):
    """Draw one state of the game as an image."""
    image = Image.new("RGB", (env.width * cell, env.height * cell), T["stage"])
    draw = ImageDraw.Draw(image)
    for r, c in env.walls:
        draw.rectangle([c * cell, r * cell, (c + 1) * cell - 1, (r + 1) * cell - 1],
                       fill=T["line-strong"])
    if food:
        r, c = food
        draw.ellipse([c * cell + 3, r * cell + 3, (c + 1) * cell - 4, (r + 1) * cell - 4],
                     fill=T["danger"])
    for index, (r, c) in enumerate(snake):
        color = T["accent-strong"] if index == 0 else T["accent"]
        draw.rectangle([c * cell + 1, r * cell + 1, (c + 1) * cell - 2, (r + 1) * cell - 2],
                       fill=color)
    return image


def figure_stages(data):
    """Animated GIF for each stage of the training."""
    env = make_env(data["snapshot_map"], data["seed"])
    names = []
    for index, stage in enumerate(data["stages"], start=1):
        frames = [draw_frame(env, [tuple(cell) for cell in snake], tuple(food) if food else None)
                  for snake, food in stage["frames"]]
        frames += [frames[-1]] * 12           # Hold the last frame for a moment.
        name = f"fig2_posms_{index}.gif"
        palette = [f.convert("P", palette=Image.ADAPTIVE, colors=16) for f in frames]
        palette[0].save(REPORT_DIR / name, save_all=True, append_images=palette[1:],
                        duration=70, loop=0, optimize=True)
        names.append(name)
    return names


def figure_compare(data, baseline, best):
    """Grouped bars: random, baseline and best agent on every map."""
    maps = data["maps"]
    groups = [("Nejaušais", data["random"]["means"]), (f"Bāzes ({baseline['id']})",
              baseline["means"]), (f"Labākais ({best['id']})", best["means"])]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    width = 0.26
    for index, (label, means) in enumerate(groups):
        xs = [i + (index - 1) * width for i in range(len(maps))]
        values = [means[name] for name in maps]
        ax.bar(xs, values, width - 0.03, color=SERIES[index], label=label)
        for x, value in zip(xs, values):
            ax.text(x, value + 0.6, lv(value), ha="center", va="bottom", fontsize=8,
                    color=T["text"])
    ax.set_xticks(range(len(maps)), [MAP_TITLES[name] for name in maps])
    ax.set_ylabel("vidēji āboli spēlē")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper right", ncols=3)
    ax.set_ylim(0, max(best["means"].values()) * 1.22)
    save(fig, "fig3_salidzinajums.png")


def figure_deaths(data, baseline, best):
    """Stacked bars: the reason of the end of the game, for each map."""
    maps = data["maps"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 2.9), sharey=True)
    for ax, record in zip(axes, (baseline, best)):
        left = [0] * len(maps)
        for key, label, color in CAUSES:
            values = [record["causes"][name].get(key, 0) for name in maps]
            if not any(values):
                continue
            ax.barh(range(len(maps)), values, left=left, color=color, label=label, height=0.62,
                    edgecolor=T["panel"], linewidth=2)
            for row, (value, start) in enumerate(zip(values, left)):
                if value >= 2:
                    ax.text(start + value / 2, row, str(value), ha="center", va="center",
                            fontsize=8, color="#ffffff", fontweight="bold")
            left = [a + b for a, b in zip(left, values)]
        ax.set_yticks(range(len(maps)), [MAP_TITLES[name] for name in maps])
        ax.invert_yaxis()
        ax.set_title(f"{record['id']}  {record['title']}", loc="left")
        ax.set_xlabel("spēles (no 20)")
        ax.set_xticks(range(0, 21, 5))
        ax.grid(axis="y", visible=False)
    handles, labels = {}, []
    for ax in axes:
        for handle, label in zip(*ax.get_legend_handles_labels()):
            handles.setdefault(label, handle)
    fig.legend(handles.values(), handles.keys(), loc="upper center", ncols=4,
               bbox_to_anchor=(0.5, 1.08))
    fig.tight_layout()
    save(fig, "fig4_naves_iemesli.png")


def figure_heatmap(data, baseline, best):
    """Map of the places of death: rows are agents, columns are maps."""
    maps = data["maps"]
    fig, axes = plt.subplots(2, len(maps), figsize=(11, 5.9))
    for row, (key, record) in enumerate((("baseline", baseline), ("best", best))):
        for col, map_name in enumerate(maps):
            ax = axes[row][col]
            env = make_env(map_name, data["seed"])
            cells = data["heat"][key][map_name]
            peak = max((n for _, _, n in cells), default=1)
            ax.set_facecolor(T["stage"])
            for r, c in env.walls:
                ax.add_patch(plt.Rectangle((c, r), 1, 1, color=T["line-strong"], lw=0))
            for r, c, n in cells:
                ax.add_patch(plt.Rectangle((c + 0.06, r + 0.06), 0.88, 0.88,
                                           color=HEAT(n / peak), lw=0))
            ax.set_xlim(0, env.width)
            ax.set_ylim(env.height, 0)
            ax.set_aspect("equal")
            ax.set_xticks([])
            ax.set_yticks([])
            ax.grid(False)
            for spine in ax.spines.values():
                spine.set_visible(False)
            ax.set_title(f"{record['id']} · {MAP_TITLES[map_name]} · maks. {peak}", loc="left",
                         fontsize=9)
    fig.tight_layout()
    bar = fig.colorbar(plt.cm.ScalarMappable(cmap=HEAT), ax=axes, fraction=0.02, pad=0.02,
                       ticks=[0, 1])
    bar.ax.set_yticklabels(["maz", "daudz"])
    bar.outline.set_visible(False)
    save(fig, "fig5_siltumkarte.png")


# ---------------------------------------------------------------- HTML

CSS = """
:root{--bg:%(bg)s;--panel:%(panel)s;--line:%(line)s;--line-strong:%(line-strong)s;
--text:%(text)s;--text-2:%(text-2)s;--muted:%(muted)s;--faint:%(faint)s;--accent:%(accent)s;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);
font:400 13px/1.55 "Geist",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1040px;margin:0 auto;padding:28px 16px 60px}
h1{font-size:20px;margin:0 0 4px}h2{font-size:15px;margin:0 0 8px}
p{margin:6px 0;color:var(--text-2)}a{color:var(--accent)}
.sub{color:var(--muted);margin-bottom:18px}
nav,section,.stats{background:var(--panel);border:1px solid var(--line);border-radius:10px}
nav{padding:12px 16px;margin-bottom:16px}nav ol{margin:6px 0 0;padding-left:20px}
section{padding:16px;margin-bottom:16px}
img{max-width:100%%;height:auto;border-radius:8px;display:block}
.stats{display:flex;flex-wrap:wrap;margin-bottom:16px;overflow:hidden}
.stats div{flex:1 1 150px;padding:9px 12px;border-right:1px solid var(--line)}
.stats small{display:block;color:var(--faint);font-size:11px}
.stats b{font:600 15px "JetBrains Mono",ui-monospace,Consolas,monospace}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%%;font-size:12px}
th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{color:var(--muted);font-weight:500}
td.n{font-family:"JetBrains Mono",ui-monospace,Consolas,monospace;text-align:right;white-space:nowrap}
tr.best td{color:var(--text);background:rgba(143,128,245,.10)}
.gifs{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.gifs figure{margin:0}.gifs figcaption{color:var(--muted);font-size:12px;margin-top:6px}
.concl{border-left:2px solid var(--accent);padding-left:10px;margin-top:10px}
""" % T


def experiments_table(data):
    maps = data["maps"]
    head = "".join(f"<th>{MAP_TITLES[name]}</th>" for name in maps)
    rows = [f"<tr><td>E0</td><td>Nejaušais aģents</td><td>darbība ir nejauša</td><td class='n'>–</td>"
            + "".join(f"<td class='n'>{lv(data['random']['means'][name])}</td>" for name in maps)
            + f"<td class='n'>{lv(course_average(data['random']['means']))}</td></tr>"]
    for e in data["experiments"]:
        cells = "".join(f"<td class='n'>{lv(e['means'][name])}</td>" for name in maps)
        rows.append(f"<tr class='{'best' if e['best'] else ''}'><td>{e['id']}</td>"
                    f"<td>{html.escape(e['title'])}</td><td>{html.escape(e['change'])}</td>"
                    f"<td class='n'>{e['games']}</td>{cells}"
                    f"<td class='n'>{lv(course_average(e['means']))}</td></tr>")
    return ("<div class='scroll'><table><thead><tr><th>Nr.</th><th>Eksperiments</th>"
            f"<th>Kas mainīts</th><th>Spēles</th>{head}<th>Vidēji 3 kursa kartēs</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table></div>")


def cause_text(record, map_name):
    names = {key: label for key, label, _ in CAUSES}
    causes = record["causes"][map_name]
    top = max(causes, key=causes.get)
    return f"{names.get(top, top)} ({causes[top]} no 20)"


def tail_mean(record, games=200):
    """Mean apples in the last training games of an experiment."""
    tail = record["scores"][-games:]
    return sum(tail) / len(tail)


def peak(data, agent, map_name):
    """Largest number of deaths in one cell."""
    return max((n for _, _, n in data["heat"][agent][map_name]), default=0)


def build():
    """Make all images and the HTML file."""
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    experiments = data["experiments"]
    baseline = experiments[0]
    best = next(e for e in experiments if e["best"])
    by_id = {e["id"]: e for e in experiments}
    own = data["own_map"]

    figure_learning(data)
    gif_names = figure_stages(data)
    figure_compare(data, baseline, best)
    figure_deaths(data, baseline, best)
    figure_heatmap(data, baseline, best)

    random_avg = course_average(data["random"]["means"])
    base_avg, best_avg = course_average(baseline["means"]), course_average(best["means"])
    gifs = "".join(
        f"<figure><img src='{name}' alt='Čūskas spēle {html.escape(stage['label'])}'>"
        f"<figcaption>{html.escape(stage['label'])}: {stage['score']} āboli, "
        f"{stage['steps']} soļi</figcaption></figure>"
        for name, stage in zip(gif_names, data["stages"]))
    titles = ["Mācīšanās līknes", "Pirms un pēc", "Aģentu salīdzinājums", "Nāves iemesli",
              "Bojāejas vietu siltumkarte"]
    toc = "".join(f"<li><a href='#att{i}'>{i}. att. {title}</a></li>"
                  for i, title in enumerate(titles, start=1))
    stage_scores = ", ".join(str(stage["score"]) for stage in data["stages"])
    e5, e7 = by_id.get("E5"), by_id.get("E7")

    page = f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Čūska, kas mācās — atskaite</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body><main>
<h1>Čūska, kas mācās (Q-learning)</h1>
<p class="sub">Žans Sulojevs · atskaiti izveidoja <code>train.py</code> un <code>report.py</code> ·
seed = {data['seed']} · vērtēšana: 20 spēles kartē, seed {data['eval_seeds'][0]}–{data['eval_seeds'][1]}</p>

<div class="stats">
<div><small>Nejaušais aģents</small><b>{lv(random_avg)}</b></div>
<div><small>Bāzes aģents ({baseline['id']})</small><b>{lv(base_avg)}</b></div>
<div><small>Labākais aģents ({best['id']})</small><b>{lv(best_avg)}</b></div>
<div><small>Sava karte (pārnese)</small><b>{lv(best['means'][own])}</b></div>
<div><small>Q tabulas stāvokļi</small><b>{best['states']}</b></div>
</div>

<nav><b>Saturs</b><ol>{toc}<li><a href="#tabula">Eksperimentu tabula</a></li></ol></nav>

<section><h2>Kopsavilkums</h2>
<p>Vidēji 3 kursa kartēs nejaušais aģents apēd {lv(random_avg)} ābolus, bāzes aģents — {lv(base_avg)},
labākais aģents — {lv(best_avg)} (skat. 3. att.). Bāzes aģents kartēs ar sienām iestrēgst riņķošanā
(skat. 4. att.). To novērš treniņš visās kartēs un pazīme par jau apmeklētajām šūnām
(skat. 1. att. un eksperimentu tabulu).</p></section>

<section id="att1"><h2>1. att. Mācīšanās līknes</h2>
<img src="fig1_macisanas_likne.png" alt="Āboli pa spēlēm un slīdošais vidējais katram eksperimentam">
<p class="concl">Punkti ir āboli vienā treniņa spēlē, līnija — slīdošais vidējais. Ar nemainīgu ε = 0,1 ({baseline['id']})
līkne apstājas pie apmēram {lv(tail_mean(baseline))} āboliem. Pārējās līknes sāk augt tikai tad, kad ε kļūst mazs, un
{best['id']} treniņa beigās vidēji apēd {lv(tail_mean(best))} ābolus. Treniņā daļa gājienu ir nejauši,
tāpēc šie skaitļi ir mazāki nekā turnīra spēlēs (skat. 3. att.).</p></section>

<section id="att2"><h2>2. att. Pirms un pēc</h2>
<div class="gifs">{gifs}</div>
<p class="concl">Viena un tā pati spēle ({data['snapshot_map']}, seed {data['seed']}) ar {best['id']} tabulu dažādos
treniņa brīžos: {stage_scores} āboli. Ar katru posmu čūska apēd vairāk ābolu, pirms spēle beidzas. Katrs GIF rāda ne vairāk kā pirmos 260 spēles soļus.</p></section>

<section id="att3"><h2>3. att. Aģentu salīdzinājums</h2>
<img src="fig3_salidzinajums.png" alt="Nejaušā, bāzes un labākā aģenta vidējie āboli katrā kartē">
<p class="concl">Labākais aģents pārspēj bāzes aģentu visās kartēs. Lielākā starpība ir kartēs ar sienām:
karte_3 dod {lv(best['means']['karte_3'])} pret {lv(baseline['means']['karte_3'])} āboliem. Savā kartē, kurā aģents
nav trenēts, tas apēd {lv(best['means'][own])} ābolus (bāzes aģents — {lv(baseline['means'][own])}).</p></section>

<section id="att4"><h2>4. att. Nāves iemesli</h2>
<img src="fig4_naves_iemesli.png" alt="Spēles beigu iemesli katrā kartē bāzes un labākajam aģentam">
<p class="concl">Bāzes aģentam kartē karte_3 biežākais iemesls ir {cause_text(baseline, 'karte_3')}: tas neredz sienu
starp galvu un ābolu un staigā turp un atpakaļ. Labākajam aģentam tur biežākais iemesls ir
{cause_text(best, 'karte_3')}, tātad čūska mirst vēlāk, kad tā jau ir gara.</p></section>

<section id="att5"><h2>5. att. Bojāejas vietu siltumkarte</h2>
<img src="fig5_siltumkarte.png" alt="Šūnas, kurās čūska iet bojā, uzzīmētas uz kartēm">
<p class="concl">Katrai kartei izspēlētas {data['heatmap_games']} papildu spēles (seed 1000–1199), jo 20 spēlēs punktu
ir par maz. Gaišāka šūna nozīmē vairāk nāvju. Bāzes aģentam kartē “{MAP_TITLES[own]}” {peak(data, 'baseline', own)} spēles
beidzas vienā un tajā pašā šūnā, jo tur tas riņķo. Labākajam aģentam lielākais skaits vienā šūnā ir {peak(data, 'best', own)},
un nāves vietas ir izkliedētas pa visu laukumu.</p></section>

<section id="tabula"><h2>Eksperimentu tabula</h2>
{experiments_table(data)}
<p>Skaitļi ir vidējie āboli 20 turnīra spēlēs. Izcelta rinda ir aģents, kas saglabāts failā
<code>q_table.json</code>. Tabulu {best['id']} izvēlējās pēc validācijas spēlēm (seed
{data['validation_seeds'][0]}–{data['validation_seeds'][1]}): labākā bija pēc {best['selected_game']} spēlēm.
{f"Treniņš 3 kartēs ({e5['id']}) kursa kartēs dod {lv(course_average(e5['means']))}." if e5 else ""}
{f"Cits atalgojums ({e7['id']}) dod {lv(course_average(e7['means']))} pret {lv(best_avg)} bez tā." if e7 else ""}</p>
</section>
</main></body></html>
"""
    (REPORT_DIR / "report.html").write_text(page, encoding="utf-8")
    print(f"Atskaite: {REPORT_DIR / 'report.html'}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    build()
