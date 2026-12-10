"""Build the graphic report: report/report.html and its images.

imdb_sentiment.py calls build() after the training. To build the report again
from the saved model, run:

    python imdb/zans_sulojevs/report.py
"""
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from sklearn.metrics import (average_precision_score, confusion_matrix,  # noqa: E402
                             precision_recall_curve, roc_auc_score, roc_curve)

REPORT_DIR = HERE / "report"

# Design tokens (dark theme) for the page and for the charts.
T = {"bg": "#111214", "panel": "#16171a", "line": "#26272c", "line-strong": "#33343a",
     "text": "#e6e6e9", "text-2": "#b4b5bc", "muted": "#84868f", "faint": "#5d5f68",
     "accent": "#8f80f5", "ok": "#5fc48a", "danger": "#ec6a6a",
     "series-1": "#338ced", "series-2": "#e76624"}
BLUES = LinearSegmentedColormap.from_list("blues", ["#16171a", "#0e3d7e", "#338ced", "#cce3fd"])
TOKEN = re.compile(r"\b\w\w+\b")   # The same word pattern that TfidfVectorizer uses.

# Manual analysis of the 3 most confident errors. The key is the index in the test set.
ERROR_NOTES = {
    6245: "Teksts filmu un aktierus slavē (“almost as good”, “wonderful”, “worth a rental”) un iesaka citas "
          "labas filmas. Zemais vērtējums, ko autors ielika IMDB, tekstā nav redzams, tāpēc modelis "
          "pēc vārdiem to nevar uzminēt.",
    12061: "Datu kopā šī atsauksme ir marķēta kā negatīva, bet tekstā ir “pure genius”, “brilliant” un "
           "vērtējums 9,5/10. Visticamāk, kļūdains ir marķējums, nevis modeļa prognoze.",
    20621: "Atsauksme ir marķēta kā pozitīva, bet gandrīz viss teksts kritizē sižetu: “worst part”, "
           "“contrived and pointless”, “unconvincing”, “whimper”. Uzslava ir viens īss teikums. "
           "Modelis saskaita vārdu svarus un nezina, ka autoram filma kopumā patika.",
}
ERRORS_KNOWN = ("Divās no trim lielākajām kļūdām teksts ir pozitīvs, bet marķējums datu kopā ir negatīvs: vienā "
                "visticamāk kļūdains ir pats marķējums, otrā zemais vērtējums tekstā nav redzams. Trešā atsauksme "
                "ir pozitīva, bet lielākā daļa tās teksta ir kritika. Modelis redz tikai vārdus un vārdu pārus, "
                "nevis autora kopējo vērtējumu.")
ERRORS_GENERIC = ("Lielākajās kļūdās tekstā ir daudz vārdu, kas parasti nozīmē pretējo vērtējumu. Modelis redz "
                  "tikai vārdus un vārdu pārus, nevis teikuma jēgu.")

plt.rcParams.update({
    "figure.facecolor": T["panel"], "axes.facecolor": T["panel"], "savefig.facecolor": T["panel"],
    "text.color": T["text"], "axes.labelcolor": T["muted"], "axes.edgecolor": T["line-strong"],
    "xtick.color": T["muted"], "ytick.color": T["muted"], "grid.color": T["line"],
    "axes.grid": True, "axes.axisbelow": True, "axes.spines.top": False,
    "axes.spines.right": False, "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 9,
    "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlecolor": T["text"],
    "legend.frameon": False, "legend.labelcolor": T["text-2"], "figure.dpi": 130,
})


def lv(value, digits=2):
    """Format a number with a decimal comma."""
    return f"{value:.{digits}f}".replace(".", ",")


def pct(value, digits=2):
    return lv(value * 100, digits) + " %"


def save(fig, name):
    fig.savefig(REPORT_DIR / name, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- figures

def figure_features(model, count=15):
    """Horizontal bars: the words with the largest positive and negative weights."""
    names = model[0].get_feature_names_out()
    weights = model[-1].coef_[0]
    order = np.argsort(weights)
    negative, positive = order[:count], order[-count:][::-1]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.6))
    for ax, indices, color, title in ((axes[0], negative, T["danger"], "Negatīvie (sarkans)"),
                                      (axes[1], positive, T["ok"], "Pozitīvie (zaļš)")):
        values = np.abs(weights[indices])
        ax.barh(range(count), values, color=color, height=0.68)
        ax.set_yticks(range(count), [names[i] for i in indices])
        ax.invert_yaxis()
        ax.grid(axis="y", visible=False)
        ax.set_title(title, loc="left")
        ax.set_xlabel("svara absolūtā vērtība")
        left = ax is axes[0]          # The left panel has a mirrored x axis.
        for row, value in enumerate(values):
            ax.text(value, row, lv(value, 1) + " " if left else " " + lv(value, 1), va="center",
                    ha="right" if left else "left", fontsize=8, color=T["text-2"])
        ax.set_xlim(0, max(abs(weights[negative]).max(), weights[positive].max()) * 1.15)
        ax.set_xticks(range(0, int(ax.get_xlim()[1]) + 1, 5))
    axes[0].invert_xaxis()
    axes[0].yaxis.tick_right()
    fig.tight_layout()
    save(fig, "fig1_vardu_svari.png")
    return ([(names[i], float(weights[i])) for i in positive],
            [(names[i], float(weights[i])) for i in negative])


def figure_confusion(labels, predicted):
    matrix = confusion_matrix(labels, predicted)
    fig, ax = plt.subplots(figsize=(4.6, 3.9))
    ax.imshow(matrix, cmap=BLUES, vmin=0, vmax=matrix.max())
    names = [["TN — pareizi negatīva", "FP — kļūdaini pozitīva"],
             ["FN — kļūdaini negatīva", "TP — pareizi pozitīva"]]
    for r in range(2):
        for c in range(2):
            dark = matrix[r, c] > matrix.max() * 0.75
            ax.text(c, r, f"{matrix[r, c]}\n{names[r][c]}", ha="center", va="center",
                    fontsize=9, color="#0f0d1f" if dark else T["text"])
    ax.set_xticks([0, 1], ["prognoze: negatīva", "prognoze: pozitīva"])
    ax.set_yticks([0, 1], ["īstā: negatīva", "īstā: pozitīva"])
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    save(fig, "fig2_kludu_matrica.png")
    return matrix


def figure_experiments(results):
    """Bars: test accuracy of each experiment, and the gain against the baseline."""
    records = results["experiments"]
    base = next(r for r in records if r["id"] == "E1")
    labels = [f"{r['id']} {r['title']}" for r in records] + ["Gala modelis (25 000)"]
    accuracy = [r["test_acc"] for r in records] + [results["final"]["test_acc"]]
    f1 = [r["test_f1"] for r in records] + [results["final"]["test_f1"]]
    rows = range(len(labels))
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), sharey=True,
                             gridspec_kw={"width_ratios": [1.25, 1]})
    axes[0].barh([y - 0.19 for y in rows], accuracy, height=0.34, color=T["series-1"],
                 label="Accuracy")
    axes[0].barh([y + 0.19 for y in rows], f1, height=0.34, color=T["series-2"], label="F1")
    for y, (a, f) in enumerate(zip(accuracy, f1)):
        axes[0].text(a + 0.005, y - 0.19, lv(a * 100), va="center", fontsize=8,
                     color=T["text-2"])
        axes[0].text(f + 0.005, y + 0.19, lv(f * 100), va="center", fontsize=8,
                     color=T["text-2"])
    axes[0].set_yticks(list(rows), labels)
    axes[0].invert_yaxis()
    axes[0].set_xlim(0, 1.08)
    axes[0].set_xlabel("testa kopā (daļa no 1)")
    axes[0].set_title("Accuracy un F1", loc="left")
    axes[0].legend(loc="lower left", ncols=2, bbox_to_anchor=(0, 1.06))
    axes[0].grid(axis="y", visible=False)
    gains = [(a - base["test_acc"]) * 100 for a in accuracy]
    colors = [T["ok"] if g >= 0 else T["danger"] for g in gains]
    axes[1].barh(list(rows), gains, height=0.6, color=colors)
    for y, g in enumerate(gains):
        axes[1].text(g + (0.06 if g >= 0 else -0.06), y, f"{g:+.2f}".replace(".", ","),
                     va="center", ha="left" if g >= 0 else "right", fontsize=8,
                     color=T["text-2"])
    axes[1].axvline(0, color=T["line-strong"], lw=1)
    axes[1].set_xlabel("accuracy starpība pret E1, procentpunkti")
    axes[1].set_title("Pieaugums pret bāzes modeli", loc="left")
    axes[1].grid(axis="y", visible=False)
    low, high = min(gains), max(gains)
    axes[1].set_xlim(low - 0.9, high + 0.9)
    fig.tight_layout()
    save(fig, "fig3_eksperimenti.png")


def figure_confidence(proba, correct):
    """Histogram of the predicted probability, separate for correct and wrong answers."""
    bins = np.linspace(0, 1, 21)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.3))
    axes[0].hist(proba[correct], bins=bins, color=T["series-1"], rwidth=0.9)
    axes[0].set_title(f"Pareizās prognozes ({int(correct.sum())})", loc="left")
    axes[1].hist(proba[~correct], bins=bins, color=T["series-2"], rwidth=0.9)
    axes[1].set_title(f"Kļūdainās prognozes ({int((~correct).sum())})", loc="left")
    for ax in axes:
        ax.set_xlabel("prognozētā varbūtība, ka atsauksme ir pozitīva")
        ax.set_ylabel("atsauksmes")
        ax.grid(axis="x", visible=False)
    fig.tight_layout()
    save(fig, "fig4_parlieciba.png")


def figure_curves(labels, proba):
    fpr, tpr, _ = roc_curve(labels, proba)
    precision, recall, _ = precision_recall_curve(labels, proba)
    auc, ap = roc_auc_score(labels, proba), average_precision_score(labels, proba)
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.9))
    axes[0].plot(fpr, tpr, color=T["series-1"], lw=2)
    axes[0].plot([0, 1], [0, 1], color=T["faint"], lw=1, ls="--")
    axes[0].set_title(f"ROC līkne (AUC = {lv(auc, 3)})", loc="left")
    axes[0].set_xlabel("kļūdaini pozitīvo daļa (FPR)")
    axes[0].set_ylabel("atrasto pozitīvo daļa (TPR)")
    axes[1].plot(recall, precision, color=T["series-1"], lw=2)
    axes[1].set_title(f"Precision-Recall līkne (AP = {lv(ap, 3)})", loc="left")
    axes[1].set_xlabel("recall")
    axes[1].set_ylabel("precision")
    axes[1].set_ylim(0.45, 1.02)
    fig.tight_layout()
    save(fig, "fig5_roc_pr.png")
    return auc, ap


def figure_length(clean_texts, labels, correct):
    """Accuracy and share of negative reviews for groups of review length."""
    lengths = np.array([len(text.split()) for text in clean_texts])
    edges = [0, 100, 150, 200, 300, 500, 100000]
    names = ["< 100", "100–149", "150–199", "200–299", "300–499", "≥ 500"]
    rows = []
    for low, high, name in zip(edges[:-1], edges[1:], names):
        mask = (lengths >= low) & (lengths < high)
        rows.append({"name": name, "count": int(mask.sum()),
                     "accuracy": float(correct[mask].mean()),
                     "negative": float((labels[mask] == 0).mean())})
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4))
    xs = range(len(rows))
    axes[0].plot(xs, [r["accuracy"] * 100 for r in rows], "o-", color=T["series-1"], lw=2, ms=6)
    for x, r in zip(xs, rows):
        axes[0].annotate(lv(r["accuracy"] * 100, 1), (x, r["accuracy"] * 100), xytext=(0, 8),
                         textcoords="offset points", ha="center", fontsize=8, color=T["text-2"])
    axes[0].margins(y=0.25)
    axes[0].set_title("Accuracy pēc atsauksmes garuma", loc="left")
    axes[0].set_ylabel("accuracy, %")
    axes[1].bar(xs, [r["negative"] * 100 for r in rows], color=T["series-1"], width=0.62)
    for x, r in zip(xs, rows):
        axes[1].text(x, r["negative"] * 100 + 1, lv(r["negative"] * 100, 1), ha="center",
                     fontsize=8, color=T["text-2"])
    axes[1].axhline(50, color=T["faint"], lw=1, ls="--")
    axes[1].set_title("Negatīvo atsauksmju daļa", loc="left")
    axes[1].set_ylabel("negatīvās, %")
    axes[1].set_ylim(0, 70)
    axes[1].grid(axis="x", visible=False)
    for ax in axes:
        ax.set_xticks(list(xs), [f"{r['name']}\n(n={r['count']})" for r in rows])
        ax.set_xlabel("vārdu skaits atsauksmē")
    fig.tight_layout()
    save(fig, "fig6_garums.png")
    return rows


# ---------------------------------------------------------------- word x-ray

def word_contributions(model, clean_text):
    """Give (start, end, contribution) for each word of the text.

    The contribution of a feature is its TF-IDF value times its weight.
    A word pair gives one half of its contribution to each of its two words.
    """
    vectorizer, classifier = model[0], model[-1]
    row = vectorizer.transform([clean_text])
    weights = classifier.coef_[0]
    value = {index: row[0, index] * weights[index] for index in row.indices}
    vocabulary = vectorizer.vocabulary_
    matches = list(TOKEN.finditer(clean_text))
    words = [m.group() for m in matches]
    stop = vectorizer.get_stop_words() or frozenset()
    words_kept = [(i, w) for i, w in enumerate(words) if w not in stop]
    counts = {}
    for _, word in words_kept:
        counts[word] = counts.get(word, 0) + 1
    pairs = [(a, b) for a, b in zip(words_kept, words_kept[1:])]
    pair_counts = {}
    for (_, a), (_, b) in pairs:
        pair_counts[a + " " + b] = pair_counts.get(a + " " + b, 0) + 1
    out = [0.0] * len(words)
    for index, word in words_kept:
        feature = vocabulary.get(word)
        if feature in value:
            out[index] += value[feature] / counts[word]
    if vectorizer.ngram_range[1] >= 2:
        for (i, a), (j, b) in pairs:
            feature = vocabulary.get(a + " " + b)
            if feature in value:
                share = value[feature] / pair_counts[a + " " + b] / 2
                out[i] += share
                out[j] += share
    return [(m.start(), m.end(), c) for m, c in zip(matches, out)]


def highlight(model, clean_text, limit=1500):
    """Return HTML where each word has a green or red background by its contribution."""
    spans = word_contributions(model, clean_text)
    peak = max((abs(c) for _, _, c in spans), default=1.0) or 1.0
    parts, position = [], 0
    for start, end, contribution in spans:
        if start >= limit:
            break
        parts.append(html.escape(clean_text[position:start]))
        alpha = min(1.0, abs(contribution) / peak) * 0.9
        word = html.escape(clean_text[start:end])
        if alpha < 0.06:
            parts.append(word)
        else:
            rgb = "95,196,138" if contribution > 0 else "236,106,106"
            parts.append(f"<span style='background:rgba({rgb},{alpha:.2f})' "
                         f"title='{contribution:+.3f}'>{word}</span>")
        position = end
    tail = clean_text[position:limit]
    parts.append(html.escape(tail) + (" …" if len(clean_text) > limit else ""))
    return "".join(parts)


# ---------------------------------------------------------------- HTML

CSS = """
:root{--bg:%(bg)s;--panel:%(panel)s;--line:%(line)s;--text:%(text)s;--text-2:%(text-2)s;
--muted:%(muted)s;--faint:%(faint)s;--accent:%(accent)s;--ok:%(ok)s;--danger:%(danger)s}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);
font:400 13px/1.55 "Geist",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1040px;margin:0 auto;padding:28px 16px 60px}
h1{font-size:20px;margin:0 0 4px}h2{font-size:15px;margin:0 0 8px}h3{font-size:13px;margin:14px 0 4px}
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
tr.best td{background:rgba(143,128,245,.10)}
.review{border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:8px 0;color:var(--text-2);
line-height:1.9}
.review span{border-radius:3px;padding:1px 2px;color:var(--text)}
.tag{display:inline-block;font-size:11px;border:1px solid var(--line);border-radius:6px;padding:1px 7px;
margin-right:6px;color:var(--text-2)}
.concl{border-left:2px solid var(--accent);padding-left:10px;margin-top:10px}
""" % T


def experiments_table(results):
    rows = []
    for r in results["experiments"]:
        rows.append(f"<tr class='{'best' if r['id'] == results['best_id'] else ''}'>"
                    f"<td>{r['id']}</td><td>{html.escape(r['title'])}</td>"
                    f"<td>{html.escape(r['note'])}</td><td class='n'>{r['features']}</td>"
                    f"<td class='n'>{pct(r['val_acc'])}</td><td class='n'>{pct(r['test_acc'])}</td>"
                    f"<td class='n'>{pct(r['test_f1'])}</td></tr>")
    final = results["final"]
    rows.append(f"<tr class='best'><td>—</td><td>Gala modelis</td><td>{results['best_id']} "
                f"iestatījumi, treniņš ar visām 25 000 atsauksmēm</td>"
                f"<td class='n'>{final['features']}</td><td class='n'>–</td>"
                f"<td class='n'>{pct(final['test_acc'])}</td>"
                f"<td class='n'>{pct(final['test_f1'])}</td></tr>")
    return ("<div class='scroll'><table><thead><tr><th>Nr.</th><th>Eksperiments</th>"
            "<th>Iestatījumi</th><th>Pazīmes</th><th>Validācija acc</th><th>Tests acc</th>"
            f"<th>Tests F1</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>")


def review_block(model, raw_index, clean_text, label, probability, note=""):
    truth = "pozitīva" if label == 1 else "negatīva"
    guess = "pozitīva" if probability >= 0.5 else "negatīva"
    confidence = max(probability, 1 - probability)
    text = (f"<p><span class='tag'>testa ieraksts {raw_index}</span>"
            f"<span class='tag'>īstā: {truth}</span>"
            f"<span class='tag'>prognoze: {guess}, pārliecība {pct(confidence, 1)}</span></p>"
            f"<div class='review'>{highlight(model, clean_text)}</div>")
    if note:
        text += f"<p><b>Kāpēc kļūda:</b> {html.escape(note)}</p>"
    return text


def build(model, test_texts, clean_test, labels, results):
    """Make all images and the HTML file from the final model."""
    REPORT_DIR.mkdir(exist_ok=True)
    proba = model.predict_proba(clean_test)[:, 1]
    predicted = (proba >= 0.5).astype(int)
    correct = predicted == labels

    positive, negative = figure_features(model)
    matrix = figure_confusion(labels, predicted)
    figure_experiments(results)
    figure_confidence(proba, correct)
    auc, ap = figure_curves(labels, proba)
    length_rows = figure_length(clean_test, labels, correct)

    error_size = np.abs(proba - labels)
    worst = [int(i) for i in np.argsort(-error_size)[:3]]
    sure_wrong = int(((error_size > 0.9) & ~correct).sum())
    unsure_wrong = int(((error_size < 0.6) & ~correct).sum())
    errors_html = "".join(review_block(model, i, clean_test[i], int(labels[i]), float(proba[i]),
                                       ERROR_NOTES.get(i, "")) for i in worst)
    # Two short reviews that the model classified correctly, one for each class.
    lengths = np.array([len(text) for text in clean_test])
    examples = []
    for cls in (1, 0):
        mask = correct & (labels == cls) & (lengths > 250) & (lengths < 600)
        examples.append(int(np.flatnonzero(mask)[0]))
    examples_html = "".join(review_block(model, i, clean_test[i], int(labels[i]), float(proba[i]))
                            for i in examples)

    records = {r["id"]: r for r in results["experiments"]}
    final = results["final"]
    base = records["E1"]
    best = records[results["best_id"]]

    def delta(a, b):
        return f"{(records[a]['test_acc'] - records[b]['test_acc']) * 100:+.2f}".replace(".", ",")

    short, long_ = length_rows[0], length_rows[-1]
    titles = ["Top vārdu svari", "Kļūdu matrica", "Eksperimentu salīdzinājums",
              "Modeļa pārliecības sadalījums", "ROC un Precision-Recall līknes",
              "Atsauksmes garuma ietekme", "Teksta “rentgens” un lielākās kļūdas"]
    toc = "".join(f"<li><a href='#att{i}'>{i}. att. {title}</a></li>"
                  for i, title in enumerate(titles, start=1))
    top_pos = ", ".join(f"“{name}”" for name, _ in positive[:4])
    top_neg = ", ".join(f"“{name}”" for name, _ in negative[:4])
    tn, fp, fn, tp = (int(v) for v in matrix.ravel())
    c_rows = ", ".join(f"C={row['C']:g}: {pct(row['val_acc'])}" for row in results["c_table"])

    page = f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>IMDB sentimenta klasifikators — atskaite</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body><main>
<h1>IMDB sentimenta klasifikators</h1>
<p class="sub">Žans Sulojevs · atskaiti izveidoja <code>imdb_sentiment.py</code> · random_state = {results['seed']} ·
25 000 treniņa un 25 000 testa atsauksmes</p>

<div class="stats">
<div><small>Bāzes modelis (E1), tests</small><b>{pct(base['test_acc'])}</b></div>
<div><small>Gala modelis, accuracy</small><b>{pct(final['test_acc'])}</b></div>
<div><small>Gala modelis, F1</small><b>{pct(final['test_f1'])}</b></div>
<div><small>ROC AUC</small><b>{lv(auc, 3)}</b></div>
<div><small>Pazīmes (vārdi un pāri)</small><b>{final['features']}</b></div>
</div>

<nav><b>Saturs</b><ol>{toc}<li><a href="#tabula">Eksperimentu tabula</a></li></ol></nav>

<section><h2>Kopsavilkums</h2>
<p>Teksts tiek attīrīts no HTML tagiem un liekām atstarpēm un pārvērsts mazajos burtos. <code>TfidfVectorizer</code>
katru atsauksmi pārvērš skaitļu vektorā, un loģistiskā regresija katram vārdam vai vārdu pārim iemācās svaru
(skat. 1. att.). Bāzes modelis testā sasniedz {pct(base['test_acc'])}, gala modelis — {pct(final['test_acc'])}
(skat. 3. att. un eksperimentu tabulu).</p></section>

<section id="att1"><h2>1. att. Top vārdu svari</h2>
<img src="fig1_vardu_svari.png" alt="15 pozitīvākie un 15 negatīvākie vārdi pēc modeļa svara">
<p class="concl">Spēcīgākie pozitīvie vārdi ir {top_pos}, spēcīgākie negatīvie — {top_neg}.
Modelis saskaita šo svaru summu: ja tā ir virs nulles, atsauksme ir pozitīva.</p></section>

<section id="att2"><h2>2. att. Kļūdu matrica</h2>
<img src="fig2_kludu_matrica.png" alt="Kļūdu matrica 2 x 2">
<p class="concl">Pareizi atpazītas {tn} negatīvās un {tp} pozitīvās atsauksmes. Kļūdas ir gandrīz simetriskas:
{fp} negatīvās nosauktas par pozitīvām un {fn} pozitīvās — par negatīvām.</p></section>

<section id="att3"><h2>3. att. Eksperimentu salīdzinājums</h2>
<img src="fig3_eksperimenti.png" alt="Accuracy un F1 katram eksperimentam un pieaugums pret bāzes modeli">
<p class="concl">Bigrammas (E2) maina accuracy par {delta('E2', 'E1')} procentpunktiem, stop-vārdu izmešana (E5) pret E2 —
par {delta('E5', 'E2')}, jo pazūd “not”, “no”, “never”. Vārdnīcas samazināšana līdz 5000 pazīmēm (E3a) pret E2 dod
{delta('E3a', 'E2')}. Labākais ir {best['id']} ({html.escape(best['note'])}).</p></section>

<section id="att4"><h2>4. att. Modeļa pārliecības sadalījums</h2>
<img src="fig4_parlieciba.png" alt="Prognozēto varbūtību histogrammas pareizām un kļūdainām prognozēm">
<p class="concl">Pareizās prognozes sakrājas pie 0 un 1, tātad modelis par tām ir pārliecināts. No {int((~correct).sum())}
kļūdām {unsure_wrong} ir “šaubīgajā” joslā (varbūtība 40–60 %), bet {sure_wrong} kļūdās modelis bija pārliecināts
vairāk nekā par 90 % (skat. 7. att.).</p></section>

<section id="att5"><h2>5. att. ROC un Precision-Recall līknes</h2>
<img src="fig5_roc_pr.png" alt="ROC līkne un Precision-Recall līkne">
<p class="concl">ROC AUC ir {lv(auc, 3)} un vidējā precizitāte (AP) ir {lv(ap, 3)}. Slieksni var pārbīdīt:
augstāks slieksnis dod mazāk kļūdaini pozitīvu, bet palaiž garām vairāk īsto pozitīvo.</p></section>

<section id="att6"><h2>6. att. Atsauksmes garuma ietekme</h2>
<img src="fig6_garums.png" alt="Accuracy un negatīvo atsauksmju daļa pēc atsauksmes garuma">
<p class="concl">Īsām atsauksmēm ({html.escape(short['name'])} vārdi) accuracy ir {pct(short['accuracy'], 1)}, garām
({html.escape(long_['name'])} vārdi) — {pct(long_['accuracy'], 1)}. Negatīvo atsauksmju daļa visās garuma grupās ir tuvu 50 %
({pct(min(r['negative'] for r in length_rows), 1)}–{pct(max(r['negative'] for r in length_rows), 1)}),
tātad garums pats par sevi sentimentu nenosaka.</p></section>

<section id="att7"><h2>7. att. Teksta “rentgens” un lielākās kļūdas</h2>
<p>Katrs vārds ir iekrāsots pēc tā ieguldījuma (TF-IDF vērtība × svars): zaļš velk uz pozitīvu, sarkans — uz negatīvu,
spilgtāka krāsa nozīmē lielāku ieguldījumu. Vārdu pāra ieguldījums ir sadalīts uz abiem vārdiem.</p>
<h3>Trīs testa atsauksmes, kurās modelis kļūdījās ar vislielāko pārliecību</h3>
{errors_html}
<h3>Divas pareizi atpazītas atsauksmes</h3>
{examples_html}
<p class="concl">{ERRORS_KNOWN if all(i in ERROR_NOTES for i in worst) else ERRORS_GENERIC}</p></section>

<section id="tabula"><h2>Eksperimentu tabula</h2>
{experiments_table(results)}
<p>Eksperimenti ir trenēti ar 20 000 atsauksmēm, 5000 atsauksmes ir validācijai. Modeli izvēlējās pēc validācijas,
testa kopa ir tikai mērījumam. C izvēle pielāgotajam modelim (validācija): {c_rows}.</p></section>
</main></body></html>
"""
    (REPORT_DIR / "report.html").write_text(page, encoding="utf-8")
    summary = {"worst_errors": [{"index": i, "label": int(labels[i]), "proba": float(proba[i]),
                                 "text": test_texts[i]} for i in worst]}
    (HERE / "worst_errors.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False),
                                            encoding="utf-8")
    print(f"Atskaite: {REPORT_DIR / 'report.html'}")


def main():
    import joblib
    from imdb_sentiment import MODEL_PATH, RESULTS_PATH, clean_text, load
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    model = joblib.load(MODEL_PATH)
    _, _, test_texts, y_test = load()
    results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    build(model, test_texts, [clean_text(text) for text in test_texts], y_test, results)


if __name__ == "__main__":
    main()
