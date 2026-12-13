#!/usr/bin/env python3
"""Package and verify SHA-256 archive and manifest integrity for distributable Docware skill `.zip` bundles under `dist/`.

Produces:
- `dist/folder-zips/<skill-name>.zip` (with `<skill-name>/SKILL.md` root folder)
- `dist/flat-zips/<skill-name>.zip` (`SKILL.md` at archive root, for Web/Desktop UI uploaders)
- `dist/manifest.json` (version, file counts, per-file SHA-256 source hashes, and ZIP archive SHA-256 digests)

`build_zips()` prunes stale archives before writing. `--verify` enforces strict
three-way set and SHA-256 equality across `skills/*`, `dist/manifest.json`, and
all files on disk under `dist/`, rejecting unregistered orphan archives (`[ORPHAN_ARCHIVE]`).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"
MARKETPLACE_JSON = REPO_ROOT / ".claude-plugin" / "marketplace.json"


def should_skip(path: Path) -> bool:
    return any(
        part in {"__pycache__", ".DS_Store"} or part.endswith(".pyc")
        for part in path.parts
    )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def read_repo_version() -> str:
    if MARKETPLACE_JSON.is_file():
        payload = json.loads(MARKETPLACE_JSON.read_text(encoding="utf-8"))
        return str(payload.get("metadata", {}).get("version", "0.0.0"))
    return "0.0.0"


def collect_skill_source_hashes() -> dict[str, dict[str, str]]:
    skills_map: dict[str, dict[str, str]] = {}
    for skill_dir in sorted(SKILLS_DIR.iterdir()):
        if not (skill_dir / "SKILL.md").is_file():
            continue
        file_hashes: dict[str, str] = {}
        for file_path in sorted(skill_dir.rglob("*")):
            if file_path.is_file() and not should_skip(file_path):
                rel = file_path.relative_to(skill_dir).as_posix()
                file_hashes[rel] = sha256_file(file_path)
        skills_map[skill_dir.name] = file_hashes
    return skills_map


def _clean_directory(target_dir: Path) -> None:
    if target_dir.is_dir():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)


def build_zips(out_dir: Path) -> tuple[list[Path], dict[str, Any]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove any stray files at root of out_dir except manifest.json (rewritten below)
    for item in list(out_dir.iterdir()):
        if item.name in {"folder-zips", "flat-zips", "manifest.json", ".DS_Store"}:
            continue
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()

    folder_out = out_dir / "folder-zips"
    flat_out = out_dir / "flat-zips"
    _clean_directory(folder_out)
    _clean_directory(flat_out)

    source_hashes = collect_skill_source_hashes()
    manifest_skills: dict[str, Any] = {}
    created: list[Path] = []

    for name, rel_hashes in source_hashes.items():
        skill_dir = SKILLS_DIR / name

        folder_zip = folder_out / f"{name}.zip"
        with zipfile.ZipFile(folder_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for rel in sorted(rel_hashes):
                zf.write(skill_dir / rel, f"{name}/{rel}")
        created.append(folder_zip)

        flat_zip = flat_out / f"{name}.zip"
        with zipfile.ZipFile(flat_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for rel in sorted(rel_hashes):
                zf.write(skill_dir / rel, rel)
        created.append(flat_zip)

        manifest_skills[name] = {
            "file_count": len(rel_hashes),
            "folder_zip": f"folder-zips/{name}.zip",
            "folder_zip_sha256": sha256_file(folder_zip),
            "flat_zip": f"flat-zips/{name}.zip",
            "flat_zip_sha256": sha256_file(flat_zip),
            "files_sha256": rel_hashes,
        }

    manifest = {
        "package": "docware",
        "version": read_repo_version(),
        "skills": manifest_skills,
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return created, manifest


def verify_zips(out_dir: Path) -> list[str]:
    errors: list[str] = []
    manifest_path = out_dir / "manifest.json"
    if not manifest_path.is_file():
        return [f"[MISSING_PACKAGE_MANIFEST] {manifest_path} does not exist"]

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_version = read_repo_version()
    if manifest.get("version") != expected_version:
        errors.append(
            f"[VERSION_DRIFT] dist/manifest.json version '{manifest.get('version')}' != repo version '{expected_version}'"
        )

    source_hashes = collect_skill_source_hashes()
    recorded_skills: dict[str, Any] = manifest.get("skills", {})
    if set(source_hashes) != set(recorded_skills):
        errors.append(
            f"[SKILL_SET_DRIFT] source skills {sorted(source_hashes)} != packaged skills {sorted(recorded_skills)}"
        )

    # Scan disk for unregistered orphan archives or extra files anywhere under out_dir
    expected_rel_files = {"manifest.json"}
    for name in recorded_skills:
        expected_rel_files.add(f"folder-zips/{name}.zip")
        expected_rel_files.add(f"flat-zips/{name}.zip")

    for disk_file in sorted(out_dir.rglob("*")):
        if not disk_file.is_file() or disk_file.name == ".DS_Store":
            continue
        rel_disk = disk_file.relative_to(out_dir).as_posix()
        if rel_disk not in expected_rel_files:
            errors.append(
                f"[ORPHAN_ARCHIVE] Unregistered file in package directory: {rel_disk}"
            )

    for name, rel_hashes in source_hashes.items():
        meta = recorded_skills.get(name)
        if not isinstance(meta, dict):
            errors.append(
                f"[INVALID_SKILL_MANIFEST_ENTRY] {name}: manifest entry is missing or not an object"
            )
            continue
        recorded_count = meta.get("file_count")
        if recorded_count != len(rel_hashes):
            errors.append(
                f"[MANIFEST_FILE_COUNT_MISMATCH] {name}: manifest file_count={recorded_count!r} != actual {len(rel_hashes)}"
            )
        recorded_files_sha = meta.get("files_sha256")
        if not isinstance(recorded_files_sha, dict) or recorded_files_sha != rel_hashes:
            errors.append(
                f"[MANIFEST_FILES_HASH_MISMATCH] {name}: manifest files_sha256 does not match live skill sources"
            )
        for kind, archive_rel, prefix in (
            ("folder", f"folder-zips/{name}.zip", f"{name}/"),
            ("flat", f"flat-zips/{name}.zip", ""),
        ):
            recorded_rel = meta.get(f"{kind}_zip")
            if recorded_rel != archive_rel:
                errors.append(
                    f"[MANIFEST_ARCHIVE_PATH_MISMATCH] {name}: manifest {kind}_zip={recorded_rel!r} != expected {archive_rel!r}"
                )
            zpath = out_dir / archive_rel
            if not zpath.is_file():
                errors.append(f"[MISSING_ARCHIVE] {zpath}")
                continue
            expected_zip_sha = meta.get(f"{kind}_zip_sha256")
            if (
                not isinstance(expected_zip_sha, str)
                or not expected_zip_sha.strip()
                or sha256_file(zpath) != expected_zip_sha
            ):
                errors.append(f"[ARCHIVE_CHECKSUM_MISMATCH] {archive_rel}")
            expected_entries = {f"{prefix}{rel}": digest for rel, digest in rel_hashes.items()}
            with zipfile.ZipFile(zpath, "r") as zf:
                actual_names = set(zf.namelist())
                if actual_names != set(expected_entries):
                    missing = sorted(set(expected_entries) - actual_names)
                    extra = sorted(actual_names - set(expected_entries))
                    errors.append(
                        f"[ARCHIVE_ENTRIES_DRIFT] {archive_rel}: missing={missing}, extra={extra}"
                    )
                for entry_name, expected_sha in expected_entries.items():
                    if entry_name in actual_names:
                        actual_sha = sha256_bytes(zf.read(entry_name))
                        if actual_sha != expected_sha:
                            errors.append(
                                f"[SOURCE_ARCHIVE_DRIFT] {archive_rel}:{entry_name} differs from live source"
                            )
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Package or verify Docware skill ZIP bundles."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "dist",
        help="Output directory for generated ZIP packages (default: ./dist).",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify that existing ZIP archives in --out match live skills/* sources with zero orphan files.",
    )
    args = parser.parse_args(argv)
    target_out = args.out.resolve()

    if args.verify:
        errors = verify_zips(target_out)
        if errors:
            print(f"Package verification FAILED ({len(errors)} issue(s)):", file=sys.stderr)
            for err in errors:
                print(f"  - {err}", file=sys.stderr)
            return 1
        print(
            f"Package verification PASSED: all archives in {target_out} match live skill sources with zero orphan files."
        )
        return 0

    created, _manifest = build_zips(target_out)
    print(f"Packaged {len(created)} ZIP archive(s) + manifest.json into {target_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
