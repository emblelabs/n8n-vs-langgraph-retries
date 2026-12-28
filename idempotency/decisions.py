"""Exercise the saved decision, including retries from competing SQLite connections."""
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Barrier

from idempotency import APPROVAL, deliveries, deliver, inspect_saved, encode

HEADERS = ("policy", "stored", "retry", "message", "response", "receipt", "read_back", "rows")
LEGACY = "id-and-content"


def sequence():
    original = deliveries()[0][1]
    for policy in (LEGACY, APPROVAL):
        for stored in ("order", "review"):
            for retry in ("order", "review"):
                for message in ("same", "changed"):
                    item = original if message == "same" else deliveries()[-1][1]
                    with TemporaryDirectory() as tmp:
                        db = Path(tmp) / "ledger.sqlite"
                        deliver(db, policy, original, stored, lose_response=True)
                        reply, receipt = deliver(db, policy, item, retry)
                        saved = inspect_saved(db)
                        if saved != [(1, original["id"], encode(original), stored)]:
                            raise ValueError("The first write changed or a second row was added")
                        yield policy, stored, retry, message, reply, receipt, saved[0][3], len(saved)


def race(one, two):
    """Release two workers together. The first writer depends on scheduling."""
    start = Barrier(2, timeout=10)
    item = deliveries()[0][1]
    with TemporaryDirectory() as tmp:
        db = Path(tmp) / "ledger.sqlite"

        def worker(action):
            start.wait()
            return deliver(db, APPROVAL, item, action)

        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(worker, (one, two)))
        saved = inspect_saved(db)
    winner = replies.index(("created", 1))
    if saved != [(1, item["id"], encode(item), (one, two)[winner])]:
        raise ValueError("Unexpected saved operation")
    expected = ("replayed", 1) if one == two else ("conflict", None)
    if replies[1 - winner] != expected:
        raise ValueError("Unexpected second receipt")
    return saved[0][3], replies


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(HEADERS)
    writer.writerows(sequence())
    for actions in (("review", "review"), ("order", "order"), ("order", "review")):
        result, replies = race(*actions)
        print(*actions, "=>", replies, "saved", result, file=sys.stderr)
