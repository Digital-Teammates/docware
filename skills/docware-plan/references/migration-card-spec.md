# Migration Card, Five-Condition Tiering, Scoped Approvals & Circuit-Reset Specification

A Migration Card (`MIG-xx`) is a project-side Markdown work record in Layer 4. It connects locked **Living Blueprint** definitions (Layers 1 and 3) to bounded repository changes, per-card risk scopes, and persistent gate evidence. *(Layers 1-3 remain independent of task tooling and can cross-link Jira or Linear tickets.)*

## 1. Five-Condition Change Tiering

| Tier | Entry Qualification | Workflow Path |
| :--- | :--- | :--- |
| **Lightweight** | **ALL 5 must hold**: (1) zero Layer 1 rule/permission/term change; (2) zero Layer 3 route/schema/state/`AC-xx` change; (3) zero change to observable runtime behavior covered by existing `AC-xx` criteria (no silent edits to auth fallback branches, error semantics, cache TTL, or scheduling); (4) single repository only; (5) zero `one_way_door_patterns` hit across `ACMRD`. | Skip new `MIG-xx` card -> implement & run existing gates (`docware-exec`) -> refresh snapshot if needed (`docware-fold`). |
| **Standard** | Single-repo feature, bugfix, or contract evolution affecting observable behavior, Layer 3 schemas/states, or 5-column `AC-xx` rows. | `docware-plan` (lock Layer 3 + create `MIG-xx` + pass `check_blueprint_health.py`) -> `docware-exec` -> `docware-fold` (seal with evidence). |
| **High-Risk** | Multi-repo Producer/Consumer change (`contract_first_two_wave`) or any addition, edit, rename, or deletion (`git rm`) matching `one_way_door_patterns`. | Full `MIG-xx` card + wave sequencing and/or per-card path-scoped human One-Way Door approval before coding. |

## 2. Canonical Migration Card Fields & Per-Card Scoped Approval Syntax

Every active `MIG-xx` card in Layer 4 (`04-build-snapshot/02-active-migrations.md` or `04-实时构建状态快照/02-在途结构演进与退役清单.md`) records:

- **Card ID & Tier**: `MIG-00` (baseline smoke gate) or `MIG-01..MIG-NN` (`standard` or `high-risk`).
- **Outcome, Owner, Target Repository, Dependencies & Wave**: Accountable owner (or `unassigned` in `solo` default), target repo, prerequisite card IDs (or `none`), and `single_repo_parallel` vs. `contract_first_two_wave`.
- **Blueprint Anchors**: Exact Layer 1 and Layer 3 sections plus linked `**AC-xx**` IDs.
- **Per-Card Path-Scoped One-Way Door Token**:
  - Pending: `awaiting_one_way_door_approval(scope: migrations/001_drop.sql)` (or `待单向门审批(scope: ...)`).
  - Approved: `approved_by_human(@owner, YYYY-MM-DD, scope: migrations/001_drop.sql, auth/rbac.py)` (or `单向门已批准(@owner, YYYY-MM-DD, scope: ...)`).
  - **Path-scope glob semantics**: Patterns are matched by path segment. `*` matches within one segment only (`auth/*.py` matches `auth/rbac.py`, not `auth/admin/rbac.py`); `**` spans zero or more directory segments (`auth/**/*.py` includes nested paths); a directory prefix such as `auth/` covers all descendants. Avoid bare global patterns.
  - **Isolation Rules Enforced by `check_blueprint_health.py`**:
    1. Approvals are parsed **per active `MIG-xx` card** (sealed `landed_and_sealed` / `已封存` historical cards never authorize future commits).
    2. Every triggered file (including `D` deleted files and `R` renamed source/target paths) must match an active approved card's `scope:` globs; bare global wildcards (`*`, `**`) are rejected (`[ONE_WAY_DOOR_INVALID_SCOPE]`).
    3. An unapproved `MIG-01` (`scope: auth/*`) never blocks an approved `MIG-02` (`scope: migrations/001.sql`), and `MIG-02`'s approval cannot be hijacked to modify `auth/*` or out-of-scope `migrations/002.sql`.
- **Verification Gates & Persistent Attempt Log**: Exact commands plus persisted attempt history (`attempt #`, command, exit code, failure summary) and any `circuit_reset` records.

## 3. Lifecycle State Protocol & Circuit-Breaker Reset Protocol

The following is a state vocabulary and work-order convention for the host Coding Agent to follow. It is not an executable Docware state machine, scheduler, or worker dispatcher.

```text
planned
  -> awaiting_one_way_door_approval  (high-risk card awaiting per-card path-scoped human approval)
  -> ready_for_assignment            (contracts locked and check_blueprint_health.py exits 0)
  -> assigned / running              (claimed in solo mode or assigned through the host platform's native team mechanism)
  -> wave_1_producer_running         (contract_first_two_wave producer)
  -> wave_2_consumer_ready           (producer contract exported from source and verified)
  -> blocked_by_env                  (external runtime/DB/credential missing; immediate halt at attempt 0)
  -> blocked_by_spec_gap             (Layer 1/3 contradiction or missing decision surfaced for human ruling)
  -> gate_failed_retrying            (deterministic gate failed; attempt 1 persisted in Layer 4)
  -> circuit_broken                  (repair attempt 2 on the same gate still failed; persisted in Layer 4)
  -> [circuit_reset -> running]      (only after appending 4-field circuit_reset record; prior history preserved)
  -> ready_for_verify / ready_to_land(all repository gates and linked AC-xx checks exit 0)
  -> landed_and_sealed               (concrete evidence sealed in Layer 4 by docware-fold)
```

### Circuit-Breaker Reset Protocol (`circuit_reset`)
Never delete failed attempt logs or silently reset retry counts. To resume a `circuit_broken` card, append an explicit `circuit_reset` block on the card in Layer 4 containing all four fields:
1. `original_failing_gate`: exact gate command that tripped the circuit.
2. `prior_root_cause`: factual reason attempts 1 and 2 failed.
3. `new_strategy`: concrete architectural, contract, or implementation change preventing a repeat loop.
4. `reset_approved_by`: human owner (or re-planning session authorized by human) + ISO date/timestamp.

## 4. Destructive Data Migration Safety (v1.5.0)

Any active MIG-xx that introduces destructive DDL (DROP TABLE, TRUNCATE, or ALTER TABLE ... DROP COLUMN) must include all of the following non-placeholder fields and a path-scoped approved_by_human record:

- data_preservation: describe the verified backup and restore point, a tested export/re-import strategy, or explicit human confirmation that the affected table/data is empty and disposable. A statement that a backup will be taken later is not evidence.
- idempotency: state the migration version/history mechanism and how retries avoid applying destructive operations twice.
- rollback_plan: give the concrete restore/reversal steps and the verification that proves recovery succeeded.

Normal application startup, connection initialization, schema bootstrap, and recurring open_db()-style paths must never execute destructive DDL. Put it in a versioned one-shot migration directory excluded from boot-path scanning. The checker scans normal schema/bootstrap entrypoints and fails with [BOOT_PATH_DESTRUCTIVE_DDL] if it finds a destructive operation. A destructive one-shot migration without a scoped, human-approved card and all three fields fails with [MIGRATION_DATA_PRESERVATION_MISSING].

The approval is necessary but does not substitute for data evidence: approval, preservation, idempotency, and rollback are four independent requirements.
