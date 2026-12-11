import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from IMBD import EXPERIMENTS, build_model, clean_text, predict_review


class ImdbSentimentTests(unittest.TestCase):
    def test_clean_text_removes_html_and_normalizes_whitespace(self):
        text = "<br /><br />  VERY&nbsp;Good! <i>Film</i> "
        self.assertEqual(clean_text(text), "very good! film")

    def test_experiments_include_bigrams_features_stopwords_and_classifier(self):
        names = [row["name"] for row in EXPERIMENTS]
        ngrams = {row["vectorizer"]["ngram_range"] for row in EXPERIMENTS}
        classifiers = {row["classifier"] for row in EXPERIMENTS}

        self.assertIn((1, 1), ngrams)
        self.assertIn((1, 2), ngrams)
        self.assertIn("Stopwords", names)
        self.assertIn("logistic", classifiers)
        self.assertIn("naive_bayes", classifiers)

    def test_predict_review_returns_scores(self):
        model = build_model(EXPERIMENTS[0])
        model.fit(
            ["great amazing excellent wonderful movie", "bad awful boring terrible movie"],
            [1, 0],
        )
        sentiment, confidence, scores = predict_review(
            model,
            "This was a great and wonderful movie.",
        )
        self.assertIn(sentiment, {"pozitīva (1)", "negatīva (0)"})
        self.assertGreaterEqual(confidence, 0.0)
        self.assertLessEqual(confidence, 1.0)
        self.assertAlmostEqual(scores["negative"] + scores["positive"], 1.0)


if __name__ == "__main__":
    unittest.main()
