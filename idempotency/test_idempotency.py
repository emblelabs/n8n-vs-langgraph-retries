import csv
import json
from pathlib import Path
import sqlite3
from contextlib import closing
from tempfile import TemporaryDirectory
import unittest

import idempotency as demo


class ReceiptTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=demo.ROOT)
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'test.sqlite'
        self.first, self.second, unused = json.loads(
            (demo.ROOT / 'fixtures' / 'control.json').read_bytes())
        self.policy = 'id-and-content'

    def test_same_id_different_subject_is_the_only_change(self):
        first, repeat, second, changed = demo.deliveries()
        self.assertEqual(first[1], repeat[1])
        self.assertEqual(first[1], self.first)
        self.assertEqual(second[1], self.second)
        self.assertEqual(self.first['employee_id'], self.second['employee_id'])
        self.assertEqual(self.first['employee_id'], 'E-101')
        self.assertIn('at South', self.first['message'])
        self.assertEqual(changed[1], dict(self.first, message=self.first['message'].replace(
            'at South', 'at North')))
        self.assertEqual([r[2] for r in (first, repeat, second, changed)],
                         ['order', 'order', 'review', 'review'])

    def test_lost_receipt_does_not_undo_order(self):
        for policy in demo.POLICIES:
            path = self.path.with_name(policy + '.sqlite')
            self.assertEqual(demo.deliver(path, policy, self.first, 'order', True), ('lost', None))
            with closing(sqlite3.connect(path)) as reader:
                number, key, body, decision = reader.execute('SELECT * FROM work').fetchone()
            self.assertEqual((number, key, json.loads(body), decision), (1, 'F03', self.first, 'order'))

    def test_reordering_fields_is_an_exact_retry(self):
        self.assertEqual(demo.deliver(self.path, self.policy, self.first, 'order'), ('created', 1))
        retry = dict(reversed(list(self.first.items())))
        self.assertEqual(demo.deliver(self.path, self.policy, retry, 'order'), ('replayed', 1))
        self.assertEqual(len(demo.inspect_saved(self.path)), 1)

    def test_conflict_cannot_overwrite_the_original(self):
        demo.deliver(self.path, self.policy, self.first, 'order')
        before = demo.inspect_saved(self.path)
        for change in [dict(message='Another location'), dict(employee_id='E-012')]:
            changed = dict(self.first, **change)
            self.assertEqual(demo.deliver(self.path, self.policy, changed, 'order'), ('conflict', None))
            self.assertEqual(demo.inspect_saved(self.path), before)
        self.assertEqual(demo.deliver(self.path, self.policy, self.first, 'order'), ('replayed', 1))

    def test_saved_outputs_and_every_policy(self):
        rows = list(demo.experiment())
        self.assertEqual(len(rows), 12)
        with (demo.ROOT / 'results.csv').open(newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            self.assertEqual(next(reader), list(demo.COLUMNS))
            self.assertEqual(list(reader), [['' if x is None else str(x) for x in r] for r in rows])
        for policy, first_retry, final, orders, reviews in [
            ('always-insert', ('created', 2), ('created', 4), '1-F03 | 2-F03', '3-F02 | 4-F03'),
            ('id-only', ('replayed', 1), ('replayed', 1), '1-F03', '2-F02'),
            ('id-and-content', ('replayed', 1), ('conflict', None), '1-F03', '2-F02')]:
            a, b, c, d = [row for row in rows if row[0] == policy]
            self.assertEqual(a[4:], ('lost', None, '1-F03', '', True))
            self.assertEqual(b[4:6], first_retry)
            self.assertEqual(b[6:8], (orders, ''))
            self.assertEqual(c[3:5], ('F02', 'created'))
            self.assertEqual(c[6:8], (orders, reviews.split(' | ')[0]))
            self.assertEqual(d[4:6], final)
            self.assertEqual(d[6:8], (orders, reviews))
            self.assertTrue(all(row[-1] for row in (a, b, c, d)))


if __name__ == '__main__':
    unittest.main()
