"""Rebuild the public Emble Labs retry tables from saved exchanges, offline."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Input and control are identical in the two folders. Pin both copies.
SOURCE = {
    **{engine + "/input.json": "4281e9c093d33334d4d428ab4e664b2a8a46546b73be1707d43026b3011fecc1"
       for engine in ("n8n", "langgraph")},
    **{engine + "/control.json": "0cbfe3f4915bdfb954c833fad21648054d915846b87dfe5909b9000fd1ae9856"
       for engine in ("n8n", "langgraph")},
    "n8n/workflow.json": "8cad69575a225c674e317dabb0d4c39abcdb096f21018b00818c793a81c3465f",
    "n8n/results.json": "77ca6e63e9f912897fbc0f8b281b803b10416ded6a4493119fdd3b12b8e1e13b",
    "n8n/retention.json": "eb7d3a0560ae9378b6e26ee74d7114bc8f7b9df47e458c89a860fabdb492e0c6",
    "langgraph/run.py": "eb06bbaa9a107ef21ac40d46fd2739ad0d673c49425546dc470ca90014f6690f",
    "langgraph/results.json": "f87e550a6ba411383776d79c2f76cfa4feff50571451f9bfd700b051e8f2872b",
    "langgraph/retention.json": "05908f320a56c931ce31007d33a5898ccb0df0746b9c3d22070f56ece332c6fe",
    "n8n/repeat_history.csv": "dda09f0c3247cc09b2fb6bbe2ca9d6286c7154f33fe9a5a0852daa7677f31119",
}
PUBLISHED = {
    "batches.csv": "813bbe79cd2b6e470af7ee55a70c2f6fc28380a797301ea697f3831b33bd86c0",
    "late.csv": "bd9a1181768d2b9ccb45d82ea40d08084b666f3a30b38e8f736094398db9f205",
    "repeat_history.csv": SOURCE["n8n/repeat_history.csv"],
}


def csv_bytes(header, rows):
    stream = StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(header.split())
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def batch_rows(engine, version, first, mixed, result):
    orders = [first, first, first[::-1], mixed]
    for policy, key in (("batch_only", "single_batch"), ("with_history", "persistent")):
        seen = set()
        for step, (batch, output) in enumerate(zip(orders, result[key], strict=True), 1):
            incoming = [row["id"] for row in batch]
            outgoing = [row["id"] for row in output]
            # Each distinct ID is due exactly once, when it first arrives.
            due = Counter(set(incoming) - seen)
            extra = (Counter(outgoing) - due).total()
            missing = (due - Counter(outgoing)).total()
            yield (engine, version, policy, step, " ".join(incoming), " ".join(outgoing) or "none",
                   len(incoming), len(outgoing), len(due), extra, missing)
            seen.update(incoming)


def late_rows(engine, version, trial):
    if engine == "n8n":
        runs = [(f"history_{case['history_size']}", case["runs"]) for case in trial["trials"]]
        incoming, outgoing = "sent", "kept"
    else:
        runs = [("same_thread", trial["same_thread"]["runs"]),
                ("new_thread", trial["new_thread_on_fourth"]["runs"])]
        incoming, outgoing = "input", "passed"
    for policy, records in runs:
        seen = set()
        for step, record in enumerate(records, 1):
            mid = record[incoming]
            count = len(record[outgoing])
            # The observer remembers the whole trial, including a thread switch.
            repeat = mid in seen
            yield (engine, version, policy, step, mid, count, int(repeat),
                   int(repeat and count > 0), int(not repeat and count == 0))
            seen.add(mid)


def rebuild(root=ROOT):
    saved = {}
    for name, digest in SOURCE.items():
        # Git may check out text as CRLF.
        data = (root / name).read_bytes().replace(b"\r\n", b"\n")
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"{name} differs from the recorded study")
        saved[name] = data

    batches, late = [], []
    for engine in ("n8n", "LangGraph"):
        folder = engine.lower() + "/"
        first, mixed, result, trial = (
            json.loads(saved[folder + key + ".json"])
            for key in ("input", "control", "results", "retention")
        )
        version = result["n8n"] if engine == "n8n" else result["packages"]["langgraph"]
        batches.extend(batch_rows(engine, version, first, mixed, result))
        late.extend(late_rows(engine, version, trial))

    tables = {
        "batches.csv": csv_bytes(
            "engine version policy batch input_ids output_ids input_count output_count new_count extra_copies missing_new",
            batches),
        "late.csv": csv_bytes(
            "engine version policy step input_id output_count repeat extra_copies missing_new", late),
        "repeat_history.csv": saved["n8n/repeat_history.csv"],
    }
    for name, data in tables.items():
        if sha256(data).hexdigest() != PUBLISHED[name]:
            raise ValueError(f"Rebuilt {name} differs from the published study")
    return tables


def compare(directory, tables):
    for name, expected in tables.items():
        file = directory / name
        if not file.is_file():
            raise ValueError(f"Missing table {name}")
        with file.open("rb") as stream:
            actual = stream.read(len(expected) + 1)
        if actual != expected:
            different = next((i for i, (a, b) in enumerate(zip(actual, expected)) if a != b),
                             min(len(actual), len(expected)))
            line = expected[:different].count(b"\n") + 1
            raise ValueError(f"{name} differs at line {line} including the header")


def write(directory, tables):
    directory.mkdir()  # Refuse to overwrite any existing folder.
    for name, data in tables.items():
        with (directory / name).open("xb") as stream:
            stream.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", type=Path, metavar="FOLDER", help="compare three unpacked CSVs byte for byte")
    mode.add_argument("--out", type=Path, metavar="NEW_FOLDER", help="write three CSVs into a new directory")
    args = parser.parse_args()
    tables = rebuild()
    if args.out:
        write(args.out, tables)
    if args.check or args.out:
        compare(args.check or args.out, tables)
    for name, data in tables.items():
        print(f"{name}  {len(data.splitlines()) - 1} rows  SHA-256 {sha256(data).hexdigest()}")
    print("Match for all three tables." if args.check or args.out else "Published digests match. No files written.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
