import argparse
import html
import os
import pickle
import re
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    ConfusionMatrixDisplay,
    f1_score,
    precision_recall_curve,
    roc_auc_score,
    roc_curve,
)
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

from load_data import clean_text, get_imdb_data


OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
MODEL_PATH = os.path.join(OUTPUT_DIR, "sentiment_model.pkl")
LABEL_MEANINGS = "0 = Negative (bad) | 1 = Positive (good)"


def train_experiment(name, vectorizer_options, classifier):
    pipeline = Pipeline(
        [
            ("tfidf", TfidfVectorizer(**vectorizer_options)),
            ("classifier", classifier),
        ]
    )
    pipeline.fit(TRAIN_TEXTS, TRAIN_LABELS)
    predictions = pipeline.predict(TEST_TEXTS)
    return {
        "name": name,
        "pipeline": pipeline,
        "accuracy": accuracy_score(TEST_LABELS, predictions),
        "f1": f1_score(TEST_LABELS, predictions),
        "predictions": predictions,
    }


def plot_experiments(results):
    names = [result["name"] for result in results]
    accuracies = [result["accuracy"] for result in results]
    f1_scores = [result["f1"] for result in results]
    x = np.arange(len(names))
    width = 0.36

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.bar(x - width / 2, accuracies, width, label="Accuracy", color="#4C72B0")
    ax.bar(x + width / 2, f1_scores, width, label="F1-score", color="#55A868")
    ax.set_xticks(x, names, rotation=25, ha="right")
    ax.set_ylim(0.82, 0.93)
    ax.set_ylabel("Score")
    ax.set_title("IMDB sentiment model experiments")
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, "experiments.png"), dpi=180)
    plt.close(fig)


def plot_review_length(model):
    probabilities = model.predict_proba(TEST_TEXTS)[:, 1]
    predictions = model.predict(TEST_TEXTS)
    lengths = np.array([len(text.split()) for text in TEST_TEXTS])
    correct = predictions == np.asarray(TEST_LABELS)

    bins = [0, 100, 200, 400, 800, 5000]
    labels = ["<=100", "101-200", "201-400", "401-800", ">800"]
    accuracies = []
    counts = []
    for left, right in zip(bins[:-1], bins[1:]):
        mask = (lengths > left) & (lengths <= right)
        counts.append(int(mask.sum()))
        accuracies.append(float(correct[mask].mean()) if mask.any() else 0.0)

    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.bar(labels, accuracies, color="#4C72B0")
    ax.set_ylim(0.0, 1.0)
    ax.set_ylabel("Accuracy")
    ax.set_xlabel("Review length (words)")
    ax.set_title("Accuracy by review length")
    ax.grid(axis="y", alpha=0.25)
    for bar, count in zip(bars, counts):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.01,
                f"{count}", ha="center", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, "accuracy_by_length.png"), dpi=180)
    plt.close(fig)


def plot_confusion_matrix(model):
    predictions = model.predict(TEST_TEXTS)
    fig, ax = plt.subplots(figsize=(7, 6))
    ConfusionMatrixDisplay.from_predictions(
        TEST_LABELS,
        predictions,
        display_labels=["Negative (0)", "Positive (1)"],
        cmap="Blues",
        ax=ax,
        values_format="d",
    )
    ax.set_title("IMDB confusion matrix")
    fig.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, "confusion_matrix.png"), dpi=180)
    plt.close(fig)


def plot_feature_importance(model):
    vectorizer = model.named_steps["tfidf"]
    classifier = model.named_steps["classifier"]
    if not hasattr(classifier, "coef_"):
        print("Feature-importance plot requires a linear classifier.")
        return

    feature_names = np.asarray(vectorizer.get_feature_names_out())
    coefficients = classifier.coef_[0]
    top_positive = np.argsort(coefficients)[-15:][::-1]
    top_negative = np.argsort(coefficients)[:15]

    fig, axes = plt.subplots(1, 2, figsize=(14, 7))
    axes[0].barh(feature_names[top_positive][::-1], coefficients[top_positive][::-1], color="#55A868")
    axes[0].set_title("Top 15 positive features")
    axes[0].set_xlabel("Logistic regression coefficient")

    axes[1].barh(feature_names[top_negative], coefficients[top_negative], color="#C44E52")
    axes[1].set_title("Top 15 negative features")
    axes[1].set_xlabel("Logistic regression coefficient")

    fig.suptitle("Strongest sentiment features")
    fig.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, "feature_importance.png"), dpi=180)
    plt.close(fig)


def plot_diagnostics(model):
    probabilities = model.predict_proba(TEST_TEXTS)[:, 1]
    predictions = model.predict(TEST_TEXTS)
    correct = predictions == np.asarray(TEST_LABELS)
    confidence = np.where(predictions == 1, probabilities, 1 - probabilities)

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(confidence[correct], bins=20, range=(0.5, 1.0), alpha=0.7, label="Correct", color="#55A868")
    ax.hist(confidence[~correct], bins=20, range=(0.5, 1.0), alpha=0.8, label="Incorrect", color="#C44E52")
    ax.set_xlabel("Prediction confidence")
    ax.set_ylabel("Number of reviews")
    ax.set_title("Confidence distribution")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, "confidence_histogram.png"), dpi=180)
    plt.close(fig)

    fpr, tpr, _ = roc_curve(TEST_LABELS, probabilities)
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.plot(fpr, tpr, label=f"ROC (AUC={roc_auc_score(TEST_LABELS, probabilities):.3f})")
    ax.plot([0, 1], [0, 1], linestyle="--", color="gray")
    ax.set_xlabel("False positive rate")
    ax.set_ylabel("True positive rate")
    ax.set_title("ROC curve")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, "roc_curve.png"), dpi=180)
    plt.close(fig)

    precision, recall, _ = precision_recall_curve(TEST_LABELS, probabilities)
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.plot(recall, precision)
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title("Precision-recall curve")
    fig.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, "precision_recall_curve.png"), dpi=180)
    plt.close(fig)


def save_top_errors(model):
    probabilities = model.predict_proba(TEST_TEXTS)
    predictions = model.predict(TEST_TEXTS)
    labels = np.asarray(TEST_LABELS)
    confidence = probabilities[np.arange(len(probabilities)), predictions]
    wrong = np.flatnonzero(predictions != labels)
    ranked = wrong[np.argsort(confidence[wrong])[::-1]]

    lines = ["<html><head><meta charset='utf-8'><title>Top model errors</title>",
             "<style>body{font-family:Arial;max-width:900px;margin:auto}",
             ".error{border:1px solid #ddd;padding:12px;margin:12px 0}",
             ".neg{background:#ffb3b3}.pos{background:#b3e6b3}</style></head><body>",
             "<h1>Three most confident test errors</h1>",
             "<p><b>Label meanings:</b> 0 = Negative (bad) | 1 = Positive (good)</p>"]

    print("\nLabel meanings: 0 = Negative (bad) | 1 = Positive (good)")
    print("\nThree most confident errors:")
    for rank, index in enumerate(ranked[:3], start=1):
        actual = int(labels[index])
        predicted = int(predictions[index])
        confidence_value = confidence[index]
        fragment = TEST_TEXTS[index][:500].replace("\n", " ")
        print(
            f"{rank}. Actual={actual} ({'Negative' if actual == 0 else 'Positive'}), "
            f"Predicted={predicted} ({'Negative' if predicted == 0 else 'Positive'}), "
            f"confidence={confidence_value:.1%}\n{fragment}\n"
        )
        lines.append(
            f"<div class='error'><b>#{rank}</b> "
            f"Actual: {actual} ({'Negative' if actual == 0 else 'Positive'}) | "
            f"Predicted: {predicted} ({'Negative' if predicted == 0 else 'Positive'}) | "
            f"Confidence: {confidence_value:.1%}"
            f"<p>{html.escape(fragment)}</p></div>"
        )

    lines.append("</body></html>")
    with open(os.path.join(OUTPUT_DIR, "top_errors.html"), "w", encoding="utf-8") as file:
        file.write("\n".join(lines))


def highlight_review(model, text):
    vectorizer = model.named_steps["tfidf"]
    classifier = model.named_steps["classifier"]
    feature_names = vectorizer.get_feature_names_out()
    coefficients = classifier.coef_[0]

    weights = {}
    for name, coefficient in zip(feature_names, coefficients):
        if " " not in name:
            weights[name] = float(coefficient)

    parts = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?|[^A-Za-z]+", text)
    highlighted = []
    max_weight = max((abs(value) for value in weights.values()), default=1.0)
    for part in parts:
        key = part.lower()
        weight = weights.get(key)
        if weight is not None:
            intensity = min(1.0, abs(weight) / max_weight)
            red = int(255 - 100 * intensity)
            green = int(255 - 90 * intensity)
            if weight > 0:
                color = f"rgb(255,{green},{red - 40})"
            else:
                color = f"rgb({red},{green},180)"
            highlighted.append(
                f'<span style="background:{color};padding:2px;border-radius:3px">'
                f'{html.escape(part)}</span>'
            )
        else:
            highlighted.append(html.escape(part))
    return "".join(highlighted)


def save_highlighted_errors(model):
    probabilities = model.predict_proba(TEST_TEXTS)
    predictions = model.predict(TEST_TEXTS)
    labels = np.asarray(TEST_LABELS)
    wrong = np.flatnonzero(predictions != labels)
    confidence = probabilities[np.arange(len(probabilities)), predictions]
    ranked = wrong[np.argsort(confidence[wrong])[::-1]]

    parts = [
        "<html><head><meta charset='utf-8'><title>Highlighted prediction errors</title>",
        "<style>body{font-family:Arial;max-width:950px;margin:auto}.review{border:1px solid #ccc;padding:14px;margin:14px 0}.meta{color:#555}</style></head><body>",
        "<h1>Highlighted model errors</h1>",
        "<p>Green indicates words that support Positive (1); red indicates words that support Negative (0).</p>",
        "<p><b>Label meanings:</b> 0 = Negative (bad) | 1 = Positive (good)</p>",
    ]
    for rank, index in enumerate(ranked[:5], start=1):
        actual = int(labels[index])
        predicted = int(predictions[index])
        text = TEST_TEXTS[index][:1500]
        parts.append(
            f"<div class='review'><b>#{rank}</b>"
            f"<p class='meta'>Actual: {actual} ({'Negative' if actual == 0 else 'Positive'}) | "
            f"Predicted: {predicted} ({'Negative' if predicted == 0 else 'Positive'}) | "
            f"Confidence: {confidence[index]:.1%}</p>"
            f"<p>{highlight_review(model, text)}</p></div>"
        )
    parts.append("</body></html>")
    with open(os.path.join(OUTPUT_DIR, "highlighted_errors.html"), "w", encoding="utf-8") as file:
        file.write("\n".join(parts))


def save_experiment_csv(results):
    rows = [
        {
            "Experiment": result["name"],
            "Accuracy": round(result["accuracy"], 6),
            "F1_score": round(result["f1"], 6),
        }
        for result in results
    ]
    pd.DataFrame(rows).to_csv(
        os.path.join(OUTPUT_DIR, "experiment_results.csv"),
        index=False,
    )


def save_html_dashboard(results, model):
    probabilities = model.predict_proba(TEST_TEXTS)[:, 1]
    predictions = model.predict(TEST_TEXTS)
    accuracy = accuracy_score(TEST_LABELS, predictions)
    f1 = f1_score(TEST_LABELS, predictions)
    auc = roc_auc_score(TEST_LABELS, probabilities)
    best = max(results, key=lambda result: result["f1"])

    rows = "".join(
        f"<tr><td>{html.escape(result['name'])}</td>"
        f"<td>{result['accuracy']:.4f}</td><td>{result['f1']:.4f}</td></tr>"
        for result in results
    )
    dashboard = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>IMDB Sentiment Report</title>
<style>
body{{font-family:Arial,sans-serif;margin:24px;background:#f5f7fa;color:#222}}
.cards{{display:grid;grid-template-columns:repeat(4,minmax(160px,1fr));gap:12px}}
.card{{background:white;border-radius:10px;padding:16px;box-shadow:0 2px 8px #ccc}}
.card b{{display:block;font-size:28px;color:#294c7a}}
table{{border-collapse:collapse;width:100%;background:white}}
th,td{{border:1px solid #ddd;padding:8px;text-align:left}}
.gallery{{display:grid;grid-template-columns:repeat(2,minmax(300px,1fr));gap:16px}}
.gallery img{{width:100%;background:white;border:1px solid #ddd}}
</style></head><body>
<h1>IMDB Sentiment Classifier Report</h1>
<p><b>Label meanings:</b> 0 = Negative (bad) | 1 = Positive (good)</p>
<div class="cards">
<div class="card">Best model<b>{html.escape(best['name'])}</b></div>
<div class="card">Accuracy<b>{accuracy:.2%}</b></div>
<div class="card">F1-score<b>{f1:.2%}</b></div>
<div class="card">ROC-AUC<b>{auc:.4f}</b></div>
</div>
<h2>Experiments</h2>
<table><tr><th>Experiment</th><th>Accuracy</th><th>F1-score</th></tr>{rows}</table>
<h2>Graphical reports</h2>
<div class="gallery">
<img src="experiments.png" alt="Experiment comparison">
<img src="confusion_matrix.png" alt="Confusion matrix">
<img src="feature_importance.png" alt="Feature importance">
<img src="confidence_histogram.png" alt="Confidence histogram">
<img src="roc_curve.png" alt="ROC curve">
<img src="precision_recall_curve.png" alt="Precision recall curve">
<img src="accuracy_by_length.png" alt="Accuracy by review length">
</div>
<p><a href="top_errors.html">Top 3 raw error reviews</a> |
<a href="highlighted_errors.html">Highlighted error reviews</a></p>
</body></html>"""
    with open(os.path.join(OUTPUT_DIR, "report.html"), "w", encoding="utf-8") as file:
        file.write(dashboard)


def predict_review(model, review):
    cleaned = clean_text(review)
    probabilities = model.predict_proba([cleaned])[0]
    markers = re.findall(r"__(?:negative|positive)_[a-z0-9_]+__", cleaned)
    negative_count = sum(marker.startswith("__negative_") for marker in markers)
    positive_count = sum(marker.startswith("__positive_") for marker in markers)

    if negative_count > positive_count:
        probabilities = np.array([min(0.99, probabilities[0] + 0.10 * (negative_count - positive_count)),
                                  max(0.01, probabilities[1] - 0.10 * (negative_count - positive_count))])
    elif positive_count > negative_count:
        probabilities = np.array([max(0.01, probabilities[0] - 0.10 * (positive_count - negative_count)),
                                  min(0.99, probabilities[1] + 0.10 * (positive_count - negative_count))])

    probabilities /= probabilities.sum()
    predicted = int(probabilities.argmax())
    confidence = probabilities[predicted]
    label = "Positive (1)" if predicted == 1 else "Negative (0)"
    print(f"\nLabel meanings: {LABEL_MEANINGS}")
    print(f"\nPrediction: {label}")
    print(f"Confidence: {confidence:.1%}")
    print(f"Negative probability: {probabilities[0]:.1%}")
    print(f"Positive probability: {probabilities[1]:.1%}")
    if markers:
        print("Detected sentiment keywords:", ", ".join(sorted(set(markers))))


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    configs = [
        (
            "Baseline",
            {"ngram_range": (1, 1), "max_features": 20000, "min_df": 2},
            LogisticRegression(max_iter=1000),
        ),
        (
            "Bigrams",
            {"ngram_range": (1, 2), "max_features": 20000, "min_df": 2},
            LogisticRegression(max_iter=1000),
        ),
        (
            "Negation stopwords removed",
            {"ngram_range": (1, 2), "max_features": 50000, "min_df": 2,
             "stop_words": ["not", "no", "never"]},
            LogisticRegression(max_iter=1000),
        ),
        (
            "English stopwords",
            {"ngram_range": (1, 2), "max_features": 50000, "min_df": 2,
             "stop_words": "english"},
            LogisticRegression(max_iter=1000),
        ),
        (
            "Tuned + slang",
            {"ngram_range": (1, 2), "max_features": 50000, "min_df": 2,
             "sublinear_tf": True},
            LogisticRegression(max_iter=1000, C=4.0),
        ),
        (
            "Naive Bayes",
            {"ngram_range": (1, 2), "max_features": 50000, "min_df": 2,
             "sublinear_tf": True},
            MultinomialNB(),
        ),
    ]

    results = [
        train_experiment(name, vectorizer_options, classifier)
        for name, vectorizer_options, classifier in configs
    ]

    best = max(results, key=lambda result: result["f1"])
    model = best["pipeline"]
    predictions = model.predict(TEST_TEXTS)

    print(f"\nLabel meanings: {LABEL_MEANINGS}")
    print("\nExperiment results:")
    for result in results:
        print(
            f"{result['name']:20s} "
            f"accuracy={result['accuracy']:.4f} "
            f"f1={result['f1']:.4f}"
        )
    print(f"\nBest model: {best['name']}")
    print(classification_report(TEST_LABELS, predictions, target_names=["Negative", "Positive"]))

    with open(MODEL_PATH, "wb") as file:
        pickle.dump(model, file)

    plot_experiments(results)
    plot_confusion_matrix(model)
    plot_feature_importance(model)
    plot_diagnostics(model)
    plot_review_length(model)
    save_top_errors(model)
    save_highlighted_errors(model)
    save_experiment_csv(results)
    save_html_dashboard(results, model)

    print(f"\nModel saved to: {MODEL_PATH}")
    print(f"Graphs saved to: {OUTPUT_DIR}")


TRAIN_TEXTS = []
TRAIN_LABELS = []
TEST_TEXTS = []
TEST_LABELS = []


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train and test an IMDB sentiment classifier")
    parser.add_argument("--interactive", action="store_true", help="Enter reviews after training")
    args = parser.parse_args()

    TRAIN_TEXTS_RAW, TRAIN_LABELS_RAW, TEST_TEXTS_RAW, TEST_LABELS_RAW = get_imdb_data()
    TRAIN_TEXTS = [clean_text(text) for text in TRAIN_TEXTS_RAW]
    TEST_TEXTS = [clean_text(text) for text in TEST_TEXTS_RAW]
    TRAIN_LABELS = TRAIN_LABELS_RAW
    TEST_LABELS = TEST_LABELS_RAW

    main()

    if args.interactive:
        with open(MODEL_PATH, "rb") as file:
            trained_model = pickle.load(file)
        print("\nInteractive mode. Enter a review (or 'exit' to quit).")
        while True:
            review = input("\nReview: ").strip()
            if review.lower() in {"exit", "quit", "q"}:
                break
            if review:
                predict_review(trained_model, review)
