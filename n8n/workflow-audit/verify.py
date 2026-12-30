#!/usr/bin/env python3
"""Verify the recorded synthetic examples offline, or run once via a local n8n CLI."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "workflow-audit.json"
SHA256 = "a32799dc1c5d9fa59816214a28c869cd3b642a03f8d343e27070542af6a60750"
ENDPOINT = "https://emblelabs.com/api/workflow-audit"
N8N = "2.50.20"
PASS = ["C3", "P3"]
FAIL = ["C1", "C2", "P1", "P2"]
ORDER = ["C1", "C2", "C3", "P1", "P2", "P3"]


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def workflow():
    raw = SOURCE.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SHA256,
            "The workflow differs from the reviewed version. Inspect it before running.")
    wf = json.loads(raw)
    require(wf["active"] is False, "Expected a manual test.")
    client, = [n for n in wf["nodes"] if n["name"] == "Emble Labs MCP"]
    require(client["parameters"]["endpointUrl"] == ENDPOINT and
            client["parameters"]["authentication"] == "none", "Check the MCP destination.")
    return wf


def check(rows, wf):
    seed, = [n for n in wf["nodes"] if n["name"] == "Synthetic examples"]
    cases = json.loads(seed["parameters"]["jsonOutput"])["cases"]
    require([row["id"] for row in rows] == ORDER, "Missing or reordered result.")
    for row, case in zip(rows, cases):
        key = case["id"]
        observed = row["observed"]
        require(row["test"] == "MATCH" and row["check"] == ("PASS" if key in PASS else "FAIL"),
                f"{key} moved to a different branch.")
        require(row["next"] == case["next"] and row["expected"] == case["expected"],
                f"{key} has a different answer key or next step.")
        require(all(k in observed and observed[k] == v for k, v in case["expected"].items()),
                f"{key} differs from the expected fields.")
        if key.startswith("C"):
            promises = observed["promises"]
            require([p["call"] for p in promises] == ["C004", "C005", "C006", "C007"],
                    f"{key} has unexpected calls.")
            all_slots = [t for p in promises for t in p["saved"]]
            require(len(all_slots) == observed["booked"], "The active booking count differs.")
            failures = [p["call"] for p in promises
                        if p["saved"] != [p["promised"]] or all_slots.count(p["promised"]) != 1]
            require(failures == {"C1": ["C005", "C006", "C007"], "C2": ["C005"], "C3": []}[key],
                    f"{key} failed the slot-by-slot comparison.")
        else:
            p = case["inputs"]
            delta = (p["offeredCents"] - p["currentCents"]) * p["ordered"]
            shortage = max(0, p["due"] - p["early"]) if p["timing"] == "arrival" else None
            require(observed["currentDeltaCents"] == delta and observed["shortageByDeadline"] == shortage
                    and bool(observed["checks"]) == (key in FAIL), f"{key} price, arrival or checks differ.")


def run(wf, executable):
    path = shutil.which(executable)
    require(path, "Pass --n8n with the path to a local n8n 2.50.20 executable.")
    binary = str(Path(path).absolute())
    with tempfile.TemporaryDirectory(prefix="workflow-check-") as tmp:
        # Avoid inheriting existing n8n databases, credentials, telemetry and listeners.
        env = dict(HOME=tmp, PATH=os.environ["PATH"], TMPDIR=tmp, N8N_USER_FOLDER=tmp,
                   N8N_DIAGNOSTICS_ENABLED="false", N8N_VERSION_NOTIFICATIONS_ENABLED="false",
                   N8N_TEMPLATES_ENABLED="false", N8N_PERSONALIZATION_ENABLED="false",
                   N8N_COMMUNITY_PACKAGES_ENABLED="false", N8N_LISTEN_ADDRESS="127.0.0.1",
                   N8N_EXPRESSION_ENGINE="quickjs", N8N_CODE_TASKS_BACKEND="sandbox",
                   N8N_CODE_SANDBOX_URL="http://127.0.0.1:1", N8N_CODE_SANDBOX_API_KEY="unused")

        def cli(*args):
            return subprocess.run([binary, *args], text=True, check=True, cwd=tmp, env=env,
                                  stdout=subprocess.PIPE, timeout=180).stdout

        require(cli("--version").strip() == N8N, f"Expected n8n {N8N}.")
        local_id = "syntheticAudit01"
        Path(tmp, "run.json").write_text(json.dumps([dict(wf, id=local_id)]), encoding="utf8")
        cli("import:workflow", "--input=run.json")
        output = cli("execute", "--id=" + local_id, "--rawOutput").splitlines()
        # n8n emits startup logs before its execution JSON.
        first = next(i for i, line in enumerate(output) if line.strip() == "{")
        execution = json.JSONDecoder().raw_decode("\n".join(output[first:]))[0]
        require(execution["finished"] and execution["status"] == "success", "Execution failed.")
        runs = execution["data"]["resultData"]["runData"]

        def items(name, branch=0):
            node, = runs[name]
            require(node["executionStatus"] == "success", f"{name} failed.")
            return [i["json"] for i in node["data"]["main"][branch]]

        rows = items("Inspect all six")
        require([r["observed"] for r in rows] == [i["structuredContent"] for i in items("Emble Labs MCP")],
                "Returned records changed between the client and the result.")
        require(not items("Expected fields match?", 1) and "Inspect changed results" not in runs,
                "A returned result differed from the answer key.")
        for name, ids in (("Passed these checks", PASS), ("Needs review", FAIL)):
            require([r["id"] for r in items(name)] == ids, f"Unexpected branch for {name}.")
        return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use the public MCP service for six synthetic checks.")
    parser.add_argument("--n8n", default="n8n", help="Path to an installed n8n CLI for --live.")
    args = parser.parse_args()
    wf = workflow()
    saved = json.loads((HERE / "results.json").read_bytes())
    require(saved["server"] == ENDPOINT and saved["n8n"] == N8N and saved["workflow_sha256"] == SHA256,
            "The stored execution describes another workflow.")
    check(saved["rows"], wf)
    if args.live:
        rows = run(wf, args.n8n)
        check(rows, wf)
        require(rows == saved["rows"], "The returned evidence differs from the recorded execution.")
    print("Live n8n execution matches." if args.live else "Recorded execution verified offline.")
    print("Passed C3, P3. Review C1, C2, P1, P2. No unexpected results.")


if __name__ == "__main__":
    main()
