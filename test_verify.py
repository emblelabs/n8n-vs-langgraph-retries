"""Regression tests for the offline ID scorer. Run python3 -B -m unittest."""
import unittest
from verify import evaluate, summary


class Verify(unittest.TestCase):
    def test_published_runs(self):
        self.assertEqual(len(summary()), 5)

    def test_order_can_change(self):
        self.assertEqual(evaluate([["F03", "F08"], [], [], ["F02"]], "persistent"), [])

    def test_dropping_every_later_message(self):
        self.assertEqual(evaluate([["F08", "F03"], [], [], []], "persistent"),
                         ["Batch 4 missing F02"])

    def test_same_count_wrong_ids(self):
        self.assertEqual(evaluate([["F08", "F08"], [], [], ["F03"]], "persistent"),
                         ["Batch 1 missing F03", "Batch 1 extra F08", "Batch 4 missing F02",
                          "Batch 4 extra F03"])

    def test_new_process_forgets_history(self):
        self.assertEqual(evaluate([["F08", "F03"], ["F08", "F03"], [], ["F02"]], "persistent"),
                         ["Batch 2 extra F03 F08"])

    def test_missing_or_malformed_batches(self):
        for rows in ([], [[], [], [], "F02"], [[], [], [], [None]], [[], [], []]):
            with self.assertRaises(ValueError):
                evaluate(rows, "persistent")
