# Docware

**Software is defined in language. Code is its runtime output.**
*`MEMORY.md` holds live cross-agent hot memory, `docs/specs/` holds iterative task designs, the `Living Blueprint` holds confirmed product intent and deterministic contracts, and tests plus commit receipts prove code and descriptions match.*

English | [简体中文](./README.zh-CN.md)

**Quick Navigation**: [Quick Start](#quick-start) · [Daily CLI Cheatsheet](#daily-zero-flag-docware-cli-cheatsheet) · [60-Second Example](#a-60-second-end-to-end-example) · [Project Knowledge Layout](#living-blueprint-and-three-tier-knowledge-layout) · [Four-Skill Protocol](#using-the-four-skills-routing-tiers-and-write-authority) · [Contract Gates & Troubleshooting](#optional-contract-gates-receipts-and-troubleshooting) · [Install & Compatibility Reference](#advanced-install-multi-repo-and-compatibility-reference)

Docware is a **collection of four composable Agent Skills plus a zero-flag `docware` CLI** for existing AI Coding Agents (pure local Markdown + Python standard library, daemon-free, zero third-party packages). It includes no proprietary agent runtime, scheduler, or database; reasoning, tool calls, and worker orchestration stay with your host coding agent.

When you build software across multiple AI coding agents, business rules, pitfalls, and active tasks scatter across chat windows and private host memory folders—making every new session start half-blind. Docware solves this with a **three-tier progressive model** that keeps **everyday coding zero-ceremony**:

| Governance Tier | Repository Artifact | Daily Frequency & Role |
| :--- | :--- | :--- |
| **Tier 1 · Cross-Agent Hot Memory** | `MEMORY.md` (`<= 8 KB`) + `docs/memory/` | **Every-turn write-through**: takes over private host memories across Claude Code, Gemini, Codex, Antigravity, Cursor, Kiro, WorkBuddy, and more; auto-rotates >20 entries or >8 KB overflow into monthly changelogs for zero-amnesia handoffs. |
| **Tier 2 · Staged Task Specs** | `docs/specs/INDEX.md` + `SPEC-*.md` | **Multi-turn feature iteration**: evolves freely across `draft -> in_progress -> verified` **without forcing Blueprint folds or reconciliation receipts on every turn**. |
| **Tier 3 · Living Blueprint & Gates** | `blueprint/01..04` + optional Git/CI gates | **Milestone folding & contract enforcement**: folded in place when a milestone closes (`verified -> folded`) or invariants/One-Way Doors change; blocks unreported source drift, unmapped new files, and destructive startup DDL at commit and CI. |

*Note: `README.md` and `README.zh-CN.md` are maintained as strict bilingual mirrors of the same product definition.*

## Quick Start

**Requirements**: `Python 3.9+` (standard library only; no `pip install` or `npm install`); `Git 2.38+` is required when enabling optional `L2/L3` merge-tree physical gates.

```bash
git clone https://github.com/Digital-Teammates/docware.git
cd docware
```

### Step 1: Two Commands to Install Globally & Onboard Any Repository

```bash
# 1. Install once globally: auto-detects installed local agents and installs `~/.local/bin/docware`
./install.sh

# 2. Inside any repository, onboard in one command (auto-detects en/zh, wires agent bridges + MEMORY.md + host memory pointers + embedded blueprint/)
cd /path/to/your/repo
docware init                  # Full setup (add --gates to also wire Git pre-commit & CI gates)
# Or: docware init --lite     # Lite setup (Cross-Agent MEMORY.md + docs/specs/ only, no 4-layer Blueprint yet)
# Or directly from the docware clone: ./install.sh /path/to/your/repo --init
```

### Step 2: Talk in Plain Language inside Any Coding Agent

Open any coding agent in `/path/to/your/repo`—**no manual script invocations are needed during daily coding**:

1. **First-Time Read-Only Takeover Audit (triggers `docware-audit`, zero file edits)**:
   ```text
   Audit this repository read-only under the Docware protocol: identify its actual delivery form factor and minimum compatible runtime versions, surface all conflicts between live code, existing docs, and private memories, and give me bounded Ruling Cards.
   ```
2. **Confirm Rulings & Align Baseline (triggers `docware-fold`)**:
   ```text
   Treat current live code behavior as authoritative, enable Git/CI and real test gates, archive superseded docs into Layer 99, map active contracts, update root README.md with a runnable human-first quickstart, and pass Blueprint health checks.
   ```
3. **Daily Evolution & Cross-Agent Handoff (Automatic Three-Lane Routing)**:
   - **Small bugfixes / internal refactors**: ask in plain language; the agent takes the 5-condition Lightweight lane and writes progress through to `MEMORY.md` with zero Blueprint churn.
   - **Multi-turn feature designs**: ask the agent to iterate in `docs/specs/`, folding into `blueprint/` only at milestone closure.
   - **Switching to another Coding Agent**: open the new tool and say `"Continue the active task and pass all verification gates"` (reads `MEMORY.md` + `docs/specs/INDEX.md` automatically and never opens Layer 99 cold archives).

### 5-Second Zero-Config Sandbox Replay (No AI Agent Needed)

To see Docware in action before touching any project, run the bundled [InvoiceHub reproducible demonstration](./examples/invoice-hub/README.md) in an isolated temporary Git sandbox (5 evolution rounds + constant-drift block + startup `DROP TABLE` block):

```bash
python3 examples/invoice-hub/run_demo.py
# Expected JSON output includes "evolution_rounds_passed": 5, "contract_drift_blocked": true, "overall": "PASS"
```

## Daily Zero-Flag `docware` CLI Cheatsheet

Your coding agent runs Docware automatically from natural-language prompts. When you want to check state, jot down a pitfall, or stage a commit receipt yourself, use short `docware` commands inside any project:

```bash
docware                                        # Show hot MEMORY.md, >14-day staleness warning, and active specs
docware focus "Harden payment webhook idempotency"     # Update the single active focus line
docware note "Async jobs must carry idempotency keys"  # Save a pitfall/ruling to MEMORY.md (refreshes host pointers)
docware log "Implemented retry queue and unit tests"   # Save session progress (auto-rotates >20 rows or >8 KB)
docware spec "Idempotent Retry Queue Design"   # Create & register an in_progress spec under docs/specs/
docware spec done SPEC-20261216-Idempotent-Retry-Queue-Design  # Mark verified (`docware spec fold` after folding)
docware check                                  # Validate MEMORY.md <=8 KB, spec index parity, and Blueprint health
docware receipt "Internal refactor" --cmd "pytest -q"  # Auto-locate Blueprint and stage a Git commit receipt
```

## A 60-Second End-to-End Example

Suppose you tell your coding agent: *"Change unpaid order cancellation from 30 minutes to 15 minutes, and release reserved inventory immediately."*

1. **Clarify Ambiguities & Fold In Place (`docware-fold`)**: Checks existing Layer 1 rules and confirms unstated edge cases with you instead of guessing (*"15 minutes from order creation; orders in payment callback stay locked; existing open orders keep 30 minutes"*). Rewrites `01-end-state-spec/` in place to `15 minutes` and logs the retired `30-minute` rule + rationale in `02-decision-ledger/`.
2. **Lock Deterministic Contract (`docware-plan`)**: Locks `POST /orders/{id}/cancel` (`409 ORDER_CANCEL_WINDOW_EXPIRED`), state transitions, and 5-column criterion `**AC-04**` in `03-contract-baseline/`, creates `MIG-04` in `04-build-snapshot/`, and passes `docware check`.
3. **Implement, Verify & Seal (`docware-exec` -> `docware-fold`)**: Updates code and tests, passes test suites and Blueprint checks, seals `**AC-04**` with exact command evidence in Layer 4, and updates `MEMORY.md`.
4. **Zero-Chat Takeover Next Week**: Any fresh agent session reads `MEMORY.md`, `AGENTS.md`, and `blueprint/` to pick up the `15-minute` rule, why `30 minutes` was retired, and the test proving `AC-04`.

### Three-Surface Documentation Positioning in Governed Repositories

Docware avoids scattering duplicate `docs/DEVELOPER_GUIDE.md` files or patch notes, maintaining three clean surfaces backed by one normative core:

| Surface | Primary Audience | What Belongs Here | Anti-Split-Brain Boundary |
| :--- | :--- | :--- | :--- |
| **`README.md`** (split out `docs/USER_GUIDE.md` only if tutorials outgrow one file) | **Human users, evaluators, new developers** | Exact delivery form factor (library / CLI / service), runtime requirements, **copy-pasteable quickstart**, currently active runtime rules, and troubleshooting | Never leaks unapproved `MIG-xx` pending targets or internal gate jargon; verified against code during `docware-fold` closeout |
| **`AGENTS.md` + `MEMORY.md` + `docs/specs/`** | **AI Coding Agents (Unified Cross-Agent Memory)** | `AGENTS.md` routes startup; `MEMORY.md` (`<= 8 KB`) takes over private host memories via write-through sync; `docs/specs/INDEX.md` tracks staged task specs (`draft -> in_progress -> verified -> folded`) | Overflow auto-rotates into `docs/memory/CHANGELOG-YYYY-MM.md` with zero `reconciliation.json` commit friction |
| **`blueprint/01..04`** | **Architects, developers, AI Agents** | Layer 1 pure product truth; Layer 2 decision ledger & pitfalls; **Layer 3 architecture baseline, APIs & 5-column `AC-xx` matrix**; Layer 4 `MIG-xx` cards & receipts | Folded in place only at milestone closure or normative business/contract shifts; Layer 99 is a cold archive sink |

## Living Blueprint and Three-Tier Knowledge Layout

```text
<repo>/                              # Managed repository root
├── MEMORY.md                        # Tier 1: <=8 KB cross-agent shared hot memory (write-through over host silos)
├── docs/
│   ├── memory/CHANGELOG-YYYY-MM.md  # Auto-rotated monthly session handoff archive
│   └── specs/                       # Tier 2: staged task specs (INDEX.md + SPEC-YYYYMMDD-*.md)
└── blueprint/                       # Tier 3: 4-Layer Living Blueprint (or sibling <Project>-Blueprint/)
    ├── blueprint.manifest.json      # Topology (embedded|standalone), collaboration_mode (solo|team) & guardrails
    ├── AGENTS.md                    # Blueprint protocol (embedded maintains a managed routing block in ../AGENTS.md)
    ├── 01-end-state-spec/           # Layer 1: current product behavior & domain glossary (zero code/SQL)
    ├── 02-decision-ledger/          # Layer 2: superseded rules, rejected options & experiential red lines
    ├── 03-contract-baseline/        # Layer 3: stack baseline, state machines, APIs, AC-xx & contract-map.json
    ├── 04-build-snapshot/           # Layer 4: <=100-line focus board, AC seals, MIG-xx & reconciliation.json
    ├── 99-historical-archive/       # Layer 99: cold archive sink; off-limits for reading during normal tasks
    └── scripts/
        ├── docware_cli.py               # Unified zero-flag CLI (init/boot/note/log/spec/check/receipt)
        ├── manage_memory.py             # 8 KB hot-memory rotator, host pointer sync & staged-spec engine
        ├── check_blueprint_health.py    # Structural, 8 KB cap, deep AC-table, shadow-spec & One-Way Door validator
        ├── record_receipt.py            # Parent-SHA & staged-path reconciliation receipt helper
        └── install_gates.py             # Optional L2 Git pre-commit & L3 multi-commit CI gate installer
```

- **Three Truths Without Silent Overwrites**: Whenever **Normative Intent (Layer 1)**, **Engineering Contracts (Layer 3)**, and **Runtime Reality (`runtime_verified` vs. `static_code_read_only`)** diverge—or edge cases are unspecified—conflicts surface as bounded **Ruling Cards** (`<= 5` per round) for human decision rather than silent agent guesswork.
- **Clean Active Truth + Supersession Trail**: Layer 1 is rewritten in place with zero patch-note clutter, while replaced rules are logged in Layer 2 (`00-rejected-alternatives.md`) with rationale and date, plus Layer 4 (`Recent 5 Blueprint Folds`).

## Using the Four Skills: Routing, Tiers, and Write Authority

### 1. Lifecycle Routing & Five-Condition Lightweight Fast Lane

- **Three Primary Routing Lanes**:
  - **Legacy Takeover**: `docware-audit` (read-only characterization + Ruling Cards) -> `docware-fold` (bootstrap Blueprint; pass `--require-smoke-gate` for `MIG-00` if runnable tests are absent).
  - **Feature / Contract Evolution**: (`docware-fold` if Layer 1 shifts) -> `docware-plan` -> `docware-exec` -> `docware-fold`.
  - **Defect / Drift Alignment**: (`docware-audit` if contested) -> `docware-fold` -> `docware-plan` -> `docware-exec` -> `docware-fold`.
- **Three Change Tiers**:
  - **Lightweight Tier**: Skips creating a `MIG-xx` card (edit code, pass gates, write through to `MEMORY.md`), permitted **only when ALL 5 conditions hold**: (1) zero Layer 1 business/permission/glossary change; (2) zero Layer 3 API/state-machine/`AC-xx` change; (3) zero change to observable runtime behavior covered by existing `AC-xx` boundaries (auth fallbacks, error semantics, cache TTL); (4) single repository only; (5) zero `ACMRD` paths matching `one_way_door_patterns` (defaults: `migrations/`, `alembic/`, `prisma/migrations`, `DROP TABLE`, `ALTER TABLE`, `auth/`, `security/`).
  - **Standard Tier**: `docware-plan` locks Layer 3 contracts & 5-column `AC-xx` -> `docware-exec` implements & verifies -> `docware-fold` seals evidence.
  - **High-Risk Tier**: Full `MIG-xx` card + Contract-First Waves (Wave 1 Producer exports contract before Wave 2 Consumer starts) and/or **per-card path-scoped One-Way Door approval** (`approved_by_human(@owner, YYYY-MM-DD, scope: auth/rbac.py)`, anchored to a literal path segment).

### 2. Write-Authority Matrix & Circuit-Reset Protocol

| Blueprint Target | Authorized Writer(s) | Governance Rule |
| :--- | :--- | :--- |
| **Layer 1 / Layer 2 / Layer 99** | **`docware-fold` only** | `Audit`, `Plan`, and `Exec` are strictly read-only (and Layer 99 is never read during normal tasks) |
| **Layer 3 (`Contract Baseline`)** | `docware-fold` / `docware-plan` | `Fold` handles cross-layer business shifts; `Plan` locks technical schemas & 5-column `AC-xx` rows |
| **Layer 4 (`Build Snapshot`)** | `docware-plan` / `docware-exec` / `docware-fold` | `Plan` defines card dependencies; `Exec` logs gate attempts; **`Fold` seals final `AC-xx` evidence** |

- **Handoff & Circuit-Breaker Rules**: Any Blueprint mutation must leave `check_blueprint_health.py` exiting `0` before handoff. Missing external prerequisites halt immediately at attempt 0 as `blocked_by_env`; a deterministic gate failing after 2 repair attempts locks `circuit_broken`; resuming never deletes prior logs and requires appending a `circuit_reset` entry (`original_failing_gate`, `prior_root_cause`, `new_strategy`, `reset_approved_by`).

## Optional Contract Gates, Receipts, and Troubleshooting

When optional L2/L3 physical gates are enabled (`docware init --gates` or `./install.sh /path/to/repo --init --install-gates`), code and Blueprint commits reconcile against Layer 3 `contract-map.json` and the Layer 4 append-only `reconciliation.json` ledger (`MEMORY.md` and `docs/specs/` updates are exempt from receipt friction):

```bash
# Stage your files, then run verification and stage a commit receipt in one command (defaults to no_doc_impact; --doc implies docs_updated)
git add -A
docware receipt "Internal refactor; public behavior unchanged" --cmd "python3 -m unittest discover -s tests"

# When normative Blueprint docs or explicit dispositions (no_doc_impact | code_updated | docs_updated | docs_only | ruling_pending) apply:
docware receipt "Shorten unpaid order cancel window to 15m" \
  --type docs_updated \
  --doc "01-end-state-spec/00-product-overview.md" \
  --cmd "python3 -m unittest discover -s tests"
```

- **Local L2 vs. CI L3 (`Git 2.38+`)**: L2 `pre-commit` validates the staged delta (handling `MERGE_HEAD` and `GIT_REFLOG_ACTION=merge` merge trees so clean merges need no duplicate receipt and conflicted merges only reconcile resolution deltas; note `--run-gates` executes configured argv arrays with `shell=False` on the live worktree, so stage modified files completely). L3 GitHub Actions validates full PR/push commit ranges commit-by-commit so `--no-verify` cannot bypass protected branches.

### Common Gate Errors & One-Step Troubleshooting

| Gate Error Code | Plain-Language Meaning | One-Step Fix |
| :--- | :--- | :--- |
| `[CODE_DOC_SYNC_REQUIRED]` / `[DOC_CODE_SYNC_REQUIRED]` | Staged code or Blueprint changes lack a `reconciliation.json` receipt bound to `HEAD` and exact changed paths | Stage all intended files (`git add`), then run `docware receipt "reason" --cmd "test command"` (add `--type docs_only` for doc-only edits) |
| `[UNMAPPED_NEW_CODE_FILE]` | Newly added source file matches neither any contract's `code_globs` nor `exclude_globs` | Add the path/glob to the owning contract's `code_globs` (or `exclude_globs` for non-contract helpers) in Layer 3 `contract-map.json` and stage it |
| `[CONTRACT_ASSERTION_DRIFT]` | Source code failed a `contains`, `not_contains`, or `regex` assertion on an active `confirmed` + `aligned` contract | Revert accidental drift, or run `docware-fold` / `docware-plan` to update the Blueprint rule, assertion, and receipt together |
| `[ONE_WAY_DOOR_BLOCKED]` | Touched `auth/`, `security/`, `migrations/`, `DROP/ALTER TABLE`, or the protected CI workflow without active scoped approval | Obtain human approval and record `approved_by_human(@owner, 2026-12-16, scope: <concrete_path>)` on the active Layer 4 `MIG-xx` card |
| `[BOOT_PATH_DESTRUCTIVE_DDL]` / `[MIGRATION_DATA_PRESERVATION_MISSING]` | Placed destructive DDL inside startup `schema.sql`, or omitted recovery fields on a destructive migration card | Move destructive DDL into a one-shot `migrations/` script and populate `data_preservation`, `idempotency`, and `rollback_plan` on the approved `MIG-xx` card |
| `[MEMORY_SIZE_LIMIT]` / `[UNINDEXED_SPEC_FILE]` | Root `MEMORY.md` exceeds `8192` bytes, or a `docs/specs/*.md` file is missing from `docs/specs/INDEX.md` | Run `docware log "rotate memory"` to auto-archive overflow, or `docware spec "<Title>"` to register the staged spec |
| `[GIT_CHECK_ERROR] ... Git 2.38+` | Local or CI Runner Git is older than `2.38` during merge-tree comparison | Upgrade Git to `2.38+` (`git --version`) and rerun |

## Guardrail Boundaries & Effectiveness Metrics

- **Collaboration Modes & Four Verification Categories**: Defaults to `solo` mode; in opt-in `team` mode Docware defines card ownership and receipt format while the host agent manages native workers/worktrees. Verification splits across **Structural Integrity** (`check_blueprint_health.py`), **Contract Consistency** (producer schema + consumer typecheck), **Knowledge Quality** (`Audit/Plan` + human rulings), and **Runtime Conformance** (repository test suites).
- **Honest `L1-L3` Boundaries**:
  - **L1 (`AGENTS.md` + 17 Native Agent Rule Bridges)**: Non-destructive `AGENTS.md` block, `@./AGENTS.md` native imports (`CLAUDE.md`, `GEMINI.md`), shared blocks (`.github/copilot-instructions.md`, `.trae/rules/project_rules.md`), and dedicated rule files (Cursor, Windsurf, Kiro, WorkBuddy, Cline, Roo, Kilo, Continue, CodeBuddy, Qoder, Lingma, Comate) with atomic rollback and `.agents/.docware-install.json` hand-edit protection (soft prompt guidance).
  - **L2 (Local `pre-commit` Fail-Closed Gate)**: Exits `0` pass / `1` violation / `2` check error across `ACMRD` and rejects global wildcard scopes (bypassable locally via `--no-verify`; does not authenticate approver identity).
  - **L3 (`.github/workflows/docware-blueprint-gate.yml` + Branch Protection)**: Fail-closed across PRs, multi-commit pushes, and zero-delta branches (`standalone` checks out `vars.DOCWARE_BLUEPRINT_REPO` and exits `2` `[MISSING_BLUEPRINT_CHECKER]` if absent); pair with GitHub Required Reviews and `CODEOWNERS` for platform-authenticated approvals.
- **Lean Six-Link Traceability & Dual Core Metrics**: Links `Ruling Origin -> Layer 1 Rule -> Layer 3 Contract & AC-xx -> MIG-xx + Git SHA -> Gate exit 0 -> Layer 4 Seal`, measured via **Blueprint Closed-Loop Verified Delivery Rate** and **Cross-Session Takeover Success Rate** (full protocol in [METRICS.md](./METRICS.md)).

## Advanced Install, Multi-Repo, and Compatibility Reference

### 1. Cross-Platform Installers & Release Verification

```bash
# Global install (auto-detects local agents in ~/, or target specific international / -a cn agents)
./install.sh
./install.sh -a agy,claude,codex,cursor,copilot,kiro
./install.sh -a cn

# One-step project install (positional path, auto en/zh detection, --init scaffolds Blueprint, --install-gates wires Git/CI)
./install.sh /path/to/your/repo --init --install-gates

# Inspection, dry-run preview, and clean uninstall
./install.sh --list
./install.sh /path/to/your/repo --dry-run
./install.sh /path/to/your/repo --uninstall

# Build gitignored dist/ ZIP bundles and verify byte-for-byte SHA-256 source parity
python3 scripts/package_zips.py && python3 scripts/package_zips.py --verify
```

Windows PowerShell & Ecosystem Installers:

```powershell
.\install.ps1
.\install.ps1 "C:\workspace\my-app" -Init -InstallGates
```

```bash
npx skills add Digital-Teammates/docware
agy plugin install https://github.com/Digital-Teammates/docware.git
```

### 2. Multi-Repository (`standalone`) Topology & Safe Script Upgrades

```bash
# Initialize a dedicated sibling Blueprint repository governing multiple code repositories
python3 skills/docware-fold/scripts/init_blueprint.py \
  --root ../MyProduct-Blueprint \
  --topology standalone \
  --lang en \
  --name "MyProduct" \
  --managed-repo ../myproduct-backend \
  --managed-repo ../myproduct-frontend \
  --write-thin-pointers \
  --install-gates

# Upgrade all 5 bundled scripts without touching Layer 1-4 docs (--force backs up modified scripts to Layer 99 first)
python3 skills/docware-fold/scripts/init_blueprint.py \
  --root ../MyProduct-Blueprint \
  --upgrade-scripts \
  --install-gates
```

### 3. Registered Install-Path Adapters (28 Named Hosts + 1 Universal Standard)

The 29 targets represent **28 host directory adapters plus the universal `.agents/skills/` standard** (directory placement compatibility, not a claim of 29 end-to-end host certifications):

| Group | Registered Target IDs |
| :--- | :--- |
| **International & General (17)** | Antigravity (`agy`), Claude Code (`claude`), OpenAI Codex (`codex`), Gemini CLI (`gemini`), Orca (`orca`), Cursor (`cursor`), OpenCode (`opencode`), Windsurf (`windsurf`), GitHub Copilot (`copilot`), Cline (`cline`), Roo Code (`roo`), Kilo Code (`kilo`), Continue (`continue`), Goose (`goose`), Kiro (`kiro`), OpenHands (`openhands`), Trae Global (`trae`) |
| **China Market (`-a cn`, 11)** | Trae CN (`trae-cn`), Tencent CodeBuddy (`codebuddy`), Tencent WorkBuddy (`workbuddy`), Alibaba Qoder (`qoder`), Tongyi Lingma (`lingma`), Qwen Code (`qwen`), Kimi CLI (`kimi`), iFlow (`iflow`), Huawei CodeArts (`codearts`), DeepSeek Harness (`dsh`), Baidu Comate (`comate`) |
| **Universal Standard (1)** | `.agents/skills/` (`universal`) |

### 4. Test Suite & Architecture Decision Records

```bash
python3 -m unittest discover -s tests -v
```

- [GLOSSARY.md](./GLOSSARY.md) — Knowledge model, lean 6-link traceability, 5-condition tiering, and `L1-L3` vocabulary.
- [METRICS.md](./METRICS.md) — Statistical definitions and blind Cross-Session Takeover benchmark protocol.
- [ADR-0001](./docs/adr/0001-four-role-orthogonal-skills-without-orchestrator-lockin.md) · [ADR-0002](./docs/adr/0002-manifest-driven-dual-topology-and-mandatory-smoke-gate.md) · [ADR-0003](./docs/adr/0003-project-agents-md-entrypoint-and-native-bridges.md) · [ADR-0004](./docs/adr/0004-physical-git-and-ci-blueprint-gates.md)

## License

MIT License
