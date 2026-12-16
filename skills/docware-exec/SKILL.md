---
name: docware-exec
description: "Boot cross-agent hot memory (MEMORY.md), implement and verify software changes against active staged specs (docs/specs/) and locked Living Blueprint contracts, write session progress and pitfalls through to MEMORY.md, and enforce pre-execution Blueprint health checks, 5-condition Lightweight boundaries, per-card scoped One-Way Door compliance, and persistent blocked_by_env / circuit_broken / circuit_reset rules (热记忆对齐, 契约驱动施工, 门禁实测, 宿主记忆写穿同步, 持久化熔断协议, 交付回执)."
---

# Docware Exec

Software is defined in language. Code is its runtime output.
The Living Blueprint holds normative intent and contracts; code executes them; tests and verification evidence prove they match.

Boot cross-agent context from root **`MEMORY.md`** and **`docs/specs/INDEX.md`**, translate locked **Living Blueprint** contracts (and active `docs/specs/` task designs) into working, verified software, and write session outcomes and pitfalls through to **`MEMORY.md`** so every subsequent Coding Agent picks up seamlessly without private host-memory silos.

## Host-Agent Execution Boundary

This Skill is an instruction set executed by the currently active host Coding Agent; it is not a Docware agent or runtime. Use the host's available tools and native worker/worktree features only when the host explicitly provides them. Do not create or assume a Docware-specific model runtime, context manager, dispatcher, task scheduler, database, or dashboard. When a required host capability is unavailable, stop at the relevant blocker and report it rather than inventing a substitute platform.

## Lifecycle Routing Entrypoints

- **Standard / High-Risk Lane**: `docware-plan` -> **`docware-exec`** -> write-through `MEMORY.md` -> `docware-fold` (executing a locked `MIG-xx` Migration Card and sealing at milestone/contract closure).

- **Lightweight Fast Lane**: Boot `MEMORY.md` -> **`docware-exec`** -> write-through `MEMORY.md` (+ `record_receipt.py --disposition no_doc_impact` when `enforce_contract_map: true`; **no Blueprint Layer 1-3 folding required**, permitted **only** when ALL five conditions hold: zero Layer 1 change, zero Layer 3 change, zero change to observable runtime behavior covered by existing `AC-xx` criteria, single repository only, and zero `one_way_door_patterns` hit; if coding reveals any behavioral or contract impact, stop and route through `docware-plan`).

## Hard Guardrails

1. **Pre-Flight Memory Boot, Blueprint Health Check & Write-Authority Boundary**:

   - Read root `MEMORY.md` and `docs/specs/INDEX.md` first (or run `python3 <blueprint_root>/scripts/manage_memory.py boot`), and confirm `check_blueprint_health.py` exits `0` before starting implementation; never execute against a broken or half-edited Blueprint.
   - Modify only the target repository or Git worktree in scope, execution/attempt status fields on the active Layer 4 card (`solo` mode; in `team` mode emit a structured receipt), active `docs/specs/SPEC-*.md` task status (`in_progress -> verified`), and root `MEMORY.md` write-through entries via `manage_memory.py remember`.
   - Never silo enduring project discoveries, pitfalls, or handoff status exclusively inside private host memory (`~/.claude/projects/.../memory/`, Gemini `memory_save`, Codex memory, or IDE private notes); always write through to root `MEMORY.md` first.
   - Never modify Layer 1, Layer 2, Layer 3, or Layer 99 directly from `docware-exec`, and never list, open, or read files under Layer 99 (`99-historical-archive/` or `99-历史归档与过程留痕/`) during normal implementation unless the human explicitly asks for historical archive archaeology. Whenever coding or test debugging exposes an **in-scope conflict** between live code and Blueprint layers, halt as `blocked_by_spec_gap` for a human ruling; whenever **out-of-scope code-doc drift** or a new operational pitfall is discovered along the way, record it in `MEMORY.md` and Layer 4 / the execution receipt so `docware-fold` updates docs immediately on closeout.

2. **Mode-Aware Claiming (`solo` Default vs. `team` Strict Assignment)**:

   - In default **`solo` mode**, directly claim the relevant `unassigned` Migration Card, record the active session as owner, implement, verify, write session progress through to `MEMORY.md`, and invoke `docware-fold` when sealing Layer 4 `AC-xx` / `MIG-xx` milestones.
   - In **`team` mode**, execute only cards explicitly assigned to your worker session; never self-claim `unassigned` or another worker's cards.

3. **Prerequisites, Waves, and Per-Card Path-Scoped One-Way Door Compliance**:

   - Confirm `MIG-00` is not blocking functional work and prerequisite `MIG-xx` cards are sealed.
   - Never start a Wave 2 consumer card until the Wave 1 producer exports and verifies its contract artifact from live source.
   - Never add, edit, rename, or delete (`git rm`) any file matching `one_way_door_patterns` unless **this active `MIG-xx` card** carries `approved_by_human(@owner, YYYY-MM-DD, scope: <matching_path_or_glob>)` (or `单向门已批准(...)`). Do not rely on another card's approval or touch high-risk files outside `scope:`.
   - Never infer or self-fill `approved_by_human(...)` (or `单向门已批准(...)`) from a general business ruling or implementation prompt; honor or record it **only** when the human explicitly states One-Way Door approval or the approved `scope:` in their reply, halting at `awaiting_one_way_door_approval(scope: ...)` otherwise.

4. **Zero Unindexed Shadow Spec Files**: Never create ad-hoc `PRD*.md`, `HANDOFF.md`, or `spec-patch.md` inside code repositories (blocked at L2/L3 by `[ROGUE_SPEC_FILE]`); route legitimate task specifications strictly through `docs/specs/INDEX.md` (`manage_memory.py spec`) and session handoffs through root `MEMORY.md`.

5. **Unified `blocked_by_env`, Persistent `circuit_broken`, and `circuit_reset` Protocol**:

   - **`blocked_by_env` (Attempt 0 Immediate Halt)**: When an external service, database daemon, credential, or toolchain binary is missing, halt immediately as `blocked_by_env` and persist the blocker in Layer 4 (and `MEMORY.md` `pending`) without making speculative code edits.
   - **`circuit_broken` (Persistent Two-Strike Gate Halt)**: On a deterministic test, typecheck, build, or contract gate failure, persist **every** attempt (`attempt #`, exact command, exit code, and failure summary) on the Layer 4 card before retrying. If **repair attempt 2** on the same gate still fails, halt immediately and persist `circuit_broken` in Layer 4.
   - **`circuit_reset` (No History Deletion)**: Never delete prior attempt logs or silently reset retry counters to `0`. A `circuit_broken` card may resume **only** after a human ruling or `docware-plan` re-plan appends an explicit `circuit_reset` record to the Layer 4 card stating: `original_failing_gate`, `prior_root_cause`, `new_strategy` (explaining why the new approach differs from the failed attempts), and `reset_approved_by` + timestamp.

## Steps

### Step 1: Boot `MEMORY.md`, Verify Blueprint Health, Scope, and Persisted Attempt History

1. Read root `MEMORY.md` and `docs/specs/INDEX.md` (`manage_memory.py boot`), locate the governing Living Blueprint from root `AGENTS.md`, and confirm `check_blueprint_health.py` exits `0`.

2. Load the Layer 4 `MIG-xx` card and any linked `docs/specs/SPEC-*.md` file (or verify all 5 Lightweight conditions). If the card is marked `circuit_broken` without a subsequent `circuit_reset` entry, stop immediately and ask for human review or re-planning.

3. Verify prerequisites, Wave 1 producer artifacts, and per-card path-scoped One-Way Door coverage, then read linked Layer 1 rules and Layer 3 contracts/`AC-xx` rows.

### Step 2: Implement Against Locked Contracts

1. Inspect existing modules and tests at the target seam before editing.

2. Implement the minimal clean change satisfying Layer 1 rules and Layer 3 contracts without touching out-of-scope high-risk paths.

3. For Wave 1 producer cards, export machine-readable contract artifacts (such as `openapi.json`) directly from live application source.

### Step 3: Execute Gates, Write Through to `MEMORY.md`, and Close Out or Hand Off

1. Run every required repository verification command plus `check_blueprint_health.py`.

2. On missing infrastructure, record `blocked_by_env`. On gate failures, persist each attempt to Layer 4 and halt at `circuit_broken` if repair attempt 2 fails.

3. Write verified session outcomes and any new pitfalls through to root `MEMORY.md` via `docware log "..."` / `docware note "..."` (or `python3 <blueprint_root>/scripts/manage_memory.py log "..."`), and update any active staged spec to `verified` via `docware spec done <SPEC>` (`manage_memory.py spec done <SPEC>`).

4. When all gates exit `0`:

   - **Lightweight Fast Lane (`solo` mode)**: Generate the `no_doc_impact` receipt when `enforce_contract_map: true` and finish cleanly without folding Blueprint prose.
   - **Standard / High-Risk Lane (`solo` mode)**: Hand off to **`docware-fold`** to cross-check `git diff` against Layers 1-3, fold newly discovered enduring pitfalls into Layer 2, record exact gate commands and `exit 0` evidence in Layer 4's `AC-xx` seal table, mark folded specs `folded`, and re-verify `check_blueprint_health.py` (`exit 0`).
   - **`team` mode**: Emit a structured YAML receipt per `references/worker-handover-protocol.md` (`ready_for_verify`, `blocked_by_spec_gap`, `blocked_by_env`, or `circuit_broken`, including any discovered drift or pitfall notes) on the assigned worktree branch.

## v1.5.0 Mandatory Reconciliation Receipt (Solo and Team)

Every code implementation closeout, including a Lightweight refactor when `enforce_contract_map: true`, must leave a machine-readable Layer 4 entry in reconciliation.json (`MEMORY.md`, `docs/memory/`, and `docs/specs/` updates are automatically excluded from `changed_paths` so session memory and staged specs never cause receipt friction).

Each receipt records:

- repository: the exact managed repository ID.

- changed_paths: every changed source/normative path in that repository; do not include the receipt file itself, `MEMORY.md`, `docs/memory/`, `docs/specs/`, or Agent bridge metadata.

- disposition: docs_updated, code_updated, ruling_pending, no_doc_impact, or docs_only.

- reason: a concrete non-empty explanation.

- verification: one or more exact commands or evidence references, with successful exit status where applicable.

- docs_updated: document anchors updated by this change, when applicable.

Use docs_updated when the normative docs were changed with the implementation. Use ruling_pending only after setting each affected contract to pending or drifted and leaving linked ACs unsealed. Use no_doc_impact for genuine internal-only refactors, with a reason explaining why externally observable behavior and linked ACs remain unchanged plus the test evidence. Use docs_only only when prose changed without implementation impact and that decision is explicit. A receipt with empty reason, empty verification, incomplete changed paths, or an unsupported disposition is invalid.

When an out-of-scope mismatch appears during coding or debugging, immediately persist it in `MEMORY.md` and a contract-specific DRIFT-xx row in Layer 4. Do not change Layer 1-3 directly; hand the drift ID and evidence to docware-fold. In team mode include the same fields in the worker handover, then ensure the coordinator folds them into the same project receipt and ledger.

Before finalizing, run the checker against the actual staged set. In embedded mode stage code, contract/docs, and receipt together. In standalone mode update the Blueprint repository receipt on disk with the managed code repository ID and every changed code path. Use --run-gates when the handoff requires real execution of the manifest's argv-array gates.

## Gotchas

- Deleting a file under `auth/`, `security/`, or `migrations/` (`git rm`) is a One-Way Door operation checked by L2/L3 gates; ensure the card's approved `scope:` explicitly covers that path.

## v1.5.0 Copyable Reconciliation Receipt

At closeout, keep every existing entry in reconciliation.json and append the current change. Contract source assertions use the exact "path" key; do not substitute "file". Verification objects require an integer exit_code of 0.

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

Use record_receipt.py to collect staged paths and append the entry:

```bash
python3 <blueprint>/scripts/record_receipt.py --root <blueprint> --repo <code-repository> --disposition no_doc_impact --reason "Internal-only refactor; public behavior is unchanged." --verify-cmd "python3 -m unittest discover -s tests"
```

Choose disposition and reason explicitly. Use repeated --verify for evidence references or --verify-cmd for commands that must execute successfully. For normative document changes, pass each changed Blueprint anchor with --docs-updated. If a new code file is unmapped, stop and hand it to docware-plan / docware-fold; do not bypass the map requirement.
