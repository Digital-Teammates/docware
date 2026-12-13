#!/usr/bin/env python3
"""Reproducible Docware contract, receipt, drift, and startup-DDL demonstration."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
INIT_SCRIPT = REPO_ROOT / "skills" / "docware-fold" / "scripts" / "init_blueprint.py"
CHECKER_SCRIPT = REPO_ROOT / "skills" / "docware-fold" / "scripts" / "check_blueprint_health.py"
RECEIPT_SCRIPT = REPO_ROOT / "skills" / "docware-fold" / "scripts" / "record_receipt.py"

DOC_ANCHOR = "01-end-state-spec/00-product-overview.md"
FEE_VALUES = [25, 50, 75, 100, 125]


def execute(
    command: list[str],
    cwd: Path,
    env: dict[str, str],
    *,
    allow_failure: bool = False,
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        command, cwd=str(cwd), env=env, text=True,
        capture_output=True, check=False,
    )
    if result.returncode != 0 and not allow_failure:
        raise RuntimeError(
            f"command failed ({result.returncode}): {command!r}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def git(repo: Path, env: dict[str, str], *args: str, allow_failure: bool = False) -> subprocess.CompletedProcess[str]:
    return execute(["git", *args], repo, env, allow_failure=allow_failure)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def checker(
    blueprint: Path,
    repo: Path,
    env: dict[str, str],
    mode: str,
    *,
    allow_failure: bool = False,
) -> tuple[subprocess.CompletedProcess[str], dict[str, Any]]:
    result = execute(
        [
            sys.executable, str(CHECKER_SCRIPT),
            "--root", str(blueprint), mode, str(repo), "--json",
        ],
        repo, env, allow_failure=allow_failure,
    )
    try:
        return result, json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"checker did not return valid JSON (exit={result.returncode}):\n"
            f"{result.stdout}\n{result.stderr}"
        ) from exc


def initialize_workspace(workspace: Path) -> tuple[Path, Path, Path, dict[str, str]]:
    repo = workspace / "invoice-hub"
    repo.mkdir(parents=True)
    env = os.environ.copy()
    env.update({
        "GIT_AUTHOR_NAME": "Docware InvoiceHub Demo",
        "GIT_AUTHOR_EMAIL": "invoicehub-demo@example.invalid",
        "GIT_COMMITTER_NAME": "Docware InvoiceHub Demo",
        "GIT_COMMITTER_EMAIL": "invoicehub-demo@example.invalid",
    })
    git_init = execute(["git", "init", "-b", "main"], repo, env, allow_failure=True)
    if git_init.returncode != 0:
        execute(["git", "init"], repo, env)
        execute(["git", "symbolic-ref", "HEAD", "refs/heads/main"], repo, env)

    execute(
        [
            sys.executable, str(INIT_SCRIPT),
            "--root", str(repo / "blueprint"),
            "--topology", "embedded",
            "--lang", "en",
            "--name", "InvoiceHub",
        ],
        repo, env,
    )

    blueprint = repo / "blueprint"
    manifest_path = blueprint / "blueprint.manifest.json"
    manifest = read_json(manifest_path)
    manifest["managed_repos"] = [{"id": "main", "path": "..", "gates": []}]
    write_json(manifest_path, manifest)

    contract_path = blueprint / manifest["paths"]["contract_map_file"]
    receipt_path = blueprint / manifest["paths"]["reconciliation_file"]
    doc_path = blueprint / DOC_ANCHOR
    app_path = repo / "app" / "fees.py"
    app_path.parent.mkdir(parents=True, exist_ok=True)

    app_path.write_text("FEE_RATE_BPS = 0\n", encoding="utf-8")
    doc_path.write_text(
        "# InvoiceHub Fee Contract\n\n"
        "The confirmed invoice restocking fee is versioned with the source constant.\n"
        "Current fee rate: 0 basis points.\n",
        encoding="utf-8",
    )
    write_json(contract_path, {
        "schema_version": "1.0",
        "exclude_globs": ["tests/*.py"],
        "contracts": [{
            "contract_id": "C-01",
            "authority": "confirmed",
            "reconciliation": "aligned",
            "lifecycle": "active",
            "repository": "main",
            "code_globs": ["app/fees.py"],
            "doc_anchors": [DOC_ANCHOR],
            "acceptance_ids": ["AC-01"],
            "source_assertions": [{
                "path": "app/fees.py",
                "contains": "FEE_RATE_BPS = 0",
            }],
        }],
    })
    write_json(receipt_path, {"schema_version": "1.0", "receipts": []})
    git(repo, env, "add", "-A")
    git(repo, env, "commit", "-m", "baseline: initialize InvoiceHub contract")
    return repo, blueprint, contract_path, env


def verification_command(value: int) -> str:
    code = (
        "from pathlib import Path; "
        f"assert 'FEE_RATE_BPS = {value}' in Path('app/fees.py').read_text(encoding='utf-8')"
    )
    return shlex.quote(sys.executable) + " -c " + shlex.quote(code)


def run_round(
    repo: Path,
    blueprint: Path,
    contract_path: Path,
    env: dict[str, str],
    round_number: int,
    value: int,
) -> dict[str, Any]:
    app_path = repo / "app" / "fees.py"
    doc_path = blueprint / DOC_ANCHOR
    contract = read_json(contract_path)
    contract["contracts"][0]["source_assertions"][0]["contains"] = f"FEE_RATE_BPS = {value}"

    app_path.write_text(f"FEE_RATE_BPS = {value}\n", encoding="utf-8")
    doc_path.write_text(
        "# InvoiceHub Fee Contract\n\n"
        "The confirmed invoice restocking fee is versioned with the source constant.\n"
        f"Current fee rate: {value} basis points.\n"
        f"Evolution round: {round_number} of {len(FEE_VALUES)}.\n",
        encoding="utf-8",
    )
    write_json(contract_path, contract)
    git(repo, env, "add", "-A")

    receipt = execute(
        [
            sys.executable, str(RECEIPT_SCRIPT),
            "--root", str(blueprint),
            "--repo", str(repo),
            "--disposition", "docs_updated",
            "--reason", f"InvoiceHub fee contract and source move together in deterministic round {round_number}.",
            "--docs-updated", DOC_ANCHOR,
            "--verify-cmd", verification_command(value),
        ],
        repo, env,
    )
    manifest = read_json(blueprint / "blueprint.manifest.json")
    receipt_path = blueprint / manifest["paths"]["reconciliation_file"]
    latest = read_json(receipt_path)["receipts"][-1]
    staged_result, staged_payload = checker(blueprint, repo, env, "--check-staged")
    if staged_result.returncode != 0 or not staged_payload.get("ok"):
        raise RuntimeError(
            f"round {round_number} failed staged validation:\n"
            f"{staged_result.stdout}\n{staged_result.stderr}"
        )
    git(repo, env, "commit", "-m", f"feat: evolve InvoiceHub fee contract round {round_number}")
    return {
        "round": round_number,
        "fee_rate_bps": value,
        "receipt_changed_paths": latest["changed_paths"],
        "receipt_disposition": latest["disposition"],
        "verification": latest["verification"],
        "staged_gate": "PASS",
        "commit": git(repo, env, "rev-parse", "HEAD").stdout.strip(),
        "receipt_helper_exit_code": receipt.returncode,
    }


def git_version() -> str:
    result = subprocess.run(["git", "--version"], text=True, capture_output=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--evidence-out",
        type=Path,
        default=Path(__file__).resolve().parent / "evidence" / "latest-replay.json",
        help="Write the machine-readable replay record to this file.",
    )
    args = parser.parse_args()

    evidence: dict[str, Any] = {
        "scenario": "InvoiceHub deterministic contract/reconciliation replay",
        "scenario_type": "automated integration demonstration",
        "agent_benchmark": False,
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "toolchain": {
            "python": sys.version.split()[0],
            "git": git_version(),
            "docware_checker": "1.5.0",
        },
        "rounds": [],
    }

    with tempfile.TemporaryDirectory(prefix="docware-invoice-hub-") as temporary:
        repo, blueprint, contract_path, env = initialize_workspace(Path(temporary))
        for round_number, fee in enumerate(FEE_VALUES, start=1):
            evidence["rounds"].append(
                run_round(repo, blueprint, contract_path, env, round_number, fee)
            )

        final_result, final_payload = checker(blueprint, repo, env, "--check-all-tracked")
        if final_result.returncode != 0 or not final_payload.get("ok"):
            raise RuntimeError(f"final tree health check failed: {final_payload}")
        manifest = read_json(blueprint / "blueprint.manifest.json")
        receipt_path = blueprint / manifest["paths"]["reconciliation_file"]
        evidence["final_tree_gate"] = {
            "status": "PASS",
            "exit_code": final_result.returncode,
            "receipt_count": len(read_json(receipt_path)["receipts"]),
        }

        # Change only implementation: the source assertion and receipt ledger
        # remain unchanged, so both drift and missing-reconciliation signals fire.
        app_path = repo / "app" / "fees.py"
        app_path.write_text("FEE_RATE_BPS = 999\n", encoding="utf-8")
        git(repo, env, "add", "app/fees.py")
        drift_result, drift_payload = checker(
            blueprint, repo, env, "--check-staged", allow_failure=True
        )
        drift_errors = drift_payload.get("errors", [])
        required_drift_codes = ["[CONTRACT_ASSERTION_DRIFT]", "[CODE_DOC_SYNC_REQUIRED]"]
        if drift_result.returncode != 1 or not all(
            any(code in error for error in drift_errors) for code in required_drift_codes
        ):
            raise RuntimeError(f"source drift was not blocked as expected: {drift_payload}")
        evidence["contract_drift_probe"] = {
            "input": "app/fees.py changed to FEE_RATE_BPS = 999 without contract or receipt update",
            "expected_blockers": required_drift_codes,
            "observed_blockers": sorted({
                code for code in required_drift_codes
                if any(code in error for error in drift_errors)
            }),
            "exit_code": drift_result.returncode,
            "status": "BLOCKED_AS_EXPECTED",
        }
        git(repo, env, "restore", "--source=HEAD", "--staged", "--worktree", "app/fees.py")

        schema_path = repo / "db" / "schema.sql"
        schema_path.parent.mkdir()
        schema_path.write_text(
            "CREATE TABLE invoices (id INTEGER PRIMARY KEY);\n"
            "DROP TABLE invoices;\n",
            encoding="utf-8",
        )
        git(repo, env, "add", "db/schema.sql")
        boot_result, boot_payload = checker(
            blueprint, repo, env, "--check-all-tracked", allow_failure=True
        )
        boot_errors = boot_payload.get("errors", [])
        if boot_result.returncode != 1 or not any(
            "[BOOT_PATH_DESTRUCTIVE_DDL]" in error for error in boot_errors
        ):
            raise RuntimeError(f"startup-path destructive DDL was not blocked: {boot_payload}")
        evidence["startup_ddl_probe"] = {
            "input": "db/schema.sql contains DROP TABLE invoices",
            "expected_blocker": "[BOOT_PATH_DESTRUCTIVE_DDL]",
            "observed_blockers": sorted({
                code
                for code in ["[BOOT_PATH_DESTRUCTIVE_DDL]", "[UNMAPPED_NEW_CODE_FILE]"]
                if any(code in error for error in boot_errors)
            }),
            "exit_code": boot_result.returncode,
            "status": "BLOCKED_AS_EXPECTED",
        }

    evidence["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    evidence["summary"] = {
        "evolution_rounds_passed": len(evidence["rounds"]),
        "contract_drift_blocked": evidence["contract_drift_probe"]["status"] == "BLOCKED_AS_EXPECTED",
        "startup_destructive_ddl_blocked": evidence["startup_ddl_probe"]["status"] == "BLOCKED_AS_EXPECTED",
        "overall": "PASS",
    }
    output = args.evidence_out.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence["summary"], ensure_ascii=False, indent=2))
    print(f"Evidence: {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
