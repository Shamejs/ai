import unittest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from classifier import clean_text, predict_with_context


class ClassifierTests(unittest.TestCase):
    def test_clean_text_removes_html_and_normalizes_case(self):
        self.assertEqual(clean_text("<br /> GREAT&nbsp;movie<br><b>Really</b>!"),
                         "great movie really!")

    def test_negation_words_are_preserved(self):
        cleaned = clean_text("NOT good, never funny.")
        self.assertIn("not good", cleaned)
        self.assertIn("never funny", cleaned)

    def test_small_model_predicts_positive_review(self):
        texts = ["great wonderful film", "excellent amazing movie",
                 "awful boring film", "terrible dull movie"]
        labels = [1, 1, 0, 0]
        model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2)),
                              LogisticRegression(random_state=42)).fit(texts, labels)
        probability = model.predict_proba(["great wonderful film"])[0, 1]
        self.assertGreater(probability, 0.5)

    def test_explicit_rating_is_used_as_context(self):
        texts = ["good film", "bad film"]
        labels = [1, 0]
        model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2)),
                              LogisticRegression(random_state=42)).fit(texts, labels)
        result = predict_with_context(model, "I usually liked it. My rating is 1/10.")
        self.assertLess(result["probability"], 0.5)
        self.assertLess(result["rating"], 5.0)

    def test_contrast_clause_is_weighted_more_than_introduction(self):
        texts = ["great wonderful film excellent masterpiece",
                 "awful boring movie terrible waste"]
        labels = [1, 0]
        model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2)),
                              LogisticRegression(random_state=42)).fit(texts, labels)
        result = predict_with_context(
            model,
            "The first half was great but the ending was awful and boring.",
        )
        self.assertEqual(result["label"], 0)


if __name__ == "__main__":
    unittest.main()
