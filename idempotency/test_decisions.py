import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import decisions
import idempotency as demo


class DecisionTest(unittest.TestCase):
    def test_both_directions_and_unchanged_retries(self):
        rows = list(decisions.sequence())
        self.assertEqual(len(set(r[:4] for r in rows)), 16)
        with Path(__file__).with_name("decisions.csv").open(encoding="utf-8", newline="") as source:
            table = csv.reader(source)
            self.assertEqual(next(table), list(decisions.HEADERS))
            self.assertEqual(list(table), [["" if v is None else str(v) for v in r] for r in rows])
        for policy, stored, retry, message, answer, receipt, observed, count in rows:
            self.assertEqual((observed, count), (stored, 1))
            replay = message == "same" and (policy == decisions.LEGACY or stored == retry)
            self.assertEqual((answer, receipt), ("replayed", 1) if replay else ("conflict", None))

    def test_conflict_does_not_replace_or_block_the_original(self):
        item = demo.deliveries()[0][1]
        with TemporaryDirectory() as tmp:
            db = Path(tmp) / "db"
            send = lambda body, action: demo.deliver(db, demo.APPROVAL, body, action)
            self.assertEqual(send(item, "review"), ("created", 1))
            for _ in range(2):
                self.assertEqual(send(item, "order"), ("conflict", None))
            self.assertEqual(send(dict(reversed(list(item.items()))), "review"), ("replayed", 1))
            self.assertEqual(send(dict(item, id="F99"), "order"), ("created", 2))
            self.assertEqual([row[3] for row in demo.inspect_saved(db)], ["review", "order"])
            with self.assertRaises(ValueError):
                send(item, "maybe")

    def test_two_connections(self):
        for first in ("order", "review"):
            for second in ("order", "review"):
                with self.subTest(first=first, second=second):
                    actual, answers = decisions.race(first, second)
                    self.assertIn(actual, (first, second))
                    self.assertCountEqual(answers, [("created", 1), ("replayed", 1)
                                          if first == second else ("conflict", None)])
