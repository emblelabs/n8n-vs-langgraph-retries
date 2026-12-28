"""Check simultaneous deliveries against the one row committed in each fresh ledger."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Barrier

from idempotency import APPROVAL, deliver, deliveries, inspect_saved, encode


def trial(path, pool, workers, mode):
    first, _, _, last = deliveries()
    gate = Barrier(workers, timeout=10)
    requests = []
    for i in range(workers):
        message = last[1] if mode == "change-message" and i % 2 else first[1]
        if i % 3:
            message = dict(reversed(list(message.items())))
        review = mode == "review" or (mode == "change-action" and i % 2)
        requests.append((message, "review" if review else "order"))

    def send(operation):
        gate.wait()
        return deliver(path, APPROVAL, *operation)

    results = list(pool.map(send, requests))
    if results.count(("created", 1)) != 1:
        raise ValueError("Expected one creation")
    winner = results.index(("created", 1))
    original = requests[winner]
    expected = [(1, "F03", encode(original[0]), original[1])]
    if inspect_saved(path) != expected:
        raise ValueError("Saved record does not match the winning request")
    for worker, (operation, answer) in enumerate(zip(requests, results)):
        if worker == winner:
            continue
        if answer != (("replayed", 1) if operation == original else ("conflict", None)):
            raise ValueError("Receipt did not match the saved action and message")
    if deliver(path, APPROVAL, *original) != ("replayed", 1) or inspect_saved(path) != expected:
        raise ValueError("The winning request did not replay cleanly")
    return Counter(answer for answer, _ in results)


def run():
    for size in (2, 8):
        with ThreadPoolExecutor(max_workers=size) as pool:
            for mode in ("order", "review", "change-action", "change-message"):
                counts = Counter()
                for _ in range(12):
                    with TemporaryDirectory() as tmp:
                        counts.update(trial(Path(tmp) / "batch.db", pool, size, mode))
                yield size, mode, 12, size * 12, counts["created"], counts["replayed"], counts["conflict"]


if __name__ == "__main__":
    output = csv.writer(sys.stdout, lineterminator="\n")
    output.writerow(["workers", "scenario", "trials", "submissions", "created", "replayed", "conflict"])
    output.writerows(run())
