# Did Facilities approve the order they actually saw?

**Both runs ended with a pass for North. Only one reviewer saw that someone had already moved the order to West.** Ask for the order history before accepting a successful final screenshot.

In the [original email test](../README.md), an approved request for South came back with the same ID, F03, and a different location, North. Here we route that conflict to a fictional Facilities queue. While the reviewer is looking at South, another operator saves West. The reviewer still has the old screen open and approves North.

| Saved state in the [recorded trial](observations.csv) | Check the queue alone | Also check the order version |
| --- | --- | --- |
| The reviewer first opens F03 | South, version 1 | South, version 1 |
| Another operator edits F03 | West, version 2 | West, version 2 |
| The reviewer approves from the old screen | North, version 3. Review closed. | West, version 2. Review stays open. |
| The reviewer reloads | Already closed | Sees West and approves North, version 3 |
| The accepted approval arrives again | No further change | No further change |

The first rule checked that the same request was still open with the same owner and proposed location. All three matched. The second rule also checked the order version at the instant of saving. It required a new decision after West appeared. Both rules kept the unrelated F02 request waiting for review.

## Ask a supplier to repeat the test

“Leave the approval screen open. Have a colleague change the location. Now approve from the original screen. Which location is saved, who still has work to do, and what will they see when they return?”

Pause at step 3. Check the saved order and the reviewer’s queue separately. Then inspect the version the approval came from. In this run both final orders show version 3, but the first decision came from version 1 and the second from version 2.

## Reproduce the records

From this folder in a copy of the repository, use Python 3.10 or later with its standard SQLite module.

```sh
python3 -B resolve.py
python3 -B -m unittest -v test_resolve
```

The [script](resolve.py) starts each rule with the four [original deliveries](../idempotency.py). It adds a review task after the conflict, applies the two edits in sequence and reads the database through a fresh read-only connection at every step. Compare the 12 printed rows with [observations.csv](observations.csv). The six [tests](test_resolve.py) include a forced failure when closing the review. The order update must roll back with it.

Emble Labs scripted both operators, the handoff and the decision to accept North after seeing West. This separate SQLite exercise uses fictional messages and a temporary database. It runs without n8n, a model or a live pass system. The trial covers an old screen, sequential writes and a repeated approval. It does not test simultaneous writes, user authentication, delivery of the review task or which location was correct.

[Start with the actual n8n output](../../n8n/corrections/README.md). The combined runner takes the pending correction from batch 5 and uses its message and owner in these same two SQLite trials.
