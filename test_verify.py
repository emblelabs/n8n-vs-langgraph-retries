"""Regression tests for the offline scorer. Run python3 -B -m unittest."""
from contextlib import redirect_stderr
from io import StringIO
import json
import unittest
from unittest.mock import Mock, patch
from verify import HERE, evaluate, evaluate_records, main, read_submission, summary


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


def saved(engine="n8n"):
    return json.loads((HERE / engine / "results.json").read_bytes())["persistent"]


class FullRecords(unittest.TestCase):
    def test_both_saved_runs_and_reordered_output(self):
        for engine in ("n8n", "langgraph"):
            rows = saved(engine)
            rows[0].reverse()
            self.assertEqual(evaluate_records(rows), [])

    def test_swapped_text_with_right_ids(self):
        rows = saved()
        rows[3][0]["message"] = rows[0][1]["message"]
        with self.assertRaisesRegex(ValueError, r"^Batch 4 F02 changed message\.$"):
            evaluate_records(rows)

    def test_id_multiplicity_by_batch(self):
        rows = saved()
        rows[0][0] = rows[0][1]
        rows[1] = rows[3]
        rows[3] = []
        self.assertEqual(evaluate_records(rows), [
            "Batch 1 missing F08", "Batch 1 extra F03",
            "Batch 2 extra F02", "Batch 4 missing F02"])

    def test_fields_and_values_are_exact_and_errors_are_redacted(self):
        for field, value in (("privateKey", "privateValue"), ("message", " "),
                             ("employee_id", "privateValue"), ("action", None),
                             ("id", "privateValue"), ("id", []), ("id", "")):
            with self.subTest(field=field, value=value):
                rows = saved()
                rows[3][0][field] = value
                with self.assertRaisesRegex(ValueError, "^Batch 4 ") as error:
                    evaluate_records(rows)
                self.assertNotIn("private", str(error.exception))
        for field in ("id", "employee_id", "message", "action"):
            rows = saved()
            del rows[0][0][field]
            with self.assertRaisesRegex(ValueError, "Batch 1 missing field " + field):
                evaluate_records(rows)

    def test_bad_shapes(self):
        for rows in (None, {}, [], saved()[:3], saved() + [[]], [[], [], {}, []],
                     [["F03"], [], [], []], [[], [None], [], []]):
            with self.assertRaises(ValueError):
                evaluate_records(rows)

    def test_duplicate_key_cannot_be_hidden_by_a_correct_last_value(self):
        text = json.dumps(saved()).replace('"id": "F02"', '"id": "private", "id": "F02"')
        data = read_submission(Mock(read_text=Mock(return_value=text)))
        with self.assertRaisesRegex(ValueError, r"^Batch 4 has a duplicate JSON field\.$"):
            evaluate_records(data)

    def test_malformed_or_missing_file(self):
        for text in ("", " ", "[private", "[" * 5000):
            with self.assertRaisesRegex(ValueError, "^Cannot read submission"):
                read_submission(Mock(read_text=Mock(return_value=text)))
        with self.assertRaisesRegex(ValueError, "^Cannot read submission"):
            read_submission(Mock(read_text=Mock(side_effect=OSError("private"))))

    def test_modes_are_mutually_exclusive(self):
        with patch("sys.argv", ["verify.py", "--records", "a", "--candidate", "b"]), \
             redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
            main()
        self.assertEqual(error.exception.code, 2)


class PublishedDemo(unittest.TestCase):
    def test_actual_packet_and_buyer_examples(self):
        from zipfile import ZipFile
        folder = HERE / "vendor-demo"
        with ZipFile(folder / "supplier.zip") as packet:
            self.assertCountEqual(packet.namelist(), ["start-here.pdf"] +
                                  [f"batch-{i}.json" for i in range(1, 5)])
            first = json.loads((HERE / "n8n/input.json").read_bytes())
            fourth = json.loads((HERE / "n8n/control.json").read_bytes())
            for i, batch in enumerate([first, first, first[::-1], fourth], 1):
                self.assertEqual(json.loads(packet.read(f"batch-{i}.json")), batch)
        kept = read_submission(folder / "kept.json")
        self.assertEqual(evaluate_records(kept), [])
        swapped = read_submission(folder / "swapped.json")
        with self.assertRaisesRegex(ValueError, "Batch 4 F02 changed message"):
            evaluate_records(swapped)
        swapped[3][0]["message"] = kept[3][0]["message"]
        self.assertEqual(kept, swapped)
