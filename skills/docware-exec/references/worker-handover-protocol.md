# Worker Execution, Halting, and Circuit-Reset Receipt Protocol

Emit one structured YAML receipt at the end of a `docware-exec` run in `team` mode (or across session handoffs), and persist attempt/status telemetry in Layer 4 (`Build Snapshot`) so fresh sessions share identical state. Receipt statuses map directly to Layer 4 Migration Card lifecycle states (`ready_for_verify`, `blocked_by_spec_gap`, `blocked_by_env`, `circuit_broken`, and `circuit_reset` records) so `docware-exec` operates cleanly whether installed standalone or alongside the full Docware suite.

## 1. Green Completion Receipt (`ready_for_verify`)

Emit only when every required repository gate and `check_blueprint_health.py` executed and exited `0`.

```yaml
migration_card: MIG-xx # or LIGHTWEIGHT
collaboration_mode: solo | team
owner: <accountable owner or current solo session>
worker: <agent or developer identity>
repository: <repo-id>
status: ready_for_verify
dependencies_verified:
  - <MIG-xx or none>
changed_artifacts:
  - <path and concise summary>
contract_artifact_exported: <path or null>
verified_acceptance_ids:
  - AC-xx
gates_executed:
  - command: "<exact command>"
    exit_code: 0
discovered_drift_or_pitfalls:
  - "<optional out-of-scope code-vs-doc drift or new operational pitfall for docware-fold to persist into Layer 2 / Layer 4, or none>"
next_action: <seal with command evidence via docware-fold in solo mode, or coordinator verification in team mode>
```

## 2. Spec Gap or Conflict Receipt (`blocked_by_spec_gap`)

Emit when Layer 1/3 leaves a business rule or contract ambiguous, or when live Runtime Reality contradicts Blueprint descriptions.

```yaml
migration_card: MIG-xx
collaboration_mode: solo | team
owner: <accountable owner>
worker: <agent or developer identity>
repository: <repo-id>
status: blocked_by_spec_gap
missing_or_conflicting_rule: "<normative claim vs. live code observation>"
blueprint_anchor: "<Layer 1 or Layer 3 file and heading>"
options_for_human:
  - <Option A, recommended>
  - <Option B>
human_action_needed: <confirm ruling so docware-fold / docware-plan updates the Blueprint>
```

## 3. Environment Prerequisite Blocker Receipt (`blocked_by_env`)

Emit immediately (attempt 0, zero speculative code repairs) when a required external service, database daemon, credential, or toolchain binary is unavailable.

```yaml
migration_card: MIG-xx
collaboration_mode: solo | team
owner: <accountable owner>
worker: <agent or developer identity>
repository: <repo-id>
status: blocked_by_env
missing_prerequisite: "<exact service, credential, or binary unavailable>"
probe_command: "<command used to check environment>"
observed_exit_code: <code>
human_action_needed: <provision or start prerequisite before resuming docware-exec>
```

## 4. Persistent Two-Strike Circuit-Breaker Receipt (`circuit_broken`)

Emit when repair attempt 2 on the same deterministic gate still fails. Must also be persisted on the card in Layer 4.

```yaml
migration_card: MIG-xx
collaboration_mode: solo | team
owner: <accountable owner>
worker: <agent or developer identity>
repository: <repo-id>
status: circuit_broken
failing_gate: "<exact command>"
repair_attempts_persisted: 2
attempt_history:
  - attempt: 1
    command: "<exact command>"
    exit_code: <code>
    failure_summary: "<concise factual failure>"
  - attempt: 2
    command: "<exact command>"
    exit_code: <code>
    failure_summary: "<concise factual failure>"
root_cause_diagnosis: "<why two targeted repairs failed>"
human_action_needed: <record circuit_reset with new_strategy and approval before resuming>
```

## 5. Circuit-Reset Record (`circuit_reset`, Appended Without Deleting History)

Append to the Layer 4 `MIG-xx` card (preserving `attempt_history`) only after human review or an approved re-plan defines a new repair strategy:

```yaml
migration_card: MIG-xx
circuit_reset:
  original_failing_gate: "<exact command>"
  prior_root_cause: "<why attempts 1 and 2 failed>"
  new_strategy: "<concrete change in contract, fixture, or implementation approach>"
  reset_approved_by: "<@human-owner>"
  reset_at: "YYYY-MM-DDTHH:MM:SSZ"
```

## 6. Required Reconciliation Payload (v1.5.0)

The worker handover is not a substitute for the project-side receipt. For every implementation attempt, solo and team workers must provide the following reconciliation fields; the coordinator persists them in 04-.../reconciliation.json and records unresolved drift in the Layer 4 DRIFT-xx ledger.

    reconciliation:
      repository: <managed-repository-id>
      # Required in standalone topology: full code-repository HEAD SHA immediately before this change.
      # Also required for embedded merge-conflict resolution receipts: merge commit's first-parent SHA.
      # Omit for ordinary embedded commits; the receipt is read from the same Git index/commit tree.
      base_commit: <pre-change-code-repository-or-merge-first-parent-sha>
      changed_paths:
        - <every changed path; exclude reconciliation.json itself>
      impacted_contracts:
        - C-xx
      disposition: docs_updated | code_updated | ruling_pending | no_doc_impact | docs_only
      reason: <non-empty explanation>
      verification:
        - command: <exact argv command>
          exit_code: 0
      docs_updated:
        - <Layer 1 or Layer 3 document anchor>
      discovered_drift:
        - drift_id: DRIFT-xx
          contract_id: C-xx
          evidence: <observed behavior, conflict, or source anchor>
          disposition: open

For no_doc_impact, explain why user-visible behavior, contract anchors, and linked ACs did not change. For ruling_pending, the linked contract must be pending or drifted and must not be sealed. For docs_only, explain why no code change is required. Empty reason, empty verification, or incomplete changed_paths means the handoff is not ready for verification.

In both embedded and standalone topology, every newly generated ordinary receipt must include base_commit equal to the full Git SHA immediately before that code delta. In embedded topology, stage the receipt atomically with the code/document change and let the checker read it from that commit's tree. In standalone topology, keep receipts in the Blueprint repository's append-only ledger: add each commit's new entry to the existing receipts array and never replace earlier entries while their commits remain in supported CI history. For a multi-commit PR, retain one receipt per code commit, with changed_paths for that commit and base_commit equal to its first-parent SHA; CI checks each code commit against this retained ledger. A legacy embedded static fixture may omit base_commit only when the ledger contains exactly one unbound receipt; once history exists, all matching receipts must be SHA-bound. When a non-fast-forward merge manually resolves a code or normative-document conflict, add a separate receipt for only the merge-resolution paths and set base_commit to the merge commit's first-parent SHA; branch receipts must not be reused as the merge-resolution receipt. If manual resolution changes only reconciliation.json, retain and combine both branches' receipt entries without a duplicate business-change receipt.
