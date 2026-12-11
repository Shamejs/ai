import unittest

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from sentiment import clean_text


class CleanTextTests(unittest.TestCase):
    def test_removes_html_decodes_entities_and_normalizes_whitespace(self):
        self.assertEqual(
            clean_text("<br /> GREAT&nbsp;movie<br><b>Really</b>!"),
            "great movie really!",
        )

    def test_preserves_negation(self):
        self.assertEqual(clean_text("NOT good, never funny."), "not good, never funny.")


class PredictionTests(unittest.TestCase):
    def test_small_model_learns_positive_and_negative_reviews(self):
        texts = [
            "wonderful excellent film",
            "great enjoyable movie",
            "awful boring film",
            "terrible dull movie",
        ]
        labels = [1, 1, 0, 0]
        model = make_pipeline(
            TfidfVectorizer(ngram_range=(1, 2)),
            LogisticRegression(random_state=42),
        ).fit([clean_text(text) for text in texts], labels)

        probability = model.predict_proba([clean_text("wonderful film")])[0, 1]
        self.assertGreater(probability, 0.5)


if __name__ == "__main__":
    unittest.main()
