"""IMDB review sentiment experiments, evaluation, and visual reports."""

import argparse
import html
import json
import random
import re
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from joblib import Memory
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC


RANDOM_SEED = 42
BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "imdb.parquet"
OUTPUT_DIR = BASE_DIR
MODEL_PATH = OUTPUT_DIR / "best_model.joblib"
STOP_WORDS = sorted(ENGLISH_STOP_WORDS.difference({"no", "not", "nor", "never"}))
PREVIOUS_ACCURACY = 0.9020
CLASSIFIER_NAMES = {
    "logistic": "Logistic Regression",
    "naive_bayes": "Multinomial Naive Bayes",
    "linear_svc": "LinearSVC",
}
VECTORIZER_MODES = ("word", "char", "word + char")


def clean_review(text):
    """Remove HTML markup and normalize whitespace and letter case."""
    text = html.unescape(str(text))
    text = re.sub(r"<[^>]*>", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def remove_training_leakage(train_texts, train_labels, test_texts):
    """Drop normalized train/test overlaps and duplicate train reviews."""
    test_set = set(test_texts)
    seen = {}
    clean_texts = []
    clean_labels = []
    overlap_count = 0
    duplicate_count = 0

    for text, label in zip(train_texts, train_labels):
        if text in test_set:
            overlap_count += 1
            continue
        if text in seen:
            if seen[text] != label:
                raise ValueError("A duplicate training review has conflicting labels.")
            duplicate_count += 1
            continue
        seen[text] = label
        clean_texts.append(text)
        clean_labels.append(label)

    if set(clean_texts).intersection(test_set):
        raise RuntimeError("Training/test text overlap remains after deduplication.")
    if overlap_count or duplicate_count:
        print(
            "Noplūdes pārbaude: izņemti "
            f"{overlap_count} train/test pārklājumi un {duplicate_count} "
            "train dublikāti; testa kopa nav mainīta."
        )
    return clean_texts, clean_labels


def load_reviews():
    """Read the cached dataset or download the canonical IMDb dataset."""
    if DATA_PATH.exists():
        frame = pd.read_parquet(DATA_PATH)
    else:
        from datasets import load_dataset

        dataset = load_dataset("stanfordnlp/imdb")
        train = pd.DataFrame(dataset["train"])
        train["split"] = "train"
        test = pd.DataFrame(dataset["test"])
        test["split"] = "test"
        frame = pd.concat([train, test], ignore_index=True)

    required_columns = {"split", "text", "label"}
    if not required_columns.issubset(frame.columns):
        missing = ", ".join(sorted(required_columns.difference(frame.columns)))
        raise ValueError(f"IMDb dataset is missing required columns: {missing}")
    if frame[["split", "text", "label"]].isna().any().any():
        raise ValueError("IMDb dataset contains missing split, text, or label values.")

    train = frame.loc[frame["split"] == "train"]
    test = frame.loc[frame["split"] == "test"]
    if train.empty or test.empty:
        raise ValueError("IMDb dataset must contain non-empty train and test splits.")

    train_texts = [clean_review(text) for text in train["text"]]
    train_labels = train["label"].astype(int).tolist()
    test_texts = [clean_review(text) for text in test["text"]]
    test_labels = test["label"].astype(int).tolist()
    if not set(train_labels + test_labels).issubset({0, 1}):
        raise ValueError("IMDb labels must be binary values 0 and 1.")

    train_texts, train_labels = remove_training_leakage(
        train_texts, train_labels, test_texts
    )
    return train_texts, train_labels, test_texts, test_labels


def inspect_training_samples(texts, labels, count=5):
    """Print a reproducible selection of cleaned training reviews."""
    sample_count = min(count, len(texts))
    indices = random.Random(RANDOM_SEED).sample(range(len(texts)), sample_count)
    print(f"\n=== {sample_count} nejauši treniņa piemēri ===")
    for index, (text, label) in enumerate(
        ((texts[i], labels[i]) for i in indices), start=1
    ):
        sentiment = "pozitīva (1)" if label == 1 else "negatīva (0)"
        excerpt = text[:300] + ("..." if len(text) > 300 else "")
        print(f"[{index}] {sentiment}: {excerpt}")


def build_classifier(classifier_name):
    if classifier_name == "logistic":
        return LogisticRegression(max_iter=2000, random_state=RANDOM_SEED)
    if classifier_name == "naive_bayes":
        return MultinomialNB()
    if classifier_name == "linear_svc":
        return LinearSVC(max_iter=5000, random_state=RANDOM_SEED)
    raise ValueError(f"Unsupported classifier: {classifier_name}")


def build_pipeline(classifier_name, memory=None):
    features = FeatureUnion(
        [
            (
                "word",
                TfidfVectorizer(
                    stop_words=STOP_WORDS,
                    sublinear_tf=True,
                ),
            ),
            (
                "char",
                TfidfVectorizer(
                    analyzer="char",
                    ngram_range=(3, 5),
                    min_df=2,
                    max_features=30000,
                    sublinear_tf=True,
                ),
            ),
        ]
    )
    return Pipeline(
        [
            ("features", features),
            ("classifier", build_classifier(classifier_name)),
        ],
        memory=memory,
    )


def feature_parameter_sets(mode):
    if mode == "word":
        return [
            {
                "features__word__ngram_range": [(1, 2)],
                "features__word__max_features": [20000],
                "features__word__min_df": [1],
                "features__char": ["drop"],
            },
            {
                "features__word__ngram_range": [(1, 3)],
                "features__word__max_features": [50000],
                "features__word__min_df": [2],
                "features__char": ["drop"],
            },
        ]
    if mode == "char":
        return [
            {
                "features__word": ["drop"],
                "features__char__max_features": [30000],
                "features__char__min_df": [2],
            },
            {
                "features__word": ["drop"],
                "features__char__max_features": [50000],
                "features__char__min_df": [3],
            },
        ]
    if mode == "word + char":
        return [
            {
                "features__word__ngram_range": [(1, 2)],
                "features__word__max_features": [20000],
                "features__word__min_df": [1],
                "features__char__max_features": [30000],
                "features__char__min_df": [2],
            },
            {
                "features__word__ngram_range": [(1, 3)],
                "features__word__max_features": [50000],
                "features__word__min_df": [2],
                "features__char__max_features": [50000],
                "features__char__min_df": [3],
            },
        ]
    raise ValueError(f"Unsupported vectorization mode: {mode}")


def make_parameter_distributions(mode, classifier_name):
    distributions = []
    for index, feature_params in enumerate(feature_parameter_sets(mode)):
        if classifier_name in {"logistic", "linear_svc"}:
            classifier_params = {"classifier__C": [0.5 if index == 0 else 3.0]}
        else:
            classifier_params = {
                "classifier__alpha": [0.1 if index == 0 else 1.0]
            }
        distributions.append({**feature_params, **classifier_params})
    return distributions


SCORING = {
    "accuracy": "accuracy",
    "precision": "precision",
    "recall": "recall",
    "f1": "f1",
    "roc_auc": "roc_auc",
}


def validation_metrics(cv_results, index):
    return {
        metric: float(cv_results[f"mean_test_{metric}"][index])
        for metric in SCORING
    }


def run_experiments(train_texts, train_labels, cv_splits=3, search_iterations=2):
    """Tune each classifier/vectorizer on training-only stratified CV."""
    with TemporaryDirectory(prefix="imdb_cv_") as cache_dir:
        return _run_experiments(
            train_texts,
            train_labels,
            cv_splits,
            search_iterations,
            Memory(location=cache_dir, verbose=0),
        )


def _run_experiments(
    train_texts, train_labels, cv_splits, search_iterations, feature_cache
):
    cv = StratifiedKFold(
        n_splits=cv_splits, shuffle=True, random_state=RANDOM_SEED
    )
    summaries = []
    candidate_rows = []

    for classifier_name in CLASSIFIER_NAMES:
        for mode in VECTORIZER_MODES:
            model_name = f"{CLASSIFIER_NAMES[classifier_name]} / {mode}"
            print(f"\nCV meklēšana: {model_name}")
            search = RandomizedSearchCV(
                estimator=build_pipeline(classifier_name, memory=feature_cache),
                param_distributions=make_parameter_distributions(
                    mode, classifier_name
                ),
                n_iter=search_iterations,
                scoring=SCORING,
                refit="f1",
                cv=cv,
                n_jobs=1,
                random_state=RANDOM_SEED,
                return_train_score=False,
                error_score="raise",
            )
            search.fit(train_texts, train_labels)
            best_index = int(search.best_index_)
            metrics = validation_metrics(search.cv_results_, best_index)
            summary = {
                "name": model_name,
                "classifier_name": classifier_name,
                "vectorization": mode,
                "pipeline": search.best_estimator_,
                "params": search.best_params_,
                "cv_metrics": metrics,
            }
            summaries.append(summary)

            for index, params in enumerate(search.cv_results_["params"]):
                row = {
                    "model": model_name,
                    "classifier": CLASSIFIER_NAMES[classifier_name],
                    "vectorization": mode,
                    "params": json.dumps(params, sort_keys=True, default=str),
                    "is_best_in_search": index == best_index,
                    "is_selected_model": False,
                    "test_accuracy": np.nan,
                    "test_precision": np.nan,
                    "test_recall": np.nan,
                    "test_f1": np.nan,
                    "test_roc_auc": np.nan,
                }
                row.update(validation_metrics(search.cv_results_, index))
                candidate_rows.append(row)

            print(
                f"  Labākie CV rādītāji: Accuracy={metrics['accuracy']:.4f}, "
                f"Precision={metrics['precision']:.4f}, "
                f"Recall={metrics['recall']:.4f}, F1={metrics['f1']:.4f}, "
                f"ROC-AUC={metrics['roc_auc']:.4f}"
            )

    best = max(
        summaries,
        key=lambda item: (
            item["cv_metrics"]["f1"],
            item["cv_metrics"]["accuracy"],
        ),
    )
    return summaries, best, candidate_rows


def get_feature_weights(classifier):
    if hasattr(classifier, "coef_"):
        return classifier.coef_[0]
    if hasattr(classifier, "feature_log_prob_"):
        return classifier.feature_log_prob_[1] - classifier.feature_log_prob_[0]
    raise TypeError("The selected classifier does not expose linear feature weights.")


def feature_contributions(feature_pipeline, text):
    feature_union = feature_pipeline.named_steps["features"]
    classifier = feature_pipeline.named_steps["classifier"]
    vector = feature_union.transform([clean_review(text)])
    weights = get_feature_weights(classifier)
    names = feature_union.get_feature_names_out()
    return names, vector.multiply(weights).toarray().ravel()


def feature_drivers(feature_pipeline, text, predicted, count=5):
    names, contributions = feature_contributions(feature_pipeline, text)
    direction = 1 if predicted == 1 else -1
    indices = [
        index
        for index in np.argsort(np.abs(contributions))[::-1]
        if contributions[index] * direction > 0
    ][:count]
    return [
        f"{names[index]} ({contributions[index]:+.3f})"
        for index in indices
    ]


def save_feature_importance(best):
    feature_union = best["feature_pipeline"].named_steps["features"]
    classifier = best["feature_pipeline"].named_steps["classifier"]
    feature_names = feature_union.get_feature_names_out()
    weights = get_feature_weights(classifier)
    negative_indices = np.argsort(weights)[:15]
    positive_indices = np.argsort(weights)[-15:]
    indices = np.concatenate((negative_indices, positive_indices))
    names = feature_names[indices]
    values = weights[indices]
    colors = ["#c74440" if value < 0 else "#2f9e44" for value in values]

    figure, axis = plt.subplots(figsize=(12, 9))
    axis.barh(names, values, color=colors)
    axis.axvline(0, color="black", linewidth=0.8)
    axis.set_title(f"Top 15 pazīmes katram sentimentam — {best['name']}")
    axis.set_xlabel("Pazīmes svars (negatīvs = 0, pozitīvs = 1)")
    axis.set_ylabel("Vārds vai rakstzīmju fragments")
    figure.tight_layout()
    path = OUTPUT_DIR / "feature_importance.png"
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return path


def save_confusion_matrix(test_labels, predictions):
    matrix = confusion_matrix(test_labels, predictions, labels=[0, 1])
    figure, axis = plt.subplots(figsize=(7, 6))
    display = ConfusionMatrixDisplay(
        confusion_matrix=matrix,
        display_labels=["Negatīva (0)", "Pozitīva (1)"],
    )
    display.plot(ax=axis, cmap="Blues", colorbar=False, values_format="d")
    axis.set_title("Labākā modeļa testa kopas kļūdu matrica")
    figure.tight_layout()
    path = OUTPUT_DIR / "confusion_matrix.png"
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return path


def save_experiment_chart(summaries):
    labels = [item["name"] for item in summaries]
    metric_names = ("accuracy", "f1", "precision", "recall")
    colors = ("#386cb0", "#f0027f", "#7fc97f", "#fdc086")
    positions = np.arange(len(labels))
    width = 0.19

    figure, axis = plt.subplots(figsize=(17, 8))
    for offset, (metric, color) in enumerate(zip(metric_names, colors)):
        values = [item["cv_metrics"][metric] for item in summaries]
        axis.bar(
            positions + (offset - 1.5) * width,
            values,
            width,
            label=metric.upper() if metric == "f1" else metric.capitalize(),
            color=color,
        )
    axis.set_xticks(positions)
    axis.set_xticklabels(labels, rotation=28, ha="right")
    axis.set_ylim(0, 1)
    axis.set_ylabel("3-fold cross-validation rezultāts")
    axis.set_title("Modeļu un vektorizācijas metožu salīdzinājums (CV)")
    axis.legend()
    axis.grid(axis="y", alpha=0.25)
    figure.tight_layout()
    path = OUTPUT_DIR / "experiment_comparison.png"
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return path


def save_roc_curve(test_labels, probabilities):
    false_positive_rate, true_positive_rate, _ = roc_curve(
        test_labels, probabilities
    )
    auc = roc_auc_score(test_labels, probabilities)
    figure, axis = plt.subplots(figsize=(7, 6))
    axis.plot(
        false_positive_rate,
        true_positive_rate,
        label=f"Labākais modelis (AUC = {auc:.4f})",
        color="#386cb0",
        linewidth=2,
    )
    axis.plot([0, 1], [0, 1], linestyle="--", color="gray", label="Nejauša minēšana")
    axis.set_xlabel("False Positive Rate")
    axis.set_ylabel("True Positive Rate")
    axis.set_title("Labākā modeļa ROC līkne (testa kopa)")
    axis.legend(loc="lower right")
    axis.grid(alpha=0.25)
    figure.tight_layout()
    path = OUTPUT_DIR / "roc_curve.png"
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return path


def review_error_cues(text):
    cues = []
    if re.search(r"\b(no|not|never|nor)\b", text):
        cues.append("nolieguma vārdi")
    if re.search(r"\b(but|although|however|yet|though)\b", text):
        cues.append("pretstatījuma vārdi")
    if re.search(
        r"\b(yeah right|as if|sure,|just what i needed|worst movie ever)\b",
        text,
    ):
        cues.append("iespējama ironija vai sarkasms")
    return cues or ["jāpārbauda plašāks konteksts un atzīmes atbilstība"]


def explain_review_error_cues(cues):
    explanations = {
        "nolieguma vārdi": (
            "Noliegums var mainīt blakus esošo vārdu nozīmi (piemēram, "
            "'not good'). Modelis var piešķirt svaru atsevišķiem vārdiem, "
            "nepietiekami uztverot nolieguma tvērumu."
        ),
        "pretstatījuma vārdi": (
            "Pēc pretstatījuma vārda (piemēram, 'but' vai 'although') "
            "bieži seko galvenais vērtējums. Modelis var kļūdaini uztvert "
            "otru teikuma daļu kā mazāk svarīgu."
        ),
        "iespējama ironija vai sarkasms": (
            "Vārdi var paust pretēju nozīmi to burtiskajam sentimentam. "
            "Noteikums atrod tikai iespējamu ironijas frāzi, nevis pierāda "
            "ironiju."
        ),
        "jāpārbauda plašāks konteksts un atzīmes atbilstība": (
            "Noteikumi nav atraduši konkrētu lingvistisku norādi. "
            "Jāpārbauda viss atsauksmes konteksts un tas, vai datu kopas "
            "atzīme atbilst atsauksmes saturam."
        ),
    }
    return " ".join(explanations[cue] for cue in cues)


def analyze_errors(best, test_texts, test_labels, probabilities):
    predictions = best["model"].predict(test_texts)
    confidence = np.maximum(1 - probabilities, probabilities)
    wrong_indices = np.flatnonzero(predictions != np.asarray(test_labels))
    error_rows = []
    for index in wrong_indices:
        predicted = int(predictions[index])
        review_cues = review_error_cues(test_texts[index])
        error_rows.append(
            {
                "text": test_texts[index],
                "true_label": int(test_labels[index]),
                "predicted_label": predicted,
                "confidence": float(confidence[index]),
                "confidence_type": (
                    "neskaidra kļūda" if confidence[index] < 0.60 else "pārliecinoša kļūda"
                ),
                "feature_drivers": "",
                "review_cues": "; ".join(review_cues),
                "review_cue_explanation": explain_review_error_cues(review_cues),
                "top_3_confidence_rank": "",
            }
        )
    errors = pd.DataFrame(
        error_rows,
        columns=[
            "text",
            "true_label",
            "predicted_label",
            "confidence",
            "confidence_type",
            "feature_drivers",
            "review_cues",
            "review_cue_explanation",
            "top_3_confidence_rank",
        ],
    )

    ambiguous_indices = np.flatnonzero(np.abs(probabilities - 0.5) <= 0.10)
    ambiguous = pd.DataFrame(
        [
            {
                "text": test_texts[index],
                "true_label": int(test_labels[index]),
                "predicted_label": int(predictions[index]),
                "confidence": float(confidence[index]),
                "is_misclassified": bool(
                    predictions[index] != test_labels[index]
                ),
            }
            for index in ambiguous_indices
        ],
        columns=[
            "text",
            "true_label",
            "predicted_label",
            "confidence",
            "is_misclassified",
        ],
    )
    ambiguous.to_csv(OUTPUT_DIR / "ambiguous_reviews.csv", index=False)

    if errors.empty:
        print("\nTesta kopā kļūdainu prognožu nav.")
    else:
        top_errors = errors.nlargest(3, "confidence")
        print("\n=== 3 pārliecinošākās kļūdainās prognozes ===")
        for rank, (_, row) in enumerate(top_errors.iterrows(), start=1):
            errors.loc[row.name, "top_3_confidence_rank"] = str(rank)
            print(
                f"\n[{rank}] Patiesā klase: {row['true_label']}; "
                f"prognoze: {row['predicted_label']}; "
                f"pārliecība: {row['confidence']:.1%} "
                f"({row['confidence_type']})"
            )
            errors.loc[
                row.name, "feature_drivers"
            ] = "; ".join(
                feature_drivers(
                    best["feature_pipeline"],
                    row["text"],
                    int(row["predicted_label"]),
                )
            )
            print(f"Teksts: {row['text'][:500]}...")
            print(f"Svarīgākās pazīmes: {errors.loc[row.name, 'feature_drivers'] or 'nav atrastas'}")
            print(f"Analīzes norādes: {row['review_cues']}")
            print(f"Iespējamais skaidrojums: {row['review_cue_explanation']}")
        print(
            "Piezīme: šie ir automātiski noteiktu teksta pazīmju iespējamie "
            "skaidrojumi, nevis pierādīti kļūdas cēloņi."
        )

    errors.to_csv(OUTPUT_DIR / "error_predictions.csv", index=False)
    print(
        f"\nKļūdainās prognozes: {len(errors)} (fails: "
        f"{OUTPUT_DIR / 'error_predictions.csv'})."
    )
    print(
        f"Neskaidras atsauksmes (P(1) no 0.40 līdz 0.60): {len(ambiguous)} "
        f"(fails: {OUTPUT_DIR / 'ambiguous_reviews.csv'})."
    )
    if not ambiguous.empty:
        print("Piemēri neskaidrajām atsauksmēm (pareizība norādīta atsevišķi):")
        closest = ambiguous.assign(
            distance=(ambiguous["confidence"] - 0.5).abs()
        ).nsmallest(3, "distance")
        for _, row in closest.iterrows():
            status = "kļūdaina" if row["is_misclassified"] else "pareiza"
            print(
                f"  {status}, pārliecība={row['confidence']:.1%}, "
                f"īstā={row['true_label']}, prognoze={row['predicted_label']}: "
                f"{row['text'][:180]}..."
            )
    return errors, ambiguous


def positive_class_probabilities(model, texts):
    if hasattr(model, "predict_proba"):
        return model.predict_proba(texts)[:, 1]
    if hasattr(model, "decision_function"):
        scores = model.decision_function(texts)
        return 1 / (1 + np.exp(-scores))
    raise TypeError("Model has neither predict_proba nor decision_function.")


def calculate_metrics(labels, predictions, probabilities):
    return {
        "accuracy": float(accuracy_score(labels, predictions)),
        "precision": float(precision_score(labels, predictions, zero_division=0)),
        "recall": float(recall_score(labels, predictions, zero_division=0)),
        "f1": float(f1_score(labels, predictions, zero_division=0)),
        "roc_auc": float(roc_auc_score(labels, probabilities)),
    }


def interactive_test(best):
    print("\nIevadi angļu valodas atsauksmi (tukša rinda beidz):")
    while True:
        try:
            review = input("> ").strip()
        except EOFError:
            break
        if not review:
            break
        cleaned = clean_review(review)
        prediction = int(best["model"].predict([cleaned])[0])
        probability = float(
            positive_class_probabilities(best["model"], [cleaned])[0]
        )
        confidence = probability if prediction == 1 else 1 - probability
        sentiment = "pozitīva" if prediction == 1 else "negatīva"
        print(
            f"Prognoze: {sentiment} ({prediction}), "
            f"pārliecība: {confidence:.1%}"
        )
        drivers = feature_drivers(
            best["feature_pipeline"], cleaned, prediction
        )
        print(f"Svarīgākās pazīmes prognozes virzienā: {', '.join(drivers) or 'nav'}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Apmāca, salīdzina un novērtē IMDb sentimenta modeļus."
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="pēc novērtēšanas ļauj ievadīt savas atsauksmes",
    )
    parser.add_argument(
        "--load-model",
        action="store_true",
        help="ielādē saglabāto modeli un izlaiž apmācību",
    )
    parser.add_argument(
        "--model-path",
        type=Path,
        default=MODEL_PATH,
        help="saglabātā modeļa ceļš",
    )
    parser.add_argument(
        "--cv-folds",
        type=int,
        choices=(3, 5),
        default=3,
        help="stratificētās cross-validation daļu skaits",
    )
    parser.add_argument(
        "--search-iterations",
        type=int,
        choices=(1, 2),
        default=2,
        help="RandomizedSearchCV konfigurāciju skaits katram modeļa/vektorizācijas pārim",
    )
    args = parser.parse_args(argv)

    if args.load_model:
        if not args.model_path.exists():
            raise FileNotFoundError(f"Saved model not found: {args.model_path}")
        best = joblib.load(args.model_path)
        print(f"Ielādēts modelis: {best['name']} ({args.model_path})")
        if "test_metrics" in best:
            print(
                "Saglabātā testa Accuracy: "
                f"{best['test_metrics']['accuracy']:.4f}"
            )
        if args.interactive:
            interactive_test(best)
        return

    train_texts, train_labels, test_texts, test_labels = load_reviews()
    print(
        f"Treniņam: {len(train_texts)}, testēšanai: {len(test_texts)} "
        "(0 = negatīva, 1 = pozitīva)"
    )
    inspect_training_samples(train_texts, train_labels)

    print(
        f"\n=== RandomizedSearchCV: {args.cv_folds}-fold, "
        "tikai uz treniņa datiem ==="
    )
    summaries, best_summary, candidate_rows = run_experiments(
        train_texts,
        train_labels,
        cv_splits=args.cv_folds,
        search_iterations=args.search_iterations,
    )
    best = {
        "name": best_summary["name"],
        "params": best_summary["params"],
        "cv_metrics": best_summary["cv_metrics"],
        "feature_pipeline": best_summary["pipeline"],
        "model": best_summary["pipeline"],
    }

    if isinstance(best_summary["pipeline"].named_steps["classifier"], LinearSVC):
        print("LinearSVC pārliecības kalibrēšana ar train-only CV...")
        calibration_cv = StratifiedKFold(
            n_splits=args.cv_folds, shuffle=True, random_state=RANDOM_SEED
        )
        calibrated = CalibratedClassifierCV(
            estimator=best_summary["pipeline"],
            method="sigmoid",
            cv=calibration_cv,
        )
        calibrated.fit(train_texts, train_labels)
        best["model"] = calibrated

    predictions = best["model"].predict(test_texts)
    probabilities = positive_class_probabilities(best["model"], test_texts)
    test_metrics = calculate_metrics(test_labels, predictions, probabilities)
    best["test_metrics"] = test_metrics

    selected_row = next(
        row
        for row in candidate_rows
        if row["model"] == best["name"] and row["is_best_in_search"]
    )
    selected_row["is_selected_model"] = True
    for metric, value in test_metrics.items():
        selected_row[f"test_{metric}"] = value
    results_path = OUTPUT_DIR / "experiment_results.csv"
    pd.DataFrame(candidate_rows).to_csv(results_path, index=False)

    charts = [
        save_feature_importance(best),
        save_confusion_matrix(test_labels, predictions),
        save_experiment_chart(summaries),
        save_roc_curve(test_labels, probabilities),
    ]
    errors, _ = analyze_errors(best, test_texts, test_labels, probabilities)

    print("\n=== Modeļu salīdzinājums: train-only cross-validation ===")
    for summary in sorted(
        summaries, key=lambda item: item["cv_metrics"]["f1"], reverse=True
    ):
        metrics = summary["cv_metrics"]
        print(
            f"{summary['name']}: Accuracy={metrics['accuracy']:.4f}, "
            f"Precision={metrics['precision']:.4f}, "
            f"Recall={metrics['recall']:.4f}, F1={metrics['f1']:.4f}, "
            f"ROC-AUC={metrics['roc_auc']:.4f}"
        )

    print(f"\nLabākais modelis (izvēlēts pēc CV F1): {best['name']}")
    print(f"Labākie hiperparametri: {json.dumps(best['params'], default=str)}")
    print(f"Validācijas rezultāti (CV): {best['cv_metrics']}")
    print(f"Gala testa rezultāti: {test_metrics}")
    delta = test_metrics["accuracy"] - PREVIOUS_ACCURACY
    print(
        f"Salīdzinājumā ar iepriekšējo 90.20% testa Accuracy: "
        f"{delta * 100:+.2f} procentpunkti."
    )
    print(
        "\nGala testa classification_report:\n"
        + classification_report(
            test_labels,
            predictions,
            labels=[0, 1],
            target_names=["Negatīva (0)", "Pozitīva (1)"],
            zero_division=0,
        )
    )
    print(f"Visu CV kandidātu rezultāti: {results_path}")
    print(f"Kļūdu analīzēti {len(errors)} kļūdaini testa piemēri.")
    for chart in charts:
        print(f"Grafiks saglabāts: {chart}")

    best["candidate_results"] = str(results_path)
    best["random_seed"] = RANDOM_SEED
    args.model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(best, args.model_path)
    print(f"Labākais modelis saglabāts: {args.model_path}")

    if args.interactive:
        interactive_test(best)


if __name__ == "__main__":
    main()
