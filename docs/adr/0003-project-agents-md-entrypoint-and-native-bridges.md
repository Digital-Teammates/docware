# L1 Guardrail: Multi-Entrypoint Project Instruction Bridging Without Clobbering User Rules

## Context

Docware's deliverable is a **collection of four composable Agent Skills** (docware-audit, docware-fold, docware-plan, docware-exec). The Skills guide the host coding agent to use a project-side four-layer Living Blueprint. The Blueprint is a Markdown artifact in the target repository, not a Docware runtime or hosted system. Installing skill folders alone does not tell a coding agent where the Blueprint lives, how to route tasks (Audit -> Fold vs. Plan -> Exec -> Fold), or which change tier (Lightweight, Standard, High-Risk) applies.

Coding agents also load project instructions from different startup entrypoints:

- Direct root `AGENTS.md` readers (`codex`, `agy`, `opencode`, `kiro`, `orca`, `goose`, `openhands`, `workbuddy`, `qwen`, `kimi`, `iflow`, `codearts`, `dsh`).
- Native `@./AGENTS.md` file-import loaders (`CLAUDE.md` for Claude Code, `GEMINI.md` for Gemini CLI).
- Shared single-file loaders without `@` file-import expansion (`.github/copilot-instructions.md` for GitHub Copilot, `.trae/rules/project_rules.md` for Trae / Trae CN).
- Multi-file workspace rule directories (`.cursor/rules/*.mdc`, `.windsurf/rules/*.md`, `.clinerules/*.md`, `.roo/rules/*.md`, `.kilocode/*.md`, `.continue/rules/*.md`, `.codebuddy/rules/*.mdc`, `.qoder/rules/*.md`, `.lingma/rules/*.md`, `.comate/rules/*.md`).

## Decision

1. **Canonical Root `AGENTS.md` Block**: On `--project` installs (unless `--no-agents-md` is set), maintain a marker-delimited Docware routing block in root `AGENTS.md` plus a `.agents/skills/` reference copy, preserving all user-authored text outside the markers.
2. **Three Accurate Bridge Modes (`BRIDGE_SPECS`)**:
   - `native_import`: `@./AGENTS.md` inside managed markers strictly for `CLAUDE.md` and `GEMINI.md`.
   - `shared_block`: Concise natural-language pointer block inside managed markers for `.github/copilot-instructions.md` and `.trae/rules/project_rules.md` (never emitting unsupported `@../AGENTS.md` syntax).
   - `dedicated_rule`: Self-contained `docware.mdc` / `docware.md` files (`alwaysApply: true` or `trigger: always_on` where supported) inside multi-file rule directories, tagged with Docware markers for safe removal on `--uninstall`.
3. **Thin-Pointer Line Exemption**: `check_blueprint_health.py` strips the Docware managed block before checking `thin_pointer_max` (`<= 30` lines) so repository thin pointers and lifecycle routing coexist cleanly.
4. **Honest L1 Scope Classification**: Document these bridges explicitly as **L1 Instruction Routing** (increasing workflow adherence across heterogeneous coding agents without claiming hard runtime or security enforcement).

## Consequences

- Supported coding agents automatically receive unified lifecycle routing and write-authority rules at session startup without duplicating full skill prompts or clobbering user instructions.
- Because L1 remains prompt-level guidance, detectable structural and commit-hygiene violations are delegated to L2/L3 (`ADR-0004`).

## v1.5.0 Implementation Note

Agent bridge files remain instruction-routing metadata, not substitutes for normative product contracts. Receipt collection excludes managed Agent bridge files from changed_paths to avoid treating generated routing metadata as business implementation. This exclusion does not weaken path-level protections: the Docware-managed GitHub gate workflow remains a protected high-risk path, and L2/L3 checks continue to enforce contract reconciliation and One-Way Door approvals.
