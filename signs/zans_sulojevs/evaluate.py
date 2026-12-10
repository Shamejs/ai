"""Final test of the best model and the visual report.

    python signs/zans_sulojevs/evaluate.py

Run train.py first. This program loads best_model.pt, measures accuracy and macro F1
on the test set, and builds report/report.html with all figures.
"""
import html
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import torch  # noqa: E402
from matplotlib.colors import PowerNorm  # noqa: E402
from sklearn.metrics import confusion_matrix, f1_score  # noqa: E402

from charts import BLUES, SERIES, T, lv, overfit_epoch, plot_curves, plt  # noqa: E402
from zans_signs import (CLASS_NAMES, HISTORY_PATH, NUM_CLASSES, REPORT_DIR, SEED,  # noqa: E402
                        WEIGHTS_PATH, build_model, get_device, get_gtsrb_data, load_image,
                        load_images, predict_logits, split_train_val, to_tensor)

RESULTS_PATH = REPORT_DIR / "results.json"

# Groups of signs with the same shape and colors ("twin signs").
GROUPS = [
    ("ātruma ierobežojumi: apaļa zīme ar sarkanu malu, atšķiras tikai cipari", {0, 1, 2, 3, 4, 5, 7, 8}),
    ("aizlieguma zīmes: apaļa zīme ar sarkanu malu", {9, 10, 15, 16, 17}),
    ("brīdinājuma zīmes: sarkans trijstūris, atšķiras tikai mazais simbols vidū",
     {11, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31}),
    ("priekšraksta zīmes: zils aplis ar baltu bultu", {33, 34, 35, 36, 37, 38, 39, 40}),
    ("ierobežojumu beigu zīmes: pelēka zīme ar slīpu svītru", {6, 32, 41, 42}),
]


def log(text):
    print(text, flush=True)


def pct(value, digits=2):
    return lv(value * 100, digits) + " %"


def short(name, limit=20):
    return name if len(name) <= limit else name[:limit - 1] + "…"


def same_group(a, b):
    for text, members in GROUPS:
        if a in members and b in members:
            return text
    return ""


def gray(images):
    """Brightness of each pixel, for arrays (N, H, W, 3)."""
    return images.astype(np.float32) @ np.array([0.299, 0.587, 0.114], dtype=np.float32)


def sharpness(images):
    """Variance of the Laplace filter. A small value means a blurred image."""
    g = gray(images)
    lap = (-4 * g[:, 1:-1, 1:-1] + g[:, :-2, 1:-1] + g[:, 2:, 1:-1] + g[:, 1:-1, :-2]
           + g[:, 1:-1, 2:])
    return lap.var(axis=(1, 2))


def frame(ax, color):
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color(color)
        spine.set_linewidth(3)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)


def save(fig, name):
    fig.savefig(REPORT_DIR / name, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- figures

def figure_samples(train_df, rng):
    """Three random training images of each class."""
    fig, axes = plt.subplots(5, 9, figsize=(12.5, 4.6))
    for class_id, ax in enumerate(axes.flat):
        ax.axis("off")
        if class_id >= NUM_CLASSES:
            continue
        rows = train_df[train_df["ClassId"] == class_id]
        picks = rows.iloc[rng.choice(len(rows), 3, replace=False)]
        tile = np.concatenate([load_image(row, 40) for row in picks.to_dict("records")], axis=1)
        ax.imshow(tile)
        ax.set_title(f"{class_id} {short(CLASS_NAMES[class_id], 17)}", fontsize=7, loc="left",
                     fontweight="normal", color=T["text-2"], pad=2)
    fig.tight_layout(h_pad=0.4, w_pad=0.3)
    save(fig, "fig1_klasu_piemeri.png")


def figure_class_sizes(train_all):
    counts = train_all["ClassId"].value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(11, 3.2))
    ax.bar(counts.index, counts.values, color=SERIES[0], width=0.72)
    for class_id in (counts.idxmin(), counts.idxmax()):
        ax.text(class_id, counts[class_id] + 30, str(counts[class_id]), ha="center", fontsize=8,
                color=T["text"])
    ax.set_xticks(range(NUM_CLASSES))
    ax.tick_params(axis="x", labelsize=7)
    ax.set_xlabel("klases numurs (ClassId)")
    ax.set_ylabel("treniņa attēli")
    ax.grid(axis="x", visible=False)
    ax.set_xlim(-0.8, NUM_CLASSES - 0.2)
    save(fig, "fig2_klasu_lielums.png")
    return counts


def figure_experiments(experiments):
    labels = [f"{e['id']} {e['title']}" for e in experiments]
    values = [e["val_acc"] * 100 for e in experiments]
    colors = [SERIES[0] if e["kept"] else T["faint"] for e in experiments]
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    ax.barh(range(len(values)), values, color=colors, height=0.62)
    for row, (value, e) in enumerate(zip(values, experiments)):
        ax.text(value + 1, row, f"{lv(value)} %  ({'paturēts' if e['kept'] else 'atmests'})",
                va="center", fontsize=8, color=T["text-2"])
    ax.set_yticks(range(len(labels)), labels)
    ax.invert_yaxis()
    ax.set_xlim(0, 122)
    ax.set_xticks(range(0, 101, 20))
    ax.set_xlabel("validācijas accuracy, % (labākā epoha)")
    ax.grid(axis="y", visible=False)
    save(fig, "fig4_eksperimenti.png")


def pick_grid(test_df, images, rng, wrong):
    """Select 16 test signs: dark, blurred, slanted, random, and 2 errors of the model."""
    bright = gray(images).mean(axis=(1, 2))
    # Blur: few edges for the contrast of the image. Dark images are in their own group.
    sharp = sharpness(images) / (gray(images).var(axis=(1, 2)) + 1.0) + (bright < 60) * 1e6
    width = (test_df["Roi.X2"] - test_df["Roi.X1"] + 1).values
    height = (test_df["Roi.Y2"] - test_df["Roi.Y1"] + 1).values
    slant = np.abs(np.log(width / height))
    picks, used = [], set()
    for label, score in (("tumša", bright), ("izplūdusi", sharp), ("slīpa", -slant)):
        pool = [int(i) for i in np.argsort(score)[:150] if int(i) not in used]
        for index in rng.choice(pool, 4, replace=False):
            picks.append((int(index), label))
            used.add(int(index))
    rest = [i for i in range(len(test_df)) if i not in used]
    picks += [(int(i), "nejauša") for i in rng.choice(rest, 2, replace=False)]
    errors = [int(i) for i in wrong if int(i) not in used]
    picks += [(int(i), "kļūda") for i in rng.choice(errors, min(2, len(errors)), replace=False)]
    return picks


def figure_grid(test_df, probs, labels, picks):
    """4 x 4 test signs with the guess of the model and its confidence."""
    fig, axes = plt.subplots(4, 4, figsize=(10.5, 11))
    rows = test_df.to_dict("records")
    right = 0
    for ax, (index, kind) in zip(axes.flat, picks):
        ax.imshow(load_image(rows[index], 96))
        top = np.argsort(-probs[index])[:2]
        ok = top[0] == labels[index]
        right += int(ok)
        frame(ax, T["ok"] if ok else T["danger"])
        ax.set_title(f"{kind} · īstā: {short(CLASS_NAMES[labels[index]], 24)}", fontsize=8,
                     loc="left", fontweight="normal", color=T["text-2"])
        lines = [f"{short(CLASS_NAMES[c], 30)}: {probs[index][c] * 100:.0f} %" for c in top]
        ax.set_xlabel(chr(10).join(lines), fontsize=8, color=T["text"])
    fig.tight_layout(h_pad=1.2)
    save(fig, "fig5_minejumu_rezgis.png")
    return right


def figure_confusion(labels, predicted):
    matrix = confusion_matrix(labels, predicted, labels=list(range(NUM_CLASSES)))
    fig, ax = plt.subplots(figsize=(9.2, 8.2))
    image = ax.imshow(matrix, cmap=BLUES, norm=PowerNorm(0.35, vmin=0, vmax=matrix.max()))
    ax.set_xticks(range(NUM_CLASSES))
    ax.set_yticks(range(NUM_CLASSES))
    ax.tick_params(labelsize=6.5)
    ax.set_xlabel("prognozētā klase")
    ax.set_ylabel("īstā klase")
    ax.grid(False)
    bar = fig.colorbar(image, ax=ax, fraction=0.035, pad=0.02)
    bar.set_label("attēlu skaits (krāsu skala ir saspiesta, lai redzētu retas kļūdas)")
    bar.outline.set_visible(False)
    save(fig, "fig6_kludu_matrica.png")
    off = matrix.copy()
    np.fill_diagonal(off, 0)
    pairs = [(int(off[t, p]), int(t), int(p)) for t, p in zip(*np.nonzero(off))]
    return matrix, sorted(pairs, reverse=True)[:6]


def describe_filter(weight):
    """Describe one 3x3 filter of the first layer from its weights."""
    color = weight.sum(dim=(1, 2))
    spatial = weight.sum(dim=0)
    total, mass = spatial.sum().item(), spatial.abs().sum().item()
    names = ["sarkano", "zaļo", "zilo"]
    if abs(total) > 0.5 * mass:
        top, low = int(color.argmax()), int(color.argmin())
        if color[top] > 0 > color[low]:
            return f"krāsa: stiprina {names[top]} kanālu un nomāc {names[low]}"
        return "gaiši laukumi" if total > 0 else "tumši laukumi"
    gx = (spatial[:, 2].sum() - spatial[:, 0].sum()).item()
    gy = (spatial[2, :].sum() - spatial[0, :].sum()).item()
    if abs(gx) > 1.5 * abs(gy):
        return f"vertikālas malas (gaišāks {'pa labi' if gx > 0 else 'pa kreisi'})"
    if abs(gy) > 1.5 * abs(gx):
        return f"horizontālas malas (gaišāks {'apakšā' if gy > 0 else 'augšā'})"
    return "slīpas malas"


def figure_feature_maps(model, test_df, mean, std, config, device):
    """One sign and 8 feature maps of the first Conv2D layer."""
    stop = test_df[test_df["ClassId"] == 14].sort_values("Width", ascending=False).iloc[0]
    size, roi = config.get("size", 32), bool(config.get("roi"))
    array = load_image(stop, size, roi)
    x = (to_tensor(array[None], device) - mean) / std
    with torch.no_grad():
        maps = model.first_layer_maps(x)[0].cpu()
    order = torch.argsort(maps.flatten(1).var(dim=1), descending=True)[:8].tolist()
    weights = model.features[0].weight.detach().cpu()
    fig, axes = plt.subplots(1, 9, figsize=(13, 2.0))
    axes[0].imshow(load_image(stop, 96, roi))
    axes[0].set_title("ieejas zīme", fontsize=8, loc="left")
    notes = []
    for ax, index in zip(axes[1:], order):
        ax.imshow(maps[index], cmap="gray")
        ax.set_title(f"filtrs {index}", fontsize=8, loc="left")
        notes.append((index, describe_filter(weights[index])))
    for ax in axes:
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
    fig.tight_layout(w_pad=0.4)
    save(fig, "fig7_filtru_redze.png")
    return notes


def figure_errors(test_df, images, probs, labels, predicted):
    """The 3 test images where the model was wrong with the largest confidence."""
    wrong = np.flatnonzero(predicted != labels)
    worst = wrong[np.argsort(-probs[wrong, predicted[wrong]])][:3]
    rows = test_df.to_dict("records")
    bright, sharp = gray(images).mean(axis=(1, 2)), sharpness(images)
    sharp_median = float(np.median(sharp))
    fig, axes = plt.subplots(1, 3, figsize=(8.6, 3.4))
    notes = []
    for ax, index in zip(axes, worst):
        t, p = int(labels[index]), int(predicted[index])
        ax.imshow(load_image(rows[index], 128))
        frame(ax, T["danger"])
        ax.set_title(f"īstā: {short(CLASS_NAMES[t], 26)}", fontsize=8, loc="left",
                     fontweight="normal", color=T["text-2"])
        ax.set_xlabel(f"{short(CLASS_NAMES[p], 26)}: {probs[index][p] * 100:.1f} %", fontsize=8,
                      color=T["text"])
        facts = [f"attēls ir {rows[index]['Width']}×{rows[index]['Height']} px"]
        if bright[index] < 45:
            facts.append(f"tumšs (vidējais gaišums {bright[index]:.0f} no 255)")
        elif bright[index] > 200:
            facts.append(f"pārgaismots (vidējais gaišums {bright[index]:.0f} no 255)")
        if sharp[index] < sharp_median / 4:
            facts.append("izplūdis")
        group = same_group(t, p)
        if group:
            facts.append(f"abas zīmes ir vienā grupā ({group})")
        notes.append({"index": int(index), "path": rows[index]["Path"], "true": t, "pred": p,
                      "confidence": float(probs[index][p]), "true_prob": float(probs[index][t]),
                      "facts": facts})
    fig.tight_layout()
    save(fig, "fig8_lielakas_kludas.png")
    return notes


# ---------------------------------------------------------------- HTML

CSS = """
:root{--bg:%(bg)s;--panel:%(panel)s;--line:%(line)s;--text:%(text)s;--text-2:%(text-2)s;
--muted:%(muted)s;--faint:%(faint)s;--accent:%(accent)s}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);
font:400 13px/1.55 "Geist",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1040px;margin:0 auto;padding:28px 16px 60px}
h1{font-size:20px;margin:0 0 4px}h2{font-size:15px;margin:0 0 8px}
p{margin:6px 0;color:var(--text-2)}a{color:var(--accent)}li{color:var(--text-2)}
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
tr.best td{background:rgba(143,128,245,.10)}
.concl{border-left:2px solid var(--accent);padding-left:10px;margin-top:10px}
""" % T


def experiments_table(experiments, final):
    rows = "".join(
        f"<tr class='{'best' if e['kept'] else ''}'><td>{e['id']}</td><td>{html.escape(e['title'])}</td>"
        f"<td>{html.escape(e['note'])}</td><td class='n'>{pct(e['train_acc'])}</td>"
        f"<td class='n'>{pct(e['val_acc'])}</td><td>{'paturēts' if e['kept'] else 'atmests'}</td></tr>"
        for e in experiments)
    rows += (f"<tr class='best'><td>—</td><td>Gala modelis</td><td>paturētās izmaiņas, "
             f"{final['epochs']} epohas, labākā epoha {final['best_epoch']}</td><td class='n'>–</td>"
             f"<td class='n'>{pct(final['val_acc'])}</td><td>saglabāts</td></tr>")
    return ("<div class='scroll'><table><thead><tr><th>Nr.</th><th>Eksperiments</th><th>Kas mainīts</th>"
            "<th>Treniņa acc (pēdējā epoha)</th><th>Validācijas acc</th><th>Lēmums</th></tr></thead>"
            f"<tbody>{rows}</tbody></table></div>")


def build_html(r):
    """Write report.html from the dictionary of results."""
    final, experiments = r["final"], r["experiments"]
    titles = ["Klašu piemēri", "Klašu lielums", "Treniņa līknes", "Eksperimentu salīdzinājums",
              "Zīmju minēšanas režģis", "Kļūdu matrica", "Filtru redze", "Lielākās kļūdas"]
    toc = "".join(f"<li><a href='#att{i}'>{i}. att. {title}</a></li>"
                  for i, title in enumerate(titles, start=1))
    pairs = "".join(f"<li>{CLASS_NAMES[t]} → {CLASS_NAMES[p]}: {n} attēli"
                    f"{' (' + same_group(t, p).split(':')[0] + ')' if same_group(t, p) else ''}</li>"
                    for n, t, p in r["pairs"])
    filters = "".join(f"<li>filtrs {index}: {html.escape(text)}</li>" for index, text in r["filters"])
    errors = "".join(
        f"<li><b>{CLASS_NAMES[e['true']]}</b> nosaukta par <b>{CLASS_NAMES[e['pred']]}</b> ar pārliecību "
        f"{pct(e['confidence'], 1)} (īstajai klasei {pct(e['true_prob'], 1)}). "
        f"{html.escape('; '.join(e['facts']).capitalize())}. <code>{e['path']}</code></li>"
        for e in r["errors"])
    base, last = experiments[0], final["history"][-1]
    mark = r["overfit_epoch"]
    worst_f1 = ", ".join(f"{CLASS_NAMES[c]} ({lv(v, 3)})" for c, v in r["worst_f1"])
    top = r["pairs"][0]
    page = f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ceļa zīmju atpazīšana (GTSRB) — atskaite</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body><main>
<h1>Ceļa zīmju atpazīšana (GTSRB)</h1>
<p class="sub">Žans Sulojevs · atskaiti izveidoja <code>evaluate.py</code> · seed = {SEED} ·
treniņam {r['train_count']}, validācijai {r['val_count']}, testam {r['test_count']} attēli</p>

<div class="stats">
<div><small>Testa accuracy</small><b>{pct(r['test_acc'])}</b></div>
<div><small>Testa macro F1</small><b>{lv(r['test_f1'], 4)}</b></div>
<div><small>Validācijas accuracy</small><b>{pct(final['val_acc'])}</b></div>
<div><small>Bāzes modelis (validācija)</small><b>{pct(base['val_acc'])}</b></div>
<div><small>Parametri</small><b>{r['parameters']}</b></div>
</div>

<nav><b>Saturs</b><ol>{toc}<li><a href="#tabula">Eksperimentu tabula</a></li></ol></nav>

<section><h2>Kopsavilkums</h2>
<p>Paša būvēts CNN testa kopā sasniedz accuracy {pct(r['test_acc'])} un macro F1 {lv(r['test_f1'], 4)}
(mērķis: vismaz 95 %). Modeli, epohu un visas izmaiņas izvēlējos pēc validācijas kopas (skat. 3. un 4. att.),
testa kopu lietoju vienu reizi beigās. Biežākās kļūdas ir starp līdzīgām zīmēm (skat. 6. un 8. att.).</p></section>

<section id="att1"><h2>1. att. Klašu piemēri</h2>
<img src="fig1_klasu_piemeri.png" alt="Trīs nejauši treniņa attēli no katras no 43 klasēm">
<p class="concl">Katrai klasei ir 3 nejauši treniņa attēli. Attēlu gaišums, asums un izmērs ļoti atšķiras,
un daudzas klases atšķiras tikai ar ciparu vai mazu simbolu zīmes vidū.</p></section>

<section id="att2"><h2>2. att. Klašu lielums</h2>
<img src="fig2_klasu_lielums.png" alt="Treniņa attēlu skaits katrā klasē">
<p class="concl">Klases nav līdzsvarotas: mazākajā ir {r['class_min']} attēli, lielākajā — {r['class_max']}.
Tāpēc blakus accuracy rēķinu macro F1, kur katrai klasei ir vienāds svars.</p></section>

<section id="att3"><h2>3. att. Treniņa līknes</h2>
<img src="fig3_trenina_liknes.png" alt="Treniņa un validācijas loss un accuracy pa epohām">
<p class="concl">Pārmācīšanās sākas ap {mark}. epohu (pārtrauktā līnija). No tās validācijas loss vairs būtiski nekrīt
({lv(final['history'][mark - 1]['val_loss'], 3)} toreiz, {lv(last['val_loss'], 3)} pēdējā epohā), bet treniņa loss turpina krist
no {lv(final['history'][mark - 1]['train_loss'], 4)} līdz {lv(last['train_loss'], 4)}: modelis iegaumē treniņa attēlus.
Saglabāti ir {final['best_epoch']}. epohas svari, jo tajā validācijas accuracy ir augstākā ({pct(final['val_acc'])}).</p></section>

<section id="att4"><h2>4. att. Eksperimentu salīdzinājums</h2>
<img src="fig4_eksperimenti.png" alt="Validācijas accuracy katram eksperimentam">
<p class="concl">Katrs solis pieliek vienu izmaiņu labākajam līdzšinējam modelim, {r['experiment_epochs']} epohas katram.
Izmaiņa paliek tikai tad, ja validācijas accuracy pieaug. Bāzes modelis dod {pct(base['val_acc'])},
labākais solis — {pct(max(e['val_acc'] for e in experiments))}. Pilna tabula ir atskaites beigās.</p></section>

<section id="att5"><h2>5. att. Zīmju minēšanas režģis</h2>
<img src="fig5_minejumu_rezgis.png" alt="16 testa zīmes ar modeļa minējumu un pārliecību">
<p class="concl">16 testa zīmes: 4 tumšas, 4 izplūdušas, 4 slīpas (zīmes rāmītis nav kvadrāts), 2 nejaušas un
2 ar nolūku izvēlētas modeļa kļūdas. Zaļš rāmītis ir pareizs minējums, sarkans — kļūda. Pareizi ir {r['grid_right']} no 16.
Apakšā ir divas varbūtākās klases ar modeļa pārliecību.</p></section>

<section id="att6"><h2>6. att. Kļūdu matrica</h2>
<img src="fig6_kludu_matrica.png" alt="Kļūdu matrica 43 x 43">
<p class="concl">Gandrīz visi attēli ir uz diagonāles. Biežāk jauktās “dvīņu zīmes”:</p>
<ul>{pairs}</ul>
<p>Visbiežāk modelis “{CLASS_NAMES[top[1]]}” nosauc par “{CLASS_NAMES[top[2]]}” ({top[0]} attēli).
Zemākais F1 ir klasēm: {worst_f1}.</p></section>

<section id="att7"><h2>7. att. Filtru redze</h2>
<img src="fig7_filtru_redze.png" alt="STOP zīme un 8 pirmā Conv2D slāņa feature maps">
<p class="concl">Pa kreisi ir ieejas zīme, pa labi — 8 pirmā Conv2D slāņa izejas (feature maps) pēc BatchNorm un ReLU.
Gaišs pikselis nozīmē, ka filtrs tajā vietā reaģē stipri. Apraksts ir aprēķināts no filtra svariem:</p>
<ul>{filters}</ul></section>

<section id="att8"><h2>8. att. Lielākās kļūdas</h2>
<img src="fig8_lielakas_kludas.png" alt="Trīs testa attēli, kuros modelis kļūdījās ar vislielāko pārliecību">
<p class="concl">Trīs testa attēli, kuros modelis kļūdījās ar vislielāko pārliecību:</p>
<ul>{errors}</ul></section>

<section id="tabula"><h2>Eksperimentu tabula</h2>
{experiments_table(experiments, final)}
<p>Validācijas kopa ir atdalīta pa sērijām (<code>split_train_val</code>, seed {SEED}).
Eksperimentu skaitļi ir labākās epohas validācijas accuracy. Testa kopa eksperimentos nav lietota.</p></section>
</main></body></html>
"""
    (REPORT_DIR / "report.html").write_text(page, encoding="utf-8")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if not WEIGHTS_PATH.exists():
        raise SystemExit("Nav faila best_model.pt. Vispirms palaid train.py.")
    device = get_device()
    rng = np.random.default_rng(SEED)
    checkpoint = torch.load(WEIGHTS_PATH, map_location=device)
    config = checkpoint["config"]
    model = build_model(config).to(device)
    model.load_state_dict(checkpoint["state"])
    model.eval()
    mean, std = checkpoint["mean"].to(device), checkpoint["std"].to(device)
    history = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))

    train_all, test_df = get_gtsrb_data()
    train_df, val_df = split_train_val(train_all)
    size, roi = config.get("size", 32), bool(config.get("roi"))
    log("Sagatavo testa attēlus ...")
    x_test = to_tensor(load_images(test_df, size, roi, "test"), device)
    full_test = load_images(test_df, 32, False, "test")     # For brightness and sharpness.
    labels = test_df["ClassId"].values
    probs = torch.softmax(predict_logits(model, x_test, mean, std), dim=1).numpy()
    predicted = probs.argmax(axis=1)
    test_acc = float((predicted == labels).mean())
    test_f1 = float(f1_score(labels, predicted, average="macro"))
    per_class = f1_score(labels, predicted, average=None, labels=list(range(NUM_CLASSES)))
    log(f"Testa kopa: accuracy {test_acc * 100:.2f} %, macro F1 {test_f1:.4f}")

    log("Zīmē grafikus ...")
    figure_samples(train_df, rng)
    counts = figure_class_sizes(train_all)
    plot_curves(history["final"]["history"], REPORT_DIR / "fig3_trenina_liknes.png")
    figure_experiments(history["experiments"])
    wrong = np.flatnonzero(predicted != labels)
    grid_right = figure_grid(test_df, probs, labels, pick_grid(test_df, full_test, rng, wrong))
    _, pairs = figure_confusion(labels, predicted)
    filters = figure_feature_maps(model, test_df, mean, std, config, device)
    errors = figure_errors(test_df, full_test, probs, labels, predicted)

    results = {
        "test_acc": test_acc, "test_f1": test_f1, "train_count": len(train_df),
        "val_count": len(val_df), "test_count": len(test_df),
        "class_min": int(counts.min()), "class_max": int(counts.max()),
        "parameters": sum(p.numel() for p in model.parameters()),
        "experiment_epochs": history["experiment_epochs"], "experiments": history["experiments"],
        "final": history["final"], "overfit_epoch": overfit_epoch(history["final"]["history"]),
        "grid_right": grid_right, "pairs": pairs, "filters": filters, "errors": errors,
        "worst_f1": [(int(c), float(per_class[c])) for c in np.argsort(per_class)[:3]],
    }
    build_html(results)
    slim = {k: v for k, v in results.items() if k not in ("experiments", "final")}
    RESULTS_PATH.write_text(json.dumps(slim, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"Atskaite: {REPORT_DIR / 'report.html'}")


if __name__ == "__main__":
    main()
