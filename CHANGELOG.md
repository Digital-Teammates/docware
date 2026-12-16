# Changelog

All notable changes to Docware are documented here.

## [v1.1.0] - 2026-12-16

### Added

- **Universal Cross-Agent Memory Takeover (`manage_memory.py`)**: Repository-root `MEMORY.md` (`<= 8192` bytes) acts as the single shared hot memory across all AI coding agents, automatically rotating >20 handoff entries or >8 KB overflow into `docs/memory/CHANGELOG-YYYY-MM.md` and syncing write-through thin pointers into local host-agent private memory silos (`sync-host`).
- **Three-Tier Staged Task Specifications (`docs/specs/`)**: Iterative feature specs (`docs/specs/INDEX.md` + `SPEC-YYYYMMDD-<slug>.md` across `draft -> in_progress -> verified -> folded`) decouple day-to-day multi-turn design work from Living Blueprint folding and commit-receipt overhead.
- **Zero-Flag Unified `docware` CLI (`docware_cli.py`, `./docware`, `~/.local/bin/docware`)**: One-line commands for onboarding (`docware init [--lite] [--gates]`), hot-memory inspection (`docware`), write-through notes/logs (`docware focus`, `docware note`, `docware log`), staged-spec lifecycle (`docware spec`, `docware spec done`, `docware spec fold`), unified validation (`docware check`), and auto-discovered Git commit receipts (`docware receipt`).
- **One-Command Onboarding & Expanded 17-Target L1 Bridges**: Positional project path support (`./install.sh /path/to/repo --init`, `.\install.ps1 "C:\path\to\repo" -Init`), automatic `zh`/`en` repository language detection, decoupled global CLI runtime under `~/.agents/.docware-runtime/`, and dedicated L1 rule bridges for Kiro (`.kiro/steering/docware.md`) and Tencent WorkBuddy (`.workbuddy-ai/rules/docware.md`).

### Changed

- `check_blueprint_health.py` now validates root `MEMORY.md` (`[MEMORY_SIZE_LIMIT]`) and `docs/specs/INDEX.md` registration parity (`[MISSING_SPECS_INDEX]`, `[UNINDEXED_SPEC_FILE]`), while exempting `MEMORY.md`, `docs/memory/`, `docs/specs/`, `.kiro/`, and `.workbuddy-ai/` from commit-receipt friction and shadow-spec false positives.
- Streamlined bilingual `README.md` and `README.zh-CN.md` into concise 270-line mirrors unified around the three-tier workflow and zero-flag `docware` CLI.

## [1.5.0] - 2026-12-13

### Added

- Machine-readable contract mapping through `contract-map.json`, connecting confirmed contracts to managed source paths, normative document anchors, acceptance criteria, and optional source assertions.
- Append-only `reconciliation.json` receipts for code/document deltas, including exact changed paths, explicit disposition and rationale, verification evidence, and documentation anchors.
- `record_receipt.py` to collect staged paths, detect newly added source files that are not mapped or excluded, execute explicitly requested verification commands safely, and append receipts without replacing ledger history.
- Git merge-topology checks for clean automatic merges, conflicted merge resolution deltas, and receipt-only conflicts.
- Automatic-merge recognition for `pre-merge-commit` hook chains that forward into `pre-commit` before Git writes `MERGE_HEAD`.
- Built-in protection for the Docware-managed GitHub gate workflow and stronger destructive migration evidence requirements.
- Reproducible standard-library integration demonstration (`examples/invoice-hub/run_demo.py`), bilingual hands-on agent prompt tutorials, three-surface documentation positioning, and common gate troubleshooting tables in `README.md` and `README.zh-CN.md`.
- Repository CI for Ubuntu and Windows, including full unit tests, Git hook regressions, package rebuilds, and ZIP SHA-256 verification.

### Changed

- Contract mapping enforcement is enabled by default for newly initialized Blueprints, with `base_commit` parent-SHA binding across both `embedded` and `standalone` reconciliation receipts to prevent historical receipt replay.
- Layer 99 (`99-historical-archive/` / `99-历史归档与过程留痕/`) is explicitly enforced as a cold archive sink that agents must not list, open, or read during normal startup, folding, planning, or execution tasks.
- `docware-fold` and `docware-audit` now enforce Three-Surface Human-First `README.md` alignment (explicit delivery form factor, minimum compatible versus verified host runtime versions, runnable quickstart, and active-runtime-only business rules without redundant `docs/DEVELOPER_GUIDE.md` split-brain).
- Git merge-tree validation now requires Git 2.38 or newer. The gate installer fails early with a version-specific diagnostic on older Git installations.
- Generated hook scripts probe Python by executing `python3 -c "import sys"` and fall back to an executable `python`, rather than trusting command lookup alone.
- Standalone repository checks read the relevant Git index/commit snapshot for boot-path DDL, migration, and source-assertion validation.
- Local L2 checks staged commit deltas and merge-resolution-only changes. L3 CI checks each commit across 0-commit, 1-commit, and multi-commit PR/push ranges without reverse two-dot diff leaks, remaining the enforcement backstop when a local hook is bypassed.
- Stationary `--check-all-tracked` scans honor `one_way_door_baseline_scopes` and prior sealed `MIG-xx` cards even while a new `MIG-xx` card is pending human approval, and exempt regular non-symlink Markdown tutorials from One-Way Door content-substring false positives while preserving `[ROGUE_SPEC_FILE]`, protected-directory path gates, and `.md` symlink target checks.
- Migration approvals require scoped recovery details: `data_preservation`, `idempotency`, and `rollback_plan`.

### Compatibility

- Python 3.9 or newer; no third-party Python runtime dependencies.
- Git 2.38 or newer when merge-tree validation is used.
- Text files use LF line endings across platforms; PowerShell scripts use CRLF.

## [1.4.5]

Initial repository baseline for the v1.5.0 contract-map and reconciliation-ledger evolution.
