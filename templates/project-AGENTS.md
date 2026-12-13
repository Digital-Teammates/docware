# Docware: Software Knowledge Skills & Lifecycle Router

Software is defined in language. Code is its runtime output.
The Living Blueprint holds normative intent and contracts; code executes them; tests and verification evidence prove they match.

## Three Truths, Initialization Alignment & Dynamic Memory Sync
1. **Normative Intent (Layer 1)** defines what the product is supposed to do. **Engineering Contracts (Layer 3)** define schemas, states, and `AC-xx` acceptance rules. **Runtime Reality** is what live code and tests actually do.
2. **Mandatory Code-Doc Reconciliation on Initialization**: When onboarding any non-empty codebase (whether a **zero-doc code-only repo** or a **repo whose docs and code disagree**), never stop at blank template placeholders: run `docware-audit` first to reverse-extract candidate rules/contracts from live code and surface conflicts as bounded Ruling Cards, then fold the confirmed baseline into Layers 1-4 and archive superseded docs into Layer 99 via `docware-fold`.
3. **Dynamic Drift Discovery & Continuous Memory Sync**: The Living Blueprint is the repository-side truth anchor keeping host memory systems accurate over time. Whenever planning, coding, or debugging dynamically uncovers **undocumented code behavior, code-vs-Blueprint drift, or a new operational pitfall**: pause in-scope conflicts for a human ruling; immediately log out-of-scope drift in Layer 4 (`Pending Rulings` or an open `MIG-xx` card) so discoveries never vanish across sessions; and cross-check `git diff` against Layers 1-3 (folding new pitfalls into Layer 2) in `docware-fold` before closing out.
4. **Layer 99 Archive Isolation**: Never treat stale chats, unverified session memory, or Layer 99 (`99-historical-archive/` / `99-历史归档与过程留痕/`) as active truth. During normal startup discovery, feature folding, planning, coding, or defect calibration, **never list, open, read, or grep inside Layer 99 archive files** unless the human explicitly asks for historical archive archaeology; inspect `blueprint.manifest.json` and Layers `01-*` through `04-*` directly.

## Mandatory Lifecycle Routing
Route every task by entry scenario and change tier instead of jumping straight to unverified code edits:
- **Initial Onboarding (Zero-Doc Codebase or Drifted Legacy Repo)**: `docware-audit` -> `docware-fold`.
- **Feature or Contract Evolution**: (`docware-fold` first if Layer 1 business intent changes) -> `docware-plan` (with target-seam drift probe) -> `docware-exec` -> `docware-fold` (with `git diff` doc-parity check).
- **Defect or Dynamic Drift Calibration**: (`docware-audit` if contested) -> `docware-fold` (if docs lagged behind valid code) -> `docware-plan` -> `docware-exec` -> `docware-fold`.

### Change Tiers (5-Condition Lightweight Gate)
- **Lightweight** (skip new `MIG-xx` card; verify existing gates directly): allowed **only** when ALL five hold: (1) zero Layer 1 business/permission/term change, (2) zero Layer 3 API/schema/state/`AC-xx` change, (3) zero change to observable runtime behavior covered by existing `AC-xx` boundaries (such as auth fallback branches, error semantics, cache TTL, or scheduling), (4) single repository only, and (5) hits zero `one_way_door_patterns`.
- **Standard**: lock contracts and `AC-xx` in `docware-plan` -> implement and verify in `docware-exec` -> seal in `docware-fold`.
- **High-Risk**: full `MIG-xx` card + Contract-First Waves (consumers wait for verified producer contracts) and/or per-card path-scoped human One-Way Door approval (`approved_by_human(@owner, YYYY-MM-DD, scope: <paths>)`) in Layer 4 before coding.

## Collaboration, Write Authority & Handoff Rule
- `collaboration_mode` defaults to `solo` (active agent claims ready `unassigned` cards and completes `Plan -> Exec -> Fold` directly). In `team` mode, execute only explicitly assigned cards.
- **Write Authority & Exit Gate**: Only `docware-fold` writes Layers 1, 2, and 99 (and seals Layer 4). `docware-plan` locks Layer 3 contracts/`AC-xx` within approved Layer 1 boundaries and defines Layer 4 card dependencies and execution order. `docware-exec` modifies target code and persists Layer 4 gate attempt logs. **Whoever mutates the Blueprint must leave `check_blueprint_health.py` exiting `0` before handoff; `docware-exec` never starts while the Blueprint check fails.**

## Lifecycle Skills
{{DOCWARE_SKILL_INDEX}}

## L1-L3 Guardrails
L1 routes startup context through `AGENTS.md` and native agent bridges; L2 (`check_blueprint_health.py` + `install_gates.py`) blocks detectable structural, shadow-spec, and unscoped/unapproved One-Way Door (`ACMRD`) violations in local checks/hooks; New Blueprints enable contract-map.json; every code/doc delta needs a complete Layer 4 reconciliation.json receipt, and open DRIFT-xx items persist until resolved. --run-gates executes manifest argv arrays. L3 pairs multi-commit CI with branch protection and human PR review.
