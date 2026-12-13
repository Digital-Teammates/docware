# Docware

Docware adds enforceable project-contract and evidence gates to AI coding-agent repositories. At local commit and CI, it can block unreported source drift, unmapped new files, destructive DDL in normal startup paths, and destructive migrations that lack recovery evidence.

Four composable Agent Skills maintain the project-side Blueprint; optional Git hooks and CI checks turn confirmed contracts into verifiable delivery constraints.

**Software is defined in language. Code is its runtime output.**
*The Living Blueprint holds normative intent and contracts; code executes them; tests and verification evidence prove they match.*

English | [简体中文](./README.zh-CN.md)

**Quick Navigation**: [60-Second Example](#a-60-second-end-to-end-example) · [Quick Start & Tutorial](#quick-start--5-minute-hands-on-tutorial) · [Troubleshooting](#common-gate-errors--one-step-troubleshooting) · [Living Blueprint](#living-blueprint-the-project-side-knowledge-structure) · [Four Skills](#using-the-four-skills-routing--write-authority) · [Optional Guardrails](#optional-engineering-guardrails-host-managed)

Docware is a **collection of four composable Agent Skills** for existing AI Coding Agents. The Skills guide a host agent to audit a codebase, organize confirmed software knowledge into a project-side Living Blueprint, plan changes against it, and implement and verify them. Docware does not provide its own agent, model runtime, context manager, task scheduler, database service, or dashboard; execution and orchestration remain with the host agent and its native tools.

When humans build software with AI coding agents, the knowledge that defines the product—business rules, edge-case decisions, API contracts, defect rulings, and acceptance criteria—scatters across chat transcripts, stale PRDs, commit messages, and developer memory. Every fresh agent session starts half-blind and risks breaking undocumented invariants.

Docware keeps its deliverable separate from the artifacts created in a target repository: the four Skills are the product; the Living Blueprint is the project-side document structure they help maintain; helper scripts only support installation, initialization, checks, packaging, and optional Git/CI guardrails.

| Layer | Role in Docware | Concrete Artifact |
| :--- | :--- | :--- |
| **1. Core Deliverable** | Four composable Agent Skills for existing coding agents: audit, fold, plan, and execute. | docware-audit · docware-fold · docware-plan · docware-exec |
| **2. Project-Side Knowledge Format** | A Markdown document structure that the Skills help the host agent maintain in the target repository; it is not a Docware service or runtime. | **Living Blueprint** (four active layers + read-only archive) |
| **3. Optional Helpers** | Small installation, initialization, validation, packaging, and optional Git/CI guardrail tools. They support the Skills and do not replace host-agent capabilities. | Installer · Python scripts · optional L1-L3 guardrails |

*Note: `README.md` and `README.zh-CN.md` are maintained as strict bilingual mirrors of the same product definition.*

## A 60-Second End-to-End Example

Suppose you tell your coding agent: *"Change unpaid order cancellation from 30 minutes to 15 minutes, and release reserved inventory immediately."*

Without Docware, the agent guesses unspecified edge cases, edits a constant in code, leaves an old PRD saying `30 minutes`, and buries the change in today's chat window. Next week, another session reads the old PRD and "fixes" the code back to `30 minutes`.

With Docware (`solo` default mode):

1. **Check Business Ambiguities & Fold Normative Intent (`docware-fold`)**: Checks existing Layer 1 rules first and confirms unstated business semantics with you instead of guessing (*"15 minutes from order creation; orders already in payment callback stay locked; existing open orders keep their original 30-minute window"*). Once confirmed, rewrites `01-end-state-spec/` **in place** to `15 minutes` and records the superseded `30-minute` rule + rationale in `02-decision-ledger/`.
2. **Lock Deterministic Contract (`docware-plan`)**: Locks `POST /orders/{id}/cancel` (`409 ORDER_CANCEL_WINDOW_EXPIRED`), state transition `PENDING_PAYMENT -> CANCELLED`, and 5-column acceptance criterion `**AC-04**` in `03-contract-baseline/`, creating card `MIG-04` in `04-build-snapshot/` and passing `check_blueprint_health.py` (`exit 0`).
3. **Implement, Verify & Seal (`docware-exec` -> `docware-fold`)**: Implements the route and test, runs repository tests (`exit 0`) plus `check_blueprint_health.py` (`exit 0`), and seals `**AC-04**` with the exact test command and exit result in Layer 4.
4. **Zero-Chat Takeover Next Week**: Any brand-new coding agent session (Claude Code, Codex, Antigravity, Cursor, Copilot) reads `AGENTS.md -> Living Blueprint` and immediately knows the `15-minute` rule, why `30 minutes` was retired, the exact `409` schema, and which test proves `AC-04`.

## Quick Start & 5-Minute Hands-On Tutorial

**Delivery Form Factor & Requirements**: Docware is a purely local, daemon-free, zero-dependency toolkit consisting of **four Markdown Agent Skills plus Python standard-library CLI scripts** (no `pip install` or `npm install` required).
- **Python**: Minimum compatible version `3.9+` (standard library only).
- **Git**: `Git 2.38+` is required when enabling optional `L2/L3` merge-tree physical gates.

```bash
# Check local toolchain & clone repository
python3 --version && git --version
git clone https://github.com/<your-org>/docware.git
cd docware
```

### Path A: 5-Second Zero-Config Sandbox Replay (No AI Agent Setup Needed)

To see Docware work before touching any project, run the bundled [InvoiceHub reproducible demonstration](./examples/invoice-hub/README.md). It creates an isolated temporary Git sandbox, replays 5 rounds of synchronized code-and-contract evolution, and verifies two negative interceptions:

```bash
python3 examples/invoice-hub/run_demo.py
```

Expected output confirming your local environment and all core gates work:

```json
{
  "evolution_rounds_passed": 5,
  "contract_drift_blocked": true,
  "startup_destructive_ddl_blocked": true,
  "overall": "PASS"
}
```

### Path B: End-to-End Hands-On Walkthrough in Your Real Repository

#### Step 1: Install Docware into your target repository

```bash
# Install the 4 Skills + L1 multi-agent startup router (add --install-gates once a Blueprint exists to wire Git pre-commit & CI gates)
./install.sh -p /path/to/your/repo -a agy,claude,codex,cursor

# (Optional CLI-first bootstrap) Initialize an embedded Living Blueprint and run the health check directly;
# or skip this command and let your Coding Agent run a read-only audit first in Step 2
python3 skills/docware-fold/scripts/init_blueprint.py \
  --root /path/to/your/repo/blueprint \
  --topology embedded \
  --lang en \
  --name "MyService" \
  --write-thin-pointers
python3 /path/to/your/repo/blueprint/scripts/check_blueprint_health.py
```

#### Step 2: Copy-paste these prompts into your Coding Agent (Claude Code / Codex / Antigravity / Cursor)

Open your coding agent inside `/path/to/your/repo` and run through a complete lifecycle:

1. **First-Time Read-Only Takeover Audit (triggers `docware-audit`, zero file edits)**:
   ```text
   Audit this repository read-only under the Docware protocol: identify its actual delivery form factor and minimum compatible runtime versions, surface all conflicts between live code and existing docs, and give me bounded Ruling Cards.
   ```
2. **Confirm Rulings & Initialize Baseline (triggers `docware-fold`)**:
   ```text
   Ruling confirmed: treat current live code behavior as authoritative, initialize an embedded Living Blueprint, enable Git/CI and real test gates, archive superseded docs into Layer 99, map active contracts, update root README.md with a runnable human-first quickstart, verify Blueprint health, and commit the baseline.
   ```
3. **Daily Feature & Contract Evolution (runs `Fold -> Plan -> Exec -> Fold` with One-Way Door protection)**:
   ```text
   New requirement: shorten the unpaid order auto-cancellation window from 30 minutes to 15 minutes. Fold the rule change, lock the contract and AC tests, update README.md and the reconciliation receipt, and commit. (If any change hits a high-risk One-Way Door path such as auth/ or migrations/, the agent automatically halts at awaiting_one_way_door_approval until you approve the exact scope.)
   ```
4. **Zero-Chat Takeover in a Fresh Session Next Week (or in a Different Agent Tool)**:
   ```text
   Read the Living Blueprint Layer 4 focus board and active migration cards, implement the next ready item, and pass all verification gates. (Requires zero prior chat history and never opens Layer 99 cold archive files.)
   ```

### Three-Surface Documentation Positioning in Governed Repositories

Docware avoids scattering duplicate `docs/DEVELOPER_GUIDE.md` files or incremental patch notes across a project, keeping three clean surfaces backed by one normative core:

| Surface | Primary Audience | What Belongs Here | Anti-Split-Brain Boundary |
| :--- | :--- | :--- | :--- |
| **`README.md`** (split out `docs/USER_GUIDE.md` only when tutorials outgrow one file) | **Human users, evaluators, new developers** | Exact delivery form factor (library / CLI / HTTP service), runtime requirements, **verified copy-pasteable quickstart example**, plain-language **currently active runtime rules & permissions**, and common troubleshooting | Never leaks unapproved `MIG-xx` pending targets or internal gate jargon into user sections; verified against code changes during `docware-fold` closeout |
| **`AGENTS.md`** (and native IDE bridges) | **AI Coding Agents** | Startup routing thin pointer, 5-condition tier classification, Layer 99 cold-archive no-read rule, and gate commands | Strictly for agent workflow routing; humans never need to read it to use the software |
| **`blueprint/01..04`** | **Architects, developers, AI Agents** | Layer 1 pure product truth; Layer 2 decision ledger & pitfalls; **Layer 3 developer architecture, module layout, runtime baseline, schemas & 5-column `AC-xx` matrix**; Layer 4 active `MIG-xx` cards & receipts | Single normative and architectural truth (replaces redundant `docs/DEVELOPER_GUIDE.md`); Layer 99 is a cold archive sink |


## v1.5.0 Contract Mapping and Commit Receipts

When you enable the optional L2/L3 gates, a code change must be reconciled against the project-side contract map. This is an explicit governance step, not an optional chat summary:

- `contract-map.json` maps confirmed contracts to source paths, document anchors, acceptance IDs, and optional source assertions.
- `reconciliation.json` is an append-only evidence ledger. Each receipt records the exact changed paths, an explicit disposition and reason, verification evidence, and any changed documentation anchors.
- `record_receipt.py` collects staged paths, warns about newly added source files not covered by `code_globs` or `exclude_globs`, and appends a receipt. It does not invent the business disposition or rationale.

Install the optional gates for a project:

```bash
./install.sh -p /path/to/your/repo -a agy,claude,codex,cursor --install-gates
```

After staging an implementation change, generate its receipt:

```bash
python3 /path/to/your/repo/blueprint/scripts/record_receipt.py \
  --root /path/to/your/repo/blueprint \
  --repo /path/to/your/repo \
  --disposition no_doc_impact \
  --reason "Internal refactor; public behavior is unchanged." \
  --verify-cmd "python3 -m unittest discover -s tests"
```

Choose `disposition` and `reason` explicitly. Repeat `--verify` for additional evidence references, `--verify-cmd` for commands that must execute with exit code `0`, and `--docs-updated` for each changed normative Blueprint anchor. A new unmapped source path must be planned into `code_globs` or `exclude_globs` before it can be reconciled.

### Local L2 versus CI L3 responsibilities

- **L2 local gate** checks the current staged delta. For an ordinary commit, the receipt must exactly match that commit's changed paths. After a conflicted merge, the checker compares the automatic merge tree with the resolved index and requires a separate receipt for code/document resolution-only paths, bound to the merge's first-parent `base_commit`. A conflict limited to `reconciliation.json` combines the branch ledgers without a duplicate business receipt.
- **Automatic merge hook forwarding** is also handled: Git may run `pre-merge-commit` before writing `MERGE_HEAD`. When a hook chain forwards into `pre-commit`, Docware recognizes `GIT_REFLOG_ACTION=merge ...` and compares the index against Git's automatic merge tree, rather than misclassifying a multi-commit branch as one ordinary commit.
- **L3 CI gate** checks the complete PR or push commit range, commit by commit. A local `git commit --no-verify` bypasses a local hook; it does not bypass a required CI status check. Protect the default branch with required status checks and reviews.

Merge-tree validation requires **Git 2.38 or newer**. Destructive migrations additionally require an active, path-scoped approval and recovery details: `data_preservation`, `idempotency`, and `rollback_plan`. `--run-gates` executes the configured argv-array verification commands with `shell=False`; it does not convert shell command strings into trusted commands. These gates run against each managed repository's live working tree, not a materialized staged snapshot. Do not treat the result as proof of staged contents when a file is partially staged; stage the complete file before relying on the gate result.

### Common Gate Errors & One-Step Troubleshooting

| Gate Error Code | Plain-Language Meaning | One-Step Fix |
| :--- | :--- | :--- |
| `[CODE_DOC_SYNC_REQUIRED]` / `[DOC_CODE_SYNC_REQUIRED]` | Staged code or normative doc changes lack a `reconciliation.json` receipt bound to the pre-change `HEAD` SHA and exact changed paths | Stage all intended files (`git add`), then run `record_receipt.py` with explicit `--disposition`, `--reason`, and `--verify-cmd` |
| `[UNMAPPED_NEW_CODE_FILE]` | A newly added source file matches neither any contract's `code_globs` nor `exclude_globs` in `contract-map.json` | Map the path/glob under the owning contract's `code_globs` (or `exclude_globs` for non-contract support files) in Layer 3 `contract-map.json` and stage it |
| `[CONTRACT_ASSERTION_DRIFT]` | Source code failed a `contains`, `not_contains`, or `regex` assertion on an active `confirmed` + `aligned` contract | Revert the accidental code drift, or run `docware-fold` / `docware-plan` to update the Blueprint rule, contract assertion, and receipt together |
| `[ONE_WAY_DOOR_BLOCKED]` | Added, modified, renamed, or deleted a file matching `auth/`, `security/`, `migrations/`, `DROP/ALTER TABLE`, or the protected CI workflow without active scoped human approval | Ask the human owner for approval, then record `approved_by_human(@owner, 2026-12-13, scope: <concrete_path>)` on the active Layer 4 `MIG-xx` card |
| `[BOOT_PATH_DESTRUCTIVE_DDL]` / `[MIGRATION_DATA_PRESERVATION_MISSING]` | Placed `DROP TABLE` / `TRUNCATE` inside startup `schema.sql`, or omitted recovery fields on a destructive one-shot migration card | Move destructive DDL into a one-shot `migrations/` script and populate non-empty `data_preservation`, `idempotency`, and `rollback_plan` on the approved `MIG-xx` card |
| `[GIT_CHECK_ERROR] ... Git 2.38+` | Local or CI Runner Git is older than `2.38` when merge-tree comparison is invoked | Upgrade Git to `2.38` or newer (`git --version`) and rerun |

## Living Blueprint: The Project-Side Knowledge Structure

```text
<Project>-Blueprint/                 # or <repo>/blueprint/ in embedded topology
├── blueprint.manifest.json          # Topology, collaboration_mode (solo|team), repos & guardrails
├── AGENTS.md                        # Root protocol (embedded puts <=30-line thin pointer at ../AGENTS.md)
├── 01-end-state-spec/               # Layer 1: current product behavior & domain glossary (zero code/SQL)
├── 02-decision-ledger/              # Layer 2: superseded rules, rejected options & experiential red lines
├── 03-contract-baseline/            # Layer 3: stack baseline, UX states, state machines, APIs & AC-xx matrix
├── 04-build-snapshot/               # Layer 4: <=100-line focus board, AC seal table & MIG-xx work cards
├── 99-historical-archive/           # Layer 99: cold archive sink; off-limits for reading during normal tasks
└── scripts/
    ├── check_blueprint_health.py    # L2 structural, AC-table, shadow-spec & scoped One-Way Door validator
    ├── install_gates.py             # Optional L2 Git pre-commit & L3 multi-commit CI gate installer
    └── record_receipt.py            # Staged-path receipt helper for embedded & standalone Blueprints
```

### Three Kinds of Software Truth & Conflict Resolution

Real engineering projects have three distinct layers of truth that can diverge:

- **Normative Intent (Layer 1)**: What the product is supposed to do in plain business language.
- **Engineering Contracts (Layer 3)**: Deterministic schemas, state machines, and observable 5-column `AC-xx` acceptance rules.
- **Runtime Reality (Code & Tests)**: How the live codebase actually executes today (`runtime_verified` vs. `static_code_read_only`).

Whenever **Runtime Reality** and **Blueprint descriptions** conflict—or a new request leaves business semantics underspecified—neither silently wins and agents never invent rules: conflicts surface as bounded **Ruling Cards** (`docware-audit` or `blocked_by_spec_gap`), the human decides, and either `docware-fold` updates normative truth or `docware-plan` -> `docware-exec` fixes the code regression.

### In-Place Folding With Supersession Traceability

`docware-fold` updates the affected Blueprint layers coherently as one complete knowledge change and verifies structural consistency before handoff, keeping active specs clean while preserving auditability:

- **No silent overwrites**: Existing Layer 1 rules change only from an explicit user request, confirmed Ruling Card, or verified defect ruling.
- **Clean active truth + explicit supersession trail**: Layer 1 is rewritten in place (zero `"deprecated"` or `"changed from"` residue), while any replaced or reversed rule is logged in **Layer 2 (`00-rejected-alternatives.md`)** with date, rationale, and ruling source, plus a summary line in **Layer 4 (`Recent 5 Blueprint Folds`)** backed by Git history.

## Using the Four Skills: Routing & Write Authority

### 1. Lifecycle Routing Lanes

Agents route by task scenario rather than running all four skills mechanically:

| Scenario | Routing Path | Purpose |
| :--- | :--- | :--- |
| **Unfamiliar / Legacy Takeover** | `docware-audit` -> `docware-fold` | Reconcile live code vs. scattered docs read-only (grading runtime vs. static evidence), resolve `<= 5` Ruling Cards per round, initialize Blueprint (passing `--require-smoke-gate` for `MIG-00` when runnable tests are missing) |
| **Feature or Contract Evolution** | (`docware-fold` if Layer 1 changes) -> `docware-plan` -> `docware-exec` -> `docware-fold` | Confirm business edge cases, lock Layer 3 contracts & `AC-xx` before coding, implement & run gates, then seal verified evidence |
| **Defect or Description Drift** | (`docware-audit` if contested) -> `docware-fold` -> `docware-plan` -> `docware-exec` -> `docware-fold` | Determine whether spec or code is wrong first, then align contracts, code, and verification evidence |

### 2. Three Change Tiers (Five-Condition Lightweight Gate)

Trivial fixes should not require an 11-field `MIG-xx` card, yet a loose shortcut would let agents smuggle behavioral changes past contract planning. Docware enforces five strict conditions on the fast lane:

- **Lightweight Tier** (skip new `MIG-xx` card; implement & run existing gates directly): Permitted **only when ALL five hold**:
  1. Zero Layer 1 business rule, actor permission, or canonical glossary change;
  2. Zero Layer 3 API route, request/response field, state transition, or `AC-xx` change;
  3. **Zero change to observable runtime behavior covered by existing `AC-xx` boundaries** (no silent edits to default auth branches, error semantics, cache TTL, or background scheduling);
  4. Single repository only (zero cross-repository consumer impact);
  5. Matches zero `guardrails.one_way_door_patterns` across added, modified, renamed, or deleted files (`ACMRD`)—defaulting to 7 patterns (`migrations/`, `alembic/`, `prisma/migrations`, `DROP TABLE`, `ALTER TABLE`, `auth/`, `security/`) and extensible per project (for example `openapi.json`).
- **Standard Tier**: Lock Layer 3 contracts and 5-column `AC-xx` rows in `docware-plan` -> implement and verify in `docware-exec` -> seal with command evidence in `docware-fold`.
- **High-Risk Tier**: Full `MIG-xx` card + **Contract-First Waves** (Wave 1 Producer exports and verifies its contract before Wave 2 Consumer starts) and/or **per-card path-scoped One-Way Door approval** (`approved_by_human(@owner, YYYY-MM-DD, scope: <paths>)`, anchored to at least one literal directory or file segment) in Layer 4 before coding.

### 3. Write-Authority Matrix, Handoff Exit Rule & Circuit-Reset Protocol

| Blueprint Target | Authorized Writer(s) | Governance Rule |
| :--- | :--- | :--- |
| **Layer 1 (`End-State Spec`)** | **`docware-fold` only** | Pure business truth; `Audit`, `Plan`, and `Exec` are strictly read-only |
| **Layer 2 (`Decision Ledger`)** | **`docware-fold` only** | Rejected options, superseded rules, and experiential red lines |
| **Layer 3 (`Contract Baseline`)** | `docware-fold` / `docware-plan` | `docware-fold` handles cross-layer business shifts; `docware-plan` locks technical schemas & 5-column `AC-xx` rows within approved Layer 1 rules |
| **Layer 4 (`Build Snapshot`)** | `docware-plan` / `docware-exec` / `docware-fold` | `Plan` defines card dependencies and execution order for the host agent; `Exec` persists gate attempt logs; **`Fold` performs final `AC-xx` evidence sealing** |
| **Layer 99 (`Historical Archive`)** | **`docware-fold` only** | Read-only vault for retired legacy documents and pre-upgrade script backups |

- **Handoff Exit Invariant**: Whoever mutates the Blueprint (`docware-fold` or `docware-plan`) must leave `check_blueprint_health.py` exiting `0` before handoff; `docware-exec` refuses to start while Blueprint health fails.
- **Halting & Circuit-Reset Rules**:
  - **`blocked_by_env`**: Missing external prerequisites (DB daemon, credentials, network service, toolchain binary) halt immediately at attempt 0 without burning repair retries.
  - **`circuit_broken`**: Deterministic gate failures persist every attempt (`command`, `exit_code`, `failure_summary`) on the Layer 4 card and halt after repair attempt 2 on the same gate.
  - **`circuit_reset`**: Attempt logs are never deleted to reset counters; resuming a `circuit_broken` card requires appending a `circuit_reset` entry recording `original_failing_gate`, `prior_root_cause`, `new_strategy`, and `reset_approved_by` + timestamp.

## Measuring Effectiveness: Lean Six-Link Traceability & Dual Metrics

Docware achieves full six-link traceability without forcing humans or agents to maintain six separate ID prefixes—combining two Blueprint IDs (`**AC-xx**` + `MIG-xx`) with native Git and test anchors:

`Requirement/Ruling Origin (Layer 2/4 log)` $\rightarrow$ `Confirmed Business Rule (Layer 1)` $\rightarrow$ `Contract & 5-Column AC-xx (Layer 3)` $\rightarrow$ `Code Change (MIG-xx + Git SHA)` $\rightarrow$ `Gate Execution (command + exit 0)` $\rightarrow$ `Verified AC-xx Seal (Layer 4)`

1. **Blueprint Closed-Loop Verified Delivery Rate**:
   $$\text{Closed-Loop Verified Delivery Rate} = \frac{\text{Accepted changes with complete 6-link Blueprint traceability}}{\text{All accepted behavior- or contract-changing deliveries}}$$
2. **Cross-Session Takeover Success Rate** *(Co-Primary Knowledge Metric)*: Share of brand-new coding agent sessions that accurately resume, modify, and verify software from repository descriptions alone without prior chat transcripts.

Supporting diagnostic indicators: **Description Coverage**, **First-Pass Agent Acceptance Rate**, and **Description Drift Rate**. See [METRICS.md](./METRICS.md) for the formal statistical protocol (multi-AC card weighting, rollback deduction, and blind Cross-Session Takeover benchmark rules).

## Optional Engineering Guardrails (Host-Managed)

### 1. Solo Mode (Default), Team Mode & Tracker Independence

- **`solo` mode (`"collaboration_mode": "solo"`, default)**: The active coding agent session claims ready `unassigned` cards directly and runs `Plan -> Exec -> Fold` in one continuous loop.
- **Team mode (opt-in)**: Docware defines per-card ownership boundaries and receipt format only. The user and host coding agent use the host platform's native worker, worktree, and task tools; Docware does not spawn or schedule workers.
- **Tracker Independence**: Layers 1–3 remain portable Markdown documents and can link to Jira, Linear, or other trackers when useful. No database, cross-repository index service, or external orchestrator is required or planned as part of Docware.

### 2. Four Verification Categories & `L1-L3` Guardrail Boundaries

Docware separates four verification responsibilities rather than claiming one static script proves everything:

| Verification Category | Mechanism | What It Verifies |
| :--- | :--- | :--- |
| **Structural Integrity** | `check_blueprint_health.py` (Python deterministic validator) | File completeness, forbidden terms, Layer 1 patch/code leaks, line caps, deep `AC-xx` table integrity (`[AC_DUPLICATE]`, `[AC_INCOMPLETE]`, `[AC_PARITY]`, `[AC_UNVERIFIED_SEAL]`), shadow specs (`[ROGUE_SPEC_FILE]`), and concrete path-scoped One-Way Doors across `ACMRD` (`[ONE_WAY_DOOR_BLOCKED]`, `[ONE_WAY_DOOR_INVALID_SCOPE]`) |
| **Contract Consistency** | Producer schema export + consumer typecheck | Wire-level parity between backend routes/schemas and frontend/client consumers |
| **Knowledge Quality** | `docware-audit` / `docware-plan` + human Ruling Cards | Whether business edge cases are complete and `AC-xx` scenarios meaningfully cover domain rules |
| **Runtime Conformance** | Repository unit, integration & E2E test suites | Whether executing software actually satisfies the locked contracts and `AC-xx` outcomes |

| Guardrail Level | Carrier | Honest Capability & Boundary |
| :--- | :--- | :--- |
| **L1** | `AGENTS.md` + 14 Native Agent Bridges | Non-destructive startup routing across direct `AGENTS.md` readers, `@./AGENTS.md` imports (`CLAUDE.md`, `GEMINI.md`), shared blocks (`.github/copilot-instructions.md` without invalid `@../AGENTS.md`, `.trae/rules/project_rules.md`), and dedicated `alwaysApply` / `always_on` IDE rules. Protected by transactional rollback and `.agents/.docware-install.json` hand-edit detection (`--force` to override). Soft prompt guidance. |
| **L2** | `check_blueprint_health.py` + Git `pre-commit` Hook (`install_gates.py`) | **Fail-closed** (`PASS` exit `0`, `VIOLATION` exit `1`, `CHECK_ERROR` exit `2` on invalid Git ranges or missing checker). Blocks detectable violations across `ACMRD` (including `git rm` deletions, cross-card hijacking, and `*` / `**/*` / `**/**` global scope wildcards). Enforces **Local Approval Declarations** (`approved_by_human(@owner, YYYY-MM-DD, scope: <paths>)`) for solo/low-friction dev; can be bypassed locally with `--no-verify` and does not authenticate approver identity. |
| **L3** | `.github/workflows/docware-blueprint-gate.yml` + Branch Protection | **Fail-closed** on PR `base..head`, multi-commit `event.before..sha` pushes, zero-delta branch pushes (`ZERO_DELTA=1`), and initial full-tree scans (for `standalone` repos, checks out the Blueprint via `vars.DOCWARE_BLUEPRINT_REPO` and exits `2` `[MISSING_BLUEPRINT_CHECKER]` if absent). Pair with GitHub Required Reviews and `CODEOWNERS` for **Platform Identity Approval** bound to exact commit SHAs. |

## Installation, Packaging & Compatibility Reference

### Installer & Release Package Verification

```bash
# Global install (auto-detects installed agents in ~/) or targeted global install
./install.sh
./install.sh -a agy,claude,codex,orca,cursor,copilot
./install.sh -a cn

# Project install: skills + L1 multi-entrypoint bridges + L2/L3 Git & CI gates
./install.sh -p /path/to/your/project -a agy,claude,codex,cursor,copilot --install-gates

# Catalog, dry-run preview, skip L1 bridges (--no-agents-md), or lossless uninstall
./install.sh --list
./install.sh -p /path/to/your/project -a agy,claude,codex --dry-run
./install.sh -p /path/to/your/project -a agy,claude,codex --no-agents-md
./install.sh -p /path/to/your/project -a agy,claude,codex,cursor,copilot --uninstall

# Build gitignored dist/ ZIP packages + SHA-256 manifest, and verify byte-for-byte source parity
python3 scripts/package_zips.py
python3 scripts/package_zips.py --verify
```

Windows PowerShell & Ecosystem Installers:

```powershell
.\install.ps1 -Agent "agy,claude,codex,trae-cn,codebuddy,qoder"
.\install.ps1 -Project "C:\workspace\my-app" -Agent "agy,claude,codex,cursor,copilot" -InstallGates
```

```bash
npx skills add <your-org>/docware
agy plugin install https://github.com/<your-org>/docware.git
```

### Multi-Repository (`standalone`) Blueprint Initialization & Safe Script Upgrade

```bash
python3 skills/docware-fold/scripts/init_blueprint.py \
  --root ../MyProduct-Blueprint \
  --topology standalone \
  --lang en \
  --name "MyProduct" \
  --managed-repo ../myproduct-backend \
  --managed-repo ../myproduct-frontend \
  --write-thin-pointers \
  --install-gates

# Upgrade unmodified bundled scripts and checker_min_version without touching Layer 1-4 docs
# (locally customized scripts are protected via .docware-scripts.json; pass --force to back up to Layer 99 first)
python3 skills/docware-fold/scripts/init_blueprint.py \
  --root ../MyProduct-Blueprint \
  --upgrade-scripts \
  --install-gates
```

### Install-Path Compatibility: 29 Targets (Not 29 End-to-End Certifications)

The 29 targets mean **28 named host-specific install adapters plus one universal .agents/skills/ convention**. They describe where the installer places skills; they do not certify that every host/version discovers, loads, invokes, and completes an end-to-end workflow with them.

| Evidence class | Verification scope | Public v1.5.0 claim |
| :--- | :--- | :--- |
| **End-to-end host validation** | A named host and version discovers installed skills and completes a clean-context workflow with retained run evidence | No 29-host end-to-end certification is claimed. Add a host only with dated, reproducible evidence. |
| **Install-path adapter compatibility** | The installer maps bundles to the host's documented directory convention | 28 named adapters plus one universal directory convention, listed below. |

#### Registered install-path adapters (28 named + 1 universal)

| Group | Registered Targets |
| :--- | :--- |
| **International & General (17)** | Antigravity (`agy`), Claude Code (`claude`), OpenAI Codex (`codex`), Gemini CLI (`gemini`), Orca (`orca`), Cursor (`cursor`), OpenCode (`opencode`), Windsurf (`windsurf`), GitHub Copilot (`copilot`), Cline (`cline`), Roo Code (`roo`), Kilo Code (`kilo`), Continue (`continue`), Goose (`goose`), Kiro (`kiro`), OpenHands (`openhands`), Trae Global (`trae`) |
| **China Market (`-a cn`, 11)** | Trae CN (`trae-cn`), Tencent CodeBuddy (`codebuddy`), Tencent WorkBuddy (`workbuddy`), Alibaba Qoder (`qoder`), Tongyi Lingma (`lingma`), Qwen Code (`qwen`), Kimi CLI (`kimi`), iFlow (`iflow`), Huawei CodeArts (`codearts`), DeepSeek Harness (`dsh`), Baidu Comate (`comate`) |
| **Universal Standard (1)** | `.agents/skills/` (`universal`) |

### Verification Suite & Architecture Decisions

```bash
python3 -m unittest discover -s tests -v
```

- [GLOSSARY.md](./GLOSSARY.md) — Knowledge model, lean 6-link traceability, 5-condition tiering, and `L1-L3` vocabulary.
- [METRICS.md](./METRICS.md) — Formal statistical & blind Cross-Session Takeover benchmark protocol.
- [ADR-0001](./docs/adr/0001-four-role-orthogonal-skills-without-orchestrator-lockin.md) — Four role-orthogonal lifecycle skills without orchestrator lock-in.
- [ADR-0002](./docs/adr/0002-manifest-driven-dual-topology-and-mandatory-smoke-gate.md) — Manifest-driven `standalone` / `embedded` topologies and conditional `MIG-00` smoke gate.
- [ADR-0003](./docs/adr/0003-project-agents-md-entrypoint-and-native-bridges.md) — `L1` Guardrail: Multi-entrypoint `AGENTS.md` and native agent rule bridges.
- [ADR-0004](./docs/adr/0004-physical-git-and-ci-blueprint-gates.md) — `L2 & L3` Guardrails: Per-card scoped One-Way Doors across `ACMRD`, deep `AC-xx` checks, and multi-commit CI gates.

## License

MIT License
