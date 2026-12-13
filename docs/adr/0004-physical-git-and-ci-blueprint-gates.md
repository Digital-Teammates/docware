# L2 & L3 Guardrails: Fail-Closed Validator, Git Pre-Commit Hook, and CI Pipeline Gates

## Context

L1 instruction routing (`ADR-0003`) guides coding agents toward the Living Blueprint workflow, while L2/L3 guardrails enforce deterministic checks at commit and CI time. Adversarial fault-injection testing highlighted three critical requirements for trustworthy gates:

1. **Gates Must Fail Closed (`CHECK_ERROR != PASS`)**: If `git diff`, `git ls-files`, or commit-range resolution fails (for example due to an invalid diff range, shallow checkout missing commit objects, or non-Git directory), returning an empty file list would falsely report `0` violations (`PASS`).
2. **No Silent CI Skips in Standalone Multi-Repo Topologies**: Wrapping `check_blueprint_health.py` in `if [ -f ... ]; then ... fi` inside a managed code repository's CI workflow allows GitHub Actions to report green even when the sibling Blueprint repository was never checked out.
3. **Clear Separation Between Local Approval Declarations and Platform Identity Approvals**: Per-card, path-scoped `approved_by_human(@owner, YYYY-MM-DD, scope: <paths>)` tokens prevent accidental cross-card hijacking and out-of-scope edits, but Markdown text cannot cryptographically prove who authored the string.

## Decision

1. **Strict Fail-Closed Outcome Tri-State (`PASS` / `VIOLATION` / `CHECK_ERROR`)**:
   - `check_blueprint_health.py` stamps `CHECKER_VERSION` (verified against `blueprint.manifest.json`'s `checker_min_version` via `[CHECKER_VERSION_MISMATCH]`) and classifies runs into:
     - `PASS` (`exit 0`): all Blueprint and Git checks succeeded with zero violations.
     - `VIOLATION` (`exit 1`): checks executed cleanly and found policy/structural violations.
     - `CHECK_ERROR` (`exit 2`): Git command failure, invalid diff range, non-Git target (`[GIT_CHECK_ERROR]`), malformed managed markers, or outdated checker version.
2. **Fail-Closed Standalone Multi-Repo CI & Zero-Delta Branch Discrimination**:
   - `install_gates.py` eliminates silent `if [ -f ... ]` skips and partial inline fallback scripts. For `standalone` managed code repositories, the generated workflow checks out the code repository into `repo/`, checks out the sibling Blueprint repository via `vars.DOCWARE_BLUEPRINT_REPO` (and optional `secrets.DOCWARE_BLUEPRINT_TOKEN`), and exits `2` (`[MISSING_BLUEPRINT_CHECKER]`) if `check_blueprint_health.py` is absent.
   - When a non-default branch or tag is pushed directly at an already-landed `origin/<default_branch>` commit (`ZERO_DELTA=1`), CI validates 4-layer Blueprint integrity and tree-wide `[ROGUE_SPEC_FILE]` rules (`--skip-tracked-one-way-doors`) without re-flagging historical One-Way Door files.
3. **Per-Card Path-Scoped Approvals Across `ACMRD` + Commit-Delta vs. Stationary Tree Semantics**:
   - Inspect Git operations across `A/C/M/R/D` so high-risk file deletions (`git rm`) and renames are caught alongside edits, isolated per active `MIG-xx` card and segment-aware `scope:` glob (rejecting bare `*` wildcards and first-column dependency row bleed).
   - Commit-delta checks (`--check-staged`, `--check-diff`) expire sealed `MIG-xx` cards immediately so every new mutation or deletion requires a fresh active approval; stationary full-tree scans (`--check-all-tracked`) honor previously approved & sealed `MIG-xx` scopes as well as concrete `guardrails.one_way_door_baseline_scopes` for legacy takeovers.
   - Explicitly distinguish two levels of One-Way Door approval evidence:
     - **Local Approval Declaration (`L2`)**: `approved_by_human(@owner, YYYY-MM-DD, scope: <paths>)` in Layer 4, suited for solo developers and low-friction collaboration discipline.
     - **Platform Identity Approval (`L3`)**: GitHub Required Reviews, `CODEOWNERS`, and branch-protection status checks bound to exact PR commit SHAs, required for high-risk multi-author production repositories.
4. **Strict Three-Way Package Integrity (`package_zips.py --verify`)**:
   - Keep `dist/` gitignored, clean stale archives before packaging, and verify exact bidirectional set and SHA-256 equality across `skills/*`, `dist/manifest.json`, and all files under `dist/` (failing on unregistered `[ORPHAN_ARCHIVE]` files).

## Consequences

- Fault conditions (bad diff ranges, missing Blueprint checkouts, outdated checker scripts, or stale orphan ZIPs) deterministically exit non-zero instead of producing false-green passes.
- Sealed historical migrations and zero-delta feature branch creations never suffer false-positive One-Way Door lockouts, while any new mutation or deletion on those paths remains strictly gated.

## v1.5.0 Implementation Note

The v1.5.0 merge contract distinguishes ordinary commits, conflict resolution, and automatic merges. Git merge-tree validation requires Git 2.38+. L2 checks the local staged commit and, after a conflicted merge, only the resolution delta between Git's automatic merge tree and the resolved index; the resolution receipt is bound to the first-parent base_commit. A receipt-only conflict combines the two branch ledgers without a duplicate business receipt. A pre-merge-commit hook forwarded into pre-commit is recognized through GIT_REFLOG_ACTION even though MERGE_HEAD may not yet exist. L3 checks each commit across the full PR/push range and remains the enforcement backstop for local --no-verify bypasses.

record_receipt.py automates exact staged-path collection, checks unmapped new source paths, requires an explicit disposition/reason/verification, and appends rather than replaces the receipt ledger. Destructive migration cards must include data_preservation, idempotency, and rollback_plan evidence. The gate installer validates Git 2.38+ and probes Python interpreters by executing them rather than trusting PATH lookup alone.

- **Runtime gate snapshot boundary**: --run-gates executes configured argv arrays with shell=False in each managed repository's live working tree. It does not materialize the Git index into an isolated checkout. A partially staged file can therefore cause the runtime gate to observe unstaged bytes; users must stage the complete relevant file before treating that command result as evidence for the pending commit.
