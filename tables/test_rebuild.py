"""Verify the worked examples independently and exercise the offline interface."""
import csv
from io import StringIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import rebuild


def rows(data):
    return list(csv.DictReader(StringIO(data.decode("utf-8"))))


class PublishedTables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = rebuild.rebuild()

    def test_checked_in_tables_match_export(self):
        for name in ("batches.csv", "late.csv"):
            data = (rebuild.ROOT / "tables" / name).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(data, self.files[name])

    def test_all_batches(self):
        expected = {
            "batch_only": [("F08 F03", 0), ("F08 F03", 2), ("F03 F08", 2), ("F03 F02", 1)],
            "with_history": [("F08 F03", 0), ("none", 0), ("none", 0), ("F02", 0)],
        }
        data = rows(self.files["batches.csv"])
        self.assertEqual(len(data), 16)
        for engine in ("n8n", "LangGraph"):
            for policy, sent in expected.items():
                batch = [r for r in data if r["engine"] == engine and r["policy"] == policy]
                self.assertEqual([(r["output_ids"], int(r["extra_copies"])) for r in batch], sent)
                self.assertEqual([int(r["new_count"]) for r in batch], [2, 0, 0, 1])
                self.assertEqual(sum(int(r["missing_new"]) for r in batch), 0)

    def test_late_and_middle_repeats(self):
        late = rows(self.files["late.csv"])
        self.assertEqual(len(late), 16)
        extra = [(r["policy"], r["step"], r["input_id"]) for r in late if int(r["extra_copies"])]
        self.assertEqual(extra, [("history_2", "4", "F03"), ("new_thread", "4", "F03")])
        middle = rows(self.files["repeat_history.csv"])
        self.assertEqual(len(middle), 13)
        self.assertEqual([r["history_output"] for r in middle if r["step"] in ("4", "5")],
                         ["discarded", "kept", "kept", "kept"])

    def test_changed_source_refused_and_git_line_endings_supported(self):
        with TemporaryDirectory() as tmp:
            repo = Path(tmp)
            for name in rebuild.SOURCE:
                file = repo / name
                file.parent.mkdir(exist_ok=True)
                file.write_bytes((rebuild.ROOT / name).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            self.assertEqual(rebuild.rebuild(repo), self.files)
            for name in rebuild.SOURCE:
                file = repo / name
                original = file.read_bytes()
                file.write_bytes(original + b" ")
                with self.assertRaisesRegex(ValueError, "differs from the recorded study"):
                    rebuild.rebuild(repo)
                file.write_bytes(original)

    def test_comparison_detects_changed_cells_missing_files_and_row_order(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "tables"
            rebuild.write(folder, self.files)
            checks = 0
            for name, original in self.files.items():
                file = folder / name
                file.unlink()
                with self.assertRaisesRegex(ValueError, "Missing table"):
                    rebuild.compare(folder, self.files)
                data = list(csv.reader(StringIO(original.decode())))
                for row in data[1:]:
                    for index, value in enumerate(row):
                        row[index] += "0"
                        file.write_bytes(rebuild.csv_bytes(" ".join(data[0]), data[1:]))
                        with self.assertRaisesRegex(ValueError, "differs at line"):
                            rebuild.compare(folder, self.files)
                        checks += 1
                        row[index] = value
                for changed in [data[:-1], data + [data[-1]], data[1:],
                                [data[0], data[2], data[1]] + data[3:]]:
                    file.write_bytes(rebuild.csv_bytes(" ".join(changed[0]), changed[1:]))
                    with self.assertRaisesRegex(ValueError, "differs at line"):
                        rebuild.compare(folder, self.files)
                file.write_bytes(original)
                rebuild.compare(folder, self.files)
            self.assertEqual(checks, 385)

    def test_commands_from_another_directory(self):
        with TemporaryDirectory() as tmp:
            def invoke(*args):
                return subprocess.run([sys.executable, "-B", "-O", rebuild.__file__, *args],
                                      cwd=tmp, capture_output=True, timeout=15)

            self.assertEqual(invoke().returncode, 0)
            self.assertEqual(list(Path(tmp).iterdir()), [])
            self.assertEqual(invoke("--out", "new").returncode, 0)
            self.assertEqual(invoke("--check", "new").returncode, 0)
            sample = Path(tmp) / "new" / "late.csv"
            sample.write_bytes(b"changed")
            self.assertNotEqual(invoke("--check", "new").returncode, 0)
            self.assertNotEqual(invoke("--out", "new").returncode, 0)
            self.assertNotEqual(invoke("--check", "new", "--out", "second").returncode, 0)
            self.assertFalse((Path(tmp) / "second").exists())
            self.assertEqual(sample.read_bytes(), b"changed")


if __name__ == "__main__":
    unittest.main()
