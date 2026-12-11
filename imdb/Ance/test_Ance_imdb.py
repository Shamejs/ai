import importlib.util
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).parent / "Ance_imdb.py"
SPEC = importlib.util.spec_from_file_location("ance_imdb", MODULE_PATH)
ance_imdb = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ance_imdb)


class ImdbModelTests(unittest.TestCase):
    def test_clean_review_removes_markup_and_normalizes_text(self):
        self.assertEqual(
            ance_imdb.clean_review("<br /> GOOD&nbsp;  movie "),
            "good movie",
        )

    def test_training_overlap_and_duplicates_are_removed(self):
        texts, labels = ance_imdb.remove_training_leakage(
            ["shared review", "train review", "train review"],
            [0, 1, 1],
            ["shared review"],
        )
        self.assertEqual(texts, ["train review"])
        self.assertEqual(labels, [1])

    def test_duplicate_training_text_with_conflicting_labels_fails(self):
        with self.assertRaises(ValueError):
            ance_imdb.remove_training_leakage(
                ["same review", "same review"],
                [0, 1],
                [],
            )

    def test_feature_search_covers_trigrams_chargrams_and_negations(self):
        pipeline = ance_imdb.build_pipeline("logistic")
        word, char = dict(pipeline.named_steps["features"].transformer_list).values()
        self.assertIn((1, 3), [
            params["features__word__ngram_range"][0]
            for params in ance_imdb.feature_parameter_sets("word")
        ])
        self.assertEqual(char.analyzer, "char")
        self.assertEqual(char.ngram_range, (3, 5))
        self.assertTrue(word.sublinear_tf)
        self.assertTrue(char.sublinear_tf)
        self.assertTrue({"not", "no", "never", "nor"}.isdisjoint(word.stop_words))
        c_values = [
            params["classifier__C"][0]
            for params in ance_imdb.make_parameter_distributions(
                "word", "logistic"
            )
        ]
        self.assertEqual(c_values, [0.5, 3.0])

    def test_all_requested_classifiers_are_available(self):
        self.assertIsInstance(
            ance_imdb.build_classifier("logistic"),
            ance_imdb.LogisticRegression,
        )
        self.assertIsInstance(
            ance_imdb.build_classifier("naive_bayes"),
            ance_imdb.MultinomialNB,
        )
        self.assertIsInstance(
            ance_imdb.build_classifier("linear_svc"),
            ance_imdb.LinearSVC,
        )

    def test_metrics_include_roc_auc(self):
        metrics = ance_imdb.calculate_metrics(
            [0, 0, 1, 1],
            [0, 1, 1, 1],
            [0.1, 0.4, 0.7, 0.9],
        )
        self.assertEqual(metrics["accuracy"], 0.75)
        self.assertEqual(metrics["precision"], 2 / 3)
        self.assertEqual(metrics["recall"], 1.0)
        self.assertIn("roc_auc", metrics)

    def test_error_cues_have_explanations(self):
        examples = [
            ("not good at all", "nolieguma vārdi"),
            ("although the ending was nice", "pretstatījuma vārdi"),
            ("yeah right, wonderful", "iespējama ironija vai sarkasms"),
            (
                "an ordinary film",
                "jāpārbauda plašāks konteksts un atzīmes atbilstība",
            ),
        ]
        for text, expected_cue in examples:
            with self.subTest(cue=expected_cue):
                cues = ance_imdb.review_error_cues(text)
                self.assertIn(expected_cue, cues)
                self.assertTrue(ance_imdb.explain_review_error_cues(cues))


if __name__ == "__main__":
    unittest.main()
