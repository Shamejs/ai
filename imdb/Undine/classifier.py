"""IMDb sentimenta klasifikatora apmācība, eksperimenti un prognozes."""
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
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score,
                             classification_report, f1_score, roc_auc_score,
                             roc_curve, precision_recall_curve)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

MODEL_PATH = HERE / "model.joblib"
RESULTS_PATH = HERE / "results.json"
OUTPUT_DIR = HERE / "output"
SEED = 42
TAG_RE = re.compile(r"<[^>]*>")
SPACE_RE = re.compile(r"\s+")


def clean_text(text):
    text = html.unescape(str(text))
    text = TAG_RE.sub(" ", text)
    text = SPACE_RE.sub(" ", text).strip().lower()
    return re.sub(r"\s+([,.!?;:])", r"\1", text)


def load_data():
    from load_data import get_imdb_data
    train_text, train_label, test_text, test_label = get_imdb_data()
    return ([clean_text(x) for x in train_text], np.asarray(train_label),
            [clean_text(x) for x in test_text], np.asarray(test_label))


def show_samples(texts, labels, count=5):
    rng = random.Random(SEED)
    print("=== 5 nejauši treniņa piemēri ===")
    for i in rng.sample(range(len(texts)), min(count, len(texts))):
        sentiment = "pozitīva (1)" if labels[i] == 1 else "negatīva (0)"
        print(f"{sentiment}: {texts[i][:300]}{'...' if len(texts[i]) > 300 else ''}")


def make_model(vectorizer_options=None, classifier="logreg", c=1.0):
    if classifier == "nb":
        estimate = MultinomialNB()
    else:
        estimate = LogisticRegression(C=c, max_iter=2000, random_state=SEED)
    return make_pipeline(TfidfVectorizer(**(vectorizer_options or {})), estimate)


def score(model, texts, labels):
    predicted = model.predict(texts)
    return accuracy_score(labels, predicted), f1_score(labels, predicted)


def run_experiments():
    train_text, train_label, test_text, test_label = load_data()
    show_samples(train_text, train_label)

    fit_idx, val_idx = train_test_split(
        np.arange(len(train_text)), test_size=0.2, random_state=SEED,
        stratify=train_label
    )
    fit_text = [train_text[i] for i in fit_idx]
    fit_label = train_label[fit_idx]
    val_text = [train_text[i] for i in val_idx]
    val_label = train_label[val_idx]

    experiments = [
        ("Baseline", {"ngram_range": (1, 1), "max_features": 20000, "min_df": 2}, "logreg", 1.0),
        ("Bigrams", {"ngram_range": (1, 2), "max_features": 20000, "min_df": 2}, "logreg", 1.0),
        ("Retie vārdi", {"ngram_range": (1, 2), "max_features": 5000, "min_df": 3}, "logreg", 1.0),
        ("English stopwords", {"ngram_range": (1, 2), "max_features": 20000, "min_df": 2, "stop_words": "english"}, "logreg", 1.0),
        ("Tuned Logistic", {"ngram_range": (1, 2), "max_features": 50000, "min_df": 2, "sublinear_tf": True}, "logreg", 4.0),
        ("Naive Bayes", {"ngram_range": (1, 2), "max_features": 50000, "min_df": 2, "sublinear_tf": True}, "nb", 1.0),
    ]

    records = []
    print("\n=== Eksperimenti uz validācijas kopu ===")
    for name, vectorizer, classifier, c in experiments:
        model = make_model(vectorizer, classifier, c)
        model.fit(fit_text, fit_label)
        accuracy, f1 = score(model, val_text, val_label)
        records.append({"name": name, "accuracy": float(accuracy), "f1": float(f1),
                        "classifier": classifier, "vectorizer": vectorizer,
                        "C": c})
        print(f"{name:<22} Accuracy={accuracy:.4f}  F1={f1:.4f}")

    best = max(records, key=lambda row: row["f1"])
    best_model = make_model(best["vectorizer"], best["classifier"], best["C"])
    best_model.fit(train_text, train_label)
    predicted = best_model.predict(test_text)
    final_accuracy = accuracy_score(test_label, predicted)
    final_f1 = f1_score(test_label, predicted)

    if hasattr(best_model[-1], "predict_proba"):
        probability = best_model.predict_proba(test_text)[:, 1]
    else:
        probability = best_model.decision_function(test_text)

    print(f"\nLabākais eksperiments: {best['name']}")
    print(f"Testa Accuracy={final_accuracy:.4f}  F1={final_f1:.4f}")
    print(classification_report(test_label, predicted, target_names=["Negative 0", "Positive 1"]))

    joblib.dump(best_model, MODEL_PATH, compress=3)
    results = {"seed": SEED, "train_count": len(train_text), "test_count": len(test_text),
               "experiments": records, "best": best["name"],
               "test": {"accuracy": float(final_accuracy), "f1": float(final_f1),
                        "roc_auc": float(roc_auc_score(test_label, probability))}}
    RESULTS_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    build_visualizations(records, best_model, test_text, test_label, predicted, probability)
    save_top_errors(best_model, test_text, test_label, predicted, probability)
    build_report(records, best["name"], final_accuracy, final_f1, probability, test_label)


def build_visualizations(records, model, texts, labels, predicted, probability):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    names = [r["name"] for r in records]
    x = np.arange(len(names)); width = 0.36
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.bar(x-width/2, [r["accuracy"] for r in records], width, label="Accuracy", color="#4C72B0")
    ax.bar(x+width/2, [r["f1"] for r in records], width, label="F1", color="#55A868")
    ax.set_xticks(x, names, rotation=25, ha="right"); ax.set_ylim(0.82, 0.93)
    ax.set_ylabel("Score"); ax.set_title("IMDB eksperimentu salīdzinājums"); ax.legend()
    fig.tight_layout(); fig.savefig(OUTPUT_DIR / "experiments.png", dpi=180); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 6))
    ConfusionMatrixDisplay.from_predictions(labels, predicted,
        display_labels=["Negative 0", "Positive 1"], cmap="Blues", ax=ax)
    ax.set_title("Kļūdu matrica")
    fig.tight_layout(); fig.savefig(OUTPUT_DIR / "confusion_matrix.png", dpi=180); plt.close(fig)

    vectorizer = model[0]; classifier = model[-1]
    if hasattr(classifier, "coef_"):
        feature_names = np.asarray(vectorizer.get_feature_names_out())
        coeff = classifier.coef_[0]
        pos_idx = np.argsort(coeff)[-15:][::-1]
        neg_idx = np.argsort(coeff)[:15]
        fig, axes = plt.subplots(1, 2, figsize=(14, 7))
        axes[0].barh(feature_names[pos_idx][::-1], coeff[pos_idx][::-1], color="#55A868")
        axes[0].set_title("15 pozitīvākie vārdi/frāzes")
        axes[1].barh(feature_names[neg_idx], coeff[neg_idx], color="#C44E52")
        axes[1].set_title("15 negatīvākie vārdi/frāzes")
        fig.suptitle("TF-IDF modeļa svarīgākās pazīmes")
        fig.tight_layout(); fig.savefig(OUTPUT_DIR / "feature_importance.png", dpi=180); plt.close(fig)

    correct = predicted == labels
    confidence = np.where(predicted == 1, probability, 1-probability)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(confidence[correct], bins=20, range=(0.5, 1), alpha=.7, label="Pareizi", color="#55A868")
    ax.hist(confidence[~correct], bins=20, range=(0.5, 1), alpha=.8, label="Kļūdaini", color="#C44E52")
    ax.set_xlabel("Prognozes pārliecība"); ax.set_ylabel("Atsauksmju skaits")
    ax.set_title("Modeļa pārliecības sadalījums"); ax.legend()
    fig.tight_layout(); fig.savefig(OUTPUT_DIR / "confidence.png", dpi=180); plt.close(fig)

    if np.unique(labels).size == 2:
        fpr, tpr, _ = roc_curve(labels, probability)
        precision, recall, _ = precision_recall_curve(labels, probability)
        fig, ax = plt.subplots(1, 2, figsize=(13, 5))
        ax[0].plot(fpr, tpr); ax[0].plot([0,1],[0,1],'--',color='gray')
        ax[0].set_title(f"ROC (AUC={roc_auc_score(labels, probability):.3f})")
        ax[0].set_xlabel("False positive rate"); ax[0].set_ylabel("True positive rate")
        ax[1].plot(recall, precision); ax[1].set_title("Precision-Recall līkne")
        ax[1].set_xlabel("Recall"); ax[1].set_ylabel("Precision")
        fig.tight_layout(); fig.savefig(OUTPUT_DIR / "diagnostics.png", dpi=180); plt.close(fig)


def save_top_errors(model, texts, labels, predicted, probability):
    confidence = np.where(predicted == 1, probability, 1-probability)
    wrong = np.flatnonzero(predicted != labels)
    ranked = wrong[np.argsort(confidence[wrong])[::-1]]
    parts = ["<html><head><meta charset='utf-8'><title>Top kļūdas</title>",
             "<style>body{font-family:Arial;max-width:900px;margin:auto}.error{border:1px solid #ddd;padding:12px;margin:12px 0}</style></head><body>",
             "<h1>Trīs pārliecinātākās kļūdas</h1>"]
    print("\n=== Trīs pārliecinātākās testa kļūdas ===")
    for rank, i in enumerate(ranked[:3], 1):
        actual = int(labels[i]); guessed = int(predicted[i]); conf = confidence[i]
        fragment = texts[i][:700].replace("\n", " ")
        print(f"{rank}. Faktiski={actual}, prognoze={guessed}, pārliecība={conf:.1%}\n{fragment}\n")
        parts.append(f"<div class='error'><b>{rank}. Faktiski {actual}, prognoze {guessed}, pārliecība {conf:.1%}</b><p>{html.escape(fragment)}</p></div>")
    parts.append("</body></html>")
    (OUTPUT_DIR / "top_errors.html").write_text("\n".join(parts), encoding="utf-8")


def build_report(records, best_name, accuracy, f1, probability, labels):
    auc = roc_auc_score(labels, probability)
    rows = "".join(f"<tr><td>{html.escape(r['name'])}</td><td>{r['accuracy']:.4%}</td><td>{r['f1']:.4%}</td></tr>" for r in records)
    dashboard = f"""<!doctype html><html><head><meta charset='utf-8'><title>Undines IMDB report</title>
<style>body{{font-family:Arial;margin:24px;background:#f5f7fa}}.cards{{display:flex;gap:12px}}.card{{background:white;padding:16px;border-radius:8px;box-shadow:0 2px 6px #ccc}}table{{border-collapse:collapse;background:white}}td,th{{border:1px solid #ddd;padding:8px}}.gallery{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}img{{width:100%;border:1px solid #ddd}}</style></head><body>
<h1>IMDB sentimenta klasifikators</h1><p>0 = negatīva | 1 = pozitīva</p>
<div class='cards'><div class='card'>Labākais modelis<br><b>{html.escape(best_name)}</b></div><div class='card'>Accuracy<br><b>{accuracy:.2%}</b></div><div class='card'>F1<br><b>{f1:.2%}</b></div><div class='card'>ROC-AUC<br><b>{auc:.4f}</b></div></div>
<h2>Eksperimenti</h2><table><tr><th>Eksperiments</th><th>Accuracy</th><th>F1</th></tr>{rows}</table>
<h2>Grafiki</h2><div class='gallery'><img src='experiments.png'><img src='confusion_matrix.png'><img src='feature_importance.png'><img src='confidence.png'><img src='diagnostics.png'></div>
<p><a href='top_errors.html'>Trīs pārliecinātākās kļūdas</a></p></body></html>"""
    (OUTPUT_DIR / "report.html").write_text(dashboard, encoding="utf-8")


def describe(text):
    model = joblib.load(MODEL_PATH)
    result = predict_with_context(model, text)
    name = "POZITĪVA (1)" if result["label"] else "NEGATĪVA (0)"
    print(f"Prognoze: {name}; pārliecība: {result['confidence']:.1%}")
    print(f"P(pozitīva)= {result['probability']:.1%}; vērtējums= {result['rating']:.1f}/10")


def predict_with_context(model, text):
    """Combine the TF-IDF model with sentence context rather than single-word counts."""
    cleaned = clean_text(text)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if s.strip()] or [cleaned]
    weighted_sum = 0.0
    weight_sum = 0.0
    sentence_details = []

    negations = ("not", "never", "no", "hardly", "barely", "didn't", "don't", "doesn't", "isn't")
    positive = ("excellent", "brilliant", "amazing", "wonderful", "great", "masterpiece", "love", "loved", "favorite", "perfect", "recommend")
    negative = ("terrible", "awful", "horrible", "boring", "dull", "worst", "waste", "hate", "hated", "pointless", "disappointing")
    contrast_markers = ("but", "however", "although", "yet", "unfortunately")

    for index, sentence in enumerate(sentences):
        probability = float(model.predict_proba([sentence])[0, 1])
        words = sentence.split()

        if any(re.search(rf"\b{re.escape(word)}\b", sentence) for word in negations):
            probability = (probability * 0.68) + (0.32 * (1.0 - probability))

        has_positive = any(re.search(rf"\b{re.escape(word)}\b", sentence) for word in positive)
        has_negative = any(re.search(rf"\b{re.escape(word)}\b", sentence) for word in negative)
        if has_positive and has_negative:
            positive_count = sum(bool(re.search(rf"\b{re.escape(word)}\b", sentence)) for word in positive)
            negative_count = sum(bool(re.search(rf"\b{re.escape(word)}\b", sentence)) for word in negative)
            probability = 0.5 + (positive_count - negative_count) * 0.08

        weight = 1.25 if index == len(sentences) - 1 else (0.95 if index == 0 else 1.0)
        if any(marker in words for marker in contrast_markers):
            weight *= 1.35
            parts = re.split(r"\b(?:but|however|although|yet|unfortunately)\b", sentence, maxsplit=1)
            if len(parts) == 2:
                clause_probability = float(model.predict_proba([clean_text(parts[1])])[0, 1])
                probability = (probability * 0.35) + (clause_probability * 0.65)

        sarcasm = re.search(r"\b(yeah right|as if|what a (great|masterpiece)|supposed to be)\b", sentence)
        if sarcasm:
            probability = min(probability, 0.38)

        weighted_sum += probability * weight
        weight_sum += weight
        sentence_details.append({"text": sentence[:140], "probability": round(probability, 4), "weight": round(weight, 2)})

    probability = weighted_sum / weight_sum

    rating_match = re.search(r"(?:rated?|rating|score)\s*(?:is\s*)?(10|[0-9](?:\.\d)?)(?:\s*/\s*10)?", cleaned)
    if not rating_match:
        rating_match = re.search(r"\b([0-9]|10)(?:\.\d)?\s*/\s*10\b", cleaned)
    if rating_match:
        try:
            explicit_rating = float(rating_match.group(1))
            explicit_probability = (explicit_rating - 1.0) / 9.0
            probability = probability * 0.55 + explicit_probability * 0.45
            sentence_details.append({"text": f"Explicit rating: {explicit_rating}/10", "probability": round(explicit_probability, 4), "weight": 0.45})
        except ValueError:
            pass

    probability = max(0.02, min(0.98, probability))
    label = int(probability >= 0.5)
    confidence = probability if label else 1 - probability
    return {
        "probability": probability,
        "label": label,
        "confidence": confidence,
        "rating": round(1.0 + 9.0 * probability, 1),
        "sentences": sentence_details,
    }


def main():
    run_experiments()
    print(f"\nModeļa fails: {MODEL_PATH}")
    print(f"Atskaites mape: {OUTPUT_DIR}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "predict":
        if len(sys.argv) > 2:
            describe(" ".join(sys.argv[2:]))
        else:
            print("Izmantošana: python classifier.py predict \"atsauksmes teksts\"")
    elif len(sys.argv) > 1 and sys.argv[1] == "interactive":
        print("Ieraksti atsauksmi; tukša rinda beidz.")
        while True:
            text = input("Atsauksme: ").strip()
            if not text:
                break
            describe(text)
    else:
        main()
