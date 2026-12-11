"""Pilnais treniņš: eksperimenti, q_table.json, results.json un report/report.html.

    python snake/test_not_bad/train.py            # ap 2 minūtes

Treniņa spēles lieto sēklas no 1000, izvēle starp eksperimentiem — 500–519,
gala salīdzinājums — turnīra sēklas 42–61, siltumkarte — 5000–5099.
"""
import json
import random
import sys
import time
from collections import Counter
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from eduards_core import (HERE, OWN_MAP, SEED, TOURNAMENT_SEEDS, TRAIN_SEED0, VALID_SEEDS, Game,  # noqa: E402
                  QAgent, all_maps, evaluate, make_env)

GAMES = 3000
CHECKPOINTS = (10, 100, 1000)
TRAIN_MAPS = ("karte_1", "karte_2", "karte_3")
REPORT = HERE / "report"
COLORS = ("#2a78d6", "#d9622b", "#1a9a4b", "#8a5cd0", "#c23b6a")
CAUSES = ("siena", "ķermenis", "riņķošana", "uzvara")
CAUSE_COLORS = {"siena": "#e69a2e", "ķermenis": "#d03b3b", "riņķošana": "#8a5cd0",
                "uzvara": "#1a9a4b"}

EXPERIMENTS = (
    ("E1", "Bāze: 11 pazīmes, karte_1",
     dict(features="basic", maps=("karte_1",))),
    ("E2", "Bāze ar γ = 0,95 un lēnāku ε samazināšanu",
     dict(features="basic", maps=("karte_1",), gamma=0.95, decay=0.998)),
    ("E3", "+ 3 strupceļa pazīmes (14), karte_1",
     dict(features="extended", maps=("karte_1",))),
    ("E4", "+ treniņš visās 3 kartēs",
     dict(features="extended", maps=TRAIN_MAPS, decay=0.998)),
    ("E5", "+ treniņa atalgojums par tuvošanos ābolam",
     dict(features="extended", maps=TRAIN_MAPS, decay=0.998, shaping=True)),
)


class RandomAgent(QAgent):
    """Nejaušais aģents: Q tabulu nelieto."""

    def __init__(self):
        super().__init__("basic", seed=SEED)

    def choose(self, s, greedy=False):
        return self.rng.choice((0, 1, 2)), True


def run_experiment(cfg):
    agent = QAgent(cfg["features"], gamma=cfg.get("gamma", 0.9),
                   eps_decay=cfg.get("decay", 0.995))
    maps = cfg["maps"]
    curve, snapshots = [], {}
    for i in range(GAMES):
        if i in CHECKPOINTS:
            snapshots[i] = record_game(agent, "karte_2", VALID_SEEDS[0])
        game = Game(agent, maps[i % len(maps)], TRAIN_SEED0 + i, shaping=cfg.get("shaping", False))
        game.play()
        agent.end_game()
        curve.append(game.env.score)
    return agent, curve, snapshots


def record_game(agent, map_name, seed, limit=400):
    """Viena spēle bez mācīšanās; atgriež kadrus (karte, čūska, ābols)."""
    game = Game(agent, map_name, seed, learn=False, greedy=True)
    frames = [(game.view.snake, game.view.food)]
    while not game.done and game.steps < limit:
        game.step()
        frames.append((game.view.snake, game.view.food))
    return {"map": map_name, "walls": sorted(game.env.walls), "h": game.env.height,
            "w": game.env.width, "frames": frames, "apples": game.env.score}


def scores(agent, seeds):
    return {m: evaluate(agent, m, seeds) for m in all_maps()}


def means(results):
    return {m: mean(x[0] for x in rows) for m, rows in results.items()}


# ---------- attēli ----------

def save(fig, name):
    fig.savefig(REPORT / name, dpi=110, bbox_inches="tight")
    plt.close(fig)
    return name


def smooth(values, k=100):
    out, total = [], 0
    for i, v in enumerate(values):
        total += v
        if i >= k:
            total -= values[i - k]
        out.append(total / min(i + 1, k))
    return out


def fig_curves(runs):
    fig, ax = plt.subplots(figsize=(10, 4.6))
    for (code, title, _), color in zip(EXPERIMENTS, COLORS):
        curve = runs[code]["curve"]
        ax.plot(curve, color=color, alpha=0.12, lw=0.6)
        ax.plot(smooth(curve), color=color, lw=2, label=f"{code}: {title}")
    ax.set(xlabel="Treniņa spēle", ylabel="Āboli spēlē", title="Āboli pa spēlēm (līnija — vidēji 100)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, loc="upper left")
    return save(fig, "fig1_macisanas_likne.png")


def gif(snap, name, cell=14):
    h, w = snap["h"], snap["w"]
    walls = snap["walls"]
    frames = []
    for snake, food in snap["frames"]:
        img = Image.new("RGB", (w * cell, h * cell), "#1a1e24")
        d = ImageDraw.Draw(img)
        box = lambda rc, p=0: (rc[1] * cell + p, rc[0] * cell + p,  # noqa: E731
                               rc[1] * cell + cell - 1 - p, rc[0] * cell + cell - 1 - p)
        for rc in walls:
            d.rectangle(box(rc), fill="#4a5262")
        if food:
            d.ellipse(box(food, 2), fill="#e5484d")
        for i, rc in enumerate(snake):
            d.rectangle(box(rc, 0 if i == 0 else 1), fill="#5ad18a" if i == 0 else "#2f9e63")
        frames.append(img)
    frames += [frames[-1]] * 15      # beigās brīdi apstājas
    frames[0].save(REPORT / name, save_all=True, append_images=frames[1:], duration=70, loop=0)
    return name


def fig_compare(final):
    names = list(final)
    maps = all_maps()
    fig, ax = plt.subplots(figsize=(10, 4.2))
    width = 0.8 / len(names)
    for k, (name, color) in enumerate(zip(names, ("#9aa3b0", COLORS[0], COLORS[2]))):
        vals = [final[name][m] for m in maps]
        xs = [i + (k - (len(names) - 1) / 2) * width for i in range(len(maps))]
        bars = ax.bar(xs, vals, width, label=name, color=color)
        ax.bar_label(bars, fmt="%.1f", fontsize=8)
    ax.set_xticks(range(len(maps)), [m if m != OWN_MAP else "mana_karte (netrenēta)" for m in maps])
    ax.set(ylabel="Vidēji āboli (turnīra sēklas 42–61)")
    ax.grid(axis="y", alpha=0.3)
    ax.legend()
    return save(fig, "fig3_salidzinajums.png")


def fig_deaths(detail):
    maps = all_maps()
    fig, axes = plt.subplots(1, len(detail), figsize=(10, 3.8), sharey=True)
    for ax, (name, results) in zip(axes, detail.items()):
        bottom = [0] * len(maps)
        for cause in CAUSES:
            vals = [100 * sum(1 for x in results[m] if x[1] == cause) / len(results[m]) for m in maps]
            ax.bar(range(len(maps)), vals, bottom=bottom, color=CAUSE_COLORS[cause], label=cause)
            bottom = [b + v for b, v in zip(bottom, vals)]
        ax.set_xticks(range(len(maps)), maps, rotation=15, fontsize=8)
        ax.set_title(name)
    axes[0].set_ylabel("% spēļu")
    axes[-1].legend(fontsize=8, loc="lower right")
    return save(fig, "fig4_naves_iemesli.png")


def fig_heat(agent):
    maps = all_maps()
    fig, axes = plt.subplots(1, len(maps), figsize=(12, 3.6))
    for ax, m in zip(axes, maps):
        env = make_env(m, 0)
        counts = Counter(cell for _, _, cell in evaluate(agent, m, range(5000, 5100)) if cell)
        grid = [[float("nan") if (r, c) in env.walls else counts.get((r, c), 0)
                 for c in range(env.width)] for r in range(env.height)]
        for (r, c), n in counts.items():   # nāve sienā: sienas šūnā ieraksta skaitu
            if (r, c) in env.walls:
                ax.text(c, r, str(n), ha="center", va="center", fontsize=6, color="white")
        ax.imshow(grid, cmap="Reds", vmin=0)
        ax.imshow([[1 if (r, c) in env.walls else float("nan") for c in range(env.width)]
                   for r in range(env.height)], cmap="Greys", vmin=0, vmax=1.6, alpha=0.9)
        ax.set_title(m, fontsize=9)
        ax.set_xticks([])
        ax.set_yticks([])
    return save(fig, "fig5_siltumkarte.png")


# ---------- atskaite ----------

def html_report(ctx):
    rows = "".join(
        f"<tr><td>{code}</td><td>{title}</td>"
        + "".join(f"<td>{ctx['valid'][code][m]:.1f}</td>" for m in all_maps())
        + f"<td><b>{ctx['valid_avg'][code]:.1f}</b></td><td>{ctx['states'][code]}</td></tr>"
        for code, title, _ in EXPERIMENTS)
    best = ctx["best"]
    f = ctx["final"]
    gifs = "".join(
        f"<figure><img src='{name}'><figcaption>pēc {n} spēlēm: {apples} āboli</figcaption></figure>"
        for n, name, apples in ctx["gifs"])
    head_maps = "".join(f"<th>{m}</th>" for m in all_maps())
    return f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8"><title>Čūska, kas mācās — atskaite</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;max-width:1040px;margin:30px auto;padding:0 16px;color:#222;line-height:1.5}}
h1{{margin-bottom:4px}} .sub{{color:#666}}
table{{border-collapse:collapse;margin:12px 0;font-size:14px}} td,th{{border:1px solid #ccc;padding:4px 10px;text-align:right}}
td:nth-child(2),th:nth-child(2){{text-align:left}}
figure{{margin:18px 0}} img{{max-width:100%}} figcaption{{color:#555;font-size:14px}}
.gifs{{display:flex;gap:16px}} .gifs figure{{margin:0}}
h2{{border-top:1px solid #ddd;padding-top:16px}}
</style></head><body>
<h1>Čūska, kas mācās (Q-learning)</h1>
<p class="sub">Katrs eksperiments: {GAMES} treniņa spēles. Izvēle — sēklas 500–519,
gala salīdzinājums — turnīra sēklas 42–61. Labākais eksperiments: <b>{best}</b>.</p>

<h2>Eksperimenti (validācija, vidēji āboli)</h2>
<table><tr><th>Kods</th><th>Eksperiments</th>{head_maps}<th>Vidēji</th><th>Stāvokļi</th></tr>{rows}</table>

<h2>1. attēls. Mācīšanās līkne</h2>
<figure><img src="{ctx['fig1']}"></figure>
<p>Bāzes aģents (E1) kartē karte_1 iemācās līdz ~{ctx['tail']['E1']:.0f} āboliem spēlē, bet
ar strupceļa pazīmēm (E3) — līdz ~{ctx['tail']['E3']:.0f}. Treniņš trīs kartēs (E4, E5) līkni pazemina, jo tajā ir arī grūtākās kartes,
taču aģents tad prot spēlēt visur (sk. 3. attēlu).</p>

<h2>2. attēls. Pirms un pēc ({best}, karte_2)</h2>
<div class="gifs">{gifs}</div>
<p>Viena un tā pati spēle (karte_2, sēkla 500) ar ε = 0 trīs treniņa brīžos. Pēc 10 spēlēm Q tabulā ir tikai daži
stāvokļi, tāpēc čūska izvēlas gandrīz vienmēr to pašu darbību; vēlāk tā mērķtiecīgi iet pie āboliem un apiet sienu.</p>

<h2>3. attēls. Salīdzinājums visās kartēs</h2>
<figure><img src="{ctx['fig3']}"></figure>
<p>Nejaušais aģents apēd vidēji {mean(f['Nejaušais'].values()):.1f} ābolu, bāze (E1) — {mean(f['Bāze (E1)'].values()):.1f},
labākais ({best}) — {mean(f[f'Labākais ({best})'].values()):.1f}. Bāzes aģents kartē karte_3 krīt līdz {f['Bāze (E1)']['karte_3']:.1f},
jo karte_1 tam nekad nav rādījusi iekšējās sienas un 11 pazīmes neredz strupceļus. Savā kartē, kurā netrenēja,
labākais aģents apēd {f[f'Labākais ({best})'][OWN_MAP]:.1f} ābolu: pazīmes ir relatīvas, tāpēc zināšanas pārnesas.</p>

<h2>4. attēls. Nāves iemesli</h2>
<figure><img src="{ctx['fig4']}"></figure>
<p>Kartēs ar sienām (karte_2, karte_3) bāzes aģents {ctx['loop']['Bāze (E1)']:.0f} % spēļu beidz ar riņķošanu:
ābols ir aiz sienas, 11 pazīmes saka tikai "ābols pa labi" un "briesmas taisni", un čūska griežas uz vietas, līdz
iestājas bads. Labākajam aģentam riņķošanas ir {ctx['loop'][f'Labākais ({best})']:.0f} %. Kartē karte_1 abi
galvenokārt iet bojā paša ķermenī, kad čūska kļūst gara: pazīmes redz tikai blakus šūnas.</p>

<h2>5. attēls. Kur čūska iet bojā ({best}, 100 spēles katrā kartē)</h2>
<figure><img src="{ctx['fig5']}"></figure>
<p>Tumšāka šūna — vairāk nāvju (riņķošanas gadījumā — galvas vieta badā). Cipars sienas šūnā — cik reizes čūska
tajā ietriecās. Kartē karte_1 nāves ir izkliedētas pa laukumu (čūska sapinas pati sevī), kartēs ar sienām tās
sablīvējas tieši pie iekšējām sienām.</p>
</body></html>
"""


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # vecāka konsole var nemācēt γ, ā, ē
    REPORT.mkdir(exist_ok=True)
    random.seed(SEED)
    started = time.time()
    runs, valid, states = {}, {}, {}
    for code, title, cfg in EXPERIMENTS:
        t = time.time()
        agent, curve, snaps = run_experiment(cfg)
        valid[code] = means(scores(agent, VALID_SEEDS))
        states[code] = len(agent.q)
        runs[code] = {"agent": agent, "curve": curve, "snaps": snaps}
        print(f"{code} {title:<45} " + "  ".join(f"{v:5.1f}" for v in valid[code].values())
              + f"   {time.time() - t:5.1f} s")
    # labāko izvēlas pēc 3 treniņa karšu validācijas; savu karti glabā pārnesei
    valid_avg = {c: mean(v[m] for m in TRAIN_MAPS) for c, v in valid.items()}
    best = max(valid_avg, key=valid_avg.get)
    best_agent = runs[best]["agent"]
    best_agent.save()

    detail = {"Nejaušais": scores(RandomAgent(), TOURNAMENT_SEEDS),
              "Bāze (E1)": scores(runs["E1"]["agent"], TOURNAMENT_SEEDS),
              f"Labākais ({best})": scores(best_agent, TOURNAMENT_SEEDS)}
    final = {name: means(res) for name, res in detail.items()}

    wall_maps = ("karte_2", "karte_3")
    loop = {name: 100 * sum(x[1] == "riņķošana" for m in wall_maps for x in res[m])
            / sum(len(res[m]) for m in wall_maps) for name, res in detail.items()}
    ctx = {"best": best, "loop": loop, "valid": valid, "valid_avg": valid_avg, "states": states, "final": final,
           "tail": {c: mean(r["curve"][-300:]) for c, r in runs.items()},
           "fig1": fig_curves(runs), "fig3": fig_compare(final), "fig4": fig_deaths(detail),
           "fig5": fig_heat(best_agent),
           "gifs": [(n, gif(s, f"fig2_pec_{n}.gif"), s["apples"])
                    for n, s in runs[best]["snaps"].items()]}
    (REPORT / "report.html").write_text(html_report(ctx), encoding="utf-8")
    results = {"games": GAMES, "best": best, "validation": valid, "validation_avg": valid_avg,
               "tournament_seeds": final, "states": states}
    (HERE / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    print(f"\nLabākais: {best}. Turnīra sēklas:")
    for name, vals in final.items():
        print(f"  {name:<16} " + "  ".join(f"{m} {v:5.1f}" for m, v in vals.items()))
    print(f"Gatavs {time.time() - started:.0f} s: q_table.json, results.json, report/report.html")


if __name__ == "__main__":
    main()
