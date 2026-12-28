# How to check an AI workflow supplier’s inbox demo

Three emails came through. All three IDs match. **Can you see the original message behind each ID?**

In our Emble Labs test, n8n and LangGraph each passed three distinct emails once they remembered what had arrived in earlier batches. Both preserved the text. We then made a separate copy with one wrong message. An ID check still passed that copy.

[Get the supplier packet (ZIP)](https://raw.githubusercontent.com/emblelabs/n8n-vs-langgraph-retries/main/vendor-demo/supplier.zip) · [Keep the buyer sheet (PDF)](buyer.pdf) · [See the recorded runs](../results.csv)

## Run the demo

1. Give the supplier just the ZIP. It contains a fillable response sheet and four JSON files with fictional inputs. The answer key is public elsewhere. Watch the test run and ask for the actual rows that reached the next step.
2. Use a fresh test workspace with no live inbox, ticket writer or notifications. Keep history between runs. Process files 1 through 4 in order. All three messages concern employee E-101. Filtering on employee ID would lose real work.
3. Check the returned messages against this table. Order within a run can vary. Count repeated copies, even when the IDs match.

| Run | What changed | IDs to keep | What to inspect |
| --- | --- | --- | --- |
| 1 | Two requests and a repeat | F08 and F03 | One parking map and one building pass |
| 2 | Same file again | None | Neither should pass a second time |
| 3 | Same messages in reverse | None | Reordering should make no difference |
| 4 | An old request and two copies of a new one | F02 only | The request names both Mira Chen and Jules Tan. Who will check which person it means? |

**When should you hire a firm?** If your existing workflow gets this right, ask your own team to demonstrate the saved ticket after a retry. For a pilot across an inbox, a help desk and a CRM, ask the integration firm to identify the person who resolves F02, show what the system holds back, then open the record that changed after review. [See Emble Labs’ separate CRM test](https://emblelabs.com/enterprise-ai-agents?utm_source=github&utm_medium=referral#crm-handoff) or [discuss your workflow](https://emblelabs.com/book?utm_source=github&utm_medium=referral).

## Check the records privately

Save the four lists of messages as one JSON array in run order, with an empty list for any run where nothing passed. Keep exactly the original fields in each object. The checker compares the ID, employee ID, message text and action with the input and checks which copies passed in each run. It reads local files and uses Python 3 without additional packages. Use only the fictional exercise data.

From the repository root, check [the recorded output](kept.json), then try [our deliberate swap](swapped.json).

```sh
python3 -B verify.py --records vendor-demo/kept.json
python3 -B verify.py --records vendor-demo/swapped.json
```

The first command passes. The second should stop with `Batch 4 F02 changed message.` We copied the text about a first shift at South from F03 into F02. The ID, employee, action and number of outputs stayed the same. You can compare the [first three deliveries](../n8n/input.json) and [last batch](../n8n/control.json) by hand too.

Run `python3 -B verify.py --records /path/to/returned.json` on the supplier’s copy. A passing result establishes only that the returned rows match this four-run exercise. We used sequential deliveries in [n8n 2.50.20](../n8n/README.md) and [LangGraph 1.3.6](../langgraph/README.md). No model made a fresh decision here. To test a write failure, [inspect the saved tickets after a restart](https://github.com/emblelabs/.github/blob/main/recovery/README.md).
