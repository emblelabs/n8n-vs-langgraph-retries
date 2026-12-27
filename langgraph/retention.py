"""Carry one message through four sequential LangGraph processes, switching the final thread in the second trial."""
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

SOURCE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
import run

FIRST = run.CONFIG["configurable"]["thread_id"]
SECOND = "second-inbox"
ORDER = ["F03", "F08", "F02", "F03"]


def worker(thread):
    # The original node, checkpointer and Python rule are unchanged.
    run.CONFIG["configurable"]["thread_id"] = thread
    row = json.load(sys.stdin)
    outcome = run.execute("persistent", [row])
    if outcome["accepted"] not in ([], [row]):
        raise ValueError("The output changed the message.")
    return {"thread": thread, "input": row["id"], "before": outcome["before"],
            "passed": [r["id"] for r in outcome["accepted"]], "after": outcome["after"]}


def trial(rows, last):
    from langgraph.checkpoint.sqlite import SqliteSaver
    with TemporaryDirectory(prefix="inbox-") as root:
        env = {k: os.environ[k] for k in ("PATH", "SystemRoot") if k in os.environ}
        env.update(HOME=root, TMPDIR=root, LANGSMITH_TRACING="false")
        observations = []
        for message, thread in zip(ORDER, [FIRST, FIRST, FIRST, last]):
            proc = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                                   str(SOURCE), thread], input=json.dumps(rows[message]),
                                  text=True, stdout=subprocess.PIPE, cwd=root, env=env,
                                  timeout=60, check=True)
            observations.append(json.loads(proc.stdout))
        # Read both thread histories after the last worker exits.
        final_ids = {}
        with SqliteSaver.from_conn_string(str(Path(root) / "history.sqlite")) as db:
            for thread in (FIRST, SECOND):
                saved = db.get({"configurable": {"thread_id": thread}})
                final_ids[thread] = saved["channel_values"]["seen"] if saved else None
        expected = {FIRST: sorted(set(ORDER)), SECOND: None if last == FIRST else ["F03"]}
        passed = [[m] for m in ORDER[:3]] + ([[]] if last == FIRST else [["F03"]])
        if final_ids != expected or [o["passed"] for o in observations] != passed:
            raise ValueError("Unexpected retained IDs or output messages.")
        return {"runs": observations, "final_ids": final_ids}


def main():
    if any(version(k) != v for k, v in run.PACKAGES.items()):
        raise RuntimeError("Install the original requirements.txt.")
    rows, hashes = {}, {}
    for name in ("run.py", "input.json", "control.json"):
        data = (SOURCE / name).read_bytes()
        hashes[name] = sha256(data).hexdigest()
        if name.endswith(".json"):
            for row in json.loads(data):
                if rows.setdefault(row["id"], row) != row:
                    raise ValueError("The same ID had different payloads.")
    if set(rows) != set(ORDER):
        raise ValueError("Use the three original fictional messages.")
    print(json.dumps({"packages": run.PACKAGES, "sha256": hashes,
                      "same_thread": trial(rows, FIRST),
                      "new_thread_on_fourth": trial(rows, SECOND)}, indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 3:
        print(json.dumps(worker(sys.argv[2])))
    else:
        main()
