"""Create evaluation figures and a self-contained HTML report."""
import html
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    PrecisionRecallDisplay,
    RocCurveDisplay,
    auc,
    roc_curve,
)

HERE = Path(__file__).resolve().parent
REPORT_DIR = HERE / "report"


def word_contributions(model, cleaned_text, count=6):
    vectorizer = model[0]
    classifier = model[-1]
    matrix = vectorizer.transform([cleaned_text])
    terms = vectorizer.get_feature_names_out()
    weights = classifier.coef_[0]
    contributions = [
        (str(terms[index]), float(matrix[0, index] * weights[index]))
        for index in matrix[0].indices
    ]
    return sorted(contributions, key=lambda item: abs(item[1]), reverse=True)[:count]


def save_figure(fig, filename):
    fig.tight_layout()
    fig.savefig(REPORT_DIR / filename, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_features(model):
    terms = model[0].get_feature_names_out()
    weights = model[-1].coef_[0]
    positive = np.argsort(weights)[-15:]
    negative = np.argsort(weights)[:15]
    selected = np.concatenate((negative, positive))
    colors = ["#c94c4c"] * len(negative) + ["#3b9b68"] * len(positive)
    fig, axis = plt.subplots(figsize=(10, 9))
    axis.barh(terms[selected], weights[selected], color=colors)
    axis.axvline(0, color="#555", linewidth=0.8)
    axis.set_title("15 spēcīgākās pazīmes katram sentimentam")
    axis.set_xlabel("Loģistiskās regresijas koeficients")
    save_figure(fig, "feature_importance.png")


def plot_confusion(labels, predictions):
    fig, axis = plt.subplots(figsize=(6, 5))
    display = ConfusionMatrixDisplay.from_predictions(
        labels, predictions, display_labels=["Negatīva", "Pozitīva"],
        cmap="Blues", values_format="d", colorbar=False, ax=axis
    )
    display.ax_.set_title("Testa kopas kļūdu matrica")
    save_figure(fig, "confusion_matrix.png")


def plot_experiments(experiments):
    names = [f"{row['id']}  {row['name']}" for row in experiments]
    positions = np.arange(len(names))
    fig, axis = plt.subplots(figsize=(11, 6))
    axis.bar(positions - 0.2, [row["val_accuracy"] for row in experiments],
             width=0.4, label="Accuracy", color="#4472c4")
    axis.bar(positions + 0.2, [row["val_f1"] for row in experiments],
             width=0.4, label="F1", color="#70ad47")
    axis.set_xticks(positions, names, rotation=35, ha="right")
    axis.set_ylim(0.5, 1)
    axis.set_ylabel("Validācijas rezultāts")
    axis.set_title("Eksperimentu salīdzinājums (validācijas kopa)")
    axis.legend()
    save_figure(fig, "experiments.png")


def plot_confidence(labels, predictions, probabilities):
    confidence = np.maximum(probabilities, 1 - probabilities)
    correct = predictions == labels
    fig, axis = plt.subplots(figsize=(8, 5))
    axis.hist(confidence[correct], bins=20, alpha=0.7, label="Pareizi", color="#3b9b68")
    axis.hist(confidence[~correct], bins=20, alpha=0.7, label="Kļūdaini", color="#c94c4c")
    axis.set_xlabel("Pārliecība par prognozēto klasi")
    axis.set_ylabel("Atsauksmju skaits")
    axis.set_title("Modeļa pārliecība testa kopā")
    axis.legend()
    save_figure(fig, "confidence.png")


def plot_roc_pr(labels, probabilities):
    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    RocCurveDisplay.from_predictions(labels, probabilities, ax=axes[0], name="Loģistiskā regresija")
    PrecisionRecallDisplay.from_predictions(labels, probabilities, ax=axes[1])
    axes[0].set_title("ROC līkne")
    axes[1].set_title("Precision–Recall līkne")
    save_figure(fig, "roc_pr.png")


def build_report(model, experiments, raw_texts, cleaned_texts, labels,
                 predictions, probabilities, results):
    REPORT_DIR.mkdir(exist_ok=True)
    plot_features(model)
    plot_confusion(labels, predictions)
    plot_experiments(experiments)
    plot_confidence(labels, predictions, probabilities)
    plot_roc_pr(labels, probabilities)

    confidence = np.maximum(probabilities, 1 - probabilities)
    wrong_indices = np.flatnonzero(predictions != labels)
    worst_indices = sorted(wrong_indices, key=lambda index: confidence[index], reverse=True)[:3]
    errors = []
    for index in worst_indices:
        evidence = word_contributions(model, cleaned_texts[index])
        errors.append({
            "index": int(index),
            "true_label": int(labels[index]),
            "predicted_label": int(predictions[index]),
            "p_positive": float(probabilities[index]),
            "confidence": float(confidence[index]),
            "evidence": [{"term": term, "weight": weight} for term, weight in evidence],
            "text": raw_texts[index],
        })
    (HERE / "worst_errors.json").write_text(
        json.dumps({"errors": errors}, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    metric = results["final"]
    table_rows = "".join(
        "<tr>"
        f"<td>{html.escape(row['id'])}</td><td>{html.escape(row['name'])}</td>"
        f"<td>{row['val_accuracy']:.2%}</td><td>{row['val_f1']:.2%}</td>"
        f"<td>{row['features']:,}</td></tr>"
        for row in experiments
    )
    error_blocks = []
    for number, item in enumerate(errors, start=1):
        actual = "pozitīva" if item["true_label"] else "negatīva"
        predicted = "pozitīva" if item["predicted_label"] else "negatīva"
        evidence = ", ".join(
            f"{html.escape(token['term'])} ({token['weight']:+.2f})"
            for token in item["evidence"]
        ) or "Nav atbilstošu vārdnīcas pazīmju."
        review = html.escape(item["text"])
        error_blocks.append(
            f"<details><summary>Kļūda {number}: patiesā klase — {actual}; "
            f"prognoze — {predicted} ({item['confidence']:.1%} pārliecība)</summary>"
            f"<p><b>Vārdi/frāzes, kas visvairāk ietekmēja prognozi:</b> {evidence}</p>"
            f"<p>{review}</p></details>"
        )
    roc_auc = auc(*roc_curve(labels, probabilities)[:2])
    html_content = f"""<!doctype html>
<html lang="lv"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>IMDb sentimenta klasifikators — Klāvs</title>
<style>
body{{font:16px/1.55 system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#20242a}}
h1,h2{{color:#17365d}} img{{max-width:100%;height:auto}} table{{border-collapse:collapse;width:100%}}
th,td{{border:1px solid #ccd2da;padding:.45rem;text-align:left}} th{{background:#eef2f7}}
details{{margin:1rem 0;padding:1rem;background:#f5f7fa}} summary{{cursor:pointer;font-weight:600}}
.metric{{display:inline-block;margin:.4rem 1rem .4rem 0;padding:.8rem;background:#eef5ee}}
</style>
<body>
<h1>IMDb filmu atsauksmju sentimenta klasifikators</h1>
<p>Modelis teksta atsauksmi klasificē kā pozitīvu (1) vai negatīvu (0).</p>
<div class="metric">Testa accuracy: <b>{metric['accuracy']:.2%}</b></div>
<div class="metric">Testa F1: <b>{metric['f1']:.2%}</b></div>
<div class="metric">Testa atsauksmes: <b>{results['test_count']:,}</b></div>
<div class="metric">ROC AUC: <b>{roc_auc:.3f}</b></div>
<h2>Datu sadalījums un metode</h2>
<p>{results['train_count']:,} treniņa atsauksmes tika sadalītas stratificēti:
{results['fit_count']:,} modeļa apmācībai un {results['validation_count']:,}
validācijai. Parametri izvēlēti tikai validācijā; gala vērtējums veikts
atsevišķajā {results['test_count']:,} atsauksmju testa kopā.
Teksts attīrīts no HTML tagiem, liekām atstarpēm un pārveidots mazajos burtos.
TF–IDF pārveido vārdus un to pārus skaitliskās pazīmēs.</p>
<h2>Eksperimentu salīdzinājums</h2>
<p>Modelis tiek izvēlēts pēc validācijas, nevis testa rezultātiem.</p>
<img src="experiments.png" alt="Validācijas eksperimentu diagramma">
<table><thead><tr><th>Eksperiments</th><th>Iestatījums</th><th>Validācijas accuracy</th>
<th>Validācijas F1</th><th>Pazīmes</th></tr></thead><tbody>{table_rows}</tbody></table>
<h2>Pazīmju un kļūdu analīze</h2>
<p>Zaļie vārdi/frāzes vairāk norāda uz pozitīvu, sarkanie — uz negatīvu atsauksmi.</p>
<img src="feature_importance.png" alt="Svarīgākie vārdu un frāžu svari">
<img src="confusion_matrix.png" alt="Testa kļūdu matrica">
<h2>Pārliecība un ROC/PR</h2>
<img src="confidence.png" alt="Prognožu pārliecības histogramma">
<img src="roc_pr.png" alt="ROC un precision-recall līknes">
<h2>Trīs pārliecinātākās kļūdainās prognozes</h2>
<p>Katrā piemērā parādīti vārdi/frāzes ar lielāko TF–IDF un modeļa svara kopējo
ietekmi. Tie palīdz redzēt, kādi signāli noveda pie nepareizās prognozes;
modelis neizprot kontekstu, sarkasmu vai marķējuma kļūdas.</p>
{''.join(error_blocks) if error_blocks else '<p>Testa kopā kļūdu nebija.</p>'}
</body></html>"""
    (REPORT_DIR / "report.html").write_text(html_content, encoding="utf-8")
