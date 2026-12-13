# Contributing to Docware

Thank you for helping improve Docware. Changes should preserve its core constraints: the four Skills remain composable, the Blueprint remains project-side Markdown and JSON, and deterministic checks must fail closed without introducing a Docware runtime service.

## Development environment

- Python 3.9 or newer.
- Git 2.38 or newer for merge-tree validation and merge regression tests.
- No third-party Python packages are required by the project test suite or helper scripts.
- On Windows, use Git for Windows and run the repository checks from Git Bash. The repository .gitattributes file defines LF for text sources and CRLF for PowerShell scripts.

## Before opening a pull request

Run the same core checks as CI:

```bash
python -m py_compile \
  scripts/install_skills.py \
  scripts/package_zips.py \
  skills/docware-fold/scripts/check_blueprint_health.py \
  skills/docware-fold/scripts/init_blueprint.py \
  skills/docware-fold/scripts/install_gates.py \
  skills/docware-fold/scripts/record_receipt.py \
  tests/test_docware_suite.py

python -m unittest discover -s tests -v
python scripts/package_zips.py
python scripts/package_zips.py --verify
git diff --check
```

The GitHub Actions matrix runs these checks on Ubuntu and Windows. The Windows job also reclones with core.autocrlf=true, then reruns the test suite and package verification to catch line-ending regressions.

## Change requirements

1. Keep contract and receipt semantics explicit. Do not infer a business disposition, rationale, approval, or verification result.
2. Keep reconciliation ledgers append-only while commits remain in supported CI history. Never rewrite historical receipts to make a later delta pass.
3. Preserve topology behavior for both embedded and standalone Blueprints.
4. Preserve local L2 and CI L3 responsibility boundaries. A local hook is an early guard; required CI checks are the branch-protection backstop.
5. Add adversarial tests for new Git states, filesystem boundaries, invalid inputs, and failure paths.
6. Do not add third-party Python runtime dependencies without an explicit architecture decision.
7. Update both English and Simplified Chinese public documentation when installation, behavior, compatibility, or governance requirements change.

## Pull request evidence

Include the behavior being changed, tests added, exact commands run, and any compatibility limits not covered by local execution. Do not report benchmark results unless their raw inputs, holdout tests, command outputs, and environment details are retained in the repository or an immutable evidence bundle.
