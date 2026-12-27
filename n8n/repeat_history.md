# Does a repeat keep a message in n8n’s history?

A building pass request arrives twice. Two messages land in between. Does the second copy of the pass request reach the next step?

We tried this with the same n8n workflow and changed just the third message. We deliberately shrank the history to **two IDs** so that a short test could fill it. The original workflow keeps 10,000.

| Arrivals | IDs that passed, in order | Last F03 |
| --- | --- | --- |
| F03, F08, F08, F03 | F03, F08 | Discarded |
| F03, F08, F02, F03 | F03, F08, F02, F03 | Passed |
| F03, F08, F03, F02, F03 | F03, F08, F02, F03 | Passed |

In the first trial, two copies of the same parking map request (F08) arrived between the pass requests (F03). The filter still recognized F03. In the second, the third message was a different request (F02). The filter let the final F03 through.

That left a question. What if F03 arrived once more just before F02? In trial three, n8n discarded that middle copy of F03. It still let the last F03 through. Seeing the same request again did not keep it in the two-entry history in this run.

## What to ask a supplier

Give the supplier both four-message sequences. Ask to see the accepted and discarded IDs. Then inspect the destination separately. If the same ID passes twice, the receiving system might still prevent a second ticket. A check of the saved records is the only way to tell what was written.

## Reproduce the test

Emble Labs used three fresh local databases, one per trial. Each step ran in a fresh n8n process with one fictional message. Two independent replays reproduced all 13 outputs. We measured only the filter. We did not run this test at 10,000 IDs or test concurrent deliveries. No model ran and no messages or tickets were sent.

[All observations](repeat_history.csv) · [Script](repeat_history.py) · [Earlier history comparison](retention.md) · [Workflow](workflow.json)

Run from this directory with Python 3, Node.js 24.19.0, n8n 2.50.20 and the original files. An empty diff matches our observations.

```sh
python3 -B repeat_history.py /absolute/path/to/n8n > replayed.csv
diff -u repeat_history.csv replayed.csv
```
