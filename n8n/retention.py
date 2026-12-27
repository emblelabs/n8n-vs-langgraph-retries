"""Replay a duplicate after two other IDs with different n8n history limits."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
INPUT = "4281e9c093d33334d4d428ab4e664b2a8a46546b73be1707d43026b3011fecc1"
CONTROL = "0cbfe3f4915bdfb954c833fad21648054d915846b87dfe5909b9000fd1ae9856"
WORKFLOW = "8cad69575a225c674e317dabb0d4c39abcdb096f21018b00818c793a81c3465f"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(name, expected):
    data = (HERE / name).read_bytes()
    require(hashlib.sha256(data).hexdigest() == expected, "Use the original " + name)
    return json.loads(data)


def parse(raw, batch):
    lines = raw.splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == "{")
    result = json.JSONDecoder().raw_decode("\n".join(lines[start:]))[0]
    require(result["finished"] and result["status"] == "success" and result["mode"] == "cli",
            "n8n did not complete")

    def rows(name, output=0):
        execution, = result["data"]["resultData"]["runData"][name]
        require(execution["executionStatus"] == "success", name)
        return [r["json"] for r in execution["data"]["main"][output]]

    require(rows("Deliveries") == batch, "Input changed")
    one = rows("Within this batch")
    both = rows("Also check earlier batches")
    discarded = rows("Also check earlier batches", 1)
    require(all(row in batch for row in one + both), "Payload changed")
    require(sorted(one, key=lambda r: r["id"]) == sorted(both + discarded, key=lambda r: r["id"]),
            "History outputs do not account for all input rows")
    require(one == batch, "One message should pass the first node")
    return {"sent": batch[0]["id"], "kept": [r["id"] for r in both],
            "discarded": [r["id"] for r in discarded]}


def trial(limit):
    binary = shutil.which(sys.argv[1] if len(sys.argv) > 1 else "n8n")
    require(binary, "Supply the path to n8n.")
    cli = [str(Path(binary).absolute())]
    if sys.platform == "darwin" and Path("/usr/bin/sandbox-exec").exists():
        cli = ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)"] + cli

    a = read("input.json", INPUT)
    d = read("control.json", CONTROL)
    flow = read("workflow.json", WORKFLOW)
    flow["id"] = "embleFourBatches"
    history = flow["nodes"][-1]
    require(history["parameters"]["options"] == {"scope": "node", "historySize": 10000},
            "Unexpected original history node")
    history["parameters"]["options"]["historySize"] = limit
    config = json.dumps([flow], ensure_ascii=False, sort_keys=True).encode()
    messages = {r["id"]: r for r in a + d}
    reports = []
    with tempfile.TemporaryDirectory(prefix="emble-n8n-") as scratch:
        scratch = str(Path(scratch).resolve())
        env = dict(PATH=os.environ["PATH"], HOME=scratch, TMPDIR=scratch, N8N_USER_FOLDER=scratch,
                   N8N_DIAGNOSTICS_ENABLED="false", N8N_VERSION_NOTIFICATIONS_ENABLED="false",
                   N8N_TEMPLATES_ENABLED="false", N8N_PERSONALIZATION_ENABLED="false",
                   N8N_COMMUNITY_PACKAGES_ENABLED="false", N8N_LOG_LEVEL="info",
                   N8N_LISTEN_ADDRESS="127.0.0.1", N8N_EXPRESSION_ENGINE="quickjs",
                   N8N_CODE_TASKS_BACKEND="sandbox", N8N_CODE_SANDBOX_URL="http://127.0.0.1:1",
                   N8N_CODE_SANDBOX_API_KEY="unused")

        def call(*args):
            result = subprocess.run(cli + list(args), env=env, cwd=scratch, timeout=120,
                                    stdout=subprocess.PIPE, text=True)
            require(result.returncode == 0, "n8n failed during " + args[0])
            return result.stdout

        version = call("--version").strip()
        require(version == "2.50.20", "Use n8n 2.50.20.")
        source = Path(scratch, ".n8n-files", "input.json")
        source.parent.mkdir(exist_ok=True)
        Path(scratch, "flow.json").write_bytes(config)
        call("import:workflow", "--input=flow.json")
        # A new CLI process for each batch. No reimport or history reset.
        for key in ("F03", "F08", "F02", "F03"):
            batch = [messages[key]]
            source.write_text(json.dumps(batch, ensure_ascii=False), encoding="utf-8")
            reports.append(parse(call("execute", "--id=" + flow["id"], "--rawOutput"), batch))

    return {"history_size": limit, "import_sha256": hashlib.sha256(config).hexdigest(), "runs": reports}


if __name__ == "__main__":
    print(json.dumps(dict(n8n="2.50.20", input_sha256=INPUT, control_sha256=CONTROL,
                          base_workflow_sha256=WORKFLOW, trials=[trial(2), trial(3)]), indent=2))
