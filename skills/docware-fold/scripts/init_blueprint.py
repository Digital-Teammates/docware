#!/usr/bin/env python3
"""Zero-dependency initializer and script upgrader for a 4-Layer Living Blueprint (`standalone` or `embedded`)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

BUNDLED_CHECKER_VERSION = "1.5.0"
SCRIPTS_STATE_FILENAME = ".docware-scripts.json"
BUNDLED_SCRIPT_NAMES = (
    "check_blueprint_health.py",
    "install_gates.py",
    "record_receipt.py",
    "manage_memory.py",
    "docware_cli.py",
)


def parse_semver(version_str: str) -> tuple[int, int, int] | None:
    m = re.match(r"^\s*(\d+)\.(\d+)(?:\.(\d+))?\s*$", str(version_str))
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_scripts_state(scripts_dir: Path) -> dict[str, str]:
    state_path = scripts_dir / SCRIPTS_STATE_FILENAME
    if not state_path.is_file():
        return {}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    raw_map = data.get("scripts_sha256") if isinstance(data, dict) else None
    if not isinstance(raw_map, dict):
        return {}
    return {
        str(k): str(v)
        for k, v in raw_map.items()
        if isinstance(k, str) and isinstance(v, str)
    }


def write_scripts_state(scripts_dir: Path, scripts_sha256: dict[str, str]) -> None:
    state_path = scripts_dir / SCRIPTS_STATE_FILENAME
    payload = {
        "schema_version": "1.0",
        "docware_version": BUNDLED_CHECKER_VERSION,
        "scripts_sha256": dict(sorted(scripts_sha256.items())),
    }
    state_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def resolve_layer99_archive_dir(
    blueprint_root: Path, existing_manifest: dict | None = None
) -> Path:
    zh_dir = blueprint_root / "99-历史归档与过程留痕"
    en_dir = blueprint_root / "99-historical-archive"
    if zh_dir.is_dir():
        return zh_dir
    if en_dir.is_dir():
        return en_dir
    lang = str((existing_manifest or {}).get("language", "")).strip().lower()
    return en_dir if lang.startswith("en") else zh_dir


def build_manifest(
    *,
    project_name: str,
    topology: str,
    lang: str,
    collaboration_mode: str,
    managed_repos: list[str],
    require_smoke_gate: bool,
) -> dict:
    repos_cfg = []
    if topology == "embedded":
        repos_cfg.append(
            {
                "id": "main",
                "path": "..",
                "role": "monolith",
                "thin_pointers": ["AGENTS.md"],
                "gates": [],
            }
        )
    else:
        for idx, rel_path in enumerate(managed_repos):
            repo_id = Path(rel_path).name or f"repo-{idx + 1}"
            repos_cfg.append(
                {
                    "id": repo_id,
                    "path": rel_path,
                    "role": "producer" if idx == 0 else "consumer",
                    "thin_pointers": ["AGENTS.md"],
                    "gates": [],
                }
            )

    glossary_rel = (
        "01-活态产品终态书/99-全局自然术语字典.md"
        if lang == "zh"
        else "01-end-state-spec/99-glossary.md"
    )
    return {
        "schema_version": "1.3",
        "checker_min_version": BUNDLED_CHECKER_VERSION,
        "enforce_contract_map": True,
        "paths": {
            "contract_map_file": (
                "03-确定性契约与验收标尺/contract-map.json"
                if lang == "zh" else "03-contract-baseline/contract-map.json"
            ),
            "reconciliation_file": (
                "04-实时构建状态快照/reconciliation.json"
                if lang == "zh" else "04-build-snapshot/reconciliation.json"
            ),
        },
        "boot_path_patterns": ["**/schema.sql", "**/init_db*", "**/bootstrap*.sql"],
        "boot_path_exclude_globs": [
            "**/migrations/**", "**/alembic/**", "**/prisma/migrations/**", "**/versions/**"
        ],
        "gate_timeout_seconds": 600,
        "project_name": project_name,
        "collaboration_mode": collaboration_mode,
        "topology": topology,
        "language": lang,
        "require_baseline_smoke_gate": require_smoke_gate,
        "managed_repos": repos_cfg,
        "guardrails": {
            "forbidden_terms": [],
            "exempt_files": [glossary_rel],
            "line_limits": {
                "overview": 150,
                "snapshot_board": 100,
                "default_max": 400,
                "thin_pointer_max": 30,
            },
            "acceptance_id_prefix": "AC-",
            "enforce_one_way_door_approval": True,
            "one_way_door_patterns": [
                "migrations/",
                "alembic/",
                "prisma/migrations",
                "DROP TABLE",
                "ALTER TABLE",
                "auth/",
                "security/",
            ],
        },
    }


def scaffold_zh(root: Path, project_name: str, today: str, require_smoke: bool) -> dict[str, str]:
    mig_row = (
        "| **MIG-00** | 存量代码缺少自动化测试门禁 | 为核心入口补齐最小特征保护冒烟测试并跑绿 | **阻塞前置中**（封存前禁止派发功能重构卡） |"
        if require_smoke
        else "| **MIG-01** | 初始母版脚手架已就绪 | 录入首轮核心业务终态与契约 | **待填充** |"
    )
    return {
        "AGENTS.md": (
            f"# {project_name} 四层唯一活态工程蓝图规约\n\n"
            "代码是运行产物，描述才是软件定义。Living Blueprint 承载规范意图与工程契约，代码承载当前运行实现，测试与验收证据证明两者一致。\n\n"
            "1. **唯一规范知识源**：本目录是定义软件意图与契约的唯一规范知识源。开工前必读 `04-实时构建状态快照/00-当前断点与待拍板看板.md` 与关联的第一层、第三层章节；除非人类显式要求考古溯源，常规任务严禁遍历、打开、读取或引用 `99-历史归档与过程留痕/` 下的任何归档文件。\n"
            "2. **原地无痕折叠**：需求变更必须在 `01-活态产品终态书/` 原地覆写最新业务终态，严禁新建增量补丁文档，严禁在第一层残留过渡词或任何底层代码、表名符号。\n"
            "3. **否决留痕与契约同步**：被推翻的方案记入 `02-认知演进与避坑账本/`；状态机、接口与验收判据同步至 `03-确定性契约与验收标尺/`。\n"
            "4. **收工必过物理门禁**：结束任务前必须刷新 `04-实时构建状态快照/` 并运行 `python3 scripts/check_blueprint_health.py` 确保退出码为 `0`。\n"
        ),
        "01-活态产品终态书/00-产品全景与核心原则.md": (
            f"# {project_name} 产品全景与核心原则\n\n"
            "## 1. 产品定位与核心目标\n"
            f"- **核心使命**：在此用纯自然语言阐述 {project_name} 解决的核心业务问题、目标用户与交付价值。\n"
            "- **业务不变量**：列出任何迭代均不可违背的业务与安全红线。\n\n"
            "## 2. 核心角色与业务闭环\n"
            "- **参与角色**：定义各业务主体的职责边界与权限范围。\n"
            "- **主干流程**：用不含任何底层实现细节的业务语言描述端到端闭环。\n"
        ),
        "01-活态产品终态书/99-全局自然术语字典.md": (
            f"# {project_name} 全局自然术语字典\n\n"
            "| 标准术语 | 精确业务含义 | 禁用旧词/生造词（巡检拦截） |\n"
            "| :--- | :--- | :--- |\n"
            "| **示例标准词** | 在此定义唯一准确的自然业务语义 | — |\n"
        ),
        "02-认知演进与避坑账本/00-重大取舍与否决方案录.md": (
            "# 重大取舍与否决方案录\n\n"
            "| 决策主题 | 现行采纳方向 | 明确否决的备选方案 | 否决核心原因（防后人重踩） |\n"
            "| :--- | :--- | :--- | :--- |\n"
            "| **软件描述治理** | 四层活态蓝图原地折叠 | 堆砌多份增量需求补丁与交接文档 | 多会话并行读取新旧文档必然引发业务规则脑裂 |\n"
        ),
        "02-认知演进与避坑账本/01-实战踩坑与体验红线.md": (
            "# 实战踩坑与体验红线\n\n"
            "- **红线 1**：第一层业务终态书面向产品定义与决策沟通，绝不混入代码片段、函数名或数据库表结构。\n"
            "- **红线 2**：触碰高回退成本的单向门变更前，必须显式列出风险清单由负责人批准并记入第四层后方可施工。\n"
        ),
        "03-确定性契约与验收标尺/00-技术选型与运行环境基线.md": (
            "# 技术选型与运行环境基线\n\n"
            "## 1. 仓库拓扑与技术栈\n"
            "- 记录受管代码仓、运行时版本、依赖管理与本地启动方式（更换实现技术栈时仅替换本文件）。\n\n"
            "## 2. 强制验证门禁命令\n"
            "- 蓝图健康巡检：`python3 scripts/check_blueprint_health.py`\n"
            "- 物理提交与 CI 门禁安装：`python3 scripts/install_gates.py`\n"
        ),
        "03-确定性契约与验收标尺/01-视觉风格与通用交互基线.md": (
            "# 视觉风格与通用交互基线\n\n"
            "- 定义色彩排版、导航骨架、表格分页与空态/加载/错误反馈的一致性交互契约。\n"
        ),
        "03-确定性契约与验收标尺/03-业务对象、状态机与唯一接口契约.md": (
            "# 业务对象、状态机与唯一接口契约\n\n"
            "## 1. 核心领域对象与概念反例边界表\n"
            "| 领域对象 | 唯一标识 | 核心职责与不变量 | 易混反例边界（绝不塞入什么） |\n"
            "| :--- | :--- | :--- | :--- |\n"
            "| **核心实体** | `entity_id` | 描述确定性职责边界 | 描述明确排除的职责 |\n\n"
            "## 2. 状态机与对外接口契约\n"
            "- 在此维护状态跃迁规则与唯一权威请求/响应契约。\n"
        ),
        "03-确定性契约与验收标尺/04-端到端验收判据矩阵.md": (
            "# 端到端验收判据矩阵\n\n"
            "| 判据编号 | 业务场景 | 给定前置条件 | 执行动作 | 预期确定性结果 |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            "| **AC-01** | 蓝图基线健康门禁 | 初始化四层活态蓝图 | 运行蓝图健康巡检脚本 | 零违规项，退出状态码为 `0` |\n"
        ),
        "04-实时构建状态快照/00-当前断点与待拍板看板.md": (
            "# 当前断点与待拍板看板（上限 100 行，每次收工原地刷新）\n\n"
            "## 1. 蓝图与工程整体对齐概览\n"
            f"- **蓝图基线日期**：`{today}`\n"
            "- **验收判据状态**：共 `1` 组主干判据（`AC-01`），已封存 `1` 组\n\n"
            "## 2. 当前施工与续跑焦点\n"
            "1. 按 `02-在途结构演进与退役清单.md` 推进首轮业务规则折叠或存量代码对齐。\n\n"
            "## 3. 待拍板事项\n"
            "- 当前阻塞拍板项：无。\n\n"
            "## 4. 最近 5 次蓝图折叠记录\n"
            f"- `[{today}]` 初始化 {project_name} 四层活态蓝图基线并通过健康巡检门禁。\n"
        ),
        "04-实时构建状态快照/01-验收封存对齐表.md": (
            "# 验收封存对齐表\n\n"
            "| 判据编号 | 能力域摘要 | 当前状态 | 自动化验证与实测证据锚点 |\n"
            "| :--- | :--- | :--- | :--- |\n"
            "| **AC-01** | 蓝图基线健康门禁 | **已封存** | `python3 scripts/check_blueprint_health.py` 退出码 `0` |\n"
        ),
        "04-实时构建状态快照/02-在途结构演进与退役清单.md": (
            "# 在途结构演进与退役清单\n\n"
            "| 演进编号 | 现状差距 | 目标终态 | 当前状态与验收标准 |\n"
            "| :--- | :--- | :--- | :--- |\n"
            f"{mig_row}\n"
        ),
        "99-历史归档与过程留痕/README.md": (
            "# 历史归档与过程留痕（只读封存区）\n\n"
            "本目录仅用于无损封存已退役的历史文档、阶段交接单与旧版导读备份。除非人类显式要求历史考古溯源，任何 Agent 在常规需求、规划、施工与折叠任务中严禁遍历、打开、读取或引用本目录下的任何文件。\n"
        ),
    }


def scaffold_en(root: Path, project_name: str, today: str, require_smoke: bool) -> dict[str, str]:
    mig_row = (
        "| **MIG-00** | Inherited repository lacks runnable verification gates | Pin characterization smoke tests on critical entrypoints | **BLOCKING** (must seal before functional refactors) |"
        if require_smoke
        else "| **MIG-01** | Initial 4-layer Living Blueprint scaffolded | Fold initial product rules and contracts | **OPEN** |"
    )
    return {
        "AGENTS.md": (
            f"# {project_name} Living Blueprint Protocol\n\n"
            "Software is defined in language. Code is its runtime output.\n\n"
            "1. **Single Source of Truth**: This blueprint is the sole authoritative natural-language definition of product behavior and contracts. Read `04-build-snapshot/00-current-focus-board.md` plus relevant Layer 1 and Layer 3 chapters first; during normal work, never list, open, read, or cite any file under `99-historical-archive/` unless the human explicitly asks for historical archive archaeology.\n"
            "2. **In-Place Folding**: Rewrite `01-end-state-spec/` in place when rulings change. Never add supplemental patch files, transitional markers, or raw code/SQL symbols to Layer 1.\n"
            "3. **Decision & Contract Sync**: Record rejected options in `02-decision-ledger/` and keep schemas, state machines, and `AC-xx` criteria synchronized in `03-contract-baseline/`.\n"
            "4. **Mandatory Health Gate**: Refresh `04-build-snapshot/` and pass `python3 scripts/check_blueprint_health.py` (`exit 0`) before finishing.\n"
        ),
        "01-end-state-spec/00-product-overview.md": (
            f"# {project_name} Product Overview & Core Principles\n\n"
            "## 1. Mission & Business Invariants\n"
            f"- **Core Mission**: State in plain business language what {project_name} solves and for whom.\n"
            "- **Non-Negotiable Invariants**: List business and safety rules that always hold.\n\n"
            "## 2. Actors & End-to-End Loop\n"
            "- **Actors**: Define role boundaries and authority.\n"
            "- **Primary Workflow**: Describe the user-visible lifecycle free of implementation symbols.\n"
        ),
        "01-end-state-spec/99-glossary.md": (
            f"# {project_name} Canonical Glossary\n\n"
            "| Canonical Term | Business Definition | Forbidden Legacy Terms (Linter Blocked) |\n"
            "| :--- | :--- | :--- |\n"
            "| **Core Entity** | Replace with domain-specific canonical terms | - |\n"
        ),
        "02-decision-ledger/00-rejected-alternatives.md": (
            "# Major Trade-Offs & Rejected Alternatives\n\n"
            "| Topic | Adopted Direction | Rejected Alternative | Why It Was Rejected |\n"
            "| :--- | :--- | :--- | :--- |\n"
            "| **Software Definition Governance** | Four-layer in-place Living Blueprint | Incremental PRD patch files and handoff logs | Parallel agents reading mixed doc generations suffer severe split-brain |\n"
        ),
        "02-decision-ledger/01-experiential-red-lines.md": (
            "# Experiential Pitfalls & Red Lines\n\n"
            "- **Red Line 1**: Keep Layer 1 completely free of code snippets, function identifiers, and SQL table names.\n"
            "- **Red Line 2**: Halt on One-Way Door changes until a human owner explicitly approves enumerated risks in Layer 4.\n"
        ),
        "03-contract-baseline/00-tech-stack-and-runtime.md": (
            "# Tech Stack & Runtime Baseline\n\n"
            "## 1. Repository Topology & Stack\n"
            "- Document managed repositories, runtime versions, and local startup commands (replace only this file when porting to a new stack).\n\n"
            "## 2. Mandatory Verification Gates\n"
            "- Blueprint Health Gate: `python3 scripts/check_blueprint_health.py`\n"
            "- Physical Git & CI Gate Installer: `python3 scripts/install_gates.py`\n"
        ),
        "03-contract-baseline/01-ux-and-interaction-baseline.md": (
            "# Visual & Interaction Baseline\n\n"
            "- Define layout hierarchy, navigation quotas, pagination defaults, and loading/empty/error feedback states.\n"
        ),
        "03-contract-baseline/03-domain-state-and-api-contracts.md": (
            "# Domain Objects, State Machines & Canonical Interfaces\n\n"
            "## 1. Domain Object & Anti-Example Boundary Table\n"
            "| Domain Object | Identity | Core Invariants | Anti-Example Boundary (What Never Goes Here) |\n"
            "| :--- | :--- | :--- | :--- |\n"
            "| **SampleObject** | `sample_id` | Deterministic responsibility | Explicitly excluded concerns |\n\n"
            "## 2. Lifecycle State Machine & API Schemas\n"
            "- Specify deterministic transitions, error codes, and strict request/response schemas.\n"
        ),
        "03-contract-baseline/04-acceptance-criteria-matrix.md": (
            "# End-to-End Acceptance Criteria Matrix\n\n"
            "| ID | Scenario | Given | When | Then |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            "| **AC-01** | Blueprint Baseline Health Gate | A scaffolded 4-layer Living Blueprint | Running `check_blueprint_health.py` | Exits `0` with zero violations |\n"
        ),
        "04-build-snapshot/00-current-focus-board.md": (
            "# Current Focus & Pending Rulings Board (Max 100 Lines)\n\n"
            "## 1. Alignment Summary\n"
            f"- **Baseline Date**: `{today}`\n"
            "- **Acceptance Criteria**: `1` total (`AC-01`), `1` sealed\n\n"
            "## 2. Current Execution Focus\n"
            "1. Execute active items in `02-active-migrations.md`.\n\n"
            "## 3. Pending Human Rulings\n"
            "- None.\n\n"
            "## 4. Recent 5 Blueprint Folds\n"
            f"- `[{today}]` Initialized {project_name} 4-layer Living Blueprint baseline.\n"
        ),
        "04-build-snapshot/01-acceptance-seal-table.md": (
            "# Acceptance Seal Alignment Table\n\n"
            "| ID | Capability Summary | Status | Automated Verification Evidence |\n"
            "| :--- | :--- | :--- | :--- |\n"
            "| **AC-01** | Blueprint Baseline Health Gate | **SEALED** | `python3 scripts/check_blueprint_health.py` exited `0` |\n"
        ),
        "04-build-snapshot/02-active-migrations.md": (
            "# Active Structural Migrations & Deprecations\n\n"
            "| Card ID | Current Gap | Target Baseline | Status & Exit Criteria |\n"
            "| :--- | :--- | :--- | :--- |\n"
            f"{mig_row}\n"
        ),
        "99-historical-archive/README.md": (
            "# Historical Archive (Read-Only Vault)\n\n"
            "Stores retired process notes, legacy PRDs, and pre-migration steering backups for archaeological traceability only. During normal work, agents must never list, open, read, or cite files here unless the human explicitly asks for historical archive archaeology.\n"
        ),
    }


DOCWARE_BLOCK_START = "<!-- BEGIN DOCWARE MANAGED INSTRUCTIONS -->"
DOCWARE_BLOCK_END = "<!-- END DOCWARE MANAGED INSTRUCTIONS -->"


def preserve_docware_managed_block(existing: str, generated_pointer: str) -> str:
    """Keep the installer-owned AGENTS.md workflow block when switching to a thin pointer."""
    start_count = existing.count(DOCWARE_BLOCK_START)
    end_count = existing.count(DOCWARE_BLOCK_END)
    if start_count != end_count or start_count > 1:
        raise ValueError("Existing AGENTS.md contains inconsistent Docware managed markers.")
    if start_count == 0:
        return generated_pointer
    start = existing.index(DOCWARE_BLOCK_START)
    end = existing.index(DOCWARE_BLOCK_END, start + len(DOCWARE_BLOCK_START))
    managed_block = existing[start : end + len(DOCWARE_BLOCK_END)]
    return generated_pointer.rstrip() + "\n\n" + managed_block + "\n"


def build_thin_pointer(blueprint_rel_path: str, lang: str) -> str:
    if lang == "zh":
        return (
            "# 活态工程蓝图与跨 Agent 记忆薄指针\n"
            "开工必读根 `MEMORY.md`（热记忆写穿主源，禁止仅写宿主私有记忆）与 `docs/specs/INDEX.md`（在途任务规格，无需每轮折入蓝图）。\n"
            f"项目唯一软件定义真源：`{blueprint_rel_path}`。按需读取 manifest 与相关第一/三/四层章节；常规任务严禁遍历、打开或读取 `99-*` 历史归档文件。\n"
            f"收工通过 `python3 {blueprint_rel_path}/scripts/manage_memory.py remember` 更新记忆；业务或契约变更须回写蓝图，并执行 `python3 {blueprint_rel_path}/scripts/check_blueprint_health.py`。\n"
        )
    return (
        "# Living Blueprint & Cross-Agent Memory Thin Pointer\n"
        "Read root `MEMORY.md` first (write-through shared hot memory; never silo facts in private host memory) and `docs/specs/INDEX.md` (staged task specs without every-turn Blueprint folding).\n"
        f"Project source of truth: `{blueprint_rel_path}`. Read manifest, Layer 4 queue, and relevant Layer 1/3 sections; never list, open, or read `99-*` archive files during normal tasks.\n"
        f"Persist handoffs via `python3 {blueprint_rel_path}/scripts/manage_memory.py remember`; fold approved business or contract changes back and run `python3 {blueprint_rel_path}/scripts/check_blueprint_health.py`.\n"
    )


def _require_bundled_script_sources(scripts_src_dir: Path | None = None) -> dict[str, Path]:
    """Verify every required bundled script exists and is non-empty before mutating target Blueprint files."""
    src_dir = (scripts_src_dir or Path(__file__).resolve().parent).resolve()
    missing: list[str] = []
    resolved: dict[str, Path] = {}
    for bundled_name in BUNDLED_SCRIPT_NAMES:
        src_file = src_dir / bundled_name
        if not src_file.is_file() or src_file.stat().st_size == 0:
            missing.append(str(src_file))
        else:
            resolved[bundled_name] = src_file
    if missing:
        raise FileNotFoundError(
            f"[MISSING_BUNDLED_SCRIPT] Required bundled script(s) missing or empty: {', '.join(missing)}; aborting without modifying Blueprint files."
        )
    return resolved


def copy_bundled_scripts(root: Path) -> Path:
    verified_sources = _require_bundled_script_sources()
    scripts_dst_dir = root / "scripts"
    scripts_dst_dir.mkdir(parents=True, exist_ok=True)
    recorded_hashes: dict[str, str] = {}
    for bundled_name, src_file in verified_sources.items():
        dst_file = scripts_dst_dir / bundled_name
        shutil.copy2(src_file, dst_file)
        recorded_hashes[bundled_name] = compute_file_sha256(dst_file)
    write_scripts_state(scripts_dst_dir, recorded_hashes)
    return scripts_dst_dir


def _archive_modified_script(backup_dir: Path, dst_file: Path) -> Path:
    """Archive a locally customized script under Layer 99 with UTC timestamp + SHA-256 prefix without clobbering prior edits."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    dst_sha = compute_file_sha256(dst_file)
    short_sha = dst_sha[:12]
    stem = dst_file.stem
    suffix = dst_file.suffix
    for existing in sorted(backup_dir.glob(f"{stem}.*-{short_sha}{suffix}")):
        if existing.is_file() and compute_file_sha256(existing) == dst_sha:
            return existing
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    candidate = backup_dir / f"{stem}.{ts}-{short_sha}{suffix}"
    counter = 1
    while candidate.exists():
        candidate = backup_dir / f"{stem}.{ts}-{counter}-{short_sha}{suffix}"
        counter += 1
    shutil.copy2(dst_file, candidate)
    return candidate


def upgrade_bundled_scripts(
    root: Path, existing_manifest: dict, *, force: bool = False
) -> tuple[Path, list[Path]]:
    """Upgrade bundled scripts safely, protecting locally customized scripts unless --force backs them up to Layer 99."""
    verified_sources = _require_bundled_script_sources()
    scripts_dst_dir = root / "scripts"
    recorded_map = load_scripts_state(scripts_dst_dir)

    plan: list[tuple[str, Path, Path, str, bool]] = []
    for bundled_name, src_file in verified_sources.items():
        src_sha = compute_file_sha256(src_file)
        dst_file = scripts_dst_dir / bundled_name
        is_locally_modified = False
        if dst_file.is_file():
            dst_sha = compute_file_sha256(dst_file)
            recorded_sha = recorded_map.get(bundled_name)
            if dst_sha != src_sha and (recorded_sha is None or dst_sha != recorded_sha):
                is_locally_modified = True
                if not force:
                    raise ValueError(
                        f"[USER_MODIFIED_BUNDLED_SCRIPT] {dst_file} has local modifications (or unrecorded baseline); pass --force to back up to Layer 99 and overwrite."
                    )
        plan.append((bundled_name, src_file, dst_file, src_sha, is_locally_modified))

    scripts_dst_dir.mkdir(parents=True, exist_ok=True)
    backups: list[Path] = []
    new_hashes: dict[str, str] = {}
    layer99_dir = resolve_layer99_archive_dir(root, existing_manifest)
    for bundled_name, src_file, dst_file, src_sha, is_locally_modified in plan:
        if is_locally_modified and dst_file.is_file():
            backup_dir = layer99_dir / "pre-upgrade-scripts"
            backup_file = _archive_modified_script(backup_dir, dst_file)
            backups.append(backup_file)
        if not dst_file.is_file() or compute_file_sha256(dst_file) != src_sha:
            shutil.copy2(src_file, dst_file)
        new_hashes[bundled_name] = src_sha

    write_scripts_state(scripts_dst_dir, new_hashes)
    return scripts_dst_dir, backups


def run_install_gates(
    scripts_dst_dir: Path, root: Path, *, force: bool = False, run_gates: bool = False
) -> int:
    gates_script = scripts_dst_dir / "install_gates.py"
    cmd = [sys.executable, str(gates_script), "--root", str(root)]
    if force:
        cmd.append("--force")
    if run_gates:
        cmd.append("--run-gates")
    gate_res = subprocess.run(
        cmd,
        text=True,
        capture_output=True,
        check=False,
    )
    if gate_res.returncode != 0:
        detail = gate_res.stderr.strip() or gate_res.stdout.strip()
        if detail:
            print(detail, file=sys.stderr)
    return gate_res.returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Initialize a 4-Layer Living Blueprint or upgrade its bundled helper scripts."
    )
    parser.add_argument("--root", type=Path, required=True, help="Target blueprint root directory.")
    parser.add_argument(
        "--topology",
        choices=("standalone", "embedded"),
        default="standalone",
        help="standalone (sibling multi-repo blueprint) or embedded (./blueprint inside a single repo).",
    )
    parser.add_argument("--lang", choices=("en", "zh"), default="zh", help="Template language.")
    parser.add_argument("--name", default="Project", help="Human-readable project name.")
    parser.add_argument(
        "--collaboration-mode",
        choices=("solo", "team"),
        default="solo",
        help="Default collaboration workflow mode recorded in blueprint.manifest.json (default: solo).",
    )
    parser.add_argument(
        "--managed-repo",
        action="append",
        default=[],
        help="Relative path from blueprint root to a managed code repository (repeatable).",
    )
    parser.add_argument(
        "--require-smoke-gate",
        action="store_true",
        help="Prepend blocking MIG-00 Baseline Smoke Card for untested legacy takeovers.",
    )
    parser.add_argument(
        "--write-thin-pointers",
        action="store_true",
        help="Write <=30-line AGENTS.md thin pointer and scaffold MEMORY.md + docs/specs/INDEX.md in managed repositories.",
    )
    parser.add_argument(
        "--init-memory",
        action="store_true",
        help="Scaffold MEMORY.md and docs/specs/INDEX.md in managed repositories without overwriting existing memory files.",
    )
    parser.add_argument(
        "--install-gates",
        action="store_true",
        help="Install or refresh physical Git pre-commit hooks and GitHub Actions CI gate workflows across Blueprint and managed repositories.",
    )
    parser.add_argument(
        "--run-gates",
        action="store_true",
        help="Append --run-gates to generated pre-commit and CI invocations (requires --install-gates).",
    )
    parser.add_argument(
        "--upgrade-scripts",
        action="store_true",
        help="Upgrade bundled check_blueprint_health.py, install_gates.py, record_receipt.py, and manage_memory.py without touching Layer 1-4 documents.",
    )
    parser.add_argument("--force", action="store_true", help="Overwrite existing blueprint files or back up and overwrite locally modified bundled scripts.")
    args = parser.parse_args(argv)
    if args.run_gates and not args.install_gates:
        parser.error("--run-gates requires --install-gates")

    root = args.root.resolve()
    manifest_path = root / "blueprint.manifest.json"

    if args.upgrade_scripts:
        if not manifest_path.is_file():
            print(
                f"Error: Cannot --upgrade-scripts because {manifest_path} does not exist. Initialize the Blueprint first.",
                file=sys.stderr,
            )
            return 2
        existing_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        try:
            scripts_dst_dir, backups = upgrade_bundled_scripts(
                root, existing_manifest, force=args.force
            )
        except FileNotFoundError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        for backup_file in backups:
            print(f"Backed up locally modified script to {backup_file}")
        current_min = parse_semver(str(existing_manifest.get("checker_min_version", "0.0.0")))
        target_min = parse_semver(BUNDLED_CHECKER_VERSION)
        if target_min is not None and (current_min is None or current_min < target_min):
            existing_manifest["checker_min_version"] = BUNDLED_CHECKER_VERSION
            manifest_path.write_text(
                json.dumps(existing_manifest, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        if args.install_gates:
            print(
                f"[PHASE 1/2] Upgraded bundled Docware scripts and manifest baseline to v{BUNDLED_CHECKER_VERSION} at {root}"
            )
            rc = run_install_gates(scripts_dst_dir, root, force=args.force, run_gates=args.run_gates)
            if rc != 0:
                print(
                    f"Error: [GATE_INSTALL_FAILED] Phase 1 (script upgrade to v{BUNDLED_CHECKER_VERSION}) succeeded, "
                    f"but Phase 2 (Git/CI gate installation) failed with exit {rc}. "
                    f"Resolve the repository gate error above and rerun: python3 {scripts_dst_dir / 'install_gates.py'} --root {root}",
                    file=sys.stderr,
                )
                return rc
            print(f"[PHASE 2/2] Installed or refreshed Git/CI physical gates for {root}")
            return 0
        print(f"Upgraded bundled Docware scripts to v{BUNDLED_CHECKER_VERSION} at {root}")
        return 0

    try:
        _require_bundled_script_sources()
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    root.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()

    manifest = build_manifest(
        project_name=args.name,
        topology=args.topology,
        lang=args.lang,
        collaboration_mode=args.collaboration_mode,
        managed_repos=args.managed_repo,
        require_smoke_gate=args.require_smoke_gate,
    )
    if not manifest_path.exists() or args.force:
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    files = (
        scaffold_zh(root, args.name, today, args.require_smoke_gate)
        if args.lang == "zh"
        else scaffold_en(root, args.name, today, args.require_smoke_gate)
    )
    if args.topology == "embedded":
        files.pop("AGENTS.md", None)

    for rel, content in files.items():
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or args.force:
            dest.write_text(content, encoding="utf-8")

    board_rel = "04-实时构建状态快照/00-当前断点与待拍板看板.md" if manifest["language"] == "zh" else "04-build-snapshot/00-current-focus-board.md"
    drift_board = root / board_rel
    if drift_board.is_file():
        board_text = drift_board.read_text(encoding="utf-8")
        if "DRIFT" not in board_text:
            if manifest["language"] == "zh":
                board_text += (
                    "\n## 5. DRIFT 未决漂移账本\n\n"
                    "| 漂移编号 | 关联契约 | 观察事实 / 冲突 | 当前处置 | 状态 |\n"
                    "| :--- | :--- | :--- | :--- | :--- |\n"
                    "| — | — | 暂无未决漂移 | — | — |\n"
                )
            else:
                board_text += (
                    "\n## 5. DRIFT Unresolved Ledger\n\n"
                    "| Drift ID | Contract | Observed Fact / Conflict | Disposition | Status |\n"
                    "| :--- | :--- | :--- | :--- | :--- |\n"
                    "| — | — | No unresolved drift | — | — |\n"
                )
            drift_board.write_text(board_text, encoding="utf-8")
    generated_json = {
        manifest["paths"]["contract_map_file"]: {
            "schema_version": "1.0", "exclude_globs": [
                "AGENTS.md", "CLAUDE.md", "GEMINI.md", "MEMORY.md",
                ".github/copilot-instructions.md", ".github/workflows/docware-blueprint-gate.yml",
                ".agents/**", ".claude/**", ".cursor/**", ".windsurf/**", ".cline/**",
                ".roo/**", ".continue/**", ".goose/**", ".kiro/**", ".openhands/**",
                ".trae/**", ".codebuddy/**", ".workbuddy-ai/**", ".qoder/**", ".lingma/**",
                ".qwen/**", ".iflow/**", ".codeartsdoer/**", ".dsh/**", ".comate/**",
                ".github/skills/**", "docs/memory/**", "docs/specs/**",
            ], "contracts": []
        },
        manifest["paths"]["reconciliation_file"]: {
            "schema_version": "1.0", "receipts": []
        },
    }
    for rel, payload in generated_json.items():
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or args.force:
            dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    scripts_dst_dir = copy_bundled_scripts(root)

    if args.write_thin_pointers or args.init_memory:
        archive_dir = root / (
            "99-历史归档与过程留痕/pre-blueprint-pointers"
            if args.lang == "zh"
            else "99-historical-archive/pre-blueprint-pointers"
        )
        manage_mem_script = scripts_dst_dir / "manage_memory.py"
        for repo in manifest.get("managed_repos", []):
            repo_root = (root / repo["path"]).resolve()
            if not repo_root.is_dir():
                continue
            try:
                rel_to_bp = Path(os.path.relpath(root, repo_root)).as_posix()
            except ValueError:
                rel_to_bp = str(root)
            if args.write_thin_pointers:
                for ptr_name in repo.get("thin_pointers", ["AGENTS.md"]):
                    ptr_file = repo_root / ptr_name
                    if ptr_file.is_file():
                        archive_dir.mkdir(parents=True, exist_ok=True)
                        backup_file = archive_dir / f"{repo['id']}__{Path(ptr_name).name}"
                        if not backup_file.exists():
                            shutil.copy2(ptr_file, backup_file)
                    pointer_content = build_thin_pointer(rel_to_bp, args.lang)
                    if ptr_file.is_file():
                        existing_pointer = ptr_file.read_text(encoding="utf-8")
                        pointer_content = preserve_docware_managed_block(
                            existing_pointer,
                            pointer_content,
                        )
                    ptr_file.write_text(pointer_content, encoding="utf-8")
            init_mem_cmd = [
                sys.executable,
                str(manage_mem_script),
                "init",
                "--project",
                str(repo_root),
                "--root",
                str(root),
                "--name",
                args.name,
                "--lang",
                args.lang,
            ]
            if not args.init_memory:
                init_mem_cmd.append("--memory-only")
            subprocess.run(
                init_mem_cmd,
                text=True,
                capture_output=True,
                check=False,
            )

    if args.install_gates:
        print(
            f"[PHASE 1/2] Initialized {args.topology} ({args.lang}) Living Blueprint at {root}"
        )
        rc = run_install_gates(scripts_dst_dir, root, force=args.force, run_gates=args.run_gates)
        if rc != 0:
            print(
                f"Error: [GATE_INSTALL_FAILED] Phase 1 (Blueprint initialization at {root}) succeeded, "
                f"but Phase 2 (Git/CI gate installation) failed with exit {rc}. "
                f"Resolve the repository gate error above and rerun: python3 {scripts_dst_dir / 'install_gates.py'} --root {root}",
                file=sys.stderr,
            )
            return rc
        print(f"[PHASE 2/2] Installed Git/CI physical gates for {root}")
        return 0

    print(f"Initialized {args.topology} ({args.lang}) Living Blueprint at {root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
