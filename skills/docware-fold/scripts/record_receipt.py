#!/usr/bin/env python3
"""Generate and stage a v1.5.0 reconciliation receipt from the current Git index.

This helper automates path collection and append-only persistence only. The caller
must explicitly choose the business disposition, rationale, and verification evidence.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

DISPOSITIONS = {
    "docs_updated",
    "code_updated",
    "ruling_pending",
    "no_doc_impact",
    "docs_only",
}
SOURCE_SUFFIXES = {
    ".py", ".pyi", ".ts", ".tsx", ".js", ".jsx", ".vue", ".go", ".rs",
    ".java", ".kt", ".swift", ".cs", ".cpp", ".c", ".h", ".hpp", ".sql",
    ".sh", ".bash", ".yaml", ".yml", ".json", ".toml", ".ini", ".properties",
}
AGENT_METADATA_PREFIXES = (
    ".agents/", ".claude/", ".cursor/", ".windsurf/", ".cline/",
    ".clinerules/", ".roo/", ".kilocode/", ".continue/", ".goose/",
    ".kiro/", ".openhands/", ".trae/", ".codebuddy/", ".workbuddy-ai/",
    ".qoder/", ".lingma/", ".qwen/", ".iflow/", ".codeartsdoer/",
    ".dsh/", ".comate/", ".github/skills/", "docs/memory/", "docs/specs/",
)
AGENT_METADATA_FILES = {
    "AGENTS.md", "CLAUDE.md", "GEMINI.md", "MEMORY.md",
    ".github/copilot-instructions.md",
    ".github/workflows/docware-blueprint-gate.yml",
}


def run_git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", "-c", "core.quotepath=false", "-C", str(repo), *args],
        text=True,
        capture_output=True,
        check=False,
    )
    if check and result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}"
        raise RuntimeError(f"git {' '.join(args)} failed in {repo}: {detail}")
    return result


def git_root(path: Path) -> Path:
    result = run_git(path, "rev-parse", "--show-toplevel")
    return Path(result.stdout.strip()).resolve()


def is_agent_metadata(path: str) -> bool:
    normalized = path.replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return (
        normalized in AGENT_METADATA_FILES
        or any(normalized.startswith(prefix) for prefix in AGENT_METADATA_PREFIXES)
    )


def glob_matches(path: str, patterns: list[str]) -> bool:
    normalized = path.replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    for raw in patterns:
        pattern = str(raw).replace("\\", "/")
        while pattern.startswith("./"):
            pattern = pattern[2:]
        if not pattern:
            continue
        if fnmatch.fnmatchcase(normalized, pattern):
            return True
        if pattern.startswith("**/") and fnmatch.fnmatchcase(normalized, pattern[3:]):
            return True
        if pattern.endswith("/") and normalized.startswith(pattern):
            return True
    return False


def parse_staged_paths(
    repo: Path,
    *,
    compare_trees: tuple[str, str] | None = None,
) -> list[tuple[str, str]]:
    command = ["diff"]
    if compare_trees is None:
        command.append("--cached")
    else:
        command.extend(compare_trees)
    command.extend(["--name-status", "--diff-filter=ACMRD", "-z"])
    result = run_git(repo, *command)
    fields = result.stdout.split("\0")
    operations: list[tuple[str, str]] = []
    index = 0
    while index < len(fields) and fields[index]:
        status = fields[index]
        index += 1
        if status.startswith(("R", "C")):
            if index + 1 >= len(fields):
                raise RuntimeError(f"cannot parse staged Git rename/copy status: {status!r}")
            old_path, new_path = fields[index], fields[index + 1]
            index += 2
            if status.startswith("R"):
                operations.extend([("D", old_path), ("A", new_path)])
            else:
                operations.append(("C", new_path))
        else:
            if index >= len(fields):
                raise RuntimeError(f"cannot parse staged Git status: {status!r}")
            operations.append((status[0], fields[index]))
            index += 1
    return operations


def merge_resolution_context(repo: Path) -> tuple[str, str] | None:
    unmerged = run_git(repo, "diff", "--name-only", "--diff-filter=U", "-z")
    unresolved_paths = [path for path in unmerged.stdout.split("\0") if path]
    if unresolved_paths:
        raise RuntimeError(
            "[MERGE_CONFLICTS_UNRESOLVED] resolve all unmerged index paths before generating a receipt: "
            + ", ".join(unresolved_paths)
        )
    merge_head = run_git(repo, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False)
    if merge_head.returncode == 1:
        return None
    if merge_head.returncode != 0:
        detail = merge_head.stderr.strip() or f"exit {merge_head.returncode}"
        raise RuntimeError(f"[GIT_CHECK_ERROR] cannot inspect MERGE_HEAD: {detail}")
    targets = [line.strip() for line in merge_head.stdout.splitlines() if line.strip()]
    if len(targets) != 1:
        raise RuntimeError("[GIT_CHECK_ERROR] record_receipt supports a single MERGE_HEAD; flatten octopus merges")
    version_result = run_git(repo, "--version")
    fields = version_result.stdout.strip().split()
    try:
        version = tuple(int("".join(c for c in part if c.isdigit())) for part in fields[2].split(".")[:3])
    except (IndexError, ValueError):
        raise RuntimeError("[GIT_CHECK_ERROR] cannot determine Git version for merge receipt generation")
    while len(version) < 3:
        version += (0,)
    if version < (2, 38, 0):
        detected = ".".join(str(part) for part in version)
        raise RuntimeError(
            "[GIT_CHECK_ERROR] Docware merge receipt generation requires Git 2.38+ "
            f"(detected {detected}); upgrade Git before resolving merge receipts"
        )
    head = run_git(repo, "rev-parse", "--verify", "HEAD").stdout.strip()
    merge_tree = run_git(repo, "merge-tree", "--write-tree", head, targets[0], check=False)
    tree_lines = merge_tree.stdout.splitlines()
    expected_tree = tree_lines[0].strip() if tree_lines else ""
    if merge_tree.returncode not in {0, 1} or len(expected_tree) not in {40, 64}:
        detail = merge_tree.stderr.strip() or "merge-tree did not return an automatic merge tree"
        raise RuntimeError(f"[GIT_CHECK_ERROR] cannot compute automatic merge tree: {detail}")
    staged_tree = run_git(repo, "write-tree").stdout.strip()
    if len(staged_tree) not in {40, 64}:
        raise RuntimeError("[GIT_CHECK_ERROR] git write-tree returned an invalid index tree")
    return expected_tree, staged_tree


def read_json(path: Path, label: str) -> dict[str, Any]:
    if not path.is_file():
        raise RuntimeError(f"{label} not found: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"{label} is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise RuntimeError(f"{label} must be a JSON object")
    return payload


def resolve_layout(blueprint_root: Path, manifest: dict[str, Any]) -> tuple[Path, Path, list[Path]]:
    custom_paths = manifest.get("paths") if isinstance(manifest.get("paths"), dict) else {}
    language = manifest.get("language")
    if language == "zh" or (blueprint_root / "01-活态产品终态书").is_dir():
        default_map = "03-确定性契约与验收标尺/contract-map.json"
        default_receipt = "04-实时构建状态快照/reconciliation.json"
        normative_layers = [
            "01-活态产品终态书", "02-认知演进与避坑账本",
            "03-确定性契约与验收标尺",
        ]
    else:
        default_map = "03-contract-baseline/contract-map.json"
        default_receipt = "04-build-snapshot/reconciliation.json"
        normative_layers = [
            "01-end-state-spec", "02-decision-ledger", "03-contract-baseline",
        ]
    contract_map = blueprint_root / str(custom_paths.get("contract_map_file") or default_map)
    receipt = blueprint_root / str(custom_paths.get("reconciliation_file") or default_receipt)
    return contract_map, receipt, [blueprint_root / item for item in normative_layers]


def managed_repo_id(
    blueprint_root: Path,
    code_repo: Path,
    manifest: dict[str, Any],
    *,
    embedded: bool,
) -> str:
    for index, entry in enumerate(manifest.get("managed_repos", [])):
        if not isinstance(entry, dict) or not entry.get("path"):
            continue
        configured = (blueprint_root / str(entry["path"])).resolve()
        if configured == code_repo:
            return str(entry.get("id") or configured.name or f"repo-{index + 1}")
    if embedded:
        return "main"
    raise RuntimeError(
        f"managed_repos must contain the standalone code repository path: {code_repo}"
    )


def staged_contract_map(
    blueprint_root: Path,
    code_repo: Path,
    contract_map_path: Path,
    *,
    embedded: bool,
) -> dict[str, Any]:
    if embedded:
        try:
            relative = contract_map_path.resolve().relative_to(code_repo).as_posix()
        except ValueError:
            relative = ""
        if relative:
            staged = run_git(code_repo, "show", f":{relative}", check=False)
            if staged.returncode == 0:
                try:
                    payload = json.loads(staged.stdout)
                except json.JSONDecodeError:
                    payload = None
                if isinstance(payload, dict):
                    return payload
    return read_json(contract_map_path, "contract-map.json")


def warn_unmapped_new_source(
    operations: list[tuple[str, str]],
    contract_map: dict[str, Any],
    *,
    repo_id: str,
) -> list[str]:
    contracts = contract_map.get("contracts", [])
    excludes = contract_map.get("exclude_globs", [])
    if not isinstance(contracts, list) or not isinstance(excludes, list):
        raise RuntimeError("contract-map.json contracts and exclude_globs must be arrays")
    mapped: list[str] = []
    for contract in contracts:
        if not isinstance(contract, dict):
            continue
        repositories = contract.get("repositories")
        if isinstance(contract.get("repository"), str):
            repositories = [contract["repository"]]
        if isinstance(repositories, list) and repositories and repo_id not in repositories:
            continue
        globs = contract.get("code_globs", [])
        if isinstance(globs, list):
            mapped.extend(str(pattern) for pattern in globs)
    warnings = []
    for operation, path in operations:
        if operation != "A" or Path(path).suffix.lower() not in SOURCE_SUFFIXES:
            continue
        if not glob_matches(path, mapped) and not glob_matches(path, [str(item) for item in excludes]):
            warnings.append(path)
    return warnings


def execute_verification(command: str, cwd: Path, timeout: int) -> dict[str, Any]:
    # Parse a shell-like command string into argv; subprocess reconstructs the
    # platform-native process command line while keeping shell=False.
    argv = shlex.split(command, posix=True)
    if not argv:
        raise RuntimeError("--verify-cmd cannot be empty")
    result = subprocess.run(
        argv, cwd=str(cwd), text=True, capture_output=True,
        shell=False, check=False, timeout=timeout,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()[-2000:]
        raise RuntimeError(
            f"verification command failed with exit {result.returncode}: {command}\n{detail}"
        )
    return {"command": command, "exit_code": 0}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate and stage an explicit Docware reconciliation receipt from Git staged changes."
    )
    parser.add_argument("--root", type=Path, required=True, help="Living Blueprint root.")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Managed code repository; defaults to cwd.")
    parser.add_argument("--disposition", choices=sorted(DISPOSITIONS), required=True)
    parser.add_argument("--reason", required=True, help="Explicit rationale; no business decision is inferred.")
    parser.add_argument("--verify", action="append", default=[], help="Exact verification command or evidence reference. Repeatable.")
    parser.add_argument("--verify-cmd", action="append", default=[], help="Run an argv-safe verification command now; repeatable.")
    parser.add_argument("--docs-updated", action="append", default=[], help="Blueprint document anchor. Repeat for each changed anchor.")
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--dry-run", action="store_true", help="Print the generated receipt without writing or staging it.")
    args = parser.parse_args(argv)

    try:
        blueprint_root = args.root.resolve()
        code_repo = git_root(args.repo.resolve())
        blueprint_repo = git_root(blueprint_root)
        embedded = blueprint_root == code_repo or blueprint_root.is_relative_to(code_repo)
        manifest = read_json(blueprint_root / "blueprint.manifest.json", "blueprint.manifest.json")
        contract_map_path, receipt_path, normative_layers = resolve_layout(blueprint_root, manifest)
        repo_id = managed_repo_id(blueprint_root, code_repo, manifest, embedded=embedded)
        merge_context = merge_resolution_context(code_repo)
        operations = parse_staged_paths(code_repo, compare_trees=merge_context)
        if not operations:
            if merge_context is not None:
                print(
                    "No merge-resolution business delta remains after excluding reconciliation.json and Agent metadata; "
                    "combine the branch receipt entries without creating a duplicate business receipt."
                )
                return 0
            raise RuntimeError("Git index contains no staged changes (ACMRD). Stage implementation/docs first.")

        try:
            receipt_relative = receipt_path.resolve().relative_to(code_repo).as_posix() if embedded else ""
        except ValueError:
            receipt_relative = ""
        filtered = [
            (operation, path)
            for operation, path in operations
            if path != receipt_relative and not is_agent_metadata(path)
        ]
        changed_paths = list(dict.fromkeys(path for _operation, path in filtered))
        if not changed_paths and merge_context is not None:
            print(
                "No merge-resolution business delta remains after excluding reconciliation.json and Agent metadata; "
                "combine the branch receipt entries without creating a duplicate business receipt."
            )
            return 0
        if not changed_paths:
            raise RuntimeError("No receipt-worthy paths remain after excluding reconciliation.json and Agent metadata bridges.")

        contract_map = staged_contract_map(
            blueprint_root, code_repo, contract_map_path, embedded=embedded
        )
        unmapped = warn_unmapped_new_source(filtered, contract_map, repo_id=repo_id)
        if unmapped:
            raise RuntimeError(
                "[UNMAPPED_NEW_CODE_FILE] New source files do not match contract-map code_globs/exclude_globs: "
                + ", ".join(unmapped)
                + ". Hand off to docware-plan/docware-fold to update the contract map before implementation closeout."
            )

        if not args.reason.strip():
            raise RuntimeError("--reason must be non-empty")
        if not args.verify and not args.verify_cmd:
            raise RuntimeError("provide at least one --verify or --verify-cmd")
        if args.timeout < 1:
            raise RuntimeError("--timeout must be a positive integer")
        if args.disposition == "docs_updated" and not args.docs_updated:
            raise RuntimeError("--disposition docs_updated requires at least one --docs-updated anchor")

        verify_evidence: list[Any] = list(args.verify)
        for command in args.verify_cmd:
            verify_evidence.append(execute_verification(command, code_repo, args.timeout))

        if any(not item.strip() for item in args.verify):
            raise RuntimeError("--verify evidence references must be non-empty")
        if args.docs_updated:
            missing = []
            for item in args.docs_updated:
                anchor_path = (blueprint_root / item.split("#", 1)[0]).resolve()
                if not anchor_path.is_relative_to(blueprint_root):
                    raise RuntimeError(f"--docs-updated anchor escapes the Blueprint root: {item}")
                if not anchor_path.is_file():
                    missing.append(item)
            if missing:
                raise RuntimeError(f"--docs-updated anchors do not exist: {missing}")

        receipts_payload: dict[str, Any]
        if receipt_path.is_file():
            receipts_payload = read_json(receipt_path, "reconciliation.json")
        else:
            receipts_payload = {"schema_version": "1.0", "receipts": []}
        receipts = receipts_payload.get("receipts")
        if receipts is None:
            if "repository" in receipts_payload:
                receipts = [receipts_payload]
            else:
                receipts = []
        if not isinstance(receipts, list):
            raise RuntimeError("reconciliation.json receipts must be an array; existing history was not modified")

        current_head = run_git(code_repo, "rev-parse", "--verify", "HEAD").stdout.strip()
        receipt: dict[str, Any] = {
            "repository": repo_id,
            "changed_paths": changed_paths,
            "disposition": args.disposition,
            "reason": args.reason.strip(),
            "verification": verify_evidence,
            "docs_updated": args.docs_updated,
        }
        # Every receipt is bound to the code HEAD immediately before this staged
        # delta. This prevents an older matching path set from authorizing a later
        # edit to the same file (embedded and standalone repositories alike).
        receipt["base_commit"] = current_head

        # Any Markdown change under the normative Blueprint layers must be declared.
        changed_normative_docs = []
        for operation, path in filtered:
            candidate = code_repo / path
            if candidate.suffix.lower() != ".md":
                continue
            absolute = candidate.resolve()
            if any(absolute.is_relative_to(layer.resolve()) for layer in normative_layers):
                changed_normative_docs.append(path)
        if changed_normative_docs and not args.docs_updated:
            raise RuntimeError(
                "normative Blueprint Markdown changed; supply one or more explicit --docs-updated anchors: "
                + ", ".join(changed_normative_docs)
            )

        receipts = list(receipts)
        receipts.append(receipt)
        next_payload = dict(receipts_payload)
        next_payload.pop("repository", None)
        next_payload.pop("changed_paths", None)
        next_payload.pop("disposition", None)
        next_payload.pop("reason", None)
        next_payload.pop("verification", None)
        next_payload.pop("docs_updated", None)
        next_payload.pop("base_commit", None)
        next_payload["schema_version"] = str(next_payload.get("schema_version") or "1.0")
        next_payload["receipts"] = receipts
        serialized = json.dumps(next_payload, ensure_ascii=False, indent=2) + "\n"
        # Round-trip JSON validation before touching the ledger.
        validated = json.loads(serialized)
        if not isinstance(validated, dict) or not isinstance(validated.get("receipts"), list):
            raise RuntimeError("generated reconciliation JSON failed structural validation")
        required_receipt_keys = {
            "repository", "changed_paths", "disposition", "reason", "verification", "docs_updated",
        }
        if not required_receipt_keys.issubset(receipt):
            raise RuntimeError("generated receipt is missing required fields")
        if (
            not receipt["repository"]
            or not receipt["changed_paths"]
            or len(receipt["changed_paths"]) != len(set(receipt["changed_paths"]))
            or receipt["disposition"] not in DISPOSITIONS
            or not receipt["reason"].strip()
            or not receipt["verification"]
            or not isinstance(receipt["docs_updated"], list)
        ):
            raise RuntimeError("generated receipt failed field-level validation")
        for evidence in receipt["verification"]:
            if isinstance(evidence, str):
                if not evidence.strip():
                    raise RuntimeError("verification evidence strings must be non-empty")
            elif isinstance(evidence, dict):
                if (
                    not isinstance(evidence.get("command"), str)
                    or not evidence["command"].strip()
                    or type(evidence.get("exit_code")) is not int
                    or evidence["exit_code"] != 0
                ):
                    raise RuntimeError("verification objects require a command and integer exit_code: 0")
            else:
                raise RuntimeError("verification entries must be evidence strings or command/exit_code objects")
        if "base_commit" in receipt and not re.fullmatch(r"[0-9a-f]{40,64}", receipt["base_commit"]):
            raise RuntimeError("generated base_commit must be a full Git SHA")

        print(json.dumps(receipt, ensure_ascii=False, indent=2))
        if args.dry_run:
            return 0

        import tempfile

        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary_name = tempfile.mkstemp(
            prefix=receipt_path.name + ".",
            suffix=".tmp",
            dir=str(receipt_path.parent),
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as temporary:
                temporary.write(serialized)
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_name, receipt_path)
        except Exception:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
            raise
        stage_target = blueprint_repo if not embedded else code_repo
        stage_relative = receipt_path.resolve().relative_to(stage_target).as_posix()
        run_git(stage_target, "add", "--", stage_relative)
        print(f"Updated and staged {receipt_path}")
        return 0
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
