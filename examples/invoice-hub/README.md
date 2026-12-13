# InvoiceHub: Reproducible Contract-Gate Demonstration

This example is a deterministic integration replay for Docware v1.5.0. It creates an isolated temporary Git repository and embedded Living Blueprint, evolves one confirmed fee contract through five source/document changes, then injects two negative cases.

It is **not** a historical multi-agent experiment, takeover benchmark, or comparative productivity claim. The evidence JSON in evidence/latest-replay.json is generated from the actual commands run by run_demo.py and records the runtime/toolchain used for that replay.

## Run

From the Docware repository root:

```bash
python3 examples/invoice-hub/run_demo.py
```

The runner uses only Python's standard library and the current Docware scripts. It creates all Git repositories and test data under a temporary directory, then removes them after the run. Only the machine-readable evidence file remains in this example directory.

To write evidence elsewhere:

```bash
python3 examples/invoice-hub/run_demo.py --evidence-out /tmp/invoicehub-replay.json
```

## Replayed scenarios

| Scenario | Input | Expected result |
| :--- | :--- | :--- |
| Five contract evolution rounds | Fee constant, contract-map source assertion, normative document, and receipt change together from 25 to 125 basis points | Every staged L2 validation passes; the receipt ledger retains five append-only entries |
| Contract assertion drift | Change app/fees.py to FEE_RATE_BPS = 999 without updating the contract or receipt | L2 blocks with CONTRACT_ASSERTION_DRIFT and CODE_DOC_SYNC_REQUIRED |
| Destructive startup DDL | Add DROP TABLE invoices to db/schema.sql | The tree-wide checker blocks with BOOT_PATH_DESTRUCTIVE_DDL |

## Evidence boundary

The replay demonstrates that the deterministic gate behavior is executable and repeatable. It does not measure coding-agent quality, throughput, rework reduction, or clean-context takeover success. Those require separate blind trials, holdout tests, agent/version metadata, and retained raw transcripts or immutable logs as defined in METRICS.md.
