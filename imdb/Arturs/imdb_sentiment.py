from __future__ import annotations

import argparse
import html
import json
import random
import re
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from joblib import dump, load
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from load_data import get_imdb_data

REPORT_DIR = BASE_DIR / "report"
MODEL_DIR = BASE_DIR / "models"
MODEL_PATH = MODEL_DIR / "imdb_sentiment.joblib"
SEED = 42

EXPERIMENTS: tuple[dict[str, Any], ...] = (
    {
        "name": "Baseline: unigram, 5k",
        "vectorizer": {"ngram_range": (1, 1), "max_features": 5_000, "min_df": 2},
        "classifier": "logistic",
    },
    {
        "name": "Bigrams, 20k",
        "vectorizer": {"ngram_range": (1, 2), "max_features": 20_000, "min_df": 2},
        "classifier": "logistic",
    },
    {
        "name": "Bigrams, 50k",
        "vectorizer": {"ngram_range": (1, 2), "max_features": 50_000, "min_df": 2},
        "classifier": "logistic",
    },
    {
        "name": "Bigrams + English stopwords",
        "vectorizer": {
            "ngram_range": (1, 2),
            "max_features": 20_000,
            "min_df": 2,
            "stop_words": "english",
        },
        "classifier": "logistic",
    },
    {
        "name": "Multinomial Naive Bayes",
        "vectorizer": {"ngram_range": (1, 2), "max_features": 20_000, "min_df": 2},
        "classifier": "naive_bayes",
    },
)


def clean_text(text: str) -> str:
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip().lower()


def build_model(experiment: dict[str, Any]) -> Pipeline:
    if experiment["classifier"] == "naive_bayes":
        classifier = MultinomialNB(alpha=0.1)
    else:
        classifier = LogisticRegression(
            C=4.0, max_iter=1_000, random_state=SEED, solver="liblinear"
        )
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(**experiment["vectorizer"])),
            ("classifier", classifier),
        ]
    )


def score_model(model: Pipeline, texts: list[str], labels: list[int]) -> dict[str, float]:
    predicted = model.predict(texts)
    return {
        "accuracy": float(accuracy_score(labels, predicted)),
        "f1": float(f1_score(labels, predicted)),
        "precision": float(precision_score(labels, predicted, zero_division=0)),
        "recall": float(recall_score(labels, predicted, zero_division=0)),
    }


def inspect_samples(texts: list[str], labels: list[int]) -> None:
    rng = random.Random(SEED)
    indices = rng.sample(range(len(texts)), 5)
    print("Nejauši treniņa ieraksti (saturs netiek izdrukāts):")
    for index in indices:
        raw = texts[index]
        normalized = clean_text(raw)
        print(
            f"  id={index}, label={labels[index]}, chars={len(raw)}, "
            f"tokens={len(normalized.split())}, html_tags={len(re.findall(r'<[^>]+>', raw))}"
        )


def top_error_evidence(model: Pipeline, text: str) -> list[tuple[str, float]]:
    vectorizer = model.named_steps["tfidf"]
    classifier = model.named_steps["classifier"]
    row = vectorizer.transform([text])
    indices = row.indices
    contributions = row.data * classifier.coef_[0, indices]
    order = np.argsort(np.abs(contributions))[::-1][:5]
    names = vectorizer.get_feature_names_out()
    return [(str(names[indices[i]]), float(contributions[i])) for i in order]


def analyze_errors(
    model: Pipeline, texts: list[str], labels: list[int], probabilities: np.ndarray
) -> list[dict[str, Any]]:
    predicted = (probabilities >= 0.5).astype(int)
    errors = np.flatnonzero(predicted != np.asarray(labels))
    ordered = sorted(errors, key=lambda index: max(probabilities[index], 1 - probabilities[index]), reverse=True)
    analyses = []
    for index in ordered[:3]:
        predicted_label = int(predicted[index])
        evidence = top_error_evidence(model, texts[index])
        actual = int(labels[index])
        cue_text = ", ".join(f"{term} ({weight:+.3f})" for term, weight in evidence)
        if actual == 0:
            explanation = (
                "Pozitīvi leksiskie signāli dominēja, lai gan kopējā etiķete ir negatīva; "
                "iespējama atsevišķu pozitīvu epizožu, citāta vai kontrasta ietekme."
            )
        else:
            terms = {term for term, _ in evidence}
            if terms.intersection({"worst", "bad", "awful", "terrible"}):
                explanation = (
                    "Negatīvi vārdi dominēja, lai gan etiķete ir pozitīva; iespējamais "
                    "iemesls ir ironiska/sarkastiska frāze vai jaukta atsauksme."
                )
            else:
                explanation = (
                    "Negatīvie leksiskie signāli dominēja pār pozitīvo etiķeti; modelis "
                    "neatjauno plašāku kontekstu vai pozitīvo kopvērtējumu."
                )
        analyses.append(
            {
                "id": int(index),
                "true": actual,
                "predicted": predicted_label,
                "confidence": float(max(probabilities[index], 1 - probabilities[index])),
                "evidence": cue_text,
                "explanation": explanation,
            }
        )
    return analyses


def _save_feature_plot(model: Pipeline, path: Path) -> None:
    vectorizer = model.named_steps["tfidf"]
    classifier = model.named_steps["classifier"]
    weights = classifier.coef_[0]
    names = vectorizer.get_feature_names_out()
    negative = np.argsort(weights)[:15]
    positive = np.argsort(weights)[-15:]
    selected = np.concatenate((negative, positive))
    labels = [str(names[index]) for index in selected]
    values = weights[selected]
    colors = ["#d9534f"] * 15 + ["#2e9d55"] * 15
    fig, axis = plt.subplots(figsize=(11, 9))
    positions = np.arange(len(selected))
    axis.barh(positions, values, color=colors)
    axis.set_yticks(positions, labels)
    axis.axvline(0, color="#333333", linewidth=0.8)
    axis.set_xlabel("Logistiskās regresijas koeficients")
    axis.set_title("15 spēcīgākie negatīvie un pozitīvie vārdi/frāzes")
    axis.grid(axis="x", alpha=0.2)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _save_confusion_plot(labels: list[int], predicted: np.ndarray, path: Path) -> None:
    matrix = confusion_matrix(labels, predicted, labels=[0, 1])
    fig, axis = plt.subplots(figsize=(6, 5))
    sns.heatmap(
        matrix,
        annot=True,
        fmt="d",
        cmap="Blues",
        cbar=False,
        xticklabels=["Negatīvs (0)", "Pozitīvs (1)"],
        yticklabels=["Negatīvs (0)", "Pozitīvs (1)"],
        ax=axis,
    )
    axis.set_xlabel("Modeļa prognoze")
    axis.set_ylabel("Patiesā etiķete")
    axis.set_title("Kļūdu matrica — testa kopa")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _save_experiment_plot(results: list[dict[str, Any]], path: Path) -> None:
    names = [result["name"] for result in results]
    accuracy = [result["metrics"]["accuracy"] for result in results]
    f1 = [result["metrics"]["f1"] for result in results]
    positions = np.arange(len(names))
    width = 0.38
    fig, axis = plt.subplots(figsize=(11, 6))
    axis.bar(positions - width / 2, accuracy, width, label="Accuracy", color="#4472c4")
    axis.bar(positions + width / 2, f1, width, label="F1", color="#ed7d31")
    axis.set_xticks(positions, names, rotation=18, ha="right")
    axis.set_ylim(0.5, 1.0)
    axis.set_ylabel("Rezultāts")
    axis.set_title("Eksperimentu salīdzinājums (stratificētā validācijas kopa)")
    axis.legend()
    axis.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _save_confidence_plot(labels: list[int], probabilities: np.ndarray, path: Path) -> None:
    predicted = (probabilities >= 0.5).astype(int)
    confidence = np.maximum(probabilities, 1 - probabilities)
    correct = predicted == np.asarray(labels)
    fig, axis = plt.subplots(figsize=(9, 5))
    axis.hist(confidence[correct], bins=20, alpha=0.75, label="Pareizas", color="#2e9d55")
    axis.hist(confidence[~correct], bins=20, alpha=0.75, label="Kļūdainas", color="#d9534f")
    axis.set_xlabel("Prognozes pārliecība")
    axis.set_ylabel("Atsauksmju skaits")
    axis.set_title("Pārliecības sadalījums testa kopā")
    axis.legend()
    axis.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _save_roc_pr_plot(labels: list[int], probabilities: np.ndarray, path: Path) -> None:
    false_positive, true_positive, _ = roc_curve(labels, probabilities)
    precision, recall, _ = precision_recall_curve(labels, probabilities)
    auc = roc_auc_score(labels, probabilities)
    average_precision = average_precision_score(labels, probabilities)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    axes[0].plot(false_positive, true_positive, label=f"AUC = {auc:.3f}", color="#4472c4")
    axes[0].plot([0, 1], [0, 1], "--", color="#777777")
    axes[0].set(xlabel="False Positive Rate", ylabel="True Positive Rate", title="ROC līkne")
    axes[0].legend()
    axes[1].plot(recall, precision, label=f"AP = {average_precision:.3f}", color="#ed7d31")
    axes[1].set(xlabel="Recall", ylabel="Precision", title="Precision–Recall līkne")
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _save_length_plot(
    texts: list[str], labels: list[int], predicted: np.ndarray, path: Path
) -> list[dict[str, Any]]:
    lengths = np.asarray([len(text.split()) for text in texts])
    bins = (
        ("Īsas (≤100)", lengths <= 100),
        ("Vidējas (101–300)", (lengths > 100) & (lengths <= 300)),
        ("Garas (>300)", lengths > 300),
    )
    rows = []
    for name, mask in bins:
        if not np.any(mask):
            continue
        rows.append(
            {
                "name": name,
                "count": int(np.sum(mask)),
                "accuracy": float(accuracy_score(np.asarray(labels)[mask], predicted[mask])),
                "negative_share": float(1 - np.mean(np.asarray(labels)[mask])),
            }
        )
    positions = np.arange(len(rows))
    fig, axis = plt.subplots(figsize=(8, 5))
    axis.bar(positions - 0.2, [row["accuracy"] for row in rows], 0.4, label="Modeļa accuracy")
    axis.bar(positions + 0.2, [row["negative_share"] for row in rows], 0.4, label="Negatīvo īpatsvars")
    axis.set_xticks(positions, [row["name"] for row in rows])
    axis.set_ylim(0, 1)
    axis.set_ylabel("Daļa")
    axis.set_title("Atsauksmes garums un modeļa rezultāts")
    axis.legend()
    axis.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return rows


def create_report(
    model: Pipeline,
    experiment_results: list[dict[str, Any]],
    baseline_metrics: dict[str, float],
    final_metrics: dict[str, float],
    test_texts: list[str],
    test_labels: list[int],
    probabilities: np.ndarray,
    error_analyses: list[dict[str, Any]],
    selected_name: str,
) -> dict[str, Any]:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    predicted = (probabilities >= 0.5).astype(int)
    _save_feature_plot(model, REPORT_DIR / "feature_importance.png")
    _save_confusion_plot(test_labels, predicted, REPORT_DIR / "confusion_matrix.png")
    _save_experiment_plot(experiment_results, REPORT_DIR / "experiments.png")
    _save_confidence_plot(test_labels, probabilities, REPORT_DIR / "confidence.png")
    _save_roc_pr_plot(test_labels, probabilities, REPORT_DIR / "roc_pr.png")
    length_results = _save_length_plot(
        test_texts, test_labels, predicted, REPORT_DIR / "review_length.png"
    )

    rows = "".join(
        "<tr>"
        f"<td>{html.escape(item['name'])}</td>"
        f"<td>{item['metrics']['accuracy']:.4f}</td>"
        f"<td>{item['metrics']['f1']:.4f}</td>"
        "</tr>"
        for item in experiment_results
    )
    errors = "".join(
        "<tr>"
        f"<td>{item['id']}</td><td>{item['true']}</td><td>{item['predicted']}</td>"
        f"<td>{item['confidence']:.3f}</td><td>{html.escape(item['evidence'])}</td>"
        f"<td>{html.escape(item['explanation'])}</td></tr>"
        for item in error_analyses
    )
    length_rows = "".join(
        f"<tr><td>{row['name']}</td><td>{row['count']}</td>"
        f"<td>{row['accuracy']:.4f}</td><td>{row['negative_share']:.4f}</td></tr>"
        for row in length_results
    )
    stopword_metrics = next(
        item["metrics"] for item in experiment_results if "stopwords" in item["name"].lower()
    )
    stopword_conclusion = (
        "Stop-vārdu variants uzlaboja F1 salīdzinājumā ar bigramu modeli."
        if stopword_metrics["f1"] > next(
            item["metrics"]["f1"] for item in experiment_results if item["name"] == "Bigrams, 20k"
        )
        else (
            "Stop-vārdu variants neuzlaboja F1; angļu stop-vārdu saraksts izņem arī "
            f"negācijas (not/no/never pārklājas: {all(word in ENGLISH_STOP_WORDS for word in ('not', 'no', 'never'))})."
        )
    )
    content = f"""<!doctype html>
<html lang="lv"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>IMDB sentimenta klasifikatora atskaite</title>
<style>
body{{font:16px/1.5 system-ui,sans-serif;max-width:1150px;margin:2rem auto;padding:0 1rem;color:#172033}}
h1,h2{{line-height:1.2}}section{{margin:2.4rem 0}}img{{max-width:100%;height:auto;border:1px solid #cbd5e1}}
table{{border-collapse:collapse;width:100%;margin:1rem 0}}td,th{{border:1px solid #cbd5e1;padding:.45rem;text-align:left;vertical-align:top}}
code{{background:#f1f5f9;padding:.1rem .25rem}}.metric{{display:inline-block;margin-right:1rem;padding:.5rem 1rem;background:#f1f5f9}}
</style></head><body>
<h1>IMDB filmu atsauksmju sentimenta klasifikators</h1>
<p>Dati: 25 000 treniņa un 25 000 oficiālās testa atsauksmes. Etiķete 1 ir pozitīva,
0 — negatīva. Visi modeļi testēti ar slieksni 0.5 un nejaušo sēklu {SEED}.</p>
<p><span class="metric">Bāzes testa accuracy: {baseline_metrics['accuracy']:.4f}</span>
<span class="metric">Labākā modeļa testa accuracy: {final_metrics['accuracy']:.4f}</span>
<span class="metric">Labākā modeļa testa F1: {final_metrics['f1']:.4f}</span></p>
<section><h2>1. Teksta apstrāde</h2>
<p>Izpētīti pieci reproducējami treniņa ieraksti, neizdrukājot atsauksmju saturu.
Apstrāde noņem HTML tagus, atkodē HTML entītijas, sakārto atstarpes un pārveido tekstu
mazajos burtos. Tekstu uz skaitļu vektoriem pārveido TF-IDF.</p></section>
<section><h2>2. Eksperimenti</h2><img src="experiments.png" alt="Accuracy un F1 eksperimentu salīdzinājums">
<p>Salīdzinājums ir veikts uz stratificētas validācijas daļas, kas atdalīta no treniņa kopas.
{html.escape(stopword_conclusion)} Izvēlētais Logistic Regression modelis: <strong>{html.escape(selected_name)}</strong>;
tas izraudzīts pēc validācijas F1.</p>
<table><thead><tr><th>Eksperiments</th><th>Validation accuracy</th><th>Validation F1</th></tr></thead><tbody>{rows}</tbody></table>
<p>Galīgais novērtējums veikts uz atsevišķās oficiālās testa kopas:
baseline accuracy={baseline_metrics['accuracy']:.4f}, F1={baseline_metrics['f1']:.4f};
izvēlētais modelis accuracy={final_metrics['accuracy']:.4f}, F1={final_metrics['f1']:.4f},
precision={final_metrics['precision']:.4f}, recall={final_metrics['recall']:.4f}.</p></section>
<section><h2>3. Svarīgākie vārdi un frāzes</h2><img src="feature_importance.png" alt="Pozitīvo un negatīvo pazīmju svari">
<p>Logistiskās regresijas pozitīvs koeficients palielina pozitīvas klases prognozi,
negatīvs koeficients to samazina. Svari rāda asociācijas apmācības tekstos, nevis cēloņsakarību.</p></section>
<section><h2>4. Kļūdu matrica</h2><img src="confusion_matrix.png" alt="Testa kopas kļūdu matrica">
<p>Rindas ir patiesās etiķetes, kolonnas — prognozes; diagonāle ir pareizi klasificētie piemēri.</p></section>
<section><h2>5. Pārliecība un sliekšņi</h2><img src="confidence.png" alt="Pareizo un kļūdaino prognožu pārliecības histogramma">
<img src="roc_pr.png" alt="ROC un Precision Recall līknes">
<p>Varbūtība pie 0.5 nosaka klasi. ROC/PR līknes parāda veiktspēju pie dažādiem sliekšņiem;
histogramma palīdz pamanīt pārliecinātas kļūdas.</p></section>
<section><h2>6. Atsauksmes garums</h2><img src="review_length.png" alt="Atsauksmju garuma ietekme">
<table><thead><tr><th>Garuma grupa</th><th>Skaits</th><th>Accuracy</th><th>Negatīvo īpatsvars</th></tr></thead><tbody>{length_rows}</tbody></table>
<p>Garuma grupu atšķirības var atspoguļot gan valodas sarežģītību, gan atšķirīgu klašu sastāvu.</p></section>
<section><h2>7. Trīs pārliecinātākās kļūdas</h2>
<table><thead><tr><th>Testa ID</th><th>Patiesā</th><th>Prognoze</th><th>Pārliecība</th><th>Ietekmīgākie vārdi (svars)</th><th>Iespējamais skaidrojums</th></tr></thead><tbody>{errors}</tbody></table>
<p>TF-IDF ar n-grammām ir vārdšķiru modeli: tas redz lokālus vārdus/frāzes, bet pilnībā
neizprot sarkasmu, ironiju, nolieguma tvērumu vai sižeta kontekstu.</p></section>
<p>Interaktīva pārbaude: palaid <code>python imdb_sentiment.py --interactive</code>.</p>
</body></html>"""
    (REPORT_DIR / "report.html").write_text(content, encoding="utf-8")
    return {
        "baseline_test": baseline_metrics,
        "best_test": final_metrics,
        "experiments": experiment_results,
        "errors": error_analyses,
        "length_groups": length_results,
    }


def train_and_report() -> dict[str, Any]:
    train_texts, train_labels, test_texts, test_labels = get_imdb_data()
    inspect_samples(train_texts, train_labels)
    cleaned_train = [clean_text(text) for text in train_texts]
    cleaned_test = [clean_text(text) for text in test_texts]
    fit_indices, validation_indices = train_test_split(
        np.arange(len(cleaned_train)),
        test_size=0.2,
        random_state=SEED,
        stratify=train_labels,
    )
    fit_texts = [cleaned_train[index] for index in fit_indices]
    fit_labels = [train_labels[index] for index in fit_indices]
    validation_texts = [cleaned_train[index] for index in validation_indices]
    validation_labels = [train_labels[index] for index in validation_indices]

    experiment_results = []
    for experiment in EXPERIMENTS:
        model = build_model(experiment)
        model.fit(fit_texts, fit_labels)
        metrics = score_model(model, validation_texts, validation_labels)
        result = {**experiment, "metrics": metrics}
        experiment_results.append(result)
        print(
            f"{experiment['name']}: validation accuracy={metrics['accuracy']:.4f}, "
            f"F1={metrics['f1']:.4f}"
        )

    logistic_results = [row for row in experiment_results if row["classifier"] == "logistic"]
    best_config = max(
        logistic_results,
        key=lambda row: (row["metrics"]["f1"], row["metrics"]["accuracy"]),
    )

    baseline_config = EXPERIMENTS[0]
    baseline_model = build_model(baseline_config)
    baseline_model.fit(cleaned_train, train_labels)
    baseline_metrics = score_model(baseline_model, cleaned_test, test_labels)

    final_model = build_model(best_config)
    final_model.fit(cleaned_train, train_labels)
    probabilities = final_model.predict_proba(cleaned_test)[:, 1]
    final_predicted = (probabilities >= 0.5).astype(int)
    final_metrics = {
        "accuracy": float(accuracy_score(test_labels, final_predicted)),
        "f1": float(f1_score(test_labels, final_predicted)),
        "precision": float(precision_score(test_labels, final_predicted)),
        "recall": float(recall_score(test_labels, final_predicted)),
        "roc_auc": float(roc_auc_score(test_labels, probabilities)),
        "average_precision": float(average_precision_score(test_labels, probabilities)),
    }
    error_analyses = analyze_errors(final_model, cleaned_test, test_labels, probabilities)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    dump(final_model, MODEL_PATH)
    result = create_report(
        final_model,
        experiment_results,
        baseline_metrics,
        final_metrics,
        cleaned_test,
        test_labels,
        probabilities,
        error_analyses,
        best_config["name"],
    )
    result["selected_experiment"] = best_config["name"]
    result["test_confusion_matrix"] = confusion_matrix(
        test_labels, final_predicted, labels=[0, 1]
    ).tolist()
    (REPORT_DIR / "results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Selected model: {best_config['name']}")
    print(f"Test accuracy={final_metrics['accuracy']:.4f}, F1={final_metrics['f1']:.4f}")
    print(f"Report: {REPORT_DIR / 'report.html'}")
    print(f"Model: {MODEL_PATH}")
    return result


def interactive_test() -> None:
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Trained model not found at {MODEL_PATH}; run imdb_sentiment.py first"
        )
    model = load(MODEL_PATH)
    print("Ievadi atsauksmi angliski; raksti 'quit', lai beigtu.")
    while True:
        review = input("Atsauksme> ").strip()
        if review.lower() in {"quit", "exit"}:
            return
        if not review:
            continue
        probabilities = model.predict_proba([clean_text(review)])[0]
        predicted = int(np.argmax(probabilities))
        sentiment = "pozitīva" if predicted == 1 else "negatīva"
        print(
            f"Prognoze: {predicted} ({sentiment}); "
            f"pārliecība: {probabilities[predicted] * 100:.1f}%"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="IMDB atsauksmju sentimenta modelis")
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="ielādē saglabāto modeli un ļauj ievadīt savu atsauksmi",
    )
    args = parser.parse_args()
    if args.interactive:
        interactive_test()
    else:
        train_and_report()


if __name__ == "__main__":
    main()
