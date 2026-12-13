# Characterization Audit and Ruling Card Template

Use this structure when taking over an unfamiliar codebase or resolving conflicts between live **Runtime Reality** and existing **Normative Claims**. Always distinguish runtime-verified facts from static code reading.

## 1. Project, Environment, and Gate Baseline

| Repository | Role | Stack & Observed Env | Verification Command | Exit Result | Uncovered Surface | Collaboration / Owner |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `<repo-id>` | producer / consumer / monolith | `<lang, runtime version>` | `<command or NONE>` | `0` / `FAIL` / `MISSING` | `<critical domain paths lacking test assertions>` | `<owner or unassigned>` |

- **Recommended topology**: `standalone` sibling Blueprint or `embedded` `./blueprint/`.
- **Collaboration mode**: `solo` (default single-developer + agent loop) or `team` (explicit multi-worker assignment).
- **Machine-consumed contracts to preserve**: OpenAPI specs, JSON schemas, generated clients, and exact runtime consumers.

## 2. Bounded Ruling Cards (With Evidence Confidence)

Present at most five material decision questions per round so the human owner can establish authoritative software definitions without decision fatigue.

### Q1 - `<Conflict Title>`

- **Observed behavior**: `<what the system does and exact module/route>`
- **Observed environment & probe**: `<runtime version, test command or dry-run probe executed, and exit code>`
- **Evidence confidence**: `runtime_verified` (proven by executed test/probe) or `static_code_read_only` (inferred from source inspection without execution)
- **Uncovered edge cases**: `<related behaviors not exercised by current tests>`
- **Existing written claim**: `<legacy document, comment, or ticket section>`
- **Impact & recommended ruling**: `<one clear rule to fold into Layer 1/3, plus whether superseded claim goes to Layer 2>`
- **Blocked work**: `<affected Migration Cards or none>`

## 3. Proposed Initial Migration Queue

Once the human owner resolves the Ruling Cards, propose the initial Layer 4 queue for `docware-fold`:

1. **MIG-00**: Required whenever a managed repository lacks a runnable, passing baseline gate (or when core entrypoints have zero runtime characterization assertions).
2. **MIG-01**: `<first bounded capability or contract alignment card>`.
3. **MIG-02**: `<next independent or dependent card, naming prerequisites explicitly>`.

## 4. Handoff to `docware-fold`

Hand off confirmed rulings to `docware-fold` (exclusive writer for Layers 1, 2, and 99) to initialize the Living Blueprint, write `<= 30`-line `AGENTS.md` thin pointers, and configure L1/L2/L3 guardrails.
