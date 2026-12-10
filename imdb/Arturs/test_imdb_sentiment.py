import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from imdb_sentiment import build_model, clean_text, EXPERIMENTS


class ImdbSentimentTests(unittest.TestCase):
    def test_preprocessing_removes_html_and_normalizes_whitespace(self):
        self.assertEqual(
            clean_text("<br /><br />  VERY&nbsp;Good! <i>Film</i> "),
            "very good! film",
        )

    def test_model_experiments_have_both_classifier_families(self):
        self.assertEqual(EXPERIMENTS[0]["vectorizer"]["ngram_range"], (1, 1))
        self.assertEqual(EXPERIMENTS[1]["vectorizer"]["ngram_range"], (1, 2))
        self.assertEqual({row["classifier"] for row in EXPERIMENTS}, {"logistic", "naive_bayes"})
        self.assertEqual(build_model(EXPERIMENTS[0]).steps[0][0], "tfidf")


if __name__ == "__main__":
    unittest.main()
