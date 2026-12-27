# Will LangGraph pass a duplicate to the next step?

Three fictional emails mention the same employee. We delivered twelve rows across four batches. A Python rule that started fresh each time passed eight rows. Reusing the saved message IDs passed three, one for each distinct email.

The last batch tests a trap. A workflow that ignored everything after the first run would also pass the two repeat tests. It would lose F02, the new message in run four.

| Run | Delivered in this order | Start fresh | Reuse IDs from the checkpoint |
| --- | --- | --- | --- |
| 1 | F08, F03, F03 | F08, F03 | F08, F03 |
| 2 | F08, F03, F03 | F08, F03 | None |
| 3 | F03, F03, F08 | F03, F08 | None |
| 4 | F03, F02, F02 | F03, F02 | F02 |

## What we tested

The [Python node](run.py) accepts the first occurrence of each message ID it hasn't seen. Both versions use a LangGraph StateGraph and SQLite checkpointer. Both save the resulting set of IDs. Only the persistent rule uses that set to decide what to accept on the next invocation.

We ran each batch in a new Python process. Within each policy the four processes shared a single temporary SQLite file and the same thread ID. Each worker read the saved state before invoking the graph and checked it again after completion. [Results](results.json) include those ID sets and every surviving row in delivery order.

[First batch](input.json) · [Fourth batch](control.json) · [Original Emble Labs data](https://emblelabs.com/assets/research/langgraph-inbox/results.json)

Each row contains a recorded proposal, message, employee ID and message ID from the earlier fictional inbox evaluation. F02 still needs someone to resolve two conflicting names. Passing the duplicate check says nothing about approval. We ran no model, sent no email and opened no tickets.

The experiment covers completed, sequential invocations on one thread. It leaves concurrent processing, retention limits, changed payloads, separate threads and recovery from a failure during a write untested. A real deployment needs a message identifier that stays stable across retries and is unique within the chosen scope.

## Reproduce

We used Python 3.12.16 on an Apple silicon Mac, LangGraph 1.3.6 and langgraph-checkpoint-sqlite 3.2.0. Run these commands from this directory. Installing the pinned packages requires access to a package registry. The experiment itself ran with networking disabled.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B run.py > replayed.json
diff -u results.json replayed.json
```

An empty diff means the recorded results reproduced. The temporary database for each policy is removed after its fourth worker exits.

[Separate experiment with one email per run and a change to the thread ID](retention.md)
