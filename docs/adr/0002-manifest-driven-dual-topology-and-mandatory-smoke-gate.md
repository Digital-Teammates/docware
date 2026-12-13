# Support Standalone and Embedded Topologies via Manifest and Conditionally Trigger MIG-00 Smoke Gate on Untested Legacy Takeover

Every **Living Blueprint** declares its layout and health rules in a root `blueprint.manifest.json`, supporting both `standalone` multi-repository blueprints and `embedded` single-repository `blueprint/` directories without hardcoding project terms in `check_blueprint_health.py`. During a **Characterization Audit**, agents never silently assume live code supersedes conflicting legacy docs (surfacing a **Ruling Card** instead).

`init_blueprint.py` defaults `require_baseline_smoke_gate` to `false` so greenfield projects and repositories that already possess passing automated tests do not generate redundant smoke cards. Whenever `docware-audit` discovers that an inherited repository lacks a runnable, passing verification gate, it explicitly directs Blueprint initialization to pass `--require-smoke-gate`, generating a blocking `MIG-00` **Baseline Smoke Card** (`"require_baseline_smoke_gate": true`). This is a conditional L1 workflow ordering rule enforced by the audit, planning, and execution Skill instructions; `check_blueprint_health.py` validates Blueprint structural consistency rather than executing application tests or acting as a runtime task scheduler.

## Consequences

- Single-repo open-source adopters can adopt the four-layer blueprint inside `./blueprint/` without creating an extra Git repository, while multi-repo teams use the exact same Skills and validator in a sibling blueprint repository.
- Untested legacy takeovers hold functional refactoring behind `--require-smoke-gate` (`MIG-00`) until a green characterization smoke baseline exists, while greenfield and already-tested codebases start directly with `MIG-01`.

## v1.5.0 Implementation Note

The manifest now enables contract-map enforcement by default for initialized blueprints. In embedded topology, the contract map and reconciliation receipt are read from the staged Git index or target commit snapshot. In both topologies, every newly generated ordinary receipt is bound to the code repository HEAD immediately before its delta through base_commit; embedded receipts remain staged atomically with the code/document change, while standalone receipts live in the Blueprint-hosted append-only ledger. A legacy embedded static fixture with exactly one unbound receipt remains readable, but multi-entry ledgers and all newly generated receipts require exact SHA binding. The record_receipt.py helper supports both layouts without deciding business impact.
