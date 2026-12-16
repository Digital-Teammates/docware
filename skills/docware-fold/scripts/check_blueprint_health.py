#!/usr/bin/env python3
"""Manifest-driven structural and fail-closed Git/CI gate validator for a 4-Layer Living Blueprint.

Enforces deterministic Structural Integrity invariants configured by `blueprint.manifest.json`:
1. Checker version compatibility (`[CHECKER_VERSION_MISMATCH]`) and required 4-layer file completeness.
2. Zero forbidden legacy terms outside exempt glossary files (`[FORBIDDEN_TERM]`).
3. Zero patch-history residue (`[PATCH_RESIDUE]`) or implementation symbol leaks (`[CODE_LEAK]`) in Layer 1.
4. Strict file line-count ceilings (`[LINE_LIMIT]`) and managed-repo thin pointers (`[THIN_POINTER_LIMIT]`, exempting the Docware-managed block).
5. Deep `AC-xx` acceptance-criteria validation: zero duplicates (`[AC_DUPLICATE]`), non-empty 5-column Given/When/Then cells (`[AC_INCOMPLETE]`), 100% Layer 3 <-> Layer 4 ID parity (`[AC_PARITY]`), and mandatory verification evidence on every sealed row (`[AC_UNVERIFIED_SEAL]`).

When invoked as a Git pre-commit or CI gate (`--check-staged`, `--check-diff`, or `--check-all-tracked`), also enforces:
6. Strict Fail-Closed Git execution (`[GIT_CHECK_ERROR]`, exit code `2`): invalid diff ranges, missing commit objects, non-Git directories, or unparseable Git outputs never silently pass as empty diffs.
7. Zero rogue shadow spec/PRD/handoff files added or modified inside managed code repositories (`[ROGUE_SPEC_FILE]`).
8. Per-card, path-scoped One-Way Door interception (`[ONE_WAY_DOOR_BLOCKED]`) across additions, modifications, renames, AND deletions (`ACMRD`), rejecting unanchored global wildcards (`*`, `**/*`, `**/**`, `*/**`, etc.) and `..` traversals (`[ONE_WAY_DOOR_INVALID_SCOPE]`), while distinguishing stationary tracked-tree scans from commit-delta gates.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CHECKER_VERSION = "1.5.0"

DOCWARE_BLOCK_START = "<!-- BEGIN DOCWARE MANAGED INSTRUCTIONS -->"
DOCWARE_BLOCK_END = "<!-- END DOCWARE MANAGED INSTRUCTIONS -->"

CHECK_ERROR_PREFIXES = (
    "[GIT_CHECK_ERROR]",
    "[CHECKER_VERSION_MISMATCH]",
    "[DOCWARE_MANAGED_BLOCK_MARKERS]",
    "[CONTRACT_MAP_INVALID]",
    "[CONTRACT_MAP_MISSING]",
    "[RECONCILIATION_INVALID]",
    "[INVALID_GATE_COMMAND]",
    "[GATES_UNCONFIGURED]",
    "[GATE_EXECUTION_ERROR]",
)


def parse_semver(version_str: str) -> tuple[int, int, int] | None:
    m = re.match(r"^\s*(\d+)\.(\d+)(?:\.(\d+))?\s*$", str(version_str))
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))


def strip_docware_managed_block(content: str) -> str:
    """Exclude the installer-managed workflow section when measuring a thin pointer."""
    starts = content.count(DOCWARE_BLOCK_START)
    ends = content.count(DOCWARE_BLOCK_END)
    if starts != ends or starts > 1:
        raise ValueError("Inconsistent Docware managed instruction markers")
    if starts == 0:
        return content
    start = content.index(DOCWARE_BLOCK_START)
    end = content.index(DOCWARE_BLOCK_END, start + len(DOCWARE_BLOCK_START))
    prefix = content[:start].rstrip()
    suffix = content[end + len(DOCWARE_BLOCK_END) :].lstrip("\r\n")
    if prefix and suffix.strip():
        return f"{prefix}\n\n{suffix}"
    if prefix:
        return prefix + "\n"
    return suffix


DEFAULT_PATCH_RESIDUE_PATTERNS = [
    r"\bpreviously\s+was\b",
    r"\bdeprecated\s*:",
    r"\bchanged\s+from\b",
    r"\bsupplemental\s+patch\b",
    r"原定为?",
    r"旧版为",
    r"已废止",
    r"已变更[：:]",
    r"补充修订[：:]",
    r"注：此处已改为",
]

DEFAULT_CODE_LEAK_PATTERNS = [
    r"```(?:python|py|typescript|ts|javascript|js|sql|rust|go|java|bash|sh)\b",
    r"\bSELECT\s+.+\s+FROM\b",
    r"\bCREATE\s+TABLE\b",
    r"\bALTER\s+TABLE\b",
    r"\bdef\s+[a-zA-Z_][a-zA-Z0-9_]*\s*\(",
    r"\bfunction\s+[a-zA-Z_][a-zA-Z0-9_]*\s*\(",
    r"\b[a-zA-Z0-9_-]+\.(?:vue|tsx|jsx|py|rs|go|java)\b",
]

DEFAULT_ROGUE_SPEC_PATTERNS = [
    r"(?:^|/)(?:prd|handoff|spec[-_]patch|supplement)[-_a-z0-9]*\.md$",
    r"(?:^|/).*(?:[-_](?:prd|handoff|spec[-_]patch)|补充需求|补充说明|交接文档|增量补丁).*\.md$",
]

AGENT_METADATA_PREFIXES = (
    ".agents/",
    ".claude/",
    ".cursor/",
    ".windsurf/",
    ".cline/",
    ".clinerules/",
    ".roo/",
    ".kilocode/",
    ".continue/",
    ".goose/",
    ".kiro/",
    ".openhands/",
    ".trae/",
    ".codebuddy/",
    ".workbuddy-ai/",
    ".qoder/",
    ".lingma/",
    ".qwen/",
    ".iflow/",
    ".codeartsdoer/",
    ".dsh/",
    ".comate/",
    ".github/skills/",
    "docs/memory/",
    "docs/specs/",
)

AGENT_METADATA_FILES = {
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    "MEMORY.md",
    ".github/copilot-instructions.md",
    ".github/workflows/docware-blueprint-gate.yml",
}

ROGUE_SPEC_EXEMPT_NAMES = {
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    "MEMORY.md",
    "INDEX.md",
    "README.md",
    "README.zh-CN.md",
    "GLOSSARY.md",
    "METRICS.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "LICENSE.md",
}


def _is_agent_metadata_path(rel_path: str) -> bool:
    if rel_path in AGENT_METADATA_FILES:
        return True
    return any(rel_path.startswith(prefix) for prefix in AGENT_METADATA_PREFIXES)


DEFAULT_MANAGED_GATE_WORKFLOW = ".github/workflows/docware-blueprint-gate.yml"

DEFAULT_ONE_WAY_DOOR_PATTERNS = [
    "migrations/",
    "alembic/",
    "prisma/migrations",
    "DROP TABLE",
    "ALTER TABLE",
    "auth/",
    "security/",
]

STANDALONE_SQL_DDL_KEYWORDS = {"TRUNCATE"}


def _compile_owd_content_regex(pattern: str) -> re.Pattern[str] | None:
    """Compile SQL/DDL keyword rules for case-insensitive, flexible-whitespace matching without affecting path rules."""
    stripped = pattern.strip()
    if not stripped or "/" in stripped or "\\" in stripped or "." in stripped:
        return None
    tokens = stripped.split()
    if not tokens or not all(re.fullmatch(r"[A-Za-z]+", tok) for tok in tokens):
        return None
    upper_tokens = [tok.upper() for tok in tokens]
    if len(upper_tokens) == 1 and upper_tokens[0] not in STANDALONE_SQL_DDL_KEYWORDS:
        return None
    if upper_tokens == ["DROP", "TABLE"]:
        return re.compile(r"\bDROP\s+(?:TEMP(?:ORARY)?\s+)?TABLE\b", flags=re.IGNORECASE)
    joined = r"\s+".join(re.escape(tok) for tok in tokens)
    return re.compile(rf"\b{joined}\b", flags=re.IGNORECASE)

ONE_WAY_DOOR_PENDING_MARKERS = (
    "awaiting_one_way_door_approval",
    "待单向门审批",
)

ONE_WAY_DOOR_BARE_APPROVED_MARKERS = (
    "approved_by_human",
    "单向门已批准",
    "已获单向门批准",
)

RETIRED_CARD_MARKERS = (
    "landed_and_sealed",
    "已封存",
    "已销账",
)

PLACEHOLDER_CELL_VALUES = {
    "",
    "-",
    "—",
    "none",
    "n/a",
    "tbd",
    "todo",
    "无",
    "待补充",
    "待验证",
    "待定",
}

FORBIDDEN_GLOBAL_SCOPES = {"*", "**", "*/*", "**/*", "**/**", "*/**", ".", "./", "/"}

SCOPED_APPROVAL_RE = re.compile(
    r"(?:approved_by_human|单向门已批准|已获单向门批准)\s*\(\s*"
    r"([^,()]+?)\s*,\s*"
    r"(\d{4}-\d{2}-\d{2})\s*,\s*"
    r"(?:scope\s*[:=]\s*)?([^()]+?)\s*\)",
    flags=re.IGNORECASE,
)

SCOPED_PENDING_RE = re.compile(
    r"(?:awaiting_one_way_door_approval|待单向门审批)\s*\(\s*"
    r"(?:scope\s*[:=]\s*)?([^()]+?)\s*\)",
    flags=re.IGNORECASE,
)


@dataclass
class MigrationCardApproval:
    card_id: str
    is_retired: bool
    has_pending: bool
    pending_scopes: list[str]
    has_bare_approval: bool
    approver: str
    approved_date: str
    approved_scopes: list[str]
    invalid_wildcard_scopes: list[str]


def _normalize_scope_pattern(raw_scope: str) -> str:
    s = raw_scope.strip()
    if not s:
        return ""
    s = re.sub(r"/+", "/", s)
    if s.startswith("/"):
        return s
    while s.startswith("./"):
        s = s[2:]
    return s


def _is_forbidden_global_scope(scope_pattern: str) -> bool:
    """Reject absolute paths, parent traversal, and scopes lacking any concrete literal path segment."""
    raw = scope_pattern.strip()
    if not raw or raw.startswith("/"):
        return True
    norm_scope = _normalize_scope_pattern(raw)
    if not norm_scope or norm_scope in FORBIDDEN_GLOBAL_SCOPES or norm_scope.startswith("/"):
        return True
    parts = norm_scope.rstrip("/").split("/")
    if any(part in ("", ".", "..") for part in parts):
        return True
    has_literal_segment = any(
        part and not any(ch in part for ch in "*?[]") for part in parts
    )
    return not has_literal_segment


def _split_scope_tokens(raw_scopes: str) -> list[str]:
    tokens = []
    for part in re.split(r"[,;]+", raw_scopes):
        cleaned = part.strip().strip("`'\"")
        while cleaned.startswith("./") and len(cleaned) > 2:
            cleaned = cleaned[2:]
        if cleaned:
            tokens.append(cleaned)
    return tokens


def _scope_matches_path(rel_path: str, scope_pattern: str) -> bool:
    if _is_forbidden_global_scope(scope_pattern):
        return False
    norm_path = _normalize_scope_pattern(rel_path)
    norm_scope = _normalize_scope_pattern(scope_pattern)
    if not norm_path or not norm_scope:
        return False
    if norm_scope.endswith("/"):
        return norm_path.startswith(norm_scope)

    path_parts = norm_path.split("/")
    pattern_parts = norm_scope.split("/")

    def match_segments(path_index: int, pattern_index: int) -> bool:
        if pattern_index == len(pattern_parts):
            return path_index == len(path_parts)
        pattern_part = pattern_parts[pattern_index]
        if pattern_part == "**":
            return match_segments(path_index, pattern_index + 1) or (
                path_index < len(path_parts)
                and match_segments(path_index + 1, pattern_index)
            )
        return (
            path_index < len(path_parts)
            and fnmatch.fnmatchcase(path_parts[path_index], pattern_part)
            and match_segments(path_index + 1, pattern_index + 1)
        )

    return match_segments(0, 0)


def parse_migration_card_approvals(migration_text: str) -> dict[str, MigrationCardApproval]:
    """Extract per-card One-Way Door approval states and path scopes from Layer 4."""
    segments: dict[str, list[str]] = {}
    lines = migration_text.splitlines()

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("|"):
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            if cells:
                owner_match = re.search(r"\b(MIG-\d{2,4})\b", cells[0])
                if owner_match:
                    segments.setdefault(owner_match.group(1), []).append(stripped)

    current_cid: str | None = None
    heading_re = re.compile(
        r"^(?:#{2,4}\s+.*?\b(MIG-\d{2,4})\b|[-*]\s+\*\*Card ID[^*]*\*\*:\s*`?(MIG-\d{2,4})`?)"
    )
    for line in lines:
        stripped = line.strip()
        m = heading_re.match(stripped)
        if m:
            current_cid = m.group(1) or m.group(2)
            segments.setdefault(current_cid, []).append(stripped)
        elif current_cid is not None:
            if stripped.startswith("# ") and not re.search(r"\bMIG-\d{2,4}\b", stripped):
                current_cid = None
            elif not stripped.startswith("|"):
                segments[current_cid].append(stripped)

    cards: dict[str, MigrationCardApproval] = {}
    for cid, seg_lines in segments.items():
        blob = "\n".join(seg_lines)
        is_retired = any(m in blob for m in RETIRED_CARD_MARKERS) or bool(
            re.search(r"\bSEALED\b", blob) and not re.search(r"\bUNSEALED\b", blob)
        )
        has_pending = any(m in blob for m in ONE_WAY_DOOR_PENDING_MARKERS)
        pending_scopes: list[str] = []
        for pm in SCOPED_PENDING_RE.finditer(blob):
            pending_scopes.extend(_split_scope_tokens(pm.group(1)))

        approver = ""
        approved_date = ""
        approved_scopes: list[str] = []
        invalid_wildcards: list[str] = []
        for am in SCOPED_APPROVAL_RE.finditer(blob):
            approver = am.group(1).strip()
            approved_date = am.group(2).strip()
            for tok in _split_scope_tokens(am.group(3)):
                if _is_forbidden_global_scope(tok):
                    invalid_wildcards.append(tok)
                else:
                    approved_scopes.append(tok)

        has_bare = any(m in blob for m in ONE_WAY_DOOR_BARE_APPROVED_MARKERS) and not (
            approved_scopes or invalid_wildcards
        )

        cards[cid] = MigrationCardApproval(
            card_id=cid,
            is_retired=is_retired,
            has_pending=has_pending,
            pending_scopes=pending_scopes,
            has_bare_approval=has_bare,
            approver=approver,
            approved_date=approved_date,
            approved_scopes=approved_scopes,
            invalid_wildcard_scopes=invalid_wildcards,
        )
    return cards


PRESET_LAYOUTS: dict[str, dict[str, Any]] = {
    "zh": {
        "layers": [
            "01-活态产品终态书",
            "02-认知演进与避坑账本",
            "03-确定性契约与验收标尺",
            "04-实时构建状态快照",
        ],
        "overview_file": "01-活态产品终态书/00-产品全景与核心原则.md",
        "glossary_file": "01-活态产品终态书/99-全局自然术语字典.md",
        "ac_matrix_file": "03-确定性契约与验收标尺/04-端到端验收判据矩阵.md",
        "snapshot_board_file": "04-实时构建状态快照/00-当前断点与待拍板看板.md",
        "ac_status_file": "04-实时构建状态快照/01-验收封存对齐表.md",
        "migration_file": "04-实时构建状态快照/02-在途结构演进与退役清单.md",
        "archive_readme": "99-历史归档与过程留痕/README.md",
    },
    "en": {
        "layers": [
            "01-end-state-spec",
            "02-decision-ledger",
            "03-contract-baseline",
            "04-build-snapshot",
        ],
        "overview_file": "01-end-state-spec/00-product-overview.md",
        "glossary_file": "01-end-state-spec/99-glossary.md",
        "ac_matrix_file": "03-contract-baseline/04-acceptance-criteria-matrix.md",
        "snapshot_board_file": "04-build-snapshot/00-current-focus-board.md",
        "ac_status_file": "04-build-snapshot/01-acceptance-seal-table.md",
        "migration_file": "04-build-snapshot/02-active-migrations.md",
        "archive_readme": "99-historical-archive/README.md",
    },
}


def detect_preset(root: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    lang = manifest.get("language")
    if lang in PRESET_LAYOUTS:
        base = dict(PRESET_LAYOUTS[lang])
    elif (root / "01-活态产品终态书").is_dir():
        base = dict(PRESET_LAYOUTS["zh"])
    else:
        base = dict(PRESET_LAYOUTS["en"])

    custom_paths = manifest.get("paths", {})
    if isinstance(custom_paths, dict):
        base.update(custom_paths)
    return base


def load_manifest(root: Path) -> dict[str, Any]:
    manifest_path = root / "blueprint.manifest.json"
    if manifest_path.is_file():
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    return {}


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _collect_git_changes(
    repo_dir: Path,
    *,
    staged: bool,
    diff_range: str | None = None,
    all_tracked: bool = False,
    read_tracked_lines: bool = True,
) -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[str]]:
    """Fail-closed Git inspection returning `(file_ops, added_lines, check_errors)`."""
    if not repo_dir.is_dir():
        return (
            [],
            [],
            [f"[GIT_CHECK_ERROR] Target repository directory does not exist: {repo_dir}"],
        )

    wt_res = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "--is-inside-work-tree"],
        text=True,
        capture_output=True,
        check=False,
    )
    if wt_res.returncode != 0 or wt_res.stdout.strip() != "true":
        detail = wt_res.stderr.strip() or "not a Git working tree"
        return (
            [],
            [],
            [f"[GIT_CHECK_ERROR] Invalid Git repository '{repo_dir}': {detail}"],
        )

    if all_tracked:
        ls_res = subprocess.run(
            ["git", "-C", str(repo_dir), "ls-files", "-z"],
            text=True,
            capture_output=True,
            check=False,
        )
        if ls_res.returncode != 0:
            detail = ls_res.stderr.strip() or f"exit {ls_res.returncode}"
            return (
                [],
                [],
                [f"[GIT_CHECK_ERROR] git ls-files failed in '{repo_dir}': {detail}"],
            )
        tracked_paths = [path for path in ls_res.stdout.split("\0") if path]
        tracked: list[tuple[str, str]] = []
        tracked_lines: list[tuple[str, str]] = []
        read_errors: list[str] = []
        for rel_path in tracked_paths:
            file_path = repo_dir / rel_path
            is_link = file_path.is_symlink()
            if not is_link and not file_path.exists():
                tracked.append(("D", rel_path))
                continue
            tracked.append(("A", rel_path))
            if not read_tracked_lines:
                continue
            try:
                if is_link:
                    content = os.readlink(file_path).encode("utf-8", errors="replace")
                else:
                    content = file_path.read_bytes()
            except OSError as exc:
                read_errors.append(
                    f"[GIT_CHECK_ERROR] Cannot read tracked file '{rel_path}' in '{repo_dir}': {exc}"
                )
                continue
            if b"\0" in content:
                continue
            text = content.decode("utf-8", errors="replace")
            if text:
                tracked_lines.append((rel_path, text))
        return tracked, tracked_lines, read_errors

    if staged:
        names_cmd = [
            "git",
            "-c",
            "core.quotepath=false",
            "-C",
            str(repo_dir),
            "diff",
            "--cached",
            "--name-status",
            "--diff-filter=ACMRD",
        ]
        patch_cmd = [
            "git",
            "-c",
            "core.quotepath=false",
            "-C",
            str(repo_dir),
            "diff",
            "--cached",
            "-U0",
            "--diff-filter=ACMR",
        ]
    else:
        target_range = (diff_range or "").strip()
        if not target_range or target_range.startswith("-"):
            return (
                [],
                [],
                [f"[GIT_CHECK_ERROR] Invalid or empty --diff-range: {diff_range!r}"],
            )
        names_cmd = [
            "git",
            "-c",
            "core.quotepath=false",
            "-C",
            str(repo_dir),
            "diff",
            "--name-status",
            "--diff-filter=ACMRD",
            target_range,
            "--",
        ]
        patch_cmd = [
            "git",
            "-c",
            "core.quotepath=false",
            "-C",
            str(repo_dir),
            "diff",
            "-U0",
            "--diff-filter=ACMR",
            target_range,
            "--",
        ]

    names_res = subprocess.run(names_cmd, text=True, capture_output=True, check=False)
    if names_res.returncode != 0:
        detail = names_res.stderr.strip() or f"exit {names_res.returncode}"
        return (
            [],
            [],
            [f"[GIT_CHECK_ERROR] git diff --name-status failed in '{repo_dir}': {detail}"],
        )

    file_ops: list[tuple[str, str]] = []
    for raw_line in names_res.stdout.splitlines():
        if not raw_line.strip():
            continue
        parts = raw_line.split("\t")
        status_code = parts[0].strip()
        if status_code.startswith("R") and len(parts) >= 3:
            file_ops.append(("D", parts[1].strip()))
            file_ops.append(("A", parts[2].strip()))
        elif status_code.startswith("C") and len(parts) >= 3:
            file_ops.append(("C", parts[2].strip()))
        elif len(parts) >= 2 and status_code:
            file_ops.append((status_code[0], parts[1].strip()))
        else:
            return (
                [],
                [],
                [
                    f"[GIT_CHECK_ERROR] Unparseable git diff --name-status line in '{repo_dir}': {raw_line!r}"
                ],
            )

    patch_res = subprocess.run(patch_cmd, text=True, capture_output=True, check=False)
    if patch_res.returncode != 0:
        detail = patch_res.stderr.strip() or f"exit {patch_res.returncode}"
        return (
            [],
            [],
            [f"[GIT_CHECK_ERROR] git diff -U0 failed in '{repo_dir}': {detail}"],
        )

    added_blocks: list[tuple[str, str]] = []
    current_file = ""
    current_hunk_lines: list[str] = []

    def flush_hunk() -> None:
        if current_file and current_hunk_lines:
            added_blocks.append((current_file, "\n".join(current_hunk_lines)))
        current_hunk_lines.clear()

    for raw_line in patch_res.stdout.splitlines():
        if raw_line.startswith("+++ b/"):
            flush_hunk()
            current_file = raw_line[6:].strip()
        elif raw_line.startswith("+") and not raw_line.startswith("+++"):
            current_hunk_lines.append(raw_line[1:])
        else:
            flush_hunk()
    flush_hunk()
    return file_ops, added_blocks, []


def _git_version(repo_dir: Path) -> tuple[int, int, int] | None:
    result = subprocess.run(
        ["git", "--version"], text=True, capture_output=True, check=False,
    )
    if result.returncode != 0:
        return None
    fields = result.stdout.strip().split()
    if len(fields) < 3:
        return None
    raw_parts = fields[2].split(".")
    try:
        numbers = [int("".join(ch for ch in part if ch.isdigit())) for part in raw_parts[:3]]
    except ValueError:
        return None
    while len(numbers) < 3:
        numbers.append(0)
    return tuple(numbers[:3])


def _require_git_merge_tree(repo_dir: Path) -> str | None:
    version = _git_version(repo_dir)
    if version is None:
        return f"[GIT_CHECK_ERROR] cannot determine Git version in '{repo_dir}'"
    if version < (2, 38, 0):
        detected = ".".join(str(part) for part in version)
        return (
            "[GIT_CHECK_ERROR] Docware merge gate requires Git 2.38+ "
            f"(detected {detected}); upgrade Git before using merge validation"
        )
    return None


def _validate_local_merge_delta(
    blueprint_root: Path,
    repo_dir: Path,
    *,
    merge_target: str,
    first_parent: str,
    skip_tracked_one_way_doors: bool = False,
) -> list[str]:
    version_error = _require_git_merge_tree(repo_dir)
    if version_error:
        return [version_error]
    merge_tree = subprocess.run(
        ["git", "-C", str(repo_dir.resolve()), "merge-tree", "--write-tree", first_parent, merge_target],
        text=True, capture_output=True, check=False,
    )
    staged_tree = subprocess.run(
        ["git", "-C", str(repo_dir.resolve()), "write-tree"],
        text=True, capture_output=True, check=False,
    )
    tree_lines = merge_tree.stdout.splitlines()
    expected_tree = tree_lines[0].strip() if tree_lines else ""
    actual_tree = staged_tree.stdout.strip()
    if (
        merge_tree.returncode not in {0, 1}
        or staged_tree.returncode != 0
        or not re.fullmatch(r"[0-9a-f]{40,64}", expected_tree)
        or not re.fullmatch(r"[0-9a-f]{40,64}", actual_tree)
    ):
        detail = merge_tree.stderr.strip() or staged_tree.stderr.strip() or "Git did not produce the expected merge/index tree objects"
        return [f"[GIT_CHECK_ERROR] cannot inspect local merge index against automatic merge tree: {detail}"]
    resolution_diff = subprocess.run(
        ["git", "-C", str(repo_dir.resolve()), "diff", "--name-only", expected_tree, actual_tree, "--"],
        text=True, capture_output=True, check=False,
    )
    if resolution_diff.returncode != 0:
        detail = resolution_diff.stderr.strip() or f"exit {resolution_diff.returncode}"
        return [f"[GIT_CHECK_ERROR] cannot inspect local merge-resolution delta: {detail}"]
    resolution_paths = {line.strip() for line in resolution_diff.stdout.splitlines() if line.strip()}
    if not resolution_paths:
        return []

    merge_manifest = load_manifest(blueprint_root)
    merge_layout = detect_preset(blueprint_root, merge_manifest)
    merge_receipt_rel = _blueprint_rel_path(
        blueprint_root, repo_dir.resolve(),
        str((merge_manifest.get("paths") or {}).get(
            "reconciliation_file",
            f"{merge_layout['layers'][3]}/reconciliation.json",
        )),
    )
    if merge_receipt_rel and resolution_paths == {merge_receipt_rel}:
        return []
    return validate_git_physical_gates(
        blueprint_root, repo_dir, staged=False,
        diff_range=f"{expected_tree}..{actual_tree}",
        all_tracked=False,
        skip_tracked_one_way_doors=skip_tracked_one_way_doors,
        _single_commit=True,
        _base_commit_override=first_parent,
    )


def validate_git_physical_gates(
    blueprint_root: Path,
    repo_dir: Path,
    *,
    staged: bool,
    diff_range: str | None = None,
    all_tracked: bool = False,
    skip_tracked_one_way_doors: bool = False,
    _single_commit: bool = False,
    _base_commit_override: str | None = None,
) -> list[str]:
    """Enforce fail-closed commit/CI rules against staged, commit-range, or tracked files."""
    if staged and not all_tracked:
        first_parent_res = subprocess.run(
            ["git", "-C", str(repo_dir.resolve()), "rev-parse", "--verify", "HEAD"],
            text=True, capture_output=True, check=False,
        )
        if first_parent_res.returncode == 0:
            first_parent = first_parent_res.stdout.strip()
            if not re.fullmatch(r"[0-9a-f]{40,64}", first_parent):
                return ["[GIT_CHECK_ERROR] Git returned an invalid current HEAD while checking staged changes"]
            merge_head_res = subprocess.run(
                ["git", "-C", str(repo_dir.resolve()), "rev-parse", "-q", "--verify", "MERGE_HEAD"],
                text=True, capture_output=True, check=False,
            )
            if merge_head_res.returncode == 0:
                merge_heads = [line.strip() for line in merge_head_res.stdout.splitlines() if line.strip()]
                if len(merge_heads) != 1 or not re.fullmatch(r"[0-9a-f]{40,64}", merge_heads[0]):
                    return ["[GIT_CHECK_ERROR] local pre-commit supports only a single MERGE_HEAD; flatten octopus merges"]
                return _validate_local_merge_delta(
                    blueprint_root, repo_dir,
                    merge_target=merge_heads[0], first_parent=first_parent,
                    skip_tracked_one_way_doors=skip_tracked_one_way_doors,
                )
            if merge_head_res.returncode != 1:
                detail = merge_head_res.stderr.strip() or f"exit {merge_head_res.returncode}"
                return [f"[GIT_CHECK_ERROR] cannot inspect MERGE_HEAD in '{repo_dir}': {detail}"]

            # Git's pre-merge-commit hook runs before MERGE_HEAD is written.
            # GIT_REFLOG_ACTION identifies that in-flight automatic merge.
            action = os.environ.get("GIT_REFLOG_ACTION", "")
            if action.startswith("merge "):
                target_spec = action[len("merge "):].strip()
                if not target_spec or any(ch.isspace() for ch in target_spec):
                    return ["[GIT_CHECK_ERROR] cannot identify a single merge target from GIT_REFLOG_ACTION; flatten octopus merges"]
                target_res = subprocess.run(
                    ["git", "-C", str(repo_dir.resolve()), "rev-parse", "--verify", f"{target_spec}^{{commit}}"],
                    text=True, capture_output=True, check=False,
                )
                if target_res.returncode != 0:
                    detail = target_res.stderr.strip() or f"cannot resolve {target_spec!r}"
                    return [f"[GIT_CHECK_ERROR] cannot resolve automatic merge target from GIT_REFLOG_ACTION: {detail}"]
                target_sha = target_res.stdout.strip()
                if not re.fullmatch(r"[0-9a-f]{40,64}", target_sha):
                    return ["[GIT_CHECK_ERROR] Git returned an invalid automatic merge target SHA"]
                return _validate_local_merge_delta(
                    blueprint_root, repo_dir,
                    merge_target=target_sha, first_parent=first_parent,
                    skip_tracked_one_way_doors=skip_tracked_one_way_doors,
                )
        elif first_parent_res.returncode != 128:
            detail = first_parent_res.stderr.strip() or f"exit {first_parent_res.returncode}"
            return [f"[GIT_CHECK_ERROR] cannot resolve current HEAD in '{repo_dir}': {detail}"]
        # An unborn repository cannot be in a merge; retain initial-commit behavior.

    if diff_range and not staged and not all_tracked and not _single_commit:
        target_range = diff_range.strip()
        if not target_range or target_range.startswith("-"):
            return [f"[GIT_CHECK_ERROR] Invalid or empty --diff-range: {diff_range!r}"]
        chain = subprocess.run(
            ["git", "-C", str(repo_dir.resolve()), "rev-list", "--reverse", target_range],
            text=True, capture_output=True, check=False,
        )
        if chain.returncode != 0:
            detail = chain.stderr.strip() or f"exit {chain.returncode}"
            return [f"[GIT_CHECK_ERROR] cannot enumerate commits in diff range {diff_range!r}: {detail}"]
        commits = [line.strip() for line in chain.stdout.splitlines() if line.strip()]
        if not commits:
            return []
        if commits:
            per_commit_errors: list[str] = []
            for commit in commits:
                parent_line = subprocess.run(
                    ["git", "-C", str(repo_dir.resolve()), "rev-list", "--parents", "-n", "1", commit],
                    text=True, capture_output=True, check=False,
                )
                if parent_line.returncode != 0:
                    detail = parent_line.stderr.strip() or f"exit {parent_line.returncode}"
                    return [f"[GIT_CHECK_ERROR] cannot inspect parents for commit {commit}: {detail}"]
                parent_fields = parent_line.stdout.split()
                parents = parent_fields[1:]
                if len(parents) > 1:
                    # Merge commits contain branch commits checked independently.
                    # Any difference from the automatic merge tree is validated as a
                    # resolution-only delta and must carry its own first-parent receipt.
                    if len(parents) != 2:
                        return [f"[GIT_CHECK_ERROR] octopus merge {commit} must be flattened into individually reconciled commits"]
                    version_error = _require_git_merge_tree(repo_dir)
                    if version_error:
                        return [version_error]
                    merge_tree = subprocess.run(
                        ["git", "-C", str(repo_dir.resolve()), "merge-tree", "--write-tree", parents[0], parents[1]],
                        text=True, capture_output=True, check=False,
                    )
                    commit_tree = subprocess.run(
                        ["git", "-C", str(repo_dir.resolve()), "rev-parse", f"{commit}^{{tree}}"],
                        text=True, capture_output=True, check=False,
                    )
                    merge_tree_lines = merge_tree.stdout.splitlines()
                    expected_tree = merge_tree_lines[0].strip() if merge_tree_lines else ""
                    actual_tree = commit_tree.stdout.strip()
                    if (
                        merge_tree.returncode not in {0, 1}
                        or commit_tree.returncode != 0
                        or not re.fullmatch(r"[0-9a-f]{40,64}", expected_tree)
                    ):
                        detail = merge_tree.stderr.strip() or commit_tree.stderr.strip() or "merge-tree did not produce a tree object"
                        return [f"[GIT_CHECK_ERROR] cannot inspect automatic merge tree for {commit}: {detail}"]
                    resolution_diff = subprocess.run(
                        ["git", "-C", str(repo_dir.resolve()), "diff", "--name-only", expected_tree, actual_tree, "--"],
                        text=True, capture_output=True, check=False,
                    )
                    if resolution_diff.returncode != 0:
                        detail = resolution_diff.stderr.strip() or f"exit {resolution_diff.returncode}"
                        return [f"[GIT_CHECK_ERROR] cannot inspect merge-resolution delta for {commit}: {detail}"]
                    resolution_paths = {
                        line.strip() for line in resolution_diff.stdout.splitlines() if line.strip()
                    }
                    if not resolution_paths:
                        continue
                    merge_manifest = load_manifest(blueprint_root)
                    merge_layout = detect_preset(blueprint_root, merge_manifest)
                    merge_receipt_rel = _blueprint_rel_path(
                        blueprint_root, repo_dir.resolve(),
                        str((merge_manifest.get("paths") or {}).get(
                            "reconciliation_file",
                            f"{merge_layout['layers'][3]}/reconciliation.json",
                        )),
                    )
                    # Branch commits have already been checked independently. A manually
                    # merged receipt is therefore allowed to combine both histories without
                    # inventing a new business change in the merge commit itself.
                    if merge_receipt_rel and resolution_paths == {merge_receipt_rel}:
                        continue
                    # Real conflict resolution outside reconciliation.json is a new delta:
                    # require a merge-specific receipt for exactly those resolved paths.
                    per_commit_errors.extend(
                        validate_git_physical_gates(
                            blueprint_root, repo_dir, staged=False,
                            diff_range=f"{expected_tree}..{commit}",
                            all_tracked=False,
                            skip_tracked_one_way_doors=skip_tracked_one_way_doors,
                            _single_commit=True,
                            _base_commit_override=parents[0],
                        )
                    )
                    continue
                parent = parents[0] if parents else None
                if not parent:
                    return [f"[GIT_CHECK_ERROR] cannot resolve first parent for commit {commit}"]
                per_commit_errors.extend(
                    validate_git_physical_gates(
                        blueprint_root, repo_dir, staged=False,
                        diff_range=f"{parent}..{commit}",
                        all_tracked=False,
                        skip_tracked_one_way_doors=skip_tracked_one_way_doors,
                        _single_commit=True,
                    )
                )
            return per_commit_errors

    manifest = load_manifest(blueprint_root)
    manifest_rel = _blueprint_rel_path(blueprint_root, repo_dir.resolve(), "blueprint.manifest.json")
    if manifest_rel and (staged or diff_range):
        manifest_text = _read_git_context_text(
            repo_dir.resolve(), manifest_rel, staged=staged, diff_range=diff_range
        )
        if manifest_text is None:
            return ["[GIT_CHECK_ERROR] blueprint.manifest.json is absent from the Git target"]
        try:
            manifest = json.loads(manifest_text)
        except json.JSONDecodeError as exc:
            return [f"[GIT_CHECK_ERROR] target blueprint.manifest.json is invalid JSON: {exc}"]
        if not isinstance(manifest, dict):
            return ["[GIT_CHECK_ERROR] target blueprint.manifest.json must contain an object"]
    layout = detect_preset(blueprint_root, manifest)
    guardrails = manifest.get("guardrails", {})

    rogue_patterns: list[str] = list(
        guardrails.get("rogue_spec_patterns", DEFAULT_ROGUE_SPEC_PATTERNS)
    )
    owd_patterns: list[str] = list(
        guardrails.get("one_way_door_patterns", DEFAULT_ONE_WAY_DOOR_PATTERNS)
    )
    enforce_owd: bool = bool(guardrails.get("enforce_one_way_door_approval", False))
    raw_baseline_scopes: list[str] = [
        str(item).strip()
        for item in guardrails.get("one_way_door_baseline_scopes", [])
        if str(item).strip()
    ]

    scan_owd = not (all_tracked and skip_tracked_one_way_doors)
    repo_root = repo_dir.resolve()
    bp_resolved = blueprint_root.resolve()
    file_ops, added_lines, git_errors = _collect_git_changes(
        repo_root,
        staged=staged,
        diff_range=diff_range,
        all_tracked=all_tracked,
        read_tracked_lines=scan_owd,
    )
    if git_errors:
        return git_errors

    errors: list[str] = []
    valid_baseline_scopes: list[str] = []
    invalid_baseline_scopes: list[str] = []
    for raw_scope in raw_baseline_scopes:
        for tok in _split_scope_tokens(raw_scope):
            if _is_forbidden_global_scope(tok):
                invalid_baseline_scopes.append(tok)
            else:
                valid_baseline_scopes.append(tok)
    if invalid_baseline_scopes:
        errors.append(
            f"[ONE_WAY_DOOR_INVALID_SCOPE] guardrails.one_way_door_baseline_scopes uses forbidden global wildcard scope {invalid_baseline_scopes}; specify concrete directory or file globs"
        )

    if not file_ops:
        return errors

    # Initial repository commits establish the first baseline, not a delta against
    # an existing contract map. Full tracked-tree scans are static checks only.
    has_head = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "--verify", "HEAD"],
        text=True, capture_output=True, check=False,
    ).returncode == 0
    if not all_tracked and (not staged or has_head):
        errors.extend(
            _validate_change_reconciliation(
                blueprint_root, repo_root, manifest, layout, file_ops,
                staged=staged, diff_range=diff_range,
                base_commit_override=_base_commit_override,
            )
        )

    owd_hits_by_file: dict[str, list[str]] = {}
    seen_rogue: set[str] = set()

    for op, rel in file_ops:
        is_agent_metadata = _is_agent_metadata_path(rel)
        abs_lexical = Path(os.path.abspath(repo_root / rel))
        if _is_within(abs_lexical, bp_resolved):
            continue

        if (
            not is_agent_metadata
            and op != "D"
            and rel not in seen_rogue
            and Path(rel).name not in ROGUE_SPEC_EXEMPT_NAMES
            and not rel.startswith(".github/")
        ):
            for pat in rogue_patterns:
                if re.search(pat, rel, flags=re.IGNORECASE):
                    seen_rogue.add(rel)
                    errors.append(
                        f"[ROGUE_SPEC_FILE] {rel} matches shadow-spec pattern '{pat}'; fold product truth and plans into the Living Blueprint instead"
                    )
                    break

        if scan_owd:
            if rel == DEFAULT_MANAGED_GATE_WORKFLOW and op in {"M", "D"}:
                owd_hits_by_file.setdefault(rel, []).append(
                    f"{'deleted path' if op == 'D' else 'modified path'} '{rel}' is a built-in protected Docware CI gate"
                )
            for pat in owd_patterns:
                if pat and _compile_owd_content_regex(pat) is None and pat in rel:
                    action_label = "deleted path" if op == "D" else "path"
                    owd_hits_by_file.setdefault(rel, []).append(
                        f"{action_label} '{rel}' matched '{pat}'"
                    )

    if scan_owd:
        compiled_owd_rules = [(pat, _compile_owd_content_regex(pat)) for pat in owd_patterns if pat]
        for rel, chunk in added_lines:
            # Agent/IDE bridge content and regular Markdown documentation prose (such as
            # README.md, CHANGELOG.md, or docs/USER_GUIDE.md) are human/agent prose rather
            # than executable source or SQL. Path-level checks above still block rogue shadow
            # specs ([ROGUE_SPEC_FILE]) and Markdown files placed inside protected directories
            # (e.g. auth/ or migrations/), while symlinks remain subject to target scanning.
            if not rel or _is_agent_metadata_path(rel):
                continue
            abs_lexical = Path(os.path.abspath(repo_root / rel))
            if _is_within(abs_lexical, bp_resolved):
                continue
            if Path(rel).suffix.lower() == ".md":
                is_link = (repo_root / rel).is_symlink()
                if not is_link and staged:
                    idx_ls = subprocess.run(
                        ["git", "-C", str(repo_root), "ls-files", "-s", "--", rel],
                        text=True, capture_output=True, check=False,
                    )
                    is_link = idx_ls.stdout.lstrip().startswith("120000 ")
                elif not is_link and diff_range:
                    target_rev = diff_range.rsplit("..", 1)[-1].strip()
                    tree_ls = subprocess.run(
                        ["git", "-C", str(repo_root), "ls-tree", target_rev, "--", rel],
                        text=True, capture_output=True, check=False,
                    )
                    is_link = tree_ls.stdout.lstrip().startswith("120000 ")
                if not is_link:
                    continue
            for pat, compiled_re in compiled_owd_rules:
                matched = (
                    bool(compiled_re.search(chunk))
                    if compiled_re is not None
                    else (pat in chunk)
                )
                if matched:
                    owd_hits_by_file.setdefault(rel, []).append(
                        f"diff in '{rel}' matched '{pat}'"
                    )

    if not owd_hits_by_file:
        return errors

    migration_path = bp_resolved / layout["migration_file"]
    migration_rel = _blueprint_rel_path(blueprint_root, repo_root, layout["migration_file"])
    if migration_rel and (staged or diff_range):
        migration_snapshot = _read_git_context_text(
            repo_root, migration_rel, staged=staged, diff_range=diff_range
        )
        if migration_snapshot is None:
            errors.append("[GIT_CHECK_ERROR] migration approval ledger is absent from the Git target")
            migration_text = ""
        else:
            migration_text = migration_snapshot
    else:
        migration_text = (
            migration_path.read_text(encoding="utf-8") if migration_path.is_file() else ""
        )
    cards = parse_migration_card_approvals(migration_text)

    for cid, card in sorted(cards.items()):
        if not card.is_retired and card.invalid_wildcard_scopes:
            errors.append(
                f"[ONE_WAY_DOOR_INVALID_SCOPE] {cid} uses forbidden global wildcard scope {card.invalid_wildcard_scopes}; specify concrete directory or file globs"
            )

    for rel_file, hit_reasons in sorted(owd_hits_by_file.items()):
        explicit_pending_cards = [
            cid
            for cid, card in sorted(cards.items())
            if not card.is_retired
            and card.has_pending
            and (
                any(_scope_matches_path(rel_file, sp) for sp in card.pending_scopes)
                or (not card.pending_scopes and rel_file in migration_text)
            )
        ]
        covering_approved_cards = [
            cid
            for cid, card in sorted(cards.items())
            if not card.is_retired
            and not card.has_pending
            and card.approver
            and any(_scope_matches_path(rel_file, sp) for sp in card.approved_scopes)
        ]
        historical_stationary_covered = False
        if all_tracked:
            historical_sealed_cards = [
                cid
                for cid, card in sorted(cards.items())
                if card.is_retired
                and not card.has_pending
                and card.approver
                and any(_scope_matches_path(rel_file, sp) for sp in card.approved_scopes)
            ]
            baseline_covered = any(
                _scope_matches_path(rel_file, sp) for sp in valid_baseline_scopes
            )
            historical_stationary_covered = bool(
                historical_sealed_cards or baseline_covered
            )

        bare_cards = [
            cid
            for cid, card in sorted(cards.items())
            if not card.is_retired and card.has_bare_approval
        ]

        dedup_reasons = "; ".join(dict.fromkeys(hit_reasons))
        if explicit_pending_cards and not (all_tracked and historical_stationary_covered):
            errors.append(
                f"[ONE_WAY_DOOR_BLOCKED] High-risk change on '{rel_file}' ({dedup_reasons}) blocked by pending approval on {', '.join(explicit_pending_cards)}"
            )
        elif (
            enforce_owd or rel_file == DEFAULT_MANAGED_GATE_WORKFLOW
        ) and not (covering_approved_cards or historical_stationary_covered):
            if bare_cards:
                hint = (
                    f"{', '.join(bare_cards)} has unscoped approval; record "
                    f"approved_by_human(@owner, YYYY-MM-DD, scope: {rel_file}) in Layer 4"
                )
            else:
                hint = (
                    f"no active MIG-xx card in Layer 4 covers '{rel_file}' with "
                    f"approved_by_human(@owner, YYYY-MM-DD, scope: {rel_file})"
                )
            errors.append(
                f"[ONE_WAY_DOOR_BLOCKED] High-risk change on '{rel_file}' ({dedup_reasons}) intercepted: {hint}"
            )

    return errors


def _validate_ac_tables(
    matrix_text: str,
    status_text: str,
    ac_prefix: str,
    ac_matrix_rel: str,
    ac_status_rel: str,
) -> tuple[list[str], set[str]]:
    errors: list[str] = []
    ac_token_re = re.compile(rf"\*\*({re.escape(ac_prefix)}\d{{2,4}})\*\*")

    matrix_occurrences = ac_token_re.findall(matrix_text)
    status_occurrences = ac_token_re.findall(status_text)

    seen_m: set[str] = set()
    dup_m: list[str] = []
    for ac_id in matrix_occurrences:
        if ac_id in seen_m and ac_id not in dup_m:
            dup_m.append(ac_id)
        seen_m.add(ac_id)
    if dup_m:
        errors.append(f"[AC_DUPLICATE] {ac_matrix_rel} defines duplicate IDs: {dup_m}")

    seen_s: set[str] = set()
    dup_s: list[str] = []
    for ac_id in status_occurrences:
        if ac_id in seen_s and ac_id not in dup_s:
            dup_s.append(ac_id)
        seen_s.add(ac_id)
    if dup_s:
        errors.append(f"[AC_DUPLICATE] {ac_status_rel} defines duplicate IDs: {dup_s}")

    matrix_ids = set(matrix_occurrences)
    status_ids = set(status_occurrences)

    if not matrix_ids:
        errors.append(
            f"[AC_EMPTY] {ac_matrix_rel} defines zero **{ac_prefix}xx** acceptance criteria"
        )
    if matrix_ids != status_ids:
        only_matrix = sorted(matrix_ids - status_ids)
        only_status = sorted(status_ids - matrix_ids)
        errors.append(
            f"[AC_PARITY] Mismatch between Layer 3 and Layer 4: only_in_matrix={only_matrix}, only_in_status={only_status}"
        )

    for idx, raw_line in enumerate(matrix_text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped.startswith("|"):
            continue
        m = ac_token_re.search(stripped)
        if not m:
            continue
        ac_id = m.group(1)
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) < 5 or any(c.lower() in PLACEHOLDER_CELL_VALUES for c in cells[:5]):
            errors.append(
                f"[AC_INCOMPLETE] {ac_matrix_rel}:{idx} ({ac_id}) must populate all 5 columns (ID, Scenario, Given/Preconditions, When/Action, Then/Expected)"
            )

    for idx, raw_line in enumerate(status_text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped.startswith("|"):
            continue
        m = ac_token_re.search(stripped)
        if not m:
            continue
        ac_id = m.group(1)
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) >= 3:
            status_cell = cells[2]
            is_sealed = "已封存" in status_cell or (
                bool(re.search(r"\bSEALED\b", status_cell, flags=re.IGNORECASE))
                and not bool(re.search(r"\bUNSEALED\b", status_cell, flags=re.IGNORECASE))
            )
            if is_sealed:
                evidence_cell = cells[3].strip("`*_ ") if len(cells) >= 4 else ""
                if evidence_cell.lower() in PLACEHOLDER_CELL_VALUES:
                    errors.append(
                        f"[AC_UNVERIFIED_SEAL] {ac_status_rel}:{idx} ({ac_id}) is marked SEALED without verification evidence"
                    )

    return errors, matrix_ids



SOURCE_SUFFIXES = {
    ".py", ".pyi", ".ts", ".tsx", ".js", ".jsx", ".vue", ".go", ".rs",
    ".java", ".kt", ".swift", ".cs", ".cpp", ".c", ".h", ".hpp", ".sql",
    ".sh", ".bash", ".yaml", ".yml", ".json", ".toml", ".ini", ".properties",
}
DEFAULT_BOOT_PATH_PATTERNS = ("**/schema.sql", "**/init_db*", "**/bootstrap*.sql")
DEFAULT_BOOT_EXCLUDE_GLOBS = (
    "**/migrations/**", "**/alembic/**", "**/prisma/migrations/**", "**/versions/**",
)
RECONCILIATION_DISPOSITIONS = {
    "docs_updated", "code_updated", "ruling_pending", "no_doc_impact", "docs_only",
}


def _json_read(path: Path, label: str) -> tuple[dict[str, Any] | None, str | None]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, f"{label} file not found: {path}"
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"cannot read {label}: {exc}"
    if not isinstance(payload, dict):
        return None, f"{label} must contain a JSON object"
    return payload, None


def _glob_matches(rel_path: str, patterns: list[str] | tuple[str, ...]) -> bool:
    candidate = rel_path.replace("\\", "/").lstrip("./")
    for raw in patterns:
        pattern = str(raw).replace("\\", "/").lstrip("./")
        if not pattern:
            continue
        if fnmatch.fnmatchcase(candidate, pattern):
            return True
        if pattern.startswith("**/") and fnmatch.fnmatchcase(candidate, pattern[3:]):
            return True
    return False


def _contract_paths(root: Path, manifest: dict[str, Any], layout: dict[str, Any]) -> tuple[Path, Path]:
    custom = manifest.get("paths", {}) if isinstance(manifest.get("paths"), dict) else {}
    contract_rel = str(custom.get("contract_map_file") or f"{layout['layers'][2]}/contract-map.json")
    receipt_rel = str(custom.get("reconciliation_file") or f"{layout['layers'][3]}/reconciliation.json")
    return root / contract_rel, root / receipt_rel


def _managed_repo_entries(root: Path, manifest: dict[str, Any]) -> list[tuple[str, Path, dict[str, Any]]]:
    entries: list[tuple[str, Path, dict[str, Any]]] = []
    for index, raw in enumerate(manifest.get("managed_repos", [])):
        if not isinstance(raw, dict) or not raw.get("path"):
            continue
        repo_id = str(raw.get("id") or Path(str(raw["path"])).name or f"repo-{index + 1}")
        entries.append((repo_id, (root / str(raw["path"])).resolve(), raw))
    if not entries and manifest.get("topology") == "embedded":
        entries.append(("main", root.parent.resolve(), {"id": "main", "path": "..", "gates": []}))
    return entries


def _safe_repo_file(repo_root: Path, rel: str) -> Path | None:
    candidate = (repo_root / rel).resolve()
    try:
        candidate.relative_to(repo_root.resolve())
    except ValueError:
        return None
    return candidate


def _active_sealed_ac_ids(status_text: str) -> set[str]:
    sealed: set[str] = set()
    for line in status_text.splitlines():
        match = re.search(r"\b(AC-\d{2,4})\b", line)
        if match and re.search(r"\bSEALED\b|已封存", line, flags=re.IGNORECASE):
            sealed.add(match.group(1))
    return sealed


def _migration_card_blobs(text: str) -> dict[str, str]:
    blobs: dict[str, list[str]] = {}
    active: str | None = None
    for line in text.splitlines():
        heading = re.match(r"^#{2,4}\s+.*?\b(MIG-\d{2,4})\b", line.strip())
        row = re.match(r"^\s*\|\s*\*\*(MIG-\d{2,4})\*\*", line)
        if heading:
            active = heading.group(1)
            blobs.setdefault(active, []).append(line)
        elif row:
            active = row.group(1)
            blobs.setdefault(active, []).append(line)
        elif active:
            if line.startswith("# ") and not re.search(r"\bMIG-\d{2,4}\b", line):
                active = None
            else:
                blobs[active].append(line)
    return {key: "\n".join(lines) for key, lines in blobs.items()}


def _has_nonempty_card_field(blob: str, field: str) -> bool:
    pattern = re.compile(
        rf"(?:^|[|\n])\s*(?:[-*]\s*)?(?:\*\*)?{re.escape(field)}(?:\*\*)?\s*[:=：]\s*(.+)",
        flags=re.IGNORECASE,
    )
    for match in pattern.finditer(blob):
        value = match.group(1).strip().strip("|* `")
        if value and value.lower() not in PLACEHOLDER_CELL_VALUES:
            return True
    return False


def _strip_sql_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.DOTALL)
    return re.sub(r"(?m)--[^\n]*$", " ", text)


def _destructive_ddl(text: str) -> list[str]:
    clean = _strip_sql_comments(text)
    hits = []
    if re.search(r"\bDROP\s+(?:TEMP(?:ORARY)?\s+)?TABLE\b", clean, flags=re.IGNORECASE):
        hits.append("DROP TABLE")
    if re.search(r"\bTRUNCATE\b", clean, flags=re.IGNORECASE):
        hits.append("TRUNCATE")
    if re.search(r"\bALTER\s+TABLE\b[\s\S]{0,240}?\bDROP\s+COLUMN\b", clean, flags=re.IGNORECASE):
        hits.append("ALTER TABLE DROP COLUMN")
    return hits



SCAN_PRUNE_DIRS = {
    ".git", ".venv", "venv", "env", "node_modules", "site-packages",
    "__pycache__", ".tox", ".nox", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", ".cache",
}


def _skip_scan_path(rel_path: str) -> bool:
    parts = Path(rel_path.replace("\\", "/")).parts
    return any(
        part in SCAN_PRUNE_DIRS or part.startswith("99-")
        for part in parts
    )


def _iter_repo_files(repo_root: Path):
    """Yield repository files without walking VCS internals, environments, dependencies, or Layer 99."""
    git = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "-co", "--exclude-standard", "-z"],
        capture_output=True,
        check=False,
    )
    if git.returncode == 0:
        rel_paths = [
            os.fsdecode(item)
            for item in git.stdout.split(b"\0")
            if item
        ]
        for rel in rel_paths:
            if _skip_scan_path(rel):
                continue
            candidate = repo_root / rel
            if candidate.is_file():
                yield candidate
        return

    # Non-Git repositories still get deterministic directory pruning.
    for current, dirs, files in os.walk(repo_root, topdown=True, followlinks=False):
        dirs[:] = [
            name for name in dirs
            if name not in SCAN_PRUNE_DIRS and not name.startswith("99-")
        ]
        current_path = Path(current)
        for name in files:
            candidate = current_path / name
            try:
                rel = candidate.relative_to(repo_root).as_posix()
            except ValueError:
                continue
            if not _skip_scan_path(rel) and candidate.is_file():
                yield candidate


def _verification_is_valid(value: Any) -> bool:
    if not isinstance(value, list) or not value:
        return False
    for item in value:
        if isinstance(item, str):
            if not item.strip():
                return False
            continue
        if isinstance(item, dict):
            command = item.get("command")
            exit_code = item.get("exit_code")
            if not isinstance(command, str) or not command.strip():
                return False
            if type(exit_code) is not int or exit_code != 0:
                return False
            continue
        return False
    return True


def _blueprint_rel_path(root: Path, repo_root: Path, rel: str) -> str | None:
    try:
        prefix = root.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return None
    return f"{prefix}/{rel}" if prefix != "." else rel


def _read_git_context_text(
    repo_root: Path, rel_path: str, *, staged: bool, diff_range: str | None
) -> str | None:
    return _git_blob(repo_root, rel_path, staged=staged, diff_range=diff_range)


def _resolve_git_commit(repo_root: Path, revision: str) -> str | None:
    result = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "--verify", f"{revision}^{{commit}}"],
        text=True, capture_output=True, check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def _materialize_git_snapshot(
    repo_root: Path, *, staged: bool, diff_range: str | None
) -> tuple[tempfile.TemporaryDirectory, Path]:
    """Materialize the Git index or target commit into an isolated validation tree."""
    owner = tempfile.TemporaryDirectory(prefix="docware-git-snapshot-")
    owner_path = Path(owner.name)
    snapshot = owner_path / "tree"
    snapshot.mkdir(parents=True, exist_ok=True)
    index_env = os.environ.copy()

    if staged:
        git_index = None
        checkout_env = None
    else:
        target_spec = (diff_range or "").rsplit("..", 1)[-1].strip()
        target = _resolve_git_commit(repo_root, target_spec) if target_spec else None
        if not target:
            owner.cleanup()
            raise RuntimeError(f"cannot resolve --diff-range target commit: {target_spec!r}")
        git_index = owner_path / "target.index"
        index_env["GIT_INDEX_FILE"] = str(git_index)
        read_tree = subprocess.run(
            ["git", "-C", str(repo_root), "read-tree", target],
            env=index_env, text=True, capture_output=True, check=False,
        )
        if read_tree.returncode != 0:
            owner.cleanup()
            detail = read_tree.stderr.strip() or f"exit {read_tree.returncode}"
            raise RuntimeError(f"cannot read target commit {target} into a temporary Git index: {detail}")
        checkout_env = index_env

    checkout = subprocess.run(
        ["git", "-C", str(repo_root), "checkout-index", "--all", "--force",
         f"--prefix={str(snapshot)}/"],
        env=checkout_env,
        text=True, capture_output=True, check=False,
    )
    if checkout.returncode != 0:
        owner.cleanup()
        detail = checkout.stderr.strip() or f"exit {checkout.returncode}"
        source = "Git index" if staged else f"target commit {target}"
        raise RuntimeError(f"cannot materialize {source}: {detail}")
    return owner, snapshot


def _validate_source_assertions(
    contract: dict[str, Any],
    repo_entries: list[tuple[str, Path, dict[str, Any]]],
    *,
    git_context: tuple[Path, bool, str | None, Path | None] | None = None,
) -> list[str]:
    errors: list[str] = []
    assertions = contract.get("source_assertions", [])
    if not isinstance(assertions, list):
        return [f"[CONTRACT_MAP_INVALID] {contract.get('contract_id')}: source_assertions must be an array"]
    contract_repos = contract.get("repositories")
    if isinstance(contract.get("repository"), str):
        contract_repos = [contract["repository"]]
    if not isinstance(contract_repos, list) or not contract_repos:
        contract_repos = [entry[0] for entry in repo_entries] if len(repo_entries) == 1 else []
    selected = [entry for entry in repo_entries if entry[0] in contract_repos]
    for assertion in assertions:
        if not isinstance(assertion, dict):
            errors.append(f"[CONTRACT_MAP_INVALID] {contract.get('contract_id')}: source assertion must be an object")
            continue
        path_rel = assertion.get("path")
        operators = [key for key in ("contains", "not_contains", "regex") if key in assertion]
        if not isinstance(path_rel, str) or not path_rel or len(operators) != 1:
            errors.append(f"[CONTRACT_MAP_INVALID] {contract.get('contract_id')}: each source assertion needs path and exactly one assertion operator")
            continue
        operator = operators[0]
        expected = assertion[operator]
        if not isinstance(expected, str) or not expected:
            errors.append(f"[CONTRACT_MAP_INVALID] {contract.get('contract_id')}: {operator} must be a non-empty string")
            continue
        if operator == "regex":
            try:
                compiled = re.compile(expected, flags=re.MULTILINE)
            except re.error as exc:
                errors.append(f"[CONTRACT_MAP_INVALID] {contract.get('contract_id')}: invalid source regex: {exc}")
                continue
        else:
            compiled = None
        if not selected:
            errors.append(f"[CONTRACT_MAP_INVALID] {contract.get('contract_id')}: source assertion must identify repository when multiple managed repos exist")
            continue
        for repo_id, repo_root, _cfg in selected:
            source = _safe_repo_file(repo_root, path_rel)
            try:
                if git_context and repo_root.resolve() == git_context[0].resolve():
                    snapshot_root = git_context[3] if len(git_context) > 3 else None
                    if snapshot_root is not None:
                        snapshot_file = _safe_repo_file(snapshot_root, path_rel)
                        if snapshot_file is None or not snapshot_file.is_file():
                            raise FileNotFoundError(f"{path_rel} is absent from the Git snapshot")
                        content = snapshot_file.read_text(encoding="utf-8")
                    else:
                        content = _read_git_context_text(
                            repo_root, path_rel, staged=git_context[1], diff_range=git_context[2]
                        )
                        if content is None:
                            raise FileNotFoundError(f"{path_rel} is absent from the Git target")
                else:
                    if source is None or not source.is_file():
                        errors.append(f"[CONTRACT_ASSERTION_DRIFT] {contract.get('contract_id')}:{repo_id}/{path_rel} source file is missing")
                        continue
                    content = source.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                errors.append(f"[CONTRACT_ASSERTION_DRIFT] {contract.get('contract_id')}:{repo_id}/{path_rel} cannot be read: {exc}")
                continue
            matched = (
                expected in content if operator == "contains" else
                expected not in content if operator == "not_contains" else
                bool(compiled.search(content))
            )
            if not matched:
                errors.append(f"[CONTRACT_ASSERTION_DRIFT] {contract.get('contract_id')}:{repo_id}/{path_rel} failed {operator}: {expected!r}")
    return errors


def validate_contract_integrity(
    root: Path, manifest: dict[str, Any], layout: dict[str, Any],
    *, git_context: tuple[Path, bool, str | None, Path | None] | None = None,
) -> list[str]:
    if not bool(manifest.get("enforce_contract_map", False)):
        return []
    errors: list[str] = []
    contract_path, _receipt_path = _contract_paths(root, manifest, layout)
    contract_map, load_error = _json_read(contract_path, "contract-map.json")
    if load_error or contract_map is None:
        return [f"[CONTRACT_MAP_MISSING] {load_error or contract_path}"]
    contracts = contract_map.get("contracts")
    if not isinstance(contracts, list):
        return ["[CONTRACT_MAP_INVALID] contracts must be an array"]

    matrix_path = root / layout["ac_matrix_file"]
    status_path = root / layout["ac_status_file"]
    matrix_text = matrix_path.read_text(encoding="utf-8") if matrix_path.is_file() else ""
    status_text = status_path.read_text(encoding="utf-8") if status_path.is_file() else ""
    known_acs = set(re.findall(r"\bAC-\d{2,4}\b", matrix_text))
    sealed_acs = _active_sealed_ac_ids(status_text)
    layer4_text = "\n".join(
        path.read_text(encoding="utf-8")
        for rel in (layout["snapshot_board_file"], layout["migration_file"])
        if (path := root / rel).is_file()
    )
    repo_entries = _managed_repo_entries(root, manifest)
    seen_ids: set[str] = set()
    for contract in contracts:
        if not isinstance(contract, dict):
            errors.append("[CONTRACT_MAP_INVALID] each contract must be an object")
            continue
        cid = str(contract.get("contract_id") or "")
        if not re.fullmatch(r"C-\d{2,4}", cid) or cid in seen_ids:
            errors.append(f"[CONTRACT_MAP_INVALID] invalid or duplicate contract_id: {cid!r}")
            continue
        seen_ids.add(cid)
        authority = contract.get("authority")
        reconciliation = contract.get("reconciliation")
        lifecycle = contract.get("lifecycle")
        if authority not in {"confirmed", "observed_unconfirmed"}:
            errors.append(f"[CONTRACT_MAP_INVALID] {cid}: invalid authority {authority!r}")
        if reconciliation not in {"aligned", "drifted", "pending"}:
            errors.append(f"[CONTRACT_MAP_INVALID] {cid}: invalid reconciliation {reconciliation!r}")
        if lifecycle not in {"active", "superseded", "retired"}:
            errors.append(f"[CONTRACT_MAP_INVALID] {cid}: invalid lifecycle {lifecycle!r}")
        code_globs = contract.get("code_globs", [])
        doc_anchors = contract.get("doc_anchors", [])
        acceptance_ids = contract.get("acceptance_ids", [])
        if not isinstance(code_globs, list) or not all(isinstance(x, str) and x for x in code_globs):
            errors.append(f"[CONTRACT_MAP_INVALID] {cid}: code_globs must be an array of non-empty strings")
            code_globs = []
        if not isinstance(doc_anchors, list) or not all(isinstance(x, str) and x for x in doc_anchors):
            errors.append(f"[CONTRACT_MAP_INVALID] {cid}: doc_anchors must be an array of non-empty strings")
            doc_anchors = []
        if not isinstance(acceptance_ids, list) or not all(isinstance(x, str) for x in acceptance_ids):
            errors.append(f"[CONTRACT_MAP_INVALID] {cid}: acceptance_ids must be an array of strings")
            acceptance_ids = []
        for anchor in doc_anchors:
            anchor_path = str(anchor).split("#", 1)[0]
            if not anchor_path or not (root / anchor_path).is_file():
                errors.append(f"[CONTRACT_DOC_ANCHOR_MISSING] {cid}: {anchor}")
        for ac_id in acceptance_ids:
            if ac_id not in known_acs:
                errors.append(f"[CONTRACT_AC_MISSING] {cid}: {ac_id} does not exist in Layer 3")
            if lifecycle == "active" and (authority != "confirmed" or reconciliation != "aligned") and ac_id in sealed_acs:
                errors.append(f"[UNCONFIRMED_OR_DRIFTED_CONTRACT_SEAL] {cid} -> {ac_id} cannot be SEALED")
        if lifecycle == "active" and reconciliation == "drifted":
            tracked = False
            for line in layer4_text.splitlines():
                if (
                    re.search(r"\b(?:DRIFT-\d{2,4}|MIG-\d{2,4})\b", line)
                    and re.search(rf"\b{re.escape(cid)}\b", line)
                    and not re.search(r"\b(?:SEALED|RESOLVED)\b|已销账|已封存", line, flags=re.IGNORECASE)
                ):
                    tracked = True
                    break
            if not tracked:
                errors.append(f"[UNTRACKED_CONTRACT_DRIFT] {cid}: drifted contract needs an open DRIFT-xx or MIG-xx item in Layer 4")
        if lifecycle == "active" and authority == "confirmed" and reconciliation == "aligned":
            errors.extend(
                _validate_source_assertions(contract, repo_entries, git_context=git_context)
            )

    # Boot-path destructive DDL is forbidden outside versioned, one-shot migrations.
    patterns = manifest.get("boot_path_patterns", list(DEFAULT_BOOT_PATH_PATTERNS))
    excludes = manifest.get("boot_path_exclude_globs", list(DEFAULT_BOOT_EXCLUDE_GLOBS))
    if not isinstance(patterns, list) or not all(isinstance(x, str) for x in patterns):
        errors.append("[CONTRACT_MAP_INVALID] boot_path_patterns must be an array of strings")
        patterns = list(DEFAULT_BOOT_PATH_PATTERNS)
    if not isinstance(excludes, list) or not all(isinstance(x, str) for x in excludes):
        errors.append("[CONTRACT_MAP_INVALID] boot_path_exclude_globs must be an array of strings")
        excludes = list(DEFAULT_BOOT_EXCLUDE_GLOBS)
    migration_path = root / layout["migration_file"]
    migration_text = migration_path.read_text(encoding="utf-8") if migration_path.is_file() else ""
    migration_cards = parse_migration_card_approvals(migration_text)
    card_blobs = _migration_card_blobs(migration_text)
    for repo_id, repo_root, _cfg in repo_entries:
        scan_root = (
            git_context[3]
            if git_context and len(git_context) > 3 and git_context[3] is not None
            and repo_root.resolve() == git_context[0].resolve()
            else repo_root
        )
        if not scan_root.is_dir():
            continue
        for source in _iter_repo_files(scan_root):
            if not source.is_file():
                continue
            try:
                rel = source.relative_to(scan_root).as_posix()
            except ValueError:
                continue
            if _glob_matches(rel, excludes) or not _glob_matches(rel, patterns):
                continue
            try:
                content = source.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            hits = _destructive_ddl(content)
            if hits:
                errors.append(f"[BOOT_PATH_DESTRUCTIVE_DDL] {repo_id}/{rel}: {'/'.join(hits)} is not allowed in a normal startup/schema path")
        # A destructive one-shot migration still needs a scoped human-approved card and recovery evidence.
        for source in _iter_repo_files(scan_root):
            if not source.is_file():
                continue
            try:
                rel = source.relative_to(scan_root).as_posix()
            except ValueError:
                continue
            if not ("migrations/" in rel or "alembic/" in rel or "prisma/migrations/" in rel or "versions/" in rel):
                continue
            try:
                content = source.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if not _destructive_ddl(content):
                continue
            # A declared baseline scope is accepted only for stationary repository
            # validation. Any changed destructive migration is re-checked below
            # against an active approval card in the Git delta.
            baseline_scopes = (
                manifest.get("guardrails", {}).get("one_way_door_baseline_scopes", [])
                if isinstance(manifest.get("guardrails", {}), dict) else []
            )
            if isinstance(baseline_scopes, list) and any(
                isinstance(scope, str) and _scope_matches_path(rel, scope)
                for scope in baseline_scopes
            ):
                continue
            covering = [
                cid for cid, card in migration_cards.items()
                if card.approver and any(_scope_matches_path(rel, scope) for scope in card.approved_scopes)
            ]
            complete = False
            for cid in covering:
                blob = card_blobs.get(cid, "")
                if all(_has_nonempty_card_field(blob, field) for field in ("data_preservation", "idempotency", "rollback_plan")):
                    complete = True
                    break
            if not complete:
                errors.append(f"[MIGRATION_DATA_PRESERVATION_MISSING] {repo_id}/{rel}: require a scoped approved MIG card with data_preservation, idempotency, and rollback_plan")
    return errors


def _git_blob(repo_root: Path, rel_path: str, *, staged: bool, diff_range: str | None) -> str | None:
    if staged:
        spec = f":{rel_path}"
    elif diff_range:
        target = diff_range.rsplit("..", 1)[-1]
        spec = f"{target}:{rel_path}"
    else:
        spec = f"HEAD:{rel_path}"
    result = subprocess.run(
        ["git", "-C", str(repo_root), "show", spec], text=True, capture_output=True, check=False
    )
    return result.stdout if result.returncode == 0 else None


def _load_receipt_for_git_context(
    root: Path, repo_root: Path, manifest: dict[str, Any], layout: dict[str, Any],
    *, staged: bool, diff_range: str | None,
) -> tuple[dict[str, Any] | None, str | None]:
    _contract_path, receipt_path = _contract_paths(root, manifest, layout)
    try:
        receipt_rel_to_repo = receipt_path.resolve().relative_to(repo_root.resolve()).as_posix()
        is_embedded = True
    except ValueError:
        receipt_rel_to_repo = ""
        is_embedded = False
    # Embedded commits and commits made inside the Blueprint repository read the index/target tree,
    # while standalone code-repository hooks read the sibling Blueprint's current receipt on disk.
    if is_embedded:
        content = _git_blob(repo_root, receipt_rel_to_repo, staged=staged, diff_range=diff_range)
        if content is None:
            source = "Git index" if staged else f"diff target {diff_range}" if diff_range else "Git tree"
            return None, f"reconciliation file is not present in {source}: {receipt_path}"
        try:
            payload = json.loads(content)
        except json.JSONDecodeError as exc:
            return None, f"invalid reconciliation JSON: {exc}"
        return (payload if isinstance(payload, dict) else None), None if isinstance(payload, dict) else "reconciliation must be an object"
    payload, error = _json_read(receipt_path, "reconciliation.json")
    return payload, error


def _validate_change_reconciliation(
    root: Path, repo_root: Path, manifest: dict[str, Any], layout: dict[str, Any],
    file_ops: list[tuple[str, str]], *, staged: bool, diff_range: str | None,
    base_commit_override: str | None = None,
) -> list[str]:
    if not bool(manifest.get("enforce_contract_map", False)) or not file_ops:
        return []

    contract_path, receipt_path = _contract_paths(root, manifest, layout)
    is_blueprint_repo = repo_root.resolve() == root.resolve()
    blueprint_prefix = _blueprint_rel_path(root, repo_root, "")
    is_embedded = blueprint_prefix is not None
    map_rel_to_repo = (
        _blueprint_rel_path(root, repo_root, contract_path.relative_to(root).as_posix())
        if is_embedded else None
    )
    receipt_rel = (
        _blueprint_rel_path(root, repo_root, receipt_path.relative_to(root).as_posix())
        if is_embedded else None
    )

    # On embedded hooks, read the contract map from the index/target tree, never the mutable worktree.
    if is_embedded and (staged or diff_range):
        map_content = _read_git_context_text(
            repo_root, str(map_rel_to_repo), staged=staged, diff_range=diff_range
        )
        if map_content is None:
            return ["[CONTRACT_MAP_MISSING] contract-map.json is absent from the Git target"]
        try:
            contract_map = json.loads(map_content)
        except json.JSONDecodeError as exc:
            return [f"[CONTRACT_MAP_INVALID] staged contract-map.json is invalid JSON: {exc}"]
        if not isinstance(contract_map, dict):
            return ["[CONTRACT_MAP_INVALID] staged contract-map.json must contain a JSON object"]
    else:
        contract_map, map_error = _json_read(contract_path, "contract-map.json")
        if map_error or contract_map is None:
            return [f"[CONTRACT_MAP_MISSING] {map_error or contract_path}"]

    contracts = contract_map.get("contracts", [])
    if not isinstance(contracts, list):
        return ["[CONTRACT_MAP_INVALID] contracts must be an array"]

    repo_entries = _managed_repo_entries(root, manifest)
    repo_id = "blueprint" if is_blueprint_repo else next(
        (rid for rid, path, _cfg in repo_entries if path.resolve() == repo_root.resolve()),
        repo_root.name,
    )
    map_rel = map_rel_to_repo or ""
    receipt_rel = receipt_rel or ""
    normalized_ops = [
        (op, path.replace("\\", "/"))
        for op, path in file_ops
    ]
    receipt_touched = any(path == receipt_rel for _op, path in normalized_ops) if is_embedded else False
    manifest_rel = _blueprint_rel_path(root, repo_root, "blueprint.manifest.json") if is_embedded else None
    is_bootstrap_delta = bool(
        manifest_rel and any(op == "A" and path == manifest_rel for op, path in normalized_ops)
    )
    all_changed = [
        (op, path) for op, path in normalized_ops
        if path != receipt_rel
        and not _is_agent_metadata_path(path)
        and not (is_bootstrap_delta and blueprint_prefix and (
            path == blueprint_prefix or path.startswith(blueprint_prefix.rstrip("/") + "/")
        ))
    ]
    if not all_changed:
        return []

    blueprint_prefix = blueprint_prefix or ""
    code_paths: list[tuple[str, str]] = []
    doc_paths: list[str] = []
    impacted: set[str] = set()
    mapped_source_ids: dict[str, set[str]] = {}
    all_excludes = contract_map.get("exclude_globs", [])
    if not isinstance(all_excludes, list):
        return ["[CONTRACT_MAP_INVALID] exclude_globs must be an array"]

    for op, rel in all_changed:
        if rel == map_rel:
            continue
        if _is_agent_metadata_path(rel):
            continue
        bp_rel = rel
        if blueprint_prefix:
            prefix = blueprint_prefix.rstrip("/") + "/"
            if rel.startswith(prefix):
                bp_rel = rel[len(prefix):]
        if bp_rel != rel or is_blueprint_repo:
            for contract in contracts:
                if not isinstance(contract, dict):
                    continue
                anchors = [
                    str(x).split("#", 1)[0]
                    for x in contract.get("doc_anchors", [])
                    if isinstance(x, str)
                ]
                if bp_rel in anchors:
                    impacted.add(str(contract.get("contract_id", "")))
                    doc_paths.append(rel)
            normative_layers = layout.get("layers", [])[:3]
            if Path(bp_rel).suffix.lower() == ".md" and any(
                bp_rel == layer or bp_rel.startswith(str(layer).rstrip("/") + "/")
                for layer in normative_layers
            ):
                doc_paths.append(rel)

        if not is_blueprint_repo and (not blueprint_prefix or bp_rel == rel):
            source_like = Path(rel).suffix.lower() in SOURCE_SUFFIXES
            for contract in contracts:
                if not isinstance(contract, dict):
                    continue
                ids = contract.get("repositories")
                if isinstance(contract.get("repository"), str):
                    ids = [contract["repository"]]
                if isinstance(ids, list) and ids and repo_id not in ids:
                    continue
                globs = contract.get("code_globs", [])
                if isinstance(globs, list) and _glob_matches(rel, globs):
                    cid = str(contract.get("contract_id", ""))
                    impacted.add(cid)
                    mapped_source_ids.setdefault(rel, set()).add(cid)
            if source_like or any(
                _glob_matches(rel, c.get("code_globs", []))
                for c in contracts if isinstance(c, dict)
            ):
                code_paths.append((op, rel))

    errors: list[str] = []
    new_unmapped = [
        rel for op, rel in code_paths
        if op == "A" and not mapped_source_ids.get(rel) and not _glob_matches(rel, all_excludes)
    ]
    for rel in new_unmapped:
        errors.append(
            f"[UNMAPPED_NEW_CODE_FILE] {repo_id}/{rel} must match contract code_globs or contract-map exclude_globs"
        )

    doc_paths = list(dict.fromkeys(doc_paths))
    map_changed = bool(map_rel and any(path == map_rel for _op, path in all_changed))
    if not code_paths and not doc_paths and not map_changed:
        return errors

    # Embedded changes are only accepted when this very Git delta also refreshes its receipt.
    if is_embedded and not receipt_touched:
        category = (
            "[CODE_DOC_SYNC_REQUIRED]" if code_paths and not doc_paths and not map_changed
            else "[DOC_CODE_SYNC_REQUIRED]" if doc_paths and not code_paths and not map_changed
            else "[CONTRACT_MAP_UNEXPLAINED_DIFF]"
        )
        errors.append(
            f"{category} {repo_id}: reconciliation.json must be changed in the same Git delta"
        )
        return errors

    receipt, receipt_error = _load_receipt_for_git_context(
        root, repo_root, manifest, layout, staged=staged, diff_range=diff_range
    )
    if receipt_error or receipt is None:
        return errors + [f"[RECONCILIATION_INVALID] {receipt_error or receipt_path}"]
    raw_receipts = receipt.get("receipts")
    if raw_receipts is None and "repository" in receipt:
        raw_receipts = [receipt]
    if not isinstance(raw_receipts, list):
        return errors + ["[RECONCILIATION_INVALID] receipts must be an array"]

    candidates = [
        r for r in raw_receipts
        if isinstance(r, dict) and str(r.get("repository", "")) == repo_id
    ]
    if not candidates and is_blueprint_repo:
        candidates = [
            r for r in raw_receipts
            if isinstance(r, dict) and str(r.get("repository", "")) in {"blueprint", "*"}
        ]

    matched_receipt: dict[str, Any] | None = None
    changed_set = {path for _op, path in all_changed}
    standalone_code_repo = not is_embedded and not is_blueprint_repo
    requires_base_binding = standalone_code_repo or is_embedded or base_commit_override is not None
    expected_base_commit: str | None = None
    if requires_base_binding:
        base_spec = "HEAD" if staged else (diff_range.split("..", 1)[0] if diff_range else "HEAD")
        expected_base_commit = base_commit_override or _resolve_git_commit(repo_root, base_spec)
        if not expected_base_commit:
            return errors + [f"[GIT_CHECK_ERROR] cannot resolve receipt base commit {base_spec!r}"]
    stale_base_binding = False
    for candidate in candidates:
        paths = candidate.get("changed_paths")
        if not isinstance(paths, list) or not all(isinstance(x, str) for x in paths):
            continue
        # Exact equality prevents under/over-reporting. Standalone receipts additionally
        # bind to the code repository commit immediately before this delta.
        if set(paths) == changed_set:
            # Compatibility is intentionally narrow: a single legacy embedded
            # receipt without base_commit may still describe a static fixture.
            # Once the ledger has history (or any receipt is explicitly bound),
            # every matching entry must bind to this exact pre-change HEAD.
            legacy_single_embedded_receipt = (
                is_embedded and len(candidates) == 1 and "base_commit" not in candidate
            )
            if (
                requires_base_binding
                and not legacy_single_embedded_receipt
                and candidate.get("base_commit") != expected_base_commit
            ):
                stale_base_binding = True
                continue
            matched_receipt = candidate
            break
    if matched_receipt is None:
        if stale_base_binding:
            return errors + [
                f"[CODE_DOC_SYNC_REQUIRED] {repo_id}: receipt base_commit must equal the pre-change code HEAD {expected_base_commit}; append a fresh entry for this commit"
            ]
        code_only = bool(code_paths) and not doc_paths and not map_changed
        code = (
            "[CODE_DOC_SYNC_REQUIRED]" if code_only
            else "[DOC_CODE_SYNC_REQUIRED]" if doc_paths and not code_paths and not map_changed
            else "[CONTRACT_MAP_UNEXPLAINED_DIFF]"
        )
        return errors + [
            f"{code} {repo_id}: current receipt must exactly match changed paths {sorted(changed_set)}"
        ]

    disposition = matched_receipt.get("disposition")
    reason = matched_receipt.get("reason")
    verification = matched_receipt.get("verification")
    if (
        disposition not in RECONCILIATION_DISPOSITIONS
        or not isinstance(reason, str) or not reason.strip()
        or not _verification_is_valid(verification)
    ):
        errors.append(
            "[RECONCILIATION_INVALID] receipt requires a supported disposition, non-empty reason, and verification strings or {command, exit_code: 0} entries"
        )

    docs_updated = matched_receipt.get("docs_updated", [])
    if not isinstance(docs_updated, list):
        errors.append("[RECONCILIATION_INVALID] docs_updated must be an array")
        docs_updated = []
    for doc in docs_updated:
        if not isinstance(doc, str):
            errors.append(f"[RECONCILIATION_INVALID] docs_updated anchor does not exist: {doc!r}")
            continue
        anchor_rel = doc.split("#", 1)[0]
        if is_embedded and (staged or diff_range):
            git_anchor_rel = _blueprint_rel_path(root, repo_root, anchor_rel)
            anchor_exists = bool(
                git_anchor_rel and _read_git_context_text(
                    repo_root, git_anchor_rel, staged=staged, diff_range=diff_range
                ) is not None
            )
        else:
            anchor_exists = (root / anchor_rel).is_file()
        if not anchor_exists:
            errors.append(f"[RECONCILIATION_INVALID] docs_updated anchor does not exist in the Git target: {doc!r}")

    if code_paths and disposition == "docs_updated":
        if not doc_paths or not docs_updated:
            errors.append("[CODE_DOC_SYNC_REQUIRED] docs_updated requires real changed docs and docs_updated anchors")
        if is_embedded:
            missing_changed_docs = [
                doc for doc in docs_updated
                if (blueprint_prefix.rstrip("/") + "/" + doc.split("#", 1)[0]).lstrip("./") not in changed_set
            ]
            if missing_changed_docs:
                errors.append(
                    f"[CODE_DOC_SYNC_REQUIRED] docs_updated anchors must be changed in this embedded commit: {missing_changed_docs}"
                )

    if code_paths and disposition == "code_updated":
        if not map_changed or not impacted:
            errors.append(
                "[CODE_DOC_SYNC_REQUIRED] code_updated requires a same-delta contract-map update linked to the changed code"
            )

    if code_paths and disposition == "ruling_pending":
        by_id = {str(c.get("contract_id")): c for c in contracts if isinstance(c, dict)}
        if not impacted or any(
            by_id.get(cid, {}).get("reconciliation") not in {"pending", "drifted"}
            for cid in impacted
        ):
            errors.append(
                "[CODE_DOC_SYNC_REQUIRED] ruling_pending requires each impacted contract to be pending or drifted"
            )

    if doc_paths and not code_paths and disposition != "docs_only":
        by_id = {str(c.get("contract_id")): c for c in contracts if isinstance(c, dict)}
        if not impacted or any(
            by_id.get(cid, {}).get("reconciliation") not in {"pending", "drifted"}
            for cid in impacted
        ):
            errors.append(
                "[DOC_CODE_SYNC_REQUIRED] docs-only changes require pending/drifted contracts or a docs_only receipt"
            )

    if disposition == "no_doc_impact":
        if not code_paths or doc_paths or map_changed:
            errors.append(
                "[CODE_DOC_SYNC_REQUIRED] no_doc_impact is valid only for code-only changes with no docs or contract-map delta"
            )
        if not reason.strip():
            errors.append("[CODE_DOC_SYNC_REQUIRED] no_doc_impact requires a reason")

    if disposition == "docs_only" and (code_paths or map_changed):
        errors.append("[DOC_CODE_SYNC_REQUIRED] docs_only is valid only for documentation-only changes")

    if disposition == "code_updated" and not map_changed:
        errors.append("[CONTRACT_MAP_UNEXPLAINED_DIFF] code_updated requires contract-map changes")

    if map_changed and disposition not in RECONCILIATION_DISPOSITIONS:
        errors.append("[CONTRACT_MAP_UNEXPLAINED_DIFF] contract-map changes require an explicit reconciliation disposition")

    # Validate authority/seal and source assertions against the same Git snapshot as the receipt.
    staged_context = (repo_root, staged, diff_range)
    if is_embedded:
        matrix_rel = _blueprint_rel_path(root, repo_root, layout["ac_matrix_file"])
        status_rel = _blueprint_rel_path(root, repo_root, layout["ac_status_file"])
        matrix_text = _read_git_context_text(
            repo_root, str(matrix_rel), staged=staged, diff_range=diff_range
        )
        status_text = _read_git_context_text(
            repo_root, str(status_rel), staged=staged, diff_range=diff_range
        )
    else:
        matrix_text = (root / layout["ac_matrix_file"]).read_text(encoding="utf-8")
        status_text = (root / layout["ac_status_file"]).read_text(encoding="utf-8")
    if matrix_text is None or status_text is None:
        errors.append("[GIT_CHECK_ERROR] acceptance matrix/status is missing from the Git target")
        known_acs: set[str] = set()
        sealed_acs: set[str] = set()
    else:
        known_acs = set(re.findall(r"\bAC-\d{2,4}\b", matrix_text))
        sealed_acs = _active_sealed_ac_ids(status_text)

    for contract in contracts:
        if not isinstance(contract, dict):
            continue
        cid = str(contract.get("contract_id", ""))
        authority = contract.get("authority")
        reconciliation = contract.get("reconciliation")
        lifecycle = contract.get("lifecycle")
        acceptance_ids = contract.get("acceptance_ids", [])
        if not isinstance(acceptance_ids, list):
            continue
        if lifecycle == "active" and (
            authority != "confirmed" or reconciliation != "aligned"
        ):
            for ac_id in acceptance_ids:
                if ac_id in sealed_acs:
                    errors.append(
                        f"[UNCONFIRMED_OR_DRIFTED_CONTRACT_SEAL] {cid} -> {ac_id} cannot be SEALED in the Git target"
                    )
        if lifecycle == "active" and authority == "confirmed" and reconciliation == "aligned":
            errors.extend(
                _validate_source_assertions(
                    contract, repo_entries, git_context=staged_context
                )
            )

    # Changed destructive one-shot migrations need an active (not already sealed) card in this delta.
    migration_rel = _blueprint_rel_path(root, repo_root, layout["migration_file"]) if is_embedded else None
    if migration_rel and (staged or diff_range):
        migration_text = _read_git_context_text(
            repo_root, migration_rel, staged=staged, diff_range=diff_range
        )
    else:
        migration_text = (root / layout["migration_file"]).read_text(encoding="utf-8")
    migration_cards = parse_migration_card_approvals(migration_text or "")
    migration_blobs = _migration_card_blobs(migration_text or "")
    for op, rel in code_paths:
        is_one_shot_migration = any(
            segment in rel for segment in (
                "migrations/", "alembic/", "prisma/migrations/", "versions/"
            )
        )
        if not is_one_shot_migration:
            continue
        migration_content = _read_git_context_text(
            repo_root, rel, staged=staged, diff_range=diff_range
        ) if (staged or diff_range) else None
        if migration_content is None:
            source_file = _safe_repo_file(repo_root, rel)
            migration_content = source_file.read_text(encoding="utf-8") if source_file and source_file.is_file() else ""
        if not _destructive_ddl(migration_content):
            continue
        active_covering = [
            cid for cid, card in migration_cards.items()
            if not card.is_retired and card.approver
            and any(_scope_matches_path(rel, scope) for scope in card.approved_scopes)
        ]
        complete_active = any(
            all(
                _has_nonempty_card_field(migration_blobs.get(cid, ""), field)
                for field in ("data_preservation", "idempotency", "rollback_plan")
            )
            for cid in active_covering
        )
        if not complete_active:
            errors.append(
                f"[MIGRATION_DATA_PRESERVATION_MISSING] {repo_id}/{rel}: changed destructive migration needs an active scoped card with approval and preservation/idempotency/rollback evidence"
            )

    return errors


def run_manifest_gates(root: Path, manifest: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    entries = _managed_repo_entries(root, manifest)
    if not entries:
        return ["[GATES_UNCONFIGURED] no managed_repos are configured"]
    timeout = manifest.get("gate_timeout_seconds", 600)
    try:
        timeout_value = max(1, int(timeout))
    except (TypeError, ValueError):
        return ["[CONTRACT_MAP_INVALID] gate_timeout_seconds must be a positive integer"]
    shell_meta = re.compile(r"(?:&&|\|\||[;|<>`]|\$\(|\n|\r)")
    for repo_id, repo_root, cfg in entries:
        gates = cfg.get("gates") if isinstance(cfg, dict) else None
        if not isinstance(gates, list) or not gates:
            errors.append(f"[GATES_UNCONFIGURED] {repo_id}: managed_repos[].gates must contain argv arrays")
            continue
        for index, argv in enumerate(gates, start=1):
            if not isinstance(argv, list) or not argv or not all(isinstance(x, str) and x.strip() for x in argv):
                errors.append(f"[INVALID_GATE_COMMAND] {repo_id} gate #{index}: expected a non-empty argv array")
                continue
            if any(shell_meta.search(arg) for arg in argv):
                errors.append(f"[INVALID_GATE_COMMAND] {repo_id} gate #{index}: shell metacharacters are not allowed")
                continue
            executable = argv[0]
            resolved_executable = executable if os.path.isabs(executable) else str(repo_root / executable) if "/" in executable else None
            if not (Path(resolved_executable).is_file() if resolved_executable else shutil.which(executable)):
                errors.append(f"[GATE_EXECUTION_ERROR] {repo_id} gate #{index}: executable not found: {executable}")
                continue
            command = list(argv)
            if resolved_executable:
                command[0] = resolved_executable
            try:
                result = subprocess.run(
                    command, cwd=str(repo_root), text=True, capture_output=True,
                    check=False, shell=False, timeout=timeout_value,
                )
            except subprocess.TimeoutExpired:
                errors.append(f"[GATE_EXECUTION_ERROR] {repo_id} gate #{index}: timed out after {timeout_value}s")
                continue
            except OSError as exc:
                errors.append(f"[GATE_EXECUTION_ERROR] {repo_id} gate #{index}: {exc}")
                continue
            if result.returncode != 0:
                detail = (result.stderr or result.stdout).strip()[-2000:]
                errors.append(f"[REPO_GATE_FAILED] {repo_id} gate #{index} exited {result.returncode}: {detail}")
    return errors

def validate_blueprint(
    root: Path, check_managed_pointers: bool = True,
    *, git_context: tuple[Path, bool, str | None, Path | None] | None = None,
) -> tuple[list[str], dict[str, int]]:
    errors: list[str] = []
    manifest = load_manifest(root)
    min_ver = manifest.get("checker_min_version")
    if min_ver is not None:
        required_ver = parse_semver(str(min_ver))
        current_ver = parse_semver(CHECKER_VERSION)
        if required_ver is None or current_ver is None or current_ver < required_ver:
            errors.append(
                f"[CHECKER_VERSION_MISMATCH] Blueprint requires checker_min_version '{min_ver}', running '{CHECKER_VERSION}'"
            )

    layout = detect_preset(root, manifest)
    topology = manifest.get("topology", "standalone")

    guardrails = manifest.get("guardrails", {})
    line_limits = {
        "overview": 150,
        "snapshot_board": 100,
        "default_max": 400,
        "thin_pointer_max": 30,
        "memory_max_bytes": 8192,
    }
    if isinstance(guardrails.get("line_limits"), dict):
        line_limits.update(guardrails["line_limits"])

    forbidden_terms: list[str] = list(guardrails.get("forbidden_terms", []))
    exempt_files: set[str] = set(guardrails.get("exempt_files", [layout["glossary_file"]]))
    exempt_files.add(layout["glossary_file"])

    patch_patterns: list[str] = list(
        guardrails.get("patch_residue_patterns", DEFAULT_PATCH_RESIDUE_PATTERNS)
    )
    code_patterns: list[str] = list(
        guardrails.get("code_leak_patterns", DEFAULT_CODE_LEAK_PATTERNS)
    )
    ac_prefix: str = str(guardrails.get("acceptance_id_prefix", "AC-"))

    required_files = [
        layout["overview_file"],
        layout["glossary_file"],
        layout["ac_matrix_file"],
        layout["snapshot_board_file"],
        layout["ac_status_file"],
        layout["migration_file"],
        layout["archive_readme"],
    ]
    if topology == "standalone":
        required_files.insert(0, "AGENTS.md")

    missing_files = [rel for rel in required_files if not (root / rel).is_file()]
    if missing_files:
        for rel in missing_files:
            errors.append(f"[MISSING_FILE] {rel}")
        return errors, {"files_checked": 0, "ac_count": 0}

    active_md_files: list[Path] = []
    if (root / "AGENTS.md").is_file():
        active_md_files.append(root / "AGENTS.md")
    for layer_dir in layout["layers"]:
        layer_path = root / layer_dir
        if layer_path.is_dir():
            active_md_files.extend(sorted(layer_path.rglob("*.md")))

    layer1_prefix = f"{layout['layers'][0]}/"

    for path in active_md_files:
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        line_count = len(lines)

        if rel == layout["overview_file"] and line_count > int(line_limits["overview"]):
            errors.append(
                f"[LINE_LIMIT] {rel}: {line_count} lines (max {line_limits['overview']})"
            )
        elif rel == layout["snapshot_board_file"] and line_count > int(
            line_limits["snapshot_board"]
        ):
            errors.append(
                f"[LINE_LIMIT] {rel}: {line_count} lines (max {line_limits['snapshot_board']})"
            )
        elif line_count > int(line_limits["default_max"]):
            errors.append(
                f"[LINE_LIMIT] {rel}: {line_count} lines (max {line_limits['default_max']}; split chapter by subdomain)"
            )

        if rel not in exempt_files and forbidden_terms:
            for idx, line in enumerate(lines, start=1):
                for term in forbidden_terms:
                    if term and term in line:
                        errors.append(f"[FORBIDDEN_TERM] {rel}:{idx} contains '{term}'")

        if rel.startswith(layer1_prefix) and rel not in exempt_files:
            for idx, line in enumerate(lines, start=1):
                for pat in patch_patterns:
                    if re.search(pat, line, flags=re.IGNORECASE):
                        errors.append(
                            f"[PATCH_RESIDUE] {rel}:{idx} matched '{pat}' -> {line.strip()}"
                        )
                for pat in code_patterns:
                    if re.search(pat, line):
                        errors.append(
                            f"[CODE_LEAK] {rel}:{idx} matched '{pat}' -> {line.strip()}"
                        )

    matrix_text = (root / layout["ac_matrix_file"]).read_text(encoding="utf-8")
    status_text = (root / layout["ac_status_file"]).read_text(encoding="utf-8")
    ac_errors, matrix_ids = _validate_ac_tables(
        matrix_text,
        status_text,
        ac_prefix,
        layout["ac_matrix_file"],
        layout["ac_status_file"],
    )
    errors.extend(ac_errors)

    if check_managed_pointers:
        pointer_cap = int(line_limits["thin_pointer_max"])
        memory_cap = int(line_limits.get("memory_max_bytes", 8192))
        for repo in manifest.get("managed_repos", []):
            if not isinstance(repo, dict) or not repo.get("path"):
                continue
            repo_root = (root / str(repo["path"])).resolve()
            if not repo_root.is_dir():
                continue
            repo_label = repo.get("id", repo["path"])
            for ptr_rel in repo.get("thin_pointers", []):
                ptr_path = repo_root / str(ptr_rel)
                if not ptr_path.is_file():
                    errors.append(
                        f"[MISSING_THIN_POINTER] {repo_label}:{ptr_rel}"
                    )
                else:
                    pointer_text = ptr_path.read_text(encoding="utf-8")
                    try:
                        pointer_text = strip_docware_managed_block(pointer_text)
                    except ValueError as exc:
                        errors.append(
                            f"[DOCWARE_MANAGED_BLOCK_MARKERS] {repo_label}:{ptr_rel}: {exc}"
                        )
                    ptr_lines = len(pointer_text.splitlines())
                    if ptr_lines > pointer_cap:
                        errors.append(
                            f"[THIN_POINTER_LIMIT] {repo_label}:{ptr_rel} has {ptr_lines} pointer lines outside the Docware managed block (max {pointer_cap})"
                        )
            mem_path = repo_root / "MEMORY.md"
            if mem_path.is_file():
                mem_size = len(mem_path.read_bytes())
                if mem_size > memory_cap:
                    errors.append(
                        f"[MEMORY_SIZE_LIMIT] {repo_label}:MEMORY.md is {mem_size} bytes (max {memory_cap}; rotate older log items via manage_memory.py)"
                    )
            specs_dir = repo_root / "docs" / "specs"
            if specs_dir.is_dir():
                specs_index = specs_dir / "INDEX.md"
                spec_mds = [p.name for p in sorted(specs_dir.glob("*.md")) if p.name != "INDEX.md"]
                if spec_mds and not specs_index.is_file():
                    errors.append(
                        f"[MISSING_SPECS_INDEX] {repo_label}:docs/specs/INDEX.md is required when docs/specs/*.md files exist"
                    )
                elif specs_index.is_file() and spec_mds:
                    idx_text = specs_index.read_text(encoding="utf-8", errors="replace")
                    for spec_name in spec_mds:
                        if spec_name not in idx_text:
                            errors.append(
                                f"[UNINDEXED_SPEC_FILE] {repo_label}:docs/specs/{spec_name} is not registered in docs/specs/INDEX.md"
                            )

    errors.extend(validate_contract_integrity(
        root, manifest, layout, git_context=git_context
    ))

    return errors, {"files_checked": len(active_md_files), "ac_count": len(matrix_ids)}


def classify_outcome(errors: list[str]) -> tuple[str, int]:
    """Return `(status_label, exit_code)`: PASS->0, VIOLATION->1, CHECK_ERROR->2."""
    if not errors:
        return "PASS", 0
    if any(err.startswith(CHECK_ERROR_PREFIXES) for err in errors):
        return "CHECK_ERROR", 2
    return "VIOLATION", 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate a 4-Layer Living Blueprint and enforce fail-closed L2/L3 Git & CI gates."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Path to blueprint root (defaults to parent of scripts/ or current directory).",
    )
    parser.add_argument(
        "--skip-managed-pointers",
        action="store_true",
        help="Skip line-count checks on thin pointers inside managed_repos.",
    )
    parser.add_argument(
        "--check-staged",
        type=Path,
        default=None,
        help="Inspect Git staged changes (ACMRD) in the given repository for rogue specs and scoped One-Way Doors.",
    )
    parser.add_argument(
        "--check-diff",
        type=Path,
        default=None,
        help="Inspect a Git commit diff range (ACMRD) in the given repository (for CI pipelines).",
    )
    parser.add_argument(
        "--diff-range",
        default="HEAD~1..HEAD",
        help="Git revision range used with --check-diff (default: HEAD~1..HEAD).",
    )
    parser.add_argument(
        "--check-all-tracked",
        type=Path,
        default=None,
        help="Scan Git-tracked files in the given repository (initial push fallback; honors sealed MIG approvals and baseline scopes).",
    )
    parser.add_argument(
        "--skip-tracked-one-way-doors",
        action="store_true",
        help="When paired with --check-all-tracked (e.g. zero-delta branch/tag push in CI), check rogue shadow specs without re-evaluating stationary One-Way Door files.",
    )
    parser.add_argument(
        "--run-gates",
        action="store_true",
        help="Execute every managed_repos[].gates argv array with shell=False and a timeout.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"check_blueprint_health.py {CHECKER_VERSION}",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON validation report.",
    )
    args = parser.parse_args(argv)

    if args.root is not None:
        root = args.root.resolve()
    else:
        script_parent = Path(__file__).resolve().parent.parent
        if (
            (script_parent / "blueprint.manifest.json").is_file()
            or (script_parent / "01-活态产品终态书").is_dir()
            or (script_parent / "01-end-state-spec").is_dir()
        ):
            root = script_parent
        else:
            root = Path.cwd().resolve()

    validation_root = root
    snapshot_owner = None
    snapshot_repo_arg = args.check_staged if args.check_staged is not None else args.check_diff
    git_context = None
    if snapshot_repo_arg is not None:
        repo_for_snapshot = snapshot_repo_arg.resolve()
        try:
            blueprint_rel = root.resolve().relative_to(repo_for_snapshot)
        except ValueError:
            blueprint_rel = None
        standalone_managed_repo = False
        if blueprint_rel is None:
            snapshot_manifest = load_manifest(root)
            for _repo_id, managed_root, _cfg in _managed_repo_entries(root, snapshot_manifest):
                if managed_root.resolve() == repo_for_snapshot:
                    standalone_managed_repo = True
                    break
        if blueprint_rel is not None or standalone_managed_repo:
            try:
                snapshot_owner, snapshot_repo = _materialize_git_snapshot(
                    repo_for_snapshot,
                    staged=args.check_staged is not None,
                    diff_range=args.diff_range if args.check_diff is not None else None,
                )
                if blueprint_rel is not None:
                    validation_root = snapshot_repo / blueprint_rel
                else:
                    git_context = (
                        repo_for_snapshot,
                        args.check_staged is not None,
                        args.diff_range if args.check_diff is not None else None,
                        snapshot_repo,
                    )
            except (OSError, RuntimeError) as exc:
                errors = [f"[GIT_CHECK_ERROR] cannot validate the Git target snapshot: {exc}"]
                stats = {"files_checked": 0, "ac_count": 0}
            else:
                errors, stats = validate_blueprint(
                    validation_root,
                    check_managed_pointers=not args.skip_managed_pointers,
                    git_context=git_context,
                )
        else:
            errors, stats = validate_blueprint(
                root,
                check_managed_pointers=not args.skip_managed_pointers,
                git_context=(
                    repo_for_snapshot,
                    args.check_staged is not None,
                    args.diff_range if args.check_diff is not None else None,
                    None,
                ),
            )
    else:
        errors, stats = validate_blueprint(
            root, check_managed_pointers=not args.skip_managed_pointers
        )

    if snapshot_owner is not None:
        snapshot_owner.cleanup()

    if args.check_staged is not None:
        errors.extend(
            validate_git_physical_gates(root, args.check_staged, staged=True)
        )
    if args.check_diff is not None:
        errors.extend(
            validate_git_physical_gates(
                root, args.check_diff, staged=False, diff_range=args.diff_range
            )
        )
    if args.check_all_tracked is not None:
        errors.extend(
            validate_git_physical_gates(
                root,
                args.check_all_tracked,
                staged=False,
                all_tracked=True,
                skip_tracked_one_way_doors=args.skip_tracked_one_way_doors,
            )
        )

    if args.run_gates:
        errors.extend(run_manifest_gates(root, load_manifest(root)))

    status_label, exit_code = classify_outcome(errors)

    if args.json:
        print(
            json.dumps(
                {
                    "ok": exit_code == 0,
                    "status": status_label,
                    "checker_version": CHECKER_VERSION,
                    "blueprint_root": str(root),
                    "files_checked": stats["files_checked"],
                    "ac_count": stats["ac_count"],
                    "errors": errors,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return exit_code

    if errors:
        print(
            f"Blueprint health check {status_label} [v{CHECKER_VERSION}] ({len(errors)} issue(s)):"
        )
        for err in errors:
            print(f"  - {err}")
        return exit_code

    print(
        f"Blueprint health check PASSED [v{CHECKER_VERSION}]: verified {stats['files_checked']} living file(s) and {stats['ac_count']} acceptance criteria (0 violations)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
