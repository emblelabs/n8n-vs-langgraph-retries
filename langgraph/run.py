"""Replay recorded synthetic drafts in sequential LangGraph workers, offline."""
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import TypedDict

HERE = Path(__file__).resolve().parent
PACKAGES = {"langgraph": "1.3.6", "langgraph-checkpoint-sqlite": "3.2.0"}
CONFIG = {"configurable": {"thread_id": "demo-inbox"}}


class Batch(TypedDict, total=False):
    incoming: list[dict]
    seen: list[str]
    accepted: list[dict]


def execute(policy, batch):
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.graph import END, START, StateGraph

    # Python defines the duplicate rule. Both policies save the resulting IDs.
    def select(state: Batch):
        seen = set(state.get("seen", [])) if policy == "persistent" else set()
        accepted = []
        for row in state["incoming"]:
            if row["id"] not in seen:
                seen.add(row["id"])
                accepted.append(row)
        return {"seen": sorted(seen), "accepted": accepted}

    workflow = StateGraph(Batch)
    workflow.add_node("select", select)
    workflow.add_edge(START, "select")
    workflow.add_edge("select", END)
    with SqliteSaver.from_conn_string("history.sqlite") as checkpoint:
        app = workflow.compile(checkpointer=checkpoint)
        prior = app.get_state(CONFIG).values
        final = app.invoke({"incoming": batch}, CONFIG, durability="sync")
        saved = app.get_state(CONFIG).values
        if saved != final or saved["incoming"] != batch:
            raise ValueError("Output and persisted state differ.")
        return {"before": prior.get("seen", []), "after": saved["seen"],
                "accepted": saved["accepted"]}


def run(policy, batches):
    # Each policy starts with its own empty database. Every batch gets a fresh process.
    with TemporaryDirectory(prefix="inbox-") as scratch:
        env = {k: os.environ[k] for k in ("PATH", "SystemRoot") if k in os.environ}
        env.update(HOME=scratch, TMPDIR=scratch, LANGSMITH_TRACING="false")
        results = []
        for batch in batches:
            child = subprocess.run([sys.executable, "-I", "-B", str(HERE / "run.py"), policy],
                                   input=json.dumps(batch), text=True, cwd=scratch, env=env,
                                   stdout=subprocess.PIPE, check=True, timeout=60)
            results.append(json.loads(child.stdout))
        return results


def main():
    if any(version(name) != pin for name, pin in PACKAGES.items()):
        raise RuntimeError("Use the pinned versions from requirements.txt.")
    data = (HERE / "input.json").read_bytes()
    fixture = (HERE / "control.json").read_bytes()
    rows, control = json.loads(data), json.loads(fixture)
    if ([row["id"] for row in rows] != ["F08", "F03", "F03"] or rows[1] != rows[2]
            or [r["id"] for r in control] != ["F03", "F02", "F02"]
            or control[0] != rows[1] or control[1] != control[2]
            or any(set(r) != {"id", "employee_id", "message", "action"} for r in rows + control)):
        raise ValueError("Expected the original and control deliveries.")
    batches = [rows, rows, rows[::-1], control]
    report = {"packages": PACKAGES, "input_sha256": sha256(data).hexdigest(),
              "control_sha256": sha256(fixture).hexdigest(),
              "batches": [[r["id"] for r in b] for b in batches],
              "thread_id": CONFIG["configurable"]["thread_id"], "checkpoints": {}}
    for policy in ("single_batch", "persistent"):
        runs = run(policy, batches)
        report[policy] = [r["accepted"] for r in runs]
        observations = [{k: r[k] for k in ("before", "after")} for r in runs]
        report["checkpoints"][policy] = observations
        before = []
        expected = []
        for batch in batches:
            remembered = set(before) if policy == "persistent" else set()
            after = sorted(remembered | {row["id"] for row in batch})
            expected.append({"before": before, "after": after})
            before = after
        if observations != expected:
            raise ValueError("The workers did not recover the expected IDs across executions.")
    if (report["single_batch"] != [rows[:2], rows[:2], rows[:2][::-1], control[:2]]
            or report["persistent"] != [rows[:2], [], [], [control[1]]]):
        raise ValueError("Unexpected surviving messages.")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        main()
    elif len(sys.argv) == 2 and sys.argv[1] in ("single_batch", "persistent"):
        print(json.dumps(execute(sys.argv[1], json.load(sys.stdin))))
    else:
        raise SystemExit("Run python run.py without arguments.")
