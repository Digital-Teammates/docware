#!/usr/bin/env python3
"""Fail-closed L2 Git pre-commit hook and L3 CI pipeline gate installer for Docware.

Installs two non-destructive, idempotent guardrails:
1. Git `pre-commit` hook block (`# >>> BEGIN DOCWARE PHYSICAL GATE >>>`) resolved
   via `git rev-parse --git-path hooks` (supporting standard `.git/hooks`, Git
   worktrees, and custom `core.hooksPath`), invoking
   `check_blueprint_health.py --check-staged` on every commit and failing closed
   (`exit 2`) if the Blueprint checker is missing.
2. GitHub Actions workflow `.github/workflows/docware-blueprint-gate.yml` that:
   - Inspects the full `base..head` range on pull requests, the full
     `event.before..sha` multi-commit push range on branch pushes, distinguishes
     zero-delta non-default branch/tag pushes (`ZERO_DELTA=1`, skipping historical
     One-Way Door re-evaluation) from diverged feature branches (`merge-base..sha`),
     and falls back to `--check-all-tracked` on initial default-branch pushes.
   - In `standalone` multi-repository setups, checks out the code repository under
     `repo/` and checks out the sibling Living Blueprint via `vars.DOCWARE_BLUEPRINT_REPO`
     (with optional `secrets.DOCWARE_BLUEPRINT_TOKEN`), failing closed (`exit 2`,
     `[MISSING_BLUEPRINT_CHECKER]`) if the governing Blueprint checker is absent
     instead of silently skipping validation.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

HOOK_START = "# >>> BEGIN DOCWARE PHYSICAL GATE >>>"
HOOK_END = "# <<< END DOCWARE PHYSICAL GATE <<<"
WORKFLOW_MARKER = "# DOCWARE_MANAGED_CI_GATE: true"
WORKFLOW_REL_PATH = ".github/workflows/docware-blueprint-gate.yml"


def discover_blueprint_root(start: Path) -> Path | None:
    resolved = start.resolve()
    candidates = [resolved, resolved / "blueprint"]
    for candidate in candidates:
        if (candidate / "blueprint.manifest.json").is_file():
            return candidate
    agents_md = resolved / "AGENTS.md"
    if agents_md.is_file():
        text = agents_md.read_text(encoding="utf-8")
        for token in text.split("`"):
            cleaned = token.strip()
            if not cleaned or cleaned.startswith("python") or "\n" in cleaned:
                continue
            maybe = (resolved / cleaned).resolve()
            if (maybe / "blueprint.manifest.json").is_file():
                return maybe
    return None


def resolve_git_repo(path: Path) -> tuple[Path, Path] | None:
    """Return `(git_toplevel, hooks_dir)` if `path` is inside a Git working tree."""
    if not path.is_dir():
        return None
    top_res = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
        text=True,
        capture_output=True,
        check=False,
    )
    if top_res.returncode != 0:
        return None
    toplevel = Path(top_res.stdout.strip()).resolve()
    hooks_res = subprocess.run(
        ["git", "-C", str(toplevel), "rev-parse", "--git-path", "hooks"],
        text=True,
        capture_output=True,
        check=False,
    )
    if hooks_res.returncode != 0:
        return None
    raw_hooks = Path(hooks_res.stdout.strip())
    hooks_dir = raw_hooks if raw_hooks.is_absolute() else (toplevel / raw_hooks).resolve()
    return toplevel, hooks_dir


def git_version(repo_root: Path) -> tuple[int, int, int] | None:
    result = subprocess.run(
        ["git", "--version"], text=True, capture_output=True, check=False,
    )
    if result.returncode != 0:
        return None
    match = re.search(r"git version (\d+)\.(\d+)(?:\.(\d+))?", result.stdout)
    if not match:
        return None
    return tuple(int(part or 0) for part in match.groups())


def require_git_merge_support(repo_root: Path) -> str | None:
    version = git_version(repo_root)
    if version is None:
        return f"[GIT_CHECK_ERROR] cannot determine Git version for merge gate in '{repo_root}'"
    if version < (2, 38, 0):
        detected = ".".join(str(part) for part in version)
        return (
            "[GIT_CHECK_ERROR] Docware merge gate requires Git 2.38+ "
            f"(detected {detected}); upgrade Git before installing the gate"
        )
    return None


def render_hook_block(bp_rel_from_repo: str, run_gates: bool = False) -> str:
    return "\n".join(
        [
            HOOK_START,
            'DOCWARE_REPO_TOP="$(git rev-parse --show-toplevel)"',
            f'DOCWARE_BP_ROOT="$DOCWARE_REPO_TOP/{bp_rel_from_repo}"',
            'if python3 -c "import sys" >/dev/null 2>&1; then',
            '  DOCWARE_PY="python3"',
            'elif python -c "import sys" >/dev/null 2>&1; then',
            '  DOCWARE_PY="python"',
            "else",
            '  echo "[GIT_CHECK_ERROR] Docware gate error: python3 is required." >&2',
            "  exit 2",
            "fi",
            'if [ ! -f "$DOCWARE_BP_ROOT/scripts/check_blueprint_health.py" ]; then',
            '  echo "[MISSING_BLUEPRINT_CHECKER] Missing $DOCWARE_BP_ROOT/scripts/check_blueprint_health.py" >&2',
            "  exit 2",
            "fi",
            '"$DOCWARE_PY" "$DOCWARE_BP_ROOT/scripts/check_blueprint_health.py" --root "$DOCWARE_BP_ROOT" --check-staged "$DOCWARE_REPO_TOP"' + (' --run-gates' if run_gates else '') + ' || exit $?',
            HOOK_END,
        ]
    )


def update_hook_file(
    hook_path: Path,
    *,
    block: str | None,
    dry_run: bool,
) -> bool:
    existed = hook_path.is_file()
    original = hook_path.read_text(encoding="utf-8") if existed else ""
    starts = original.count(HOOK_START)
    ends = original.count(HOOK_END)
    if starts != ends or starts > 1:
        raise ValueError(f"Inconsistent Docware hook markers in {hook_path}")

    if starts == 1:
        s_idx = original.index(HOOK_START)
        e_idx = original.index(HOOK_END, s_idx + len(HOOK_START))
        prefix = original[:s_idx].rstrip()
        suffix = original[e_idx + len(HOOK_END) :].lstrip("\r\n")
        if block is None:
            parts = [p for p in (prefix, suffix.rstrip()) if p and p != "#!/usr/bin/env sh"]
            if not parts:
                updated = ""
            else:
                joined = "\n\n".join([p for p in (prefix, suffix.rstrip()) if p])
                updated = joined + "\n"
        else:
            left = f"{prefix}\n\n" if prefix else "#!/usr/bin/env sh\n\n"
            right = f"\n\n{suffix.rstrip()}\n" if suffix.strip() else "\n"
            updated = left + block + right
    elif block is None:
        return False
    else:
        if not original.strip():
            updated = f"#!/usr/bin/env sh\n\n{block}\n"
        else:
            lines = original.rstrip().splitlines()
            if lines and lines[-1].strip() == "exit 0":
                body_before_exit = "\n".join(lines[:-1]).rstrip()
                updated = f"{body_before_exit}\n\n{block}\n\nexit 0\n"
            else:
                updated = f"{original.rstrip()}\n\n{block}\n"

    if updated == original:
        return False

    if not dry_run:
        if not updated.strip():
            if existed:
                hook_path.unlink()
        else:
            hook_path.parent.mkdir(parents=True, exist_ok=True)
            hook_path.write_text(updated, encoding="utf-8")
            current_mode = hook_path.stat().st_mode
            hook_path.chmod(current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return True


def render_github_workflow(bp_rel_from_repo: str, is_self_contained: bool, run_gates: bool = False) -> str:
    gate_flag = " --run-gates" if run_gates else ""
    range_and_exec = "\n".join(
        [
            f'          if [ ! -f "{bp_rel_from_repo}/scripts/check_blueprint_health.py" ]; then',
            f'            echo "[MISSING_BLUEPRINT_CHECKER] Required checker not found at {bp_rel_from_repo}/scripts/check_blueprint_health.py. For standalone multi-repo projects, set GitHub repository variable DOCWARE_BLUEPRINT_REPO (e.g. org/Project-Blueprint) and optional secret DOCWARE_BLUEPRINT_TOKEN." >&2',
            "            exit 2",
            "          fi",
            '          RANGE=""',
            '          ZERO_DELTA="0"',
            '          if [ "${{ github.event_name }}" = "pull_request" ]; then',
            '            RANGE="${{ github.event.pull_request.base.sha }}..${{ github.sha }}"',
            "          else",
            '            BEFORE="${{ github.event.before }}"',
            '            AFTER="${{ github.sha }}"',
            '            DEFAULT_BRANCH="${{ github.event.repository.default_branch }}"',
            '            CURRENT_REF="${{ github.ref }}"',
            '            if [ -n "$BEFORE" ] && [ "$BEFORE" != "0000000000000000000000000000000000000000" ] && git cat-file -e "${BEFORE}^{commit}" 2>/dev/null && git merge-base --is-ancestor "$BEFORE" "$AFTER" 2>/dev/null; then',
            '              if [ "$BEFORE" = "$AFTER" ]; then',
            '                ZERO_DELTA="1"',
            "              else",
            '                RANGE="${BEFORE}..${AFTER}"',
            "              fi",
            '            elif [ "$CURRENT_REF" != "refs/heads/${DEFAULT_BRANCH}" ] && git rev-parse --verify "origin/${DEFAULT_BRANCH}" >/dev/null 2>&1; then',
            '              BASE="$(git merge-base "origin/${DEFAULT_BRANCH}" "$AFTER" 2>/dev/null || true)"',
            '              if [ -n "$BASE" ] && [ "$BASE" = "$AFTER" ]; then',
            '                ZERO_DELTA="1"',
            '              elif [ -n "$BASE" ]; then',
            '                RANGE="${BASE}..${AFTER}"',
            "              fi",
            "            fi",
            "          fi",
            '          if [ -n "$RANGE" ]; then',
            f'            python3 "{bp_rel_from_repo}/scripts/check_blueprint_health.py" --root "{bp_rel_from_repo}" --check-diff . --diff-range "$RANGE"{gate_flag}',
            '          elif [ "$ZERO_DELTA" = "1" ]; then',
            f'            python3 "{bp_rel_from_repo}/scripts/check_blueprint_health.py" --root "{bp_rel_from_repo}" --check-all-tracked . --skip-tracked-one-way-doors{gate_flag}',
            "          else",
            f'            python3 "{bp_rel_from_repo}/scripts/check_blueprint_health.py" --root "{bp_rel_from_repo}" --check-all-tracked .{gate_flag}',
            "          fi",
        ]
    )

    if is_self_contained:
        checkout_steps = "\n".join(
            [
                "      - name: Checkout repository",
                "        uses: actions/checkout@v4",
                "        with:",
                "          fetch-depth: 0",
            ]
        )
        enforce_step = "\n".join(
            [
                "      - name: Enforce Fail-Closed Docware Blueprint Gate",
                "        run: |",
                range_and_exec,
            ]
        )
    else:
        # Place code repo in `$GITHUB_WORKSPACE/repo` and sibling Blueprint in
        # `$GITHUB_WORKSPACE/<blueprint_dir>` so relative `../<Blueprint>` resolves
        # cleanly without escaping `$GITHUB_WORKSPACE` in actions/checkout@v4.
        bp_checkout_subdir = Path(os.path.normpath(os.path.join("repo", bp_rel_from_repo))).as_posix()
        if bp_checkout_subdir.startswith(".."):
            bp_checkout_subdir = Path(bp_rel_from_repo).name or "blueprint"
        checkout_steps = "\n".join(
            [
                "      - name: Checkout managed repository",
                "        uses: actions/checkout@v4",
                "        with:",
                "          path: repo",
                "          fetch-depth: 0",
                "      - name: Checkout governing Living Blueprint",
                "        if: ${{ vars.DOCWARE_BLUEPRINT_REPO != '' }}",
                "        uses: actions/checkout@v4",
                "        with:",
                "          repository: ${{ vars.DOCWARE_BLUEPRINT_REPO }}",
                "          token: ${{ secrets.DOCWARE_BLUEPRINT_TOKEN || github.token }}",
                f"          path: {bp_checkout_subdir}",
            ]
        )
        enforce_step = "\n".join(
            [
                "      - name: Enforce Fail-Closed Docware Blueprint Gate",
                "        working-directory: repo",
                "        run: |",
                range_and_exec,
            ]
        )

    return "\n".join(
        [
            WORKFLOW_MARKER,
            "name: Docware Blueprint Gate",
            "",
            "on:",
            "  push:",
            "  pull_request:",
            "",
            "jobs:",
            "  blueprint-gate:",
            "    runs-on: ubuntu-latest",
            "    steps:",
            checkout_steps,
            "      - name: Set up Python",
            "        uses: actions/setup-python@v5",
            "        with:",
            '          python-version: "3.11"',
            enforce_step,
            "",
        ]
    )


def update_workflow_file(
    repo_top: Path,
    *,
    content: str | None,
    dry_run: bool,
    force: bool,
) -> bool:
    wf_path = repo_top / WORKFLOW_REL_PATH
    existed = wf_path.is_file()
    original = wf_path.read_text(encoding="utf-8") if existed else ""

    if existed and WORKFLOW_MARKER not in original and not force:
        raise ValueError(
            f"Refusing to modify unmanaged CI workflow {wf_path} without --force"
        )

    if content is None:
        if not existed:
            return False
        if not dry_run:
            wf_path.unlink()
            for parent in (wf_path.parent, wf_path.parent.parent):
                if parent.is_dir() and not any(parent.iterdir()):
                    parent.rmdir()
        return True

    if original == content:
        return False
    if not dry_run:
        wf_path.parent.mkdir(parents=True, exist_ok=True)
        wf_path.write_text(content, encoding="utf-8")
    return True


def collect_target_directories(blueprint_root: Path, explicit_repos: list[Path]) -> list[Path]:
    if explicit_repos:
        return [p.resolve() for p in explicit_repos]

    candidates: list[Path] = [blueprint_root.resolve()]
    manifest_path = blueprint_root / "blueprint.manifest.json"
    if manifest_path.is_file():
        manifest: dict[str, Any] = json.loads(manifest_path.read_text(encoding="utf-8"))
        for repo in manifest.get("managed_repos", []):
            if isinstance(repo, dict) and repo.get("path"):
                target = (blueprint_root / str(repo["path"])).resolve()
                if target not in candidates:
                    candidates.append(target)
    return candidates


def install_or_remove_gates(
    blueprint_root: Path,
    *,
    explicit_repos: list[Path] | None = None,
    install_hook: bool = True,
    install_ci: bool = True,
    uninstall: bool = False,
    dry_run: bool = False,
    force: bool = False,
    run_gates: bool = False,
) -> list[dict[str, Any]]:
    bp_resolved = blueprint_root.resolve()
    operations: list[dict[str, Any]] = []
    seen_toplevels: set[Path] = set()

    for candidate_dir in collect_target_directories(bp_resolved, explicit_repos or []):
        git_info = resolve_git_repo(candidate_dir)
        if git_info is None:
            if install_ci and candidate_dir.is_dir() and candidate_dir not in seen_toplevels:
                seen_toplevels.add(candidate_dir)
                rel_bp = Path(os.path.relpath(bp_resolved, candidate_dir)).as_posix()
                self_contained = not rel_bp.startswith("..")
                wf_body = None if uninstall else render_github_workflow(rel_bp, self_contained, run_gates=run_gates)
                changed = update_workflow_file(
                    candidate_dir, content=wf_body, dry_run=dry_run, force=force
                )
                operations.append(
                    {
                        "repository": str(candidate_dir),
                        "gate": "ci_workflow",
                        "destination": str(candidate_dir / WORKFLOW_REL_PATH),
                        "action": "remove" if uninstall else "sync",
                        "changed": changed,
                    }
                )
            else:
                operations.append(
                    {
                        "repository": str(candidate_dir),
                        "gate": "git_pre_commit",
                        "action": "skipped_non_git",
                        "changed": False,
                    }
                )
            continue

        toplevel, hooks_dir = git_info
        if install_hook and not uninstall:
            version_error = require_git_merge_support(toplevel)
            if version_error:
                raise ValueError(version_error)
        if toplevel in seen_toplevels:
            continue
        seen_toplevels.add(toplevel)

        rel_bp = Path(os.path.relpath(bp_resolved, toplevel)).as_posix()
        self_contained = not rel_bp.startswith("..")

        if install_hook:
            hook_path = hooks_dir / "pre-commit"
            hook_block = None if uninstall else render_hook_block(rel_bp, run_gates=run_gates)
            changed = update_hook_file(hook_path, block=hook_block, dry_run=dry_run)
            operations.append(
                {
                    "repository": str(toplevel),
                    "gate": "git_pre_commit",
                    "destination": str(hook_path),
                    "action": "remove" if uninstall else "sync",
                    "changed": changed,
                }
            )

        if install_ci:
            wf_body = None if uninstall else render_github_workflow(rel_bp, self_contained, run_gates=run_gates)
            changed = update_workflow_file(
                toplevel, content=wf_body, dry_run=dry_run, force=force
            )
            operations.append(
                {
                    "repository": str(toplevel),
                    "gate": "ci_workflow",
                    "destination": str(toplevel / WORKFLOW_REL_PATH),
                    "action": "remove" if uninstall else "sync",
                    "changed": changed,
                }
            )

    return operations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Install or uninstall Docware fail-closed L2 Git pre-commit and L3 CI workflow gates."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Path to the Living Blueprint root (auto-discovered from current/script directory when omitted).",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        action="append",
        default=[],
        help="Specific target repository directory (defaults to Blueprint + all managed_repos).",
    )
    parser.add_argument(
        "--no-git-hook",
        action="store_true",
        help="Skip Git pre-commit hook installation.",
    )
    parser.add_argument(
        "--no-ci",
        action="store_true",
        help="Skip .github/workflows/docware-blueprint-gate.yml generation.",
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help="Remove Docware gate blocks and managed CI workflow files.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without modifying files.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing unmanaged docware-blueprint-gate.yml if present.",
    )
    parser.add_argument(
        "--run-gates",
        action="store_true",
        help="Append --run-gates to generated pre-commit and CI invocations (requires argv-array gates).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output.",
    )
    args = parser.parse_args(argv)

    start_candidate = (
        args.root.resolve()
        if args.root is not None
        else Path(__file__).resolve().parent.parent
    )
    bp_root = discover_blueprint_root(start_candidate) or discover_blueprint_root(Path.cwd())
    if bp_root is None:
        print(
            "Error: Could not locate blueprint.manifest.json. Pass --root <blueprint_dir>.",
            file=sys.stderr,
        )
        return 2

    try:
        ops = install_or_remove_gates(
            bp_root,
            explicit_repos=args.repo,
            install_hook=not args.no_git_hook,
            install_ci=not args.no_ci,
            uninstall=args.uninstall,
            dry_run=args.dry_run,
            force=args.force,
            run_gates=args.run_gates,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "blueprint_root": str(bp_root),
                    "uninstall": args.uninstall,
                    "dry_run": args.dry_run,
                    "operations": ops,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    verb = "Removed" if args.uninstall else "Configured"
    prefix = "[DRY-RUN] " if args.dry_run else ""
    print(f"{prefix}{verb} Docware fail-closed L2/L3 gates for Blueprint at {bp_root}:")
    for op in ops:
        dest = op.get("destination", op["repository"])
        print(f"  - [{op['gate']}] {op['action']} -> {dest} (changed={op['changed']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
