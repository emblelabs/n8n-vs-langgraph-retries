# What if the retry starts a new LangGraph thread?

We sent three different fictional emails, then sent the first one again. Each delivery ran in a fresh Python process. Only the thread ID of the final delivery differed between trials.

| Trial | F03 | F08 | F02 | F03 again |
| --- | --- | --- | --- | --- |
| One thread throughout | Passed | Passed | Passed | Suppressed |
| New thread for the last delivery | Passed | Passed | Passed | Passed |

After the fourth worker exited, we opened the SQLite checkpoint file. The original thread still held all three message IDs in both trials. In the second trial the new thread started empty and saved F03 separately.

The [Python node](run.py) checks the IDs remembered by the current thread. LangGraph stores that state. If a retry must reach the same history, ask how the workflow chooses a thread when work moves between queues. A shared database alone was insufficient in this example.

Each trial started with an empty database. We reused the original four fields for each message and the existing persistent rule. The deliveries were sequential, with no model, ticket writes, retention limit or forced expiration. Two intervening messages tell us nothing about how long the IDs will last.

## Reproduce

From this directory, use the environment in [the original setup](README.md). The script uses temporary files and records only IDs, dependency versions and source hashes.

```sh
.venv/bin/python -I -B retention.py > repeated.json
diff -u retention.json repeated.json
```

[Read the worker outputs and final checkpoint contents](retention.json).
