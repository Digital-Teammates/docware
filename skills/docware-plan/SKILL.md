---
name: docware-plan
description: "Boot cross-agent hot memory (MEMORY.md), stage iterative task specs in docs/specs/, classify incoming software changes by tier (5-condition Lightweight, Standard, High-Risk), lock deterministic Layer 3 technical contracts and complete 5-column AC-xx criteria within approved Layer 1 boundaries, run per-card path-scoped One-Way Door preflight checks, and define Layer 4 Migration Card dependencies (记忆热启动, 在途Spec建档, 契约锁定, 五条件三级分流, 按卡范围单向门预检, 波次与依赖拆单)."
---

# Docware Plan

Software is defined in language. Code is its runtime output.
The Living Blueprint holds normative intent and contracts; code executes them; tests and verification evidence prove they match.

Boot shared cross-agent context from root **`MEMORY.md`** and **`docs/specs/INDEX.md`**, author or update staged task specifications in `docs/specs/` without bloating the Blueprint every turn, and lock deterministic **Layer 3 (`Contract Baseline`)** specifications plus right-sized **Layer 4 (`Build Snapshot`)** execution plans when behavioral or contract boundaries change.

## Host-Agent Execution Boundary

This Skill is an instruction set executed by the currently active host Coding Agent; it is not a Docware agent or runtime. Use the host's available tools and native worker/worktree features only when the host explicitly provides them. Do not create or assume a Docware-specific model runtime, context manager, dispatcher, task scheduler, database, or dashboard. When a required host capability is unavailable, stop at the relevant blocker and report it rather than inventing a substitute platform.

## Staged Task Specs (`docs/specs/`) vs. Blueprint Folding

- **Staged Task Specs First (`docs/specs/SPEC-YYYYMMDD-<slug>.md`)**: For multi-step features, internal architecture designs, or iterative experiments whose requirements are still evolving across turns, create or update a staged spec via `docware spec "<title>"` (or `python3 <blueprint_root>/scripts/manage_memory.py spec "<title>"`, registered in `docs/specs/INDEX.md`). You do **not** need to fold intermediate design iterations into `blueprint/01..04` every turn.

- **When to Lock Layer 3 / Layer 4 Before Coding**: Whenever implementation alters public contracts, persistence schemas, state machines, `AC-xx` acceptance boundaries, cross-repo interfaces, or One-Way Door paths, lock the deterministic Layer 3 contract and Layer 4 `MIG-xx` card before coding.

## Lifecycle Routing & Five-Condition Tier Classification

Classify every incoming change into one of three tiers before coding:

1. **Lightweight Tier (Fast Path -> `docware-exec` directly, no new `MIG-xx` card, no Blueprint fold required)**:

   Allowed **only when ALL five hard conditions hold**:
   - Zero change to Layer 1 business rules, actor permissions, or canonical terms.
   - Zero change to Layer 3 API routes, request/response fields, state machines, or `AC-xx` criteria.
   - Zero change to observable runtime behavior covered by existing `AC-xx` boundaries (no silent changes to default auth branches, error handling semantics, cache TTL, or background scheduling).
   - Single repository only (zero cross-repository consumer impact).
   - Matches zero `guardrails.one_way_door_patterns` across added, modified, renamed, or deleted paths.
   If all five hold, skip Blueprint card creation, optionally note the task in `docs/specs/` or `MEMORY.md`, and execute + verify existing gates directly. If **any** condition fails, escalate to Standard or High-Risk.

2. **Standard Tier (`docware-plan` -> `docware-exec` -> `docware-fold`)**:

   Single-repository behavior or contract updates requiring locked Layer 3 schemas, complete 5-column `AC-xx` rows, and a bounded `MIG-xx` card.

3. **High-Risk Tier (Full `MIG-xx` Card + Waves / Scoped One-Way Door Approval)**:

   Cross-repository producer-consumer changes (`contract_first_two_wave`) or any change (including `git rm` deletions and renames) matching `one_way_door_patterns`.

## Write-Authority & Handoff Guardrails

1. **Layers 1 and 2 Are Read-Only, and Layer 99 Is Off-Limits in `docware-plan`**: Never silently alter Layer 1 business truth or guess unconfirmed business edge cases during planning, and never list, open, or read files under Layer 99 (`99-historical-archive/` or `99-历史归档与过程留痕/`) during normal planning unless the human explicitly asks for historical archive archaeology. If Layer 1 business intent is incomplete, conflicting, or reversed, pause card locking, confirm the business decision with the human, and invoke **`docware-fold`** to update Layers 1 and 2 first.

2. **Mandatory Green Health Gate Before Handoff**: Whoever edits `docs/specs/`, Layer 3, or Layer 4 in `docware-plan` owns fixing any `[UNINDEXED_SPEC_FILE]`, `[MEMORY_SIZE_LIMIT]`, `[AC_PARITY]`, `[AC_DUPLICATE]`, `[AC_INCOMPLETE]`, or `[LINE_LIMIT]` failure before handing off. Never pass a card to `docware-exec` while `check_blueprint_health.py` is non-zero.

3. **Application Code Is Read-Only During Planning**: Inspect managed repositories to find exact module seams, but write only `MEMORY.md` focus/pending entries, `docs/specs/` task specs, Layer 3 contracts/`AC-xx`, and Layer 4 `MIG-xx` plans during planning.

4. **Mode-Aware Ownership & Blocking MIG-00**:

   - In default `solo` mode, assign cards to the active session (or leave `unassigned` for immediate claim in `docware-exec`). In `team` mode, record owners strictly from human or repository governance choices.
   - Never order functional refactoring or feature cards ahead of an unsealed `MIG-00` Baseline Smoke Card.

5. **Per-Card Path-Scoped One-Way Door Preflight**:

   - When a card touches persistence schemas, breaking public contracts, auth/security files (including deletions), or paid infrastructure, mark that specific `MIG-xx` card `awaiting_one_way_door_approval(scope: <repo_rel_path_or_glob>)`.
   - Never infer, fabricate, or pre-fill `approved_by_human(...)` (or `单向门已批准(...)`) from a general feature request, product ruling, or instruction to finish the workflow; record it **only** after the human's reply explicitly approves the One-Way Door or names the approved `scope:`.
   - Once the human explicitly approves, record `approved_by_human(@owner, YYYY-MM-DD, scope: <repo_rel_path_or_glob>)` (or `单向门已批准(...)`) on **that exact `MIG-xx` card** using at least one concrete wildcard-free path segment (never use `*`, `**/*`, `**/**`, or other unanchored global wildcards). `check_blueprint_health.py` isolates approvals per card and per path scope, automatically blocking out-of-scope file expansions or cross-card hijacking.

## Steps

### Step 1: Boot `MEMORY.md`, Verify Layer 1 Completeness, Probe Target-Seam Drift & Classify Tier

1. Read root `MEMORY.md` and `docs/specs/INDEX.md` (or run `python3 <blueprint_root>/scripts/manage_memory.py boot`), then read `blueprint.manifest.json`, Layer 4 focus, and the relevant Layer 1 and Layer 3 chapters directly (skipping Layer 99 archive directories completely). Inspect live source files at the target seam to check for undocumented behavior or silent code-vs-Blueprint drift:

   - If an **in-scope mismatch** or unconfirmed business edge case exists, pause planning, ask the human for a ruling, record the pending ruling in `MEMORY.md` (`manage_memory.py remember --section pending ...`), and fold updated truth via `docware-fold` first (or include code alignment in the planned card when the Blueprint is confirmed authoritative).
   - If **out-of-scope drift** is spotted in neighboring code, record it immediately in `MEMORY.md` and Layer 4 (`Pending Rulings` or an open `MIG-xx` drift card) so persistent project memory retains it across agents and sessions.

2. If all five Lightweight conditions hold and zero code-vs-Blueprint drift exists at the seam, route straight to `docware-exec` (creating an optional `docs/specs/SPEC-*.md` via `manage_memory.py spec create` only when multi-step design notes help).

### Step 2: Stage Task Spec (`docs/specs/`) & Lock Deterministic Layer 3 Contracts + 5-Column `AC-xx` Rows

1. When the task involves non-trivial design or spans multiple turns/sessions, create or update `docs/specs/SPEC-YYYYMMDD-<slug>.md` (`in_progress`) and register it in `docs/specs/INDEX.md` via `manage_memory.py spec`.

2. Write exact endpoint paths, field names, types, nullability, state transitions, permission checks, and error status codes in Layer 3.

3. Populate all 5 columns (`ID`, `Scenario`, `Given`, `When`, `Then`) for every new or updated `**AC-xx**` row in Layer 3 with zero placeholder cells, and mirror each ID in Layer 4's 4-column seal table as `OPEN` / `待验证` until `docware-exec` produces real evidence.

### Step 3: Run Scoped One-Way Door Preflight & Define Layer 4 Card Order

1. Check planned additions, edits, renames, and deletions against `guardrails.one_way_door_patterns` and `references/migration-card-spec.md`.

2. Create or update bounded `MIG-xx` cards recording outcome, owner, target repository, dependencies, wave (`single_repo_parallel` or `contract_first_two_wave` with Wave 1 Producer before Wave 2 Consumer), Blueprint anchors, scoped One-Way Door state, and exact verification commands, and refresh `MEMORY.md` focus via `manage_memory.py remember --section focus --replace --text "..."`.

### Step 4: Pass `check_blueprint_health.py` (`exit 0`) & Hand Off

1. Run `python3 <blueprint_root>/scripts/check_blueprint_health.py` and confirm exit code `0`.

2. In `solo` mode, continue directly into `docware-exec` for the first ready card (unless waiting on a human One-Way Door approval). In `team` mode, present the wave plan and pending scoped approvals for assignment through the host platform's native team mechanism.

## v1.5.0 Contract Impact and Migration Safety

- Before locking Layer 3, load contract-map.json and map each planned code path to the owning contract, document anchors, acceptance IDs, and native test command. Update the contract's three independent fields rather than collapsing authority and reconciliation into a single status.

- A linked AC may be SEALED only while every linked active contract is authority: confirmed and reconciliation: aligned. A drifted contract must have its own open Layer 4 DRIFT-xx or MIG-xx item; resolve or explicitly supersede it before sealing.

- Define the expected reconciliation disposition and complete changed-path scope in the Layer 4 receipt plan. New source paths must be covered by code_globs or an explicit exclude_globs; never use exclusions as a blanket bypass.

- Database destructive changes are High-Risk. Keep destructive DDL out of normal connection startup, schema bootstrap, and recurring initialization. A one-shot destructive migration card must include approved_by_human, data_preservation (verified backup or explicit disposable-data confirmation), idempotency, and rollback_plan. A missing item blocks execution and sealing.

- Specify real target-repository test/typecheck/build commands as JSON argv arrays in managed_repos[].gates; shell command strings and chained commands are invalid. Use --run-gates when the task requires the checker to execute all configured gates.

## Gotchas

- Expanding a card to touch an additional migration or auth file outside its approved `scope:` automatically triggers `[ONE_WAY_DOOR_BLOCKED]` at commit/CI time; re-confirm and update the scoped approval first.

- Every new Markdown spec under `docs/specs/` must be registered in `docs/specs/INDEX.md` (handled automatically by `manage_memory.py spec create`), otherwise `check_blueprint_health.py` reports `[UNINDEXED_SPEC_FILE]`.

## v1.5.0 Contract and Receipt Examples

Contract source assertions identify the repository-relative source file with "path" (not "file") and one of "contains", "not_contains", or "regex".

```json
{
  "contract_id": "C-01",
  "repository": "main",
  "authority": "confirmed",
  "reconciliation": "aligned",
  "lifecycle": "active",
  "code_globs": ["app/fees.py"],
  "doc_anchors": ["01-end-state-spec/00-product-rules.md"],
  "acceptance_ids": ["AC-01"],
  "source_assertions": [
    {
      "path": "app/fees.py",
      "contains": "RESTOCKING_FEE_BPS = 0"
    }
  ]
}
```

The reconciliation ledger records one receipt per code/document change. Successful verification objects require an integer exit_code of 0.

```json
{
  "repository": "main",
  "changed_paths": ["app/fees.py"],
  "disposition": "no_doc_impact",
  "reason": "Internal refactor; externally observable behavior and linked ACs are unchanged.",
  "verification": [
    {
      "command": "python3 -m unittest discover -s tests",
      "exit_code": 0
    }
  ],
  "docs_updated": []
}
```

When a planned implementation introduces a new source path, include it in the appropriate contract code_globs or top-level exclude_globs before docware-exec proceeds. record_receipt.py warns about unmapped additions; it does not modify the contract map automatically.
