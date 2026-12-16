---
name: docware-fold
description: "Initialize, fold in place, and govern the four-layer Docware Living Blueprint plus universal Cross-Agent Memory Takeover (MEMORY.md <= 8 KB + docs/specs/ staged task specs). Exclusive writer for Layer 1 business truth, Layer 2 decision history, Layer 99 archives, and final Layer 4 AC sealing, decoupling routine session memory from milestone Blueprint folding (活态工程蓝图治理, 跨Agent记忆接管与写穿, 在途Spec三层解耦, 规范知识原地折叠, 证据封存)."
---

# Docware Fold

Software is defined in language. Code is its runtime output.
The Living Blueprint holds normative intent and contracts; code executes them; tests and verification evidence prove they match.

Govern the four-layer **Living Blueprint** alongside repository-root **`MEMORY.md`** and **`docs/specs/`** so any fresh human or AI coding agent (Claude Code, Gemini, Codex, Cursor, Windsurf, Kiro, WorkBuddy, Copilot, Trae, Cline, Roo, Qoder, etc.) shares one live memory system without private chat amnesia or folding intermediate task notes into the Blueprint every turn.

## Host-Agent Execution Boundary

This Skill is an instruction set executed by the currently active host Coding Agent; it is not a Docware agent or runtime. Use the host's available tools and native worker/worktree features only when the host explicitly provides them. Do not create or assume a Docware-specific model runtime, context manager, dispatcher, task scheduler, database, or dashboard. When a required host capability is unavailable, stop at the relevant blocker and report it rather than inventing a substitute platform.

## Three-Tier Knowledge Decoupling & Cross-Agent Memory Takeover

Docware prevents both cross-agent memory fragmentation and Blueprint churn by routing knowledge into three distinct tiers managed by the unified `docware` CLI (`scripts/docware_cli.py` and `scripts/manage_memory.py`):

1. **Tier 1 - Shared Hot Project Memory (`<repo>/MEMORY.md` <= 8192 bytes + `docs/memory/CHANGELOG-YYYY-MM.md`)**:

   - Canonical Turn-1 boot and end-of-session write-through target across **all** Coding Agents (`docware` / `manage_memory.py` for boot, and `docware note "..."` / `docware log "..."` / `manage_memory.py remember` for write-through).
   - Host private memory silos (`~/.claude/projects/.../memory/`, Gemini `memory_save`, Codex memory, IDE private notes) must hold only thin pointers to repository `MEMORY.md` (`manage_memory.py sync-host` / `--sync-host`). Oldest log entries auto-rotate into `docs/memory/CHANGELOG-YYYY-MM.md` beyond 20 items or 8 KB.

2. **Tier 2 - Staged Task Specifications (`<repo>/docs/specs/INDEX.md` + `SPEC-YYYYMMDD-<slug>.md`)**:

   - Iterative feature specs, RFCs, and multi-session task plans evolve freely under `docs/specs/` (`draft -> in_progress -> verified -> folded`) via `docware spec "<title>"` / `docware spec done <ID>` / `docware spec fold <ID>` (`manage_memory.py spec`) **without** requiring a Blueprint fold or `reconciliation.json` receipt on every turn.

3. **Tier 3 - Normative Living Blueprint (`01-*` through `04-*`)**:

   - Folded in place via `docware-fold` **only** at milestone/feature verification closure (`verified -> folded`) or when normative Layer 1 business rules, glossary terms, Layer 2 rejected decisions, or Layer 3 public contracts / `AC-xx` rows change.

## Write-Authority Matrix & Handoff Exit Rule

| Knowledge Target | Write Authority | Governance Rule |
| :--- | :--- | :--- |
| **Root `MEMORY.md` & `docs/specs/`** | All Docware skills via `manage_memory.py` | Hot memory `<= 8192` bytes; every `docs/specs/*.md` registered in `docs/specs/INDEX.md`. |
| **Layer 1 - End-State Spec** | **Exclusive: `docware-fold`** | Confirmed business rules, actors, workflows, and glossary terms. Zero code, zero SQL, zero patch residue. |
| **Layer 2 - Decision Ledger** | **Exclusive: `docware-fold`** | Superseded rules, rejected alternatives, rationale, date, ruling source, and experiential red lines. |
| **Layer 3 - Contract Baseline** | `docware-fold` (cross-layer shifts) / `docware-plan` (feature contracts) | `docware-fold` updates Layer 3 when Layer 1 intent changes; `docware-plan` locks technical schemas and 5-column `AC-xx` rows within approved Layer 1 boundaries. |
| **Layer 4 - Build Snapshot** | `docware-plan` (cards) / `docware-exec` (attempts) / **`docware-fold` (seal)** | `docware-fold` performs final `AC-xx` sealing with concrete verification evidence and compacts the focus board (`<= 100` lines). |
| **Layer 99 - Historical Archive** | **Exclusive: `docware-fold` (archive-sink only)** | Cold archive vault for retired PRDs, handoff logs, and pre-blueprint backups. Off-limits for listing, opening, or reading during normal tasks unless the human explicitly requests historical archaeology. |

**Handoff Exit Invariant**: Every `docware-fold` or `docware-plan` edit to the Blueprint must leave `check_blueprint_health.py` exiting `0` before handing off to the next lifecycle stage.

## Ambiguity Check, In-Place Folding & Supersession Traceability

1. **Never Invent Unconfirmed Business Semantics**: Before folding a user request or `verified` staged spec into Layer 1, check whether it conflicts with existing Layer 1 rules or leaves material domain edge cases undefined (for example timing anchors, in-flight state handling, rollback behavior, or retroactive scope). Ask the user to confirm those business semantics first instead of guessing.

2. **No Silent Arbitrary Overwrites**: Never overwrite an existing Layer 1 rule without an explicit user request, confirmed Ruling Card, or verified defect ruling.

3. **Mandatory Supersession Trail**: Whenever an existing Layer 1 rule or Layer 3 contract is **replaced or reversed** (rather than merely clarified), update the affected layers coherently as one complete knowledge change:

   - Rewrite Layer 1 in place so it states only current normative truth.
   - Append a row in **Layer 2 (`00-rejected-alternatives.md`)** recording the superseded rule, why it was replaced, the date, and the ruling source.
   - Add a 1-line summary in **Layer 4 (`Recent 5 Blueprint Folds`)**.

4. **Concrete Evidence Required Before Sealing**: `check_blueprint_health.py` enforces `[AC_UNVERIFIED_SEAL]`. Never mark a Layer 4 `AC-xx` row `SEALED` / `已封存` with placeholder cells (`-`, `TBD`, `待补充`); record the exact verification command and `exit 0` anchor.

## Steps

### Step 1: Reconcile Code & Docs on Initialization, or Load an Existing Blueprint

1. **Mandatory Initialization Reconciliation on Non-Empty Repos**: Never leave blank template placeholders (`SampleObject`, `示例标准词`, dummy `AC-01` only) over an existing codebase. When initializing a Blueprint on a repo that already has code:

   - If `docware-audit` has not run yet, inspect live code and any existing docs first (reverse-extracting domain rules, terms, states, and contracts directly from code when **zero docs exist**, or surfacing code-vs-doc mismatches for human ruling when docs and code disagree).
   - Run `scripts/init_blueprint.py` (`--topology embedded` or `standalone`, `--require-smoke-gate` when runnable test gates are missing so blocking `MIG-00` is created, `--write-thin-pointers` which also scaffolds root `MEMORY.md` and `docs/specs/INDEX.md`, and `--install-gates`), immediately populate Layers 1-4 with the reconciled baseline truth, register active in-flight specs in `docs/specs/INDEX.md`, archive superseded PRDs/handoffs into Layer 99, and list pre-existing high-risk directories in `guardrails.one_way_door_baseline_scopes` when needed for stationary full-tree scans.
   - **Three-Surface Human-First README Alignment**: Keep the repository's three documentation surfaces cleanly separated without split-brain duplication: root `README.md` is the human user and new-developer front door (splitting out `docs/USER_GUIDE.md` only when end-user operational tutorials outgrow `README.md`); `AGENTS.md` + `MEMORY.md` form the AI agent router and hot shared memory; and `blueprint/01..04` is the single normative and architectural source of truth (never create a parallel `docs/DEVELOPER_GUIDE.md` duplicating Layer 3 architecture and contracts). Ensure root `README.md` states the exact delivery form factor (library module, CLI, HTTP service, etc.), minimum compatible versus verified runtime versions, setup steps, at least one **verified copy-pasteable end-to-end runnable quickstart example** with expected output, plain-language active runtime rules and permissions (**reflecting currently active runtime reality only**, keeping unapproved `MIG-xx` pending targets in Layer 4 rather than leaking governance jargon to end users), and common error troubleshooting, closing with a brief 3-5 line contributor pointer to `AGENTS.md`, `MEMORY.md`, and `./blueprint/`.

2. When loading an existing Blueprint, run `python3 <blueprint_root>/scripts/manage_memory.py boot` (or read root `MEMORY.md` and `docs/specs/INDEX.md`) first, then read `blueprint.manifest.json` (`collaboration_mode`, topology, managed repositories, forbidden terms, and guardrail thresholds), Layer 4 (`Build Snapshot`), and relevant Layer 1-3 chapters. Never list, open, or read files inside Layer 99 (`99-historical-archive/` or `99-历史归档与过程留痕/`) during startup discovery or normal folding unless the human explicitly requests historical archive archaeology. To upgrade bundled `scripts/` (`check_blueprint_health.py`, `install_gates.py`, `record_receipt.py`, `manage_memory.py`) and advance `checker_min_version` without touching Layer 1-4 documents, run `scripts/init_blueprint.py --root <blueprint_root> --upgrade-scripts` (local script edits are protected unless `--force` backs them up to Layer 99).

### Step 2: Confirm Business Edge Cases & Fold Coherently Across Layers

1. Verify there are no unresolved business contradictions with existing Layer 1 chapters (and skip Blueprint folding altogether when the change is purely a routine `MEMORY.md` session handoff or an in-flight `docs/specs/SPEC-*.md` draft).

2. Update **Layer 1** in pure business language (splitting subdomain chapters before exceeding `default_max` 400 lines or `overview` 150 lines).

3. Record superseded rules and rejected designs in **Layer 2**.

4. Synchronize affected **Layer 3** state machines, schemas, UX skeletons, and complete 5-column `**AC-xx**` rows (ID, Scenario, Given, When, Then).

5. Mirror `**AC-xx**` rows 1-to-1 in **Layer 4**'s 4-column acceptance seal table and refresh the focus board (`<= 100` lines). When recording a human One-Way Door approval on an active `MIG-xx` card, always use a concrete path-anchored scope (at least one literal directory or filename segment without wildcards): `approved_by_human(@owner, YYYY-MM-DD, scope: <path_or_glob>)` (or `单向门已批准(@owner, YYYY-MM-DD, scope: <path_or_glob>)`).

### Step 3: Verify Code-Doc Parity, Persist Dynamic Discoveries, and Seal

1. **Diff-Against-Blueprint Parity Check**: Before sealing any change, compare actual code/schema/constant/permission diffs against Layers 1 and 3 and root `README.md` (plus `docs/USER_GUIDE.md` when present) so newly changed behaviors, entrypoints, defaults, active permissions, or error semantics never leave stale prose or broken quickstart code examples behind.

2. **Feed Persistent Project & Host Memory**: Fold newly discovered enduring pitfalls into **Layer 2 (`01-experiential-red-lines.md` / `01-实战踩坑与体验红线.md`)**, log out-of-scope code-vs-doc drift into **Layer 4 (`Pending Rulings` or an open `MIG-xx` card)**, write active focus/pitfalls/handoff notes through to root **`MEMORY.md`** via `manage_memory.py remember` (`--sync-host` when local host silos exist, keeping any host tool like Gemini `memory_save` strictly as a thin pointer to `MEMORY.md`), and transition folded staged specs in `docs/specs/INDEX.md` via `manage_memory.py spec set-status --file <SPEC> --status folded`.

3. Record verified artifacts, exact gate commands, and `exit 0` anchors in Layer 4's `AC-xx` seal table, marking completed `MIG-xx` cards `landed_and_sealed` / `已封存`. Check scripts and tests for hardcoded paths before archiving obsolete process docs into Layer 99, and keep managed-repo `AGENTS.md` thin pointers `<= 30` lines outside the Docware managed block.

### Step 4: Validate Structural Integrity, Memory Cap & L2/L3 Guardrails

1. Run `python3 <blueprint_root>/scripts/manage_memory.py check` (which validates `MEMORY.md <= 8192` bytes, `docs/specs/INDEX.md` 1-to-1 registration parity, and `check_blueprint_health.py`) and resolve all violations until it exits `0`.

2. Enable or refresh **L2** (Git `pre-commit` hook block) and **L3** (`.github/workflows/docware-blueprint-gate.yml` multi-commit CI workflow) via `python3 <blueprint_root>/scripts/install_gates.py --root <blueprint_root>`.

## v1.5.0 Contract Map, Receipts, and Fail-Closed Reconciliation

A newly initialized Blueprint sets enforce_contract_map: true and creates the Layer 3 contract-map.json and Layer 4 reconciliation.json. Existing v1.4.x manifests without this flag retain legacy behavior until explicitly upgraded.

1. Keep the three contract dimensions independent:

   - authority: confirmed or observed_unconfirmed.
   - reconciliation: aligned, drifted, or pending.
   - lifecycle: active, superseded, or retired.
   An active contract that is not both confirmed and aligned cannot support a SEALED linked AC. Every active drifted contract must have an open Layer 4 DRIFT-xx or MIG-xx row that names that exact contract ID.

2. Use JSON as the machine index, not a second prose specification. Each contract may contain repository / repositories, code_globs, doc_anchors, acceptance_ids, and optional source_assertions. Assertions are restricted to literal contains, not_contains, or regex checks. Keep complex behavior in the target repository's native tests; do not add language parsers or duplicate business semantics in the checker.

3. Reconcile both directions while keeping Tier-1/Tier-2 zero-friction. `MEMORY.md`, `docs/memory/`, and `docs/specs/` are recognized by `check_blueprint_health.py` and `record_receipt.py` as Docware memory/staged-spec metadata (validated for the 8 KB `MEMORY.md` cap and `docs/specs/INDEX.md` parity without requiring `reconciliation.json` entries). Before a code or normative Blueprint doc commit, write a Layer 4 receipt for every affected repository. Each receipt identifies repository, complete changed_paths, disposition, non-empty reason, non-empty verification, and any docs_updated anchors. Supported dispositions are docs_updated, code_updated, ruling_pending, no_doc_impact, and docs_only. no_doc_impact is valid only with a concrete explanation and verification evidence. New source files must match a contract code_globs or an intentional exclude_globs entry.

4. Respect Git topology. Every newly generated ordinary receipt in both embedded and standalone modes must include base_commit set to the full Git SHA immediately before that code delta. In embedded mode, stage the receipt in the same commit and let the checker read it from that commit's Git tree. A multi-commit CI range is evaluated commit-by-commit; each non-merge commit must contain its own exact, SHA-bound receipt, so a later receipt cannot retroactively explain an earlier commit. A single legacy embedded static fixture may omit base_commit only when it is the ledger's sole unbound entry; once the ledger has history, every matching receipt must bind to its own parent SHA. For local pre-commit during a merge, the checker compares the staged index tree with Git's automatic merge tree; CI applies the same comparison to the merge commit tree. When only reconciliation.json needs manual resolution, the merge can combine both branches' receipts because their business commits were already checked. When code or normative documents also need manual conflict resolution, that resolution-only delta must have its own exact receipt with base_commit equal to the merge's first-parent SHA; this binding prevents a branch's old receipt from being replayed for the merge resolution. The receipt file itself is excluded from its own changed_paths calculation. In standalone mode, keep receipts on the Blueprint repository and include a repository ID, all changed paths from the managed code repository, and base_commit set to the full Git commit SHA immediately before the code change. Append each new receipt to the existing receipts array and never replace earlier entries while their commits remain in supported CI history. CI checks every commit against the same retained receipt ledger, and an old receipt cannot be replayed after the code repository HEAD advances.
The generated .github/workflows/docware-blueprint-gate.yml is a built-in protected path: modification or deletion requires an active, path-scoped, human-approved MIG card even when user-configured one-way-door patterns omit it.

5. Run the declared gates deliberately. --run-gates executes each managed_repos[].gates entry as an argv array with shell=False and a timeout. Configure arrays such as ["python3", "-m", "unittest", "discover", "-s", "tests"]; never store Shell command strings. Gates execute in each managed repository's live working tree, not a materialized staged snapshot. Do not treat their result as evidence for partially staged file contents; fully stage each relevant file before relying on runtime gate results. A missing/empty gate or unavailable executable is a blocking check error, not a skipped pass.

6. Persist every discovered drift. solo and team both write newly discovered out-of-scope items to `MEMORY.md` and the Layer 4 DRIFT-xx ledger; the receipt and board entry remain until explicitly resolved or superseded. Fold confirmed rulings into Layer 1 / Layer 3 and experiential pitfalls into Layer 2.

7. Protect data before destructive migrations. Do not put DROP TABLE, TRUNCATE, or drop-column DDL in normal startup or schema initialization paths. A destructive one-shot migration requires a scoped human-approved MIG-xx card with non-empty data_preservation, idempotency, and rollback_plan, including evidence of backup validation or explicit confirmation that the data is disposable.

## Gotchas

- `check_blueprint_health.py` verifies **Structural Integrity** (files, terms, leakage, line limits, `MEMORY.md` 8 KB ceiling, `docs/specs/INDEX.md` registration parity, `AC-xx` table completeness/seals, shadow specs, and concrete path-scoped One-Way Door diffs across `ACMRD`); **Contract Consistency**, **Knowledge Quality**, and **Runtime Conformance** still require schema checks, semantic review, and repository test suites.

## v1.5.0 Contract and Receipt Examples

Contract-map source assertions identify the source file with "path" (not "file"). A receipt is appended to the existing ledger, not substituted for prior commit history. Successful verification objects use integer exit_code 0.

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

For staged closeout, scripts/record_receipt.py collects exact changed paths, excludes its own ledger file, `MEMORY.md`, `docs/memory/`, `docs/specs/`, and Agent bridge metadata, checks new source paths against code_globs / exclude_globs, and appends the receipt. The caller must provide an explicit disposition, reason, and verification.
