from __future__ import annotations

import argparse
import html
import json
import random
import re
import sys
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    f1_score,
    precision_recall_curve,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline


HERE = Path(__file__).resolve().parent
IMDB_DIR = HERE.parent
if str(IMDB_DIR) not in sys.path:
    sys.path.insert(0, str(IMDB_DIR))

from load_data import get_imdb_data


OUTPUT_DIR = HERE / "output"
MODEL_PATH = OUTPUT_DIR / "imdb_sentiment_model.joblib"
RESULTS_PATH = OUTPUT_DIR / "results.json"
SEED = 42

EXPERIMENTS = (
    {
        "name": "Baseline",
        "vectorizer": {"ngram_range": (1, 1), "max_features": 5_000, "min_df": 2},
        "classifier": "logistic",
    },
    {
        "name": "+ Bigrammas",
        "vectorizer": {"ngram_range": (1, 2), "max_features": 20_000, "min_df": 2},
        "classifier": "logistic",
    },
    {
        "name": "50k pazimes",
        "vectorizer": {"ngram_range": (1, 2), "max_features": 50_000, "min_df": 2},
        "classifier": "logistic",
    },
    {
        "name": "Stopwords",
        "vectorizer": {
            "ngram_range": (1, 2),
            "max_features": 20_000,
            "min_df": 2,
            "stop_words": "english",
        },
        "classifier": "logistic",
    },
    {
        "name": "Naive Bayes",
        "vectorizer": {"ngram_range": (1, 2), "max_features": 20_000, "min_df": 2},
        "classifier": "naive_bayes",
    },
    {
        "name": "Tuned model",
        "vectorizer": {
            "ngram_range": (1, 2),
            "max_features": 50_000,
            "min_df": 2,
            "sublinear_tf": True,
        },
        "classifier": "logistic",
    },
)


def clean_text(text: str) -> str:
    """Remove HTML markup, normalize whitespace and lowercase text."""
    text = html.unescape(str(text))
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip().lower()


def build_model(experiment: dict) -> Pipeline:
    if experiment["classifier"] == "naive_bayes":
        classifier = MultinomialNB(alpha=0.1)
    else:
        classifier = LogisticRegression(
            max_iter=1_000,
            random_state=SEED,
        )
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(**experiment["vectorizer"])),
            ("classifier", classifier),
        ]
    )


def inspect_samples(texts: list[str], labels: list[int], count: int = 5) -> None:
    rng = random.Random(SEED)
    print("\n=== Nejauši treniņa ieraksti ===")
    for index in rng.sample(range(len(texts)), count):
        label = "pozitīva (1)" if labels[index] == 1 else "negatīva (0)"
        print(f"[{index}] {label}")
        print("Pirms:", texts[index][:180].replace("\n", " "))
        print("Pēc:  ", clean_text(texts[index])[:180])
        print("-" * 60)


def evaluate(model: Pipeline, texts: list[str], labels: list[int]) -> dict[str, float]:
    predicted = model.predict(texts)
    return {
        "accuracy": float(accuracy_score(labels, predicted)),
        "f1": float(f1_score(labels, predicted, zero_division=0)),
    }


def predict_review(model: Pipeline, text: str) -> tuple[str, float, dict[str, float]]:
    clean = clean_text(text)
    predicted = int(model.predict([clean])[0])
    probabilities = model.predict_proba([clean])[0]
    sentiment = "pozitīva (1)" if predicted == 1 else "negatīva (0)"
    confidence = float(probabilities[predicted])
    scores = {
        "negative": float(probabilities[0]),
        "positive": float(probabilities[1]),
    }
    return sentiment, confidence, scores


def save_experiment_plot(results: list[dict]) -> None:
    names = [row["name"] for row in results]
    accuracies = [row["accuracy"] for row in results]
    f1_scores = [row["f1"] for row in results]
    positions = np.arange(len(names))
    width = 0.36

    fig, ax = plt.subplots(figsize=(13, 6))
    ax.bar(positions - width / 2, accuracies, width, label="Accuracy", color="#4C72B0")
    ax.bar(positions + width / 2, f1_scores, width, label="F1-score", color="#55A868")
    ax.set_xticks(positions, names, rotation=25, ha="right")
    ax.set_ylim(0.82, 0.93)
    ax.set_ylabel("Score")
    ax.set_title("IMDB eksperimentu salīdzinājums")
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "experiments.png", dpi=180)
    plt.close(fig)


def save_feature_plot(model: Pipeline) -> None:
    vectorizer = model.named_steps["tfidf"]
    classifier = model.named_steps["classifier"]
    if not hasattr(classifier, "coef_"):
        return

    names = np.asarray(vectorizer.get_feature_names_out())
    coefficients = classifier.coef_[0]
    positive = np.argsort(coefficients)[-15:]
    negative = np.argsort(coefficients)[:15]

    fig, axes = plt.subplots(1, 2, figsize=(15, 7))
    axes[0].barh(
        names[positive],
        coefficients[positive],
        color="#55A868",
    )
    axes[0].set_title("15 pozitīvās atsauksmes pazīmes")
    axes[0].set_xlabel("Logistiskās regresijas koeficients")

    axes[1].barh(
        names[negative],
        coefficients[negative],
        color="#C44E52",
    )
    axes[1].set_title("15 negatīvās atsauksmes pazīmes")
    axes[1].set_xlabel("Logistiskās regresijas koeficients")

    fig.suptitle("Visspēcīgākās TF-IDF pazīmes")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "feature_importance.png", dpi=180)
    plt.close(fig)


def save_confusion_plot(labels: list[int], predicted: np.ndarray) -> None:
    fig, ax = plt.subplots(figsize=(7, 6))
    ConfusionMatrixDisplay.from_predictions(
        labels,
        predicted,
        display_labels=["Negatīva (0)", "Pozitīva (1)"],
        cmap="Blues",
        ax=ax,
        values_format="d",
    )
    ax.set_title("Kļūdu matrica — testa kopa")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "confusion_matrix.png", dpi=180)
    plt.close(fig)


def save_confidence_plot(labels: list[int], probabilities: np.ndarray) -> None:
    predicted = (probabilities >= 0.5).astype(int)
    confidence = np.maximum(probabilities, 1 - probabilities)
    correct = predicted == np.asarray(labels)

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(confidence[correct], bins=20, range=(0.5, 1), alpha=0.75,
            label="Pareizas", color="#55A868")
    ax.hist(confidence[~correct], bins=20, range=(0.5, 1), alpha=0.75,
            label="Kļūdainas", color="#C44E52")
    ax.set_xlabel("Prognozes pārliecība")
    ax.set_ylabel("Atsauksmju skaits")
    ax.set_title("Modeļa pārliecības sadalījums")
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "confidence_histogram.png", dpi=180)
    plt.close(fig)


def save_length_plot(texts: list[str], labels: list[int], predicted: np.ndarray) -> None:
    lengths = np.asarray([len(text.split()) for text in texts])
    correct = predicted == np.asarray(labels)
    bins = [0, 100, 200, 400, 800, 5000]
    names = ["<=100", "101-200", "201-400", "401-800", ">800"]
    accuracies = []
    counts = []
    for left, right in zip(bins[:-1], bins[1:]):
        mask = (lengths > left) & (lengths <= right)
        counts.append(int(mask.sum()))
        accuracies.append(float(correct[mask].mean()) if mask.any() else 0.0)

    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.bar(names, accuracies, color="#4C72B0")
    ax.set_ylim(0.0, 1.0)
    ax.set_ylabel("Accuracy")
    ax.set_xlabel("Atsauksmes garums (vārdi)")
    ax.set_title("Precizitāte pēc atsauksmes garuma")
    ax.grid(axis="y", alpha=0.25)
    for bar, count in zip(bars, counts):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.01,
                str(count), ha="center", fontsize=9)
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "accuracy_by_length.png", dpi=180)
    plt.close(fig)


def save_roc_and_pr_plots(labels: list[int], probabilities: np.ndarray) -> None:
    fpr, tpr, _ = roc_curve(labels, probabilities)
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.plot(fpr, tpr, label=f"ROC (AUC={roc_auc_score(labels, probabilities):.3f})")
    ax.plot([0, 1], [0, 1], linestyle="--", color="gray")
    ax.set_xlabel("False positive rate")
    ax.set_ylabel("True positive rate")
    ax.set_title("ROC līkne")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "roc_curve.png", dpi=180)
    plt.close(fig)

    precision, recall, _ = precision_recall_curve(labels, probabilities)
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.plot(recall, precision)
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title("Precision-Recall līkne")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "precision_recall_curve.png", dpi=180)
    plt.close(fig)


def top_error_evidence(model: Pipeline, text: str) -> list[tuple[str, float]]:
    vectorizer = model.named_steps["tfidf"]
    classifier = model.named_steps["classifier"]
    row = vectorizer.transform([clean_text(text)])
    names = vectorizer.get_feature_names_out()
    contributions = row.data * classifier.coef_[0, row.indices]
    order = np.argsort(np.abs(contributions))[::-1][:8]
    return [(str(names[row.indices[index]]), float(contributions[index])) for index in order]


def save_top_errors(
    model: Pipeline,
    texts: list[str],
    labels: list[int],
    predicted: np.ndarray,
    probabilities: np.ndarray,
) -> list[dict]:
    labels_array = np.asarray(labels)
    confidence = np.maximum(probabilities, 1 - probabilities)
    wrong = np.flatnonzero(predicted != labels_array)
    ranked = wrong[np.argsort(confidence[wrong])[::-1]]

    print("\n=== Trīs pārliecinošākās kļūdas ===")
    analyses = []
    for rank, index in enumerate(ranked[:3], start=1):
        actual = int(labels_array[index])
        result = int(predicted[index])
        evidence = top_error_evidence(model, texts[index])
        confidence_value = float(confidence[index])
        fragment = texts[index][:500].replace("\n", " ")
        explanation = (
            "Modelis balstās uz leksiskajiem svariem un nevar pilnībā uztvert "
            "sarkasma, ironijas, savā galīgā viedoklī pretrunīgu kontekstu."
        )
        print(
            f"{rank}. Patiesā={actual}, prognoze={result}, "
            f"pārliecība={confidence_value:.1%}"
        )
        print(f"   Teksts: {fragment}")
        print("   Svarīgākās pazīmes:")
        for feature, weight in evidence[:5]:
            print(f"     {feature}: {weight:+.3f}")
        print(f"   Iespējamais iemesls: {explanation}\n")
        analyses.append({
            "rank": rank,
            "index": int(index),
            "actual": actual,
            "predicted": result,
            "confidence": confidence_value,
            "evidence": [{"feature": name, "weight": weight} for name, weight in evidence],
            "fragment": fragment,
            "explanation": explanation,
        })

    html_lines = [
        "<html><head><meta charset='utf-8'><title>Top kļūdas</title>",
        "<style>body{font-family:Arial;max-width:900px;margin:auto}",
        ".error{border:1px solid #ddd;padding:12px;margin:12px 0}</style></head><body>",
        "<h1>Trīs pārliecinošākās testa kļūdas</h1>",
    ]
    for item in analyses:
        html_lines.append(
            f"<div class='error'><b>#{item['rank']}</b> "
            f"Patiesā: {item['actual']} | Prognoze: {item['predicted']} | "
            f"Pārliecība: {item['confidence']:.1%}"
            f"<p>{html.escape(item['fragment'])}</p>"
            f"<p>{html.escape(item['explanation'])}</p></div>"
        )
    html_lines.append("</body></html>")
    (OUTPUT_DIR / "top_errors.html").write_text(
        "\n".join(html_lines),
        encoding="utf-8",
    )
    return analyses


def highlight_review(model: Pipeline, text: str) -> str:
    vectorizer = model.named_steps["tfidf"]
    classifier = model.named_steps["classifier"]
    names = vectorizer.get_feature_names_out()
    coefficients = classifier.coef_[0]
    weights = {
        str(name): float(coefficient)
        for name, coefficient in zip(names, coefficients)
        if " " not in str(name)
    }
    parts = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?|[^A-Za-z]+", text)
    maximum = max((abs(value) for value in weights.values()), default=1.0)
    highlighted = []
    for part in parts:
        weight = weights.get(part.lower())
        if weight is None:
            highlighted.append(html.escape(part))
            continue
        intensity = min(1.0, abs(weight) / maximum)
        if weight > 0:
            background = f"rgba(80,180,80,{0.15 + 0.65 * intensity:.2f})"
        else:
            background = f"rgba(220,70,70,{0.15 + 0.65 * intensity:.2f})"
        highlighted.append(
            f'<span style="background:{background};padding:1px">{html.escape(part)}</span>'
        )
    return "".join(highlighted)


def interactive(model: Pipeline) -> None:
    print("\n=== Interaktīvā pārbaude ===")
    print("Ievadi atsauksmi angļu valodā (vai 'exit', lai izietu):")
    while True:
        try:
            text = input("> ").strip()
        except EOFError:
            break
        if text.lower() in {"exit", "quit", "q"}:
            break
        if not text:
            continue
        sentiment, confidence, scores = predict_review(model, text)
        print(
            f"Prognoze: {sentiment} | pārliecība: {confidence:.1%}"
        )
        print(
            f"Negatīva: {scores['negative']:.1%} | "
            f"Pozitīva: {scores['positive']:.1%}"
        )
        highlighted = highlight_review(model, text)
        print(f"Vārdu svaru HTML fragments: {highlighted}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="IMDB filmu atsauksmju sentimenta klasifikators",
    )
    parser.add_argument(
        "--no-interactive",
        action="store_true",
        help="Palaist apmācību un iziet bez konsoles ievades cikla",
    )
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    train_texts, train_labels, test_texts, test_labels = get_imdb_data()
    train_labels = np.asarray(train_labels)
    test_labels = np.asarray(test_labels)
    inspect_samples(train_texts, train_labels.tolist())

    cleaned_train = [clean_text(text) for text in train_texts]
    cleaned_test = [clean_text(text) for text in test_texts]

    fit_indices, validation_indices = train_test_split(
        np.arange(len(cleaned_train)),
        test_size=0.20,
        random_state=SEED,
        stratify=train_labels,
    )
    fit_texts = [cleaned_train[index] for index in fit_indices]
    validation_texts = [cleaned_train[index] for index in validation_indices]
    fit_labels = train_labels[fit_indices]
    validation_labels = train_labels[validation_indices]

    experiment_results = []
    print("\n=== Eksperimenti ===")
    for experiment in EXPERIMENTS:
        model = build_model(experiment)
        model.fit(fit_texts, fit_labels)
        metrics = evaluate(model, validation_texts, validation_labels)
        result = {
            "name": experiment["name"],
            "accuracy": metrics["accuracy"],
            "f1": metrics["f1"],
        }
        experiment_results.append(result)
        print(
            f"{experiment['name']:<18} "
            f"Accuracy={metrics['accuracy']:.4f} F1={metrics['f1']:.4f}"
        )

    save_experiment_plot(experiment_results)

    final_model = build_model(EXPERIMENTS[-1])
    final_model.fit(cleaned_train, train_labels)
    predicted = final_model.predict(cleaned_test)
    probabilities = final_model.predict_proba(cleaned_test)[:, 1]
    final_accuracy = float(accuracy_score(test_labels, predicted))
    final_f1 = float(f1_score(test_labels, predicted, zero_division=0))

    save_feature_plot(final_model)
    save_confusion_plot(test_labels.tolist(), predicted)
    save_confidence_plot(test_labels.tolist(), probabilities)
    save_length_plot(cleaned_test, test_labels.tolist(), predicted)
    save_roc_and_pr_plots(test_labels.tolist(), probabilities)
    top_errors = save_top_errors(
        final_model,
        cleaned_test,
        test_labels.tolist(),
        predicted,
        probabilities,
    )

    joblib.dump(final_model, MODEL_PATH, compress=3)
    results = {
        "seed": SEED,
        "train_count": len(cleaned_train),
        "test_count": len(cleaned_test),
        "experiments": experiment_results,
        "final": {
            "accuracy": final_accuracy,
            "f1": final_f1,
            "features": len(final_model.named_steps["tfidf"].vocabulary_),
            "classifier": "LogisticRegression",
        },
        "top_errors": top_errors,
    }
    RESULTS_PATH.write_text(
        json.dumps(results, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("\n=== Gala rezultāts ===")
    print(f"Testa Accuracy: {final_accuracy:.4%}")
    print(f"Testa F1-score: {final_f1:.4%}")
    print(f"Modelis: {MODEL_PATH}")
    print(f"Rezultāti: {RESULTS_PATH}")
    print(f"Grafiki: {OUTPUT_DIR}")

    if not args.no_interactive:
        interactive(final_model)


if __name__ == "__main__":
    main()