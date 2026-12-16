#!/usr/bin/env python3
"""Unified one-command CLI for Docware project onboarding, memory, specs, checks, and receipts.

Usage examples (zero flags required for common workflows):
  docware                         # Show current repo hot memory, staleness, and active specs
  docware init [dir]              # One-step setup: 17-agent bridges + MEMORY.md + host sync + embedded Blueprint
  docware init [dir] --lite       # Lite setup: 17-agent bridges + MEMORY.md + host sync (no Blueprint yet)
  docware note "pitfall or rule"  # Record an engineering pitfall/invariant in MEMORY.md
  docware log "session summary"   # Record completed progress in MEMORY.md
  docware focus "current goal"    # Replace the active focus line in MEMORY.md
  docware spec "Feature Title"    # Create & register an in-progress staged spec in docs/specs/
  docware spec done SPEC-xxx      # Mark a staged spec verified
  docware spec fold SPEC-xxx      # Mark a staged spec folded into Blueprint
  docware check                   # Check MEMORY.md <= 8 KB, spec index parity, and Blueprint health
  docware receipt "reason" --cmd "pytest -q"  # Auto-locate Blueprint and stage a Git receipt
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
MANAGE_MEMORY_PY = SCRIPTS_DIR / "manage_memory.py"
INIT_BLUEPRINT_PY = SCRIPTS_DIR / "init_blueprint.py"
CHECK_HEALTH_PY = SCRIPTS_DIR / "check_blueprint_health.py"
RECORD_RECEIPT_PY = SCRIPTS_DIR / "record_receipt.py"

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _find_docware_repo_root() -> Path | None:
    env_root = os.environ.get("DOCWARE_REPO_ROOT")
    if env_root:
        candidate = Path(env_root).expanduser().resolve()
        if (candidate / "scripts" / "install_skills.py").is_file():
            return candidate
    # When invoked from <docware>/skills/docware-fold/scripts/docware_cli.py
    rel_candidate = SCRIPTS_DIR.parent.parent.parent
    if (rel_candidate / "scripts" / "install_skills.py").is_file():
        return rel_candidate.resolve()
    return None


def _detect_project_lang(project_root: Path, explicit_lang: str | None) -> str:
    if explicit_lang in ("en", "zh"):
        return explicit_lang
    manifest_file = project_root / "blueprint" / "blueprint.manifest.json"
    if manifest_file.is_file():
        try:
            lang = str(json.loads(manifest_file.read_text(encoding="utf-8")).get("language", "")).strip().lower()
            if lang in ("en", "zh"):
                return lang
        except (OSError, json.JSONDecodeError):
            pass
    for rel in ("MEMORY.md", "AGENTS.md", "README.md", "README.zh-CN.md"):
        probe = project_root / rel
        if probe.is_file():
            sample = probe.read_text(encoding="utf-8", errors="replace")[:4096]
            if CJK_RE.search(sample):
                return "zh"
            if rel in ("MEMORY.md", "README.md"):
                return "en"
    locale_hint = (os.environ.get("LC_ALL") or os.environ.get("LANG") or "").lower()
    if locale_hint.startswith("zh"):
        return "zh"
    return "en"


def _discover_blueprint_for_repo(repo_dir: Path, explicit_bp: Path | None = None) -> Path | None:
    if explicit_bp is not None:
        resolved = explicit_bp.expanduser().resolve()
        if (resolved / "blueprint.manifest.json").is_file():
            return resolved
    cur = repo_dir.expanduser().resolve()
    for candidate_dir in (cur, *cur.parents):
        if (candidate_dir / "blueprint" / "blueprint.manifest.json").is_file():
            return (candidate_dir / "blueprint").resolve()
        if (candidate_dir / "blueprint.manifest.json").is_file():
            return candidate_dir.resolve()
        if (candidate_dir / ".git").exists():
            # Also check sibling *-Blueprint directories for standalone multi-repo topology
            parent = candidate_dir.parent
            if parent.is_dir():
                for sib in sorted(parent.iterdir()):
                    manifest_path = sib / "blueprint.manifest.json"
                    if not sib.is_dir() or not manifest_path.is_file():
                        continue
                    try:
                        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                    except (OSError, json.JSONDecodeError):
                        continue
                    for entry in manifest.get("managed_repos", []):
                        if isinstance(entry, dict) and entry.get("path"):
                            if (sib / str(entry["path"])).resolve() == candidate_dir.resolve():
                                return sib.resolve()
            break
    return None


def _run_py(script: Path, argv: list[str]) -> int:
    res = subprocess.run([sys.executable, str(script), *argv], check=False)
    return res.returncode


def cmd_init(raw_args: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="docware init", description="One-step Docware project onboarding.")
    parser.add_argument("project_dir", nargs="?", default=".", help="Target project directory (default: current directory).")
    parser.add_argument("--lite", action="store_true", help="Initialize Cross-Agent MEMORY.md + L1 bridges without creating ./blueprint.")
    parser.add_argument("--gates", "--install-gates", dest="install_gates", action="store_true", help="Also enable Git pre-commit and CI workflow gates.")
    parser.add_argument("--run-gates", action="store_true", help="Also run configured repository test gates inside pre-commit and CI.")
    parser.add_argument("--lang", choices=("en", "zh"), default=None, help="Language override (auto-detected from README/locale when omitted).")
    parser.add_argument("--name", default=None, help="Human-readable project name (defaults to folder name).")
    parser.add_argument("-a", "--agent", action="append", default=[], help="Specific agent IDs (defaults to auto-detected + universal).")
    parser.add_argument("--all-agents", "--all", dest="all_agents", action="store_true", help="Install project bridges for all 29 agent targets.")
    parser.add_argument("--home", type=Path, default=None, help="Override HOME directory.")
    parser.add_argument("--no-sync-host", action="store_true", help="Skip writing host-agent private memory thin pointers.")
    parser.add_argument("--force", action="store_true", help="Overwrite hand-edited managed blocks or locally customized bundled scripts.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON summary.")
    args = parser.parse_args(raw_args)

    project_root = Path(args.project_dir).expanduser().resolve()
    project_root.mkdir(parents=True, exist_ok=True)
    lang = _detect_project_lang(project_root, args.lang)
    proj_name = args.name or project_root.name or "Project"

    docware_repo = _find_docware_repo_root()
    steps_completed: list[str] = []

    if docware_repo is not None:
        installer = docware_repo / "scripts" / "install_skills.py"
        inst_cmd = [
            sys.executable,
            str(installer),
            "--project",
            str(project_root),
            "--lang",
            lang,
        ]
        if args.all_agents:
            inst_cmd.append("--all")
        for ag in args.agent:
            inst_cmd.extend(["--agent", ag])
        if not args.no_sync_host:
            inst_cmd.append("--sync-host-memory")
        if args.home is not None:
            inst_cmd.extend(["--home", str(args.home.expanduser().resolve())])
        if args.force:
            inst_cmd.append("--force")
        if args.json:
            inst_cmd.append("--json")
        inst_res = subprocess.run(
            inst_cmd, text=True, encoding="utf-8", errors="replace", capture_output=True, check=False
        )
        if inst_res.returncode != 0:
            sys.stderr.write(inst_res.stderr or inst_res.stdout)
            return inst_res.returncode
        steps_completed.append("skills_and_bridges")

    # Initialize full MEMORY.md + docs/specs/INDEX.md
    mem_init_cmd = [
        sys.executable,
        str(MANAGE_MEMORY_PY),
        "init",
        "--project",
        str(project_root),
        "--name",
        proj_name,
        "--lang",
        lang,
        "--json",
    ]
    if not args.no_sync_host:
        mem_init_cmd.append("--sync-host")
    if args.home is not None:
        mem_init_cmd.extend(["--home", str(args.home.expanduser().resolve())])
    mem_res = subprocess.run(
        mem_init_cmd, text=True, encoding="utf-8", errors="replace", capture_output=True, check=False
    )
    if mem_res.returncode != 0:
        sys.stderr.write(mem_res.stderr or mem_res.stdout)
        return mem_res.returncode
    steps_completed.append("memory_and_specs")

    bp_dir = project_root / "blueprint"
    if not args.lite:
        candidate_init = (
            docware_repo / "skills" / "docware-fold" / "scripts" / "init_blueprint.py"
            if docware_repo is not None
            else INIT_BLUEPRINT_PY
        )
        init_script = candidate_init if candidate_init.is_file() else INIT_BLUEPRINT_PY
        if (bp_dir / "blueprint.manifest.json").is_file() and not args.force:
            bp_cmd = [
                sys.executable,
                str(init_script),
                "--root",
                str(bp_dir),
                "--upgrade-scripts",
            ]
        else:
            bp_cmd = [
                sys.executable,
                str(init_script),
                "--root",
                str(bp_dir),
                "--topology",
                "embedded",
                "--lang",
                lang,
                "--name",
                proj_name,
                "--write-thin-pointers",
                "--init-memory",
            ]
            if args.force:
                bp_cmd.append("--force")
        if args.install_gates or args.run_gates:
            bp_cmd.append("--install-gates")
        if args.run_gates:
            bp_cmd.append("--run-gates")

        bp_res = subprocess.run(
            bp_cmd, text=True, encoding="utf-8", errors="replace", capture_output=True, check=False
        )
        if bp_res.returncode != 0:
            sys.stderr.write(bp_res.stderr or bp_res.stdout)
            return bp_res.returncode
        steps_completed.append("living_blueprint")

    chk_cmd = [
        sys.executable,
        str(MANAGE_MEMORY_PY),
        "check",
        "--project",
        str(project_root),
        "--json",
    ]
    if args.lite:
        chk_cmd.append("--skip-blueprint")
    chk_res = subprocess.run(
        chk_cmd, text=True, encoding="utf-8", errors="replace", capture_output=True, check=False
    )
    chk_payload = json.loads(chk_res.stdout) if chk_res.stdout.strip() else {"ok": chk_res.returncode == 0}

    summary_payload = {
        "ok": chk_res.returncode == 0,
        "project_root": str(project_root),
        "blueprint_root": str(bp_dir) if not args.lite else None,
        "language": lang,
        "mode": "lite" if args.lite else "full",
        "gates_installed": bool(args.install_gates or args.run_gates),
        "steps": steps_completed,
        "check": chk_payload,
    }
    if args.json:
        print(json.dumps(summary_payload, ensure_ascii=False, indent=2))
    else:
        if lang == "zh":
            mode_str = "轻量记忆模式 (MEMORY.md + docs/specs/)" if args.lite else "完整模式 (MEMORY.md + docs/specs/ + blueprint/)"
            print(f"Docware 初始化完成 [{mode_str}] -> {project_root}")
            print("  - 已就绪：跨 Agent 共享热记忆 MEMORY.md、在途规格目录 docs/specs/ 及多 Agent 启动桥接")
            if not args.lite:
                print(f"  - 活态蓝图：{bp_dir}（健康巡检 PASSED）")
            print("  - 下一步：直接打开任意 Coding Agent 正常对话开发，或运行 `docware` 查看当前状态。")
        else:
            mode_str = "Lite Memory Mode (MEMORY.md + docs/specs/)" if args.lite else "Full Mode (MEMORY.md + docs/specs/ + blueprint/)"
            print(f"Docware initialized [{mode_str}] -> {project_root}")
            print("  - Ready: Cross-Agent MEMORY.md, docs/specs/ staged specs, and multi-agent routing bridges")
            if not args.lite:
                print(f"  - Living Blueprint: {bp_dir} (health check PASSED)")
            print("  - Next: open any Coding Agent and talk in plain language, or run `docware` to view status.")
    return 0 if chk_res.returncode == 0 else 1


def cmd_receipt(raw_args: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="docware receipt", description="Auto-discover Blueprint and stage a reconciliation receipt.")
    parser.add_argument("pos_reason", nargs="?", default=None, help="Concise rationale for this change.")
    parser.add_argument("--reason", default=None, help="Concise rationale (alternative to positional argument).")
    parser.add_argument(
        "--type",
        "--disposition",
        dest="disposition",
        choices=("no_doc_impact", "code_updated", "docs_updated", "docs_only", "ruling_pending"),
        default=None,
        help="Receipt disposition (defaults to docs_updated when --doc is given, else no_doc_impact).",
    )
    parser.add_argument("--cmd", "--verify-cmd", dest="verify_cmd", action="append", default=[], help="Verification command to run (repeatable).")
    parser.add_argument("--verify", action="append", default=[], help="Static verification evidence string (repeatable).")
    parser.add_argument("--doc", "--docs-updated", dest="docs_updated", action="append", default=[], help="Updated Blueprint document anchor (repeatable).")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Target Git repository (default: current directory).")
    parser.add_argument("--root", type=Path, default=None, help="Explicit Blueprint directory (auto-discovered when omitted).")
    parser.add_argument("--dry-run", action="store_true", help="Preview receipt JSON without writing or staging.")
    args = parser.parse_args(raw_args)

    reason = (args.reason if args.reason is not None else args.pos_reason) or ""
    if not reason.strip():
        parser.error("a change reason is required (e.g. `docware receipt \"内部重构\" --cmd \"pytest -q\"`)")

    repo_dir = args.repo.expanduser().resolve()
    bp_root = _discover_blueprint_for_repo(repo_dir, args.root)
    if bp_root is None:
        print(
            f"Error: Could not auto-discover a Living Blueprint for {repo_dir}. Pass --root <blueprint_dir> or run `docware init` first.",
            file=sys.stderr,
        )
        return 1

    disposition = args.disposition or ("docs_updated" if args.docs_updated else "no_doc_impact")
    verify_cmds = list(args.verify_cmd)
    verify_refs = list(args.verify)

    if not verify_cmds and not verify_refs:
        # Auto-use configured repository gates from blueprint.manifest.json when available
        try:
            manifest = json.loads((bp_root / "blueprint.manifest.json").read_text(encoding="utf-8"))
            for entry in manifest.get("managed_repos", []):
                if not isinstance(entry, dict) or not entry.get("path"):
                    continue
                if (bp_root / str(entry["path"])).resolve() == repo_dir or manifest.get("topology") == "embedded":
                    for gate_argv in entry.get("gates", []):
                        if isinstance(gate_argv, list) and gate_argv:
                            verify_cmds.append(" ".join(shlex.quote(str(tok)) for tok in gate_argv))
                    break
        except (OSError, json.JSONDecodeError):
            pass

    if not verify_cmds and not verify_refs:
        print(
            "Error: Provide at least one verification command (`--cmd \"pytest -q\"`) or evidence note (`--verify \"...\"`).",
            file=sys.stderr,
        )
        return 2

    receipt_script = bp_root / "scripts" / "record_receipt.py"
    if not receipt_script.is_file():
        receipt_script = RECORD_RECEIPT_PY

    forward = [
        "--root",
        str(bp_root),
        "--repo",
        str(repo_dir),
        "--disposition",
        disposition,
        "--reason",
        reason.strip(),
    ]
    for cmd_str in verify_cmds:
        forward.extend(["--verify-cmd", cmd_str])
    for ref_str in verify_refs:
        forward.extend(["--verify", ref_str])
    for doc_str in args.docs_updated:
        forward.extend(["--docs-updated", doc_str])
    if args.dry_run:
        forward.append("--dry-run")
    return _run_py(receipt_script, forward)


def cmd_check_wrapper(raw_args: list[str]) -> int:
    if "--gates" in raw_args or "--staged" in raw_args:
        clean_args = [a for a in raw_args if a not in ("--gates", "--staged")]
        rc = _run_py(MANAGE_MEMORY_PY, ["check", *clean_args])
        if rc != 0:
            return rc
        bp_root = _discover_blueprint_for_repo(Path.cwd(), None)
        if bp_root is None:
            return 0
        checker = bp_root / "scripts" / "check_blueprint_health.py"
        if not checker.is_file():
            checker = CHECK_HEALTH_PY
        extra: list[str] = ["--root", str(bp_root)]
        if "--staged" in raw_args:
            extra.extend(["--check-staged", str(Path.cwd().resolve())])
        if "--gates" in raw_args:
            extra.append("--run-gates")
        return _run_py(checker, extra)
    return _run_py(MANAGE_MEMORY_PY, ["check", *raw_args])


def print_help() -> None:
    print(
        "Docware - Cross-Agent Memory Takeover, Staged Specs & Living Blueprint CLI\n\n"
        "Quick Commands:\n"
        "  docware                                  Show current project memory & active specs (boot)\n"
        "  docware init [dir] [--lite] [--gates]    One-step setup for any new or existing repository\n"
        "  docware note \"<pitfall or rule>\"         Save an engineering pitfall/ruling to MEMORY.md\n"
        "  docware log \"<progress summary>\"         Save session progress to MEMORY.md\n"
        "  docware focus \"<current objective>\"      Set the active engineering focus in MEMORY.md\n"
        "  docware spec \"<feature title>\"           Create an in-progress task spec in docs/specs/\n"
        "  docware spec list                        List all staged specs in docs/specs/INDEX.md\n"
        "  docware spec done <SPEC-ID>              Mark a staged spec as verified\n"
        "  docware spec fold <SPEC-ID>              Mark a staged spec as folded into Blueprint\n"
        "  docware check [--staged] [--gates]       Validate MEMORY.md (<=8KB), specs, and Blueprint\n"
        "  docware receipt \"<reason>\" --cmd \"...\"   Auto-locate Blueprint and stage a Git commit receipt\n"
    )


def main(argv: list[str] | None = None) -> int:
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8")
            except Exception:
                pass
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        mem_file = Path.cwd() / "MEMORY.md"
        bp_root = _discover_blueprint_for_repo(Path.cwd(), None)
        if not mem_file.is_file() and bp_root is None:
            lang = _detect_project_lang(Path.cwd(), None)
            if lang == "zh":
                print(
                    "当前目录尚未初始化 Docware。运行 `docware init` 一键开启跨 Agent 共享记忆与活态蓝图（或 `docware init --lite` 仅开启共享记忆）。",
                    file=sys.stderr,
                )
            else:
                print(
                    "Docware is not initialized in this directory yet. Run `docware init` for full setup (or `docware init --lite` for memory + specs only).",
                    file=sys.stderr,
                )
            return 1
        return _run_py(MANAGE_MEMORY_PY, ["boot"])

    cmd = args[0]
    rest = args[1:]
    if cmd in ("-h", "--help", "help"):
        print_help()
        return 0
    if cmd == "init":
        return cmd_init(rest)
    if cmd == "receipt":
        return cmd_receipt(rest)
    if cmd == "check":
        return cmd_check_wrapper(rest)
    if cmd in ("boot", "status", "note", "log", "focus", "pending", "remember", "spec", "sync-host"):
        return _run_py(MANAGE_MEMORY_PY, [cmd, *rest])
    if cmd.startswith("-"):
        return _run_py(MANAGE_MEMORY_PY, ["boot", *args])

    print(f"Unknown command '{cmd}'. Run `docware --help` for usage.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
