"""Verify the saved order and pending work independently of the printed trace."""
from contextlib import closing
import csv
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

import resolve as demo


class Resolution(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / 'trial.sqlite'
        demo.start(self.db)
        self.first = demo.read(self.db)
        self.rule = 'check-order-version'

    def saved(self):
        with closing(sqlite3.connect(self.db)) as db:
            return db.execute('SELECT * FROM work ORDER BY number').fetchall()

    def test_uses_south_and_north_from_original_deliveries(self):
        first, _, other, changed = demo.deliveries()
        self.assertEqual(self.saved(), [
            (1, 'F03', demo.encode(first[1]), 'order', 1),
            (2, 'F02', demo.encode(other[1]), 'review', 1)])
        self.assertEqual(self.first.owner, 'Facilities')
        self.assertEqual(self.first.order, 1)
        self.assertEqual(json.loads(self.first.proposal), changed[1])
        self.assertEqual(demo.site(self.first.proposal), 'North')
        self.assertIsNone(self.first.approved_from)

    def test_control_stale_approval_overwrites_west(self):
        demo.move_west(self.db)
        self.assertIn('at West', self.saved()[0][2])
        self.assertEqual(demo.approve(self.db, self.first, 'check-queue-only'), 'applied')
        self.assertIn('at North', self.saved()[0][2])
        self.assertEqual(demo.read(self.db).approved_from, 1)

    def test_stale_then_reloaded_then_retried(self):
        before = self.saved()
        demo.move_west(self.db)
        west = self.saved()
        self.assertIn('at West', west[0][2])
        self.assertEqual(demo.approve(self.db, self.first, self.rule), 'reload required')
        self.assertEqual(self.saved(), west)
        fresh = demo.read(self.db)
        self.assertIsNone(fresh.approved_from)
        self.assertEqual(fresh.version, 2)
        self.assertEqual(demo.approve(self.db, fresh, self.rule), 'applied')
        after = [(1, 'F03', self.first.proposal, 'order', 3), before[1]]
        self.assertEqual(self.saved(), after)
        for old in (fresh, self.first):
            self.assertEqual(demo.approve(self.db, old, self.rule), 'already closed')
            self.assertEqual(self.saved(), after)
            self.assertEqual(demo.read(self.db).approved_from, 2)

    def test_wrong_owner_proposal_or_order_leaves_both_records_alone(self):
        before = self.saved()
        for changes in (dict(order=2), dict(owner='Other'), dict(proposal=self.first.saved)):
            self.assertEqual(demo.approve(self.db, replace(self.first, **changes), self.rule),
                             'review changed')
            self.assertEqual(self.saved(), before)
            self.assertEqual(demo.read(self.db), self.first)

    def test_failed_queue_update_rolls_back_order(self):
        before = self.saved()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("""CREATE TRIGGER stop_close BEFORE UPDATE ON queue
                          BEGIN SELECT RAISE(ABORT, 'stop close'); END""")
        with self.assertRaisesRegex(sqlite3.IntegrityError, 'stop close'):
            demo.approve(self.db, self.first, self.rule)
        self.assertEqual(self.saved(), before)
        self.assertEqual(demo.read(self.db), self.first)

    def test_export_reproduces(self):
        with Path(__file__).with_name('observations.csv').open(newline='', encoding='utf-8') as f:
            header, *rows = csv.reader(f)
        self.assertEqual(header, list(demo.COLUMNS))
        self.assertEqual(len(rows), 12)
        self.assertEqual(rows, [['' if v is None else str(v) for v in row]
                                for row in demo.experiment()])
