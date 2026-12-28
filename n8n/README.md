# Does n8n remember a message after the workflow finishes?

Eight rows passed the first duplicate check. Three passed both checks. The difference shows up when an earlier delivery arrives again in a new run.

**Using the n8n editor?** [Import the example with the messages built in](corrections/README.md). It includes these four batches and two more with a change of location. The original CLI export below expects a local input file created by the runner.

| Run | Deliveries | Within this batch by ID | Also check earlier runs |
| --- | --- | --- | --- |
| 1 | F08, F03, F03 | F08, F03 | F08, F03 |
| 2 | F08, F03, F03 | F08, F03 | None |
| 3 | F03, F03, F08 | F03, F08 | None |
| 4 | F03, F02, F02 | F03, F02 | F02 |

The fourth run matters. A rule that ignored everything after run one would have missed F02. That new message still needs a person to resolve the two names it mentions. A new ID alone doesn't justify acting on a draft.

## What we tested

The [inactive workflow](workflow.json) uses two built-in Remove Duplicates nodes in sequence, following [n8n’s example](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.removeduplicates/templates-and-examples/). The first compares the id field within the current input. The second compares those surviving IDs with the node’s stored history, limited to 10,000 entries. The [results](results.json) preserve each node’s actual kept rows, including the original text and proposal.

The [runner](replay.py) imports the workflow once and launches a fresh n8n process per run. The four runs use one local SQLite database and unchanged workflow and node IDs. The first three runs read [the original batch](input.json), then the same batch again, then its reverse. The [fourth batch](control.json) mixes one earlier message with two copies of a new one.

We used recorded drafts from [Emble Labs’ fictional inbox test](https://emblelabs.com/assets/research/langgraph-inbox/results.json). No answer labels, model calls, outgoing email or ticket writes. These four completed, sequential runs leave concurrent delivery, changed payloads, history eviction and mid-write crashes untested.

## Reproduce

We used Python 3.15, Node.js 24.19.0 and [n8n 2.50.20](https://docs.n8n.io/hosting/installation/npm/) on an Apple silicon Mac. From this folder, with the local n8n CLI already installed, run the following commands.

```sh
python3 -B replay.py /absolute/path/to/n8n > replayed.json
diff -u results.json replayed.json
```

An empty diff reproduces the stored result. The script creates a temporary home for n8n and puts each batch in its local file directory. It removes that temporary database on exit. The CLI ran with network access denied on the test Mac.

[Separate experiment with one email per run and a change to the history size](retention.md)
