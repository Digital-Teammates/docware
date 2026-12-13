# Docware Domain Model and Canonical Glossary

**Docware** is a collection of four composable Agent Skills for existing AI Coding Agents: docware-audit, docware-fold, docware-plan, and docware-exec. **Software is defined in language; code is its runtime output.** The Skills guide the host agent to maintain a project-side **Living Blueprint**: a Markdown knowledge structure holding normative intent, rejected trade-offs, deterministic contracts, and verified build state. The Blueprint is an artifact in the target repository, not a Docware-hosted service, database, agent, or runtime. The host platform remains responsible for reasoning, tools, execution, context, and any worker orchestration.

## Core Knowledge Philosophy

**Project-Side Software Knowledge Structure (Living Blueprint)**:
The structured, conflict-free body of natural-language and contract definitions that enables humans and fresh AI coding agent sessions to understand, take over, verify, and evolve software without relying on private memory or chat history.

**Three Kinds of Software Truth**:
- **Normative Intent (Layer 1)**: What the software is required to do in plain business language.
- **Engineering Contract (Layer 3)**: How domain states, interfaces, schemas, and `AC-xx` acceptance rules are specified and verified.
- **Runtime Reality (Code & Tests)**: How the working codebase actually behaves when executed.
When Runtime Reality contradicts Normative Intent or Contracts, or when a new user request leaves business edge cases ambiguous, agents never guess or silently override either side: ambiguities and conflicts surface for human ruling first.

**In-Place Folding With Supersession Traceability**:
Updating Layer 1 chapters directly so active specs state only current truth (zero patch clutter), while logging any replaced or reversed rule in Layer 2 (`Decision Ledger`) with date, rationale, and ruling source plus a summary line in Layer 4 (`Recent 5 Blueprint Folds`).

## Lean Six-Link Traceability & Core Effectiveness Metrics

**Lean Six-Link Traceability (Two IDs + Native Git/Test Anchors)**:
Rather than minting six separate ID prefixes, Docware proves end-to-end knowledge traceability across six links using two human IDs (`AC-xx` and `MIG-xx`) plus verifiable Git and test anchors:
1. Requirement / ruling origin (recorded in Layer 2 decision row or Layer 4 fold log)
2. Confirmed normative definition (Layer 1 chapter)
3. Deterministic contract & `**AC-xx**` row (Layer 3, validated by `[AC_INCOMPLETE]` / `[AC_DUPLICATE]`)
4. Code implementation (`MIG-xx` card + Git commit SHA / changed files)
5. Executed verification gate (`command` + `exit 0`)
6. Sealed `**AC-xx**` evidence row in Layer 4 (enforced by `[AC_UNVERIFIED_SEAL]`)

**Dual Core Effectiveness Metrics for the Skills Workflow**:
- **Blueprint Closed-Loop Verified Delivery Rate**: Share of accepted behavior- or contract-changing deliveries preserving the full 6-link traceability chain.
- **Cross-Session Takeover Success Rate**: Share of fresh coding agent sessions that accurately resume, modify, and verify software from repository descriptions alone without prior chat transcripts.

## Four-Layer Blueprint & Write-Authority Handoff Rule

- **End-State Spec (Layer 1)**: Current business rules, actors, workflows, and glossary. **Exclusive writer: `docware-fold`.**
- **Decision Ledger (Layer 2)**: Superseded rules, rejected alternatives, and experiential red lines. **Exclusive writer: `docware-fold`.**
- **Contract Baseline (Layer 3)**: Stack/runtime baseline, UX states, state machines, API schemas, and 5-column `**AC-xx**` matrix. Cross-layer business shifts written by `docware-fold`; feature contracts locked by `docware-plan` within approved Layer 1 boundaries.
- **Build Snapshot (Layer 4)**: `<= 100`-line focus board, 4-column `**AC-xx**` seal table, and `MIG-xx` Migration Cards. Card dependencies and execution order are defined by `docware-plan` (executed by the host Coding Agent), attempt logs are persisted by `docware-exec`, and final sealing is performed by `docware-fold`.
- **Historical Archive (Layer 99)**: Read-only vault for retired legacy documents and pre-upgrade script backups. **Exclusive writer: `docware-fold`.**
- **Handoff Exit Invariant**: Whoever mutates the Blueprint must leave `check_blueprint_health.py` exiting `0` before handoff; `docware-exec` refuses to start while Blueprint health fails.

## Lifecycle Routing, Five-Condition Lightweight Gate & Circuit Reset

**Three Routing Lanes**:
- **Takeover**: `docware-audit` -> `docware-fold`
- **Feature Evolution**: (`docware-fold` if Layer 1 changes) -> `docware-plan` -> `docware-exec` -> `docware-fold`
- **Defect / Drift**: (`docware-audit` if contested) -> `docware-fold` -> `docware-plan` -> `docware-exec` -> `docware-fold`

**Five-Condition Lightweight Tier**:
Skips creating a new `MIG-xx` card **only** when ALL five hold: (1) zero Layer 1 change, (2) zero Layer 3 change, (3) zero change to observable runtime behavior covered by existing `AC-xx` criteria, (4) single repository only, and (5) zero `one_way_door_patterns` hit. Otherwise escalates to **Standard** or **High-Risk**.

**Per-Card Scoped One-Way Door Approval**:
Recorded on the active Layer 4 `MIG-xx` card as `approved_by_human(@owner, YYYY-MM-DD, scope: <path_or_glob>)` (or `单向门已批准(...)`). Checked per card across Git `ACMRD` operations (including `git rm` deletions and renames), requiring at least one concrete wildcard-free literal path segment (rejecting `*`, `**/*`, `**/**`, and other unanchored global wildcards or `..` traversals) and preventing cross-card hijacking or cross-card false blocking.

**Environment Blocker (`blocked_by_env`), Persistent `circuit_broken` & `circuit_reset`**:
Missing external infrastructure halts immediately at attempt 0 (`blocked_by_env`). Deterministic gate failures persist every attempt in Layer 4 and halt after repair attempt 2 (`circuit_broken`). Resetting a broken circuit never deletes attempt history; it requires recording `circuit_reset` with `original_failing_gate`, `prior_root_cause`, `new_strategy`, and `reset_approved_by` + timestamp.

## Four Verification Categories & `L1-L3` Guardrails

- **Verification Categories**: `Structural Integrity` (`check_blueprint_health.py`), `Contract Consistency` (schema/OpenAPI & typecheck parity), `Knowledge Quality` (`docware-audit` / human semantic review), and `Runtime Conformance` (automated test execution).
- **L1 (Instruction Routing)**: `AGENTS.md` + 14 native agent bridges.
- **L2 (Local Static & Git Hook)**: `check_blueprint_health.py --check-staged` chained into `hooks/pre-commit`.
- **L3 (CI & Branch Governance)**: `.github/workflows/docware-blueprint-gate.yml` (inspecting full `base..head` PR ranges and `before..sha` multi-commit push ranges) paired with branch protection and human PR review.

## v1.5.0 Contract and Reconciliation Terms

- **Contract Map (contract-map.json)**: A machine-readable map from confirmed software contracts to managed repositories, source path globs, normative document anchors, acceptance IDs, and optional source assertions. A source assertion identifies its file with the exact key "path", not "file".
- **Reconciliation Receipt (reconciliation.json)**: An append-only record for a single code/document delta. It carries repository, exact changed_paths, explicit disposition, non-empty reason, verification evidence, and docs_updated anchors where applicable.
- **Receipt Generator (record_receipt.py)**: A standard-library CLI that collects staged paths, checks newly added source files against the contract map, safely executes explicitly requested verification commands, and appends a receipt. It automates bookkeeping, not business classification.
- **Base Commit (base_commit)**: The full Git SHA immediately before a code change in either embedded or standalone topology, or the first parent of a conflicted merge resolution. It binds each receipt to exactly one Git delta and prevents historical receipt replay against a later or unrelated change.
- **Contract Drift (DRIFT-xx)**: A persistent Layer 4 record for a confirmed mismatch between current implementation and approved contract/normative intent. It remains open until explicitly resolved or superseded.
- **Destructive Migration Recovery Evidence**: A destructive one-shot migration requires a scoped approved migration card containing data_preservation, idempotency, and rollback_plan.
- **Gate Execution (--run-gates)**: Requests the checker to execute configured argv-array verification commands with a timeout and shell=False. Commands execute in each managed repository's live working tree, not an isolated staged snapshot; partial staging of a file means the test may observe unstaged bytes.

**L2 / L3 boundary**: L2 checks local staged commits and merge-resolution-only deltas. L3 checks the full PR/push commit range, one commit at a time, and remains the enforcement backstop when a local hook is bypassed with --no-verify. Merge-tree validation requires Git 2.38+.
