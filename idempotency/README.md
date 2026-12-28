# Would a retry order two building passes?

A workflow saves a pass order for South. Its reply never reaches the sender. On the retry, should the sender get a new order number? What if the message now says North?

Emble Labs tested three ways to handle these requests in SQLite. **Two finished with exactly the same records. Only one flagged the change as a conflict.**

[Inspect all 12 steps](results.csv) · [Read the script](idempotency.py) · [Compare n8n and LangGraph at the earlier filtering step](https://emblelabs.com/enterprise-ai-agents?utm_source=github&utm_medium=referral#n8n-vs-langgraph)

[What if only the approval changed?](#same-message-different-approval)

## Try this in a supplier demo

1. Save the approved order for message F03. Withhold the reply after the database commits. Ask the supplier to show the saved order before retrying.
2. Resend F03 unchanged. Idempotency here means the retry leaves a single order and returns its original number.
3. Deliver F02. It names two possible recipients for employee E-101. Keep it for review, even though the first message used the same employee ID.
4. Send F03 again with South changed to North. Compare the response with the stored location. A receipt for South could make someone think the new location was accepted.

| Rule | Unchanged retry | Final records | Reply to the North message |
| --- | --- | --- | --- |
| Insert every time | Created order 2 | Orders 1 and 2, reviews 3 and 4 | Created review 4 |
| Match message ID alone | Returned order 1 | Order 1 and review 2 | Returned order 1, still for South |
| Match message ID and content | Returned order 1 | Order 1 and review 2 | Conflict, no receipt |

The last rule leaves the original order alone. A person still needs to decide whether North was a correction. Ask who sees the conflict and how they apply an approved change.

[Open the Facilities queue](resolution/README.md). Another operator changes the location while the reviewer is looking at the old screen. Compare the saved versions before and after approval.

## Same message, different approval

**Would the supplier show an order number for a pass that was never ordered?** We kept the entire email identical. The first instruction was to send F03 for review. After that write committed, we suppressed the reply. A second worker tried to order the pass with the same request ID.

| What the retry checked | Reply when asked to order | What was actually saved |
| --- | --- | --- |
| ID and email | Replayed receipt 1 | One review, no order |
| ID, email and decision | Conflict, no receipt | One review, no order |

The email still says `draft` in both attempts. The decision arrives separately. Checking the email alone misses a change from review to order. Reversing those decisions also matters. A review request must not quietly return an old order receipt while the order stays active.

**Our rule for this exercise.** One ID represents one approved operation. Repeat it exactly to retrieve its receipt. If the action or message changes, keep the first record and require a separate decision about the change. A conflict does not cancel an order. [Try handling a correction that needs approval](resolution/README.md). For comparison, [Stripe's API](https://docs.stripe.com/api/idempotent_requests) checks parameters on retries. This exercise uses only a local SQLite file.

[Download the offline exercise](https://raw.githubusercontent.com/emblelabs/n8n-vs-langgraph-retries/main/idempotency/approval-retry.zip) · [Check the 16 recorded cases](decisions.csv) · [Read the test](decisions.py)

Unzip the file, open the approval-retry folder and run these commands with Python 3.10 or later. No accounts or packages are required.

```sh
python3 -B decisions.py > observed.csv
python3 -B races.py
python3 -B -m unittest
```

Each rule faced two identical retries and six changes. The original content check caught four changes. Adding the decision caught all six, and both identical retries returned their original receipts. None of the 16 retries created another record.

**Try two workers at once.** In [96 local trials](races.csv) we released two or eight workers together. Across 480 submissions we observed 96 creations, 264 replays and 120 conflicts. In every trial, the saved row matched the worker that got the new receipt. Run [the concurrent check](races.py) to repeat the comparison. Either worker can win. The test checks the actual winner, including a retry after the race.

The inputs and decisions are fictional. The writers share one SQLite file per trial. These numbers describe the local receiving step. A supplier still needs to demonstrate that a separate pass system took the right action after a failure.

[Compare the workflow engines](https://emblelabs.com/enterprise-ai-agents?utm_source=github&utm_medium=referral#n8n-vs-langgraph) · [Discuss a retry in your workflow](https://emblelabs.com/book?utm_source=github&utm_medium=referral)

## Reproduce the result

From this folder in a writable copy, use Python 3.10 or later. The script prints CSV and removes its temporary databases. The tests compare the output with the saved file.

```sh
python3 -B idempotency.py
python3 -B -m unittest -v test_idempotency
```

The [fixture](fixtures/control.json) is a copy of the [original F03 and F02 messages](https://github.com/emblelabs/n8n-vs-langgraph-retries/blob/9d8ef664b9fc784a196f8dad099c20b88a515bcb/langgraph/control.json). Both original actions were drafts. We scripted the approvals and the change of location for this separate downstream exercise. Each rule starts with a fresh file. We close and reopen it after each delivery. In the CSV, `1-F03` means record 1 for message F03. A blank receipt means no number came back. The final column checks whether the first order retained its original contents.

The original 12 steps are sequential local writes with fictional inputs. We simulated a lost reply by suppressing it after commit. This exercise used no AI model, hosted workflow engine, customer data or real pass system. The concurrent check above runs separately. Neither test covers network failures.
