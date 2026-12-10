"""Interactive check: type a review in English and see the prediction of the model.

    python imdb/zans_sulojevs/predict.py
    python imdb/zans_sulojevs/predict.py "This movie was not good at all."

Run imdb_sentiment.py first. It saves the model to model.joblib.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import joblib  # noqa: E402

from imdb_sentiment import MODEL_PATH, clean_text  # noqa: E402

_model = None


def predict(text):
    """Return (label, probability of the positive class) for one review."""
    global _model
    if _model is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError("Nav faila model.joblib. Vispirms palaid imdb_sentiment.py.")
        _model = joblib.load(MODEL_PATH)
    probability = float(_model.predict_proba([clean_text(text)])[0, 1])
    return int(probability >= 0.5), probability


def top_words(text, count=5):
    """Return the words of the text with the largest effect on the prediction."""
    from report import word_contributions
    cleaned = clean_text(text)
    totals = {}
    for start, end, value in word_contributions(_model, cleaned):
        word = cleaned[start:end]
        totals[word] = totals.get(word, 0.0) + value
    ranked = sorted(totals.items(), key=lambda item: abs(item[1]), reverse=True)
    return [(word, value) for word, value in ranked[:count] if abs(value) > 1e-9]


def describe(text):
    label, probability = predict(text)
    confidence = probability if label == 1 else 1 - probability
    name = "POZITĪVA" if label == 1 else "NEGATĪVA"
    lines = [f"Prognoze: {name} (pārliecība {confidence * 100:.1f} %, "
             f"P(pozitīva) = {probability:.3f})"]
    words = top_words(text)
    if words:
        lines.append("Svarīgākie vārdi: " + ", ".join(f"{word} ({value:+.2f})"
                                                      for word, value in words))
    return "\n".join(lines)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if len(sys.argv) > 1:
        print(describe(" ".join(sys.argv[1:])))
        return
    print("Ieraksti filmas atsauksmi angļu valodā. Tukša rinda beidz programmu.")
    while True:
        try:
            text = input("> ").strip()
        except EOFError:
            break
        if not text:
            break
        print(describe(text))


if __name__ == "__main__":
    main()
