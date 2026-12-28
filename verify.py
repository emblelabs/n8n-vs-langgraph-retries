"""Check the two saved outputs locally or score a supplier's IDs or full records."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BATCHES = (("F08", "F03", "F03"), ("F08", "F03", "F03"),
           ("F03", "F03", "F08"), ("F03", "F02", "F02"))
KNOWN_IDS = {key for batch in BATCHES for key in batch}
EXPECTED = {
    "single_batch": (("F08", "F03"), ("F08", "F03"), ("F03", "F08"), ("F03", "F02")),
    "persistent": (("F08", "F03"), (), (), ("F02",)),
}
FIELDS = ("id", "employee_id", "message", "action")
DUPLICATE_FIELDS = object()


def check(ok, why):
    if not ok:
        raise ValueError(why)


def evaluate(actual, policy):
    check(len(actual) == 4, "Supply all four batches. Use an empty list for no output.")
    problems = []
    for batch, (got, target) in enumerate(zip(actual, EXPECTED[policy]), start=1):
        check(isinstance(got, list) and all(isinstance(key, str) for key in got),
              f"Batch {batch} needs a list of message IDs.")
        check(all(key in KNOWN_IDS for key in got),
              f"Batch {batch} contains an unknown id.")
        for label, delta in (("missing", Counter(target) - Counter(got)),
                             ("extra", Counter(got) - Counter(target))):
            if delta:
                problems.append(f"Batch {batch} {label} " + " ".join(sorted(delta.elements())))
    return problems


def read_run(engine):
    root = HERE / engine
    report = json.loads((root / "results.json").read_text(encoding="utf-8"))
    keys = ["input", "control"] + (["workflow"] if engine == "n8n" else [])
    for key in keys:
        data = (root / (key + ".json")).read_bytes()
        check(sha256(data).hexdigest() == report[key + "_sha256"], f"Changed {engine} {key}")
    first, last = (json.loads((root / name).read_bytes()) for name in ("input.json", "control.json"))
    payload = {}
    for batch, ids in zip((first, first, first[::-1], last), BATCHES):
        check(tuple(r["id"] for r in batch) == ids, "Wrong test input")
        for row in batch:
            check(set(row) == set(FIELDS), "Unexpected field")
            check(payload.setdefault(row["id"], row) == row, "One ID has two payloads")
    outputs = {}
    for policy in EXPECTED:
        accepted = report[policy]
        outputs[policy] = [[r["id"] for r in batch] for batch in accepted]
        problems = evaluate(outputs[policy], policy)
        check(not problems, engine + " " + policy + " " + ", ".join(problems))
        for batch in accepted:
            for r in batch:
                check(payload.get(r["id"]) == r, "Accepted payload differs from the input")
    return payload, outputs


def checked_runs():
    inputs, left = read_run("n8n")
    other, right = read_run("langgraph")
    check(inputs == other, "The two engines used different messages")
    return inputs, left, right


def summary():
    _, left, right = checked_runs()
    rows = [["batch", "input_ids", "n8n_batch_only", "langgraph_batch_only",
             "n8n_with_history", "langgraph_with_history"]]
    for i, batch in enumerate(BATCHES):
        rows.append([i+1, " ".join(batch)] + [" ".join(result[p][i]) or "none"
                     for p in EXPECTED for result in (left, right)])
    return rows


def unique_fields(pairs):
    # Flag duplicates before JSON decoding can silently keep the last value.
    row = dict(pairs)
    return row if len(row) == len(pairs) else DUPLICATE_FIELDS


def read_submission(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    except (OSError, ValueError, RecursionError):
        raise ValueError("Cannot read submission. Supply a valid UTF-8 JSON file.") from None


def evaluate_records(actual):
    check(isinstance(actual, list) and len(actual) == len(BATCHES),
          "Supply all four batches as an array of four arrays.")
    inputs, _, _ = checked_runs()
    ids = []
    for batch, rows in enumerate(actual, start=1):
        check(isinstance(rows, list), f"Batch {batch} needs a list of records.")
        ids.append([])
        for row in rows:
            check(row is not DUPLICATE_FIELDS, f"Batch {batch} has a duplicate JSON field.")
            check(isinstance(row, dict), f"Batch {batch} needs full record objects.")
            for field in FIELDS:
                check(field in row, f"Batch {batch} missing field {field}.")
            check(len(row) == len(FIELDS), f"Batch {batch} has an unexpected field.")
            key = row["id"]
            check(isinstance(key, str) and key in inputs, f"Batch {batch} contains an unknown id.")
            for field in FIELDS[1:]:
                check(row[field] == inputs[key][field], f"Batch {batch} {key} changed {field}.")
            ids[-1].append(key)
    return evaluate(ids, "persistent")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--candidate", type=Path, help="JSON with four lists of returned message IDs")
    mode.add_argument("--records", type=Path, help="JSON with four lists of full returned records")
    options = cli.parse_args()
    if options.records:
        errors = evaluate_records(read_submission(options.records))
        if errors:
            raise SystemExit("\n".join(errors))
        print("Output records and counts match all four batches. Check saved tickets separately.")
    elif options.candidate:
        data = read_submission(options.candidate)
        check(isinstance(data, list), "Use an array of four arrays.")
        errors = evaluate(data, "persistent")
        if errors:
            raise SystemExit("\n".join(errors))
        print("Output IDs and counts match all four batches. Check the resulting records separately.")
    else:
        import sys
        csv.writer(sys.stdout, lineterminator="\n").writerows(summary())


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, TypeError) as exc:
        raise SystemExit(str(exc))
