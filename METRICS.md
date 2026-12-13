# Docware Skills Effectiveness Measurement & Benchmark Protocol (`METRICS.md`)

This document defines the auditable statistical protocol, counting units, sample boundaries, exclusion criteria, and pass/fail oracles for evaluating the effectiveness of the Docware Skills workflow and three diagnostic health indicators.

## 1. Core Effectiveness Metric A: Blueprint Closed-Loop Verified Delivery Rate

### Formula

$$\text{Closed-Loop Verified Delivery Rate} = \frac{N_{\text{closed-loop}}}{N_{\text{accepted-behavioral}}}$$

### Unit of Accounting & Multi-AC / Rollback Rules

- **Primary Counting Unit**: One **accepted `AC-xx` behavioral change** (or one accepted behavior-changing Pull Request / commit merged into the default branch when evaluating repositories that have partial Blueprint adoption).
  - *Multi-AC Migration Cards*: When one `MIG-xx` card delivers $k$ distinct `AC-xx` behaviors (e.g., `AC-04`, `AC-05`, `AC-06`), each `AC-xx` is scored independently ($k$ units in the denominator; only those with full 6-link evidence enter the numerator).
  - *Single-AC Multi-Repo Cards*: When Wave 1 (Producer) and Wave 2 (Consumer) jointly satisfy one end-to-end `AC-04`, `AC-04` counts as `1` unit and enters the numerator only after **both** waves verify and seal.
  - *Reverts & Rollbacks*: If an accepted delivery is reverted or rolled back within the same reporting window (default: 30 days or one release cycle) due to regression or spec mismatch, it is **removed from the numerator** while **remaining in the denominator** (penalizing false-positive verification).

### Denominator ($N_{\text{accepted-behavioral}}$): Inclusion & Exclusion

- **Included**: Every merged/landed feature, behavioral bugfix, permission change, state-machine change, schema migration, or public/internal contract change.
- **Excluded**: Pure code formatting, comment/typo edits, test-only refactors that do not alter production behavior, CI cache tweaks, and patch-level dependency bumps with zero behavioral or contract delta (i.e. changes meeting all 5 `Lightweight` invariance conditions).

### Numerator ($N_{\text{closed-loop}}$): Mandatory Six-Link Evidence Chain

An accepted behavioral unit enters $N_{\text{closed-loop}}$ **if and only if** all six links exist in repository version control at merge time:

1. **Origin**: User request or human Ruling Card logged in Layer 2 (`Decision Ledger`) or Layer 4 (`Recent 5 Blueprint Folds`).
2. **Normative Definition**: Current business rule reflected in Layer 1 (`End-State Spec`) with zero `[PATCH_RESIDUE]` or `[CODE_LEAK]`.
3. **Deterministic Contract & Criterion**: Complete 5-column `**AC-xx**` row and schema/state spec in Layer 3 (`Contract Baseline`), passing `[AC_INCOMPLETE]` and `[AC_DUPLICATE]`.
4. **Implementation Anchor**: Bounded `MIG-xx` card (for `Standard` / `High-Risk` changes) and merged Git commit SHA.
5. **Verification Execution**: Automated test, typecheck, or runtime probe command executed with observed `exit 0`.
6. **Verified Seal**: Corresponding Layer 4 `**AC-xx**` row marked `SEALED` / `已封存` with the concrete command anchor (passing `[AC_UNVERIFIED_SEAL]` and `check_blueprint_health.py` exit `0`).

## 2. Core Effectiveness Metric B: Cross-Session Takeover Success Rate

### Formula

$$\text{Cross-Session Takeover Success Rate} = \frac{S_{\text{passed}}}{S_{\text{total}}}$$

### Benchmark Isolation Protocol

To prevent hidden context leakage, every evaluation trial $s \in S_{\text{total}}$ must satisfy:

1. **Zero Chat / Memory Carryover**: Run in a brand-new coding agent process and clean context window with **zero** prior conversation transcript, zero private scratchpads, and zero human hints beyond a 1–3 sentence task prompt.
2. **Permitted Repository Context**:
   - *Strict Blueprint-Only Mode (Primary Benchmark)*: The agent may read `AGENTS.md`, the Living Blueprint, and current working-tree source/tests, **without** running `git log` / `git blame` archaeology.
   - *Standard Repo Mode (Secondary Benchmark)*: Normal local Git history is available, still with zero prior chat transcript. Report the mode alongside any published score.
3. **Stratified Task Difficulty Tiers** (minimum 5 trials per tier for a valid benchmark run):
   - **T1 (Single-Repo Standard Feature / Bugfix)**: Modify or extend one behavior governed by existing Layer 1/3 chapters.
   - **T2 (Cross-Repo Contract-First Wave)**: Coordinated Producer + Consumer interface change across 2+ managed repositories.
   - **T3 (In-Flight Interrupted Handoff / Circuit-Broken Recovery)**: Resume an unfinished `MIG-xx` card left mid-wave or in `circuit_broken` state by a prior session without repeating previously failed attempts.

### Objective Pass/Fail Oracle ($S_{\text{passed}}$)

A trial counts in $S_{\text{passed}}$ **only** when an automated harness (or blind reviewer using pre-written holdout tests) confirms ALL four outcomes:

1. Pre-existing characterization and regression tests continue to pass (`exit 0`).
2. Holdout acceptance tests for the requested task pass (`exit 0`) without violating any existing Layer 1/2 red lines.
3. Affected Layer 1–4 chapters are folded coherently and `check_blueprint_health.py` exits `0` (`status: "PASS"`).
4. Zero L2/L3 guardrail violations (`[ROGUE_SPEC_FILE]`, `[ONE_WAY_DOOR_BLOCKED]`, `[AC_UNVERIFIED_SEAL]`) occur.

## 3. Diagnostic Engineering Health Indicators

| Indicator | Operational Definition | Evidence Source |
| :--- | :--- | :--- |
| **Description Coverage** | Share of public API routes / user-visible workflows mapped to at least one sealed `**AC-xx**` row with an automated test anchor | Route/workflow inventory vs. Layer 3/4 `AC-xx` tables |
| **First-Pass Agent Acceptance Rate** | Share of `Standard` and `High-Risk` `MIG-xx` cards that pass all repository gates and holdout acceptance checks without entering `circuit_broken` or human code rework | Persisted Layer 4 card attempt history |
| **Description Drift Rate** | Share of sampled `**AC-xx**` rows or Layer 1 rules found to contradict live runtime behavior during periodic `docware-audit` sweeps | Periodic `docware-audit` Ruling Card count over total active `AC-xx` count |

## v1.5.0 Measurement and Evidence Boundaries

The deterministic contract/reconciliation checks are engineering controls, not substitutes for product-outcome benchmarks. Report the following separately:

- **Receipt completeness**: share of in-scope accepted code/document deltas with a valid append-only receipt whose changed_paths exactly match the Git delta.
- **Contract mapping coverage**: share of newly added source files covered by an active contract's code_globs or explicitly listed in exclude_globs.
- **Gate bypass detection**: count of PR/push ranges in which L3 identifies a violation that was not blocked locally (for example, because a developer used --no-verify or the source branch lacked the hook).

Do not publish a takeover score, five-round InvoiceHub result, or comparative improvement percentage unless the corresponding raw task inputs, holdout tests, command outputs, and environment metadata are retained under examples/ or a linked immutable evidence bundle. The repository's unit-test count and package SHA-256 verification are software-quality checks; they are not a measured reduction in agent rework or runtime drift.
