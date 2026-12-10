"""IMDB sentiment classifier: text cleaning, experiments, final model, graphic report.

    python imdb/zans_sulojevs/imdb_sentiment.py

The program trains all experiments, saves the final model to model.joblib,
writes results.json and builds report/report.html with its images.
Run predict.py after it to type your own review.
"""
import html
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import joblib  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import accuracy_score, f1_score  # noqa: E402
from sklearn.model_selection import train_test_split  # noqa: E402
from sklearn.naive_bayes import MultinomialNB  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.svm import LinearSVC  # noqa: E402

SEED = 42
MODEL_PATH = HERE / "model.joblib"
RESULTS_PATH = HERE / "results.json"
REPORT_DIR = HERE / "report"

TAG = re.compile(r"<[^>]+>")
SPACE = re.compile(r"\s+")


def clean_text(text):
    """Remove HTML tags and extra spaces, and change the text to lower case."""
    text = html.unescape(str(text))
    text = TAG.sub(" ", text)
    return SPACE.sub(" ", text).strip().lower()


def logreg(c=1.0):
    return LogisticRegression(C=c, max_iter=2000, random_state=SEED)


# Each experiment changes the vectorizer or the classifier.
# "base" names the experiment that it is compared with in the report.
EXPERIMENTS = [
    {"id": "E0", "title": "Bez attīrīšanas", "note": "neapstrādāts teksts, vārdi (1,1), LogReg",
     "raw": True, "vec": {}, "clf": lambda: logreg()},
    {"id": "E1", "title": "Bāzes modelis", "note": "attīrīts teksts, TF-IDF vārdi (1,1), LogReg",
     "vec": {}, "clf": lambda: logreg()},
    {"id": "E2", "title": "+ bigrammas", "note": "ngram_range=(1,2)",
     "vec": {"ngram_range": (1, 2)}, "clf": lambda: logreg()},
    {"id": "E3a", "title": "max_features=5000", "note": "(1,2), tikai 5000 biežākās pazīmes",
     "vec": {"ngram_range": (1, 2), "max_features": 5000}, "clf": lambda: logreg()},
    {"id": "E3b", "title": "max_features=20000", "note": "(1,2), 20 000 pazīmes",
     "vec": {"ngram_range": (1, 2), "max_features": 20000}, "clf": lambda: logreg()},
    {"id": "E3c", "title": "max_features=50000", "note": "(1,2), 50 000 pazīmes",
     "vec": {"ngram_range": (1, 2), "max_features": 50000}, "clf": lambda: logreg()},
    {"id": "E4", "title": "min_df=3", "note": "(1,2), bez vārdiem, kas ir mazāk nekā 3 atsauksmēs",
     "vec": {"ngram_range": (1, 2), "min_df": 3}, "clf": lambda: logreg()},
    {"id": "E5", "title": "stop_words=english", "note": "(1,2), bez stop-vārdiem (arī bez “not”)",
     "vec": {"ngram_range": (1, 2), "stop_words": "english"}, "clf": lambda: logreg()},
    {"id": "E6", "title": "Naive Bayes", "note": "(1,2), MultinomialNB",
     "vec": {"ngram_range": (1, 2)}, "clf": lambda: MultinomialNB()},
    {"id": "E7", "title": "LinearSVC", "note": "(1,2), LinearSVC",
     "vec": {"ngram_range": (1, 2)}, "clf": lambda: LinearSVC(random_state=SEED)},
    {"id": "E8", "title": "Pielāgots LogReg", "note": "(1,2), sublinear_tf, min_df=2, C izvēlēts validācijā",
     "vec": {"ngram_range": (1, 2), "sublinear_tf": True, "min_df": 2},
     "clf": lambda: logreg(TUNED["C"]), "tuned": True},
]
TUNED_C = (1.0, 3.0, 10.0, 30.0, 100.0)   # Values of C that the tuning step compares.
TUNED = {"C": 30.0}                       # main() replaces this with the best value.


def log(text):
    print(text, flush=True)


def load():
    """Load the data and give cleaned and raw texts with labels."""
    from load_data import get_imdb_data
    train_texts, train_labels, test_texts, test_labels = get_imdb_data()
    return (train_texts, np.array(train_labels), test_texts, np.array(test_labels))


def show_samples(texts, labels, count=4):
    """Print some random training reviews before and after cleaning (step 1)."""
    rng = np.random.default_rng(SEED)
    log("=== Nejauši treniņa ieraksti ===")
    for index in rng.choice(len(texts), count, replace=False):
        label = "pozitīva" if labels[index] == 1 else "negatīva"
        log(f"[{index}] {label}")
        log(f"   pirms: {texts[index][:140]!r}")
        log(f"   pēc:   {clean_text(texts[index])[:140]!r}")


def scores(model, texts, labels):
    predicted = model.predict(texts)
    return float(accuracy_score(labels, predicted)), float(f1_score(labels, predicted))


def run_experiments(data):
    """Train each experiment on 20 000 reviews. Measure on validation and on test."""
    records = []
    for config in EXPERIMENTS:
        key = "raw" if config.get("raw") else "clean"
        started = time.perf_counter()
        model = make_pipeline(TfidfVectorizer(**config["vec"]), config["clf"]())
        model.fit(data[key]["fit"], data["y_fit"])
        val_acc, val_f1 = scores(model, data[key]["val"], data["y_val"])
        test_acc, test_f1 = scores(model, data[key]["test"], data["y_test"])
        records.append({"id": config["id"], "title": config["title"], "note": config["note"],
                        "features": len(model[0].vocabulary_), "val_acc": val_acc,
                        "val_f1": val_f1, "test_acc": test_acc, "test_f1": test_f1,
                        "seconds": round(time.perf_counter() - started, 1),
                        "tuned": bool(config.get("tuned"))})
        log(f"{config['id']:<4} {config['title']:<22} pazīmes {records[-1]['features']:>8}  "
            f"validācija acc {val_acc:.4f} F1 {val_f1:.4f}   tests acc {test_acc:.4f} "
            f"F1 {test_f1:.4f}   ({records[-1]['seconds']} s)")
    return records


def tune_c(data, vec_options):
    """Compare values of C on the validation set. The test set is not used here."""
    vectorizer = TfidfVectorizer(**vec_options)
    x_fit = vectorizer.fit_transform(data["clean"]["fit"])
    x_val = vectorizer.transform(data["clean"]["val"])
    table = []
    for c in TUNED_C:
        model = logreg(c).fit(x_fit, data["y_fit"])
        table.append({"C": c, "val_acc": float(accuracy_score(data["y_val"], model.predict(x_val)))})
        log(f"     C={c:<6} validācija acc {table[-1]['val_acc']:.4f}")
    return table


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    REPORT_DIR.mkdir(exist_ok=True)
    train_texts, y_train, test_texts, y_test = load()
    show_samples(train_texts, y_train)

    log("Attīra tekstus ...")
    clean_train = [clean_text(text) for text in train_texts]
    clean_test = [clean_text(text) for text in test_texts]
    # 20 000 reviews fit the experiments, 5000 reviews select the model.
    indices = np.arange(len(train_texts))
    fit_idx, val_idx = train_test_split(indices, test_size=0.2, random_state=SEED,
                                        stratify=y_train)
    data = {
        "clean": {"fit": [clean_train[i] for i in fit_idx],
                  "val": [clean_train[i] for i in val_idx], "test": clean_test},
        "raw": {"fit": [train_texts[i] for i in fit_idx],
                "val": [train_texts[i] for i in val_idx], "test": test_texts},
        "y_fit": y_train[fit_idx], "y_val": y_train[val_idx], "y_test": y_test,
    }

    tuned_config = next(config for config in EXPERIMENTS if config.get("tuned"))
    log("=== C izvēle pielāgotajam modelim (tikai validācija) ===")
    c_table = tune_c(data, tuned_config["vec"])
    TUNED["C"] = max(c_table, key=lambda row: row["val_acc"])["C"]
    tuned_config["note"] = f"(1,2), sublinear_tf, min_df=2, C={TUNED['C']:g}"
    log("=== Eksperimenti (treniņš ar 20 000, validācija ar 5000 atsauksmēm) ===")
    records = run_experiments(data)

    # The final model must give probabilities and word weights, so it is a LogReg model.
    candidates = [r for r in records if r["id"] in ("E1", "E2", "E3a", "E3b", "E3c", "E4", "E5",
                                                    "E8")]
    best = max(candidates, key=lambda r: r["val_acc"])
    best_config = next(config for config in EXPERIMENTS if config["id"] == best["id"])
    log(f"Labākais LogReg modelis pēc validācijas: {best['id']} {best['title']}")

    log("=== Gala modelis: treniņš ar visām 25 000 atsauksmēm ===")
    final = make_pipeline(TfidfVectorizer(**best_config["vec"]), best_config["clf"]())
    final.fit(clean_train, y_train)
    final_acc, final_f1 = scores(final, clean_test, y_test)
    log(f"Gala modelis testā: accuracy {final_acc:.4f}, F1 {final_f1:.4f}")
    joblib.dump(final, MODEL_PATH, compress=3)

    results = {"seed": SEED, "experiments": records, "c_table": c_table, "best_id": best["id"],
               "final": {"test_acc": final_acc, "test_f1": final_f1,
                         "features": len(final[0].vocabulary_)}}
    RESULTS_PATH.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")

    import report
    report.build(final, test_texts, clean_test, y_test, results)


if __name__ == "__main__":
    main()
