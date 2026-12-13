# Split Docware into Four Role-Orthogonal Skills Without Orchestrator Lock-In

We package the **Docware** methodology as four role-orthogonal skills sharing a unified `docware-*` command prefix (`docware-audit`, `docware-fold`, `docware-plan`, and `docware-exec`) under standard `skills/<name>/SKILL.md` conventions with zero dependency on Orca or any single agent runtime. Sharing the `docware-` prefix groups all four lifecycle stages together in slash-command autocomplete across agents, separating router rules ("never edit application code") from worker rules ("never alter product rules; implement the **Contract Baseline**") eliminates contradictory prompt directives, and keeping the suite runtime-agnostic allows standalone use in Antigravity (`agy`), Claude Code, Codex, Gemini, OpenCode, or Orca via `npx skills add`.

## Considered Options

- **Single monolithic `SKILL.md`**: Rejected because a router session and an isolated coding worker require mutually exclusive write boundaries, and a monolithic file exceeds the 500-line context budget.
- **Unprefixed heterogeneous skill names**: Rejected because scattered initials split the four lifecycle stages apart in `/`-command autocomplete menus.
- **Orca-specific skill instructions**: Rejected for the open-source repository because coupling public skills to `orca` CLI commands prevents adoption by developers running standalone CLI coding agents.

## v1.5.0 Implementation Note

The four role-orthogonal Skills remain the product interface; v1.5.0 adds a deterministic evidence contract around their handoffs. Plan owns contract-map changes, Exec emits implementation evidence without changing normative layers, and Fold reconciles the exact Git delta into an append-only reconciliation.json ledger. The record_receipt.py helper automates path collection and ledger persistence but deliberately leaves disposition and rationale to the human or host agent.
