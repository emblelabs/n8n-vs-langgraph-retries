# Check clinic bookings and Odoo supplier confirmations in n8n

Four calls, four calendar entries. Only one caller has the promised slot to themselves. Open C1 in the [saved results](results.json) and follow C006. Two entries belong to that caller, including the slot promised to C007.

Use this manual workflow in a supplier demo. Ask the builder to show which reminders should stop and which order needs a buyer to intervene. Keep the returned records open while they explain the decision.

[Download the workflow](https://raw.githubusercontent.com/emblelabs/n8n-vs-langgraph-retries/main/n8n/workflow-audit/workflow-audit.json) · [Inspect the public tools](https://emblelabs.com/tools/handoff-audit) · [Read the six results](results.json)

## Run the example

1. Save the raw [workflow-audit.json](workflow-audit.json) file. In a blank n8n workflow, select **Import from file** from the workflow menu. Leave it inactive.
2. Inspect **Synthetic examples** and **Emble Labs MCP**. The built-in [MCP Client](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-langchain.mcpclient/) uses Streamable HTTP with authentication set to **None**. No model, API key or community node is required.
3. Select **Execute workflow** once. Open **Inspect all six** and switch to JSON. Each item includes its question, expected fields, observed records and next step.
4. Check the final branches. **Passed these checks** should contain C3 and P3. **Needs review** should contain the remaining four. **Inspect changed results** should be empty.

A `MATCH` means the returned fields and decision agree with the example. A `FAIL` means the booking or order needs review. A case can have both. A `MISMATCH` stops the example and withholds its suggested action. A connection or protocol error stops the run. Treat an incomplete run as unknown.

## What the run found

Emble Labs ran the workflow in n8n 2.50.20 against the public endpoint on December 30, 2026. All six examples matched the saved expectations.

| Case | Evidence to inspect | Decision |
| --- | --- | --- |
| C1 · Four entries | C005 and C006 both occupy 17:30 UTC. C006 also has 17:45. C007 has no booking. | Review three promises. |
| C2 · Old confirmation | C005 appears twice at 17:15. Five active entries remain. | Resolve the duplicate before reminders. |
| C3 · Replacement | One cancelled entry and four active entries. Each caller has one exclusive slot. | Pass the slot check. |
| P1 · Buyer edited the order | The quote still says 1,000 cents per unit. The order now says 1,025. Across 12 units the quote is 300 cents below the revised total. | Recheck the revision even though the quote is cheaper. |
| P2 · Supplier gives a dispatch date | Ten units ship by the deadline. Arrival is unknown, so the calculated shortage is `null`. | Ask for a delivery date. |
| P3 · Supplier gives an arrival date | Ten of the twelve units arrive by the deadline, covering the ten needed. The prices agree. | Pass the checked fields. |

**Try changing the evidence.** In a copy, change only P2’s `inputs.timing` from `dispatch` to `arrival`. Keep the original expectations. Run again and inspect **Inspect changed results**. P2 should appear there with `STOP` because the returned shortage is now zero. Ask the builder how they would distinguish a supplier’s new promise from a changed evaluation rule.

## Reproduce the checks

For an offline check, save all three files in this folder together and run the first command with Python 3. It verifies the workflow checksum, compares the recorded fields with the answer key and recomputes slot conflicts, price changes and shortages. The second command makes a fresh run through a local [n8n CLI](https://docs.n8n.io/hosting/cli-commands/) and compares all six returned rows with the recording.

```sh
python3 verify.py
python3 verify.py --live --n8n /path/to/n8n
```

For a separate local installation, use Node.js 24 and npm in a clean directory. The tested Node.js version was 24.19.0.

```sh
npm install --prefix ./runtime --no-audit --no-fund n8n@2.50.20
python3 verify.py --live --n8n ./runtime/node_modules/.bin/n8n
```

The live check imports the unchanged workflow into a temporary n8n database under a local ID. It checks both decision branches and the original MCP responses. A changed workflow checksum stops the verifier before any call. Use the editor for the P2 variation.

## Data and limits

The only remote integration in this example is the [Emble Labs MCP service](https://emblelabs.com/.well-known/workflow-audit.json). Its URL is `https://emblelabs.com/api/workflow-audit`. The client exchanges protocol and network metadata, then sends three fictional scenario names and three synthetic purchase comparisons. **Keep all real patient, calendar, order and supplier information out.** Your n8n instance and service infrastructure may log execution or request details.

The clinic check calls `audit_clinic_bookings` for one fictional room. The purchasing check calls `compare_odoo_confirmation` with integer cents in one currency. The workflow makes no appointments, approvals, purchases or notifications. It tests deterministic rules on these examples. It does not measure model accuracy, certify an integration or establish customer outcomes.

[Booking reference exercise](https://github.com/emblelabs/.github/tree/561b8b815a5609304c96f84766988a25f6fbe9da/buyer-review/clinic-handover/fhir) · [Supplier reference decisions](https://github.com/emblelabs/odoo-receipt-replay/blob/2ed741b15ff91b2896adb43e4c45cebe308ea78a/skills/odoo-supplier-confirmation/actions.csv) · [Official MCP Registry entry](https://registry.modelcontextprotocol.io/v0.1/servers/com.emblelabs%2Fworkflow-audit/versions/1.0.0) · [Compare enterprise workflow builders](https://emblelabs.com/enterprise-ai-agents) · [Book a 10-minute call with Emble Labs](https://emblelabs.com/book)
