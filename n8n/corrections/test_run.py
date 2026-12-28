"""Exercise the branch checks and reject incorrect handoffs before accepting results."""
import copy
import json
import unittest
from pathlib import Path
import run


class Corrections(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads((Path(__file__).parent/'batches.json').read_text(encoding='utf-8'))

    def test_export_contains_the_six_recorded_batches(self):
        flow = run.workflow()
        self.assertIs(flow['active'], False)
        nodes = {node['name']: node for node in flow['nodes']}
        for node in nodes.values():
            self.assertNotIn('credentials', node)
            self.assertIn(node['type'], {'n8n-nodes-base.' + typ for typ in (
                'manualTrigger', 'set', 'splitOut', 'removeDuplicates', 'stickyNote', 'if', 'noOp')})
        source = json.loads(nodes['Fictional orders']['parameters']['jsonOutput'])
        self.assertEqual(source['batches'], [record['deliveries'] for record in self.rows])
        self.assertEqual(source['approved']['message'], self.rows[4]['review'][0]['saved'])

    def test_saved_correction_was_pending_from_south_to_north(self):
        rows = run.verify(self.rows)
        self.assertEqual(len(rows), 12)
        self.assertEqual(rows[2][3:7], ['applied', 'South', 'North', 'North'])
        self.assertEqual(rows[8][3:7], ['reload required', 'South', 'North', 'West'])
        self.assertEqual(rows[11][6:11], ['North', '3', 'Facilities', 'closed', '2'])

    def test_no_missing_extra_or_reordered_events(self):
        for bad in (self.rows[:-1], self.rows + self.rows[-1:], self.rows[::-1]):
            with self.assertRaises(ValueError):
                run.verify(bad)
        for i, row in enumerate(self.rows):
            for key, group in row.items():
                if isinstance(group, list):
                    altered = copy.deepcopy(self.rows)
                    altered[i][key] = group[:-1] if group else [{}]
                    with self.subTest(batch=i+1, branch=key), self.assertRaises(ValueError):
                        run.verify(altered)

    def test_review_cannot_be_missing_substituted_or_closed(self):
        for value in (None, {}, [], *[dict(self.rows[4]['review'][0], **{k:'wrong'})
                                     for k in self.rows[4]['review'][0]]):
            altered = copy.deepcopy(self.rows)
            altered[4]['review'] = [value]
            with self.assertRaises(ValueError):
                run.verify(altered)

    def test_new_content_must_reach_the_reviewer_even_if_ids_match(self):
        self.rows[4]['kept_content'] = self.rows[4]['seen_content']
        with self.assertRaises(ValueError):
            run.verify(self.rows)


if __name__ == '__main__':
    unittest.main()
