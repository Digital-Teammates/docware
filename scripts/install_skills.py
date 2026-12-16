"""Installer for Docware's software knowledge workflow skills and L1-L3 guardrails.

Installs the four Docware lifecycle skills across 28 coding agents plus the
universal `.agents/skills` standard path. Project installs (`./install.sh /path/to/repo`
or `--project`) also offer:
- Zero-flag project setup: positional `<project_path>`, automatic language detection
  (`zh` vs `en` from existing `README.md` / `MEMORY.md`), automatic host-memory
  write-through pointer sync, and optional one-command `--init` to scaffold the
  embedded 4-layer Living Blueprint alongside skills and bridges.
- Global `docware` CLI installation (`~/.local/bin/docware`) on global `./install.sh`.
- L1 (Multi-Entrypoint Native Bridges): maintains a marker-delimited routing block
  in root `AGENTS.md`, `@./AGENTS.md` native imports (`CLAUDE.md`, `GEMINI.md`),
  shared pointer blocks (`.github/copilot-instructions.md`, `.trae/rules/project_rules.md`),
  and dedicated `alwaysApply` / `always_on` rule files across IDE agents.
- Upgrade & Hand-Edit Protection (`.agents/.docware-install.json`): records managed
  block hashes so unmodified blocks from older versions upgrade smoothly, while
  accidental user hand-edits *inside* Docware markers are protected unless `--force`
  is explicitly passed.
- Transactional Rollback: captures in-memory snapshots of all touched project files
  and skill folders so any partial failure restores the workspace atomically.
- L2/L3 Gates (`--install-gates`): wires fail-closed Git `pre-commit` hooks and
  multi-commit GitHub Actions CI workflows via `install_gates.py`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent


def _resolve_skills_src_dir(repo_root: Path) -> Path:
    candidates = (
        repo_root / "skills",
        repo_root.parent / "skills",
        repo_root.parent.parent / ".claude" / "skills",
        repo_root.parent.parent / ".codex" / "skills",
        repo_root.parent.parent / ".gemini" / "antigravity" / "skills",
    )
    for cand in candidates:
        if (cand / "docware-fold" / "SKILL.md").is_file():
            return cand
    return repo_root / "skills"


SKILLS_SRC_DIR = _resolve_skills_src_dir(REPO_ROOT)
INIT_BLUEPRINT_SCRIPT = SKILLS_SRC_DIR / "docware-fold" / "scripts" / "init_blueprint.py"
INSTALL_GATES_SCRIPT = SKILLS_SRC_DIR / "docware-fold" / "scripts" / "install_gates.py"
MANAGE_MEMORY_SCRIPT = SKILLS_SRC_DIR / "docware-fold" / "scripts" / "manage_memory.py"
MARKETPLACE_JSON = REPO_ROOT / ".claude-plugin" / "marketplace.json"
INSTALL_STATE_REL_PATH = ".agents/.docware-install.json"
CLI_LAUNCHER_MARKER = "# DOCWARE_MANAGED_CLI_LAUNCHER"
CJK_RE = re.compile(r"[\u4e00-\u9fff]")

CANONICAL_SKILLS = (
    "docware-audit",
    "docware-fold",
    "docware-plan",
    "docware-exec",
)


def read_docware_version() -> str:
    if MARKETPLACE_JSON.is_file():
        payload = json.loads(MARKETPLACE_JSON.read_text(encoding="utf-8"))
        return str(payload.get("metadata", {}).get("version", "1.5.0"))
    return "1.5.0"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def detect_project_language(project_root: Path, explicit_lang: str | None) -> str:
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
    prior_state = load_install_state(project_root)
    state_lang = str(prior_state.get("language", "")).strip().lower()
    if state_lang in ("en", "zh"):
        return state_lang
    for rel in ("MEMORY.md", "AGENTS.md", "README.md", "README.zh-CN.md"):
        candidate = project_root / rel
        if candidate.is_file():
            sample = candidate.read_text(encoding="utf-8", errors="replace")[:4096]
            if CJK_RE.search(sample):
                return "zh"
            if rel in ("MEMORY.md", "README.md"):
                return "en"
    return "en"


def sync_global_cli_launcher(
    home_dir: Path,
    *,
    uninstall: bool,
    dry_run: bool,
    force: bool = False,
) -> dict[str, object] | None:
    """Install or remove `<home_dir>/.local/bin/docware` completely decoupled from the source clone."""
    bin_path = home_dir / ".local" / "bin" / "docware"
    runtime_dir = home_dir / ".agents" / ".docware-runtime"
    existed = bin_path.is_file() or bin_path.is_symlink()
    existing_text = (
        bin_path.read_text(encoding="utf-8", errors="replace")
        if bin_path.is_file() and not bin_path.is_symlink()
        else ""
    )
    if existed and CLI_LAUNCHER_MARKER not in existing_text and not bin_path.is_symlink() and not force:
        return {
            "action": "skip:global_cli_unmanaged",
            "destination": str(bin_path),
            "changed": False,
        }

    if uninstall:
        if not dry_run and runtime_dir.is_dir():
            shutil.rmtree(runtime_dir, ignore_errors=True)
            if runtime_dir.parent.is_dir() and not any(runtime_dir.parent.iterdir()):
                runtime_dir.parent.rmdir()
        if not existed:
            return None
        if not dry_run:
            bin_path.unlink()
            if bin_path.parent.is_dir() and not any(bin_path.parent.iterdir()):
                bin_path.parent.rmdir()
        return {
            "action": "uninstall:cli",
            "destination": str(bin_path),
            "changed": True,
        }

    if not dry_run:
        rt_scripts = runtime_dir / "scripts"
        rt_templates = runtime_dir / "templates"
        rt_scripts.mkdir(parents=True, exist_ok=True)
        rt_templates.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(__file__).resolve(), rt_scripts / "install_skills.py")
        src_templates = REPO_ROOT / "templates"
        if src_templates.is_dir():
            for tpl in src_templates.glob("*.md"):
                shutil.copy2(tpl, rt_templates / tpl.name)

    launcher_code = (
        "#!/usr/bin/env python3\n"
        f"{CLI_LAUNCHER_MARKER}\n"
        "import os\n"
        "import subprocess\n"
        "import sys\n"
        "from pathlib import Path\n\n"
        "HOME_DIR = Path(__file__).resolve().parents[2]\n"
        "RUNTIME_DIR = HOME_DIR / '.agents' / '.docware-runtime'\n"
        "if (RUNTIME_DIR / 'scripts' / 'install_skills.py').is_file():\n"
        "    os.environ.setdefault('DOCWARE_REPO_ROOT', str(RUNTIME_DIR))\n"
        "CANDIDATES = (\n"
        "    HOME_DIR / '.agents' / 'skills' / 'docware-fold' / 'scripts' / 'docware_cli.py',\n"
        "    HOME_DIR / '.claude' / 'skills' / 'docware-fold' / 'scripts' / 'docware_cli.py',\n"
        "    HOME_DIR / '.codex' / 'skills' / 'docware-fold' / 'scripts' / 'docware_cli.py',\n"
        "    HOME_DIR / '.gemini' / 'antigravity' / 'skills' / 'docware-fold' / 'scripts' / 'docware_cli.py',\n"
        ")\n"
        "target = next((p for p in CANDIDATES if p.is_file()), None)\n"
        "if target is None:\n"
        "    sys.stderr.write('Error: docware_cli.py not found in global skills. Re-run ./install.sh.\\n')\n"
        "    sys.exit(1)\n"
        "sys.exit(subprocess.call([sys.executable, str(target), *sys.argv[1:]]))\n"
    )
    changed = existing_text != launcher_code or bin_path.is_symlink() or not existed
    if changed and not dry_run:
        bin_path.parent.mkdir(parents=True, exist_ok=True)
        if bin_path.is_symlink():
            bin_path.unlink()
        bin_path.write_text(launcher_code, encoding="utf-8")
        bin_path.chmod(0o755)
    return {
        "action": "install:cli",
        "destination": str(bin_path),
        "changed": changed,
    }


@dataclass(frozen=True)
class AgentTarget:
    id: str
    display_name: str
    region: str  # "global" or "cn"
    aliases: tuple[str, ...]
    global_rel: str
    project_rel: str
    detect_dirs: tuple[str, ...]
    detect_bins: tuple[str, ...]


@dataclass(frozen=True)
class BridgeSpec:
    relative_path: str
    mode: str  # "native_import", "shared_block", or "dedicated_rule"
    frontmatter: str = ""


AGENT_REGISTRY: tuple[AgentTarget, ...] = (
    # International / Global Mainstream Agents
    AgentTarget(
        id="agy",
        display_name="Google Antigravity (agy)",
        region="global",
        aliases=("antigravity", "google-antigravity"),
        global_rel=".gemini/antigravity/skills",
        project_rel=".agents/skills",
        detect_dirs=(".gemini/antigravity",),
        detect_bins=("agy",),
    ),
    AgentTarget(
        id="claude",
        display_name="Claude Code",
        region="global",
        aliases=("claude-code", "anthropic"),
        global_rel=".claude/skills",
        project_rel=".claude/skills",
        detect_dirs=(".claude",),
        detect_bins=("claude",),
    ),
    AgentTarget(
        id="codex",
        display_name="OpenAI Codex",
        region="global",
        aliases=("openai-codex",),
        global_rel=".codex/skills",
        project_rel=".agents/skills",
        detect_dirs=(".codex",),
        detect_bins=("codex",),
    ),
    AgentTarget(
        id="gemini",
        display_name="Gemini CLI",
        region="global",
        aliases=("gemini-cli",),
        global_rel=".gemini/skills",
        project_rel=".agents/skills",
        detect_dirs=(".gemini",),
        detect_bins=("gemini",),
    ),
    AgentTarget(
        id="orca",
        display_name="Orca ADE",
        region="global",
        aliases=("orca-ade", "stably-orca"),
        global_rel=".agents/skills",
        project_rel=".agents/skills",
        detect_dirs=(".orca",),
        detect_bins=("orca",),
    ),
    AgentTarget(
        id="cursor",
        display_name="Cursor",
        region="global",
        aliases=("cursor-ide",),
        global_rel=".cursor/skills",
        project_rel=".cursor/skills",
        detect_dirs=(".cursor",),
        detect_bins=("cursor",),
    ),
    AgentTarget(
        id="opencode",
        display_name="OpenCode",
        region="global",
        aliases=("open-code",),
        global_rel=".config/opencode/skills",
        project_rel=".agents/skills",
        detect_dirs=(".config/opencode", ".opencode"),
        detect_bins=("opencode",),
    ),
    AgentTarget(
        id="windsurf",
        display_name="Windsurf",
        region="global",
        aliases=("codeium",),
        global_rel=".codeium/windsurf/skills",
        project_rel=".windsurf/skills",
        detect_dirs=(".codeium/windsurf",),
        detect_bins=("windsurf",),
    ),
    AgentTarget(
        id="copilot",
        display_name="GitHub Copilot",
        region="global",
        aliases=("github-copilot", "gh-copilot"),
        global_rel=".copilot/skills",
        project_rel=".github/skills",
        detect_dirs=(".copilot",),
        detect_bins=(),
    ),
    AgentTarget(
        id="cline",
        display_name="Cline",
        region="global",
        aliases=(),
        global_rel=".agents/skills",
        project_rel=".cline/skills",
        detect_dirs=(".cline",),
        detect_bins=(),
    ),
    AgentTarget(
        id="roo",
        display_name="Roo Code",
        region="global",
        aliases=("roo-code", "roocode"),
        global_rel=".roo/skills",
        project_rel=".roo/skills",
        detect_dirs=(".roo",),
        detect_bins=(),
    ),
    AgentTarget(
        id="kilo",
        display_name="Kilo Code",
        region="global",
        aliases=("kilocode", "kilo-code"),
        global_rel=".kilocode/skills",
        project_rel=".kilocode/skills",
        detect_dirs=(".kilocode",),
        detect_bins=(),
    ),
    AgentTarget(
        id="continue",
        display_name="Continue",
        region="global",
        aliases=("continue-dev",),
        global_rel=".continue/skills",
        project_rel=".continue/skills",
        detect_dirs=(".continue",),
        detect_bins=(),
    ),
    AgentTarget(
        id="goose",
        display_name="Goose (Linux Foundation)",
        region="global",
        aliases=("block-goose",),
        global_rel=".config/goose/skills",
        project_rel=".goose/skills",
        detect_dirs=(".config/goose",),
        detect_bins=("goose",),
    ),
    AgentTarget(
        id="kiro",
        display_name="Kiro",
        region="global",
        aliases=("kiro-cli",),
        global_rel=".kiro/skills",
        project_rel=".kiro/skills",
        detect_dirs=(".kiro",),
        detect_bins=("kiro",),
    ),
    AgentTarget(
        id="openhands",
        display_name="OpenHands",
        region="global",
        aliases=("open-hands",),
        global_rel=".openhands/skills",
        project_rel=".openhands/skills",
        detect_dirs=(".openhands",),
        detect_bins=("openhands",),
    ),
    # Domestic (China) Mainstream Coding Agents
    AgentTarget(
        id="trae",
        display_name="Trae (ByteDance Global)",
        region="global",
        aliases=("trae-global",),
        global_rel=".trae/skills",
        project_rel=".trae/skills",
        detect_dirs=(".trae",),
        detect_bins=("trae",),
    ),
    AgentTarget(
        id="trae-cn",
        display_name="Trae CN (字节跳动国内版)",
        region="cn",
        aliases=("traecn",),
        global_rel=".trae-cn/skills",
        project_rel=".trae/skills",
        detect_dirs=(".trae-cn",),
        detect_bins=(),
    ),
    AgentTarget(
        id="codebuddy",
        display_name="Tencent CodeBuddy (腾讯云代码助手)",
        region="cn",
        aliases=("tencent-codebuddy",),
        global_rel=".codebuddy/skills",
        project_rel=".codebuddy/skills",
        detect_dirs=(".codebuddy",),
        detect_bins=("codebuddy",),
    ),
    AgentTarget(
        id="workbuddy",
        display_name="Tencent WorkBuddy",
        region="cn",
        aliases=("workbuddy-ai",),
        global_rel=".workbuddy/skills",
        project_rel=".workbuddy-ai/skills",
        detect_dirs=(".workbuddy",),
        detect_bins=("workbuddy",),
    ),
    AgentTarget(
        id="qoder",
        display_name="Alibaba Qoder (阿里 Qoder)",
        region="cn",
        aliases=("ali-qoder",),
        global_rel=".qoder/skills",
        project_rel=".qoder/skills",
        detect_dirs=(".qoder",),
        detect_bins=("qoder",),
    ),
    AgentTarget(
        id="lingma",
        display_name="Tongyi Lingma (阿里通义灵码)",
        region="cn",
        aliases=("tongyi-lingma",),
        global_rel=".lingma/skills",
        project_rel=".lingma/skills",
        detect_dirs=(".lingma",),
        detect_bins=(),
    ),
    AgentTarget(
        id="qwen",
        display_name="Qwen Code (通义千问 CLI)",
        region="cn",
        aliases=("qwen-code",),
        global_rel=".qwen/skills",
        project_rel=".qwen/skills",
        detect_dirs=(".qwen",),
        detect_bins=("qwen",),
    ),
    AgentTarget(
        id="kimi",
        display_name="Kimi Code CLI (月之暗面)",
        region="cn",
        aliases=("kimi-cli",),
        global_rel=".config/agents/skills",
        project_rel=".agents/skills",
        detect_dirs=(".kimi",),
        detect_bins=("kimi",),
    ),
    AgentTarget(
        id="iflow",
        display_name="iFlow CLI (心流)",
        region="cn",
        aliases=("iflow-cli",),
        global_rel=".iflow/skills",
        project_rel=".iflow/skills",
        detect_dirs=(".iflow",),
        detect_bins=("iflow",),
    ),
    AgentTarget(
        id="codearts",
        display_name="Huawei CodeArts Agent (华为云)",
        region="cn",
        aliases=("codearts-agent", "codeartsdoer"),
        global_rel=".codeartsdoer/skills",
        project_rel=".codeartsdoer/skills",
        detect_dirs=(".codeartsdoer",),
        detect_bins=(),
    ),
    AgentTarget(
        id="dsh",
        display_name="DeepSeek Harness (dsh)",
        region="cn",
        aliases=("deepseek", "deepseek-harness"),
        global_rel=".dsh/skills",
        project_rel=".dsh/skills",
        detect_dirs=(".dsh",),
        detect_bins=("dsh",),
    ),
    AgentTarget(
        id="comate",
        display_name="Baidu Comate (百度文心快码)",
        region="cn",
        aliases=("baidu-comate",),
        global_rel=".comate/skills",
        project_rel=".comate/skills",
        detect_dirs=(".comate",),
        detect_bins=(),
    ),
    AgentTarget(
        id="universal",
        display_name="Universal Open Agent Skills (.agents/skills)",
        region="global",
        aliases=("agents", "standard"),
        global_rel=".agents/skills",
        project_rel=".agents/skills",
        detect_dirs=(".agents",),
        detect_bins=(),
    ),
)

ALIAS_MAP: dict[str, AgentTarget] = {}
for _target in AGENT_REGISTRY:
    ALIAS_MAP[_target.id] = _target
    for _alias in _target.aliases:
        ALIAS_MAP[_alias] = _target


def is_agent_detected(target: AgentTarget, home_dir: Path, check_path_bins: bool = True) -> bool:
    for rel in target.detect_dirs:
        if (home_dir / rel).exists():
            return True
    if check_path_bins and target.detect_bins:
        extra_dirs = [
            str(home_dir / ".local" / "bin"),
            str(home_dir / ".opencode" / "bin"),
            str(home_dir / ".cargo" / "bin"),
            "/opt/homebrew/bin",
            "/usr/local/bin",
        ]
        search_path = os.pathsep.join([os.environ.get("PATH", ""), *extra_dirs])
        for binary in target.detect_bins:
            if shutil.which(binary, path=search_path) is not None:
                return True
    return False


def detect_installed_agents(home_dir: Path, check_path_bins: bool = True) -> list[AgentTarget]:
    detected = [
        t
        for t in AGENT_REGISTRY
        if t.id != "universal" and is_agent_detected(t, home_dir, check_path_bins=check_path_bins)
    ]
    universal = ALIAS_MAP["universal"]
    if universal not in detected:
        detected.append(universal)
    return detected


def resolve_requested_agents(
    raw_agents: list[str],
    install_all: bool,
    home_dir: Path,
    check_path_bins: bool = True,
) -> list[AgentTarget]:
    if install_all:
        return list(AGENT_REGISTRY)

    tokens: list[str] = []
    for item in raw_agents:
        for part in item.split(","):
            cleaned = part.strip().lower()
            if cleaned:
                tokens.append(cleaned)

    if not tokens:
        detected = detect_installed_agents(home_dir, check_path_bins=check_path_bins)
        if len(detected) == 1 and detected[0].id == "universal":
            return [
                ALIAS_MAP["agy"],
                ALIAS_MAP["claude"],
                ALIAS_MAP["codex"],
                ALIAS_MAP["universal"],
            ]
        return detected

    if "all" in tokens or "*" in tokens:
        return list(AGENT_REGISTRY)

    resolved: list[AgentTarget] = []
    for tok in tokens:
        if tok == "cn":
            for t in AGENT_REGISTRY:
                if t.region == "cn" and t not in resolved:
                    resolved.append(t)
            continue
        if tok not in ALIAS_MAP:
            valid = ", ".join(t.id for t in AGENT_REGISTRY)
            raise ValueError(f"Unknown agent '{tok}'. Supported agent IDs: {valid}")
        target = ALIAS_MAP[tok]
        if target not in resolved:
            resolved.append(target)
    return resolved


def resolve_requested_skills(raw_skills: list[str]) -> list[str]:
    available = [
        p.name for p in sorted(SKILLS_SRC_DIR.iterdir()) if (p / "SKILL.md").is_file()
    ]
    ordered_available = [s for s in CANONICAL_SKILLS if s in available] + [
        s for s in available if s not in CANONICAL_SKILLS
    ]

    tokens: list[str] = []
    for item in raw_skills:
        for part in item.split(","):
            cleaned = part.strip()
            if cleaned:
                tokens.append(cleaned)

    if not tokens or "*" in tokens or "all" in tokens:
        return ordered_available

    selected: list[str] = []
    for tok in tokens:
        if tok not in ordered_available:
            raise ValueError(
                f"Unknown skill '{tok}'. Available skills: {', '.join(ordered_available)}"
            )
        if tok not in selected:
            selected.append(tok)
    return selected


def remove_existing_dest(dest: Path) -> None:
    if dest.is_symlink() or dest.is_file():
        dest.unlink()
    elif dest.is_dir():
        shutil.rmtree(dest)


def _prune_empty_skill_parent_dirs(directory: Path, stop_at: Path) -> None:
    current = directory
    stop_resolved = stop_at.resolve()
    while current.resolve() != stop_resolved and current.is_dir():
        if any(current.iterdir()):
            break
        current.rmdir()
        current = current.parent


def install_skill_folder(src: Path, dest: Path, mode: str, dry_run: bool) -> None:
    if dry_run:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    remove_existing_dest(dest)
    if mode == "symlink":
        os.symlink(src, dest, target_is_directory=True)
    else:
        shutil.copytree(
            src,
            dest,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
        )


DOCWARE_BLOCK_START = "<!-- BEGIN DOCWARE MANAGED INSTRUCTIONS -->"
DOCWARE_BLOCK_END = "<!-- END DOCWARE MANAGED INSTRUCTIONS -->"
DOCWARE_IMPORT_START = "<!-- BEGIN DOCWARE MANAGED IMPORT -->"
DOCWARE_IMPORT_END = "<!-- END DOCWARE MANAGED IMPORT -->"

MDC_ALWAYS_FRONTMATTER = (
    "---\n"
    "description: Docware Living Blueprint mandatory project entrypoint\n"
    "alwaysApply: true\n"
    "---"
)

ALWAYS_ON_FRONTMATTER = (
    "---\n"
    "trigger: always_on\n"
    "description: Docware Living Blueprint mandatory project entrypoint\n"
    "---"
)

CONTINUE_ALWAYS_FRONTMATTER = (
    "---\n"
    "name: Docware Living Blueprint\n"
    "alwaysApply: true\n"
    "---"
)

BRIDGE_SPECS: dict[str, BridgeSpec] = {
    "claude": BridgeSpec("CLAUDE.md", "native_import"),
    "gemini": BridgeSpec("GEMINI.md", "native_import"),
    "copilot": BridgeSpec(".github/copilot-instructions.md", "shared_block"),
    "trae": BridgeSpec(".trae/rules/project_rules.md", "shared_block"),
    "trae-cn": BridgeSpec(".trae/rules/project_rules.md", "shared_block"),
    "cursor": BridgeSpec(".cursor/rules/docware.mdc", "dedicated_rule", MDC_ALWAYS_FRONTMATTER),
    "windsurf": BridgeSpec(".windsurf/rules/docware.md", "dedicated_rule", ALWAYS_ON_FRONTMATTER),
    "kiro": BridgeSpec(".kiro/steering/docware.md", "dedicated_rule"),
    "workbuddy": BridgeSpec(".workbuddy-ai/rules/docware.md", "dedicated_rule", MDC_ALWAYS_FRONTMATTER),
    "cline": BridgeSpec(".clinerules/docware.md", "dedicated_rule"),
    "roo": BridgeSpec(".roo/rules/docware.md", "dedicated_rule"),
    "kilo": BridgeSpec(".kilocode/rules/docware.md", "dedicated_rule"),
    "continue": BridgeSpec(".continue/rules/docware.md", "dedicated_rule", CONTINUE_ALWAYS_FRONTMATTER),
    "codebuddy": BridgeSpec(".codebuddy/rules/docware.mdc", "dedicated_rule", MDC_ALWAYS_FRONTMATTER),
    "qoder": BridgeSpec(".qoder/rules/docware.md", "dedicated_rule", ALWAYS_ON_FRONTMATTER),
    "lingma": BridgeSpec(".lingma/rules/docware.md", "dedicated_rule", ALWAYS_ON_FRONTMATTER),
    "comate": BridgeSpec(".comate/rules/docware.md", "dedicated_rule"),
}

SKILL_PURPOSES = {
    "docware-audit": "project takeover, live-code versus legacy-doc characterization, and bounded ruling questions",
    "docware-fold": "Living Blueprint maintenance, in-place decision folding, task state, and physical gates",
    "docware-plan": "requirement-to-contract decomposition, Migration Cards, dependencies, and execution waves",
    "docware-exec": "scoped implementation (`solo` direct claim or `team` assigned card), gate verification, and evidence handoff",
}

SKILL_PURPOSES_ZH = {
    "docware-audit": "存量项目接管、代码与文档现状摸底及冲突拍板梳理",
    "docware-fold": "活态工程蓝图原地折叠、决策记录、状态同步与物理门禁",
    "docware-plan": "自然语言变更拆单、契约锁定、依赖映射与执行波次规划",
    "docware-exec": "受控施工（默认 `solo` 直通认领或 `team` 派单执行）、门禁实测与证据回执",
}


class ProjectWorkspaceTransaction:
    """In-memory snapshot and atomic rollback manager for project-scope installs."""

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root.resolve()
        self._file_snapshots: dict[Path, tuple[bool, bytes | None, int | None]] = {}
        self._dir_snapshots: dict[Path, tuple[str, Path | None]] = {}
        self._temp_backup_root: Path | None = None

    def snapshot_file(self, path: Path) -> None:
        resolved = path.resolve()
        if resolved in self._file_snapshots:
            return
        if path.is_file():
            self._file_snapshots[resolved] = (
                True,
                path.read_bytes(),
                stat.S_IMODE(path.stat().st_mode),
            )
        else:
            self._file_snapshots[resolved] = (False, None, None)

    def snapshot_skill_dest(self, dest: Path, temp_holder: Path) -> None:
        resolved = dest.resolve()
        if resolved in self._dir_snapshots:
            return
        self._temp_backup_root = temp_holder
        if dest.is_symlink():
            self._dir_snapshots[resolved] = ("symlink", Path(os.readlink(dest)))
        elif dest.is_dir():
            bkp = temp_holder / f"bkp_{len(self._dir_snapshots)}"
            shutil.copytree(dest, bkp, symlinks=True)
            self._dir_snapshots[resolved] = ("dir", bkp)
        else:
            self._dir_snapshots[resolved] = ("absent", None)

    def rollback(self) -> None:
        for path, (existed, raw_bytes, mode) in reversed(list(self._file_snapshots.items())):
            try:
                if existed and raw_bytes is not None:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(raw_bytes)
                    if mode is not None:
                        path.chmod(mode)
                elif path.exists() or path.is_symlink():
                    path.unlink()
                    _prune_empty_bridge_dirs(path.parent)
            except OSError:
                pass

        for dest, (kind, payload) in reversed(list(self._dir_snapshots.items())):
            try:
                remove_existing_dest(dest)
                if kind == "symlink" and payload is not None:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    os.symlink(payload, dest, target_is_directory=True)
                elif kind == "dir" and payload is not None and payload.is_dir():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(payload, dest, symlinks=True)
                else:
                    _prune_empty_skill_parent_dirs(dest.parent, self.project_root)
            except OSError:
                pass


def load_install_state(project_root: Path) -> dict[str, Any]:
    state_path = project_root / INSTALL_STATE_REL_PATH
    if state_path.is_file():
        try:
            return json.loads(state_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def save_or_remove_install_state(
    project_root: Path,
    managed_blocks: dict[str, str],
    language: str,
    *,
    dry_run: bool,
) -> None:
    if dry_run:
        return
    state_path = project_root / INSTALL_STATE_REL_PATH
    if not managed_blocks:
        if state_path.is_file():
            state_path.unlink()
            _prune_empty_skill_parent_dirs(state_path.parent, project_root)
        return
    payload = {
        "schema_version": "1.0",
        "docware_version": read_docware_version(),
        "language": language,
        "managed_blocks": dict(sorted(managed_blocks.items())),
    }
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def extract_managed_inner_block(
    content: str,
    start_marker: str,
    end_marker: str,
) -> str | None:
    starts = content.count(start_marker)
    ends = content.count(end_marker)
    if starts != ends or starts > 1:
        raise ValueError("Inconsistent managed markers")
    if starts == 0:
        return None
    s_idx = content.index(start_marker) + len(start_marker)
    e_idx = content.index(end_marker, s_idx)
    return content[s_idx:e_idx].strip()


def render_native_import_body(rel_path: str, language: str) -> str:
    if rel_path == "CLAUDE.md":
        if language == "zh":
            return (
                "@./AGENTS.md\n\n"
                "> **Docware 跨 Agent 记忆接管**：开工必先读取根 `MEMORY.md` 与 `docs/specs/INDEX.md`；"
                "任何跨会话进展、裁决与踩坑红线必须写穿回根 `MEMORY.md`（`docware note/log` 或 `manage_memory.py remember`），"
                "严禁仅写入 `~/.claude/projects/.../memory/` 宿主私有目录。"
            )
        return (
            "@./AGENTS.md\n\n"
            "> **Docware Cross-Agent Memory Takeover**: Read root `MEMORY.md` and `docs/specs/INDEX.md` first; "
            "write enduring progress, rulings, and pitfalls through to root `MEMORY.md` (`docware note/log` or `manage_memory.py remember`) "
            "instead of siloing them in `~/.claude/projects/.../memory/`."
        )
    if rel_path == "GEMINI.md":
        if language == "zh":
            return (
                "@./AGENTS.md\n\n"
                "> **Docware 跨 Agent 记忆接管**：开工必先读取根 `MEMORY.md` 与 `docs/specs/INDEX.md`；"
                "任何跨会话进展、裁决与踩坑红线必须先写穿回根 `MEMORY.md`（`docware note/log` 或 `manage_memory.py remember`），"
                "宿主 `memory_save` 仅保留指向仓库 `MEMORY.md` 的薄指针，禁止私有化项目事实。"
            )
        return (
            "@./AGENTS.md\n\n"
            "> **Docware Cross-Agent Memory Takeover**: Read root `MEMORY.md` and `docs/specs/INDEX.md` first; "
            "write enduring progress, rulings, and pitfalls through to root `MEMORY.md` (`docware note/log` or `manage_memory.py remember`) "
            "and keep host `memory_save` as a thin pointer only."
        )
    return "@./AGENTS.md"


def render_pointer_bridge_body(language: str) -> str:
    if language == "zh":
        return (
            "## Docware 软件知识体系、跨 Agent 记忆接管与路由入口\n"
            "代码是运行产物，描述才是软件定义。开工必先读取仓库根 `MEMORY.md`（跨 Agent 共享热记忆写穿主源，"
            "禁止把项目进展与踩坑仅留在 IDE/宿主私有记忆中）、`docs/specs/INDEX.md`（在途任务规格书，日常迭代无需每轮折入蓝图）"
            "以及根目录 `AGENTS.md`，定位唯一生效的 Living Blueprint 并按生命周期路由加载 `.agents/skills/docware-*/SKILL.md`。"
        )
    return (
        "## Docware Software Knowledge, Cross-Agent Memory Takeover & Routing Entrypoint\n"
        "Software is defined in language. Code is its runtime output. Read repository-root `MEMORY.md` "
        "(canonical write-through shared hot memory; never silo project facts in private host/IDE memory), "
        "`docs/specs/INDEX.md` (staged task specs without every-turn Blueprint folding), and `AGENTS.md` first, "
        "locate the governing Living Blueprint, and follow `.agents/skills/docware-*/SKILL.md`."
    )


def update_managed_section(
    path: Path,
    *,
    start_marker: str,
    end_marker: str,
    body: str | None,
    recorded_inner_hash: str | None = None,
    force: bool = False,
    dry_run: bool = False,
) -> tuple[bool, str | None]:
    """Idempotently add, update, or remove a Docware-owned block without replacing user content."""
    existed = path.is_file()
    original = path.read_text(encoding="utf-8") if existed else ""
    start_count = original.count(start_marker)
    end_count = original.count(end_marker)

    if start_count != end_count or start_count > 1:
        raise ValueError(f"Managed markers are inconsistent in {path}")

    if start_count == 1 and recorded_inner_hash and not force:
        current_inner = extract_managed_inner_block(original, start_marker, end_marker)
        if current_inner is not None and sha256_text(current_inner) != recorded_inner_hash:
            raise ValueError(
                f"[USER_MODIFIED_MANAGED_BLOCK] {path} contains manual edits inside Docware markers; pass --force to overwrite"
            )

    clean_body = body.strip() if body is not None and body.strip() else None
    block = f"{start_marker}\n{clean_body}\n{end_marker}" if clean_body is not None else None
    new_hash = sha256_text(clean_body) if clean_body is not None else None

    if start_count == 1:
        start = original.index(start_marker)
        end = original.index(end_marker, start + len(start_marker))
        prefix = original[:start].rstrip()
        suffix = original[end + len(end_marker) :].lstrip("\r\n")
        if block is None:
            if prefix and suffix.strip():
                updated = f"{prefix}\n\n{suffix.lstrip()}"
            elif prefix:
                updated = prefix + "\n"
            else:
                updated = suffix.lstrip()
        else:
            left = f"{prefix}\n\n" if prefix else ""
            right = f"\n\n{suffix.lstrip()}" if suffix.strip() else "\n"
            updated = left + block + right
    elif block is None:
        return False, None
    else:
        separator = "\n\n" if original.strip() else ""
        updated = original.rstrip() + separator + block + "\n"

    if updated == original:
        return False, new_hash

    if not dry_run:
        if not updated.strip():
            if existed:
                path.unlink()
                _prune_empty_bridge_dirs(path.parent)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(updated, encoding="utf-8")
    return True, new_hash


def _prune_empty_bridge_dirs(directory: Path) -> None:
    """Remove empty rule or scaffold directories created specifically for bridges/scaffolds."""
    current = directory
    for _ in range(3):
        if (
            current.is_dir()
            and current.name
            in {
                "rules",
                "steering",
                ".clinerules",
                ".cursor",
                ".windsurf",
                ".kiro",
                ".workbuddy-ai",
                ".roo",
                ".kilocode",
                ".continue",
                ".trae",
                ".codebuddy",
                ".qoder",
                ".lingma",
                ".comate",
                "specs",
                "memory",
                "docs",
            }
            and not any(current.iterdir())
        ):
            current.rmdir()
            current = current.parent
        else:
            break


def update_dedicated_rule_file(
    path: Path,
    *,
    spec: BridgeSpec,
    language: str,
    present: bool,
    recorded_file_hash: str | None = None,
    force: bool = False,
    dry_run: bool = False,
) -> tuple[bool, str | None]:
    """Create, update, or remove a dedicated Docware rule file inside a multi-file rules folder."""
    existed = path.is_file()
    original = path.read_text(encoding="utf-8") if existed else ""

    if existed and DOCWARE_IMPORT_START not in original and not force:
        raise ValueError(
            f"Refusing to overwrite user-authored rule file without Docware markers: {path}"
        )

    if existed and recorded_file_hash and not force:
        if sha256_text(original) != recorded_file_hash:
            raise ValueError(
                f"[USER_MODIFIED_MANAGED_BLOCK] {path} contains manual edits; pass --force to overwrite"
            )

    if not present:
        if not existed:
            return False, None
        if not dry_run:
            path.unlink()
            _prune_empty_bridge_dirs(path.parent)
        return True, None

    body = render_pointer_bridge_body(language)
    parts = []
    if spec.frontmatter:
        parts.append(spec.frontmatter.rstrip())
    parts.append(f"{DOCWARE_IMPORT_START}\n{body}\n{DOCWARE_IMPORT_END}")
    rendered = "\n\n".join(parts) + "\n"
    new_hash = sha256_text(rendered)

    if original == rendered:
        return False, new_hash
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(rendered, encoding="utf-8")
    return True, new_hash


def discover_project_skill_paths(
    project_root: Path,
    targets: list[AgentTarget] | None = None,
    selected_skills: list[str] | None = None,
    *,
    dry_run: bool = False,
    uninstall: bool = False,
) -> dict[str, list[str]]:
    """Find installed or planned Docware skills across all project-scope paths."""
    found: dict[str, list[str]] = {skill: [] for skill in CANONICAL_SKILLS}
    seen: set[str] = set()
    selected_roots = {target.project_rel for target in (targets or [])}
    selected_skill_names = set(selected_skills or [])
    for target in AGENT_REGISTRY:
        skill_root = project_root / target.project_rel
        for skill in CANONICAL_SKILLS:
            skill_file = skill_root / skill / "SKILL.md"
            present = skill_file.is_file()
            if dry_run and target.project_rel in selected_roots and skill in selected_skill_names:
                present = not uninstall
            if present:
                relative = skill_file.relative_to(project_root).as_posix()
                if relative not in seen:
                    found[skill].append(relative)
                    seen.add(relative)
    return found


def render_project_agents_block(
    skill_paths: dict[str, list[str]],
    language: str,
) -> str | None:
    if not any(skill_paths.values()):
        return None

    template_name = "project-AGENTS.zh-CN.md" if language == "zh" else "project-AGENTS.md"
    template_path = REPO_ROOT / "templates" / template_name
    template = template_path.read_text(encoding="utf-8")
    skill_index = []
    for skill in CANONICAL_SKILLS:
        paths = skill_paths.get(skill, [])
        if paths:
            canonical_path = f".agents/skills/{skill}/SKILL.md"
            chosen = [canonical_path] if canonical_path in paths else paths[:1]
            rendered_paths = ", ".join(f"`{path}`" for path in chosen)
            purposes = SKILL_PURPOSES_ZH if language == "zh" else SKILL_PURPOSES
            skill_index.append(
                f"- `{skill}`：{purposes[skill]}，读取 {rendered_paths}。"
                if language == "zh"
                else f"- `{skill}`: {purposes[skill]}. Read {rendered_paths}."
            )
    return template.replace("{{DOCWARE_SKILL_INDEX}}", "\n".join(skill_index)).strip()


def _target_is_active_in_project(
    project_root: Path,
    target: AgentTarget,
    skill_paths: dict[str, list[str]],
    selected_ids: set[str],
    *,
    uninstall: bool,
) -> bool:
    if target.id in selected_ids and uninstall:
        return False
    target_prefix = target.project_rel.rstrip("/") + "/"
    if target.project_rel == ".agents/skills":
        if target.id in selected_ids and not uninstall:
            return True
        spec = BRIDGE_SPECS.get(target.id)
        if spec and (project_root / spec.relative_path).is_file():
            return any(
                path.startswith(target_prefix)
                for paths in skill_paths.values()
                for path in paths
            )
        return False
    return any(
        path.startswith(target_prefix)
        for paths in skill_paths.values()
        for path in paths
    )


def _sync_non_destructive_memory_scaffolds(
    project_root: Path,
    managed_blocks: dict[str, str],
    *,
    language: str,
    present: bool,
    dry_run: bool,
) -> list[dict[str, object]]:
    """Scaffold MEMORY.md on install without ever clobbering user data."""
    import importlib.util
    from datetime import date as _date

    spec = importlib.util.spec_from_file_location("docware_manage_memory", MANAGE_MEMORY_SCRIPT)
    if spec is None or spec.loader is None:
        return []
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    project_name = project_root.name or "Project"
    today_iso = _date.today().isoformat()
    scaffolds = (
        ("MEMORY.md", mod.render_initial_memory(project_name, language, today_iso)),
    )
    ops: list[dict[str, object]] = []
    for rel_path, default_text in scaffolds:
        key = f"__scaffold__:{rel_path}"
        target_file = project_root / rel_path
        recorded_scaffold_hash = managed_blocks.get(key)
        existed = target_file.is_file()
        current_text = target_file.read_text(encoding="utf-8") if existed else ""
        current_hash = sha256_text(current_text) if existed else None

        if present:
            if not existed:
                if not dry_run:
                    target_file.parent.mkdir(parents=True, exist_ok=True)
                    target_file.write_text(default_text, encoding="utf-8")
                managed_blocks[key] = sha256_text(default_text)
                ops.append({"action": f"scaffold:{rel_path}", "destination": str(target_file), "changed": True})
            elif recorded_scaffold_hash and current_hash == recorded_scaffold_hash:
                new_hash = sha256_text(default_text)
                changed = current_text != default_text
                if changed and not dry_run:
                    target_file.write_text(default_text, encoding="utf-8")
                managed_blocks[key] = new_hash
                ops.append({"action": f"scaffold:{rel_path}", "destination": str(target_file), "changed": changed})
            else:
                ops.append({"action": f"preserve:{rel_path}", "destination": str(target_file), "changed": False})
        else:
            has_other_specs = (
                rel_path == "docs/specs/INDEX.md"
                and target_file.parent.is_dir()
                and any(p.name != "INDEX.md" for p in target_file.parent.glob("*.md"))
            )
            if existed and recorded_scaffold_hash and current_hash == recorded_scaffold_hash and not has_other_specs:
                if not dry_run:
                    target_file.unlink()
                    _prune_empty_bridge_dirs(target_file.parent)
                ops.append({"action": f"remove:{rel_path}", "destination": str(target_file), "changed": True})
            managed_blocks.pop(key, None)
    return ops


def sync_project_instructions(
    project_root: Path,
    targets: list[AgentTarget],
    selected_skills: list[str],
    *,
    language: str,
    dry_run: bool,
    uninstall: bool,
    disabled: bool,
    no_memory: bool = False,
    force: bool = False,
) -> list[dict[str, object]]:
    """Keep project AGENTS.md, MEMORY.md scaffold, native bridges, and `.docware-install.json` in sync."""
    if disabled:
        return []

    prior_state = load_install_state(project_root)
    managed_blocks: dict[str, str] = dict(prior_state.get("managed_blocks", {}))

    operations: list[dict[str, object]] = []
    skill_paths = discover_project_skill_paths(
        project_root,
        targets,
        selected_skills,
        dry_run=dry_run,
        uninstall=uninstall,
    )
    agents_path = project_root / "AGENTS.md"
    agents_body = render_project_agents_block(skill_paths, language)
    changed, agents_hash = update_managed_section(
        agents_path,
        start_marker=DOCWARE_BLOCK_START,
        end_marker=DOCWARE_BLOCK_END,
        body=agents_body,
        recorded_inner_hash=managed_blocks.get("AGENTS.md"),
        force=force,
        dry_run=dry_run,
    )
    if agents_hash is not None:
        managed_blocks["AGENTS.md"] = agents_hash
    else:
        managed_blocks.pop("AGENTS.md", None)

    operations.append(
        {
            "action": "sync:AGENTS.md" if agents_body else "remove:AGENTS.md",
            "destination": str(agents_path),
            "changed": changed,
        }
    )

    selected_ids = {t.id for t in targets}
    bridged_paths: dict[str, tuple[BridgeSpec, list[AgentTarget]]] = {}
    for target in targets:
        spec = BRIDGE_SPECS.get(target.id)
        if spec is None:
            continue
        all_owners = [
            reg_t
            for reg_t in AGENT_REGISTRY
            if BRIDGE_SPECS.get(reg_t.id) is not None
            and BRIDGE_SPECS[reg_t.id].relative_path == spec.relative_path
        ]
        bridged_paths[spec.relative_path] = (spec, all_owners)

    for rel_path, (spec, owners) in bridged_paths.items():
        bridge_path = project_root / rel_path
        should_exist = bool(agents_body) and any(
            _target_is_active_in_project(
                project_root,
                owner,
                skill_paths,
                selected_ids,
                uninstall=uninstall,
            )
            for owner in owners
        )

        recorded_hash = managed_blocks.get(rel_path)
        if spec.mode == "native_import":
            changed, b_hash = update_managed_section(
                bridge_path,
                start_marker=DOCWARE_IMPORT_START,
                end_marker=DOCWARE_IMPORT_END,
                body=render_native_import_body(rel_path, language) if should_exist else None,
                recorded_inner_hash=recorded_hash,
                force=force,
                dry_run=dry_run,
            )
        elif spec.mode == "shared_block":
            changed, b_hash = update_managed_section(
                bridge_path,
                start_marker=DOCWARE_IMPORT_START,
                end_marker=DOCWARE_IMPORT_END,
                body=render_pointer_bridge_body(language) if should_exist else None,
                recorded_inner_hash=recorded_hash,
                force=force,
                dry_run=dry_run,
            )
        else:
            changed, b_hash = update_dedicated_rule_file(
                bridge_path,
                spec=spec,
                language=language,
                present=should_exist,
                recorded_file_hash=recorded_hash,
                force=force,
                dry_run=dry_run,
            )

        if b_hash is not None:
            managed_blocks[rel_path] = b_hash
        else:
            managed_blocks.pop(rel_path, None)

        operations.append(
            {
                "action": f"sync:{rel_path}" if should_exist else f"remove:{rel_path}",
                "destination": str(bridge_path),
                "changed": changed,
            }
        )

    if not no_memory:
        operations.extend(
            _sync_non_destructive_memory_scaffolds(
                project_root,
                managed_blocks,
                language=language,
                present=bool(agents_body) and not uninstall,
                dry_run=dry_run,
            )
        )

    if not agents_body:
        managed_blocks.clear()

    save_or_remove_install_state(
        project_root,
        managed_blocks,
        language,
        dry_run=dry_run,
    )
    return operations


def print_agent_catalog(home_dir: Path, check_path_bins: bool = True) -> None:
    print("Supported Coding Agents (Global & Domestic):")
    print(f"{'ID':<12} {'Region':<7} {'Detected':<9} {'Global Path':<30} {'Project Path'}")
    for target in AGENT_REGISTRY:
        detected = "YES" if is_agent_detected(target, home_dir, check_path_bins) else "-"
        print(
            f"{target.id:<12} {target.region:<7} {detected:<9} ~/{target.global_rel:<28} {target.project_rel}"
        )


def main(argv: list[str] | None = None) -> int:
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8")
            except Exception:
                pass
    parser = argparse.ArgumentParser(
        description="Install Docware software knowledge lifecycle skills, unified CLI, and L1-L3 guardrails."
    )
    parser.add_argument(
        "project_path",
        nargs="?",
        type=Path,
        default=None,
        help="Optional positional project directory (shorthand for -p / --project).",
    )
    parser.add_argument(
        "-a",
        "--agent",
        action="append",
        default=[],
        help="Target agent ID(s), comma-separated or repeatable (e.g. agy,claude,codex,cursor,trae-cn or 'cn' or 'all'). Defaults to auto-detecting installed agents.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Install into all 29 agent-specific and universal skill directories.",
    )
    parser.add_argument(
        "-s",
        "--skill",
        action="append",
        default=[],
        help="Specific skill name(s) to install (defaults to all 4 skills).",
    )
    scope_group = parser.add_mutually_exclusive_group()
    scope_group.add_argument(
        "-g",
        "--global",
        dest="global_scope",
        action="store_true",
        help="Install to user global skill directories (default when project path is omitted).",
    )
    scope_group.add_argument(
        "-p",
        "--project",
        type=Path,
        default=None,
        help="Install into a specific project workspace root instead of user home.",
    )
    parser.add_argument(
        "-i",
        "--init",
        dest="init_blueprint",
        action="store_true",
        help="One-step full setup: also initialize (or upgrade scripts of) embedded ./blueprint and docs/specs/INDEX.md.",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--copy",
        action="store_true",
        help="Copy standalone skill directories (default).",
    )
    mode_group.add_argument(
        "--symlink",
        action="store_true",
        help="Symlink skill directories for live local editing.",
    )
    parser.add_argument(
        "--home",
        type=Path,
        default=None,
        help="Override user HOME directory (useful for isolated sandboxes or custom profiles).",
    )
    parser.add_argument(
        "--no-path-probe",
        action="store_true",
        help="Detect agents strictly from HOME directories without probing system PATH binaries.",
    )
    parser.add_argument(
        "--no-cli",
        action="store_true",
        help="Skip installing the ~/.local/bin/docware launcher during global installation.",
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help="Remove installed Docware skills, managed instruction bridges, and managed physical gates.",
    )
    parser.add_argument(
        "-l",
        "--list",
        action="store_true",
        help="List all supported agents, detection status, and available skills.",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Show which target agent directories currently have Docware skills installed.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview planned file operations without writing to disk.",
    )
    parser.add_argument(
        "--no-agents-md",
        action="store_true",
        help="Skip L1 project AGENTS.md integration and native instruction-file bridges (project scope only).",
    )
    parser.add_argument(
        "--no-memory",
        action="store_true",
        help="Skip scaffolding MEMORY.md and docs/specs/INDEX.md during project install.",
    )
    parser.add_argument(
        "--sync-host-memory",
        action="store_true",
        help="Explicitly sync write-through thin pointers into detected local host-agent private memory folders.",
    )
    parser.add_argument(
        "--no-sync-host-memory",
        action="store_true",
        help="Skip automatic host-agent private memory pointer synchronization.",
    )
    parser.add_argument(
        "--install-gates",
        action="store_true",
        help="Also enable fail-closed L2 Git pre-commit hooks and L3 GitHub Actions CI gate workflow when a Living Blueprint exists (project scope only).",
    )
    parser.add_argument(
        "--run-gates",
        action="store_true",
        help="Also append --run-gates to generated pre-commit and CI checks; requires --install-gates.",
    )
    parser.add_argument(
        "--blueprint-root",
        type=Path,
        default=None,
        help="Explicit Blueprint directory for --init / --install-gates (defaults to <project>/blueprint).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite Docware-managed instruction blocks or CI workflow files even if manually edited.",
    )
    parser.add_argument(
        "--lang",
        choices=("en", "zh"),
        default=None,
        help="Language for generated project AGENTS.md, bridges, and scaffolds (auto-detected from README/MEMORY when omitted).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON result.",
    )

    args = parser.parse_args(argv)
    if args.project_path is not None:
        if args.global_scope:
            parser.error("positional project_path cannot be combined with --global")
        if (
            args.project is not None
            and args.project.expanduser().resolve() != args.project_path.expanduser().resolve()
        ):
            parser.error("conflicting positional project_path and --project")
        args.project = args.project_path
    if args.run_gates and not args.install_gates:
        parser.error("--run-gates requires --install-gates")
    if args.init_blueprint and args.project is None:
        parser.error("--init requires a target project path (e.g. `./install.sh /path/to/repo --init`)")

    home_dir = (args.home if args.home is not None else Path.home()).expanduser().resolve()
    check_bins = not args.no_path_probe
    install_mode = "symlink" if args.symlink else "copy"

    try:
        skills = resolve_requested_skills(args.skill)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.list:
        print("Available Skills:")
        for sk in skills:
            print(f"  - {sk}")
        print()
        print_agent_catalog(home_dir, check_path_bins=check_bins)
        return 0

    try:
        targets = resolve_requested_agents(
            args.agent, args.all, home_dir, check_path_bins=check_bins
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    is_project = args.project is not None
    if is_project and ALIAS_MAP["universal"] not in targets:
        targets.append(ALIAS_MAP["universal"])
    base_root = args.project.expanduser().resolve() if is_project else home_dir
    effective_lang = detect_project_language(base_root, args.lang) if is_project else (args.lang or "en")

    dir_to_agents: dict[Path, list[str]] = {}
    for target in targets:
        rel_dir = target.project_rel if is_project else target.global_rel
        abs_dir = base_root / rel_dir
        dir_to_agents.setdefault(abs_dir, []).append(target.id)

    if args.status:
        status_rows = []
        for target_dir, agent_ids in dir_to_agents.items():
            present = [sk for sk in skills if (target_dir / sk / "SKILL.md").is_file()]
            status_rows.append(
                {
                    "directory": str(target_dir),
                    "agents": agent_ids,
                    "installed_skills": present,
                }
            )
        if args.json:
            print(json.dumps({"scope_root": str(base_root), "targets": status_rows}, indent=2))
        else:
            for row in status_rows:
                joined_agents = ",".join(row["agents"])
                installed_str = (
                    ", ".join(row["installed_skills"]) if row["installed_skills"] else "none"
                )
                print(f"[{joined_agents}] {row['directory']} -> {installed_str}")
        return 0

    operations: list[dict[str, object]] = []
    succeeded_dirs: list[tuple[Path, list[str]]] = []
    blocked_dirs: list[tuple[Path, list[str], str]] = []
    cli_launcher_op: dict[str, object] | None = None

    if is_project and not args.dry_run:
        base_root.mkdir(parents=True, exist_ok=True)
        bp_target = (
            args.blueprint_root.expanduser().resolve()
            if args.blueprint_root is not None
            else (base_root / "blueprint").resolve()
        )
        with tempfile.TemporaryDirectory() as rollback_tmp:
            tx = ProjectWorkspaceTransaction(base_root)
            tx.snapshot_file(base_root / "AGENTS.md")
            tx.snapshot_file(base_root / "MEMORY.md")
            tx.snapshot_file(base_root / "docs/specs/INDEX.md")
            tx.snapshot_file(base_root / INSTALL_STATE_REL_PATH)
            tx.snapshot_file(base_root / ".github/workflows/docware-blueprint-gate.yml")
            for spec in BRIDGE_SPECS.values():
                tx.snapshot_file(base_root / spec.relative_path)
            for target_dir in dir_to_agents:
                for sk in skills:
                    tx.snapshot_skill_dest(target_dir / sk, Path(rollback_tmp))
            if args.init_blueprint and bp_target.is_relative_to(base_root):
                tx.snapshot_skill_dest(bp_target, Path(rollback_tmp))

            try:
                for target_dir, agent_ids in dir_to_agents.items():
                    for sk in skills:
                        src = SKILLS_SRC_DIR / sk
                        dest = target_dir / sk
                        if args.uninstall:
                            existed = dest.exists() or dest.is_symlink()
                            if existed:
                                remove_existing_dest(dest)
                                _prune_empty_skill_parent_dirs(dest.parent, base_root)
                            operations.append(
                                {
                                    "action": "uninstall",
                                    "skill": sk,
                                    "destination": str(dest),
                                    "agents": agent_ids,
                                    "changed": existed,
                                }
                            )
                        else:
                            install_skill_folder(src, dest, mode=install_mode, dry_run=False)
                            operations.append(
                                {
                                    "action": f"install:{install_mode}",
                                    "skill": sk,
                                    "destination": str(dest),
                                    "agents": agent_ids,
                                    "changed": True,
                                }
                            )
                    succeeded_dirs.append((target_dir, agent_ids))

                operations.extend(
                    sync_project_instructions(
                        base_root,
                        targets,
                        skills,
                        language=effective_lang,
                        dry_run=False,
                        uninstall=args.uninstall,
                        disabled=args.no_agents_md,
                        no_memory=args.no_memory,
                        force=args.force,
                    )
                )

                if args.init_blueprint and not args.uninstall:
                    if (bp_target / "blueprint.manifest.json").is_file() and not args.force:
                        bp_cmd = [
                            sys.executable,
                            str(INIT_BLUEPRINT_SCRIPT),
                            "--root",
                            str(bp_target),
                            "--upgrade-scripts",
                        ]
                    else:
                        bp_cmd = [
                            sys.executable,
                            str(INIT_BLUEPRINT_SCRIPT),
                            "--root",
                            str(bp_target),
                            "--topology",
                            "embedded",
                            "--lang",
                            effective_lang,
                            "--name",
                            base_root.name or "Project",
                            "--write-thin-pointers",
                        ]
                        if not args.no_memory:
                            bp_cmd.append("--init-memory")
                        if args.force:
                            bp_cmd.append("--force")
                    bp_res = subprocess.run(
                        bp_cmd, text=True, encoding="utf-8", errors="replace", capture_output=True, check=False
                    )
                    if bp_res.returncode != 0:
                        raise RuntimeError(
                            bp_res.stderr.strip() or bp_res.stdout.strip() or "Failed to initialize Living Blueprint"
                        )
                    operations.append(
                        {
                            "action": "init:blueprint",
                            "destination": str(bp_target),
                            "changed": True,
                        }
                    )

                if args.install_gates or args.uninstall:
                    bp_candidate = (
                        args.blueprint_root.expanduser().resolve()
                        if args.blueprint_root is not None
                        else (bp_target if args.init_blueprint else base_root)
                    )
                    gate_cmd = [
                        sys.executable,
                        str(INSTALL_GATES_SCRIPT),
                        "--root",
                        str(bp_candidate),
                        "--json",
                    ]
                    if args.force:
                        gate_cmd.append("--force")
                    if args.run_gates:
                        gate_cmd.append("--run-gates")
                    if args.uninstall:
                        gate_cmd.append("--uninstall")
                    gate_res = subprocess.run(
                        gate_cmd, text=True, encoding="utf-8", errors="replace", capture_output=True, check=False
                    )
                    if gate_res.returncode == 0:
                        gate_payload = json.loads(gate_res.stdout)
                        for gop in gate_payload.get("operations", []):
                            operations.append(
                                {
                                    "action": f"{gop['action']}:{gop['gate']}",
                                    "destination": gop.get("destination", gop["repository"]),
                                    "changed": gop["changed"],
                                }
                            )
                    elif args.install_gates and not args.uninstall:
                        raise RuntimeError(
                            gate_res.stderr.strip() or "Blueprint not found for --install-gates"
                        )

                is_temp_dir = False
                try:
                    is_temp_dir = base_root.is_relative_to(Path(tempfile.gettempdir()).resolve())
                except ValueError:
                    is_temp_dir = False
                should_sync_host = (
                    not args.uninstall
                    and not args.no_agents_md
                    and not args.no_memory
                    and not args.no_sync_host_memory
                    and (
                        args.sync_host_memory
                        or args.init_blueprint
                        or ((base_root / ".git").exists() and not is_temp_dir)
                    )
                )
                if should_sync_host:
                    sync_cmd = [
                        sys.executable,
                        str(MANAGE_MEMORY_SCRIPT),
                        "sync-host",
                        "--project",
                        str(base_root),
                        "--home",
                        str(home_dir),
                        "--json",
                    ]
                    if (bp_target / "blueprint.manifest.json").is_file():
                        sync_cmd.extend(["--root", str(bp_target)])
                    sync_res = subprocess.run(
                        sync_cmd, text=True, encoding="utf-8", errors="replace", capture_output=True, check=False
                    )
                    if sync_res.returncode == 0:
                        for hp in json.loads(sync_res.stdout).get("synced_host_memories", []):
                            operations.append(
                                {"action": "sync:host_memory_pointer", "destination": hp, "changed": True}
                            )
            except (OSError, ValueError, RuntimeError) as exc:
                tx.rollback()
                operations.clear()
                succeeded_dirs.clear()
                blocked_dirs.append((base_root, ["project-transaction-rolled-back"], str(exc)))
    else:
        for target_dir, agent_ids in dir_to_agents.items():
            try:
                for sk in skills:
                    src = SKILLS_SRC_DIR / sk
                    dest = target_dir / sk
                    if args.uninstall:
                        existed = dest.exists() or dest.is_symlink()
                        if existed and not args.dry_run:
                            remove_existing_dest(dest)
                        operations.append(
                            {
                                "action": "uninstall",
                                "skill": sk,
                                "destination": str(dest),
                                "agents": agent_ids,
                                "changed": existed,
                            }
                        )
                    else:
                        install_skill_folder(src, dest, mode=install_mode, dry_run=args.dry_run)
                        operations.append(
                            {
                                "action": f"install:{install_mode}",
                                "skill": sk,
                                "destination": str(dest),
                                "agents": agent_ids,
                                "changed": True,
                            }
                        )
                succeeded_dirs.append((target_dir, agent_ids))
            except PermissionError as exc:
                blocked_dirs.append((target_dir, agent_ids, str(exc)))

        if not is_project and not args.no_cli:
            try:
                cli_launcher_op = sync_global_cli_launcher(
                    home_dir,
                    uninstall=args.uninstall,
                    dry_run=args.dry_run,
                    force=args.force,
                )
                if cli_launcher_op is not None:
                    operations.append(cli_launcher_op)
            except PermissionError:
                pass

        if is_project:
            try:
                operations.extend(
                    sync_project_instructions(
                        base_root,
                        targets,
                        skills,
                        language=effective_lang,
                        dry_run=True,
                        uninstall=args.uninstall,
                        disabled=args.no_agents_md,
                        no_memory=args.no_memory,
                        force=args.force,
                    )
                )
            except (OSError, ValueError) as exc:
                blocked_dirs.append((base_root, ["project-instructions"], str(exc)))

    exit_code = 0 if not blocked_dirs else 1

    if args.json:
        print(
            json.dumps(
                {
                    "ok": len(blocked_dirs) == 0,
                    "dry_run": args.dry_run,
                    "scope": "project" if is_project else "global",
                    "scope_root": str(base_root),
                    "language": effective_lang,
                    "skills": skills,
                    "agents": [t.id for t in targets],
                    "operations": operations,
                    "blocked_directories": [
                        {"directory": str(d), "agents": a, "reason": r}
                        for d, a, r in blocked_dirs
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return exit_code

    prefix = "[DRY-RUN] " if args.dry_run else ""
    action_word = "Uninstalled" if args.uninstall else f"Installed ({install_mode})"
    scope_label = f"project ({base_root})" if is_project else f"global ({home_dir})"
    if succeeded_dirs:
        print(
            f"{prefix}{action_word} {len(skills)} skill(s) across {len(succeeded_dirs)} directory target(s) [{scope_label}]:"
        )
        for target_dir, agent_ids in succeeded_dirs:
            print(f"  - {target_dir}  (agents: {', '.join(agent_ids)})")
        if cli_launcher_op and cli_launcher_op.get("action") == "install:cli":
            print(f"  - CLI launcher: {cli_launcher_op['destination']}  (run `docware --help`)")

    if blocked_dirs:
        print(
            "\nBlocked or rolled-back target(s) encountered:",
            file=sys.stderr,
        )
        for target_dir, agent_ids, reason in blocked_dirs:
            print(
                f"  - {target_dir}  (targets: {', '.join(agent_ids)}) -> {reason}",
                file=sys.stderr,
            )
        print(
            "Tip: run `./install.sh` directly in your native OS terminal for global (~/) install, "
            "pass `--force` when intentionally overwriting hand-edited Docware blocks, "
            "or pass `--init` with `--install-gates` to bootstrap the Blueprint and Git/CI gates together.",
            file=sys.stderr,
        )
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
