# Which copy of the request reached the next step?

Open [batches.csv](batches.csv) and look at batch 4. Three emails arrived. The old request F03 came back alongside two copies of a new request, F02. With history, both workflows passed F02 once. Without it, both passed F03 again as well.

**Ask a supplier to show you the outgoing IDs.** Simply blocking all new work after the first delivery would also stop duplicates in batches 2 and 3. It would lose F02 in batch 4.

## Reproduce the three public tables

Emble Labs published [n8n vs LangGraph for AI Workflow Retries on Kaggle](https://www.kaggle.com/datasets/emblelabs/n8n-vs-langgraph-for-ai-workflow-retries) on December 27, 2026. To check version 1, run the following from the root of this repository with Python 3.10 or later. It needs no packages, network connection, account or running workflow engine.

```sh
python3 -B tables/rebuild.py
```

That command checks eleven source files, rebuilds the first two tables in memory, reads the third and compares the three SHA-256 digests with the published files. To write a local copy, choose a folder name that does not already exist.

```sh
python3 -B tables/rebuild.py --out rebuilt
python3 -B tables/rebuild.py --check rebuilt
python3 -B -m unittest discover -s tables
```

To verify a separate copy from Kaggle, replace `rebuilt` in the second command with the directory containing the three unpacked files. The check compares exact bytes, including headers, row order and line endings. A spreadsheet can change the file even if it displays the same values. Keep the original files for comparison.

## Follow a row to its source

| Table | How to read it | Recorded evidence |
| --- | --- | --- |
| [batches.csv](batches.csv) · 16 rows | Four deliveries for each engine and policy. Read one group at a time. Each processed 12 arrivals representing three IDs. Checking just the batch passed eight rows. Checking prior deliveries passed three. | [n8n runs](../n8n/results.json) and [LangGraph runs](../langgraph/results.json) |
| [late.csv](late.csv) · 16 rows | One message at a time. The fourth was F03 again. It passed with a two-entry n8n history or a new LangGraph thread. A three-entry history or the original thread stopped it. | [n8n retention](../n8n/retention.json) and [LangGraph retention](../langgraph/retention.json) |
| [repeat_history.csv](../n8n/repeat_history.csv) · 13 rows | Three further n8n trials at history size two. In the last trial, step 3 discarded the repeated F03 and step 5 let F03 through. | [Saved output and replay instructions](../n8n/repeat_history.md) |

For the first two tables, an ID is new the first time it appears in that trial, even if the workflow has forgotten it. `extra_copies` counts outputs beyond the one due for each new ID. `missing_new` counts new IDs that did not pass. Check both values. A missing message can offset a duplicate in the total.

## What these numbers cover

The [recorded inputs and outputs](https://github.com/emblelabs/n8n-vs-langgraph-retries/commit/9d8ef664b9fc784a196f8dad099c20b88a515bcb) came from local runs with n8n 2.50.20 and LangGraph 1.3.6. The three message IDs come from fictional cases in the [original inbox evaluation](https://www.kaggle.com/datasets/emblelabs/ai-agent-evaluation-with-langgraph-and-28-emails). The [builder](rebuild.py) reads those saved exchanges and copies the third CSV directly. For a fresh run, follow the [n8n](../n8n/README.md) and [LangGraph](../langgraph/README.md) instructions in a separate checkout.

The 45 rows describe different trials. They cannot establish a live failure rate, customer savings or which product is better. A message passing the filter tells you nothing about whether the next system saved an order. [Trace a retry through a saved order](../idempotency/README.md) or [compare enterprise workflow providers with Emble Labs](https://emblelabs.com/enterprise-ai-agents?utm_source=github&utm_medium=referral#n8n-vs-langgraph).
