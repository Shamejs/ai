"""Train and evaluate an IMDb review sentiment classifier."""
import html
import json
import random
import re
import sys
import time
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

MODEL_PATH = HERE / "model.joblib"
RESULTS_PATH = HERE / "results.json"
REPORT_DIR = HERE / "report"
SEED = 42
HTML_TAG = re.compile(r"<[^>]*>")
LINE_BREAK = re.compile(r"<br\s*/?>", re.IGNORECASE)
WHITESPACE = re.compile(r"\s+")
TUNED_C = (1, 3, 10, 30, 100)


EXPERIMENTS = [
    {"id": "E0", "name": "Neattīrīts teksts", "note": "Vārdi, LogReg", "raw": True,
     "vectorizer": {}, "classifier": "logreg"},
    {"id": "E1", "name": "Bāzes modelis", "note": "Attīrīts teksts, unigrammas",
     "vectorizer": {}, "classifier": "logreg"},
    {"id": "E2", "name": "+ bigrammas", "note": "Vārdi un vārdu pāri",
     "vectorizer": {"ngram_range": (1, 2)}, "classifier": "logreg"},
    {"id": "E3", "name": "20 000 pazīmes", "note": "Bigrammas, ierobežots vārdu krājums",
     "vectorizer": {"ngram_range": (1, 2), "max_features": 20000}, "classifier": "logreg"},
    {"id": "E4", "name": "min_df=3", "note": "Atmet ļoti retus vārdus",
     "vectorizer": {"ngram_range": (1, 2), "min_df": 3}, "classifier": "logreg"},
    {"id": "E5", "name": "Angļu stop-vārdi", "note": "Pārbauda stop-vārdu ietekmi",
     "vectorizer": {"ngram_range": (1, 2), "stop_words": "english"}, "classifier": "logreg"},
    {"id": "E6", "name": "Naive Bayes", "note": "Salīdzina klasifikatorus",
     "vectorizer": {"ngram_range": (1, 2)}, "classifier": "nb"},
    {"id": "E7", "name": "LinearSVC", "note": "Salīdzina klasifikatorus",
     "vectorizer": {"ngram_range": (1, 2)}, "classifier": "svc"},
    {"id": "E8", "name": "Pielāgota LogReg", "note": "Bigrammas, sublinear TF, min_df=2; C izvēlēts validācijā",
     "vectorizer": {"ngram_range": (1, 2), "sublinear_tf": True, "min_df": 2},
     "classifier": "logreg", "tuned": True},
]


def clean_text(text):
    """Remove HTML markup and excess spaces while preserving negation words."""
    text = html.unescape(str(text))
    text = LINE_BREAK.sub(" ", text)
    text = HTML_TAG.sub("", text)
    return WHITESPACE.sub(" ", text).strip().lower()


def make_model(vectorizer_options=None, classifier="logreg", c=1):
    vectorizer = TfidfVectorizer(**(vectorizer_options or {}))
    if classifier == "logreg":
        estimator = LogisticRegression(C=c, max_iter=2000, random_state=SEED)
    elif classifier == "nb":
        estimator = MultinomialNB()
    elif classifier == "svc":
        estimator = LinearSVC(random_state=SEED)
    else:
        raise ValueError(f"Unknown classifier: {classifier}")
    return make_pipeline(vectorizer, estimator)


def load_data():
    from load_data import get_imdb_data

    train_texts, train_labels, test_texts, test_labels = get_imdb_data()
    return train_texts, np.asarray(train_labels), test_texts, np.asarray(test_labels)


def show_samples(texts, labels, count=4):
    rng = random.Random(SEED)
    print("=== Nejauši izvēlētas treniņa atsauksmes ===")
    for index in rng.sample(range(len(texts)), min(count, len(texts))):
        sentiment = "pozitīva" if labels[index] == 1 else "negatīva"
        print(f"[{index}] {sentiment}")
        print(f"  Pirms: {texts[index][:180]!r}")
        print(f"  Pēc:   {clean_text(texts[index])[:180]!r}")


def score(model, texts, labels):
    prediction = model.predict(texts)
    return {
        "accuracy": float(accuracy_score(labels, prediction)),
        "f1": float(f1_score(labels, prediction, zero_division=0)),
    }


def tune_c(fit_texts, fit_labels, val_texts, val_labels, vectorizer_options):
    vectorizer = TfidfVectorizer(**vectorizer_options)
    fit_matrix = vectorizer.fit_transform(fit_texts)
    val_matrix = vectorizer.transform(val_texts)
    rows = []
    for c in TUNED_C:
        model = LogisticRegression(C=c, max_iter=2000, random_state=SEED)
        model.fit(fit_matrix, fit_labels)
        accuracy = float(accuracy_score(val_labels, model.predict(val_matrix)))
        rows.append({"C": c, "val_accuracy": accuracy})
        print(f"  C={c:<3} validācijas accuracy={accuracy:.4f}", flush=True)
    return rows


def run_experiments(fit_texts, fit_labels, val_texts, val_labels, raw_fit, raw_val, c_table):
    best_c = max(c_table, key=lambda row: row["val_accuracy"])["C"]
    records = []
    for experiment in EXPERIMENTS:
        x_fit = raw_fit if experiment.get("raw") else fit_texts
        x_val = raw_val if experiment.get("raw") else val_texts
        started = time.perf_counter()
        model = make_model(
            experiment["vectorizer"],
            experiment["classifier"],
            best_c if experiment.get("tuned") else 1,
        )
        model.fit(x_fit, fit_labels)
        metrics = score(model, x_val, val_labels)
        record = {
            "id": experiment["id"],
            "name": experiment["name"],
            "note": experiment["note"],
            "val_accuracy": metrics["accuracy"],
            "val_f1": metrics["f1"],
            "features": len(model[0].vocabulary_),
            "seconds": round(time.perf_counter() - started, 1),
            "classifier": experiment["classifier"],
            "vectorizer": experiment["vectorizer"],
            "C": best_c if experiment.get("tuned") else 1,
        }
        records.append(record)
        print(
            f"{record['id']} {record['name']:<22} "
            f"validācijas accuracy={record['val_accuracy']:.4f} "
            f"F1={record['val_f1']:.4f} ({record['seconds']} s)",
            flush=True,
        )
    return records, best_c


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    REPORT_DIR.mkdir(exist_ok=True)

    train_texts, train_labels, test_texts, test_labels = load_data()
    show_samples(train_texts, train_labels)
    cleaned_train = [clean_text(text) for text in train_texts]
    cleaned_test = [clean_text(text) for text in test_texts]

    indices = np.arange(len(train_texts))
    fit_idx, val_idx = train_test_split(
        indices, test_size=0.2, random_state=SEED, stratify=train_labels
    )
    fit_texts = [cleaned_train[i] for i in fit_idx]
    val_texts = [cleaned_train[i] for i in val_idx]
    fit_labels, val_labels = train_labels[fit_idx], train_labels[val_idx]

    tuned_experiment = next(item for item in EXPERIMENTS if item.get("tuned"))
    print("=== C parametra izvēle tikai validācijas datos ===")
    c_table = tune_c(
        fit_texts, fit_labels, val_texts, val_labels, tuned_experiment["vectorizer"]
    )
    records, best_c = run_experiments(
        fit_texts, fit_labels, val_texts, val_labels,
        [train_texts[i] for i in fit_idx], [train_texts[i] for i in val_idx], c_table
    )

    candidates = [
        row for row in records
        if row["classifier"] == "logreg" and row["id"] != "E0"
    ]
    best = max(candidates, key=lambda row: row["val_accuracy"])
    print(f"Labākais LogReg validācijā: {best['id']} ({best['name']})")

    final_model = make_model(best["vectorizer"], "logreg", best["C"])
    final_model.fit(cleaned_train, train_labels)
    test_prediction = final_model.predict(cleaned_test)
    test_probability = final_model.predict_proba(cleaned_test)[:, 1]
    final_metrics = {
        "accuracy": float(accuracy_score(test_labels, test_prediction)),
        "f1": float(f1_score(test_labels, test_prediction, zero_division=0)),
    }
    joblib.dump(final_model, MODEL_PATH, compress=3)
    results = {
        "seed": SEED,
        "train_count": len(train_texts),
        "test_count": len(test_texts),
        "fit_count": len(fit_idx),
        "validation_count": len(val_idx),
        "experiments": records,
        "c_table": c_table,
        "best_id": best["id"],
        "best_C": best_c,
        "final": {
            **final_metrics,
            "features": len(final_model[0].vocabulary_),
            "classifier": "LogisticRegression",
        },
    }
    RESULTS_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    from report import build_report

    build_report(
        final_model, records, test_texts, cleaned_test, test_labels,
        test_prediction, test_probability, results
    )
    print(
        f"Gala testa rezultāts: accuracy={final_metrics['accuracy']:.4f}, "
        f"F1={final_metrics['f1']:.4f}"
    )
    print(f"Atskaite: {REPORT_DIR / 'report.html'}")


if __name__ == "__main__":
    main()
