#!/usr/bin/env python3
"""Universal Cross-Agent Memory Takeover and Three-Tier Staged-Spec Manager for Docware.

Decouples daily coding-agent context and mid-flight task specifications from the
4-Layer Living Blueprint so agents never suffer cross-tool amnesia or bloat
normative Blueprint layers on every turn:

1. Tier 1 - Hot Shared Project Memory (`<project>/MEMORY.md` + `docs/memory/`):
   - Single cross-agent working memory (`<= 8192` bytes, auto-rotated at >20 log
     entries or >8 KB into `docs/memory/CHANGELOG-YYYY-MM.md`).
   - Takes over private host memory silos (Claude Code `~/.claude/projects/.../memory/`,
     Gemini `memory_save`, Codex, Cursor, Windsurf, Kiro, WorkBuddy, etc.) via L1
     write-through bridges and local host pointer synchronization (`sync-host`).
2. Tier 2 - Staged Task Specifications (`<project>/docs/specs/INDEX.md` + `SPEC-*.md`):
   - Holds iterative task specs, RFCs, and design drafts (`draft -> in_progress ->
     verified -> folded`) without forcing Blueprint folding on every turn.
3. Tier 3 - Normative Living Blueprint (`./blueprint/` or sibling Blueprint):
   - Folded in place only at milestone/contract closure (`verified -> folded`) or
     when normative Layer 1 business truth / Layer 3 public contracts change.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path
from typing import Any

MEMORY_MAX_BYTES = 8192
MAX_LOG_ENTRIES = 20
DEFAULT_STALE_DAYS = 14
VALID_SPEC_STATUSES = ("draft", "in_progress", "verified", "folded")

HOST_POINTER_START = "<!-- BEGIN DOCWARE HOST MEMORY POINTER -->"
HOST_POINTER_END = "<!-- END DOCWARE HOST MEMORY POINTER -->"

SECTION_KEYS = ("focus", "pending", "pitfall", "specs", "change")

SECTION_HEADERS: dict[str, dict[str, str]] = {
    "zh": {
        "focus": "## 1. 当前主线焦点",
        "pending": "## 2. 待拍板与阻塞项",
        "pitfall": "## 3. 核心架构不变量与高频避坑",
        "specs": "## 4. 在途任务规格索引",
        "change": "## 5. 最近交接流水（保留最近 20 条）",
    },
    "en": {
        "focus": "## 1. Current Focus",
        "pending": "## 2. Pending Rulings & Blockers",
        "pitfall": "## 3. Core Invariants & High-Frequency Pitfalls",
        "specs": "## 4. Active Task Specs Index",
        "change": "## 5. Recent Handoff Log (Latest 20 Entries)",
    },
}

SECTION_NUMBER_TO_KEY = {
    "1": "focus",
    "2": "pending",
    "3": "pitfall",
    "4": "specs",
    "5": "change",
}


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=path.name + ".",
        suffix=".tmp",
        dir=str(path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def resolve_workspace(
    project_arg: Path | None,
    blueprint_arg: Path | None,
) -> tuple[Path, Path | None, dict[str, Any]]:
    """Resolve `(project_root, blueprint_root, manifest)` across embedded, standalone, or pre-blueprint repos."""
    script_parent = Path(__file__).resolve().parent.parent
    bp_root: Path | None = None
    manifest: dict[str, Any] = {}

    if blueprint_arg is not None:
        candidate = blueprint_arg.expanduser().resolve()
        if (candidate / "blueprint.manifest.json").is_file():
            bp_root = candidate
    elif project_arg is None and (script_parent / "blueprint.manifest.json").is_file():
        bp_root = script_parent

    if project_arg is not None:
        proj_root = project_arg.expanduser().resolve()
        if bp_root is None:
            if (proj_root / "blueprint" / "blueprint.manifest.json").is_file():
                bp_root = (proj_root / "blueprint").resolve()
            elif (proj_root / "blueprint.manifest.json").is_file():
                bp_root = proj_root
    elif bp_root is not None:
        raw_manifest = json.loads((bp_root / "blueprint.manifest.json").read_text(encoding="utf-8"))
        manifest = raw_manifest if isinstance(raw_manifest, dict) else {}
        if manifest.get("topology") == "embedded":
            proj_root = bp_root.parent.resolve()
        else:
            repos = manifest.get("managed_repos", [])
            if isinstance(repos, list) and repos and isinstance(repos[0], dict) and repos[0].get("path"):
                proj_root = (bp_root / str(repos[0]["path"])).resolve()
            else:
                proj_root = Path.cwd().resolve()
    else:
        cwd = Path.cwd().resolve()
        proj_root = cwd
        if (cwd / "blueprint" / "blueprint.manifest.json").is_file():
            bp_root = (cwd / "blueprint").resolve()
        elif (cwd / "blueprint.manifest.json").is_file():
            bp_root = cwd

    if bp_root is not None and not manifest:
        try:
            loaded = json.loads((bp_root / "blueprint.manifest.json").read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                manifest = loaded
        except (OSError, json.JSONDecodeError):
            manifest = {}

    return proj_root, bp_root, manifest


def detect_language(
    project_root: Path,
    manifest: dict[str, Any],
    explicit_lang: str | None = None,
) -> str:
    if explicit_lang in ("en", "zh"):
        return explicit_lang
    memory_file = project_root / "MEMORY.md"
    if memory_file.is_file():
        text = memory_file.read_text(encoding="utf-8", errors="replace")
        if "## 1. 当前主线焦点" in text or "跨 Agent 共享热记忆" in text:
            return "zh"
        if "## 1. Current Focus" in text:
            return "en"
    m_lang = str(manifest.get("language", "")).strip().lower()
    if m_lang in ("en", "zh"):
        return m_lang
    agents_file = project_root / "AGENTS.md"
    if agents_file.is_file():
        a_text = agents_file.read_text(encoding="utf-8", errors="replace")
        if "代码是运行产物" in a_text:
            return "zh"
    return "en"


def render_initial_memory(
    project_name: str,
    lang: str,
    today_iso: str,
    blueprint_rel: str | None = None,
) -> str:
    bp_hint = blueprint_rel or "./blueprint"
    if lang == "zh":
        return (
            f"# {project_name} 跨 Agent 共享热记忆（MEMORY.md）\n\n"
            f"> `schema: docware-memory/v1` | `last_verified: {today_iso}` | `cap: <= 8192 bytes`\n"
            f"> 所有 Coding Agent（Claude / Gemini / Codex / Cursor / Windsurf / Kiro / WorkBuddy 等）开工必读本文件，"
            f"任何跨会话进展与避坑结论必须写穿回本文件，严禁仅存入宿主私有记忆。规范真源位于 `{bp_hint}`。\n\n"
            f"{SECTION_HEADERS['zh']['focus']}\n\n"
            "- 待录入当前迭代主线焦点（使用 `docware focus \"...\"` 更新）。\n\n"
            f"{SECTION_HEADERS['zh']['pending']}\n\n"
            "- 当前无阻塞拍板项。\n\n"
            f"{SECTION_HEADERS['zh']['pitfall']}\n\n"
            "- 常规开发先写/改 `docs/specs/` 任务规格书与本 `MEMORY.md`，仅在里程碑验收或业务/公共契约变更时执行 `docware-fold` 折叠进蓝图。\n\n"
            f"{SECTION_HEADERS['zh']['specs']}\n\n"
            "- 详见 `docs/specs/INDEX.md`（当前无在途未折叠规格书）。\n\n"
            f"{SECTION_HEADERS['zh']['change']}\n\n"
            f"- `[{today_iso}] [docware]` 初始化项目跨 Agent 共享热记忆与三层知识分流基线。\n"
        )
    return (
        f"# {project_name} Cross-Agent Shared Hot Memory (MEMORY.md)\n\n"
        f"> `schema: docware-memory/v1` | `last_verified: {today_iso}` | `cap: <= 8192 bytes`\n"
        f"> All Coding Agents (Claude / Gemini / Codex / Cursor / Windsurf / Kiro / WorkBuddy, etc.) must read this file first "
        f"and write enduring progress or pitfalls back here instead of private host memory silos. Normative Blueprint: `{bp_hint}`.\n\n"
        f"{SECTION_HEADERS['en']['focus']}\n\n"
        "- Record active engineering focus via `docware focus \"...\"`.\n\n"
        f"{SECTION_HEADERS['en']['pending']}\n\n"
        "- None.\n\n"
        f"{SECTION_HEADERS['en']['pitfall']}\n\n"
        "- Route iterative task specs to `docs/specs/` and session handoffs to `MEMORY.md`; fold into the Living Blueprint only at milestone or contract closure.\n\n"
        f"{SECTION_HEADERS['en']['specs']}\n\n"
        "- See `docs/specs/INDEX.md` (no active unfolded task specs).\n\n"
        f"{SECTION_HEADERS['en']['change']}\n\n"
        f"- `[{today_iso}] [docware]` Initialized cross-agent shared hot memory and three-tier spec routing.\n"
    )


def render_initial_specs_index(project_name: str, lang: str) -> str:
    if lang == "zh":
        return (
            f"# {project_name} 在途与阶段任务规格书索引（Staged Task Specs）\n\n"
            "日常特性设计、阶段重构方案与专项任务书统一存放于 `docs/specs/SPEC-YYYYMMDD-<slug>.md`，"
            "按 `draft -> in_progress -> verified -> folded` 流转；**无需每次会话都折叠进 Living Blueprint**，"
            "仅在特性验收定型（`verified`）或触及第一层业务不变量/第三层对外契约变更时，由 `docware-fold` 净终态折叠进蓝图并标记为 `folded`。\n\n"
            "| 规格编号 | 标题 | 状态 | 更新日期 | 文件路径 |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
        )
    return (
        f"# {project_name} Staged Task Specifications Index\n\n"
        "Store iterative feature designs, RFCs, and task plans as `docs/specs/SPEC-YYYYMMDD-<slug>.md` "
        "(`draft -> in_progress -> verified -> folded`). Do **not** fold routine mid-flight edits into the Living Blueprint "
        "every turn; fold net end-state truth into the Blueprint via `docware-fold` only when `verified` or when normative contracts change.\n\n"
        "| Spec ID | Title | Status | Updated | File |\n"
        "| :--- | :--- | :--- | :--- | :--- |\n"
    )


def parse_memory_document(text: str, default_lang: str = "en") -> tuple[str, str, dict[str, list[str]]]:
    """Parse `MEMORY.md` into `(preamble, lang, sections_bullets)`."""
    lang = "zh" if ("## 1. 当前主线焦点" in text or default_lang == "zh" and "## 1. Current Focus" not in text) else "en"
    lines = text.splitlines()
    preamble_lines: list[str] = []
    sections: dict[str, list[str]] = {k: [] for k in SECTION_KEYS}
    current_key: str | None = None

    heading_re = re.compile(r"^##\s+([1-5])\.\s+")
    for raw_line in lines:
        m = heading_re.match(raw_line.strip())
        if m:
            current_key = SECTION_NUMBER_TO_KEY[m.group(1)]
            continue
        if current_key is None:
            preamble_lines.append(raw_line)
        else:
            stripped = raw_line.strip()
            if stripped:
                sections[current_key].append(stripped)

    preamble = "\n".join(preamble_lines).strip()
    return preamble, lang, sections


def extract_last_verified(text: str) -> date | None:
    m = re.search(r"last_verified:\s*(\d{4}-\d{2}-\d{2})", text)
    if not m:
        return None
    try:
        return date.fromisoformat(m.group(1))
    except ValueError:
        return None


def update_preamble_last_verified(preamble: str, today_iso: str, project_name: str, lang: str) -> str:
    if not preamble.strip():
        seed = render_initial_memory(project_name, lang, today_iso)
        preamble, _, _ = parse_memory_document(seed, default_lang=lang)
        return preamble
    if re.search(r"last_verified:\s*\d{4}-\d{2}-\d{2}", preamble):
        return re.sub(r"last_verified:\s*\d{4}-\d{2}-\d{2}", f"last_verified: {today_iso}", preamble)
    return preamble + f"\n\n> `schema: docware-memory/v1` | `last_verified: {today_iso}` | `cap: <= 8192 bytes`"


def serialize_memory_document(
    preamble: str,
    lang: str,
    sections: dict[str, list[str]],
) -> str:
    headers = SECTION_HEADERS[lang]
    placeholders = {
        "zh": {
            "focus": "- 待录入当前迭代主线焦点。",
            "pending": "- 当前无阻塞拍板项。",
            "pitfall": "- 遵循三层知识分流：会话记忆写 `MEMORY.md`，在途规格写 `docs/specs/`，里程碑终态折入蓝图。",
            "specs": "- 详见 `docs/specs/INDEX.md`（当前无在途未折叠规格书）。",
            "change": "- 暂无近期流水。",
        },
        "en": {
            "focus": "- No active focus recorded yet.",
            "pending": "- None.",
            "pitfall": "- Follow three-tier routing: `MEMORY.md` for hot session state, `docs/specs/` for task specs, Blueprint for milestone truth.",
            "specs": "- See `docs/specs/INDEX.md` (no active unfolded task specs).",
            "change": "- No recent handoff entries.",
        },
    }[lang]

    chunks = [preamble.strip()]
    for key in SECTION_KEYS:
        items = [item for item in sections.get(key, []) if item.strip()]
        if not items:
            items = [placeholders[key]]
        body = "\n".join(items)
        chunks.append(f"{headers[key]}\n\n{body}")
    return "\n\n".join(chunks).rstrip() + "\n"


def _append_rotated_changelog(project_root: Path, rotated_entries: list[str], lang: str, today: date) -> Path:
    month_tag = today.strftime("%Y-%m")
    changelog_path = project_root / "docs" / "memory" / f"CHANGELOG-{month_tag}.md"
    if changelog_path.is_file():
        existing = changelog_path.read_text(encoding="utf-8")
    else:
        title = (
            f"# 历史交接记忆冷归档（{month_tag}）\n\n"
            "本文件由 Docware `manage_memory.py` 在根 `MEMORY.md` 超过 20 条流水或 `8 KB` 容量上限时自动轮转写入。\n"
            if lang == "zh"
            else f"# Historical Session Memory Archive ({month_tag})\n\n"
            "Automatically rotated from root `MEMORY.md` by Docware `manage_memory.py` when exceeding 20 entries or 8 KB.\n"
        )
        existing = title
    existing_lines = set(line.strip() for line in existing.splitlines() if line.strip())
    to_add = [entry for entry in rotated_entries if entry.strip() not in existing_lines]
    if to_add:
        updated = existing.rstrip() + "\n\n" + "\n".join(to_add) + "\n"
        _atomic_write_text(changelog_path, updated)
    return changelog_path


def parse_specs_index(index_path: Path) -> list[dict[str, str]]:
    if not index_path.is_file():
        return []
    rows: list[dict[str, str]] = []
    for raw_line in index_path.read_text(encoding="utf-8").splitlines():
        stripped = raw_line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) < 5:
            continue
        first_lower = cells[0].lower().strip("*` ")
        if first_lower in {"spec id", "规格编号", ":---", "---"} or set(first_lower) <= {":", "-"}:
            continue
        spec_id = cells[0].strip("*` ")
        title = cells[1]
        status = cells[2].strip("*` ")
        updated = cells[3].strip("` ")
        raw_file = cells[4].strip("` ")
        link_match = re.search(r"\(([^()]+\.md)\)", raw_file)
        file_name = Path(link_match.group(1) if link_match else raw_file).name
        rows.append(
            {
                "spec_id": spec_id,
                "title": title,
                "status": status,
                "updated": updated,
                "file": file_name,
            }
        )
    return rows


def write_specs_index(index_path: Path, project_name: str, lang: str, rows: list[dict[str, str]]) -> None:
    if index_path.is_file():
        lines = index_path.read_text(encoding="utf-8").splitlines()
        header_lines: list[str] = []
        table_header_seen = 0
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("|"):
                table_header_seen += 1
                if table_header_seen <= 2:
                    header_lines.append(line)
                continue
            if table_header_seen == 0:
                header_lines.append(line)
        prefix = "\n".join(header_lines).rstrip() + "\n"
        if table_header_seen < 2:
            prefix = render_initial_specs_index(project_name, lang)
    else:
        prefix = render_initial_specs_index(project_name, lang)

    rendered_rows = [
        f"| **{row['spec_id']}** | {row['title']} | `{row['status']}` | `{row['updated']}` | `{row['file']}` |"
        for row in rows
    ]
    full_text = prefix + ("\n".join(rendered_rows) + "\n" if rendered_rows else "")
    _atomic_write_text(index_path, full_text)


def refresh_memory_specs_section(project_root: Path, lang: str) -> None:
    memory_path = project_root / "MEMORY.md"
    index_path = project_root / "docs" / "specs" / "INDEX.md"
    if not memory_path.is_file() or not index_path.is_file():
        return
    rows = parse_specs_index(index_path)
    active = [r for r in rows if r["status"] != "folded"]
    raw_mem = memory_path.read_text(encoding="utf-8")
    preamble, detected_lang, sections = parse_memory_document(raw_mem, default_lang=lang)
    if active:
        bullets = [
            f"- **{r['spec_id']}** (`{r['status']}`): {r['title']} -> `docs/specs/{r['file']}`"
            for r in active[:8]
        ]
        if len(active) > 8:
            more_msg = (
                f"- 其余 {len(active) - 8} 份在途规格详见 `docs/specs/INDEX.md`。"
                if detected_lang == "zh"
                else f"- Plus {len(active) - 8} more active spec(s) in `docs/specs/INDEX.md`."
            )
            bullets.append(more_msg)
        sections["specs"] = bullets
    else:
        sections["specs"] = [
            "- 详见 `docs/specs/INDEX.md`（当前无在途未折叠规格书）。"
            if detected_lang == "zh"
            else "- See `docs/specs/INDEX.md` (no active unfolded task specs)."
        ]
    serialized = serialize_memory_document(preamble, detected_lang, sections)
    if len(serialized.encode("utf-8")) <= MEMORY_MAX_BYTES:
        _atomic_write_text(memory_path, serialized)


def _claude_project_slugs(project_root: Path) -> list[str]:
    candidates = {str(project_root), os.path.abspath(project_root), str(project_root.resolve())}
    slugs: list[str] = []
    for raw in sorted(candidates):
        slug = re.sub(r"[^A-Za-z0-9]", "-", raw)
        if slug not in slugs:
            slugs.append(slug)
    return slugs


def sync_host_memory_pointers(
    project_root: Path,
    blueprint_root: Path | None,
    *,
    home_dir: Path,
    lang: str,
    only_existing: bool = False,
) -> list[str]:
    """Write Docware write-through pointers into detected host-agent private memory silos."""
    synced_files: list[str] = []
    memory_abs = (project_root / "MEMORY.md").resolve()
    specs_abs = (project_root / "docs" / "specs" / "INDEX.md").resolve()
    bp_label = str(blueprint_root.resolve()) if blueprint_root else str((project_root / "blueprint").resolve())

    if lang == "zh":
        pointer_body = (
            "# Docware 跨 Agent 记忆接管薄指针（严禁在此堆积私有记忆）\n"
            f"- **唯一项目热记忆（读写主源）**：`{memory_abs}`\n"
            f"- **在途任务规格索引**：`{specs_abs}`\n"
            f"- **活态工程蓝图规范真源**：`{bp_label}`\n"
            "- **写穿铁律**：任何架构结论、踩坑红线、待拍板事项与交接进度，必须通过 `docware note/log` 或 `manage_memory.py remember` 写回仓库根 `MEMORY.md`，禁止只留在本宿主私有目录。"
        )
    else:
        pointer_body = (
            "# Docware Cross-Agent Memory Takeover Pointer (Do Not Silo Project Facts Here)\n"
            f"- **Canonical Shared Hot Memory (Read-First & Write-Through)**: `{memory_abs}`\n"
            f"- **Staged Task Specs Index**: `{specs_abs}`\n"
            f"- **Governing Living Blueprint**: `{bp_label}`\n"
            "- **Write-Through Rule**: Persist all session progress, rulings, and pitfalls into the repository `MEMORY.md` via `docware note/log` or `manage_memory.py remember` so every Coding Agent stays synchronized."
        )

    managed_block = f"{HOST_POINTER_START}\n{pointer_body}\n{HOST_POINTER_END}"

    # Claude Code private per-project memory directory: ~/.claude/projects/<slug>/memory/MEMORY.md
    claude_root = home_dir / ".claude"
    if claude_root.is_dir():
        claude_projects_dir = claude_root / "projects"
        slugs = _claude_project_slugs(project_root)
        matched_dirs = [
            claude_projects_dir / slug
            for slug in slugs
            if (claude_projects_dir / slug).is_dir()
        ]
        if not matched_dirs and slugs and not only_existing:
            matched_dirs = [claude_projects_dir / slugs[0]]

        for proj_dir in matched_dirs:
            host_mem_file = proj_dir / "memory" / "MEMORY.md"
            if only_existing and not host_mem_file.is_file():
                continue
            existing = host_mem_file.read_text(encoding="utf-8") if host_mem_file.is_file() else ""
            if HOST_POINTER_START in existing and HOST_POINTER_END in existing:
                s_idx = existing.index(HOST_POINTER_START)
                e_idx = existing.index(HOST_POINTER_END, s_idx) + len(HOST_POINTER_END)
                prefix = existing[:s_idx].rstrip()
                suffix = existing[e_idx:].lstrip("\r\n")
                parts = [managed_block]
                if prefix:
                    parts.append(prefix)
                if suffix.strip():
                    parts.append(suffix.rstrip())
                updated = "\n\n".join(parts) + "\n"
            elif existing.strip():
                updated = f"{managed_block}\n\n{existing.strip()}\n"
            else:
                updated = f"{managed_block}\n"
            if updated != existing:
                _atomic_write_text(host_mem_file, updated)
            synced_files.append(str(host_mem_file))

    return synced_files


def _slugify(raw: str) -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", raw.strip())
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-_")
    return cleaned or "task"


def cmd_init(args: argparse.Namespace) -> int:
    project_root, bp_root, manifest = resolve_workspace(args.project, args.root)
    lang = detect_language(project_root, manifest, args.lang)
    project_name = args.name or str(manifest.get("project_name") or project_root.name or "Project")
    today_iso = date.today().isoformat()

    bp_rel: str | None = None
    if bp_root is not None:
        try:
            bp_rel = Path(os.path.relpath(bp_root, project_root)).as_posix()
        except ValueError:
            bp_rel = str(bp_root)

    memory_path = project_root / "MEMORY.md"
    specs_index_path = project_root / "docs" / "specs" / "INDEX.md"

    created: list[str] = []
    if not memory_path.is_file() or args.force:
        _atomic_write_text(
            memory_path,
            render_initial_memory(project_name, lang, today_iso, blueprint_rel=bp_rel),
        )
        created.append(str(memory_path))

    if not args.memory_only:
        memory_archive_dir = project_root / "docs" / "memory"
        memory_archive_dir.mkdir(parents=True, exist_ok=True)
        if not specs_index_path.is_file() or args.force:
            _atomic_write_text(
                specs_index_path,
                render_initial_specs_index(project_name, lang),
            )
            created.append(str(specs_index_path))

    synced_hosts: list[str] = []
    if args.sync_host:
        home_dir = (args.home if args.home is not None else Path.home()).expanduser().resolve()
        synced_hosts = sync_host_memory_pointers(
            project_root, bp_root, home_dir=home_dir, lang=lang
        )

    payload = {
        "ok": True,
        "project_root": str(project_root),
        "blueprint_root": str(bp_root) if bp_root else None,
        "language": lang,
        "memory_file": str(memory_path),
        "specs_index": str(specs_index_path),
        "created_or_refreshed": created,
        "synced_host_memories": synced_hosts,
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"Initialized Docware cross-agent memory at {memory_path} and {specs_index_path}")
        for host_path in synced_hosts:
            print(f"  Synced host memory pointer -> {host_path}")
    return 0


def cmd_boot(args: argparse.Namespace) -> int:
    project_root, bp_root, manifest = resolve_workspace(args.project, args.root)
    lang = detect_language(project_root, manifest, None)
    memory_path = project_root / "MEMORY.md"
    specs_index_path = project_root / "docs" / "specs" / "INDEX.md"

    if not memory_path.is_file():
        msg = f"[MISSING_MEMORY] {memory_path} not found; run `docware init` or `manage_memory.py init` first."
        if args.json:
            print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False, indent=2))
        else:
            print(msg, file=sys.stderr)
        return 1

    mem_text = memory_path.read_text(encoding="utf-8")
    mem_bytes = len(mem_text.encode("utf-8"))
    last_ver = extract_last_verified(mem_text)
    stale_days = (date.today() - last_ver).days if last_ver else None
    is_stale = stale_days is not None and stale_days > DEFAULT_STALE_DAYS

    specs = parse_specs_index(specs_index_path)
    active_specs = [s for s in specs if s["status"] != "folded"]

    synced_hosts: list[str] = []
    if args.sync_host:
        home_dir = (args.home if args.home is not None else Path.home()).expanduser().resolve()
        synced_hosts = sync_host_memory_pointers(
            project_root, bp_root, home_dir=home_dir, lang=lang
        )

    bp_board_excerpt: list[str] = []
    if bp_root is not None:
        for board_rel in (
            "04-实时构建状态快照/00-当前断点与待拍板看板.md",
            "04-build-snapshot/00-current-focus-board.md",
        ):
            board_file = bp_root / board_rel
            if board_file.is_file():
                bp_board_excerpt = board_file.read_text(encoding="utf-8").splitlines()[:25]
                break

    payload = {
        "ok": True,
        "project_root": str(project_root),
        "blueprint_root": str(bp_root) if bp_root else None,
        "memory_bytes": mem_bytes,
        "memory_cap_bytes": MEMORY_MAX_BYTES,
        "last_verified": last_ver.isoformat() if last_ver else None,
        "stale_days": stale_days,
        "stale_warning": is_stale,
        "active_specs": active_specs,
        "synced_host_memories": synced_hosts,
    }
    if args.json:
        payload["memory_markdown"] = mem_text
        payload["blueprint_board_head"] = bp_board_excerpt
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print(f"=== DOCWARE HOT MEMORY BOOT ({mem_bytes}/{MEMORY_MAX_BYTES} bytes) ===")
    if is_stale:
        print(
            f"[STALE_MEMORY_WARNING] MEMORY.md last_verified is {stale_days} days old ({last_ver}); re-verify against live code and Blueprint."
        )
    print(mem_text.rstrip())
    if active_specs:
        print("\n=== ACTIVE STAGED SPECS (docs/specs/) ===")
        for item in active_specs:
            print(f"- {item['spec_id']} [{item['status']}] {item['title']} (docs/specs/{item['file']})")
    return 0


def cmd_remember(args: argparse.Namespace) -> int:
    project_root, bp_root, manifest = resolve_workspace(args.project, args.root)
    lang = detect_language(project_root, manifest, None)
    project_name = str(manifest.get("project_name") or project_root.name or "Project")
    today = date.today()
    today_iso = today.isoformat()

    memory_path = project_root / "MEMORY.md"
    if not memory_path.is_file():
        _atomic_write_text(
            memory_path,
            render_initial_memory(project_name, lang, today_iso),
        )

    raw_text = memory_path.read_text(encoding="utf-8")
    preamble, lang, sections = parse_memory_document(raw_text, default_lang=lang)
    preamble = update_preamble_last_verified(preamble, today_iso, project_name, lang)

    raw_input_text = args.text if getattr(args, "text", None) is not None else getattr(args, "pos_text", None)
    clean_entry_text = " ".join(line.strip() for line in (raw_input_text or "").strip().splitlines() if line.strip())
    if not clean_entry_text:
        print("Error: text must be non-empty (pass positional <text> or --text).", file=sys.stderr)
        return 2

    target_section = getattr(args, "section", None) or "change"
    agent_tag = f" [{args.agent.strip()}]" if args.agent and args.agent.strip() else ""
    source_tag = f" (source: `{args.source.strip()}`)" if args.source and args.source.strip() else ""

    if target_section == "change":
        formatted = f"- `[{today_iso}]{agent_tag}` {clean_entry_text}{source_tag}"
    else:
        bullet_body = clean_entry_text[2:].strip() if clean_entry_text.startswith("- ") else clean_entry_text
        formatted = f"- {bullet_body}{source_tag}"

    placeholder_needles = (
        "待录入当前迭代主线焦点",
        "Record active engineering focus",
        "No active focus recorded yet",
        "当前无阻塞拍板项",
        "None.",
        "暂无近期流水",
        "No recent handoff entries",
    )
    existing_items = [
        item for item in sections[target_section]
        if not any(needle in item for needle in placeholder_needles)
    ]

    if getattr(args, "replace", False):
        sections[target_section] = [formatted]
    else:
        existing_items = [item for item in existing_items if item != formatted]
        if target_section == "change":
            sections["change"] = [formatted, *existing_items]
        else:
            sections[target_section] = [*existing_items, formatted]

    rotated: list[str] = []
    while len(sections["change"]) > MAX_LOG_ENTRIES:
        rotated.append(sections["change"].pop())

    serialized = serialize_memory_document(preamble, lang, sections)
    while len(serialized.encode("utf-8")) > MEMORY_MAX_BYTES and len(sections["change"]) > 1:
        rotated.append(sections["change"].pop())
        serialized = serialize_memory_document(preamble, lang, sections)

    encoded_len = len(serialized.encode("utf-8"))
    if encoded_len > MEMORY_MAX_BYTES:
        print(
            f"Error: [MEMORY_SIZE_LIMIT] MEMORY.md would be {encoded_len} bytes (> {MEMORY_MAX_BYTES}); compact verbose bullets or move details to docs/specs/.",
            file=sys.stderr,
        )
        return 1

    changelog_file: Path | None = None
    if rotated:
        rotated.reverse()
        changelog_file = _append_rotated_changelog(project_root, rotated, lang, today)

    _atomic_write_text(memory_path, serialized)

    synced_hosts: list[str] = []
    no_sync = getattr(args, "no_sync_host", False)
    explicit_sync = getattr(args, "sync_host", False)
    if not no_sync:
        home_dir = (args.home if getattr(args, "home", None) is not None else Path.home()).expanduser().resolve()
        synced_hosts = sync_host_memory_pointers(
            project_root,
            bp_root,
            home_dir=home_dir,
            lang=lang,
            only_existing=not explicit_sync,
        )

    if args.json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "memory_file": str(memory_path),
                    "section": target_section,
                    "entry": formatted,
                    "memory_bytes": encoded_len,
                    "rotated_count": len(rotated),
                    "changelog_file": str(changelog_file) if changelog_file else None,
                    "synced_host_memories": synced_hosts,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"Updated {memory_path} [{target_section}] ({encoded_len}/{MEMORY_MAX_BYTES} bytes)")
        if changelog_file:
            print(f"  Rotated {len(rotated)} older entry(ies) -> {changelog_file}")
    return 0


def cmd_spec(args: argparse.Namespace) -> int:
    project_root, _bp_root, manifest = resolve_workspace(args.project, args.root)
    lang = detect_language(project_root, manifest, None)
    project_name = str(manifest.get("project_name") or project_root.name or "Project")
    specs_dir = project_root / "docs" / "specs"
    index_path = specs_dir / "INDEX.md"
    specs_dir.mkdir(parents=True, exist_ok=True)
    rows = parse_specs_index(index_path)

    if args.spec_action == "list":
        filtered = [
            r for r in rows if not args.status or r["status"] == args.status
        ]
        if args.json:
            print(json.dumps({"ok": True, "specs": filtered}, ensure_ascii=False, indent=2))
        else:
            for r in filtered:
                print(f"{r['spec_id']} [{r['status']}] {r['title']} -> docs/specs/{r['file']}")
        return 0

    today_iso = date.today().isoformat()
    if args.spec_action == "create":
        raw_title = args.title if getattr(args, "title", None) else getattr(args, "pos_title", None)
        if not raw_title or not raw_title.strip():
            print("Error: spec title is required (pass positional <title> or --title).", file=sys.stderr)
            return 2
        clean_title = raw_title.strip()
        date_compact = args.date or date.today().strftime("%Y%m%d")
        if not re.fullmatch(r"\d{8}", date_compact):
            print("Error: --date must be YYYYMMDD.", file=sys.stderr)
            return 2
        slug = _slugify(args.slug or clean_title)
        spec_id = f"SPEC-{date_compact}-{slug}"
        file_name = f"{spec_id}.md"
        spec_path = specs_dir / file_name
        if spec_path.exists() and not args.force:
            print(f"Error: {spec_path} already exists.", file=sys.stderr)
            return 1

        summary = (args.summary or "").strip()
        if lang == "zh":
            content = (
                f"# {clean_title}\n\n"
                f"- **规格编号**：`{spec_id}`\n"
                f"- **当前状态**：`{args.status}`\n"
                f"- **更新日期**：`{today_iso}`\n\n"
                "## 1. 背景与问题边界\n\n"
                f"{summary or '- 在此描述任务背景、作用范围与非目标边界。'}\n\n"
                "## 2. 方案设计与接口/状态变更\n\n"
                "- 在此记录阶段技术方案（日常迭代直接原地更新本规格书，无需每轮折叠进蓝图）。\n\n"
                "## 3. 验证与蓝图折叠判据\n\n"
                "- 实测通过后将状态置为 `verified`；若触及长期业务规则或对外契约，在里程碑收口时由 `docware-fold` 折叠至蓝图并置为 `folded`。\n"
            )
        else:
            content = (
                f"# {clean_title}\n\n"
                f"- **Spec ID**: `{spec_id}`\n"
                f"- **Status**: `{args.status}`\n"
                f"- **Updated**: `{today_iso}`\n\n"
                "## 1. Context & Scope\n\n"
                f"{summary or '- Describe problem context, in-scope targets, and non-goals.'}\n\n"
                "## 2. Design & Proposed Changes\n\n"
                "- Iterate on task design here without folding every intermediate turn into the Living Blueprint.\n\n"
                "## 3. Verification & Blueprint Folding Exit Criteria\n\n"
                "- Mark `verified` once tests pass; fold net normative/contract changes into the Blueprint via `docware-fold` at milestone closure (`folded`).\n"
            )
        _atomic_write_text(spec_path, content)
        rows = [r for r in rows if r["file"] != file_name and r["spec_id"] != spec_id]
        rows.insert(
            0,
            {
                "spec_id": spec_id,
                "title": clean_title,
                "status": args.status,
                "updated": today_iso,
                "file": file_name,
            },
        )
        write_specs_index(index_path, project_name, lang, rows)
        refresh_memory_specs_section(project_root, lang)
        if args.json:
            print(
                json.dumps(
                    {
                        "ok": True,
                        "spec_id": spec_id,
                        "status": args.status,
                        "spec_file": str(spec_path),
                        "index_file": str(index_path),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
        else:
            print(f"Created staged spec {spec_path} [{args.status}] and updated {index_path}")
        return 0

    if args.spec_action in ("set-status", "done", "fold"):
        raw_target = getattr(args, "file", None) or getattr(args, "pos_file", None)
        if not raw_target or not raw_target.strip():
            print("Error: spec ID or filename is required.", file=sys.stderr)
            return 2
        if args.spec_action == "done":
            new_status = "verified"
        elif args.spec_action == "fold":
            new_status = "folded"
        else:
            new_status = getattr(args, "status", None) or getattr(args, "pos_status", None)
            if new_status not in VALID_SPEC_STATUSES:
                print(f"Error: status must be one of {VALID_SPEC_STATUSES}.", file=sys.stderr)
                return 2

        target = raw_target.strip()
        target_name = Path(target).name
        matched = None
        for row in rows:
            if row["file"] == target_name or row["spec_id"] == target:
                matched = row
                break
        if matched is None:
            candidate_file = specs_dir / (target_name if target_name.endswith(".md") else f"{target_name}.md")
            if not candidate_file.is_file():
                print(f"Error: spec '{target}' not found in {index_path}.", file=sys.stderr)
                return 1
            matched = {
                "spec_id": candidate_file.stem,
                "title": candidate_file.stem,
                "status": new_status,
                "updated": today_iso,
                "file": candidate_file.name,
            }
            rows.insert(0, matched)
        else:
            matched["status"] = new_status
            matched["updated"] = today_iso

        spec_file = specs_dir / matched["file"]
        if spec_file.is_file():
            spec_body = spec_file.read_text(encoding="utf-8")
            spec_body = re.sub(
                r"(\*\*(?:当前状态|Status)\*\*[：:]\s*)`[^`\n]+`",
                rf"\1`{new_status}`",
                spec_body,
            )
            spec_body = re.sub(
                r"(\*\*(?:更新日期|Updated)\*\*[：:]\s*)`[^`\n]+`",
                rf"\1`{today_iso}`",
                spec_body,
            )
            _atomic_write_text(spec_file, spec_body)

        write_specs_index(index_path, project_name, lang, rows)
        refresh_memory_specs_section(project_root, lang)
        if args.json:
            print(json.dumps({"ok": True, "updated": matched}, ensure_ascii=False, indent=2))
        else:
            print(f"Updated {matched['spec_id']} -> {new_status}")
        return 0

    return 2


def cmd_sync_host(args: argparse.Namespace) -> int:
    project_root, bp_root, manifest = resolve_workspace(args.project, args.root)
    lang = detect_language(project_root, manifest, None)
    home_dir = (args.home if args.home is not None else Path.home()).expanduser().resolve()
    synced = sync_host_memory_pointers(project_root, bp_root, home_dir=home_dir, lang=lang)
    if args.json:
        print(
            json.dumps(
                {"ok": True, "project_root": str(project_root), "synced_host_memories": synced},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"Synced {len(synced)} host memory pointer(s) for {project_root}")
        for item in synced:
            print(f"  - {item}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    project_root, bp_root, _manifest = resolve_workspace(args.project, args.root)
    errors: list[str] = []
    warnings: list[str] = []

    memory_path = project_root / "MEMORY.md"
    mem_bytes = 0
    if not memory_path.is_file():
        errors.append(f"[MISSING_MEMORY_FILE] {memory_path} does not exist")
    else:
        mem_raw = memory_path.read_text(encoding="utf-8")
        mem_bytes = len(mem_raw.encode("utf-8"))
        if mem_bytes > MEMORY_MAX_BYTES:
            errors.append(
                f"[MEMORY_SIZE_LIMIT] {memory_path} is {mem_bytes} bytes (max {MEMORY_MAX_BYTES})"
            )
        for sec_num in range(1, 6):
            if not re.search(rf"(?m)^##\s+{sec_num}\.\s+", mem_raw):
                errors.append(
                    f"[MEMORY_SECTION_MISSING] MEMORY.md is missing required section '## {sec_num}. ...'"
                )
        last_ver = extract_last_verified(mem_raw)
        if last_ver is None:
            warnings.append("[MEMORY_TIMESTAMP_MISSING] MEMORY.md is missing `last_verified: YYYY-MM-DD`")
        else:
            age_days = (date.today() - last_ver).days
            if age_days > args.max_stale_days:
                msg = f"[MEMORY_STALE] MEMORY.md last_verified is {age_days} days old (> {args.max_stale_days}d)"
                if args.fail_on_stale:
                    errors.append(msg)
                else:
                    warnings.append(msg)

    specs_dir = project_root / "docs" / "specs"
    index_path = specs_dir / "INDEX.md"
    indexed_files: set[str] = set()
    if specs_dir.is_dir():
        if not index_path.is_file():
            errors.append(f"[MISSING_SPECS_INDEX] {index_path} does not exist")
        else:
            rows = parse_specs_index(index_path)
            for row in rows:
                fname = row["file"]
                indexed_files.add(fname)
                if row["status"] not in VALID_SPEC_STATUSES:
                    errors.append(
                        f"[INVALID_SPEC_STATUS] {row['spec_id']} has status {row['status']!r}; expected one of {VALID_SPEC_STATUSES}"
                    )
                if not (specs_dir / fname).is_file():
                    errors.append(
                        f"[MISSING_INDEXED_SPEC] {index_path} references missing file docs/specs/{fname}"
                    )
            for disk_md in sorted(specs_dir.glob("*.md")):
                if disk_md.name == "INDEX.md":
                    continue
                if disk_md.name not in indexed_files:
                    errors.append(
                        f"[UNINDEXED_SPEC_FILE] docs/specs/{disk_md.name} is not registered in docs/specs/INDEX.md"
                    )

    if bp_root is not None and not args.skip_blueprint:
        checker = bp_root / "scripts" / "check_blueprint_health.py"
        if not checker.is_file():
            fallback = Path(__file__).resolve().parent / "check_blueprint_health.py"
            checker = fallback if fallback.is_file() else checker
        if checker.is_file():
            res = subprocess.run(
                [sys.executable, str(checker), "--root", str(bp_root), "--json"],
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                check=False,
            )
            if res.returncode != 0:
                try:
                    bp_payload = json.loads(res.stdout)
                    for berr in bp_payload.get("errors", []):
                        errors.append(str(berr))
                except json.JSONDecodeError:
                    errors.append(
                        f"[BLUEPRINT_CHECK_FAILED] check_blueprint_health.py exited {res.returncode}: {res.stderr.strip() or res.stdout.strip()}"
                    )

    ok = len(errors) == 0
    if args.json:
        print(
            json.dumps(
                {
                    "ok": ok,
                    "project_root": str(project_root),
                    "blueprint_root": str(bp_root) if bp_root else None,
                    "memory_bytes": mem_bytes,
                    "indexed_specs_count": len(indexed_files),
                    "warnings": warnings,
                    "errors": errors,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        if errors:
            print(f"Docware memory & spec check FAILED ({len(errors)} issue(s)):")
            for err in errors:
                print(f"  - {err}")
        else:
            print(
                f"Docware memory & spec check PASSED: MEMORY.md ({mem_bytes}/{MEMORY_MAX_BYTES} bytes), {len(indexed_files)} indexed spec(s), 0 errors."
            )
        for warn in warnings:
            print(f"  Warning: {warn}")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Docware Cross-Agent Memory Takeover & Staged-Spec CLI (stdlib-only)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--project", type=Path, default=None, help="Target project root directory.")
        p.add_argument("--root", type=Path, default=None, help="Governing Living Blueprint root directory.")
        p.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")

    def add_entry_args(
        p: argparse.ArgumentParser,
        *,
        fixed_section: str | None = None,
        default_replace: bool = False,
    ) -> None:
        add_common(p)
        p.add_argument("pos_text", nargs="?", default=None, help="Entry text (positional shorthand for --text).")
        if fixed_section is None:
            p.add_argument(
                "--section",
                choices=("focus", "pending", "pitfall", "change"),
                default="change",
                help="Target MEMORY.md section (default: change).",
            )
        else:
            p.set_defaults(section=fixed_section)
        p.add_argument("--text", default=None, help="Fact, ruling, pitfall, or handoff note to record.")
        p.add_argument("--agent", default=None, help="Active host agent identifier (e.g. claude, gemini, codex).")
        p.add_argument("--source", default=None, help="Optional file/test/commit verification anchor.")
        if default_replace:
            p.add_argument("--append", dest="replace", action="store_false", help="Append instead of replacing active focus.")
            p.set_defaults(replace=True)
        else:
            p.add_argument("--replace", action="store_true", help="Replace existing bullets in the target section.")
        p.add_argument("--sync-host", action="store_true", help="Create or refresh host-agent private memory thin pointers.")
        p.add_argument("--no-sync-host", action="store_true", help="Skip refreshing existing host-agent memory pointers.")
        p.add_argument("--home", type=Path, default=None, help="Override HOME directory for host pointer sync.")

    p_init = sub.add_parser("init", help="Initialize MEMORY.md and docs/specs/INDEX.md.")
    add_common(p_init)
    p_init.add_argument("--name", default=None, help="Human-readable project name.")
    p_init.add_argument("--lang", choices=("en", "zh"), default=None, help="Template language (en or zh).")
    p_init.add_argument("--memory-only", action="store_true", help="Initialize root MEMORY.md only, creating docs/specs/ lazily on first spec.")
    p_init.add_argument("--sync-host", action="store_true", help="Also write thin pointers into detected host-agent private memory folders.")
    p_init.add_argument("--home", type=Path, default=None, help="Override HOME directory for --sync-host.")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing MEMORY.md and docs/specs/INDEX.md.")

    for boot_alias in ("boot", "status"):
        p_boot = sub.add_parser(boot_alias, help="Read Turn-1 hot memory, active specs, and staleness status.")
        add_common(p_boot)
        p_boot.add_argument("--sync-host", action="store_true", help="Refresh host-agent private memory thin pointers.")
        p_boot.add_argument("--home", type=Path, default=None, help="Override HOME directory for --sync-host.")

    p_rem = sub.add_parser("remember", help="Write-through an entry into MEMORY.md with 8 KB auto-rotation.")
    add_entry_args(p_rem, fixed_section=None)

    p_note = sub.add_parser("note", help="Shorthand: record a pitfall or invariant in MEMORY.md.")
    add_entry_args(p_note, fixed_section="pitfall")

    p_log = sub.add_parser("log", help="Shorthand: record a session handoff change in MEMORY.md.")
    add_entry_args(p_log, fixed_section="change")

    p_focus = sub.add_parser("focus", help="Shorthand: update the active engineering focus in MEMORY.md.")
    add_entry_args(p_focus, fixed_section="focus", default_replace=True)

    p_pending = sub.add_parser("pending", help="Shorthand: record a pending ruling or blocker in MEMORY.md.")
    add_entry_args(p_pending, fixed_section="pending")

    p_spec = sub.add_parser("spec", help="Manage staged task specifications under docs/specs/.")
    spec_sub = p_spec.add_subparsers(dest="spec_action", required=True)

    p_sc = spec_sub.add_parser("create", help="Create a staged task spec and register it in docs/specs/INDEX.md.")
    add_common(p_sc)
    p_sc.add_argument("pos_title", nargs="?", default=None, help="Spec title (positional shorthand for --title).")
    p_sc.add_argument("--title", default=None, help="Human-readable spec title.")
    p_sc.add_argument("--slug", default=None, help="Optional filename slug.")
    p_sc.add_argument("--date", default=None, help="Optional YYYYMMDD prefix (defaults to today).")
    p_sc.add_argument(
        "--status",
        choices=VALID_SPEC_STATUSES,
        default="in_progress",
        help="Initial spec lifecycle state (default: in_progress).",
    )
    p_sc.add_argument("--summary", default="", help="Initial context summary paragraph.")
    p_sc.add_argument("--force", action="store_true", help="Overwrite if target spec file already exists.")

    p_ss = spec_sub.add_parser("set-status", help="Transition a staged spec status (draft -> in_progress -> verified -> folded).")
    add_common(p_ss)
    p_ss.add_argument("pos_file", nargs="?", default=None, help="Spec ID or filename.")
    p_ss.add_argument("pos_status", nargs="?", choices=VALID_SPEC_STATUSES, default=None, help="New spec status.")
    p_ss.add_argument("--file", default=None, help="Spec ID or filename under docs/specs/.")
    p_ss.add_argument("--status", choices=VALID_SPEC_STATUSES, default=None, help="New spec status.")

    p_sd = spec_sub.add_parser("done", help="Shorthand: mark a staged spec as verified.")
    add_common(p_sd)
    p_sd.add_argument("pos_file", nargs="?", default=None, help="Spec ID or filename.")
    p_sd.add_argument("--file", default=None, help="Spec ID or filename under docs/specs/.")

    p_sf = spec_sub.add_parser("fold", help="Shorthand: mark a staged spec as folded into the Blueprint.")
    add_common(p_sf)
    p_sf.add_argument("pos_file", nargs="?", default=None, help="Spec ID or filename.")
    p_sf.add_argument("--file", default=None, help="Spec ID or filename under docs/specs/.")

    p_sl = spec_sub.add_parser("list", help="List staged specs registered in docs/specs/INDEX.md.")
    add_common(p_sl)
    p_sl.add_argument("--status", choices=VALID_SPEC_STATUSES, default=None, help="Filter by spec status.")

    p_sync = sub.add_parser("sync-host", help="Sync thin write-through pointers to detected host-agent memory directories.")
    add_common(p_sync)
    p_sync.add_argument("--home", type=Path, default=None, help="Override HOME directory.")

    p_chk = sub.add_parser("check", help="Validate MEMORY.md cap/schema, docs/specs/INDEX.md parity, and Blueprint health.")
    add_common(p_chk)
    p_chk.add_argument("--skip-blueprint", action="store_true", help="Check only MEMORY.md and docs/specs/ without running check_blueprint_health.py.")
    p_chk.add_argument("--max-stale-days", type=int, default=DEFAULT_STALE_DAYS, help="Staleness warning threshold in days (default: 14).")
    p_chk.add_argument("--fail-on-stale", action="store_true", help="Treat stale MEMORY.md timestamp as an error instead of a warning.")

    return parser


KNOWN_SPEC_ACTIONS = {"create", "set-status", "done", "fold", "list"}


def normalize_argv(raw_argv: list[str]) -> list[str]:
    if not raw_argv:
        return ["boot"]
    first = raw_argv[0]
    if first in ("-h", "--help"):
        return raw_argv
    if first.startswith("-"):
        return ["boot", *raw_argv]
    if first == "spec":
        if len(raw_argv) == 1:
            return ["spec", "list"]
        second = raw_argv[1]
        if second not in KNOWN_SPEC_ACTIONS and second not in ("-h", "--help"):
            return ["spec", "create", *raw_argv[1:]]
    return raw_argv


def main(argv: list[str] | None = None) -> int:
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8")
            except Exception:
                pass
    effective_argv = normalize_argv(list(sys.argv[1:] if argv is None else argv))
    parser = build_parser()
    args = parser.parse_args(effective_argv)
    dispatch = {
        "init": cmd_init,
        "boot": cmd_boot,
        "status": cmd_boot,
        "remember": cmd_remember,
        "note": cmd_remember,
        "log": cmd_remember,
        "focus": cmd_remember,
        "pending": cmd_remember,
        "spec": cmd_spec,
        "sync-host": cmd_sync_host,
        "check": cmd_check,
    }
    return dispatch[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
