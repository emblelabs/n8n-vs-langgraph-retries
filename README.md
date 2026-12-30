# n8n vs LangGraph for AI workflow automation

**Which messages reach the next step when an inbox sends the same work twice?**

Emble Labs sent twelve deliveries across four runs, all copies of three fictional emails. With a duplicate check inside each batch, both workflows passed eight rows. With a history of earlier message IDs, both passed three rows, one for each email.

**Choosing an enterprise AI integration firm?** [Run the four-batch supplier demo](vendor-demo/README.md). Give the team the [inputs and blank sheet](https://raw.githubusercontent.com/emblelabs/n8n-vs-langgraph-retries/main/vendor-demo/supplier.zip). Keep the [buyer’s answer key](vendor-demo/buyer.pdf). See how the right ID can hide the wrong email.

[Inspect the results side by side](results.csv) · [Run the n8n workflow](n8n/README.md) · [Run the LangGraph example](langgraph/README.md)

**Which messages got through?** [Check the 45 published rows on Kaggle](https://www.kaggle.com/datasets/emblelabs/n8n-vs-langgraph-for-ai-workflow-retries) or [rebuild the tables from the recorded engine outputs](tables/README.md). Start with batch four. A filter that stops every repeat can also lose the one new request.

**What if the message changes?** In a [six-batch n8n workflow with the inputs built in](n8n/corrections/README.md), the ID filter hid a move from South to North. Follow the correction into a SQLite review queue and try approving it from an out-of-date screen.

[Should an approved reminder still go out?](https://github.com/emblelabs/odoo-receipt-replay/blob/main/documents/README.md) Try a standalone n8n workflow where two cardholders spend the same amount and one invoice arrives late.

**Can you trust the confirmation?** [Run six checks in n8n with the built-in MCP Client](n8n/workflow-audit/README.md). Follow a double booking and an order where the supplier promised a dispatch date but the buyer needed an arrival date. No account or API key is needed for the two public tools.

## The test that catches a silent failure

The first run contains a request for a parking map (F08) and two copies of a building pass request (F03). Every email mentions the same employee. The workflow must keep distinct messages about that employee ID while ignoring an exact redelivery.

| Run | What arrived | Batch only, both tools | With history, both tools |
| --- | --- | --- | --- |
| 1 | F08, F03, F03 | F08, F03 | F08, F03 |
| 2 | Same again | F08, F03 | None |
| 3 | Same in reverse | F03, F08 | None |
| 4 | F03, F02, F02 | F03, F02 | F02 |

A broken filter that drops everything after run one would pass the next two checks. **Run four catches it.** One new request must still get through. F02 mentions two possible recipients, so someone still needs to check which person the sender means.

## What if the order saves but the reply gets lost?

Ask for the same building pass again, then change the location while keeping the original request ID. In a separate SQLite test, two rules left exactly the same order and review in the database. Only one flagged the new location as a conflict. [Run the four-step idempotency test](idempotency/README.md) or [compare the saved orders and replies](idempotency/results.csv).

**Can the same email hide a different approval?** A worker tried to order a building pass. The system returned receipt 1, but the only record was a request for review. [Reproduce the conflict and check 480 concurrent submissions](idempotency/README.md#same-message-different-approval).

## Which would we choose for this step?

* **n8n** fits a team that wants to inspect the two duplicate checks visually. We used two built-in [Remove Duplicates nodes](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.removeduplicates/templates-and-examples/). The first compares IDs in this delivery. The second checks survivors against that node’s history. We set its limit to 10,000 entries. [Configuration](n8n/workflow.json) · [Output](n8n/results.json)
* **LangGraph** fits a team already keeping its own business rules in Python. Our code checked a set of IDs, and a [SQLite checkpointer](https://docs.langchain.com/oss/python/langgraph/persistence) saved state on one thread. Both versions recorded IDs. Only one consulted them on the next run. [Rule](langgraph/run.py) · [Output](langgraph/results.json)

For this narrow decision, ask who owns the rule, how long the IDs should last and what happens when an ID is reused for a correction. We ran sequentially with a fresh process for each batch. We didn't test concurrent writes, model accuracy, hosted services, speed or price. These results don't establish an overall winner.

## What happens when a retry arrives after other work?

In a second experiment we delivered one email per run. We sent a pass request, two other emails, then the original pass request again. All four setups let the first three messages through.

| What changed? | Did the repeat get through? | Check during a demo |
| --- | --- | --- |
| [n8n history size](n8n/retention.md) | Yes at two items. No at three. | How much other activity can arrive before a retry? |
| [LangGraph thread](langgraph/retention.md) | Yes on a fresh thread. No on the original one. | Which history does the worker read after a handoff? |

We deliberately reduced the n8n history from its default of 10,000. In LangGraph, our Python rule read only the current thread. These are different ways to miss a duplicate.

**Does a repeat keep a message in history?** With the two-entry n8n setting, we changed just the third message. The last copy of the building pass request passed in one trial and was discarded in the other. [Compare the 13 deliveries and run the test](n8n/repeat_history.md).

[Score the four deliveries](late-retry.ipynb) · [Open the worksheet in Colab](https://colab.research.google.com/github/emblelabs/n8n-vs-langgraph-retries/blob/main/late-retry.ipynb)

## Try the original batch test with a provider

With full records, [check every returned message](vendor-demo/README.md#check-the-records-privately). If you have only IDs, use the narrower check below.

Give the provider [the first batch](n8n/input.json), repeat it, reverse it, then give them [the mixed batch](n8n/control.json). Keep the workflow history intact. Ask for the message IDs that reach the next step on each run. Save four lists of IDs as JSON, using [this example](example.json) for the format. Use only these fictional IDs.

Run from the repository root with Python 3. The checker runs locally, requires no packages and uploads nothing. It permits differences in order and reports missing IDs and extra copies by batch.

```sh
python3 -B verify.py --candidate example.json
python3 -B verify.py
python3 -B -m unittest
```

The second command checks both recorded runs against the same expectations, verifies that the accepted rows match the input messages and prints the results table. Each platform folder includes instructions to reproduce the actual executions.

**Ask to see the saved ticket too.** A duplicate filter can remember a message even when the next system failed to save it. In a [separate eight-case experiment](https://github.com/emblelabs/.github/blob/main/recovery/README.md), we stopped a worker on either side of a write and checked which tickets remained.

## Source and scope

[Emble Labs](https://emblelabs.com/enterprise-ai-agents?utm_source=github&utm_medium=referral#n8n-vs-langgraph) builds custom AI agents for enterprise workflows. We took four fields from three fictional examples in our [28-email evaluation](https://www.kaggle.com/datasets/emblelabs/ai-agent-evaluation-with-langgraph-and-28-emails). [The source records](https://emblelabs.com/assets/research/langgraph-inbox/results.json) are filed under F02, F03 and F08. Each case ID serves as a message ID. We replayed recorded proposals without calling a model or opening tickets. No client data or customer outcomes appear here.

December 27, 2026 · n8n 2.50.20 · LangGraph 1.3.6 · [Compare providers on seven approval and retry tasks](https://emblelabs.com/enterprise-ai-agents?utm_source=github&utm_medium=referral#compare-agents)
