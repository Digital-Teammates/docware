#!/usr/bin/env python3
"""Top-seam external behavior, fault-injection, and lifecycle regression test suite for `docware` v1.5.0.

Covers 30 external CLI, fault-injection, Git hook, worktree, symlink, diff-range,
zero-delta CI branch, sealed-card stationary scan, non-anchored global wildcard
scope rejection, script-upgrade hash protection + Layer 99 backup, cross-skill
write-authority coherence, AC-table, installer-rollback, and package-checksum tests.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shlex
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"
INIT_SCRIPT = SKILLS_DIR / "docware-fold" / "scripts" / "init_blueprint.py"
HEALTH_SCRIPT = SKILLS_DIR / "docware-fold" / "scripts" / "check_blueprint_health.py"
GATES_SCRIPT = SKILLS_DIR / "docware-fold" / "scripts" / "install_gates.py"
RECEIPT_SCRIPT = SKILLS_DIR / "docware-fold" / "scripts" / "record_receipt.py"
INSTALL_SCRIPT = REPO_ROOT / "scripts" / "install_skills.py"
INSTALL_SH = REPO_ROOT / "install.sh"
INSTALL_PS1 = REPO_ROOT / "install.ps1"
PACKAGE_SCRIPT = REPO_ROOT / "scripts" / "package_zips.py"

EXPECTED_SKILLS = (
    "docware-audit",
    "docware-fold",
    "docware-plan",
    "docware-exec",
)


def run_cli(
    cmd: list[str],
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    merged_env.setdefault("PYTHONUTF8", "1")
    merged_env.setdefault("PYTHONIOENCODING", "utf-8")
    if env:
        merged_env.update(env)
    return subprocess.run(
        cmd,
        cwd=str(cwd or REPO_ROOT),
        env=merged_env,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )


def init_git_repo(repo_dir: Path) -> dict[str, str]:
    git_env = {
        "GIT_AUTHOR_NAME": "Docware Test",
        "GIT_AUTHOR_EMAIL": "test@docware.local",
        "GIT_COMMITTER_NAME": "Docware Test",
        "GIT_COMMITTER_EMAIL": "test@docware.local",
    }
    res = run_cli(["git", "init", "-b", "main"], cwd=repo_dir, env=git_env)
    if res.returncode != 0:
        res = run_cli(["git", "init"], cwd=repo_dir, env=git_env)
        if res.returncode != 0:
            raise RuntimeError(f"git init failed: {res.stderr}")
        run_cli(["git", "symbolic-ref", "HEAD", "refs/heads/main"], cwd=repo_dir, env=git_env)
    return git_env


class TestSkillPackageIntegrity(unittest.TestCase):
    def test_all_four_docware_skills_follow_open_standard(self) -> None:
        marketplace = json.loads(
            (REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8")
        )
        self.assertEqual(marketplace["name"], "docware")
        self.assertEqual(marketplace["metadata"]["version"], "1.5.0")
        self.assertEqual(
            marketplace["plugins"][0]["skills"],
            [f"./skills/{name}" for name in EXPECTED_SKILLS],
        )

        for name in EXPECTED_SKILLS:
            skill_md = SKILLS_DIR / name / "SKILL.md"
            self.assertTrue(skill_md.is_file(), f"Missing {skill_md}")
            content = skill_md.read_text(encoding="utf-8")
            lines = content.splitlines()

            self.assertLess(len(lines), 500, f"{name}/SKILL.md exceeds 500 lines")
            self.assertNotIn("—", content, f"{name}/SKILL.md contains em-dash")
            self.assertNotIn("–", content, f"{name}/SKILL.md contains en-dash")

            self.assertEqual(lines[0].strip(), "---")
            end_fm = lines[1:].index("---") + 1
            fm_text = "\n".join(lines[1:end_fm])
            self.assertRegex(fm_text, rf"(?m)^name:\s*{re.escape(name)}\s*$")
            desc_match = re.search(r'(?m)^description:\s*"?(.+?)"?\s*$', fm_text)
            self.assertIsNotNone(desc_match, f"{name} missing description")
            assert desc_match is not None
            self.assertLess(len(desc_match.group(1)), 1024)

            in_code = False
            for idx, line in enumerate(lines[end_fm + 1 :], start=end_fm + 2):
                stripped = line.strip()
                if stripped.startswith("```"):
                    in_code = not in_code
                    continue
                if in_code:
                    continue
                is_list_item = bool(re.match(r"^([-*]|\d+\.)\s+", stripped))
                if is_list_item and idx >= 2:
                    prev = lines[idx - 2].strip()
                    prev_is_list = bool(re.match(r"^([-*]|\d+\.)\s+", prev))
                    prev_is_indented_continuation = lines[idx - 2].startswith("  ")
                    self.assertTrue(
                        prev == "" or prev_is_list or prev_is_indented_continuation,
                        f"{name}/SKILL.md line {idx} starts a list without preceding blank line (prev={prev!r})",
                    )

    def test_lifecycle_routing_metrics_and_circuit_breaker_protocol_coherence(self) -> None:
        en_tpl = (REPO_ROOT / "templates" / "project-AGENTS.md").read_text(encoding="utf-8")
        zh_tpl = (REPO_ROOT / "templates" / "project-AGENTS.zh-CN.md").read_text(encoding="utf-8")
        for required_en in (
            "docware-plan",
            "docware-exec",
            "docware-fold",
            "ALL five",
            "scope:",
            "L1",
            "L2",
            "L3",
        ):
            self.assertIn(required_en, en_tpl)
        for required_zh in (
            "docware-plan",
            "docware-exec",
            "docware-fold",
            "5 条红线",
            "scope:",
            "L1",
            "L2",
            "L3",
        ):
            self.assertIn(required_zh, zh_tpl)

        exec_md = (SKILLS_DIR / "docware-exec" / "SKILL.md").read_text(encoding="utf-8")
        card_spec = (
            SKILLS_DIR / "docware-plan" / "references" / "migration-card-spec.md"
        ).read_text(encoding="utf-8")
        handover_spec = (
            SKILLS_DIR / "docware-exec" / "references" / "worker-handover-protocol.md"
        ).read_text(encoding="utf-8")
        for doc_text in (exec_md, card_spec, handover_spec):
            self.assertIn("blocked_by_env", doc_text)
            self.assertIn("circuit_broken", doc_text)
            self.assertIn("circuit_reset", doc_text)

        metrics_doc = REPO_ROOT / "METRICS.md"
        self.assertTrue(metrics_doc.is_file())
        metrics_text = metrics_doc.read_text(encoding="utf-8")
        self.assertIn("Cross-Session Takeover Success Rate", metrics_text)
        self.assertIn("Reverts & Rollbacks", metrics_text)

        readme_en = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        readme_zh = (REPO_ROOT / "README.zh-CN.md").read_text(encoding="utf-8")
        self.assertIn("METRICS.md", readme_en)
        self.assertIn("METRICS.md", readme_zh)
        self.assertNotIn("Roadmap Scalability", readme_en)
        self.assertNotIn("大规模知识索引演进", readme_zh)

    def test_cross_skill_write_permissions_and_no_overclaim_wording_contracts(self) -> None:
        marketplace = json.loads(
            (REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8")
        )
        self.assertEqual(marketplace["metadata"]["version"], "1.5.0")

        example_manifest = json.loads(
            (
                SKILLS_DIR / "docware-fold" / "assets" / "blueprint.manifest.example.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(example_manifest["checker_min_version"], "1.5.0")
        patterns = set(
            example_manifest.get("guardrails", {}).get("one_way_door_patterns", [])
        )
        expected_default_patterns = {
            "migrations/",
            "alembic/",
            "prisma/migrations",
            "DROP TABLE",
            "ALTER TABLE",
            "auth/",
            "security/",
        }
        self.assertTrue(
            expected_default_patterns.issubset(patterns),
            f"Missing default patterns in example manifest: {expected_default_patterns - patterns}",
        )

        audit_skill = (SKILLS_DIR / "docware-audit" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("Only docware-fold writes the Blueprint", audit_skill)
        self.assertNotIn("author Layers 1 through 4", audit_skill)
        for required_token in (
            "docware-fold",
            "docware-plan",
            "docware-exec",
            "--require-smoke-gate",
        ):
            self.assertIn(required_token, audit_skill)

        adr_0002 = (
            REPO_ROOT
            / "docs"
            / "adr"
            / "0002-manifest-driven-dual-topology-and-mandatory-smoke-gate.md"
        ).read_text(encoding="utf-8")
        self.assertIn("--require-smoke-gate", adr_0002)

        readme_en = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("updates Layers 1–4 atomically", readme_en)

        glossary = (REPO_ROOT / "GLOSSARY.md").read_text(encoding="utf-8")
        self.assertNotIn("Scheduled by docware-plan", glossary)

        readme_zh = (REPO_ROOT / "README.zh-CN.md").read_text(encoding="utf-8")
        self.assertNotIn("Plan 建卡排期", readme_zh)

        project_agents_tpl = (REPO_ROOT / "templates" / "project-AGENTS.md").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("schedules Layer 4 cards", project_agents_tpl)

        plan_skill = (SKILLS_DIR / "docware-plan" / "SKILL.md").read_text(encoding="utf-8")
        exec_skill = (SKILLS_DIR / "docware-exec" / "SKILL.md").read_text(encoding="utf-8")
        fold_skill = (SKILLS_DIR / "docware-fold" / "SKILL.md").read_text(encoding="utf-8")
        handover_proto = (
            SKILLS_DIR / "docware-exec" / "references" / "worker-handover-protocol.md"
        ).read_text(encoding="utf-8")
        project_agents_zh_tpl = (
            REPO_ROOT / "templates" / "project-AGENTS.zh-CN.md"
        ).read_text(encoding="utf-8")

        self.assertIn("Never infer, fabricate, or pre-fill `approved_by_human", plan_skill)
        self.assertIn("Never infer or self-fill `approved_by_human", exec_skill)
        self.assertIn("Zero-Doc / Minimal-Doc Codebase", audit_skill)
        self.assertIn("Dynamic Drift Re-Audit Lane", audit_skill)
        self.assertIn("Mandatory Initialization Reconciliation on Non-Empty Repos", fold_skill)
        self.assertIn("Diff-Against-Blueprint Parity Check", fold_skill)
        self.assertIn("Feed Persistent Project & Host Memory", fold_skill)
        self.assertIn("Probe Target-Seam Drift", plan_skill)
        self.assertIn("discovered_drift_or_pitfalls", handover_proto)
        self.assertIn("Mandatory Code-Doc Reconciliation on Initialization", project_agents_tpl)
        self.assertIn("初始化必做代码与文档一轮对齐", project_agents_zh_tpl)
        self.assertIn("动态发现漂移与持久记忆同步", project_agents_zh_tpl)

    def test_standalone_skills_have_zero_broken_or_cross_skill_reference_links(self) -> None:
        skill_owned_refs: dict[str, set[str]] = {}
        for name in EXPECTED_SKILLS:
            ref_dir = SKILLS_DIR / name / "references"
            skill_owned_refs[name] = (
                {p.name for p in ref_dir.glob("*.md") if p.is_file()}
                if ref_dir.is_dir()
                else set()
            )

        for name in EXPECTED_SKILLS:
            skill_root = SKILLS_DIR / name
            foreign_ref_names = set().union(
                *(refs for other, refs in skill_owned_refs.items() if other != name)
            ) - skill_owned_refs[name]
            for md_file in sorted(skill_root.rglob("*.md")):
                text = md_file.read_text(encoding="utf-8")
                for rel_ref in re.findall(r"\breferences/([A-Za-z0-9._-]+\.md)\b", text):
                    self.assertTrue(
                        (skill_root / "references" / rel_ref).is_file(),
                        f"{md_file} references missing local file references/{rel_ref}",
                    )
                for foreign_name in sorted(foreign_ref_names):
                    self.assertNotIn(
                        foreign_name,
                        text,
                        f"{md_file} references cross-skill file '{foreign_name}' unavailable in standalone {name} package",
                    )


class TestBlueprintInitAndHealthSeam(unittest.TestCase):
    def test_standalone_zh_init_and_all_six_violation_detections(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            backend = ws / "app-backend"
            frontend = ws / "app-frontend"
            backend.mkdir()
            frontend.mkdir()
            (backend / "AGENTS.md").write_text("Legacy long instructions\n" * 40, encoding="utf-8")

            bp_root = ws / "App-Blueprint"
            res = run_cli(
                [
                    sys.executable,
                    str(INIT_SCRIPT),
                    "--root",
                    str(bp_root),
                    "--topology",
                    "standalone",
                    "--lang",
                    "zh",
                    "--name",
                    "TestApp",
                    "--managed-repo",
                    "../app-backend",
                    "--managed-repo",
                    "../app-frontend",
                    "--require-smoke-gate",
                    "--write-thin-pointers",
                ]
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            manifest_path = bp_root / "blueprint.manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["collaboration_mode"], "solo")
            self.assertEqual(manifest["checker_min_version"], "1.5.0")
            self.assertTrue(manifest["guardrails"]["enforce_one_way_door_approval"])
            self.assertTrue((bp_root / "scripts" / ".docware-scripts.json").is_file())

            bundled_checker = bp_root / "scripts" / "check_blueprint_health.py"
            ok_res = run_cli([sys.executable, str(bundled_checker), "--json"])
            self.assertEqual(ok_res.returncode, 0, ok_res.stdout)
            report = json.loads(ok_res.stdout)
            self.assertTrue(report["ok"])
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["checker_version"], "1.5.0")

            manifest["guardrails"]["forbidden_terms"] = ["禁用旧空间词"]
            manifest_path.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )

            overview = bp_root / "01-活态产品终态书" / "00-产品全景与核心原则.md"
            overview.write_text(
                overview.read_text(encoding="utf-8")
                + "\n这里混入了禁用旧空间词。\n"
                + "原定为旧逻辑。\n"
                + "SELECT id FROM users;\n",
                encoding="utf-8",
            )
            board = bp_root / "04-实时构建状态快照" / "00-当前断点与待拍板看板.md"
            board.write_text(
                board.read_text(encoding="utf-8") + ("\n- 膨胀行" * 105),
                encoding="utf-8",
            )
            (frontend / "AGENTS.md").write_text("超长指针\n" * 35, encoding="utf-8")
            (bp_root / "04-实时构建状态快照" / "01-验收封存对齐表.md").write_text(
                "# 验收封存对齐表\n\n| **AC-99** | 断链测试 | **待验证** | - |\n",
                encoding="utf-8",
            )

            fail_res = run_cli([sys.executable, str(bundled_checker), "--json"])
            self.assertEqual(fail_res.returncode, 1)
            fail_report = json.loads(fail_res.stdout)
            self.assertEqual(fail_report["status"], "VIOLATION")
            joined_errors = "\n".join(fail_report["errors"])
            for expected_code in (
                "[FORBIDDEN_TERM]",
                "[PATCH_RESIDUE]",
                "[CODE_LEAK]",
                "[LINE_LIMIT]",
                "[THIN_POINTER_LIMIT]",
                "[AC_PARITY]",
            ):
                self.assertIn(expected_code, joined_errors)
            manifest_path = bp_root / "blueprint.manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertTrue(manifest["enforce_contract_map"])
            self.assertTrue((bp_root / manifest["paths"]["contract_map_file"]).is_file())
            self.assertTrue((bp_root / manifest["paths"]["reconciliation_file"]).is_file())
            board = (bp_root / "04-实时构建状态快照/00-当前断点与待拍板看板.md").read_text(encoding="utf-8")
            self.assertIn("DRIFT", board)

    def test_embedded_en_init_passes_health_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mono = Path(tmp) / "monorepo"
            mono.mkdir()
            bp_dir = mono / "blueprint"
            res = run_cli(
                [
                    sys.executable,
                    str(INIT_SCRIPT),
                    "--root",
                    str(bp_dir),
                    "--topology",
                    "embedded",
                    "--lang",
                    "en",
                    "--name",
                    "MonoService",
                    "--write-thin-pointers",
                ]
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertTrue((mono / "AGENTS.md").is_file())
            chk = run_cli([sys.executable, str(HEALTH_SCRIPT), "--root", str(bp_dir)])
            self.assertEqual(chk.returncode, 0, chk.stdout)

    def test_deep_ac_table_validation_catches_duplicates_incomplete_cells_and_unverified_seals(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bp_dir = Path(tmp) / "bp"
            run_cli(
                [
                    sys.executable,
                    str(INIT_SCRIPT),
                    "--root",
                    str(bp_dir),
                    "--topology",
                    "standalone",
                    "--lang",
                    "en",
                    "--name",
                    "DeepAC",
                ]
            )
            ac_matrix = bp_dir / "03-contract-baseline" / "04-acceptance-criteria-matrix.md"
            ac_seal = bp_dir / "04-build-snapshot" / "01-acceptance-seal-table.md"

            ac_matrix.write_text(
                ac_matrix.read_text(encoding="utf-8")
                + "| **AC-01** | Duplicate row | Given X | When Y | Then Z |\n"
                + "| **AC-02** | Cancel order | Given order | TBD | Then 409 |\n",
                encoding="utf-8",
            )
            ac_seal.write_text(
                ac_seal.read_text(encoding="utf-8")
                + "| **AC-02** | Cancel order | **SEALED** | - |\n",
                encoding="utf-8",
            )

            chk = run_cli([sys.executable, str(HEALTH_SCRIPT), "--root", str(bp_dir), "--json"])
            self.assertEqual(chk.returncode, 1)
            joined = "\n".join(json.loads(chk.stdout)["errors"])
            self.assertIn("[AC_DUPLICATE]", joined)
            self.assertIn("[AC_INCOMPLETE]", joined)
            self.assertIn("[AC_UNVERIFIED_SEAL]", joined)

    def test_checker_min_version_mismatch_fails_closed_with_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bp_dir = Path(tmp) / "bp"
            run_cli(
                [
                    sys.executable,
                    str(INIT_SCRIPT),
                    "--root",
                    str(bp_dir),
                    "--topology",
                    "standalone",
                    "--lang",
                    "en",
                    "--name",
                    "FutureVer",
                ]
            )
            manifest_path = bp_dir / "blueprint.manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["checker_min_version"] = "99.0.0"
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

            chk = run_cli([sys.executable, str(HEALTH_SCRIPT), "--root", str(bp_dir), "--json"])
            self.assertEqual(chk.returncode, 2)
            payload = json.loads(chk.stdout)
            self.assertFalse(payload["ok"])
            self.assertEqual(payload["status"], "CHECK_ERROR")
            self.assertIn("[CHECKER_VERSION_MISMATCH]", "\n".join(payload["errors"]))

    def test_init_blueprint_upgrade_scripts_refreshes_checker_and_gates_without_touching_layers(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            missing_bp = ws / "nonexistent-bp"
            missing_res = run_cli(
                [sys.executable, str(INIT_SCRIPT), "--root", str(missing_bp), "--upgrade-scripts"]
            )
            self.assertEqual(missing_res.returncode, 2)

            repo = ws / "app"
            repo.mkdir()
            init_git_repo(repo)
            bp_dir = repo / "blueprint"
            run_cli(
                [
                    sys.executable,
                    str(INIT_SCRIPT),
                    "--root",
                    str(bp_dir),
                    "--topology",
                    "embedded",
                    "--lang",
                    "en",
                    "--name",
                    "UpgradeTarget",
                    "--write-thin-pointers",
                ]
            )

            # Simulate an unmodified older v1.4.0 Blueprint whose script matches its recorded .docware-scripts.json SHA-256
            manifest_path = bp_dir / "blueprint.manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["checker_min_version"] = "1.4.0"
            manifest["guardrails"]["forbidden_terms"] = ["CustomForbiddenTerm"]
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

            overview_path = bp_dir / "01-end-state-spec" / "00-product-overview.md"
            custom_overview = "# Custom Domain Truth\n\nUser-authored Layer 1 product rules.\n"
            overview_path.write_text(custom_overview, encoding="utf-8")

            stale_content = "# simulated unmodified 1.4.0 checker\n"
            checker_path = bp_dir / "scripts" / "check_blueprint_health.py"
            checker_path.write_text(stale_content, encoding="utf-8")
            scripts_meta_path = bp_dir / "scripts" / ".docware-scripts.json"
            scripts_meta = json.loads(scripts_meta_path.read_text(encoding="utf-8"))
            scripts_meta["docware_version"] = "1.4.0"
            scripts_meta["scripts_sha256"]["check_blueprint_health.py"] = hashlib.sha256(
                stale_content.encode("utf-8")
            ).hexdigest()
            scripts_meta_path.write_text(json.dumps(scripts_meta, indent=2) + "\n", encoding="utf-8")

            upg = run_cli(
                [
                    sys.executable,
                    str(INIT_SCRIPT),
                    "--root",
                    str(bp_dir),
                    "--upgrade-scripts",
                    "--install-gates",
                ]
            )
            self.assertEqual(upg.returncode, 0, upg.stderr)
            self.assertEqual(overview_path.read_text(encoding="utf-8"), custom_overview)

            upgraded_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(upgraded_manifest["checker_min_version"], "1.5.0")
            self.assertEqual(
                upgraded_manifest["guardrails"]["forbidden_terms"],
                ["CustomForbiddenTerm"],
            )

            wf_text = (repo / ".github/workflows/docware-blueprint-gate.yml").read_text(
                encoding="utf-8"
            )
            self.assertIn('ZERO_DELTA="0"', wf_text)

            chk = run_cli(
                [sys.executable, str(bp_dir / "scripts" / "check_blueprint_health.py"), "--json"]
            )
            self.assertEqual(chk.returncode, 0, chk.stdout)
            self.assertEqual(json.loads(chk.stdout)["checker_version"], "1.5.0")

    def test_init_blueprint_upgrade_scripts_protects_local_modifications_and_force_preserves_multi_version_backups(
        self,
    ) -> None:
        lang_archives = (
            ("en", "99-historical-archive"),
            ("zh", "99-历史归档与过程留痕"),
        )
        custom_hook_v1 = "# user custom team hook logic v1\n"
        custom_hook_v2 = "# user custom team hook logic v2\n"

        with tempfile.TemporaryDirectory() as tmp:
            for lang, archive_dir_name in lang_archives:
                with self.subTest(lang=lang):
                    bp_dir = Path(tmp) / f"bp_{lang}"
                    init_res = run_cli(
                        [
                            sys.executable,
                            str(INIT_SCRIPT),
                            "--root",
                            str(bp_dir),
                            "--topology",
                            "standalone",
                            "--lang",
                            lang,
                            "--name",
                            f"Guard_{lang}",
                        ]
                    )
                    self.assertEqual(init_res.returncode, 0, init_res.stderr)

                    scripts_meta_path = bp_dir / "scripts" / ".docware-scripts.json"
                    self.assertTrue(scripts_meta_path.is_file())
                    meta = json.loads(scripts_meta_path.read_text(encoding="utf-8"))
                    self.assertEqual(meta["docware_version"], "1.5.0")
                    receipt_file = bp_dir / "scripts" / "record_receipt.py"
                    self.assertTrue(receipt_file.is_file())
                    self.assertEqual(
                        hashlib.sha256(receipt_file.read_bytes()).hexdigest(),
                        hashlib.sha256(RECEIPT_SCRIPT.read_bytes()).hexdigest(),
                    )

                    checker_file = bp_dir / "scripts" / "check_blueprint_health.py"
                    clean_bundled = checker_file.read_text(encoding="utf-8")
                    modified_v1 = clean_bundled + custom_hook_v1
                    checker_file.write_text(modified_v1, encoding="utf-8")

                    # Without --force: upgrade MUST fail closed (exit 1) and preserve user's custom script
                    blocked_res = run_cli(
                        [
                            sys.executable,
                            str(INIT_SCRIPT),
                            "--root",
                            str(bp_dir),
                            "--upgrade-scripts",
                        ]
                    )
                    self.assertEqual(
                        blocked_res.returncode, 1, blocked_res.stdout + blocked_res.stderr
                    )
                    self.assertIn("[USER_MODIFIED_BUNDLED_SCRIPT]", blocked_res.stderr)
                    self.assertEqual(checker_file.read_text(encoding="utf-8"), modified_v1)

                    # First --force upgrade: archives custom v1 under Layer 99 and restores bundled v1.5.0
                    forced_v1 = run_cli(
                        [
                            sys.executable,
                            str(INIT_SCRIPT),
                            "--root",
                            str(bp_dir),
                            "--upgrade-scripts",
                            "--force",
                        ]
                    )
                    self.assertEqual(forced_v1.returncode, 0, forced_v1.stderr)

                    backup_dir = bp_dir / archive_dir_name / "pre-upgrade-scripts"
                    backups_after_v1 = sorted(backup_dir.glob("check_blueprint_health.*-*.py"))
                    self.assertEqual(len(backups_after_v1), 1)
                    self.assertIn(custom_hook_v1, backups_after_v1[0].read_text(encoding="utf-8"))
                    self.assertEqual(checker_file.read_text(encoding="utf-8"), clean_bundled)

                    # Second distinct customization + --force upgrade: MUST preserve v1 backup AND add v2 backup
                    modified_v2 = clean_bundled + custom_hook_v2
                    checker_file.write_text(modified_v2, encoding="utf-8")
                    forced_v2 = run_cli(
                        [
                            sys.executable,
                            str(INIT_SCRIPT),
                            "--root",
                            str(bp_dir),
                            "--upgrade-scripts",
                            "--force",
                        ]
                    )
                    self.assertEqual(forced_v2.returncode, 0, forced_v2.stderr)

                    backups_after_v2 = sorted(backup_dir.glob("check_blueprint_health.*-*.py"))
                    self.assertEqual(
                        len(backups_after_v2),
                        2,
                        f"Expected 2 distinct historical backups, got {backups_after_v2}",
                    )
                    combined_backup_texts = [p.read_text(encoding="utf-8") for p in backups_after_v2]
                    self.assertTrue(any(custom_hook_v1 in t for t in combined_backup_texts))
                    self.assertTrue(any(custom_hook_v2 in t for t in combined_backup_texts))
                    self.assertEqual(checker_file.read_text(encoding="utf-8"), clean_bundled)

                    # Re-applying identical v2 bytes reuses existing matching hash backup without duplication
                    checker_file.write_text(modified_v2, encoding="utf-8")
                    forced_dup = run_cli(
                        [
                            sys.executable,
                            str(INIT_SCRIPT),
                            "--root",
                            str(bp_dir),
                            "--upgrade-scripts",
                            "--force",
                        ]
                    )
                    self.assertEqual(forced_dup.returncode, 0, forced_dup.stderr)
                    self.assertEqual(
                        len(sorted(backup_dir.glob("check_blueprint_health.*-*.py"))), 2
                    )

                    refreshed_meta = json.loads(scripts_meta_path.read_text(encoding="utf-8"))
                    self.assertEqual(
                        refreshed_meta["scripts_sha256"]["check_blueprint_health.py"],
                        hashlib.sha256(checker_file.read_bytes()).hexdigest(),
                    )

    def test_upgrade_and_init_fail_closed_when_bundled_script_missing_and_report_two_phase_gate_status(
        self,
    ) -> None:
        import shutil as _shutil

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            repo = ws / "app"
            repo.mkdir()
            init_git_repo(repo)
            bp_dir = repo / "blueprint"
            init_res = run_cli(
                [
                    sys.executable,
                    str(INIT_SCRIPT),
                    "--root",
                    str(bp_dir),
                    "--topology",
                    "embedded",
                    "--lang",
                    "en",
                    "--name",
                    "FaultTarget",
                    "--write-thin-pointers",
                ]
            )
            self.assertEqual(init_res.returncode, 0, init_res.stderr)

            # Simulate an older v1.4.0 Blueprint on disk
            manifest_path = bp_dir / "blueprint.manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["checker_min_version"] = "1.4.0"
            manifest_raw_before = json.dumps(manifest, indent=2) + "\n"
            manifest_path.write_text(manifest_raw_before, encoding="utf-8")

            old_checker = "# simulated older 1.4.0 checker\n"
            checker_dst = bp_dir / "scripts" / "check_blueprint_health.py"
            gates_dst = bp_dir / "scripts" / "install_gates.py"
            checker_dst.write_text(old_checker, encoding="utf-8")
            old_gates_bytes = gates_dst.read_bytes()

            scripts_meta_path = bp_dir / "scripts" / ".docware-scripts.json"
            scripts_meta = json.loads(scripts_meta_path.read_text(encoding="utf-8"))
            scripts_meta["docware_version"] = "1.4.0"
            scripts_meta["scripts_sha256"]["check_blueprint_health.py"] = hashlib.sha256(
                old_checker.encode("utf-8")
            ).hexdigest()
            meta_raw_before = json.dumps(scripts_meta, indent=2) + "\n"
            scripts_meta_path.write_text(meta_raw_before, encoding="utf-8")

            # Fault injection: missing any required bundled script fails closed
            for missing_script in ("check_blueprint_health.py", "install_gates.py", "record_receipt.py", "manage_memory.py", "docware_cli.py"):
                with self.subTest(missing_bundled_script=missing_script):
                    broken_scripts_dir = ws / f"broken_{missing_script}"
                    _shutil.copytree(INIT_SCRIPT.parent, broken_scripts_dir)
                    (broken_scripts_dir / missing_script).unlink()
                    broken_init = broken_scripts_dir / "init_blueprint.py"

                    upg_fail = run_cli(
                        [
                            sys.executable,
                            str(broken_init),
                            "--root",
                            str(bp_dir),
                            "--upgrade-scripts",
                            "--force",
                        ]
                    )
                    self.assertEqual(upg_fail.returncode, 2, upg_fail.stdout + upg_fail.stderr)
                    self.assertIn("[MISSING_BUNDLED_SCRIPT]", upg_fail.stderr)
                    self.assertIn(missing_script, upg_fail.stderr)
                    # Manifest, .docware-scripts.json, target scripts, and Layer 99 MUST stay untouched
                    self.assertEqual(manifest_path.read_text(encoding="utf-8"), manifest_raw_before)
                    self.assertEqual(scripts_meta_path.read_text(encoding="utf-8"), meta_raw_before)
                    self.assertEqual(checker_dst.read_text(encoding="utf-8"), old_checker)
                    self.assertEqual(gates_dst.read_bytes(), old_gates_bytes)
                    self.assertFalse(
                        (bp_dir / "99-historical-archive" / "pre-upgrade-scripts").exists()
                    )

                    fresh_bp = ws / f"fresh_{missing_script}"
                    init_fail = run_cli(
                        [
                            sys.executable,
                            str(broken_init),
                            "--root",
                            str(fresh_bp),
                            "--topology",
                            "standalone",
                            "--lang",
                            "en",
                        ]
                    )
                    self.assertEqual(init_fail.returncode, 2)
                    self.assertIn("[MISSING_BUNDLED_SCRIPT]", init_fail.stderr)
                    self.assertFalse(fresh_bp.exists())

            # Two-phase feedback: Phase 1 script upgrade succeeds while Phase 2 gate install fails on unmanaged CI workflow
            unmanaged_wf = repo / ".github" / "workflows" / "docware-blueprint-gate.yml"
            unmanaged_wf.parent.mkdir(parents=True, exist_ok=True)
            unmanaged_wf.write_text("name: Custom Unmanaged Workflow\n", encoding="utf-8")

            two_phase_fail = run_cli(
                [
                    sys.executable,
                    str(INIT_SCRIPT),
                    "--root",
                    str(bp_dir),
                    "--upgrade-scripts",
                    "--install-gates",
                ]
            )
            self.assertEqual(two_phase_fail.returncode, 1)
            self.assertIn("[PHASE 1/2]", two_phase_fail.stdout)
            self.assertIn("[GATE_INSTALL_FAILED]", two_phase_fail.stderr)
            self.assertEqual(
                json.loads(manifest_path.read_text(encoding="utf-8"))["checker_min_version"],
                "1.5.0",
            )
            chk_after_p1 = run_cli([sys.executable, str(checker_dst), "--root", str(bp_dir)])
            self.assertEqual(chk_after_p1.returncode, 0, chk_after_p1.stdout + chk_after_p1.stderr)


class TestMultiAgentInstallerAndPackagerSeam(unittest.TestCase):
    def test_global_and_project_install_across_global_and_domestic_agents(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp) / "home"
            fake_home.mkdir()
            for marker in (
                ".gemini/antigravity",
                ".claude",
                ".codex",
                ".trae-cn",
                ".codebuddy",
                ".qoder",
            ):
                (fake_home / marker).mkdir(parents=True)

            res = run_cli(
                [
                    "bash",
                    str(INSTALL_SH),
                    "--home",
                    str(fake_home),
                    "--no-path-probe",
                    "--json",
                ]
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            for expected_agent in (
                "agy",
                "claude",
                "codex",
                "trae-cn",
                "codebuddy",
                "qoder",
                "universal",
            ):
                self.assertIn(expected_agent, payload["agents"])

            proj = Path(tmp) / "my-project"
            proj.mkdir()
            proj_res = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "-p",
                    str(proj),
                    "-a",
                    "agy,claude,codex,cn",
                    "--symlink",
                ]
            )
            self.assertEqual(proj_res.returncode, 0, proj_res.stderr)
            self.assertTrue((proj / ".agents" / "skills" / "docware-fold").is_symlink())
            self.assertTrue((proj / ".claude" / "skills" / "docware-fold").is_symlink())
            self.assertTrue((proj / ".trae" / "skills" / "docware-fold").is_symlink())

    def test_project_uninstall_never_touches_global_skills_and_ps1_mirrors_cli_flags(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp) / "home"
            fake_home.mkdir()
            project = Path(tmp) / "project"
            project.mkdir()

            g_res = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--home",
                    str(fake_home),
                    "-a",
                    "claude,codex",
                ]
            )
            self.assertEqual(g_res.returncode, 0, g_res.stderr)

            p_res = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--home",
                    str(fake_home),
                    "--project",
                    str(project),
                    "-a",
                    "claude,codex",
                ]
            )
            self.assertEqual(p_res.returncode, 0, p_res.stderr)
            self.assertTrue((project / ".agents" / ".docware-install.json").is_file())

            u_res = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--home",
                    str(fake_home),
                    "--project",
                    str(project),
                    "-a",
                    "claude,codex",
                    "--uninstall",
                ]
            )
            self.assertEqual(u_res.returncode, 0, u_res.stderr)
            self.assertFalse((project / "AGENTS.md").exists())
            self.assertFalse((project / ".agents" / ".docware-install.json").exists())
            for sk in EXPECTED_SKILLS:
                self.assertTrue((fake_home / ".claude" / "skills" / sk / "SKILL.md").is_file())
                self.assertTrue((fake_home / ".codex" / "skills" / sk / "SKILL.md").is_file())

        ps1_text = INSTALL_PS1.read_text(encoding="utf-8")
        for expected_cli_flag in (
            "--agent",
            "--all",
            "--skill",
            "--project",
            "--blueprint-root",
            "--home",
            "--no-path-probe",
            "--copy",
            "--symlink",
            "--uninstall",
            "--list",
            "--status",
            "--dry-run",
            "--no-agents-md",
            "--install-gates",
            "--run-gates",
            "--force",
            "--json",
            "--lang",
        ):
            self.assertIn(expected_cli_flag, ps1_text, f"install.ps1 missing {expected_cli_flag}")

    def test_zip_packager_detects_source_drift_and_orphan_archives_and_prunes_on_rebuild(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "dist"
            res = run_cli([sys.executable, str(PACKAGE_SCRIPT), "--out", str(out_dir)])
            self.assertEqual(res.returncode, 0, res.stderr)

            verify_ok = run_cli(
                [sys.executable, str(PACKAGE_SCRIPT), "--out", str(out_dir), "--verify"]
            )
            self.assertEqual(verify_ok.returncode, 0, verify_ok.stderr)

            orphan_folder = out_dir / "folder-zips" / "retired-legacy-skill.zip"
            orphan_flat = out_dir / "flat-zips" / "retired-legacy-skill.zip"
            with zipfile.ZipFile(orphan_folder, "w") as zf:
                zf.writestr("retired-legacy-skill/SKILL.md", "old\n")
            with zipfile.ZipFile(orphan_flat, "w") as zf:
                zf.writestr("SKILL.md", "old\n")

            verify_orphan = run_cli(
                [sys.executable, str(PACKAGE_SCRIPT), "--out", str(out_dir), "--verify"]
            )
            self.assertEqual(verify_orphan.returncode, 1)
            self.assertIn("[ORPHAN_ARCHIVE]", verify_orphan.stderr)

            rebuild = run_cli([sys.executable, str(PACKAGE_SCRIPT), "--out", str(out_dir)])
            self.assertEqual(rebuild.returncode, 0, rebuild.stderr)
            self.assertFalse(orphan_folder.exists())
            self.assertFalse(orphan_flat.exists())
            verify_clean = run_cli(
                [sys.executable, str(PACKAGE_SCRIPT), "--out", str(out_dir), "--verify"]
            )
            self.assertEqual(verify_clean.returncode, 0, verify_clean.stderr)

            stale_zip = out_dir / "flat-zips" / "docware-exec.zip"
            with zipfile.ZipFile(stale_zip, "w") as zf:
                zf.writestr("SKILL.md", "stale outdated content\n")
            verify_drift = run_cli(
                [sys.executable, str(PACKAGE_SCRIPT), "--out", str(out_dir), "--verify"]
            )
            self.assertEqual(verify_drift.returncode, 1)
            self.assertIn("[SOURCE_ARCHIVE_DRIFT]", verify_drift.stderr)

    def test_zip_packager_verify_validates_manifest_files_sha256_file_count_and_non_empty_zip_hashes(
        self,
    ) -> None:
        self.assertNotIn(
            "cryptographically verify", PACKAGE_SCRIPT.read_text(encoding="utf-8")
        )
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "dist"
            res = run_cli([sys.executable, str(PACKAGE_SCRIPT), "--out", str(out_dir)])
            self.assertEqual(res.returncode, 0, res.stderr)
            manifest_path = out_dir / "manifest.json"
            clean_manifest_raw = manifest_path.read_text(encoding="utf-8")

            # 1. Tampering files_sha256 in manifest.json (while ZIPs stay valid) MUST fail --verify
            tampered_files = json.loads(clean_manifest_raw)
            tampered_files["skills"]["docware-fold"]["files_sha256"]["SKILL.md"] = "0" * 64
            manifest_path.write_text(json.dumps(tampered_files, indent=2), encoding="utf-8")
            bad_files = run_cli(
                [sys.executable, str(PACKAGE_SCRIPT), "--out", str(out_dir), "--verify"]
            )
            self.assertEqual(bad_files.returncode, 1)
            self.assertIn("[MANIFEST_FILES_HASH_MISMATCH]", bad_files.stderr)

            # 2. Tampering file_count in manifest.json MUST fail --verify
            tampered_count = json.loads(clean_manifest_raw)
            tampered_count["skills"]["docware-fold"]["file_count"] = 999
            manifest_path.write_text(json.dumps(tampered_count, indent=2), encoding="utf-8")
            bad_count = run_cli(
                [sys.executable, str(PACKAGE_SCRIPT), "--out", str(out_dir), "--verify"]
            )
            self.assertEqual(bad_count.returncode, 1)
            self.assertIn("[MANIFEST_FILE_COUNT_MISMATCH]", bad_count.stderr)

            # 3. Blanking folder_zip_sha256 in manifest.json MUST NOT silently skip checksum validation
            blank_zip_sha = json.loads(clean_manifest_raw)
            blank_zip_sha["skills"]["docware-fold"]["folder_zip_sha256"] = ""
            manifest_path.write_text(json.dumps(blank_zip_sha, indent=2), encoding="utf-8")
            bad_zip_sha = run_cli(
                [sys.executable, str(PACKAGE_SCRIPT), "--out", str(out_dir), "--verify"]
            )
            self.assertEqual(bad_zip_sha.returncode, 1)
            self.assertIn("[ARCHIVE_CHECKSUM_MISMATCH]", bad_zip_sha.stderr)


class TestLock1MultiEntrypointAndTransactions(unittest.TestCase):
    def test_full_multi_entrypoint_bridges_preserve_user_rules_and_avoid_invalid_copilot_import(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            (project / ".github").mkdir(parents=True)
            (project / ".trae" / "rules").mkdir(parents=True)
            (project / ".cursor" / "rules").mkdir(parents=True)

            (project / "AGENTS.md").write_text("User-owned root instructions\n", encoding="utf-8")
            (project / "CLAUDE.md").write_text("User Claude instructions\n", encoding="utf-8")
            (project / "GEMINI.md").write_text("User Gemini instructions\n", encoding="utf-8")
            (project / ".github" / "copilot-instructions.md").write_text(
                "User Copilot instructions\n", encoding="utf-8"
            )
            (project / ".trae" / "rules" / "project_rules.md").write_text(
                "User Trae project rules\n", encoding="utf-8"
            )
            (project / ".cursor" / "rules" / "team-style.mdc").write_text(
                "User Cursor rule\n", encoding="utf-8"
            )

            all_bridged_agents = (
                "agy,claude,gemini,copilot,cursor,windsurf,cline,roo,"
                "kilo,continue,trae,trae-cn,codebuddy,qoder,lingma,comate"
            )
            cmd = [
                sys.executable,
                str(INSTALL_SCRIPT),
                "--project",
                str(project),
                "--agent",
                all_bridged_agents,
                "--lang",
                "zh",
            ]
            first = run_cli(cmd)
            self.assertEqual(first.returncode, 0, first.stderr)

            agents_text = (project / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("User-owned root instructions", agents_text)
            self.assertIn("代码是运行产物，描述才是软件定义。", agents_text)
            self.assertEqual(agents_text.count("BEGIN DOCWARE MANAGED INSTRUCTIONS"), 1)

            copilot_text = (project / ".github" / "copilot-instructions.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("User Copilot instructions", copilot_text)
            self.assertNotIn("@../AGENTS.md", copilot_text)

            second = run_cli(cmd)
            self.assertEqual(second.returncode, 0, second.stderr)

            removed = run_cli(cmd + ["--uninstall"])
            self.assertEqual(removed.returncode, 0, removed.stderr)
            self.assertEqual(
                (project / "AGENTS.md").read_text(encoding="utf-8").strip(),
                "User-owned root instructions",
            )
            self.assertTrue((project / ".cursor" / "rules" / "team-style.mdc").is_file())

    def test_installer_upgrades_legacy_block_protects_user_hand_edits_and_supports_force(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            project.mkdir()
            (project / "AGENTS.md").write_text(
                "User header\n\n"
                "<!-- BEGIN DOCWARE MANAGED INSTRUCTIONS -->\n"
                "Legacy v1.1 Docware workflow block\n"
                "<!-- END DOCWARE MANAGED INSTRUCTIONS -->\n",
                encoding="utf-8",
            )

            upg = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--project",
                    str(project),
                    "--agent",
                    "claude",
                    "--lang",
                    "en",
                ]
            )
            self.assertEqual(upg.returncode, 0, upg.stderr)
            self.assertIn(
                "Software is defined in language.",
                (project / "AGENTS.md").read_text(encoding="utf-8"),
            )
            self.assertTrue((project / ".agents" / ".docware-install.json").is_file())

            (project / "AGENTS.md").write_text(
                "Updated user header\n\n"
                + (project / "AGENTS.md")
                .read_text(encoding="utf-8")
                .split("\n\n", 1)[1],
                encoding="utf-8",
            )
            re_ok = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--project",
                    str(project),
                    "--agent",
                    "claude",
                    "--lang",
                    "zh",
                ]
            )
            self.assertEqual(re_ok.returncode, 0, re_ok.stderr)
            self.assertIn(
                "代码是运行产物，描述才是软件定义。",
                (project / "AGENTS.md").read_text(encoding="utf-8"),
            )

            tampered = (project / "AGENTS.md").read_text(encoding="utf-8").replace(
                "代码是运行产物", "用户手改了受控块内部规则"
            )
            (project / "AGENTS.md").write_text(tampered, encoding="utf-8")

            blocked = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--project",
                    str(project),
                    "--agent",
                    "claude",
                    "--lang",
                    "zh",
                ]
            )
            self.assertEqual(blocked.returncode, 1)
            self.assertIn("[USER_MODIFIED_MANAGED_BLOCK]", blocked.stderr)
            self.assertIn(
                "用户手改了受控块内部规则",
                (project / "AGENTS.md").read_text(encoding="utf-8"),
            )

            forced = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--project",
                    str(project),
                    "--agent",
                    "claude",
                    "--lang",
                    "zh",
                    "--force",
                ]
            )
            self.assertEqual(forced.returncode, 0, forced.stderr)
            self.assertIn(
                "代码是运行产物，描述才是软件定义。",
                (project / "AGENTS.md").read_text(encoding="utf-8"),
            )

    def test_installer_atomic_rollback_on_partial_failure_leaves_zero_residue(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            project.mkdir()
            (project / "AGENTS.md").write_text("Clean original AGENTS\n", encoding="utf-8")

            failed = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--project",
                    str(project),
                    "--agent",
                    "claude,cursor",
                    "--install-gates",
                ]
            )
            self.assertEqual(failed.returncode, 1)
            self.assertEqual(
                (project / "AGENTS.md").read_text(encoding="utf-8"),
                "Clean original AGENTS\n",
            )
            self.assertFalse((project / "CLAUDE.md").exists())
            self.assertFalse((project / ".cursor").exists())
            self.assertFalse((project / ".claude").exists())
            self.assertFalse((project / ".agents").exists())

    def test_dry_run_and_no_agents_md_do_not_write_instruction_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            project.mkdir()
            dry = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--project",
                    str(project),
                    "--agent",
                    "claude,cursor",
                    "--dry-run",
                    "--json",
                ]
            )
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertFalse((project / "AGENTS.md").exists())
            self.assertFalse((project / "CLAUDE.md").exists())

            no_agents = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--project",
                    str(project),
                    "--agent",
                    "claude,cursor",
                    "--no-agents-md",
                ]
            )
            self.assertEqual(no_agents.returncode, 0, no_agents.stderr)
            self.assertFalse((project / "AGENTS.md").exists())
            self.assertFalse((project / ".agents" / ".docware-install.json").exists())
            self.assertTrue((project / ".claude/skills/docware-audit/SKILL.md").is_file())

    def test_thin_pointer_limit_exempts_docware_managed_block_even_with_custom_pointer_lines(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            project.mkdir()
            run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--project",
                    str(project),
                    "--agent",
                    "codex",
                    "--lang",
                    "zh",
                ]
            )
            blueprint = project / "blueprint"
            run_cli(
                [
                    sys.executable,
                    str(INIT_SCRIPT),
                    "--root",
                    str(blueprint),
                    "--topology",
                    "embedded",
                    "--lang",
                    "zh",
                    "--name",
                    "TestProject",
                    "--write-thin-pointers",
                ]
            )
            agents = project / "AGENTS.md"
            existing = agents.read_text(encoding="utf-8")
            extra_user_lines = "\n".join([f"- 用户团队补充薄指针规则 {i}" for i in range(1, 21)])
            agents.write_text(f"{extra_user_lines}\n\n{existing}", encoding="utf-8")

            checked = run_cli(
                [
                    sys.executable,
                    str(blueprint / "scripts/check_blueprint_health.py"),
                    "--json",
                ]
            )
            self.assertEqual(checked.returncode, 0, checked.stdout)


class TestLock2AndLock3FailClosedGates(unittest.TestCase):
    def _load_checker_module(self):
        spec = importlib.util.spec_from_file_location("docware_checker_v143", HEALTH_SCRIPT)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules["docware_checker_v143"] = module
        spec.loader.exec_module(module)
        return module

    def _set_contract_map_enforcement(self, bp_dir: Path, enabled: bool) -> None:
        manifest_path = bp_dir / "blueprint.manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["enforce_contract_map"] = enabled
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def _bootstrap_embedded_git_repo(self, tmp_dir: Path) -> tuple[Path, Path, dict[str, str]]:
        repo = tmp_dir / "service-repo"
        repo.mkdir()
        git_env = init_git_repo(repo)
        bp_dir = repo / "blueprint"
        res = run_cli(
            [
                sys.executable,
                str(INIT_SCRIPT),
                "--root",
                str(bp_dir),
                "--topology",
                "embedded",
                "--lang",
                "zh",
                "--name",
                "OrderService",
                "--write-thin-pointers",
            ]
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        return repo, bp_dir, git_env

    def test_fault_injection_invalid_git_diff_range_and_non_git_dir_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            repo, bp_dir, git_env = self._bootstrap_embedded_git_repo(ws)
            run_cli(["git", "add", "."], cwd=repo, env=git_env)
            run_cli(["git", "commit", "-m", "chore: init"], cwd=repo, env=git_env)
            checker = bp_dir / "scripts" / "check_blueprint_health.py"

            bad_range = run_cli(
                [
                    sys.executable,
                    str(checker),
                    "--root",
                    str(bp_dir),
                    "--check-diff",
                    str(repo),
                    "--diff-range",
                    "does-not-exist..also-missing",
                    "--json",
                ]
            )
            self.assertEqual(bad_range.returncode, 2)
            p_range = json.loads(bad_range.stdout)
            self.assertFalse(p_range["ok"])
            self.assertEqual(p_range["status"], "CHECK_ERROR")
            self.assertIn("[GIT_CHECK_ERROR]", "\n".join(p_range["errors"]))

            non_git = ws / "not-a-git-repo"
            non_git.mkdir()
            for flag in ("--check-staged", "--check-all-tracked"):
                bad_dir = run_cli(
                    [
                        sys.executable,
                        str(checker),
                        "--root",
                        str(bp_dir),
                        flag,
                        str(non_git),
                        "--json",
                    ]
                )
                self.assertEqual(bad_dir.returncode, 2)
                p_dir = json.loads(bad_dir.stdout)
                self.assertFalse(p_dir["ok"])
                self.assertEqual(p_dir["status"], "CHECK_ERROR")
                self.assertIn("[GIT_CHECK_ERROR]", "\n".join(p_dir["errors"]))

    def test_check_all_tracked_handles_valid_and_dangling_symlinks_without_name_error(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, bp_dir, git_env = self._bootstrap_embedded_git_repo(Path(tmp))
            checker = bp_dir / "scripts" / "check_blueprint_health.py"
            (repo / "README.md").write_text("# Main Readme\n", encoding="utf-8")
            os.symlink("README.md", repo / "README_LINK.md")
            os.symlink("nonexistent/missing.txt", repo / "DANGLING_LINK.txt")
            os.symlink("../auth/external_keys.py", repo / "RISKY_AUTH_LINK")

            run_cli(["git", "add", "."], cwd=repo, env=git_env)
            run_cli(["git", "commit", "-m", "chore: commit symlinks"], cwd=repo, env=git_env)

            risky_scan = run_cli(
                [
                    sys.executable,
                    str(checker),
                    "--root",
                    str(bp_dir),
                    "--check-all-tracked",
                    str(repo),
                    "--json",
                ]
            )
            self.assertNotIn("NameError", risky_scan.stderr)
            self.assertEqual(risky_scan.returncode, 1, risky_scan.stdout + risky_scan.stderr)
            self.assertIn("RISKY_AUTH_LINK", risky_scan.stdout)

            run_cli(["git", "rm", "RISKY_AUTH_LINK"], cwd=repo, env=git_env)
            run_cli(["git", "commit", "-m", "chore: drop risky link"], cwd=repo, env=git_env)
            clean_scan = run_cli(
                [
                    sys.executable,
                    str(checker),
                    "--root",
                    str(bp_dir),
                    "--check-all-tracked",
                    str(repo),
                    "--json",
                ]
            )
            self.assertNotIn("NameError", clean_scan.stderr)
            self.assertEqual(clean_scan.returncode, 0, clean_scan.stdout + clean_scan.stderr)

    def test_git_pre_commit_hook_chains_existing_hook_and_blocks_rogue_specs_and_unscoped_one_way_doors(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, bp_dir, git_env = self._bootstrap_embedded_git_repo(Path(tmp))
            self._set_contract_map_enforcement(bp_dir, False)
            hook_file = repo / ".git" / "hooks" / "pre-commit"
            hook_file.write_text(
                '#!/usr/bin/env sh\necho "CUSTOM_USER_HOOK_RAN"\nexit 0\n',
                encoding="utf-8",
            )
            hook_file.chmod(hook_file.stat().st_mode | 0o100)

            install_res = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--project",
                    str(repo),
                    "--agent",
                    "agy,claude,cursor",
                    "--lang",
                    "zh",
                    "--install-gates",
                ]
            )
            self.assertEqual(install_res.returncode, 0, install_res.stderr)

            (repo / "src").mkdir()
            (repo / "src" / "app.py").write_text("def health() -> str:\n    return 'ok'\n", encoding="utf-8")
            run_cli(["git", "add", "."], cwd=repo, env=git_env)
            c1 = run_cli(["git", "commit", "-m", "chore: bootstrap"], cwd=repo, env=git_env)
            self.assertEqual(c1.returncode, 0, c1.stderr + c1.stdout)
            self.assertIn("CUSTOM_USER_HOOK_RAN", c1.stdout + c1.stderr)

            (repo / "docs").mkdir()
            (repo / "docs" / "PRD_v2.md").write_text("# Shadow PRD\n", encoding="utf-8")
            run_cli(["git", "add", "docs/PRD_v2.md"], cwd=repo, env=git_env)
            c_rogue = run_cli(["git", "commit", "-m", "docs: rogue prd"], cwd=repo, env=git_env)
            self.assertNotEqual(c_rogue.returncode, 0)
            self.assertIn("[ROGUE_SPEC_FILE]", c_rogue.stdout + c_rogue.stderr)
            run_cli(["git", "reset", "HEAD", "docs/PRD_v2.md"], cwd=repo, env=git_env)
            (repo / "docs" / "PRD_v2.md").unlink()

            mig_file = bp_dir / "04-实时构建状态快照" / "02-在途结构演进与退役清单.md"
            orig_mig = mig_file.read_text(encoding="utf-8")
            (repo / "migrations").mkdir()
            (repo / "migrations" / "001_drop.sql").write_text(
                "DROP TABLE legacy_orders;\n", encoding="utf-8"
            )
            mig_file.write_text(
                orig_mig + "| **MIG-02** | 退役旧表 | 清理 | approved_by_human |\n",
                encoding="utf-8",
            )
            run_cli(["git", "add", "migrations/001_drop.sql", str(mig_file)], cwd=repo, env=git_env)
            c_bare = run_cli(["git", "commit", "-m", "feat: bare approval"], cwd=repo, env=git_env)
            self.assertNotEqual(c_bare.returncode, 0)
            self.assertIn("unscoped approval", c_bare.stdout + c_bare.stderr)

            mig_file.write_text(
                orig_mig
                + "| **MIG-02** | 退役旧表 | 清理 | 单向门已批准(@owner, 2026-12-12, scope: migrations/001_drop.sql) |\n",
                encoding="utf-8",
            )
            run_cli(["git", "add", str(mig_file)], cwd=repo, env=git_env)
            c_ok = run_cli(["git", "commit", "-m", "feat: scoped approval"], cwd=repo, env=git_env)
            self.assertEqual(c_ok.returncode, 0, c_ok.stderr + c_ok.stdout)

    def test_migration_table_dependency_does_not_copy_approval_state_between_cards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, bp_dir, git_env = self._bootstrap_embedded_git_repo(Path(tmp))
            self._set_contract_map_enforcement(bp_dir, False)
            run_cli([sys.executable, str(GATES_SCRIPT), "--root", str(bp_dir)], cwd=repo)

            mig_file = bp_dir / "04-实时构建状态快照" / "02-在途结构演进与退役清单.md"
            base_mig = mig_file.read_text(encoding="utf-8")
            mig_file.write_text(
                base_mig
                + "| **MIG-01** | Auth work | RBAC | approved_by_human(@owner, 2026-12-12, scope: auth/) |\n"
                + "| **MIG-02** | Database work | depends on MIG-01; awaiting_one_way_door_approval(scope: migrations/) |\n",
                encoding="utf-8",
            )
            (repo / "auth").mkdir()
            (repo / "auth" / "rbac.py").write_text("ROLE = 'admin'\n", encoding="utf-8")
            run_cli(["git", "add", "."], cwd=repo, env=git_env)
            seed = run_cli(
                ["git", "commit", "--no-verify", "-m", "chore: seed scoped card states"],
                cwd=repo,
                env=git_env,
            )
            self.assertEqual(seed.returncode, 0, seed.stderr + seed.stdout)

            (repo / "auth" / "rbac.py").write_text(
                "ROLE = 'admin'\nDEFAULT_ROLE = 'reader'\n", encoding="utf-8"
            )
            run_cli(["git", "add", "auth/rbac.py"], cwd=repo, env=git_env)
            commit = run_cli(
                ["git", "commit", "-m", "feat: update approved auth path"],
                cwd=repo,
                env=git_env,
            )
            self.assertEqual(
                commit.returncode,
                0,
                "MIG-02 dependency text must not make MIG-01 pending:\n"
                + commit.stdout
                + commit.stderr,
            )

    def test_path_scopes_use_segment_aware_globs(self) -> None:
        checker = self._load_checker_module()
        self.assertTrue(checker._scope_matches_path("auth/rbac.py", "auth/*.py"))
        self.assertFalse(checker._scope_matches_path("auth/admin/rbac.py", "auth/*.py"))
        self.assertTrue(checker._scope_matches_path("auth/admin/rbac.py", "auth/**/*.py"))

    def test_one_way_door_rejects_all_non_anchored_wildcards_and_traversal_in_cards_and_baseline_scopes(
        self,
    ) -> None:
        checker = self._load_checker_module()
        self.assertEqual(checker.CHECKER_VERSION, "1.5.0")

        bad_scopes = (
            "*",
            "**",
            "*/*",
            "**/*",
            "**/**",
            "*/**",
            "*/*/*",
            "**/*.*",
            "?*/**",
            "[a-z]*/**",
            ".",
            "./",
            "/",
            "/auth/rbac.py",
            "auth/../**",
        )
        for bad_scope in bad_scopes:
            with self.subTest(phase="unit_match", bad_scope=bad_scope):
                self.assertTrue(checker._is_forbidden_global_scope(bad_scope))
                self.assertFalse(checker._scope_matches_path("auth/rbac.py", bad_scope))
                self.assertFalse(checker._scope_matches_path("README.md", bad_scope))

        valid_cases = (
            ("auth/", "auth/rbac.py", "README.md"),
            ("auth/*.py", "auth/rbac.py", "README.md"),
            ("auth/**/*.py", "auth/nested/rbac.py", "README.md"),
            ("services/*/migrations/*.sql", "services/billing/migrations/001_init.sql", "README.md"),
            ("openapi.json", "openapi.json", "README.md"),
        )
        for valid_scope, positive_path, negative_path in valid_cases:
            with self.subTest(phase="valid_match", valid_scope=valid_scope):
                self.assertFalse(checker._is_forbidden_global_scope(valid_scope))
                self.assertTrue(checker._scope_matches_path(positive_path, valid_scope))
                self.assertFalse(checker._scope_matches_path(negative_path, valid_scope))

        with tempfile.TemporaryDirectory() as tmp:
            repo, bp_dir, git_env = self._bootstrap_embedded_git_repo(Path(tmp))
            bundled_checker = bp_dir / "scripts" / "check_blueprint_health.py"
            mig_file = bp_dir / "04-实时构建状态快照" / "02-在途结构演进与退役清单.md"
            base_mig = mig_file.read_text(encoding="utf-8")
            manifest_path = bp_dir / "blueprint.manifest.json"
            base_manifest = manifest_path.read_text(encoding="utf-8")

            (repo / "auth").mkdir()
            (repo / "auth" / "rbac.py").write_text("ROLE = 'admin'\n", encoding="utf-8")
            run_cli(["git", "add", "."], cwd=repo, env=git_env)

            # Route 1: MIG-xx card approval with any bad_scope MUST fail with [ONE_WAY_DOOR_INVALID_SCOPE]
            for bad_scope in bad_scopes:
                with self.subTest(phase="mig_card_scope", bad_scope=bad_scope):
                    mig_file.write_text(
                        base_mig
                        + f"| **MIG-09** | 通配绕过测试 | 鉴权 | approved_by_human(@owner, 2026-12-12, scope: {bad_scope}) |\n",
                        encoding="utf-8",
                    )
                    run_cli(["git", "add", str(mig_file), "auth/rbac.py"], cwd=repo, env=git_env)
                    res = run_cli(
                        [
                            sys.executable,
                            str(bundled_checker),
                            "--root",
                            str(bp_dir),
                            "--check-staged",
                            str(repo),
                        ],
                        cwd=repo,
                    )
                    self.assertEqual(
                        res.returncode,
                        1,
                        f"Card scope {bad_scope!r} was not blocked:\n{res.stdout}\n{res.stderr}",
                    )
                    self.assertIn("[ONE_WAY_DOOR_INVALID_SCOPE]", res.stdout + res.stderr)

            mig_file.write_text(base_mig, encoding="utf-8")
            run_cli(["git", "add", "."], cwd=repo, env=git_env)
            run_cli(["git", "commit", "-m", "chore: seed auth file"], cwd=repo, env=git_env)

            # Route 2: guardrails.one_way_door_baseline_scopes with any bad_scope MUST fail with [ONE_WAY_DOOR_INVALID_SCOPE]
            for bad_scope in bad_scopes:
                with self.subTest(phase="baseline_scope", bad_scope=bad_scope):
                    manifest_obj = json.loads(base_manifest)
                    manifest_obj["guardrails"]["one_way_door_baseline_scopes"] = [bad_scope]
                    manifest_path.write_text(
                        json.dumps(manifest_obj, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8",
                    )
                    res = run_cli(
                        [
                            sys.executable,
                            str(bundled_checker),
                            "--root",
                            str(bp_dir),
                            "--check-all-tracked",
                            str(repo),
                        ],
                        cwd=repo,
                    )
                    self.assertEqual(
                        res.returncode,
                        1,
                        f"Baseline scope {bad_scope!r} was not blocked:\n{res.stdout}\n{res.stderr}",
                    )
                    self.assertIn("[ONE_WAY_DOOR_INVALID_SCOPE]", res.stdout + res.stderr)

    def test_per_card_one_way_door_isolation_prevents_hijacking_false_blocking_and_scope_expansion(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, bp_dir, git_env = self._bootstrap_embedded_git_repo(Path(tmp))
            self._set_contract_map_enforcement(bp_dir, False)
            run_cli([sys.executable, str(GATES_SCRIPT), "--root", str(bp_dir)], cwd=repo)
            run_cli(["git", "add", "."], cwd=repo, env=git_env)
            run_cli(["git", "commit", "-m", "chore: init"], cwd=repo, env=git_env)

            mig_file = bp_dir / "04-实时构建状态快照" / "02-在途结构演进与退役清单.md"
            base_mig = mig_file.read_text(encoding="utf-8")
            mig_file.write_text(
                base_mig
                + "| **MIG-01** | 重构鉴权 | OAuth2 | awaiting_one_way_door_approval(scope: auth/*) |\n"
                + "| **MIG-02** | 订单索引迁移 | 建表 | approved_by_human(@owner, 2026-12-12, scope: migrations/001_orders.sql) |\n",
                encoding="utf-8",
            )

            (repo / "migrations").mkdir()
            (repo / "migrations" / "001_orders.sql").write_text(
                "ALTER TABLE orders ADD COLUMN note TEXT;\n", encoding="utf-8"
            )
            run_cli(["git", "add", "migrations/001_orders.sql", str(mig_file)], cwd=repo, env=git_env)
            c_mig2 = run_cli(["git", "commit", "-m", "feat: mig-02 orders"], cwd=repo, env=git_env)
            self.assertEqual(c_mig2.returncode, 0, c_mig2.stderr + c_mig2.stdout)

            (repo / "auth").mkdir()
            (repo / "auth" / "jwt.py").write_text("SECRET = 'x'\n", encoding="utf-8")
            run_cli(["git", "add", "auth/jwt.py"], cwd=repo, env=git_env)
            c_hijack = run_cli(["git", "commit", "-m", "feat: hijack auth"], cwd=repo, env=git_env)
            self.assertNotEqual(c_hijack.returncode, 0)
            self.assertIn("MIG-01", c_hijack.stdout + c_hijack.stderr)
            run_cli(["git", "reset", "HEAD", "auth/jwt.py"], cwd=repo, env=git_env)
            (repo / "auth" / "jwt.py").unlink()

            (repo / "migrations" / "002_extra.sql").write_text(
                "DROP TABLE audit_logs;\n", encoding="utf-8"
            )
            run_cli(["git", "add", "migrations/002_extra.sql"], cwd=repo, env=git_env)
            c_expand = run_cli(["git", "commit", "-m", "feat: out of scope"], cwd=repo, env=git_env)
            self.assertNotEqual(c_expand.returncode, 0)
            run_cli(["git", "reset", "HEAD", "migrations/002_extra.sql"], cwd=repo, env=git_env)
            (repo / "migrations" / "002_extra.sql").unlink()

            mig_file.write_text(
                base_mig
                + "| **MIG-03** | 通配作弊 | 全放行 | approved_by_human(@bot, 2026-12-12, scope: **/*) |\n",
                encoding="utf-8",
            )
            (repo / "security").mkdir()
            (repo / "security" / "acl.py").write_text("ALLOW = True\n", encoding="utf-8")
            run_cli(["git", "add", "security/acl.py", str(mig_file)], cwd=repo, env=git_env)
            c_wild = run_cli(["git", "commit", "-m", "feat: wildcard cheat"], cwd=repo, env=git_env)
            self.assertNotEqual(c_wild.returncode, 0)
            self.assertIn("[ONE_WAY_DOOR_INVALID_SCOPE]", c_wild.stdout + c_wild.stderr)

    def test_git_deletion_of_high_risk_file_and_sealed_card_expiration_are_enforced(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, bp_dir, git_env = self._bootstrap_embedded_git_repo(Path(tmp))
            run_cli([sys.executable, str(GATES_SCRIPT), "--root", str(bp_dir)], cwd=repo)

            mig_file = bp_dir / "04-实时构建状态快照" / "02-在途结构演进与退役清单.md"
            base_mig = mig_file.read_text(encoding="utf-8")

            (repo / "auth").mkdir()
            (repo / "auth" / "rbac.py").write_text("def check(): return True\n", encoding="utf-8")
            (repo / "PRD_legacy.md").write_text("# Old rogue PRD\n", encoding="utf-8")
            mig_file.write_text(
                base_mig
                + "| **MIG-02** | 初始化权限 | 新增 RBAC | approved_by_human(@owner, 2026-12-12, scope: auth/rbac.py) |\n",
                encoding="utf-8",
            )
            run_cli(["git", "add", "."], cwd=repo, env=git_env)
            run_cli(["git", "commit", "--no-verify", "-m", "chore: seed"], cwd=repo, env=git_env)

            run_cli(["git", "rm", "PRD_legacy.md"], cwd=repo, env=git_env)
            c_rm_prd = run_cli(["git", "commit", "-m", "chore: remove legacy prd"], cwd=repo, env=git_env)
            self.assertEqual(c_rm_prd.returncode, 0, c_rm_prd.stderr + c_rm_prd.stdout)

            mig_file.write_text(
                base_mig
                + "| **MIG-02** | 初始化权限 | 新增 RBAC | **已封存** approved_by_human(@owner, 2026-12-12, scope: auth/rbac.py) |\n",
                encoding="utf-8",
            )
            run_cli(["git", "rm", "auth/rbac.py"], cwd=repo, env=git_env)
            run_cli(["git", "add", str(mig_file)], cwd=repo, env=git_env)
            c_rm_auth = run_cli(["git", "commit", "-m", "feat: delete auth"], cwd=repo, env=git_env)
            self.assertNotEqual(c_rm_auth.returncode, 0)
            self.assertIn("deleted path 'auth/rbac.py'", c_rm_auth.stdout + c_rm_auth.stderr)

    def test_sealed_card_and_baseline_scopes_pass_stationary_tracked_scan_but_block_new_deltas(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, bp_dir, git_env = self._bootstrap_embedded_git_repo(Path(tmp))
            checker = bp_dir / "scripts" / "check_blueprint_health.py"
            mig_file = bp_dir / "04-实时构建状态快照" / "02-在途结构演进与退役清单.md"
            base_mig = mig_file.read_text(encoding="utf-8")

            (repo / "auth").mkdir()
            (repo / "auth" / "rbac.py").write_text("ROLE = 'user'\n", encoding="utf-8")
            mig_file.write_text(
                base_mig
                + "| **MIG-02** | 初始化 RBAC | 鉴权基线 | **已封存** approved_by_human(@owner, 2026-12-12, scope: auth/rbac.py) |\n",
                encoding="utf-8",
            )
            run_cli(["git", "add", "."], cwd=repo, env=git_env)
            run_cli(["git", "commit", "-m", "feat: seal mig-02"], cwd=repo, env=git_env)
            sealed_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=repo).stdout.strip()

            tracked_ok = run_cli(
                [
                    sys.executable,
                    str(checker),
                    "--root",
                    str(bp_dir),
                    "--check-all-tracked",
                    str(repo),
                    "--json",
                ]
            )
            self.assertEqual(tracked_ok.returncode, 0, tracked_ok.stdout + tracked_ok.stderr)

            (repo / "auth" / "rbac.py").write_text("ROLE = 'superadmin'\n", encoding="utf-8")
            run_cli(["git", "add", "auth/rbac.py"], cwd=repo, env=git_env)
            staged_blocked = run_cli(
                [
                    sys.executable,
                    str(checker),
                    "--root",
                    str(bp_dir),
                    "--check-staged",
                    str(repo),
                    "--json",
                ]
            )
            self.assertEqual(staged_blocked.returncode, 1)
            self.assertIn("[ONE_WAY_DOOR_BLOCKED]", staged_blocked.stdout)

            run_cli(["git", "checkout", "--", "auth/rbac.py"], cwd=repo, env=git_env)
            self.assertEqual(
                run_cli(["git", "rev-parse", "HEAD"], cwd=repo).stdout.strip(), sealed_sha
            )

            (repo / "migrations").mkdir()
            (repo / "migrations" / "000_legacy.sql").write_text(
                "ALTER TABLE legacy_users ADD COLUMN active BOOLEAN;\n",
                encoding="utf-8",
            )
            run_cli(["git", "add", "migrations/000_legacy.sql"], cwd=repo, env=git_env)
            run_cli(["git", "commit", "-m", "chore: legacy takeover file"], cwd=repo, env=git_env)

            unbaselined = run_cli(
                [
                    sys.executable,
                    str(checker),
                    "--root",
                    str(bp_dir),
                    "--check-all-tracked",
                    str(repo),
                    "--json",
                ]
            )
            self.assertEqual(unbaselined.returncode, 1)

            manifest_path = bp_dir / "blueprint.manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["guardrails"]["one_way_door_baseline_scopes"] = ["**/**"]
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            wild_base = run_cli(
                [
                    sys.executable,
                    str(checker),
                    "--root",
                    str(bp_dir),
                    "--check-all-tracked",
                    str(repo),
                    "--json",
                ]
            )
            self.assertEqual(wild_base.returncode, 1)
            self.assertIn("[ONE_WAY_DOOR_INVALID_SCOPE]", wild_base.stdout)

            manifest["guardrails"]["one_way_door_baseline_scopes"] = ["migrations/"]
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            baselined_ok = run_cli(
                [
                    sys.executable,
                    str(checker),
                    "--root",
                    str(bp_dir),
                    "--check-all-tracked",
                    str(repo),
                    "--json",
                ]
            )
            self.assertEqual(baselined_ok.returncode, 0, baselined_ok.stdout)

            (repo / "migrations" / "000_legacy.sql").write_text(
                "DROP TABLE legacy_users;\n", encoding="utf-8"
            )
            run_cli(["git", "add", "migrations/000_legacy.sql"], cwd=repo, env=git_env)
            delta_on_baseline = run_cli(
                [
                    sys.executable,
                    str(checker),
                    "--root",
                    str(bp_dir),
                    "--check-staged",
                    str(repo),
                    "--json",
                ]
            )
            self.assertEqual(delta_on_baseline.returncode, 1)
            self.assertIn("[ONE_WAY_DOOR_BLOCKED]", delta_on_baseline.stdout)

    def test_ci_workflow_zero_delta_branch_push_skips_historical_one_way_doors_while_diverged_branch_enforces_diff(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            origin = ws / "origin.git"
            origin.mkdir()
            run_cli(["git", "init", "--bare", "-b", "main"], cwd=origin)

            repo, bp_dir, git_env = self._bootstrap_embedded_git_repo(ws)
            run_cli(["git", "remote", "add", "origin", str(origin)], cwd=repo, env=git_env)
            run_cli([sys.executable, str(GATES_SCRIPT), "--root", str(bp_dir)], cwd=repo)

            (repo / "auth").mkdir()
            (repo / "auth" / "rbac.py").write_text("ROLE = 'member'\n", encoding="utf-8")
            run_cli(["git", "add", "."], cwd=repo, env=git_env)
            run_cli(["git", "commit", "--no-verify", "-m", "chore: historical baseline"], cwd=repo, env=git_env)
            run_cli(["git", "push", "-u", "origin", "main"], cwd=repo, env=git_env)
            main_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=repo).stdout.strip()

            wf_text = (repo / ".github/workflows/docware-blueprint-gate.yml").read_text(
                encoding="utf-8"
            )
            run_block = wf_text.split("run: |\n", 1)[1]

            def exec_ci_shell(*, event_name: str, before: str, sha: str, ref: str) -> subprocess.CompletedProcess[str]:
                script = (
                    run_block.replace("${{ github.event_name }}", event_name)
                    .replace("${{ github.event.before }}", before)
                    .replace("${{ github.sha }}", sha)
                    .replace("${{ github.event.repository.default_branch }}", "main")
                    .replace("${{ github.ref }}", ref)
                )
                return run_cli(["sh", "-e", "-c", script], cwd=repo, env=git_env)

            zero_sha = "0" * 40

            run_cli(["git", "checkout", "-b", "feat/no-op"], cwd=repo, env=git_env)
            run_cli(["git", "push", "-u", "origin", "feat/no-op"], cwd=repo, env=git_env)
            ci_noop = exec_ci_shell(
                event_name="push",
                before=zero_sha,
                sha=main_sha,
                ref="refs/heads/feat/no-op",
            )
            self.assertEqual(ci_noop.returncode, 0, ci_noop.stdout + ci_noop.stderr)

            run_cli(["git", "checkout", "-b", "feat/unapproved-auth", "main"], cwd=repo, env=git_env)
            (repo / "auth" / "rbac.py").write_text("ROLE = 'root'\n", encoding="utf-8")
            run_cli(["git", "add", "auth/rbac.py"], cwd=repo, env=git_env)
            run_cli(
                ["git", "commit", "--no-verify", "-m", "feat: sneaky auth edit"],
                cwd=repo,
                env=git_env,
            )
            feat_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=repo).stdout.strip()
            ci_diverged = exec_ci_shell(
                event_name="push",
                before=zero_sha,
                sha=feat_sha,
                ref="refs/heads/feat/unapproved-auth",
            )
            self.assertEqual(ci_diverged.returncode, 1)
            self.assertIn("[ONE_WAY_DOOR_BLOCKED]", ci_diverged.stdout + ci_diverged.stderr)

            run_cli(["git", "checkout", "main"], cwd=repo, env=git_env)
            (repo / "PRD_shadow.md").write_text("# Rogue PRD\n", encoding="utf-8")
            run_cli(["git", "add", "PRD_shadow.md"], cwd=repo, env=git_env)
            run_cli(["git", "commit", "--no-verify", "-m", "docs: sneaky prd"], cwd=repo, env=git_env)
            run_cli(["git", "push", "origin", "main"], cwd=repo, env=git_env)
            rogue_main_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=repo).stdout.strip()
            ci_zero_rogue = exec_ci_shell(
                event_name="push",
                before=zero_sha,
                sha=rogue_main_sha,
                ref="refs/heads/feat/from-rogue-main",
            )
            self.assertEqual(ci_zero_rogue.returncode, 1)
            self.assertIn("[ROGUE_SPEC_FILE]", ci_zero_rogue.stdout + ci_zero_rogue.stderr)

    def test_multi_commit_diff_range_and_initial_tracked_scan_catch_early_commit_violations(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, bp_dir, git_env = self._bootstrap_embedded_git_repo(Path(tmp))
            run_cli(["git", "add", "."], cwd=repo, env=git_env)
            run_cli(["git", "commit", "-m", "chore: base"], cwd=repo, env=git_env)
            base_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=repo).stdout.strip()

            (repo / "security").mkdir()
            (repo / "security" / "keys.py").write_text("KEY = '1'\n", encoding="utf-8")
            (repo / "sprint-handoff.md").write_text("# Rogue handoff\n", encoding="utf-8")
            run_cli(["git", "add", "."], cwd=repo, env=git_env)
            run_cli(["git", "commit", "-m", "feat: sneaky commit 1"], cwd=repo, env=git_env)

            (repo / "README.md").write_text("# Clean readme\n", encoding="utf-8")
            run_cli(["git", "add", "README.md"], cwd=repo, env=git_env)
            run_cli(["git", "commit", "-m", "docs: benign commit 2"], cwd=repo, env=git_env)
            head_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=repo).stdout.strip()

            ci_range = run_cli(
                [
                    sys.executable,
                    str(bp_dir / "scripts" / "check_blueprint_health.py"),
                    "--root",
                    str(bp_dir),
                    "--check-diff",
                    str(repo),
                    "--diff-range",
                    f"{base_sha}..{head_sha}",
                    "--json",
                ]
            )
            self.assertEqual(ci_range.returncode, 1)
            errors_text = "\n".join(json.loads(ci_range.stdout)["errors"])
            self.assertIn("[ROGUE_SPEC_FILE]", errors_text)
            self.assertIn("[ONE_WAY_DOOR_BLOCKED]", errors_text)

            (repo / "src").mkdir(exist_ok=True)
            (repo / "src" / "ordinary.py").write_text(
                'def migrate():\n    execute("DROP TABLE accounts")\n',
                encoding="utf-8",
            )
            run_cli(["git", "add", "src/ordinary.py"], cwd=repo, env=git_env)
            seeded = run_cli(
                ["git", "commit", "--no-verify", "-m", "chore: seed existing risky code"],
                cwd=repo,
                env=git_env,
            )
            self.assertEqual(seeded.returncode, 0, seeded.stderr + seeded.stdout)
            all_tracked = run_cli(
                [
                    sys.executable,
                    str(bp_dir / "scripts" / "check_blueprint_health.py"),
                    "--root",
                    str(bp_dir),
                    "--check-all-tracked",
                    str(repo),
                    "--json",
                ]
            )
            self.assertEqual(
                all_tracked.returncode,
                1,
                "all-tracked checker failed:\n" + all_tracked.stdout + all_tracked.stderr,
            )
            all_tracked_errors = "\n".join(json.loads(all_tracked.stdout)["errors"])
            self.assertIn("security/keys.py", all_tracked_errors)
            self.assertIn("src/ordinary.py", all_tracked_errors)
            self.assertIn("DROP TABLE", all_tracked_errors)

    def test_custom_hooks_path_and_git_worktree_hook_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            repo, bp_dir, git_env = self._bootstrap_embedded_git_repo(ws)
            run_cli(["git", "config", "core.hooksPath", ".githooks"], cwd=repo, env=git_env)
            run_cli([sys.executable, str(GATES_SCRIPT), "--root", str(bp_dir), "--no-ci"], cwd=repo)
            self.assertTrue((repo / ".githooks" / "pre-commit").is_file())

            run_cli(["git", "add", "."], cwd=repo, env=git_env)
            run_cli(["git", "commit", "-m", "chore: base"], cwd=repo, env=git_env)

            wt_dir = ws / "wt-feature"
            run_cli(
                ["git", "worktree", "add", str(wt_dir), "-b", "feat/worktree-test"],
                cwd=repo,
                env=git_env,
            )
            (wt_dir / "HANDOFF.md").write_text("# Worktree rogue handoff\n", encoding="utf-8")
            run_cli(["git", "add", "HANDOFF.md"], cwd=wt_dir, env=git_env)
            c_wt_bad = run_cli(["git", "commit", "-m", "docs: wt handoff"], cwd=wt_dir, env=git_env)
            self.assertNotEqual(c_wt_bad.returncode, 0)
            self.assertIn("[ROGUE_SPEC_FILE]", c_wt_bad.stdout + c_wt_bad.stderr)

    def test_standalone_multi_repo_gates_and_ci_fail_closed_when_checker_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            bp_repo = ws / "Acme-Blueprint"
            api_repo = ws / "acme-api"
            bp_repo.mkdir()
            api_repo.mkdir()
            bp_env = init_git_repo(bp_repo)
            api_env = init_git_repo(api_repo)

            init_res = run_cli(
                [
                    sys.executable,
                    str(INIT_SCRIPT),
                    "--root",
                    str(bp_repo),
                    "--topology",
                    "standalone",
                    "--lang",
                    "en",
                    "--name",
                    "Acme",
                    "--managed-repo",
                    "../acme-api",
                    "--write-thin-pointers",
                    "--install-gates",
                ]
            )
            self.assertEqual(init_res.returncode, 0, init_res.stderr)

            api_wf = (api_repo / ".github/workflows/docware-blueprint-gate.yml").read_text(
                encoding="utf-8"
            )
            self.assertIn("DOCWARE_BLUEPRINT_REPO", api_wf)
            self.assertIn("[MISSING_BLUEPRINT_CHECKER]", api_wf)
            self.assertIn("exit 2", api_wf)
            self.assertNotIn("--diff-filter=ACMR'", api_wf)

            run_cli(["git", "add", "."], cwd=bp_repo, env=bp_env)
            self.assertEqual(
                run_cli(["git", "commit", "-m", "chore: init bp"], cwd=bp_repo, env=bp_env).returncode,
                0,
            )

            checker_file = bp_repo / "scripts" / "check_blueprint_health.py"
            checker_backup = bp_repo / "scripts" / "check_blueprint_health.py.bak"
            checker_file.rename(checker_backup)
            (api_repo / "main.py").write_text("print('hi')\n", encoding="utf-8")
            run_cli(["git", "add", "."], cwd=api_repo, env=api_env)
            hook_direct = run_cli(
                [str(api_repo / ".git" / "hooks" / "pre-commit")], cwd=api_repo, env=api_env
            )
            self.assertEqual(hook_direct.returncode, 2)
            self.assertIn("[MISSING_BLUEPRINT_CHECKER]", hook_direct.stderr)
            c_missing = run_cli(["git", "commit", "-m", "feat: missing checker"], cwd=api_repo, env=api_env)
            self.assertNotEqual(c_missing.returncode, 0)
            self.assertIn("[MISSING_BLUEPRINT_CHECKER]", c_missing.stderr + c_missing.stdout)

            checker_backup.rename(checker_file)
            c_ok = run_cli(["git", "commit", "-m", "feat: bootstrap api"], cwd=api_repo, env=api_env)
            self.assertEqual(c_ok.returncode, 0, c_ok.stderr + c_ok.stdout)

    def test_one_way_door_sql_keywords_block_case_insensitive_whitespace_multiline_and_temp_variants_without_false_positives(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, bp_dir, git_env = self._bootstrap_embedded_git_repo(Path(tmp))
            self._set_contract_map_enforcement(bp_dir, False)
            checker = bp_dir / "scripts" / "check_blueprint_health.py"
            mig_file = bp_dir / "04-实时构建状态快照" / "02-在途结构演进与退役清单.md"
            base_mig = mig_file.read_text(encoding="utf-8")

            (repo / "db").mkdir()
            (repo / "src").mkdir()
            (repo / "db" / "schema.sql").write_text("CREATE TABLE users (id INT);\n", encoding="utf-8")
            run_cli(["git", "add", "."], cwd=repo, env=git_env)
            run_cli(["git", "commit", "-m", "chore: initial schema"], cwd=repo, env=git_env)

            # 1. Benign snake_case identifiers and case-sensitive path non-matches MUST pass (exit 0)
            (repo / "src" / "helpers.py").write_text(
                "def drop_table_cache(alter_table_plan: str) -> str:\n"
                "    return alter_table_plan\n",
                encoding="utf-8",
            )
            (repo / "Auth").mkdir()
            (repo / "Auth" / "notes.txt").write_text("Case-sensitive POSIX directory\n", encoding="utf-8")
            run_cli(["git", "add", "src/helpers.py", "Auth/notes.txt"], cwd=repo, env=git_env)
            benign_res = run_cli(
                [
                    sys.executable,
                    str(checker),
                    "--root",
                    str(bp_dir),
                    "--check-staged",
                    str(repo),
                    "--json",
                ],
                cwd=repo,
            )
            self.assertEqual(benign_res.returncode, 0, benign_res.stdout + benign_res.stderr)
            run_cli(["git", "commit", "-m", "feat: benign identifiers"], cwd=repo, env=git_env)

            # 2. Lowercase, mixed-case + tabs/spaces, multi-line DDL, and TEMPORARY table DDL MUST all block
            risky_sql_variants = (
                ("lowercase_drop", "drop table users;\n", "DROP TABLE"),
                ("mixed_tabs_alter", "Alter\t  Table   users ADD COLUMN email TEXT;\n", "ALTER TABLE"),
                ("multiline_drop", "DROP\n  TABLE users;\n", "DROP TABLE"),
                ("temp_table_drop", "drop temporary table temp_users;\n", "DROP TABLE"),
            )
            for label, sql_snippet, expected_rule in risky_sql_variants:
                with self.subTest(variant=label):
                    (repo / "db" / "schema.sql").write_text(
                        "CREATE TABLE users (id INT);\n" + sql_snippet,
                        encoding="utf-8",
                    )
                    run_cli(["git", "add", "db/schema.sql"], cwd=repo, env=git_env)
                    staged_res = run_cli(
                        [
                            sys.executable,
                            str(checker),
                            "--root",
                            str(bp_dir),
                            "--check-staged",
                            str(repo),
                            "--json",
                        ],
                        cwd=repo,
                    )
                    self.assertEqual(
                        staged_res.returncode,
                        1,
                        f"Variant {label} bypassed staged check:\n{staged_res.stdout}",
                    )
                    self.assertIn("[ONE_WAY_DOOR_BLOCKED]", staged_res.stdout)
                    self.assertIn(expected_rule, staged_res.stdout)

            # 3. Tracked scan ALSO blocks lowercase SQL when committed with --no-verify
            (repo / "db" / "schema.sql").write_text(
                "CREATE TABLE users (id INT);\ndrop table users;\n",
                encoding="utf-8",
            )
            run_cli(["git", "add", "db/schema.sql"], cwd=repo, env=git_env)
            run_cli(["git", "commit", "--no-verify", "-m", "chore: sneaky lowercase drop"], cwd=repo, env=git_env)
            tracked_res = run_cli(
                [
                    sys.executable,
                    str(checker),
                    "--root",
                    str(bp_dir),
                    "--check-all-tracked",
                    str(repo),
                    "--json",
                ],
                cwd=repo,
            )
            self.assertEqual(tracked_res.returncode, 1, tracked_res.stdout)
            self.assertIn("[ONE_WAY_DOOR_BLOCKED]", tracked_res.stdout)

            # 4. Path-scoped Layer 4 approval unblocks db/schema.sql cleanly
            mig_file.write_text(
                base_mig
                + "| **MIG-05** | 清理旧用户表 | 删表 | approved_by_human(@owner, 2026-12-12, scope: db/schema.sql) |\n",
                encoding="utf-8",
            )
            approved_res = run_cli(
                [
                    sys.executable,
                    str(checker),
                    "--root",
                    str(bp_dir),
                    "--check-all-tracked",
                    str(repo),
                    "--json",
                ],
                cwd=repo,
            )
            self.assertEqual(approved_res.returncode, 0, approved_res.stdout)



class TestV150ContractDriftAndReconciliation(unittest.TestCase):
    """v1.5.0 adversarial tests for contract authority, Git receipts, and migration safety."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.repo = self.base / "service-repo"
        self.repo.mkdir()
        self.git_env = init_git_repo(self.repo)
        self.bp = self.repo / "blueprint"
        self.bp.mkdir()
        init = run_cli(
            [
                sys.executable, str(INIT_SCRIPT), "--root", str(self.bp),
                "--topology", "embedded", "--lang", "zh", "--name", "v150-fixture",
            ],
            cwd=self.repo,
            env=self.git_env,
        )
        self.assertEqual(init.returncode, 0, init.stderr + init.stdout)

        self.app_file = self.repo / "app" / "config.py"
        self.app_file.parent.mkdir()
        self.app_file.write_text("RESTOCKING_FEE_BPS = 0\n", encoding="utf-8")

        self.manifest_path = self.bp / "blueprint.manifest.json"
        self.manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        self.manifest["managed_repos"] = [{"id": "main", "path": "..", "gates": []}]
        self._write_json(self.manifest_path, self.manifest)

        self.contract_path = self.bp / self.manifest["paths"]["contract_map_file"]
        self.receipt_path = self.bp / self.manifest["paths"]["reconciliation_file"]
        self.contract_map = {
            "schema_version": "1.0",
            "exclude_globs": ["tests/*.py"],
            "contracts": [{
                "contract_id": "C-01",
                "authority": "confirmed",
                "reconciliation": "aligned",
                "lifecycle": "active",
                "repository": "main",
                "code_globs": ["app/config.py"],
                "doc_anchors": ["01-活态产品终态书/00-产品全景与核心原则.md"],
                "acceptance_ids": ["AC-01"],
                "source_assertions": [{
                    "path": "app/config.py",
                    "contains": "RESTOCKING_FEE_BPS = 0",
                }],
            }],
        }
        self._write_json(self.contract_path, self.contract_map)
        self._write_json(self.receipt_path, {"schema_version": "1.0", "receipts": []})
        self.overview_path = self.bp / "01-活态产品终态书" / "00-产品全景与核心原则.md"
        self.status_path = self.bp / "04-实时构建状态快照" / "01-验收封存对齐表.md"
        self.board_path = self.bp / "04-实时构建状态快照" / "00-当前断点与待拍板看板.md"
        self.migrations_path = self.bp / "04-实时构建状态快照" / "02-在途结构演进与退役清单.md"
        self.checker = self.bp / "scripts" / "check_blueprint_health.py"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    @staticmethod
    def _write_json(path: Path, payload: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def _run_checker(self, mode: str = "--check-all-tracked", *, run_gates: bool = False) -> subprocess.CompletedProcess[str]:
        cmd = [sys.executable, str(self.checker), "--root", str(self.bp), mode, str(self.repo), "--json"]
        if run_gates:
            cmd.append("--run-gates")
        return run_cli(cmd, cwd=self.repo, env=self.git_env)

    def _commit_baseline(self) -> None:
        add = run_cli(["git", "add", "-A"], cwd=self.repo, env=self.git_env)
        self.assertEqual(add.returncode, 0, add.stderr)
        commit = run_cli(["git", "commit", "-m", "test: v1.5 baseline"], cwd=self.repo, env=self.git_env)
        self.assertEqual(commit.returncode, 0, commit.stderr + commit.stdout)

    def _stage(self) -> None:
        add = run_cli(["git", "add", "-A"], cwd=self.repo, env=self.git_env)
        self.assertEqual(add.returncode, 0, add.stderr)

    def _set_receipt(
        self,
        changed_paths: list[str],
        disposition: str,
        *,
        reason: str = "Reconciled by v1.5 regression fixture.",
        verification: list[Any] | None = None,
        docs_updated: list[str] | None = None,
    ) -> None:
        head = run_cli(
            ["git", "rev-parse", "--verify", "HEAD"],
            cwd=self.repo,
            env=self.git_env,
        )
        receipt = {
            "repository": "main",
            "changed_paths": changed_paths,
            "disposition": disposition,
            "reason": reason,
            "verification": verification or ["python3 -m unittest discover -s tests"],
            "docs_updated": docs_updated or [],
        }
        if head.returncode == 0:
            receipt["base_commit"] = head.stdout.strip()
        self._write_json(self.receipt_path, {
            "schema_version": "1.0",
            "receipts": [receipt],
        })

    def _assert_error(self, result: subprocess.CompletedProcess[str], code: str, exit_code: int = 1) -> None:
        payload = json.loads(result.stdout)
        self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
        self.assertFalse(payload["ok"])
        self.assertIn(code, "\n".join(payload["errors"]))

    def test_empty_doc_initialization_never_seals_observed_unconfirmed_implementation(self) -> None:
        self.contract_map["contracts"][0]["authority"] = "observed_unconfirmed"
        self._write_json(self.contract_path, self.contract_map)
        result = self._run_checker()
        self._assert_error(result, "[UNCONFIRMED_OR_DRIFTED_CONTRACT_SEAL]")

    def test_legacy_conflict_requires_a_persistent_open_drift_ledger_entry(self) -> None:
        self.contract_map["contracts"][0]["reconciliation"] = "drifted"
        self._write_json(self.contract_path, self.contract_map)
        status = self.status_path.read_text(encoding="utf-8").replace("**已封存**", "**待验证**")
        self.status_path.write_text(status, encoding="utf-8")
        board = self.board_path.read_text(encoding="utf-8")
        board += "\n| DRIFT-01 | C-01 | 旧文档与当前实现冲突 | 等待人类裁决 | UNRESOLVED |\n"
        self.board_path.write_text(board, encoding="utf-8")
        passing = self._run_checker()
        payload = json.loads(passing.stdout)
        self.assertEqual(passing.returncode, 0, passing.stdout + passing.stderr)
        self.assertTrue(payload["ok"])

        self.board_path.write_text(board.replace(
            "| DRIFT-01 | C-01 | 旧文档与当前实现冲突 | 等待人类裁决 | UNRESOLVED |",
            "| — | — | 暂无未决漂移 | — | — |",
        ), encoding="utf-8")
        missing = self._run_checker()
        self._assert_error(missing, "[UNTRACKED_CONTRACT_DRIFT]")

    def test_code_only_constant_change_fails_assertion_and_requires_receipt(self) -> None:
        self._commit_baseline()
        self.app_file.write_text("RESTOCKING_FEE_BPS = 200\n", encoding="utf-8")
        self._stage()
        result = self._run_checker("--check-staged")
        payload = json.loads(result.stdout)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        errors = "\n".join(payload["errors"])
        self.assertIn("[CONTRACT_ASSERTION_DRIFT]", errors)
        self.assertIn("[CODE_DOC_SYNC_REQUIRED]", errors)

    def test_embedded_receipt_must_be_in_the_same_git_index(self) -> None:
        self._commit_baseline()
        self.app_file.write_text("RESTOCKING_FEE_BPS = 0\\n\\ndef private_helper(): return 1\\n", encoding="utf-8")
        self._set_receipt(["app/config.py"], "no_doc_impact")
        self._stage()
        receipt_rel = self.receipt_path.relative_to(self.repo).as_posix()
        run_cli(["git", "reset", "-q", "HEAD", "--", receipt_rel], cwd=self.repo, env=self.git_env)
        result = self._run_checker("--check-staged")
        self._assert_error(result, "[CODE_DOC_SYNC_REQUIRED]")

    def test_code_contract_docs_and_test_change_can_be_reconciled_in_one_embedded_commit(self) -> None:
        self._commit_baseline()
        self.app_file.write_text("RESTOCKING_FEE_BPS = 200\n", encoding="utf-8")
        self.contract_map["contracts"][0]["source_assertions"][0]["contains"] = "RESTOCKING_FEE_BPS = 200"
        self._write_json(self.contract_path, self.contract_map)
        self.overview_path.write_text(
            self.overview_path.read_text(encoding="utf-8") + "\n退款补货手续费配置：200 bps。\n",
            encoding="utf-8",
        )
        test_path = self.repo / "tests" / "test_fee_contract.py"
        test_path.parent.mkdir(exist_ok=True)
        test_path.write_text(
            "import unittest\nfrom app.config import RESTOCKING_FEE_BPS\n"
            "class FeeContractTest(unittest.TestCase):\n"
            "    def test_fee_rate(self): self.assertEqual(RESTOCKING_FEE_BPS, 200)\n",
            encoding="utf-8",
        )
        doc_anchor = "01-活态产品终态书/00-产品全景与核心原则.md"
        paths = [
            "app/config.py",
            "blueprint/" + self.manifest["paths"]["contract_map_file"],
            "blueprint/" + doc_anchor,
            "tests/test_fee_contract.py",
        ]
        self._set_receipt(
            paths,
            "docs_updated",
            verification=["python3 -m unittest discover -s tests -p test_fee_contract.py"],
            docs_updated=[doc_anchor],
        )
        self._stage()
        result = self._run_checker("--check-staged")
        payload = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(payload["ok"])

    def test_docs_only_change_needs_docs_only_receipt_or_pending_contract(self) -> None:
        self._commit_baseline()
        self.overview_path.write_text(
            self.overview_path.read_text(encoding="utf-8") + "\n补充产品说明。\n",
            encoding="utf-8",
        )
        self._stage()
        blocked = self._run_checker("--check-staged")
        self._assert_error(blocked, "[DOC_CODE_SYNC_REQUIRED]")

        anchor = "01-活态产品终态书/00-产品全景与核心原则.md"
        self._set_receipt(["blueprint/" + anchor], "docs_only")
        self._stage()
        accepted = self._run_checker("--check-staged")
        payload = json.loads(accepted.stdout)
        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
        self.assertTrue(payload["ok"])

    def test_new_normative_markdown_requires_a_docs_only_receipt_even_before_anchor_mapping(self) -> None:
        self._commit_baseline()
        new_doc = self.bp / "03-确定性契约与验收标尺" / "99-new-acceptance-notes.md"
        new_doc.write_text("# New acceptance notes\\n", encoding="utf-8")
        self._stage()
        blocked = self._run_checker("--check-staged")
        self._assert_error(blocked, "[DOC_CODE_SYNC_REQUIRED]")

        self._set_receipt(
            ["blueprint/03-确定性契约与验收标尺/99-new-acceptance-notes.md"],
            "docs_only",
            reason="New supporting acceptance note; no contract or implementation semantics changed.",
        )
        self._stage()
        accepted = self._run_checker("--check-staged")
        payload = json.loads(accepted.stdout)
        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
        self.assertTrue(payload["ok"])

    def test_destructive_startup_ddl_is_blocked_and_migration_needs_recovery_evidence(self) -> None:
        schema = self.repo / "db" / "schema.sql"
        schema.parent.mkdir()
        schema.write_text("CREATE TABLE current_data (id INT);\nDROP TABLE legacy_data;\n", encoding="utf-8")
        blocked_boot = self._run_checker()
        self._assert_error(blocked_boot, "[BOOT_PATH_DESTRUCTIVE_DDL]")
        schema.unlink()

        migration = self.repo / "migrations" / "001_drop.sql"
        migration.parent.mkdir()
        migration.write_text("DROP TABLE legacy_data;\n", encoding="utf-8")
        original = self.migrations_path.read_text(encoding="utf-8")
        self.migrations_path.write_text(
            original
            + "\n### MIG-01 - Retire legacy table\n"
            + "approved_by_human(@tester, 2026-12-12, scope: migrations/001_drop.sql)\n",
            encoding="utf-8",
        )
        missing_evidence = self._run_checker()
        self._assert_error(missing_evidence, "[MIGRATION_DATA_PRESERVATION_MISSING]")

        self.migrations_path.write_text(
            original
            + "\n### MIG-01 - Retire legacy table\n"
            + "approved_by_human(@tester, 2026-12-12, scope: migrations/001_drop.sql)\n"
            + "data_preservation: Verified database backup and row-count reconciliation.\n"
            + "idempotency: Migration history table prevents duplicate application.\n"
            + "rollback_plan: Restore verified backup and route traffic to previous schema.\n",
            encoding="utf-8",
        )
        accepted = self._run_checker()
        payload = json.loads(accepted.stdout)
        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
        self.assertTrue(payload["ok"])

        # Historical migration SQL remains in the repository after sealing.
        # Its sealed card must still satisfy stationary safety validation.
        self.migrations_path.write_text(
            original
            + "\n### MIG-01 - Retire legacy table\n"
            + "status: landed_and_sealed\n"
            + "approved_by_human(@tester, 2026-12-12, scope: migrations/001_drop.sql)\n"
            + "data_preservation: Verified backup and row-count reconciliation.\n"
            + "idempotency: Versioned migration history prevents reapplication.\n"
            + "rollback_plan: Restore verified backup and verify row counts.\n",
            encoding="utf-8",
        )
        sealed_history = self._run_checker()
        sealed_payload = json.loads(sealed_history.stdout)
        self.assertEqual(sealed_history.returncode, 0, sealed_history.stdout + sealed_history.stderr)
        self.assertTrue(sealed_payload["ok"])

    def test_new_source_file_must_be_mapped_or_explicitly_excluded(self) -> None:
        self._commit_baseline()
        new_file = self.repo / "app" / "new_module.py"
        new_file.write_text("def new_feature(): return True\\n", encoding="utf-8")
        self._stage()
        blocked = self._run_checker("--check-staged")
        self._assert_error(blocked, "[UNMAPPED_NEW_CODE_FILE]")

        self.contract_map["contracts"][0]["code_globs"].append("app/new_module.py")
        self._write_json(self.contract_path, self.contract_map)
        self._set_receipt(
            ["app/new_module.py", "blueprint/" + self.manifest["paths"]["contract_map_file"]],
            "code_updated",
            reason="New module is now covered by the existing application contract.",
            verification=["python3 -m unittest discover -s tests"],
        )
        self._stage()
        accepted = self._run_checker("--check-staged")
        payload = json.loads(accepted.stdout)
        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
        self.assertTrue(payload["ok"])

    def test_internal_refactor_passes_with_auditable_no_doc_impact_receipt(self) -> None:
        self._commit_baseline()
        self.app_file.write_text(
            "RESTOCKING_FEE_BPS = 0\n\ndef normalize_fee(value):\n    return int(value)\n",
            encoding="utf-8",
        )
        self._set_receipt(
            ["app/config.py"],
            "no_doc_impact",
            reason="Internal helper extraction; the confirmed fee behavior and public contract are unchanged.",
            verification=[{"command": "python3 -m unittest discover -s tests", "exit_code": 0}],
        )
        self._stage()
        result = self._run_checker("--check-staged")
        payload = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(payload["ok"])

    def test_contract_map_only_change_requires_a_valid_receipt(self) -> None:
        self._commit_baseline()
        self.contract_map["contracts"][0]["review_note"] = "Clarified owner review."
        self._write_json(self.contract_path, self.contract_map)
        self._stage()
        blocked = self._run_checker("--check-staged")
        self._assert_error(blocked, "[CONTRACT_MAP_UNEXPLAINED_DIFF]")

        self._set_receipt(
            ["blueprint/" + self.manifest["paths"]["contract_map_file"]],
            "code_updated",
            reason="Contract registry metadata clarified; code and product prose remain unchanged.",
        )
        self._stage()
        accepted = self._run_checker("--check-staged")
        payload = json.loads(accepted.stdout)
        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
        self.assertTrue(payload["ok"])

    def test_all_three_literal_assertion_operators_are_cross_language_text_checks(self) -> None:
        self.contract_map["contracts"][0]["source_assertions"] = [
            {"path": "app/config.py", "contains": "RESTOCKING_FEE_BPS = 0"},
            {"path": "app/config.py", "not_contains": "RESTOCKING_FEE_BPS = 200"},
            {"path": "app/config.py", "regex": r"RESTOCKING_FEE_BPS[ ]*=[ ]*0"},
        ]
        self._write_json(self.contract_path, self.contract_map)
        passing = self._run_checker()
        self.assertEqual(passing.returncode, 0, passing.stdout + passing.stderr)

        self.app_file.write_text("RESTOCKING_FEE_BPS = 200\\n", encoding="utf-8")
        drifted = self._run_checker()
        self._assert_error(drifted, "[CONTRACT_ASSERTION_DRIFT]")

    def test_run_gates_uses_argv_and_fails_closed_on_empty_or_shell_command(self) -> None:
        self._commit_baseline()
        self.manifest["managed_repos"][0]["gates"] = [[sys.executable, "-c", "print('gate-ok')"]]
        self._write_json(self.manifest_path, self.manifest)
        passed = self._run_checker(run_gates=True)
        self.assertEqual(passed.returncode, 0, passed.stdout + passed.stderr)

        self.manifest["managed_repos"][0]["gates"] = []
        self._write_json(self.manifest_path, self.manifest)
        empty = self._run_checker(run_gates=True)
        self._assert_error(empty, "[GATES_UNCONFIGURED]", exit_code=2)

        self.manifest["managed_repos"][0]["gates"] = [[sys.executable, "-c", "print('x'); print('y')"]]
        self._write_json(self.manifest_path, self.manifest)
        shellish = self._run_checker(run_gates=True)
        self._assert_error(shellish, "[INVALID_GATE_COMMAND]", exit_code=2)

        self.manifest["managed_repos"][0]["gates"] = [["docware-no-such-executable-150"]]
        self._write_json(self.manifest_path, self.manifest)
        missing_binary = self._run_checker(run_gates=True)
        self._assert_error(missing_binary, "[GATE_EXECUTION_ERROR]", exit_code=2)

        self.manifest["managed_repos"][0]["gates"] = [[sys.executable, "-c", "raise SystemExit(17)"]]
        self._write_json(self.manifest_path, self.manifest)
        failed_gate = self._run_checker(run_gates=True)
        self._assert_error(failed_gate, "[REPO_GATE_FAILED]", exit_code=1)

    def test_installer_propagates_run_gates_to_pre_commit_and_ci(self) -> None:
        result = run_cli(
            [
                sys.executable, str(GATES_SCRIPT), "--root", str(self.bp),
                "--run-gates", "--json",
            ],
            cwd=self.repo,
            env=self.git_env,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        hook = self.repo / ".git" / "hooks" / "pre-commit"
        workflow = self.repo / ".github" / "workflows" / "docware-blueprint-gate.yml"
        self.assertIn("--run-gates", hook.read_text(encoding="utf-8"))
        workflow_text = workflow.read_text(encoding="utf-8")
        self.assertGreaterEqual(workflow_text.count("--run-gates"), 1)

    def test_standalone_multi_repo_reads_blueprint_disk_receipt_for_code_repo_staging(self) -> None:
        standalone_root = self.base / "standalone-blueprint"
        standalone_root.mkdir()
        code_repo = self.base / "standalone-code"
        code_repo.mkdir()
        code_env = init_git_repo(code_repo)
        init = run_cli(
            [
                sys.executable, str(INIT_SCRIPT), "--root", str(standalone_root),
                "--topology", "standalone", "--lang", "en", "--name", "v150-standalone",
            ],
            cwd=standalone_root,
            env=self.git_env,
        )
        self.assertEqual(init.returncode, 0, init.stderr + init.stdout)
        app_config = code_repo / "app" / "config.py"
        app_config.parent.mkdir()
        app_config.write_text("RESTOCKING_FEE_BPS = 0\n", encoding="utf-8")
        code_commit = run_cli(["git", "add", "-A"], cwd=code_repo, env=code_env)
        self.assertEqual(code_commit.returncode, 0, code_commit.stderr)
        code_commit = run_cli(["git", "commit", "-m", "baseline"], cwd=code_repo, env=code_env)
        self.assertEqual(code_commit.returncode, 0, code_commit.stderr + code_commit.stdout)

        manifest_path = standalone_root / "blueprint.manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["managed_repos"] = [{"id": "api", "path": "../standalone-code", "gates": []}]
        self._write_json(manifest_path, manifest)
        contract_path = standalone_root / manifest["paths"]["contract_map_file"]
        overview = standalone_root / "01-end-state-spec" / "00-product-overview.md"
        contract = {
            "schema_version": "1.0",
            "contracts": [{
                "contract_id": "C-01",
                "authority": "confirmed",
                "reconciliation": "aligned",
                "lifecycle": "active",
                "repository": "api",
                "code_globs": ["app/*.py"],
                "doc_anchors": ["01-end-state-spec/00-product-overview.md"],
                "acceptance_ids": ["AC-01"],
                "source_assertions": [{
                    "path": "app/config.py",
                    "contains": "RESTOCKING_FEE_BPS = 0",
                }],
            }],
        }
        self._write_json(contract_path, contract)
        receipt_path = standalone_root / manifest["paths"]["reconciliation_file"]
        app_config.write_text(
            "RESTOCKING_FEE_BPS = 0\n\ndef normalize_fee(value):\n    return int(value)\n",
            encoding="utf-8",
        )
        base_head = run_cli(["git", "rev-parse", "HEAD"], cwd=code_repo, env=code_env)
        self.assertEqual(base_head.returncode, 0, base_head.stderr)
        self._write_json(receipt_path, {
            "schema_version": "1.0",
            "receipts": [{
                "repository": "api",
                "base_commit": base_head.stdout.strip(),
                "changed_paths": ["app/config.py"],
                "disposition": "no_doc_impact",
                "reason": "Private helper extraction does not change the confirmed contract.",
                "verification": ["python3 -m unittest discover -s tests"],
            }],
        })
        add = run_cli(["git", "add", "-A"], cwd=code_repo, env=code_env)
        self.assertEqual(add.returncode, 0, add.stderr)
        base_head = run_cli(["git", "rev-parse", "HEAD"], cwd=code_repo, env=code_env)
        self.assertEqual(base_head.returncode, 0, base_head.stderr)
        # Deliberately poison only the worktree; the staged content still satisfies C-01.
        app_config.write_text("RESTOCKING_FEE_BPS = 9999\n", encoding="utf-8")

        result = run_cli(
            [
                sys.executable, str(standalone_root / "scripts" / "check_blueprint_health.py"),
                "--root", str(standalone_root), "--check-staged", str(code_repo), "--json",
            ],
            cwd=code_repo,
            env=code_env,
        )
        payload = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(payload["ok"])
        first_commit = run_cli(
            ["git", "commit", "-m", "refactor: first standalone change"],
            cwd=code_repo, env=code_env,
        )
        self.assertEqual(first_commit.returncode, 0, first_commit.stderr + first_commit.stdout)

        committed_head = run_cli(["git", "rev-parse", "HEAD"], cwd=code_repo, env=code_env)
        self.assertEqual(committed_head.returncode, 0, committed_head.stderr)
        historical_diff = run_cli(
            [
                sys.executable, str(standalone_root / "scripts" / "check_blueprint_health.py"),
                "--root", str(standalone_root), "--check-diff", str(code_repo),
                "--diff-range", f"{base_head.stdout.strip()}..{committed_head.stdout.strip()}",
                "--json",
            ],
            cwd=code_repo, env=code_env,
        )
        historical_payload = json.loads(historical_diff.stdout)
        self.assertEqual(historical_diff.returncode, 0, historical_diff.stdout + historical_diff.stderr)
        self.assertTrue(historical_payload["ok"])

        app_config.write_text(
            "RESTOCKING_FEE_BPS = 0\n\ndef normalize_fee(value):\n    return int(value) + 1\n",
            encoding="utf-8",
        )
        run_cli(["git", "add", "-A"], cwd=code_repo, env=code_env)
        replay = run_cli(
            [
                sys.executable, str(standalone_root / "scripts" / "check_blueprint_health.py"),
                "--root", str(standalone_root), "--check-staged", str(code_repo), "--json",
            ],
            cwd=code_repo, env=code_env,
        )
        replay_payload = json.loads(replay.stdout)
        self.assertEqual(replay.returncode, 1, replay.stdout + replay.stderr)
        self.assertIn("[CODE_DOC_SYNC_REQUIRED]", "\n".join(replay_payload["errors"]))
        self.assertIn("base_commit", "\n".join(replay_payload["errors"]))

        current_head = run_cli(["git", "rev-parse", "HEAD"], cwd=code_repo, env=code_env)
        self.assertEqual(current_head.returncode, 0, current_head.stderr)
        self._write_json(receipt_path, {
            "schema_version": "1.0",
            "receipts": [{
                "repository": "api",
                "base_commit": current_head.stdout.strip(),
                "changed_paths": ["app/other.py"],
                "disposition": "no_doc_impact",
                "reason": "Wrong changed path.",
                "verification": ["unit tests"],
            }],
        })
        blocked = run_cli(
            [
                sys.executable, str(standalone_root / "scripts" / "check_blueprint_health.py"),
                "--root", str(standalone_root), "--check-staged", str(code_repo), "--json",
            ],
            cwd=code_repo,
            env=code_env,
        )
        blocked_payload = json.loads(blocked.stdout)
        self.assertEqual(blocked.returncode, 1, blocked.stdout + blocked.stderr)
        self.assertIn("[CODE_DOC_SYNC_REQUIRED]", "\n".join(blocked_payload["errors"]))



    def test_baseline_scope_allows_stationary_legacy_migration_but_not_new_destructive_delta(self) -> None:
        migration = self.repo / "migrations" / "legacy_drop.sql"
        migration.parent.mkdir()
        migration.write_text("DROP TABLE legacy_archive;\n", encoding="utf-8")
        self.manifest.setdefault("guardrails", {})["one_way_door_baseline_scopes"] = [
            "migrations/legacy_drop.sql"
        ]
        self._write_json(self.manifest_path, self.manifest)
        self.migrations_path.write_text(
            self.migrations_path.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        # Existing destructive history is tolerated only as a declared stationary baseline.
        stationary = self._run_checker()
        stationary_payload = json.loads(stationary.stdout)
        self.assertEqual(stationary.returncode, 0, stationary.stdout + stationary.stderr)
        self.assertTrue(stationary_payload["ok"])

        self._commit_baseline()
        migration.write_text(
            "DROP TABLE legacy_archive;\nDROP TABLE newly_added_table;\n",
            encoding="utf-8",
        )
        self._set_receipt(
            ["migrations/legacy_drop.sql"],
            "no_doc_impact",
            reason="Probe verifies that baseline scopes cannot authorize new destructive DDL.",
        )
        self._stage()
        changed = self._run_checker("--check-staged")
        self._assert_error(changed, "[MIGRATION_DATA_PRESERVATION_MISSING]")

    def test_repository_scans_prune_venvs_dependencies_and_layer_99_archive(self) -> None:
        env_file = (
            self.repo / ".venv" / "lib" / "python3.12"
            / "site-packages" / "alembic" / "ddl.py"
        )
        env_file.parent.mkdir(parents=True)
        env_file.write_text("DROP TABLE should_not_be_scanned;\n", encoding="utf-8")

        node_file = self.repo / "node_modules" / "alembic" / "schema.sql"
        node_file.parent.mkdir(parents=True)
        node_file.write_text("DROP TABLE dependency_fixture;\n", encoding="utf-8")

        archive_file = self.bp / "99-historical-archive" / "old" / "schema.sql"
        archive_file.parent.mkdir(parents=True)
        archive_file.write_text("DROP TABLE archived_fixture;\n", encoding="utf-8")

        result = self._run_checker()
        payload = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(payload["ok"])

    def test_previous_commit_receipt_cannot_be_replayed_for_a_later_code_delta(self) -> None:
        self._commit_baseline()
        self.app_file.write_text(
            "RESTOCKING_FEE_BPS = 0\n\ndef helper_one(): return 1\n",
            encoding="utf-8",
        )
        self._set_receipt(
            ["app/config.py"],
            "no_doc_impact",
            reason="The first change only extracts a private helper.",
        )
        self._stage()
        first = self._run_checker("--check-staged")
        first_payload = json.loads(first.stdout)
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertTrue(first_payload["ok"])
        commit = run_cli(
            ["git", "commit", "-m", "refactor: extract private helper"],
            cwd=self.repo,
            env=self.git_env,
        )
        self.assertEqual(commit.returncode, 0, commit.stderr + commit.stdout)

        self.app_file.write_text("RESTOCKING_FEE_BPS = 999\n", encoding="utf-8")
        self._stage()
        replay = self._run_checker("--check-staged")
        replay_payload = json.loads(replay.stdout)
        self.assertEqual(replay.returncode, 1, replay.stdout + replay.stderr)
        self.assertIn("[CODE_DOC_SYNC_REQUIRED]", "\n".join(replay_payload["errors"]))

    def test_staged_contract_map_not_worktree_contract_map_controls_pending_ruling(self) -> None:
        self._commit_baseline()
        self.contract_map["contracts"][0]["reconciliation"] = "pending"
        self._write_json(self.contract_path, self.contract_map)
        self.status_path.write_text(
            self.status_path.read_text(encoding="utf-8").replace("**已封存**", "**待验证**"),
            encoding="utf-8",
        )
        self.overview_path.write_text(
            self.overview_path.read_text(encoding="utf-8") + "\n本次变更等待产品规则裁决。\n",
            encoding="utf-8",
        )
        self._set_receipt(
            [
                "blueprint/01-活态产品终态书/00-产品全景与核心原则.md",
                "blueprint/04-实时构建状态快照/01-验收封存对齐表.md",
            ],
            "ruling_pending",
            reason="The normative statement is awaiting a human ruling; no implementation change is included.",
        )
        add = run_cli(
            [
                "git", "add", "--",
                "blueprint/01-活态产品终态书/00-产品全景与核心原则.md",
                "blueprint/04-实时构建状态快照/01-验收封存对齐表.md",
                "blueprint/" + self.manifest["paths"]["reconciliation_file"],
            ],
            cwd=self.repo,
            env=self.git_env,
        )
        self.assertEqual(add.returncode, 0, add.stderr)
        result = self._run_checker("--check-staged")
        payload = json.loads(result.stdout)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("[DOC_CODE_SYNC_REQUIRED]", "\n".join(payload["errors"]))

    def test_installer_cli_forwards_run_gates_to_generated_project_hooks_and_ci(self) -> None:
        project = self.base / "installer-project"
        project.mkdir()
        env = init_git_repo(project)
        blueprint = project / "blueprint"
        init = run_cli(
            [
                sys.executable, str(INIT_SCRIPT), "--root", str(blueprint),
                "--topology", "embedded", "--lang", "zh", "--name", "installer-run-gates",
            ],
            cwd=project,
            env=env,
        )
        self.assertEqual(init.returncode, 0, init.stderr + init.stdout)
        invalid_flags = run_cli(
            [
                sys.executable, str(INSTALL_SCRIPT),
                "--project", str(project),
                "--agent", "codex",
                "--run-gates",
                "--json",
            ],
            cwd=project,
            env=env,
        )
        self.assertEqual(invalid_flags.returncode, 2, invalid_flags.stdout + invalid_flags.stderr)
        self.assertIn("--run-gates requires --install-gates", invalid_flags.stderr)

        result = run_cli(
            [
                sys.executable, str(INSTALL_SCRIPT),
                "--project", str(project),
                "--agent", "codex",
                "--skill", "docware-fold",
                "--no-agents-md",
                "--install-gates",
                "--run-gates",
                "--blueprint-root", str(blueprint),
                "--json",
            ],
            cwd=project,
            env=env,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        hook = project / ".git" / "hooks" / "pre-commit"
        workflow = project / ".github" / "workflows" / "docware-blueprint-gate.yml"
        self.assertIn("--run-gates", hook.read_text(encoding="utf-8"))
        self.assertIn("--run-gates", workflow.read_text(encoding="utf-8"))


    def test_non_ff_merge_with_only_reconciliation_conflict_passes_precommit_and_ci(self) -> None:
        self.contract_map["exclude_globs"].extend(["app/a.py", "app/a2.py", "app/b.py"])
        self._write_json(self.contract_path, self.contract_map)
        self._commit_baseline()
        base = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(base.returncode, 0, base.stderr)
        receipt_rel = "blueprint/" + self.manifest["paths"]["reconciliation_file"]

        branch = run_cli(["git", "checkout", "-b", "feature/a"], cwd=self.repo, env=self.git_env)
        self.assertEqual(branch.returncode, 0, branch.stderr)
        (self.repo / "app" / "a.py").write_text("def branch_a(): return 'a'\n", encoding="utf-8")
        self._set_receipt(["app/a.py"], "no_doc_impact", reason="Independent branch A implementation-only change.")
        self._stage()
        staged_a = self._run_checker("--check-staged")
        self.assertEqual(staged_a.returncode, 0, staged_a.stdout + staged_a.stderr)
        commit_a = run_cli(["git", "commit", "-m", "refactor: branch A"], cwd=self.repo, env=self.git_env)
        self.assertEqual(commit_a.returncode, 0, commit_a.stderr + commit_a.stdout)

        # A second independent feature-branch commit must keep the first receipt
        # and append its own entry, matching the CI per-commit ledger contract.
        feature_receipt = json.loads(self.receipt_path.read_text(encoding="utf-8"))
        (self.repo / "app" / "a2.py").write_text("def branch_a2(): return 'a2'\\n", encoding="utf-8")
        feature_head = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(feature_head.returncode, 0, feature_head.stderr)
        feature_receipt["receipts"].append({
            "repository": "main",
            "base_commit": feature_head.stdout.strip(),
            "changed_paths": ["app/a2.py"],
            "disposition": "no_doc_impact",
            "reason": "Second independent feature-branch implementation-only change.",
            "verification": ["python3 -m unittest discover -s tests"],
            "docs_updated": [],
        })
        self._write_json(self.receipt_path, feature_receipt)
        self._stage()
        staged_a2 = self._run_checker("--check-staged")
        self.assertEqual(staged_a2.returncode, 0, staged_a2.stdout + staged_a2.stderr)
        commit_a2 = run_cli(["git", "commit", "-m", "refactor: branch A2"], cwd=self.repo, env=self.git_env)
        self.assertEqual(commit_a2.returncode, 0, commit_a2.stderr + commit_a2.stdout)

        checkout_main = run_cli(["git", "checkout", "main"], cwd=self.repo, env=self.git_env)
        self.assertEqual(checkout_main.returncode, 0, checkout_main.stderr)
        (self.repo / "app" / "b.py").write_text("def branch_b(): return 'b'\n", encoding="utf-8")
        self._set_receipt(["app/b.py"], "no_doc_impact", reason="Independent branch B implementation-only change.")
        self._stage()
        staged_b = self._run_checker("--check-staged")
        self.assertEqual(staged_b.returncode, 0, staged_b.stdout + staged_b.stderr)
        commit_b = run_cli(["git", "commit", "-m", "refactor: branch B"], cwd=self.repo, env=self.git_env)
        self.assertEqual(commit_b.returncode, 0, commit_b.stderr + commit_b.stdout)

        merge = run_cli(
            ["git", "merge", "--no-ff", "feature/a", "-m", "merge: reconcile branch A"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertNotEqual(merge.returncode, 0, "The two branch-local receipt rewrites should conflict.")
        feature_payload = json.loads(run_cli(
            ["git", "show", f"feature/a:{receipt_rel}"], cwd=self.repo, env=self.git_env,
        ).stdout)
        main_payload = json.loads(run_cli(
            ["git", "show", f"main:{receipt_rel}"], cwd=self.repo, env=self.git_env,
        ).stdout)
        merged_receipt = {
            "schema_version": "1.0",
            "receipts": feature_payload["receipts"] + main_payload["receipts"],
        }
        self._write_json(self.receipt_path, merged_receipt)
        add = run_cli(["git", "add", receipt_rel], cwd=self.repo, env=self.git_env)
        self.assertEqual(add.returncode, 0, add.stderr)

        staged_merge = self._run_checker("--check-staged")
        self.assertEqual(staged_merge.returncode, 0, staged_merge.stdout + staged_merge.stderr)
        merge_commit = run_cli(["git", "commit", "-m", "merge: reconcile branch A"], cwd=self.repo, env=self.git_env)
        self.assertEqual(merge_commit.returncode, 0, merge_commit.stderr + merge_commit.stdout)
        head = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(head.returncode, 0, head.stderr)

        ci = run_cli(
            [
                sys.executable, str(self.checker), "--root", str(self.bp),
                "--check-diff", str(self.repo), "--diff-range",
                f"{base.stdout.strip()}..{head.stdout.strip()}", "--json",
            ],
            cwd=self.repo, env=self.git_env,
        )
        payload = json.loads(ci.stdout)
        self.assertEqual(ci.returncode, 0, ci.stdout + ci.stderr)
        self.assertTrue(payload["ok"])

    def test_non_ff_merge_code_conflict_requires_a_merge_scoped_resolution_receipt(self) -> None:
        self.contract_map["exclude_globs"].extend(["app/shared.py", "app/feature_only.py"])
        self._write_json(self.contract_path, self.contract_map)
        self._commit_baseline()
        base = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(base.returncode, 0, base.stderr)
        receipt_rel = "blueprint/" + self.manifest["paths"]["reconciliation_file"]

        branch = run_cli(["git", "checkout", "-b", "feature/conflict"], cwd=self.repo, env=self.git_env)
        self.assertEqual(branch.returncode, 0, branch.stderr)
        (self.repo / "app" / "shared.py").write_text("def shared(): return 'feature'\n", encoding="utf-8")
        self._set_receipt(["app/shared.py"], "no_doc_impact", reason="Feature branch private helper implementation.")
        self._stage()
        staged_feature = self._run_checker("--check-staged")
        self.assertEqual(staged_feature.returncode, 0, staged_feature.stdout + staged_feature.stderr)
        feature_commit = run_cli(["git", "commit", "-m", "refactor: feature helper"], cwd=self.repo, env=self.git_env)
        self.assertEqual(feature_commit.returncode, 0, feature_commit.stderr + feature_commit.stdout)

        feature_receipt = json.loads(self.receipt_path.read_text(encoding="utf-8"))
        (self.repo / "app" / "feature_only.py").write_text(
            "def feature_only(): return True\\n", encoding="utf-8"
        )
        feature_head = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(feature_head.returncode, 0, feature_head.stderr)
        feature_receipt["receipts"].append({
            "repository": "main",
            "base_commit": feature_head.stdout.strip(),
            "changed_paths": ["app/feature_only.py"],
            "disposition": "no_doc_impact",
            "reason": "Second independent feature branch implementation-only change.",
            "verification": ["python3 -m unittest discover -s tests"],
            "docs_updated": [],
        })
        self._write_json(self.receipt_path, feature_receipt)
        self._stage()
        staged_feature_only = self._run_checker("--check-staged")
        self.assertEqual(staged_feature_only.returncode, 0, staged_feature_only.stdout + staged_feature_only.stderr)
        feature_only_commit = run_cli(
            ["git", "commit", "-m", "refactor: feature-only helper"], cwd=self.repo, env=self.git_env
        )
        self.assertEqual(feature_only_commit.returncode, 0, feature_only_commit.stderr + feature_only_commit.stdout)

        checkout_main = run_cli(["git", "checkout", "main"], cwd=self.repo, env=self.git_env)
        self.assertEqual(checkout_main.returncode, 0, checkout_main.stderr)
        (self.repo / "app" / "shared.py").write_text("def shared(): return 'main'\n", encoding="utf-8")
        self._set_receipt(["app/shared.py"], "no_doc_impact", reason="Main branch private helper implementation.")
        self._stage()
        staged_main = self._run_checker("--check-staged")
        self.assertEqual(staged_main.returncode, 0, staged_main.stdout + staged_main.stderr)
        main_commit = run_cli(["git", "commit", "-m", "refactor: main helper"], cwd=self.repo, env=self.git_env)
        self.assertEqual(main_commit.returncode, 0, main_commit.stderr + main_commit.stdout)
        main_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(main_sha.returncode, 0, main_sha.stderr)

        merge = run_cli(
            ["git", "merge", "--no-ff", "feature/conflict", "-m", "merge: resolve helper conflict"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertNotEqual(merge.returncode, 0, "The overlapping source edit should require conflict resolution.")
        (self.repo / "app" / "shared.py").write_text("def shared(): return 'resolved'\n", encoding="utf-8")

        feature_payload = json.loads(run_cli(
            ["git", "show", f"feature/conflict:{receipt_rel}"], cwd=self.repo, env=self.git_env,
        ).stdout)
        main_payload = json.loads(run_cli(
            ["git", "show", f"main:{receipt_rel}"], cwd=self.repo, env=self.git_env,
        ).stdout)
        merged_receipts = feature_payload["receipts"] + main_payload["receipts"]
        self._write_json(self.receipt_path, {"schema_version": "1.0", "receipts": merged_receipts})
        add = run_cli(["git", "add", "-A"], cwd=self.repo, env=self.git_env)
        self.assertEqual(add.returncode, 0, add.stderr)

        missing_resolution_receipt = self._run_checker("--check-staged")
        self._assert_error(missing_resolution_receipt, "[CODE_DOC_SYNC_REQUIRED]")

        merged_receipts.append({
            "repository": "main",
            "base_commit": main_sha.stdout.strip(),
            "changed_paths": ["app/shared.py"],
            "disposition": "no_doc_impact",
            "reason": "Manual conflict resolution preserves the confirmed contract and changes only a private helper.",
            "verification": ["python3 -m unittest discover -s tests"],
            "docs_updated": [],
        })
        self._write_json(self.receipt_path, {"schema_version": "1.0", "receipts": merged_receipts})
        add = run_cli(["git", "add", "-A"], cwd=self.repo, env=self.git_env)
        self.assertEqual(add.returncode, 0, add.stderr)

        staged_merge = self._run_checker("--check-staged")
        self.assertEqual(staged_merge.returncode, 0, staged_merge.stdout + staged_merge.stderr)
        merge_commit = run_cli(["git", "commit", "-m", "merge: resolve helper conflict"], cwd=self.repo, env=self.git_env)
        self.assertEqual(merge_commit.returncode, 0, merge_commit.stderr + merge_commit.stdout)
        head = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(head.returncode, 0, head.stderr)

        ci = run_cli(
            [
                sys.executable, str(self.checker), "--root", str(self.bp),
                "--check-diff", str(self.repo), "--diff-range",
                f"{base.stdout.strip()}..{head.stdout.strip()}", "--json",
            ],
            cwd=self.repo, env=self.git_env,
        )
        payload = json.loads(ci.stdout)
        self.assertEqual(ci.returncode, 0, ci.stdout + ci.stderr)
        self.assertTrue(payload["ok"])

    def test_pre_merge_commit_forwarded_pre_commit_accepts_clean_multicommit_automatic_merge(self) -> None:
        self.contract_map["contracts"][0]["code_globs"].extend(["app/other.py", "app/another.py"])
        self._write_json(self.contract_path, self.contract_map)
        self._commit_baseline()

        branch = run_cli(["git", "checkout", "-b", "feature/automatic-merge"], cwd=self.repo, env=self.git_env)
        self.assertEqual(branch.returncode, 0, branch.stderr)

        (self.repo / "app" / "other.py").write_text("FEATURE_FLAG_A = True\n", encoding="utf-8")
        self._set_receipt(["app/other.py"], "no_doc_impact", reason="First feature change.")
        self._stage()
        first = run_cli(["git", "commit", "-m", "feat: first mapped change"], cwd=self.repo, env=self.git_env)
        self.assertEqual(first.returncode, 0, first.stderr + first.stdout)

        payload = json.loads(self.receipt_path.read_text(encoding="utf-8"))
        payload["receipts"].append({
            "repository": "main",
            "changed_paths": ["app/another.py"],
            "disposition": "no_doc_impact",
            "reason": "Second independent feature commit.",
            "verification": ["python3 -m unittest discover -s tests"],
            "docs_updated": [],
        })
        (self.repo / "app" / "another.py").write_text("FEATURE_FLAG_B = True\n", encoding="utf-8")
        self._write_json(self.receipt_path, payload)
        self._stage()
        second = run_cli(["git", "commit", "-m", "feat: second mapped change"], cwd=self.repo, env=self.git_env)
        self.assertEqual(second.returncode, 0, second.stderr + second.stdout)

        checkout_main = run_cli(["git", "checkout", "main"], cwd=self.repo, env=self.git_env)
        self.assertEqual(checkout_main.returncode, 0, checkout_main.stderr)
        (self.repo / "notes.txt").write_text("independent mainline note\n", encoding="utf-8")
        self._stage()
        main_commit = run_cli(["git", "commit", "-m", "docs: unrelated repository note"], cwd=self.repo, env=self.git_env)
        self.assertEqual(main_commit.returncode, 0, main_commit.stderr + main_commit.stdout)

        hooks = self.repo / ".git" / "hooks"
        hooks.mkdir(parents=True, exist_ok=True)
        checker_hook = (
            "#!/bin/sh\n"
            + "exec "
            + shlex.quote(sys.executable)
            + " "
            + shlex.quote(str(self.checker))
            + " --root "
            + shlex.quote(str(self.bp))
            + " --check-staged "
            + shlex.quote(str(self.repo))
            + " --json\n"
        )
        pre_commit = hooks / "pre-commit"
        pre_commit.write_text(checker_hook, encoding="utf-8")
        pre_commit.chmod(0o755)
        pre_merge = hooks / "pre-merge-commit"
        pre_merge_text = chr(10).join([
            "#!/bin/sh",
            "git rev-parse -q --verify MERGE_HEAD >/dev/null 2>&1 && exit 9",
            "exec " + shlex.quote(str(pre_commit)),
        ]) + chr(10)
        pre_merge.write_text(pre_merge_text, encoding="utf-8")
        pre_merge.chmod(0o755)

        merge = run_cli(
            ["git", "merge", "--no-ff", "feature/automatic-merge", "-m", "merge: clean automatic merge"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(merge.returncode, 0, merge.stderr + merge.stdout)
        self.assertTrue((self.repo / "app" / "other.py").is_file())

    def test_checker_fails_closed_on_git_237_when_merge_tree_is_required(self) -> None:
        import shutil

        self.contract_map["contracts"][0]["code_globs"].append("app/other.py")
        self._write_json(self.contract_path, self.contract_map)
        self._commit_baseline()

        feature = run_cli(["git", "checkout", "-b", "feature/git-237"], cwd=self.repo, env=self.git_env)
        self.assertEqual(feature.returncode, 0, feature.stderr)
        (self.repo / "app" / "other.py").write_text("FEATURE_ENABLED = True\\n", encoding="utf-8")
        self._set_receipt(["app/other.py"], "no_doc_impact", reason="Feature branch change with local receipt.")
        self._stage()
        feature_commit = run_cli(["git", "commit", "-m", "feat: add mapped helper"], cwd=self.repo, env=self.git_env)
        self.assertEqual(feature_commit.returncode, 0, feature_commit.stderr + feature_commit.stdout)

        checkout_main = run_cli(["git", "checkout", "main"], cwd=self.repo, env=self.git_env)
        self.assertEqual(checkout_main.returncode, 0, checkout_main.stderr)
        (self.repo / "notes.txt").write_text("Independent mainline note.\\n", encoding="utf-8")
        self._stage()
        main_commit = run_cli(["git", "commit", "-m", "docs: mainline note"], cwd=self.repo, env=self.git_env)
        self.assertEqual(main_commit.returncode, 0, main_commit.stderr + main_commit.stdout)
        merge = run_cli(
            ["git", "merge", "--no-ff", "--no-commit", "feature/git-237"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(merge.returncode, 0, merge.stderr + merge.stdout)

        real_git = shutil.which("git")
        self.assertTrue(real_git)
        fake_bin = self.base / "old-git-bin"
        fake_bin.mkdir()
        fake_git = fake_bin / "git"
        fake_git.write_text(
            chr(10).join([
                "#!/bin/sh",
                'if [ "$1" = "--version" ]; then echo "git version 2.37.9"; exit 0; fi',
                "exec " + shlex.quote(real_git) + ' "$@"',
                "",
            ]),
            encoding="utf-8",
        )
        fake_git.chmod(0o755)
        env = dict(self.git_env)
        env["PATH"] = str(fake_bin) + os.pathsep + env.get("PATH", os.environ.get("PATH", ""))
        fake_version = run_cli(["git", "--version"], cwd=self.repo, env=env)
        self.assertEqual(fake_version.stdout.strip(), "git version 2.37.9")
        rejected = run_cli(
            [
                sys.executable, str(self.checker),
                "--root", str(self.bp), "--check-staged", str(self.repo), "--json",
            ],
            cwd=self.repo, env=env,
        )
        payload = json.loads(rejected.stdout)
        self.assertEqual(rejected.returncode, 2, rejected.stdout + rejected.stderr)
        self.assertIn(
            "[GIT_CHECK_ERROR] Docware merge gate requires Git 2.38+ (detected 2.37.9)",
            "\\n".join(payload["errors"]),
        )

    def test_local_no_commit_evil_merge_is_rejected_by_resolution_delta_gate(self) -> None:
        self.contract_map["contracts"][0]["code_globs"].append("app/config_helper.py")
        self._write_json(self.contract_path, self.contract_map)
        self._commit_baseline()

        branch = run_cli(["git", "checkout", "-b", "feature/no-commit"], cwd=self.repo, env=self.git_env)
        self.assertEqual(branch.returncode, 0, branch.stderr)
        (self.repo / "app" / "config_helper.py").write_text("HELPER_ENABLED = True\n", encoding="utf-8")
        self._set_receipt(["app/config_helper.py"], "no_doc_impact", reason="Feature implementation with ledger.")
        self._stage()
        feature_commit = run_cli(["git", "commit", "-m", "feat: mapped change"], cwd=self.repo, env=self.git_env)
        self.assertEqual(feature_commit.returncode, 0, feature_commit.stderr + feature_commit.stdout)

        checkout_main = run_cli(["git", "checkout", "main"], cwd=self.repo, env=self.git_env)
        self.assertEqual(checkout_main.returncode, 0, checkout_main.stderr)
        (self.repo / "notes.txt").write_text("mainline\n", encoding="utf-8")
        self._stage()
        main_commit = run_cli(["git", "commit", "-m", "docs: mainline note"], cwd=self.repo, env=self.git_env)
        self.assertEqual(main_commit.returncode, 0, main_commit.stderr + main_commit.stdout)

        merge = run_cli(
            ["git", "merge", "--no-ff", "--no-commit", "feature/no-commit"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(merge.returncode, 0, merge.stderr + merge.stdout)
        (self.repo / "app" / "other.py").write_text("EVIL_UNDECLARED = True\n", encoding="utf-8")
        self._stage()
        rejected = self._run_checker("--check-staged")
        self.assertEqual(rejected.returncode, 1, rejected.stdout + rejected.stderr)
        payload = json.loads(rejected.stdout)
        self.assertIn("[CODE_DOC_SYNC_REQUIRED]", "\n".join(payload["errors"]))

    def test_gate_installer_requires_git_238_and_emits_real_python_probe(self) -> None:
        import shutil

        real_git = shutil.which("git")
        self.assertTrue(real_git)
        fake_bin = self.base / "fake-bin"
        fake_bin.mkdir()
        fake_git = fake_bin / "git"
        fake_lines = [
            "#!/bin/sh",
            'if [ "$1" = "--version" ]; then echo "git version 2.37.9"; exit 0; fi',
            "exec " + shlex.quote(real_git) + ' "$@"',
        ]
        fake_git.write_text("\n".join(fake_lines) + "\n", encoding="utf-8")
        fake_git.chmod(0o755)
        env = dict(self.git_env)
        env["PATH"] = str(fake_bin) + os.pathsep + env.get("PATH", os.environ.get("PATH", ""))
        old_git = run_cli(
            [sys.executable, str(GATES_SCRIPT), "--root", str(self.bp), "--repo", str(self.repo), "--no-ci"],
            cwd=self.repo, env=env,
        )
        self.assertNotEqual(old_git.returncode, 0)
        self.assertIn("[GIT_CHECK_ERROR] Docware merge gate requires Git 2.38+", old_git.stderr)

        current = run_cli(
            [sys.executable, str(GATES_SCRIPT), "--root", str(self.bp), "--repo", str(self.repo), "--no-ci"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(current.returncode, 0, current.stderr + current.stdout)
        hook = (self.repo / ".git" / "hooks" / "pre-commit").read_text(encoding="utf-8")
        self.assertIn('python3 -c "import sys" >/dev/null 2>&1', hook)
        self.assertIn('python -c "import sys" >/dev/null 2>&1', hook)

    def test_pre_commit_hook_falls_back_when_python3_is_present_but_not_executable(self) -> None:
        self._commit_baseline()
        installed = run_cli(
            [
                sys.executable, str(GATES_SCRIPT),
                "--root", str(self.bp), "--repo", str(self.repo), "--no-ci", "--json",
            ],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(installed.returncode, 0, installed.stderr + installed.stdout)
        install_payload = json.loads(installed.stdout)
        self.assertTrue(any(op.get("gate") == "git_pre_commit" for op in install_payload["operations"]))
        hook_path = self.repo / ".git" / "hooks" / "pre-commit"
        self.assertTrue(hook_path.is_file(), f"Docware pre-commit hook missing: {hook_path}")
        self.assertIn('python3 -c "import sys"', hook_path.read_text(encoding="utf-8"))

        self.app_file.write_text("RESTOCKING_FEE_BPS = 200\\n", encoding="utf-8")
        self.contract_map["contracts"][0]["source_assertions"][0]["contains"] = "RESTOCKING_FEE_BPS = 200"
        self._write_json(self.contract_path, self.contract_map)
        self._stage()
        receipt = run_cli(
            [
                sys.executable, str(RECEIPT_SCRIPT),
                "--root", str(self.bp), "--repo", str(self.repo),
                "--disposition", "code_updated",
                "--reason", "The confirmed fee-rate contract changed with its source and acceptance baseline.",
                "--verify", "Existing focused fee test passed in the test process.",
            ],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(receipt.returncode, 0, receipt.stderr + receipt.stdout)

        fake_bin = self.base / "python-stubs"
        fake_bin.mkdir()
        python3_probe = self.base / "python3-probe.log"
        python_fallback_probe = self.base / "python-fallback.log"
        python3_stub = fake_bin / "python3"
        python3_stub.write_text(
            chr(10).join([
                "#!/bin/sh",
                "echo called > " + shlex.quote(str(python3_probe)),
                "exit 127",
                "",
            ]),
            encoding="utf-8",
        )
        python3_stub.chmod(0o755)
        python_fallback = fake_bin / "python"
        python_fallback.write_text(
            chr(10).join([
                "#!/bin/sh",
                "echo called > " + shlex.quote(str(python_fallback_probe)),
                "exec " + shlex.quote(sys.executable) + ' "$@"',
                "",
            ]),
            encoding="utf-8",
        )
        python_fallback.chmod(0o755)

        env = dict(self.git_env)
        env["PATH"] = str(fake_bin) + os.pathsep + env.get("PATH", os.environ.get("PATH", ""))
        hook_run = run_cli(["sh", str(hook_path)], cwd=self.repo, env=env)
        self.assertEqual(hook_run.returncode, 0, hook_run.stderr + hook_run.stdout)
        self.assertTrue(python3_probe.is_file(), "the non-working python3 alias was not executed")
        self.assertTrue(python_fallback_probe.is_file(), "the hook did not fall back to working python")
        # Clear direct-run evidence; the Git commit below must invoke the hook again.
        python3_probe.unlink()
        python_fallback_probe.unlink()
        commit = run_cli(
            ["git", "commit", "-m", "feat: verify real Python fallback"],
            cwd=self.repo, env=env,
        )
        self.assertEqual(commit.returncode, 0, commit.stderr + commit.stdout)
        self.assertTrue(python3_probe.is_file(), "the non-working python3 alias was not executed")
        self.assertTrue(python_fallback_probe.is_file(), "the hook did not fall back to working python")

    def test_repository_ci_and_gitattributes_encode_cross_platform_contract(self) -> None:
        workflow = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        attributes = (REPO_ROOT / ".gitattributes").read_text(encoding="utf-8")
        self.assertIn("ubuntu-latest", workflow)
        self.assertIn("windows-latest", workflow)
        self.assertIn("python -m unittest discover -s tests -v", workflow)
        self.assertIn("python scripts/package_zips.py --verify", workflow)
        self.assertIn("core.autocrlf true", workflow)
        self.assertIn("* text=auto eol=lf", attributes)
        self.assertIn("*.ps1 text eol=crlf", attributes)
        self.assertTrue((REPO_ROOT / "CHANGELOG.md").is_file())
        self.assertTrue((REPO_ROOT / "CONTRIBUTING.md").is_file())

    def test_record_receipt_generates_and_stages_explicit_append_only_receipt(self) -> None:
        self.contract_map["contracts"][0]["code_globs"].append("app/helper.py")
        self._write_json(self.contract_path, self.contract_map)
        self._commit_baseline()

        helper = self.repo / "app" / "helper.py"
        helper.write_text("def helper(): return 1\\n", encoding="utf-8")
        self._stage()
        result = run_cli(
            [
                sys.executable, str(RECEIPT_SCRIPT),
                "--root", str(self.bp), "--repo", str(self.repo),
                "--disposition", "no_doc_impact",
                "--reason", "Internal helper extraction; public behavior is unchanged.",
                "--verify", "python3 -m unittest discover -s tests",
                "--verify-cmd", f"{shlex.quote(sys.executable)} -c pass",
            ],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        payload = json.loads(self.receipt_path.read_text(encoding="utf-8"))
        self.assertEqual(len(payload["receipts"]), 1)
        receipt = payload["receipts"][0]
        self.assertEqual(receipt["changed_paths"], ["app/helper.py"])
        self.assertEqual(receipt["disposition"], "no_doc_impact")
        baseline_head = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env).stdout.strip()
        self.assertEqual(receipt["base_commit"], baseline_head)
        self.assertEqual(receipt["verification"][-1]["exit_code"], 0)
        staged = run_cli(["git", "diff", "--cached", "--name-only"], cwd=self.repo, env=self.git_env)
        self.assertIn("reconciliation.json", staged.stdout)
        checked = self._run_checker("--check-staged")
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)

    def test_embedded_receipt_history_is_bound_to_the_exact_pre_change_head(self) -> None:
        self._commit_baseline()
        initial_head = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env).stdout.strip()

        # Plant an older entry with the same path set and a stale base binding.
        # The next valid receipt must win by commit identity, not by ledger order.
        self.app_file.write_text(
            "RESTOCKING_FEE_BPS = 0\n\n# First implementation revision.\n",
            encoding="utf-8",
        )
        self._write_json(self.receipt_path, {
            "schema_version": "1.0",
            "receipts": [{
                "repository": "main",
                "changed_paths": ["app/config.py"],
                "disposition": "ruling_pending",
                "reason": "Historical disposition for an earlier revision.",
                "verification": ["historical test evidence"],
                "docs_updated": [],
                "base_commit": "f" * 40,
            }],
        })
        self._stage()
        historical_commit = run_cli(
            ["git", "commit", "-m", "test: retain historical receipt"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(historical_commit.returncode, 0, historical_commit.stderr + historical_commit.stdout)
        current_base = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env).stdout.strip()
        self.assertNotEqual(current_base, initial_head)

        # Re-edit the exact same file. record_receipt must append a receipt bound
        # to current_base, and the checker must skip the older ruling_pending row.
        self.app_file.write_text(
            "RESTOCKING_FEE_BPS = 0\n\ndef extracted_helper():\n    return True\n",
            encoding="utf-8",
        )
        self._stage()
        generated = run_cli(
            [
                sys.executable, str(RECEIPT_SCRIPT),
                "--root", str(self.bp), "--repo", str(self.repo),
                "--disposition", "no_doc_impact",
                "--reason", "Pure internal helper extraction.",
                "--verify", "python3 -m unittest discover -s tests",
            ],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(generated.returncode, 0, generated.stderr + generated.stdout)
        payload = json.loads(self.receipt_path.read_text(encoding="utf-8"))
        self.assertEqual(len(payload["receipts"]), 2)
        self.assertEqual(payload["receipts"][1]["base_commit"], current_base)
        checked = self._run_checker("--check-staged")
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)

        second_commit = run_cli(
            ["git", "commit", "-m", "refactor: extract internal helper"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(second_commit.returncode, 0, second_commit.stderr + second_commit.stdout)
        second_head = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env).stdout.strip()

        # Replaying the previous no_doc_impact receipt against another edit to the
        # same path must fail even if reconciliation.json is touched as whitespace.
        self.app_file.write_text(
            "RESTOCKING_FEE_BPS = 0\n\ndef extracted_helper():\n    return True\n\ndef another_helper():\n    return False\n",
            encoding="utf-8",
        )
        self.receipt_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=4) + "\n",
            encoding="utf-8",
        )
        self._stage()
        replay = self._run_checker("--check-staged")
        self._assert_error(replay, "[CODE_DOC_SYNC_REQUIRED]")
        self.assertIn("receipt base_commit must equal", replay.stdout)

    def test_record_receipt_and_checker_apply_identical_agent_metadata_filtering(self) -> None:
        self._commit_baseline()
        self.app_file.write_text(
            "RESTOCKING_FEE_BPS = 0\n\ndef private_helper(): return 1\n",
            encoding="utf-8",
        )
        (self.repo / "AGENTS.md").write_text("Repository-specific agent instructions.\n", encoding="utf-8")
        managed_gate = self.repo / ".github" / "workflows" / "docware-blueprint-gate.yml"
        managed_gate.parent.mkdir(parents=True, exist_ok=True)
        managed_gate.write_text("name: Docware Blueprint Gate\n", encoding="utf-8")
        self._stage()

        generated = run_cli(
            [
                sys.executable, str(RECEIPT_SCRIPT),
                "--root", str(self.bp), "--repo", str(self.repo),
                "--disposition", "no_doc_impact",
                "--reason", "Private helper extraction and agent bridge refresh.",
                "--verify", "python3 -m unittest discover -s tests",
            ],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(generated.returncode, 0, generated.stderr + generated.stdout)
        receipt = json.loads(self.receipt_path.read_text(encoding="utf-8"))["receipts"][-1]
        self.assertEqual(receipt["changed_paths"], ["app/config.py"])
        self.assertIn("base_commit", receipt)
        checked = self._run_checker("--check-staged")
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)

    def test_record_receipt_reports_each_unmerged_path_without_nul_bytes(self) -> None:
        for path in ("app/first.py", "app/second.py"):
            self.contract_map["contracts"][0]["code_globs"].append(path)
            target = self.repo / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("BASE_VALUE = 0\n", encoding="utf-8")
        self._write_json(self.contract_path, self.contract_map)
        self._commit_baseline()

        feature = run_cli(
            ["git", "checkout", "-b", "feature/multiple-conflicts"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(feature.returncode, 0, feature.stderr)
        for path in ("app/first.py", "app/second.py"):
            (self.repo / path).write_text("FEATURE_VALUE = 1\n", encoding="utf-8")
        self._stage()
        feature_commit = run_cli(
            ["git", "commit", "-m", "feat: change both files on feature"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(feature_commit.returncode, 0, feature_commit.stderr + feature_commit.stdout)

        main = run_cli(["git", "checkout", "main"], cwd=self.repo, env=self.git_env)
        self.assertEqual(main.returncode, 0, main.stderr)
        for path in ("app/first.py", "app/second.py"):
            (self.repo / path).write_text("MAIN_VALUE = 1\n", encoding="utf-8")
        self._stage()
        main_commit = run_cli(
            ["git", "commit", "-m", "feat: change both files on main"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(main_commit.returncode, 0, main_commit.stderr + main_commit.stdout)

        merge = run_cli(
            ["git", "merge", "--no-ff", "--no-commit", "feature/multiple-conflicts"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertNotEqual(merge.returncode, 0, "Both overlapping files should enter conflict resolution.")
        unresolved = run_cli(
            [
                sys.executable, str(RECEIPT_SCRIPT),
                "--root", str(self.bp), "--repo", str(self.repo),
                "--disposition", "no_doc_impact",
                "--reason", "Must reject an unresolved multi-file merge.",
                "--verify", "pending",
            ],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(unresolved.returncode, 1)
        self.assertIn("[MERGE_CONFLICTS_UNRESOLVED]", unresolved.stderr)
        self.assertIn("app/first.py", unresolved.stderr)
        self.assertIn("app/second.py", unresolved.stderr)
        self.assertNotIn("\x00", unresolved.stderr)

    def test_record_receipt_merge_conflict_only_records_resolution_delta_and_first_parent(self) -> None:
        self.contract_map["contracts"][0]["code_globs"].append("app/shared.py")
        self._write_json(self.contract_path, self.contract_map)
        self._commit_baseline()

        feature = run_cli(["git", "checkout", "-b", "feature/receipt-resolution"], cwd=self.repo, env=self.git_env)
        self.assertEqual(feature.returncode, 0, feature.stderr)
        shared = self.repo / "app" / "shared.py"
        shared.write_text("FEATURE_VALUE = 1\\n", encoding="utf-8")
        self._set_receipt(["app/shared.py"], "no_doc_impact", reason="Feature-side implementation.")
        self._stage()
        feature_commit = run_cli(["git", "commit", "-m", "feat: feature shared implementation"], cwd=self.repo, env=self.git_env)
        self.assertEqual(feature_commit.returncode, 0, feature_commit.stderr + feature_commit.stdout)

        checkout_main = run_cli(["git", "checkout", "main"], cwd=self.repo, env=self.git_env)
        self.assertEqual(checkout_main.returncode, 0, checkout_main.stderr)
        shared.write_text("MAIN_VALUE = 1\\n", encoding="utf-8")
        self._set_receipt(["app/shared.py"], "no_doc_impact", reason="Main-side implementation.")
        self._stage()
        main_commit = run_cli(["git", "commit", "-m", "feat: main shared implementation"], cwd=self.repo, env=self.git_env)
        self.assertEqual(main_commit.returncode, 0, main_commit.stderr + main_commit.stdout)
        first_parent = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env).stdout.strip()

        merge = run_cli(
            ["git", "merge", "--no-ff", "--no-commit", "feature/receipt-resolution"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertNotEqual(merge.returncode, 0, "Overlapping edits must enter conflict resolution.")
        unresolved_receipt = run_cli(
            [
                sys.executable, str(RECEIPT_SCRIPT),
                "--root", str(self.bp), "--repo", str(self.repo),
                "--disposition", "no_doc_impact",
                "--reason", "Must not reconcile before conflicts are resolved.",
                "--verify", "pending",
            ],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(unresolved_receipt.returncode, 1)
        self.assertIn("[MERGE_CONFLICTS_UNRESOLVED]", unresolved_receipt.stderr)
        shared.write_text("RESOLVED_VALUE = 1\\n", encoding="utf-8")
        feature_payload = json.loads(run_cli(
            ["git", "show", f"feature/receipt-resolution:{self.receipt_path.relative_to(self.repo).as_posix()}"],
            cwd=self.repo, env=self.git_env,
        ).stdout)
        main_payload = json.loads(run_cli(
            ["git", "show", f"main:{self.receipt_path.relative_to(self.repo).as_posix()}"],
            cwd=self.repo, env=self.git_env,
        ).stdout)
        self._write_json(self.receipt_path, {
            "schema_version": "1.0",
            "receipts": feature_payload["receipts"] + main_payload["receipts"],
        })
        self._stage()

        generated = run_cli(
            [
                sys.executable, str(RECEIPT_SCRIPT),
                "--root", str(self.bp), "--repo", str(self.repo),
                "--disposition", "no_doc_impact",
                "--reason", "Manual merge resolution only changes a private helper.",
                "--verify", "python3 -m unittest discover -s tests",
            ],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(generated.returncode, 0, generated.stderr + generated.stdout)
        receipt_payload = json.loads(self.receipt_path.read_text(encoding="utf-8"))
        resolution_receipt = receipt_payload["receipts"][-1]
        self.assertEqual(resolution_receipt["changed_paths"], ["app/shared.py"])
        self.assertEqual(resolution_receipt["base_commit"], first_parent)
        checked = self._run_checker("--check-staged")
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)

    def test_record_receipt_requires_explicit_inputs_and_warns_on_unmapped_source(self) -> None:
        self._commit_baseline()
        receipt_before = self.receipt_path.read_text(encoding="utf-8")
        new_file = self.repo / "app" / "not_mapped.py"
        new_file.write_text("VALUE = 1\\n", encoding="utf-8")
        self._stage()
        rejected = run_cli(
            [
                sys.executable, str(RECEIPT_SCRIPT),
                "--root", str(self.bp), "--repo", str(self.repo),
                "--disposition", "no_doc_impact",
                "--reason", "A new helper without a contract mapping.",
                "--verify", "python3 -m unittest discover -s tests",
            ],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(rejected.returncode, 1, rejected.stderr + rejected.stdout)
        self.assertIn("[UNMAPPED_NEW_CODE_FILE]", rejected.stderr)
        self.assertEqual(self.receipt_path.read_text(encoding="utf-8"), receipt_before)
        staged = run_cli(["git", "diff", "--cached", "--name-only"], cwd=self.repo, env=self.git_env)
        self.assertNotIn("reconciliation.json", staged.stdout)

        missing_reason = run_cli(
            [
                sys.executable, str(RECEIPT_SCRIPT),
                "--root", str(self.bp), "--repo", str(self.repo),
                "--disposition", "no_doc_impact",
                "--verify", "python3 -m unittest discover -s tests",
            ],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(missing_reason.returncode, 2)

    def test_record_receipt_standalone_appends_base_commit_bound_ledger_entries(self) -> None:
        bp = self.base / "receipt-blueprint-standalone"
        code = self.base / "receipt-code-standalone"
        bp.mkdir()
        code.mkdir()
        bp_env = init_git_repo(bp)
        code_env = init_git_repo(code)

        initialized = run_cli(
            [
                sys.executable, str(INIT_SCRIPT), "--root", str(bp),
                "--topology", "standalone", "--lang", "en", "--name", "receipt-standalone",
            ],
            cwd=bp, env=bp_env,
        )
        self.assertEqual(initialized.returncode, 0, initialized.stderr + initialized.stdout)

        manifest_path = bp / "blueprint.manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["managed_repos"] = [{"id": "api", "path": "../receipt-code-standalone", "gates": []}]
        self._write_json(manifest_path, manifest)
        contract_path = bp / manifest["paths"]["contract_map_file"]
        self._write_json(contract_path, {
            "schema_version": "1.0",
            "contracts": [{
                "contract_id": "C-01",
                "authority": "confirmed",
                "reconciliation": "aligned",
                "lifecycle": "active",
                "repository": "api",
                "code_globs": ["app/*.py"],
                "doc_anchors": [],
                "acceptance_ids": [],
                "source_assertions": [],
            }],
        })
        bp_add = run_cli(["git", "add", "-A"], cwd=bp, env=bp_env)
        self.assertEqual(bp_add.returncode, 0, bp_add.stderr)
        bp_commit = run_cli(["git", "commit", "-m", "baseline: standalone Blueprint"], cwd=bp, env=bp_env)
        self.assertEqual(bp_commit.returncode, 0, bp_commit.stderr + bp_commit.stdout)

        config = code / "app" / "config.py"
        config.parent.mkdir(parents=True)
        config.write_text("RESTOCKING_FEE_BPS = 0\\n", encoding="utf-8")
        code_add = run_cli(["git", "add", "-A"], cwd=code, env=code_env)
        self.assertEqual(code_add.returncode, 0, code_add.stderr)
        baseline = run_cli(["git", "commit", "-m", "baseline: code repository"], cwd=code, env=code_env)
        self.assertEqual(baseline.returncode, 0, baseline.stderr + baseline.stdout)

        first_base = run_cli(["git", "rev-parse", "HEAD"], cwd=code, env=code_env).stdout.strip()
        config.write_text(
            "RESTOCKING_FEE_BPS = 0\\n\\ndef normalize_fee(value):\\n    return int(value)\\n",
            encoding="utf-8",
        )
        code_add = run_cli(["git", "add", "-A"], cwd=code, env=code_env)
        self.assertEqual(code_add.returncode, 0, code_add.stderr)
        first_receipt = run_cli(
            [
                sys.executable, str(RECEIPT_SCRIPT),
                "--root", str(bp), "--repo", str(code),
                "--disposition", "no_doc_impact",
                "--reason", "Standalone private helper extraction.",
                "--verify-cmd", shlex.quote(sys.executable) + " -c pass",
            ],
            cwd=code, env=code_env,
        )
        self.assertEqual(first_receipt.returncode, 0, first_receipt.stderr + first_receipt.stdout)

        receipt_path = bp / manifest["paths"]["reconciliation_file"]
        payload = json.loads(receipt_path.read_text(encoding="utf-8"))
        self.assertEqual(len(payload["receipts"]), 1)
        self.assertEqual(payload["receipts"][0]["repository"], "api")
        self.assertEqual(payload["receipts"][0]["base_commit"], first_base)
        self.assertEqual(payload["receipts"][0]["changed_paths"], ["app/config.py"])

        check_first = run_cli(
            [
                sys.executable, str(bp / "scripts" / "check_blueprint_health.py"),
                "--root", str(bp), "--check-staged", str(code), "--json",
            ],
            cwd=code, env=code_env,
        )
        self.assertEqual(check_first.returncode, 0, check_first.stdout + check_first.stderr)

        code_commit = run_cli(["git", "commit", "-m", "refactor: normalize fee helper"], cwd=code, env=code_env)
        self.assertEqual(code_commit.returncode, 0, code_commit.stderr + code_commit.stdout)
        second_base = run_cli(["git", "rev-parse", "HEAD"], cwd=code, env=code_env).stdout.strip()
        helper = code / "app" / "helper.py"
        helper.write_text("def helper(): return 1\\n", encoding="utf-8")
        code_add = run_cli(["git", "add", "-A"], cwd=code, env=code_env)
        self.assertEqual(code_add.returncode, 0, code_add.stderr)
        second_receipt = run_cli(
            [
                sys.executable, str(RECEIPT_SCRIPT),
                "--root", str(bp), "--repo", str(code),
                "--disposition", "no_doc_impact",
                "--reason", "Add a private helper with no public behavior change.",
                "--verify-cmd", shlex.quote(sys.executable) + " -c pass",
            ],
            cwd=code, env=code_env,
        )
        self.assertEqual(second_receipt.returncode, 0, second_receipt.stderr + second_receipt.stdout)
        payload = json.loads(receipt_path.read_text(encoding="utf-8"))
        self.assertEqual(len(payload["receipts"]), 2)
        self.assertEqual(payload["receipts"][0]["base_commit"], first_base)
        self.assertEqual(payload["receipts"][1]["base_commit"], second_base)
        self.assertEqual(payload["receipts"][1]["changed_paths"], ["app/helper.py"])

        check_second = run_cli(
            [
                sys.executable, str(bp / "scripts" / "check_blueprint_health.py"),
                "--root", str(bp), "--check-staged", str(code), "--json",
            ],
            cwd=code, env=code_env,
        )
        self.assertEqual(check_second.returncode, 0, check_second.stdout + check_second.stderr)

    def test_standalone_boot_ddl_and_migration_scans_use_git_index_and_diff_snapshot(self) -> None:
        bp = self.base / "standalone-blueprint-snapshot"
        code = self.base / "standalone-code-snapshot"
        bp.mkdir()
        code.mkdir()
        code_env = init_git_repo(code)
        schema = code / "db" / "schema.sql"
        schema.parent.mkdir()
        schema.write_text("CREATE TABLE legacy_data (id INTEGER PRIMARY KEY);\n", encoding="utf-8")
        migration = code / "migrations" / "001_legacy.sql"
        migration.parent.mkdir(parents=True)
        migration.write_text("-- migration placeholder; no DDL yet\n", encoding="utf-8")
        add = run_cli(["git", "add", "-A"], cwd=code, env=code_env)
        self.assertEqual(add.returncode, 0, add.stderr)
        baseline = run_cli(["git", "commit", "-m", "baseline: standalone code"], cwd=code, env=code_env)
        self.assertEqual(baseline.returncode, 0, baseline.stderr + baseline.stdout)
        base_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=code, env=code_env)
        self.assertEqual(base_sha.returncode, 0, base_sha.stderr)

        init = run_cli(
            [
                sys.executable, str(INIT_SCRIPT), "--root", str(bp),
                "--topology", "standalone", "--lang", "zh", "--name", "standalone-snapshot",
            ],
            cwd=bp, env=self.git_env,
        )
        self.assertEqual(init.returncode, 0, init.stderr + init.stdout)
        manifest_path = bp / "blueprint.manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["managed_repos"] = [{"id": "api", "path": "../standalone-code-snapshot", "gates": []}]
        manifest["enforce_contract_map"] = True
        self._write_json(manifest_path, manifest)
        contract_path = bp / manifest["paths"]["contract_map_file"]
        self._write_json(contract_path, {
            "schema_version": "1.0",
            "exclude_globs": ["db/*.py"],
            "contracts": [],
        })
        receipt_path = bp / manifest["paths"]["reconciliation_file"]
        checker = bp / "scripts" / "check_blueprint_health.py"

        schema.write_text("DROP TABLE legacy_data;\n", encoding="utf-8")
        add = run_cli(["git", "add", "db/schema.sql"], cwd=code, env=code_env)
        self.assertEqual(add.returncode, 0, add.stderr)
        schema.write_text("CREATE TABLE legacy_data (id INTEGER PRIMARY KEY);\n", encoding="utf-8")
        self._write_json(receipt_path, {
            "schema_version": "1.0",
            "receipts": [{
                "repository": "api",
                "base_commit": base_sha.stdout.strip(),
                "changed_paths": ["db/schema.sql"],
                "disposition": "no_doc_impact",
                "reason": "Staged schema change is intentionally under DDL safety review.",
                "verification": ["python3 -m unittest discover -s tests"],
            }],
        })
        staged_ddl = run_cli(
            [
                sys.executable, str(checker), "--root", str(bp),
                "--check-staged", str(code), "--json",
            ],
            cwd=code, env=code_env,
        )
        staged_payload = json.loads(staged_ddl.stdout)
        self.assertEqual(staged_ddl.returncode, 1, staged_ddl.stdout + staged_ddl.stderr)
        self.assertIn("[BOOT_PATH_DESTRUCTIVE_DDL]", "\n".join(staged_payload["errors"]))

        reset = run_cli(["git", "reset", "HEAD", "--", "db/schema.sql"], cwd=code, env=code_env)
        self.assertEqual(reset.returncode, 0, reset.stderr)
        schema.write_text("DROP TABLE debug_only_unstaged;\n", encoding="utf-8")
        helper = code / "db" / "helper.py"
        helper.write_text("def helper(): return True\n", encoding="utf-8")
        add = run_cli(["git", "add", "db/helper.py"], cwd=code, env=code_env)
        self.assertEqual(add.returncode, 0, add.stderr)
        self._write_json(receipt_path, {
            "schema_version": "1.0",
            "receipts": [{
                "repository": "api",
                "base_commit": base_sha.stdout.strip(),
                "changed_paths": ["db/helper.py"],
                "disposition": "no_doc_impact",
                "reason": "A small isolated helper was added; startup schema is unchanged in the index.",
                "verification": ["python3 -m unittest discover -s tests"],
            }],
        })
        staged_clean = run_cli(
            [
                sys.executable, str(checker), "--root", str(bp),
                "--check-staged", str(code), "--json",
            ],
            cwd=code, env=code_env,
        )
        clean_payload = json.loads(staged_clean.stdout)
        self.assertEqual(staged_clean.returncode, 0, staged_clean.stdout + staged_clean.stderr)
        self.assertNotIn("[BOOT_PATH_DESTRUCTIVE_DDL]", "\n".join(clean_payload["errors"]))

        commit = run_cli(["git", "commit", "-m", "refactor: add standalone helper"], cwd=code, env=code_env)
        self.assertEqual(commit.returncode, 0, commit.stderr + commit.stdout)
        head = run_cli(["git", "rev-parse", "HEAD"], cwd=code, env=code_env)
        self.assertEqual(head.returncode, 0, head.stderr)
        diff = run_cli(
            [
                sys.executable, str(checker), "--root", str(bp),
                "--check-diff", str(code), "--diff-range",
                f"{base_sha.stdout.strip()}..{head.stdout.strip()}", "--json",
            ],
            cwd=code, env=code_env,
        )
        diff_payload = json.loads(diff.stdout)
        self.assertEqual(diff.returncode, 0, diff.stdout + diff.stderr)
        self.assertTrue(diff_payload["ok"])

        # The migration safety scanner must also use the staged Git snapshot, not
        # the harmless worktree copy that is deliberately restored after staging.
        migration.write_text("DROP TABLE legacy_data;\n", encoding="utf-8")
        add = run_cli(["git", "add", "migrations/001_legacy.sql"], cwd=code, env=code_env)
        self.assertEqual(add.returncode, 0, add.stderr)
        migration.write_text("-- harmless unstaged worktree copy\n", encoding="utf-8")
        after_helper_head = run_cli(["git", "rev-parse", "HEAD"], cwd=code, env=code_env)
        self.assertEqual(after_helper_head.returncode, 0, after_helper_head.stderr)
        self._write_json(receipt_path, {
            "schema_version": "1.0",
            "receipts": [{
                "repository": "api",
                "base_commit": after_helper_head.stdout.strip(),
                "changed_paths": ["migrations/001_legacy.sql"],
                "disposition": "no_doc_impact",
                "reason": "The migration is staged for a destructive-data-safety review.",
                "verification": ["python3 -m unittest discover -s tests"],
            }],
        })
        staged_migration = run_cli(
            [
                sys.executable, str(checker), "--root", str(bp),
                "--check-staged", str(code), "--json",
            ],
            cwd=code, env=code_env,
        )
        migration_payload = json.loads(staged_migration.stdout)
        self.assertEqual(staged_migration.returncode, 1, staged_migration.stdout + staged_migration.stderr)
        self.assertIn("[MIGRATION_DATA_PRESERVATION_MISSING]", "\n".join(migration_payload["errors"]))

    def test_docware_ci_workflow_modification_and_deletion_require_scoped_migration_approval(self) -> None:
        workflow = self.repo / ".github" / "workflows" / "docware-blueprint-gate.yml"
        workflow.parent.mkdir(parents=True, exist_ok=True)
        workflow.write_text("name: Docware Blueprint Gate\non: [push]\n", encoding="utf-8")
        self.manifest.setdefault("guardrails", {})["one_way_door_patterns"] = ["auth/"]
        self.manifest["guardrails"]["enforce_one_way_door_approval"] = False
        self._write_json(self.manifest_path, self.manifest)
        self._commit_baseline()

        workflow.write_text("name: Modified Docware Blueprint Gate\non: [push]\n", encoding="utf-8")
        self._stage()
        modified = self._run_checker("--check-staged")
        self._assert_error(modified, "[ONE_WAY_DOOR_BLOCKED]")

        reset = run_cli(["git", "reset", "HEAD", "--", ".github/workflows/docware-blueprint-gate.yml"], cwd=self.repo, env=self.git_env)
        self.assertEqual(reset.returncode, 0, reset.stderr)
        restore = run_cli(["git", "checkout", "--", ".github/workflows/docware-blueprint-gate.yml"], cwd=self.repo, env=self.git_env)
        self.assertEqual(restore.returncode, 0, restore.stderr)
        remove = run_cli(["git", "rm", ".github/workflows/docware-blueprint-gate.yml"], cwd=self.repo, env=self.git_env)
        self.assertEqual(remove.returncode, 0, remove.stderr)
        deleted = self._run_checker("--check-staged")
        self._assert_error(deleted, "[ONE_WAY_DOOR_BLOCKED]")

    def test_standalone_multi_commit_ci_requires_append_only_receipt_ledger(self) -> None:
        bp = self.base / "standalone-blueprint-ledger"
        code = self.base / "standalone-code-ledger"
        bp.mkdir()
        code.mkdir()
        code_env = init_git_repo(code)
        (code / "app").mkdir()
        a = code / "app" / "a.py"
        b = code / "app" / "b.py"
        a.write_text("def a(): return 0\n", encoding="utf-8")
        b.write_text("def b(): return 0\n", encoding="utf-8")
        add = run_cli(["git", "add", "-A"], cwd=code, env=code_env)
        self.assertEqual(add.returncode, 0, add.stderr)
        baseline = run_cli(["git", "commit", "-m", "baseline: standalone ledger"], cwd=code, env=code_env)
        self.assertEqual(baseline.returncode, 0, baseline.stderr + baseline.stdout)
        base_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=code, env=code_env)
        self.assertEqual(base_sha.returncode, 0, base_sha.stderr)

        init = run_cli(
            [
                sys.executable, str(INIT_SCRIPT), "--root", str(bp),
                "--topology", "standalone", "--lang", "zh", "--name", "standalone-ledger",
            ],
            cwd=bp, env=self.git_env,
        )
        self.assertEqual(init.returncode, 0, init.stderr + init.stdout)
        manifest_path = bp / "blueprint.manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["managed_repos"] = [{"id": "api", "path": "../standalone-code-ledger", "gates": []}]
        manifest["enforce_contract_map"] = True
        self._write_json(manifest_path, manifest)
        contract_path = bp / manifest["paths"]["contract_map_file"]
        self._write_json(contract_path, {
            "schema_version": "1.0",
            "exclude_globs": ["app/*.py"],
            "contracts": [],
        })
        receipt_path = bp / manifest["paths"]["reconciliation_file"]
        checker = bp / "scripts" / "check_blueprint_health.py"

        a.write_text("def a(): return 1\n", encoding="utf-8")
        first_receipt = {
            "repository": "api",
            "base_commit": base_sha.stdout.strip(),
            "changed_paths": ["app/a.py"],
            "disposition": "no_doc_impact",
            "reason": "First independent implementation-only commit.",
            "verification": ["python3 -m unittest discover -s tests"],
        }
        ledger = {"schema_version": "1.0", "receipts": [first_receipt]}
        self._write_json(receipt_path, ledger)
        add = run_cli(["git", "add", "app/a.py"], cwd=code, env=code_env)
        self.assertEqual(add.returncode, 0, add.stderr)
        first_check = run_cli(
            [sys.executable, str(checker), "--root", str(bp), "--check-staged", str(code), "--json"],
            cwd=code, env=code_env,
        )
        self.assertEqual(first_check.returncode, 0, first_check.stdout + first_check.stderr)
        first_commit = run_cli(["git", "commit", "-m", "refactor: standalone change A"], cwd=code, env=code_env)
        self.assertEqual(first_commit.returncode, 0, first_commit.stderr + first_commit.stdout)
        first_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=code, env=code_env)
        self.assertEqual(first_sha.returncode, 0, first_sha.stderr)

        b.write_text("def b(): return 2\n", encoding="utf-8")
        second_receipt = {
            "repository": "api",
            "base_commit": first_sha.stdout.strip(),
            "changed_paths": ["app/b.py"],
            "disposition": "no_doc_impact",
            "reason": "Second independent implementation-only commit.",
            "verification": ["python3 -m unittest discover -s tests"],
        }
        ledger["receipts"].append(second_receipt)
        self._write_json(receipt_path, ledger)
        add = run_cli(["git", "add", "app/b.py"], cwd=code, env=code_env)
        self.assertEqual(add.returncode, 0, add.stderr)
        second_check = run_cli(
            [sys.executable, str(checker), "--root", str(bp), "--check-staged", str(code), "--json"],
            cwd=code, env=code_env,
        )
        self.assertEqual(second_check.returncode, 0, second_check.stdout + second_check.stderr)
        second_commit = run_cli(["git", "commit", "-m", "refactor: standalone change B"], cwd=code, env=code_env)
        self.assertEqual(second_commit.returncode, 0, second_commit.stderr + second_commit.stdout)
        head = run_cli(["git", "rev-parse", "HEAD"], cwd=code, env=code_env)
        self.assertEqual(head.returncode, 0, head.stderr)

        # Replacing (rather than appending to) the ledger loses the first commit's receipt.
        self._write_json(receipt_path, {"schema_version": "1.0", "receipts": [second_receipt]})
        broken_ledger = run_cli(
            [
                sys.executable, str(checker), "--root", str(bp),
                "--check-diff", str(code), "--diff-range",
                f"{base_sha.stdout.strip()}..{head.stdout.strip()}", "--json",
            ],
            cwd=code, env=code_env,
        )
        self.assertEqual(broken_ledger.returncode, 1, broken_ledger.stdout + broken_ledger.stderr)
        self.assertIn("[CODE_DOC_SYNC_REQUIRED]", broken_ledger.stdout)

        self._write_json(receipt_path, ledger)
        full_ledger = run_cli(
            [
                sys.executable, str(checker), "--root", str(bp),
                "--check-diff", str(code), "--diff-range",
                f"{base_sha.stdout.strip()}..{head.stdout.strip()}", "--json",
            ],
            cwd=code, env=code_env,
        )
        payload = json.loads(full_ledger.stdout)
        self.assertEqual(full_ledger.returncode, 0, full_ledger.stdout + full_ledger.stderr)
        self.assertTrue(payload["ok"])

    def test_multi_commit_ci_reconciles_each_commit_against_its_own_receipt(self) -> None:
        self._commit_baseline()
        base = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(base.returncode, 0, base.stderr)

        self.app_file.write_text(
            "RESTOCKING_FEE_BPS = 0\n\ndef helper_one():\n    return True\n",
            encoding="utf-8",
        )
        self._set_receipt(
            ["app/config.py"], "no_doc_impact",
            reason="First isolated implementation-only commit.",
        )
        self._stage()
        first = self._run_checker("--check-staged")
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        c1 = run_cli(
            ["git", "commit", "-m", "refactor: first isolated change"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(c1.returncode, 0, c1.stderr + c1.stdout)

        self.app_file.write_text(
            "RESTOCKING_FEE_BPS = 0\n\ndef helper_one():\n    return True\n\ndef helper_two():\n    return False\n",
            encoding="utf-8",
        )
        self._set_receipt(
            ["app/config.py"], "no_doc_impact",
            reason="Second isolated implementation-only commit.",
        )
        self._stage()
        second = self._run_checker("--check-staged")
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        c2 = run_cli(
            ["git", "commit", "-m", "refactor: second isolated change"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(c2.returncode, 0, c2.stderr + c2.stdout)
        head = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(head.returncode, 0, head.stderr)

        ci = run_cli(
            [
                sys.executable, str(self.checker), "--root", str(self.bp),
                "--check-diff", str(self.repo), "--diff-range",
                f"{base.stdout.strip()}..{head.stdout.strip()}", "--json",
            ],
            cwd=self.repo, env=self.git_env,
        )
        payload = json.loads(ci.stdout)
        self.assertEqual(ci.returncode, 0, ci.stdout + ci.stderr)
        self.assertTrue(payload["ok"])

    def test_single_commit_diverged_pr_range_checks_only_the_commit_parent_delta(self) -> None:
        self._commit_baseline()
        base = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(base.returncode, 0, base.stderr)

        branch = run_cli(
            ["git", "checkout", "-b", "feature/single-commit-pr"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(branch.returncode, 0, branch.stderr)
        self.app_file.write_text(
            "RESTOCKING_FEE_BPS = 0\n\ndef pr_change():\n    return True\n",
            encoding="utf-8",
        )
        self._set_receipt(
            ["app/config.py"], "no_doc_impact",
            reason="Single-commit PR implementation-only change.",
        )
        self._stage()
        staged = self._run_checker("--check-staged")
        self.assertEqual(staged.returncode, 0, staged.stdout + staged.stderr)
        commit = run_cli(
            ["git", "commit", "-m", "refactor: single commit PR"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(commit.returncode, 0, commit.stderr + commit.stdout)
        pr_head = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(pr_head.returncode, 0, pr_head.stderr)

        back = run_cli(["git", "checkout", "main"], cwd=self.repo, env=self.git_env)
        self.assertEqual(back.returncode, 0, back.stderr)
        side_file = self.repo / "release-notes.txt"
        side_file.write_text("main advanced independently\n", encoding="utf-8")
        self._set_receipt(
            ["release-notes.txt"], "no_doc_impact",
            reason="Unrelated target-branch advancement outside the PR.",
        )
        self._stage()
        side_staged = self._run_checker("--check-staged")
        self.assertEqual(side_staged.returncode, 0, side_staged.stdout + side_staged.stderr)
        side_commit = run_cli(
            ["git", "commit", "-m", "docs: advance target branch independently"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(side_commit.returncode, 0, side_commit.stderr + side_commit.stdout)
        target_head = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(target_head.returncode, 0, target_head.stderr)

        ci = run_cli(
            [
                sys.executable, str(self.checker), "--root", str(self.bp),
                "--check-diff", str(self.repo), "--diff-range",
                f"{target_head.stdout.strip()}..{pr_head.stdout.strip()}", "--json",
            ],
            cwd=self.repo, env=self.git_env,
        )
        payload = json.loads(ci.stdout)
        self.assertEqual(ci.returncode, 0, ci.stdout + ci.stderr)
        self.assertTrue(payload["ok"], ci.stdout)

    def test_merge_commit_with_clean_automatic_tree_does_not_require_a_duplicate_receipt(self) -> None:
        self._commit_baseline()
        base = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(base.returncode, 0, base.stderr)

        branch = run_cli(["git", "checkout", "-b", "feature/reconciled"], cwd=self.repo, env=self.git_env)
        self.assertEqual(branch.returncode, 0, branch.stderr)
        self.app_file.write_text(
            "RESTOCKING_FEE_BPS = 0\n\ndef branch_helper():\n    return 'feature'\n",
            encoding="utf-8",
        )
        self._set_receipt(
            ["app/config.py"], "no_doc_impact",
            reason="Feature branch change is independently reconciled.",
        )
        self._stage()
        staged = self._run_checker("--check-staged")
        self.assertEqual(staged.returncode, 0, staged.stdout + staged.stderr)
        feature_commit = run_cli(
            ["git", "commit", "-m", "refactor: reconciled feature branch"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(feature_commit.returncode, 0, feature_commit.stderr + feature_commit.stdout)

        back = run_cli(["git", "checkout", "main"], cwd=self.repo, env=self.git_env)
        self.assertEqual(back.returncode, 0, back.stderr)
        merge = run_cli(
            ["git", "merge", "--no-ff", "feature/reconciled", "-m", "merge: reconciled feature"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(merge.returncode, 0, merge.stderr + merge.stdout)
        head = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(head.returncode, 0, head.stderr)

        ci = run_cli(
            [
                sys.executable, str(self.checker), "--root", str(self.bp),
                "--check-diff", str(self.repo), "--diff-range",
                f"{base.stdout.strip()}..{head.stdout.strip()}", "--json",
            ],
            cwd=self.repo, env=self.git_env,
        )
        payload = json.loads(ci.stdout)
        self.assertEqual(ci.returncode, 0, ci.stdout + ci.stderr)
        self.assertTrue(payload["ok"])

    def test_existing_repository_blueprint_bootstrap_is_a_static_baseline_not_an_unmapped_delta(self) -> None:
        repo = self.base / "legacy-existing-repo"
        repo.mkdir()
        env = init_git_repo(repo)
        (repo / "app").mkdir()
        (repo / "app" / "main.py").write_text("VALUE = 1\n", encoding="utf-8")
        add = run_cli(["git", "add", "-A"], cwd=repo, env=env)
        self.assertEqual(add.returncode, 0, add.stderr)
        commit = run_cli(["git", "commit", "-m", "legacy: existing application baseline"], cwd=repo, env=env)
        self.assertEqual(commit.returncode, 0, commit.stderr + commit.stdout)

        blueprint = repo / "blueprint"
        init = run_cli(
            [
                sys.executable, str(INIT_SCRIPT), "--root", str(blueprint),
                "--topology", "embedded", "--lang", "zh", "--name", "legacy-takeover",
                "--write-thin-pointers", "--install-gates",
            ],
            cwd=repo, env=env,
        )
        self.assertEqual(init.returncode, 0, init.stderr + init.stdout)
        manifest = json.loads((blueprint / "blueprint.manifest.json").read_text(encoding="utf-8"))
        excludes = json.loads(
            (blueprint / manifest["paths"]["contract_map_file"]).read_text(encoding="utf-8")
        )["exclude_globs"]
        self.assertIn(".agents/**", excludes)
        self.assertIn(".github/workflows/docware-blueprint-gate.yml", excludes)

        add = run_cli(["git", "add", "-A"], cwd=repo, env=env)
        self.assertEqual(add.returncode, 0, add.stderr)
        staged = run_cli(
            [
                sys.executable, str(blueprint / "scripts" / "check_blueprint_health.py"),
                "--root", str(blueprint), "--check-staged", str(repo), "--json",
            ],
            cwd=repo, env=env,
        )
        payload = json.loads(staged.stdout)
        self.assertEqual(staged.returncode, 0, staged.stdout + staged.stderr)
        self.assertTrue(payload["ok"])

    def test_staged_and_diff_health_checks_ignore_unstaged_worktree_source_drift(self) -> None:
        self._commit_baseline()
        base = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(base.returncode, 0, base.stderr)
        self.app_file.write_text(
            "RESTOCKING_FEE_BPS = 0\n\ndef staged_helper():\n    return 'index'\n",
            encoding="utf-8",
        )
        self._set_receipt(
            ["app/config.py"], "no_doc_impact",
            reason="The staged helper keeps the confirmed public contract unchanged.",
        )
        self._stage()

        # The index remains valid; only the mutable working tree is deliberately corrupted.
        self.app_file.write_text("RESTOCKING_FEE_BPS = 9999\n", encoding="utf-8")
        staged = self._run_checker("--check-staged")
        self.assertEqual(staged.returncode, 0, staged.stdout + staged.stderr)

        commit = run_cli(
            ["git", "commit", "-m", "refactor: commit staged snapshot"],
            cwd=self.repo, env=self.git_env,
        )
        self.assertEqual(commit.returncode, 0, commit.stderr + commit.stdout)
        head = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env)
        self.assertEqual(head.returncode, 0, head.stderr)
        diff = run_cli(
            [
                sys.executable, str(self.checker), "--root", str(self.bp),
                "--check-diff", str(self.repo), "--diff-range",
                f"{base.stdout.strip()}..{head.stdout.strip()}", "--json",
            ],
            cwd=self.repo, env=self.git_env,
        )
        payload = json.loads(diff.stdout)
        self.assertEqual(diff.returncode, 0, diff.stdout + diff.stderr)
        self.assertTrue(payload["ok"])

    def test_init_blueprint_run_gates_flag_reaches_installed_hook_and_ci(self) -> None:
        repo = self.base / "init-run-gates"
        repo.mkdir()
        env = init_git_repo(repo)
        blueprint = repo / "blueprint"
        invalid = run_cli(
            [
                sys.executable, str(INIT_SCRIPT), "--root", str(blueprint),
                "--topology", "embedded", "--run-gates",
            ],
            cwd=repo, env=env,
        )
        self.assertEqual(invalid.returncode, 2, invalid.stdout + invalid.stderr)
        self.assertIn("--run-gates requires --install-gates", invalid.stderr)

        result = run_cli(
            [
                sys.executable, str(INIT_SCRIPT), "--root", str(blueprint),
                "--topology", "embedded", "--install-gates", "--run-gates",
            ],
            cwd=repo, env=env,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        hook = repo / ".git" / "hooks" / "pre-commit"
        workflow = repo / ".github" / "workflows" / "docware-blueprint-gate.yml"
        self.assertIn("--run-gates", hook.read_text(encoding="utf-8"))
        self.assertIn("--run-gates", workflow.read_text(encoding="utf-8"))

    def test_pending_one_way_door_card_allows_stationary_tracked_scan_when_historically_covered_but_blocks_deltas_and_uncovered_files(
        self,
    ) -> None:
        auth_file = self.repo / "auth" / "rbac.py"
        auth_file.parent.mkdir(parents=True, exist_ok=True)
        auth_file.write_text("SMALL_REFUND_LIMIT_CENTS = 10000\n", encoding="utf-8")
        self.contract_map["contracts"][0]["code_globs"].append("auth/rbac.py")
        self._write_json(self.contract_path, self.contract_map)

        # Case 1: Stationary file covered by one_way_door_baseline_scopes while a new MIG-04 card is pending
        self.manifest.setdefault("guardrails", {})["enforce_one_way_door_approval"] = True
        self.manifest["guardrails"]["one_way_door_baseline_scopes"] = ["auth/"]
        self._write_json(self.manifest_path, self.manifest)
        base_migrations = self.migrations_path.read_text(encoding="utf-8")
        self.migrations_path.write_text(
            base_migrations
            + "| **MIG-04** | 上调小额退款上限至 200 元 | 调整鉴权阈值 | 待单向门审批(scope: auth/rbac.py) |\n",
            encoding="utf-8",
        )
        self._commit_baseline()

        stationary_baseline = self._run_checker("--check-all-tracked")
        self.assertEqual(
            stationary_baseline.returncode,
            0,
            stationary_baseline.stdout + stationary_baseline.stderr,
        )

        # Case 2: Stationary file covered ONLY by a prior sealed MIG-01 card (without baseline_scopes) while MIG-04 is pending
        self.manifest["guardrails"]["one_way_door_baseline_scopes"] = []
        self._write_json(self.manifest_path, self.manifest)
        self.migrations_path.write_text(
            base_migrations
            + "| **MIG-01** | 初始小额退款权限 | 100 元上限 | **已封存** 单向门已批准(@owner, 2026-12-12, scope: auth/rbac.py) |\n"
            + "| **MIG-04** | 上调小额退款上限至 200 元 | 调整鉴权阈值 | awaiting_one_way_door_approval(scope: auth/rbac.py) |\n",
            encoding="utf-8",
        )
        self._set_receipt(
            [
                "blueprint/blueprint.manifest.json",
                "blueprint/04-实时构建状态快照/02-在途结构演进与退役清单.md",
            ],
            "docs_only",
            reason="Switch stationary coverage from baseline scope to sealed MIG-01 card while MIG-04 stays pending.",
        )
        self._stage()
        sealed_commit = run_cli(
            ["git", "commit", "-m", "docs: park MIG-04 pending after sealed MIG-01"],
            cwd=self.repo,
            env=self.git_env,
        )
        self.assertEqual(sealed_commit.returncode, 0, sealed_commit.stderr + sealed_commit.stdout)

        stationary_sealed = self._run_checker("--check-all-tracked")
        self.assertEqual(
            stationary_sealed.returncode,
            0,
            stationary_sealed.stdout + stationary_sealed.stderr,
        )

        # Case 3: Any actual modification to auth/rbac.py while MIG-04 is pending MUST still block in --check-staged and --check-diff
        pre_edit_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env).stdout.strip()
        auth_file.write_text("SMALL_REFUND_LIMIT_CENTS = 20000\n", encoding="utf-8")
        self._set_receipt(
            ["auth/rbac.py"],
            "no_doc_impact",
            reason="Attempt unauthorized edit while MIG-04 is pending.",
        )
        self._stage()
        staged_blocked = self._run_checker("--check-staged")
        self._assert_error(staged_blocked, "[ONE_WAY_DOOR_BLOCKED]")
        self.assertIn("MIG-04", staged_blocked.stdout)

        bypass_commit = run_cli(
            ["git", "commit", "--no-verify", "-m", "feat: bypass pre-commit while MIG-04 pending"],
            cwd=self.repo,
            env=self.git_env,
        )
        self.assertEqual(bypass_commit.returncode, 0, bypass_commit.stderr)
        post_edit_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env).stdout.strip()
        diff_blocked = run_cli(
            [
                sys.executable, str(self.checker), "--root", str(self.bp),
                "--check-diff", str(self.repo), "--diff-range", f"{pre_edit_sha}..{post_edit_sha}",
                "--json",
            ],
            cwd=self.repo,
            env=self.git_env,
        )
        self._assert_error(diff_blocked, "[ONE_WAY_DOOR_BLOCKED]")
        self.assertIn("MIG-04", diff_blocked.stdout)

        # Case 4: A brand-new uncovered high-risk file sneaked in via --no-verify with a pending card MUST still fail --check-all-tracked
        sneaky_file = self.repo / "security" / "tokens.py"
        sneaky_file.parent.mkdir(parents=True, exist_ok=True)
        sneaky_file.write_text("TOKEN_TTL = 3600\n", encoding="utf-8")
        self.migrations_path.write_text(
            self.migrations_path.read_text(encoding="utf-8")
            + "| **MIG-05** | 新增令牌模块 | 待审批 | awaiting_one_way_door_approval(scope: security/tokens.py) |\n",
            encoding="utf-8",
        )
        self._stage()
        run_cli(["git", "commit", "--no-verify", "-m", "feat: sneaky uncovered pending file"], cwd=self.repo, env=self.git_env)
        uncovered_tracked = self._run_checker("--check-all-tracked")
        self._assert_error(uncovered_tracked, "[ONE_WAY_DOOR_BLOCKED]")
        self.assertIn("MIG-05", uncovered_tracked.stdout)

    def test_zero_commit_behind_diverged_pr_range_passes_and_flag_like_range_fails_closed(self) -> None:
        self._commit_baseline()
        base_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env).stdout.strip()

        side_file = self.repo / "release-notes.txt"
        side_file.write_text("main advanced ahead of zero-commit branch\n", encoding="utf-8")
        self._set_receipt(
            ["release-notes.txt"],
            "no_doc_impact",
            reason="Independent mainline commit.",
        )
        self._stage()
        c_main = run_cli(["git", "commit", "-m", "docs: advance main"], cwd=self.repo, env=self.git_env)
        self.assertEqual(c_main.returncode, 0, c_main.stderr)
        main_sha = run_cli(["git", "rev-parse", "HEAD"], cwd=self.repo, env=self.git_env).stdout.strip()

        zero_commit_pr = run_cli(
            [
                sys.executable, str(self.checker), "--root", str(self.bp),
                "--check-diff", str(self.repo), "--diff-range", f"{main_sha}..{base_sha}",
                "--json",
            ],
            cwd=self.repo,
            env=self.git_env,
        )
        payload = json.loads(zero_commit_pr.stdout)
        self.assertEqual(zero_commit_pr.returncode, 0, zero_commit_pr.stdout + zero_commit_pr.stderr)
        self.assertTrue(payload["ok"])

        flag_injection = run_cli(
            [
                sys.executable, str(self.checker), "--root", str(self.bp),
                "--check-diff", str(self.repo), "--diff-range=--all",
                "--json",
            ],
            cwd=self.repo,
            env=self.git_env,
        )
        self._assert_error(flag_injection, "[GIT_CHECK_ERROR]", exit_code=2)

    def test_layer_99_archive_no_read_isolation_contract_across_templates_scaffolds_and_skills(self) -> None:
        en_tpl = (REPO_ROOT / "templates" / "project-AGENTS.md").read_text(encoding="utf-8")
        zh_tpl = (REPO_ROOT / "templates" / "project-AGENTS.zh-CN.md").read_text(encoding="utf-8")
        self.assertIn("never list, open, read, or grep inside Layer 99 archive files", en_tpl)
        self.assertIn("严禁枚举、打开、读取或检索 `99-*` 归档目录下的任何文件", zh_tpl)

        fold_md = (SKILLS_DIR / "docware-fold" / "SKILL.md").read_text(encoding="utf-8")
        plan_md = (SKILLS_DIR / "docware-plan" / "SKILL.md").read_text(encoding="utf-8")
        exec_md = (SKILLS_DIR / "docware-exec" / "SKILL.md").read_text(encoding="utf-8")
        audit_md = (SKILLS_DIR / "docware-audit" / "SKILL.md").read_text(encoding="utf-8")

        self.assertNotIn("Layers 1, 2, and 99 Are Read-Only", plan_md)
        self.assertIn("Layer 99 Is Off-Limits in `docware-plan`", plan_md)
        self.assertIn("Never list, open, or read files inside Layer 99", fold_md)
        self.assertIn("never list, open, or read files under Layer 99", exec_md)
        self.assertIn("never opening or reading Layer 99 archive files", audit_md)

        spec = importlib.util.spec_from_file_location("docware_init_v150", INIT_SCRIPT)
        assert spec is not None and spec.loader is not None
        init_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(init_mod)
        zh_ptr = init_mod.build_thin_pointer("blueprint", "zh")
        en_ptr = init_mod.build_thin_pointer("blueprint", "en")
        self.assertIn("严禁遍历、打开或读取 `99-*`", zh_ptr)
        self.assertIn("never list, open, or read `99-*`", en_ptr)
        self.assertLessEqual(len(zh_ptr.splitlines()), 30)
        self.assertLessEqual(len(en_ptr.splitlines()), 30)

    def test_three_surface_human_first_readme_and_bilingual_tutorial_troubleshooting_contracts(
        self,
    ) -> None:
        fold_md = (SKILLS_DIR / "docware-fold" / "SKILL.md").read_text(encoding="utf-8")
        audit_md = (SKILLS_DIR / "docware-audit" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Three-Surface Human-First README Alignment", fold_md)
        self.assertIn("never create a parallel `docs/DEVELOPER_GUIDE.md`", fold_md)
        self.assertIn("reflecting currently active runtime reality only", fold_md)
        self.assertIn("delivery form factor", audit_md)
        self.assertIn("minimum compatible runtime/engine versions", audit_md)
        self.assertIn("verified host environment versions", audit_md)

        readme_en = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        readme_zh = (REPO_ROOT / "README.zh-CN.md").read_text(encoding="utf-8")
        for doc_text in (readme_en, readme_zh):
            self.assertIn("python3 examples/invoice-hub/run_demo.py", doc_text)
            self.assertIn("./examples/invoice-hub/README.md", doc_text)
            for error_code in (
                "[CODE_DOC_SYNC_REQUIRED]",
                "[DOC_CODE_SYNC_REQUIRED]",
                "[UNMAPPED_NEW_CODE_FILE]",
                "[CONTRACT_ASSERTION_DRIFT]",
                "[ONE_WAY_DOOR_BLOCKED]",
                "[BOOT_PATH_DESTRUCTIVE_DDL]",
                "[MIGRATION_DATA_PRESERVATION_MISSING]",
            ):
                self.assertIn(error_code, doc_text)
        self.assertIn("Three-Surface Documentation Positioning in Governed Repositories", readme_en)
        self.assertIn("目标项目的“三面同源、人机分流”文档定位", readme_zh)

    def test_markdown_tutorials_mentioning_auth_migrations_or_sql_pass_while_protected_md_paths_and_symlinks_block(
        self,
    ) -> None:
        self._commit_baseline()
        # 1. Root README.md documenting migrations/, auth/rbac.py, and DROP TABLE tutorials MUST pass
        (self.repo / "README.md").write_text(
            "# Service Manual\n\n"
            "Run `python3 migrations/001_retire.py` (never put `DROP TABLE` in `db/schema.sql`).\n"
            "Permissions live in `auth/rbac.py`.\n",
            encoding="utf-8",
        )
        self._set_receipt(
            ["README.md"],
            "docs_only",
            reason="Expand root README.md with CLI migration and RBAC usage tutorials.",
        )
        self._stage()
        readme_ok = self._run_checker("--check-staged")
        self.assertEqual(readme_ok.returncode, 0, readme_ok.stdout + readme_ok.stderr)
        c_readme = run_cli(["git", "commit", "-m", "docs: human-first readme"], cwd=self.repo, env=self.git_env)
        self.assertEqual(c_readme.returncode, 0, c_readme.stderr + c_readme.stdout)
        tracked_ok = self._run_checker("--check-all-tracked")
        self.assertEqual(tracked_ok.returncode, 0, tracked_ok.stdout + tracked_ok.stderr)

        # 2. A Markdown file placed INSIDE a protected path (auth/policy.md) MUST still trigger [ONE_WAY_DOOR_BLOCKED]
        auth_md = self.repo / "auth" / "policy.md"
        auth_md.parent.mkdir(parents=True, exist_ok=True)
        auth_md.write_text("# Internal Auth Policy\n", encoding="utf-8")
        self._set_receipt(["auth/policy.md"], "docs_only", reason="Add file inside protected auth/ dir.")
        self._stage()
        protected_md_blocked = self._run_checker("--check-staged")
        self._assert_error(protected_md_blocked, "[ONE_WAY_DOOR_BLOCKED]")
        run_cli(["git", "reset", "--hard", "HEAD"], cwd=self.repo, env=self.git_env)

        # 3. A symlink ending in .md pointing to ../auth/keys.py MUST still trigger [ONE_WAY_DOOR_BLOCKED]
        os.symlink("../auth/keys.py", self.repo / "SNEAKY.md")
        self._set_receipt(["SNEAKY.md"], "docs_only", reason="Attempt .md symlink to auth.")
        self._stage()
        symlink_md_blocked = self._run_checker("--check-staged")
        self._assert_error(symlink_md_blocked, "[ONE_WAY_DOOR_BLOCKED]")


class TestCrossAgentMemoryTakeoverAndStagedSpecs(unittest.TestCase):
    """Verify universal cross-agent memory takeover, 8 KB rotation, host pointer sync, and staged specs."""

    def test_manage_memory_rotation_host_pointer_sync_and_staged_spec_lifecycle(self) -> None:
        manage_script = SKILLS_DIR / "docware-fold" / "scripts" / "manage_memory.py"
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            fake_home = ws / "home"
            (fake_home / ".claude").mkdir(parents=True)
            repo = ws / "acme-platform"
            repo.mkdir()

            init_res = run_cli(
                [
                    sys.executable,
                    str(manage_script),
                    "init",
                    "--project",
                    str(repo),
                    "--name",
                    "AcmePlatform",
                    "--lang",
                    "zh",
                    "--sync-host",
                    "--home",
                    str(fake_home),
                    "--json",
                ]
            )
            self.assertEqual(init_res.returncode, 0, init_res.stderr + init_res.stdout)
            init_payload = json.loads(init_res.stdout)
            self.assertTrue((repo / "MEMORY.md").is_file())
            self.assertTrue((repo / "docs" / "specs" / "INDEX.md").is_file())
            self.assertEqual(len(init_payload["synced_host_memories"]), 1)
            claude_mem = Path(init_payload["synced_host_memories"][0])
            self.assertTrue(claude_mem.is_file())
            self.assertIn("BEGIN DOCWARE HOST MEMORY POINTER", claude_mem.read_text(encoding="utf-8"))
            self.assertIn(str((repo / "MEMORY.md").resolve()), claude_mem.read_text(encoding="utf-8"))

            # Append 25 handoff entries to trigger >20 rotation into docs/memory/CHANGELOG-YYYY-MM.md
            for i in range(1, 26):
                rem = run_cli(
                    [
                        sys.executable,
                        str(manage_script),
                        "remember",
                        "--project",
                        str(repo),
                        "--section",
                        "change",
                        "--agent",
                        "claude" if i % 2 else "gemini",
                        "--text",
                        f"第 {i} 轮跨 Agent 记忆写穿同步测试记录：验证超过二十条自动冷归档轮转机制",
                        "--json",
                    ]
                )
                self.assertEqual(rem.returncode, 0, rem.stderr + rem.stdout)

            mem_bytes = len((repo / "MEMORY.md").read_bytes())
            self.assertLessEqual(mem_bytes, 8192)
            changelogs = list((repo / "docs" / "memory").glob("CHANGELOG-*.md"))
            self.assertEqual(len(changelogs), 1)
            self.assertIn("第 1 轮跨 Agent", changelogs[0].read_text(encoding="utf-8"))
            self.assertIn("第 25 轮跨 Agent", (repo / "MEMORY.md").read_text(encoding="utf-8"))

            # Staged spec lifecycle: create -> in_progress -> verified -> folded
            sp_create = run_cli(
                [
                    sys.executable,
                    str(manage_script),
                    "spec",
                    "create",
                    "--project",
                    str(repo),
                    "--title",
                    "分布式幂等队列设计",
                    "--slug",
                    "idempotent-queue",
                    "--date",
                    "20261216",
                    "--status",
                    "in_progress",
                    "--json",
                ]
            )
            self.assertEqual(sp_create.returncode, 0, sp_create.stderr + sp_create.stdout)
            spec_id = json.loads(sp_create.stdout)["spec_id"]
            self.assertEqual(spec_id, "SPEC-20261216-idempotent-queue")
            self.assertIn(spec_id, (repo / "MEMORY.md").read_text(encoding="utf-8"))

            boot_res = run_cli(
                [sys.executable, str(manage_script), "boot", "--project", str(repo), "--json"]
            )
            self.assertEqual(boot_res.returncode, 0, boot_res.stderr)
            boot_payload = json.loads(boot_res.stdout)
            self.assertEqual(len(boot_payload["active_specs"]), 1)

            sp_fold = run_cli(
                [
                    sys.executable,
                    str(manage_script),
                    "spec",
                    "set-status",
                    "--project",
                    str(repo),
                    "--file",
                    spec_id,
                    "--status",
                    "folded",
                    "--json",
                ]
            )
            self.assertEqual(sp_fold.returncode, 0, sp_fold.stderr)
            self.assertNotIn(spec_id, (repo / "MEMORY.md").read_text(encoding="utf-8"))

            chk_ok = run_cli(
                [sys.executable, str(manage_script), "check", "--project", str(repo), "--json"]
            )
            self.assertEqual(chk_ok.returncode, 0, chk_ok.stdout)

    def test_installer_and_contract_gates_preserve_user_memory_and_exempt_staged_specs_while_blocking_rogue_prd(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            fake_home = ws / "home"
            (fake_home / ".claude").mkdir(parents=True)
            repo = ws / "service-app"
            repo.mkdir()
            git_env = init_git_repo(repo)

            inst = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--home",
                    str(fake_home),
                    "--project",
                    str(repo),
                    "--agent",
                    "claude,gemini,cursor,kiro,workbuddy",
                    "--lang",
                    "zh",
                    "--sync-host-memory",
                ]
            )
            self.assertEqual(inst.returncode, 0, inst.stderr + inst.stdout)
            self.assertTrue((repo / "MEMORY.md").is_file())
            self.assertIn("manage_memory.py remember", (repo / "CLAUDE.md").read_text(encoding="utf-8"))
            self.assertIn("memory_save", (repo / "GEMINI.md").read_text(encoding="utf-8"))
            self.assertTrue((repo / ".kiro" / "steering" / "docware.md").is_file())
            self.assertTrue((repo / ".workbuddy-ai" / "rules" / "docware.md").is_file())

            bp = repo / "blueprint"
            init_bp = run_cli(
                [
                    sys.executable,
                    str(INIT_SCRIPT),
                    "--root",
                    str(bp),
                    "--topology",
                    "embedded",
                    "--lang",
                    "zh",
                    "--name",
                    "ServiceApp",
                    "--write-thin-pointers",
                    "--install-gates",
                ],
                cwd=repo,
                env=git_env,
            )
            self.assertEqual(init_bp.returncode, 0, init_bp.stderr + init_bp.stdout)
            bundled_mem = bp / "scripts" / "manage_memory.py"
            self.assertTrue(bundled_mem.is_file())

            run_cli(["git", "add", "-A"], cwd=repo, env=git_env)
            base_commit = run_cli(["git", "commit", "-m", "chore: baseline"], cwd=repo, env=git_env)
            self.assertEqual(base_commit.returncode, 0, base_commit.stderr + base_commit.stdout)

            # Commit MEMORY.md + docs/specs/SPEC-*.md directly under enforce_contract_map=True with ZERO receipt friction
            run_cli(
                [
                    sys.executable,
                    str(bundled_mem),
                    "remember",
                    "--project",
                    str(repo),
                    "--section",
                    "pitfall",
                    "--text",
                    "异步任务必须携带幂等键",
                ]
            )
            run_cli(
                [
                    sys.executable,
                    str(bundled_mem),
                    "spec",
                    "create",
                    "--project",
                    str(repo),
                    "--title",
                    "阶段规格免蓝图折叠测试",
                    "--slug",
                    "staged-only",
                    "--status",
                    "in_progress",
                ]
            )
            run_cli(["git", "add", "MEMORY.md", "docs/specs"], cwd=repo, env=git_env)
            mem_commit = run_cli(
                ["git", "commit", "-m", "docs(memory): update hot memory and staged spec without blueprint fold"],
                cwd=repo,
                env=git_env,
            )
            self.assertEqual(mem_commit.returncode, 0, mem_commit.stderr + mem_commit.stdout)

            # Re-running installer MUST preserve user-populated MEMORY.md untouched
            reinst = run_cli(
                [
                    sys.executable,
                    str(INSTALL_SCRIPT),
                    "--home",
                    str(fake_home),
                    "--project",
                    str(repo),
                    "--agent",
                    "claude,gemini,cursor,kiro,workbuddy",
                    "--lang",
                    "zh",
                    "--force",
                ]
            )
            self.assertEqual(reinst.returncode, 0, reinst.stderr)
            self.assertIn("异步任务必须携带幂等键", (repo / "MEMORY.md").read_text(encoding="utf-8"))

            # Unindexed spec in docs/specs/ and oversized MEMORY.md MUST be caught by check_blueprint_health.py
            unindexed = repo / "docs" / "specs" / "rogue-unregistered.md"
            unindexed.write_text("# Unregistered\n", encoding="utf-8")
            chk_unindexed = run_cli(
                [sys.executable, str(bp / "scripts" / "check_blueprint_health.py"), "--root", str(bp), "--json"]
            )
            self.assertEqual(chk_unindexed.returncode, 1)
            self.assertIn("[UNINDEXED_SPEC_FILE]", chk_unindexed.stdout)
            unindexed.unlink()

            saved_mem = (repo / "MEMORY.md").read_text(encoding="utf-8")
            (repo / "MEMORY.md").write_text(saved_mem + ("x" * 9000), encoding="utf-8")
            chk_oversize = run_cli(
                [sys.executable, str(bp / "scripts" / "check_blueprint_health.py"), "--root", str(bp), "--json"]
            )
            self.assertEqual(chk_oversize.returncode, 1)
            self.assertIn("[MEMORY_SIZE_LIMIT]", chk_oversize.stdout)
            (repo / "MEMORY.md").write_text(saved_mem, encoding="utf-8")

    def test_one_command_install_init_and_docware_cli_shortcuts(self) -> None:
        docware_bin = REPO_ROOT / "docware"
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            fake_home = ws / "home"
            (fake_home / ".claude").mkdir(parents=True)

            # 1. Global install auto-creates ~/.local/bin/docware completely decoupled from source clone
            g_inst = run_cli(
                [
                    "bash",
                    str(INSTALL_SH),
                    "--home",
                    str(fake_home),
                    "--no-path-probe",
                    "--json",
                ]
            )
            self.assertEqual(g_inst.returncode, 0, g_inst.stderr + g_inst.stdout)
            global_cli = fake_home / ".local" / "bin" / "docware"
            self.assertTrue(global_cli.is_file(), f"Missing global CLI launcher: {global_cli}")
            self.assertNotIn(str(REPO_ROOT), global_cli.read_text(encoding="utf-8"))
            self.assertTrue((fake_home / ".agents" / ".docware-runtime" / "scripts" / "install_skills.py").is_file())

            # Decoupled global_cli can initialize a standalone repo directly without REPO_ROOT
            decoupled_repo = ws / "decoupled-app"
            decoupled_repo.mkdir()
            decoupled_init = run_cli(
                [sys.executable, str(global_cli), "init", str(decoupled_repo), "--home", str(fake_home), "--json"],
                cwd=decoupled_repo,
            )
            self.assertEqual(decoupled_init.returncode, 0, decoupled_init.stderr + decoupled_init.stdout)
            self.assertTrue((decoupled_repo / "MEMORY.md").is_file())
            self.assertTrue((decoupled_repo / "blueprint" / "blueprint.manifest.json").is_file())

            # 2. Positional project path + --init + --install-gates + automatic Chinese detection from README.md
            repo = ws / "quick-service"
            repo.mkdir()
            git_env = init_git_repo(repo)
            (repo / "README.md").write_text("# 极简订单服务\n\n支持一键启动。\n", encoding="utf-8")

            p_inst = run_cli(
                [
                    "bash",
                    str(INSTALL_SH),
                    str(repo),
                    "--init",
                    "--install-gates",
                    "--home",
                    str(fake_home),
                    "--no-path-probe",
                    "--json",
                ],
                cwd=repo,
                env=git_env,
            )
            self.assertEqual(p_inst.returncode, 0, p_inst.stderr + p_inst.stdout)
            p_payload = json.loads(p_inst.stdout)
            self.assertEqual(p_payload["language"], "zh")
            self.assertTrue((repo / "MEMORY.md").is_file())
            self.assertTrue((repo / "docs" / "specs" / "INDEX.md").is_file())
            self.assertTrue((repo / "blueprint" / "blueprint.manifest.json").is_file())
            self.assertTrue((repo / "blueprint" / "scripts" / "docware_cli.py").is_file())
            self.assertTrue((repo / ".git" / "hooks" / "pre-commit").is_file())
            self.assertIn("跨 Agent 共享热记忆", (repo / "MEMORY.md").read_text(encoding="utf-8"))

            # Map app/*.py in contract-map.json and commit baseline
            cmap_path = repo / "blueprint" / "03-确定性契约与验收标尺" / "contract-map.json"
            cmap = json.loads(cmap_path.read_text(encoding="utf-8"))
            cmap["contracts"] = [
                {
                    "contract_id": "C-01",
                    "repository": "main",
                    "authority": "confirmed",
                    "reconciliation": "aligned",
                    "lifecycle": "active",
                    "code_globs": ["app/*.py"],
                    "doc_anchors": ["01-活态产品终态书/00-产品全景与核心原则.md"],
                    "acceptance_ids": ["AC-01"],
                    "source_assertions": [],
                }
            ]
            cmap_path.write_text(json.dumps(cmap, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            run_cli(["git", "add", "-A"], cwd=repo, env=git_env)
            c_base = run_cli(["git", "commit", "-m", "chore: init quick-service"], cwd=repo, env=git_env)
            self.assertEqual(c_base.returncode, 0, c_base.stderr + c_base.stdout)

            # 3. Zero-flag daily commands via global_cli & bash docware (`docware`, `focus`, `note`, `log`, `spec`, `check`, `receipt`)
            boot_default = run_cli([sys.executable, str(global_cli)], cwd=repo)
            self.assertEqual(boot_default.returncode, 0, boot_default.stderr + boot_default.stdout)
            self.assertIn("DOCWARE HOT MEMORY BOOT", boot_default.stdout)

            self.assertEqual(
                run_cli(["bash", str(docware_bin), "focus", "推进极简 CLI 端到端闭环"], cwd=repo).returncode,
                0,
            )
            self.assertEqual(
                run_cli(["bash", str(docware_bin), "note", "回调接口严禁无幂等键写库"], cwd=repo).returncode,
                0,
            )
            self.assertEqual(
                run_cli(["bash", str(docware_bin), "log", "完成极简记忆写穿验证", "--agent", "gemini"], cwd=repo).returncode,
                0,
            )
            sp_new = run_cli(
                ["bash", str(docware_bin), "spec", "极简队列任务书", "--slug", "quick-queue", "--date", "20261216", "--json"],
                cwd=repo,
            )
            self.assertEqual(sp_new.returncode, 0, sp_new.stderr + sp_new.stdout)
            created_id = json.loads(sp_new.stdout)["spec_id"]
            self.assertEqual(created_id, "SPEC-20261216-quick-queue")

            self.assertEqual(
                run_cli(["bash", str(docware_bin), "spec", "done", created_id], cwd=repo).returncode,
                0,
            )
            self.assertIn("`verified`", (repo / "docs" / "specs" / "INDEX.md").read_text(encoding="utf-8"))
            self.assertEqual(
                run_cli(["bash", str(docware_bin), "spec", "fold", created_id], cwd=repo).returncode,
                0,
            )
            self.assertIn("`folded`", (repo / "docs" / "specs" / "INDEX.md").read_text(encoding="utf-8"))

            chk = run_cli(["bash", str(docware_bin), "check"], cwd=repo)
            self.assertEqual(chk.returncode, 0, chk.stderr + chk.stdout)

            # 4. Zero-flag `docware receipt` auto-discovers ./blueprint and defaults disposition to no_doc_impact
            (repo / "app").mkdir()
            (repo / "app" / "worker.py").write_text("def run() -> bool:\n    return True\n", encoding="utf-8")
            run_cli(["git", "add", "app/worker.py", "MEMORY.md", "docs/specs"], cwd=repo, env=git_env)
            rcp = run_cli(
                [
                    "bash",
                    str(docware_bin),
                    "receipt",
                    "新增内部 worker 辅助函数且对外契约不变",
                    "--cmd",
                    f"{shlex.quote(sys.executable)} -c pass",
                ],
                cwd=repo,
                env=git_env,
            )
            self.assertEqual(rcp.returncode, 0, rcp.stderr + rcp.stdout)
            c_feat = run_cli(["git", "commit", "-m", "feat: add worker"], cwd=repo, env=git_env)
            self.assertEqual(c_feat.returncode, 0, c_feat.stderr + c_feat.stdout)

            # 5. Global uninstall removes ~/.local/bin/docware and ~/.agents/.docware-runtime cleanly
            g_uninst = run_cli(
                [
                    "bash",
                    str(INSTALL_SH),
                    "--home",
                    str(fake_home),
                    "--no-path-probe",
                    "--uninstall",
                ]
            )
            self.assertEqual(g_uninst.returncode, 0, g_uninst.stderr)
            self.assertFalse(global_cli.exists())
            self.assertFalse((fake_home / ".agents" / ".docware-runtime").exists())


if __name__ == "__main__":
    unittest.main()
