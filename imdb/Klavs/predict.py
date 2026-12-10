"""Interactive IMDb review sentiment prediction.

Run sentiment.py once first to train and save model.joblib.
"""
import sys

import joblib

from sentiment import MODEL_PATH, clean_text

_model = None


def load_model():
    global _model
    if _model is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError("Nav modeļa. Vispirms palaid: python imdb/Klavs/sentiment.py")
        _model = joblib.load(MODEL_PATH)
    return _model


def predict(text):
    model = load_model()
    probability = float(model.predict_proba([clean_text(text)])[0, 1])
    return int(probability >= 0.5), probability


def describe(text):
    model = load_model()
    label, probability = predict(text)
    confidence = probability if label else 1 - probability
    name = "POZITĪVA" if label else "NEGATĪVA"
    output = [
        f"Prognoze: {name} (pārliecība {confidence:.1%}; P(pozitīva)={probability:.3f})"
    ]
    matrix = model[0].transform([clean_text(text)])
    coefficients = model[-1].coef_[0]
    terms = model[0].get_feature_names_out()
    contributions = [
        (terms[index], matrix[0, index] * coefficients[index])
        for index in matrix[0].indices
    ]
    top = sorted(contributions, key=lambda item: abs(item[1]), reverse=True)[:5]
    if top:
        output.append(
            "Ietekmīgākie vārdi/frāzes: "
            + ", ".join(f"{term} ({weight:+.2f})" for term, weight in top)
        )
    return "\n".join(output)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if len(sys.argv) > 1:
        print(describe(" ".join(sys.argv[1:])))
        return
    print("Ieraksti atsauksmi angļu valodā; tukša rinda beidz programmu.")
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
