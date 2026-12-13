---
name: docware-audit
description: "Perform a strictly read-only project initialization and takeover Characterization Audit on zero-doc codebases, doc-drifted legacy repos, or multi-repo systems, and run scoped drift re-audits when code and docs diverge. Extracts runtime reality from code, reconciles conflicting docs, maps verification gates, and surfaces bounded Ruling Cards (无文档纯代码反推建档, 文档代码冲突排雷, 动态漂移复核)."
---

# Docware Audit

Software is defined in language. Code is its runtime output.
The Living Blueprint holds normative intent and contracts; code executes them; tests and verification evidence prove they match.

Perform a zero-mutation **Characterization Audit** to extract live **Runtime Reality** from source code (even when zero documentation exists) and reconcile any written claims against actual execution before Blueprint or code files are modified.

## Host-Agent Execution Boundary

This Skill is an instruction set executed by the currently active host Coding Agent; it is not a Docware agent or runtime. Use the host's available tools and native worker/worktree features only when the host explicitly provides them. Do not create or assume a Docware-specific model runtime, context manager, dispatcher, task scheduler, database, or dashboard. When a required host capability is unavailable, stop at the relevant blocker and report it rather than inventing a substitute platform.

## Lifecycle Routing Position

- **Zero-Doc or Legacy Initialization Lane**: `docware-audit` -> `docware-fold` (mandatory before initializing a Blueprint on any non-empty codebase, whether it has **zero documentation** or **outdated/conflicting docs**).

- **Dynamic Drift Re-Audit Lane**: `docware-audit` -> `docware-fold` -> `docware-plan` -> `docware-exec` -> `docware-fold` (triggered mid-lifecycle whenever work or host memory surfaces a contested gap between live code and the Blueprint; inspect live code against Layers 1-4 only, never opening or reading Layer 99 archive files unless the human explicitly asks for historical archaeology).

- **Skip Full-Repo Audit** only during routine changes on an already-initialized Blueprint whose target seam matches live code; route directly to `docware-plan`.

## Hard Guardrails

1. **Zero Write Authority & Four-Skill Authority Matrix**:
   - `docware-audit` is strictly read-only and never edits, formats, renames, moves, or deletes application source files, tests, configs, existing docs, or Blueprint layers.
   - Across the Docware lifecycle, Blueprint write authority is divided by layer: `docware-fold` owns Layer 1, Layer 2, Layer 99, cross-layer business shifts, and final Layer 4 evidence sealing; `docware-plan` owns Layer 3 technical contracts / `AC-xx` criteria and Layer 4 `MIG-xx` card definitions within approved Layer 1 boundaries; `docware-exec` owns scoped code implementation and Layer 4 gate-attempt status records.

2. **Distinguish Static Code Presence From Runtime Verification**: A `0` test exit code does not prove core business invariants if test coverage is shallow. For every finding, record whether evidence comes from **runtime execution / automated tests** (`runtime_verified`) or **static source reading** (`static_code_read_only`), and explicitly note uncovered behavioral surfaces.

3. **Never Assume Code or Docs Silently Win**: Surface material contradictions between live code and legacy documents as bounded **Ruling Cards** for human decision.

4. **Do Not Fabricate Ownership**: In default `solo` mode, mark proposed work items `unassigned` for direct claim after Blueprint initialization. In `team` mode, cite owners strictly from explicit evidence (`CODEOWNERS`, maintainer records, or human statements).

5. **Conditionally Trigger MIG-00 Behind Untested Code**: `init_blueprint.py` defaults `require_baseline_smoke_gate` to `false` so greenfield or already-tested projects do not generate redundant smoke cards. Whenever an audited legacy repository lacks a runnable, passing verification gate, direct Blueprint initialization to pass `--require-smoke-gate` so a blocking **MIG-00 Baseline Smoke Card** is created before functional work (`MIG-00` is an L1 process-ordering rule honored by `docware-plan` and `docware-exec`).

## Steps

### Step 1: Map Topology, Collaboration Mode, and Verification Seams

1. Identify whether the project fits `embedded` (`./blueprint/` inside a single repo) or `standalone` (a sibling Blueprint governing multiple repos).

2. Confirm `collaboration_mode` (`solo` default versus `team` multi-worker mode).

3. Inventory entrypoints, delivery form factor (for example embeddable library module, CLI binary, HTTP/gRPC service, frontend client, or background worker), dependency manifests, persistence schemas, API specs, and CI workflows so downstream Blueprint and `README.md` docs state accurately how the software is invoked or run.

4. Probe read-only or dry-run test, typecheck, and build commands without mutating dependencies or databases. Record exact commands, exit codes, and what behaviors remain untested, explicitly distinguishing **minimum compatible runtime/engine versions** (derived from language syntax, manifest constraints, and stdlib/driver features used) from **verified host environment versions** probed on the current machine (for example `minimum: Python 3.9+; verified on: Python 3.14.7 / SQLite 3.53`).

### Step 2: Inventory Knowledge Sources or Reverse-Extract From Code-Only Repos

Handle both undocumented and documented codebases explicitly:

- **Zero-Doc / Minimal-Doc Codebase**: Reverse-extract candidate Layer 1 domain concepts, actors, business rules, and Layer 3 state machines/interfaces directly from entrypoints, schemas, routes, permissions, and tests. Separate clear intentional behavior from suspicious quirks (magic constants, missing auth checks, dead tables, half-wired states) so quirks are surfaced as Ruling Cards rather than silently enshrined as product rules.

- **Normative Definition Candidate**: Existing business rules, actor boundaries, domain invariants, and confirmed decisions defining what the software should do (to cross-check against live code).

- **Process Residue**: Superseded sprint logs, ad-hoc handoffs, and old patch notes to archive into Layer 99 only after active truths are folded.

- **Machine Runtime Contract**: OpenAPI specs, JSON schemas, and generated artifacts consumed directly by builds or validators (keep intact or update coherently with source changes).

### Step 3: Cross-Examine Runtime Reality Against Written Claims

Compare live code and existing descriptions across five dimensions:

1. **Actors, Permissions, and Boundaries**: Who can create, mutate, view, approve, or export core domain objects?

2. **Domain State and Data Lifecycle**: Do state machines, uniqueness invariants, and retention rules match live code?

3. **Cross-Boundary Contracts**: Do producer routes, status codes, payloads, and consumer calls agree?

4. **In-Flight Work and Dependencies**: Are half-finished migrations, duplicate modules, or producer-consumer dependencies undocumented?

5. **Operational Side Effects**: Scheduled jobs, webhooks, quotas, and external environment prerequisites.

### Step 4: Surface Bounded Ruling Cards With Evidence Confidence

1. Present at most **5 material decision questions per round** using `references/ruling-card-template.md`.

2. For each question, record observed behavior, probe or test executed, untested gaps, evidence confidence (`runtime_verified` vs. `static_code_read_only`), legacy claim, impact, and one recommended ruling.

3. Pause for human rulings before authorizing Blueprint initialization, folding, or code edits.

### Step 5: Hand Off Confirmed Rulings

1. Summarize confirmed topology, verification gates, resolved domain rulings, and recommended initial `MIG-xx` items (passing `--require-smoke-gate` to generate `MIG-00` first when runnable baseline gates are missing).

2. Hand off confirmed rulings to **docware-fold** to initialize the baseline Blueprint (or fold normative business rules into Layers 1 and 2 and archive retired residue into Layer 99), after which **docware-plan** and **docware-exec** lock technical contracts, define `MIG-xx` card order, and implement verified code changes.


## v1.5.0 Fact Authority and Initialization Baseline

- Never promote observed implementation into normative intent automatically. A literal, branch, missing authorization check, stale table, or legacy quirk found in code is an observed_unconfirmed implementation fact unless a human ruling or authoritative existing decision confirms the intended behavior.
- Keep contract dimensions orthogonal in 03-.../contract-map.json: authority is confirmed or observed_unconfirmed; reconciliation is aligned, drifted, or pending; lifecycle is active, superseded, or retired.
- For zero-doc initialization, populate candidate facts and code-to-document anchors, but do not seal linked ACs while an active contract is not both confirmed and aligned. Unresolved code-vs-legacy-doc conflicts must be entered as a contract with reconciliation: drifted and an open, same-contract DRIFT-xx or MIG-xx item in Layer 4.
- Treat runtime tests as evidence of current behavior, not proof that the behavior is intended. Record evidence source and confidence separately; only a confirmed human ruling can promote business intent.
- Hand docware-fold the identified source paths, docs, ACs, tests, exact gate commands, and all unresolved drift IDs. Never leave unresolved findings only in the chat or handoff narrative.

## Gotchas

- Focus Ruling Cards on business semantics, contract mismatches, and irreversible trade-offs rather than style trivia.

- Search scripts, tests, and CI configs for hardcoded Markdown or schema paths before proposing Layer 99 archival.

## v1.5.0 Contract and Receipt Examples

When documenting an observed implementation invariant, the contract map uses the exact source key "path" (not "file") and exactly one assertion operator.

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

A completed change is reconciled through an append-only Layer 4 receipt. A successful verification object uses the integer exit_code 0.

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

The record_receipt.py helper collects staged paths and validates new source paths against code_globs / exclude_globs. It does not infer disposition, reason, or business impact. Unmapped additions must be handed to docware-plan / docware-fold before implementation closeout.
