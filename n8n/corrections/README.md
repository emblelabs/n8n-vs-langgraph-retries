# When n8n drops a correction as a duplicate

**A building pass was approved for South. A later message asks for North using the same request ID. Does anyone see the change?**

In this Emble Labs test, a filter that remembered IDs discarded the correction. A filter that remembered message versions produced one pending review for Facilities. Then we changed the order again while the reviewer had the old screen open. Both approval rules finished at North. Only one required the reviewer to see the intervening change.

[Download the inactive n8n workflow](https://github.com/emblelabs/n8n-vs-langgraph-retries/releases/download/correction-v1/correction.json) · [Inspect the JSON](correction.json) · [Download the offline exercise](https://github.com/emblelabs/n8n-vs-langgraph-retries/releases/download/correction-v1/correction-trial.zip)

## Run the six batches

[Import the JSON file](https://docs.n8n.io/workflows/export-import/) into a fresh, isolated n8n workflow and save it. Leave it inactive. All messages and the sample approved order are embedded. The workflow has no credentials, file reads, outbound connections or Code nodes.

1. Open **Choose batch**. Start with the supplied number 1 and execute the whole workflow.
2. Change just that number to 2 and save. Run the whole workflow again. Continue through 6 on the same saved copy so the two history checks can remember earlier batches.
3. Inspect the kept output of **Unseen IDs** and **Unseen versions** on each run. If batch 2 lets anything through, check that the workflow and nodes retained their history before interpreting later results.

| Batch | Deliveries in order | Kept by ID | Kept by version |
| --- | --- | --- | --- |
| 1 | F08, F03 South, F03 South | F08, F03 South | F08, F03 South |
| 2 | Same again | None | None |
| 3 | Same in reverse | None | None |
| 4 | F03 South, F02, F02 | F02 | F02 |
| 5 | F03 South, F03 North, F03 North | None | F03 North |
| 6 | F03 North | None | None |

Batch 4 checks that a new request still gets through. F02 names two possible recipients. A new message may still need human review.

**Pause after batch 5.** The first filter kept South because it was the first F03 in that batch. Its history check discarded South too. The other branch kept one copy of each version, then discarded only South. Open **Facilities review** to compare the approved and proposed messages. Batch 6 produces no second preview.

A version here is the exact combination of request ID, employee ID, message and proposed action. A change in punctuation can also produce a new version. The review branch compares the text with a single supplied F03 order. It cannot decide which location is correct. Each [Remove Duplicates](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.removeduplicates/) history holds up to 10,000 entries.

## Ask a supplier which change a reviewer approved

The n8n workflow ends at the preview. Our Python test takes the actual review output from batch 5 and puts the correction into two temporary SQLite queues. The original South order and the unrelated F02 review come from the [lost reply exercise](../../idempotency/README.md).

A reviewer opens South at version 1. Another operator saves West at version 2. The reviewer clicks approve on the old screen.

| What you should inspect | Check the queue only | Also check the order version |
| --- | --- | --- |
| Order after the old approval | North, version 3 | West, version 2 |
| Work left for Facilities | None | Read West and decide again |
| Version seen by the reviewer who approved North | 1 | 2 |
| Order after repeating the accepted decision | North, version 3 | North, version 3 |

Ask the supplier to stop immediately after the old approval and open the order and pending work separately. The final screenshot hides the difference.

[Read the six batches](batches.json) · [Check all 12 saved states](../../idempotency/resolution/observations.csv) · [Inspect the approval logic](../../idempotency/resolution/README.md)

## Reproduce the handoff

From the root of the extracted kit or repository, run the following with Python 3.10 or later. The first command verifies both branch histories from the saved n8n run, replays the recorded correction and checks both SQLite histories. The other commands test the handoff and approval rules. No packages or accounts are needed.

```sh
python3 -B n8n/corrections/run.py
(cd n8n/corrections && python3 -B -m unittest -v test_run)
(cd idempotency/resolution && python3 -B -m unittest -v test_resolve)
```

To regenerate the n8n results, use an isolated local installation of n8n 2.50.20. Supply the path to its CLI. We used Node 24.19.0 on macOS with network access denied.

```sh
python3 -B n8n/corrections/run.py --n8n /absolute/path/to/n8n > observed.json
diff -u n8n/corrections/batches.json observed.json
```

The [runner](run.py) imports once into a temporary n8n home. Between stopped CLI processes it changes the batch selector in that disposable database, retaining the same workflow, nodes and history. It checks the actual deliveries, kept and discarded items and the review output before comparing the queue histories. An empty diff reproduces the recorded data.

The records cover six sequential local CLI runs, fictional messages and scripted decisions. We tested neither a hosted editor nor simultaneous writes. No model, company system or real pass service processed these messages. This extension tests n8n and SQLite. The [original four-batch comparison](../../README.md) covers both n8n and LangGraph.

[Compare workflow providers](https://emblelabs.com/enterprise-ai-agents?utm_source=github&utm_medium=referral#compare-agents) · [Discuss a workflow with Emble Labs](https://emblelabs.com/book?utm_source=github&utm_medium=referral)
