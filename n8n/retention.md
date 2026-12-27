# Does n8n catch a late duplicate?

We delivered a fictional building pass request (F03), two other emails (F08 and F02), then the original request again. The last message was identical down to the ID and wording.

| Number of IDs remembered | First three deliveries | Fourth delivery, F03 again |
| --- | --- | --- |
| 2 | All passed | Passed again |
| 3 | All passed | Discarded |

**A late retry can arrive after the workflow has forgotten its ID.** Ask a provider how many distinct requests can arrive before a delayed message comes back. Then replay an earlier request after that many deliveries and check the final ticket records.

## Method

We deliberately reduced the [n8n history size](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.removeduplicates/) from its default of 10,000 to make the boundary easy to test. We didn't fill the default history. We used [the same workflow](workflow.json) for both trials. Only the history limit changed.

Each trial started with a fresh local database. Four separate n8n processes shared it. Each received one message, so the first Remove Duplicates node always passed that row. The next node checked previous executions by message ID with node scope. [Recorded outputs](retention.json) include both kept and discarded IDs.

We took F03 and F08 from [the first batch](input.json) and F02 from [the control batch](control.json) of the [Emble Labs fictional inbox evaluation](https://emblelabs.com/assets/research/langgraph-inbox/results.json). This checks which items reach the next step. No model ran, no email was sent and no ticket was written. We didn't test concurrency, edited messages or failed writes.

## Reproduce

We used Python 3.15, Node.js 24.19.0 and n8n 2.50.20 on an Apple silicon Mac. The CLI ran with the network disabled. The [runner](retention.py) creates temporary n8n homes and removes them on exit.

```sh
python3 -B retention.py /absolute/path/to/n8n > replayed.json
diff -u retention.json replayed.json
```

An empty diff reproduces the recorded results.
