# Four-Layer Living Blueprint Canonical Templates (English)

Software is defined in language. Code is its runtime output.

## Directory Layout (`standalone` or `embedded` under `./blueprint/`)

```text
<blueprint-root>/
├── blueprint.manifest.json                        # Topology, collaboration_mode (solo|team) & guardrails
├── AGENTS.md                                      # Standalone root protocol (embedded puts thin pointer at ../AGENTS.md)
├── 01-end-state-spec/
│   ├── 00-product-overview.md                     # <= 150 lines; mission, invariants, actors
│   ├── 01-<domain-chapter>.md                     # <= 400 lines each; plain-language end-state rules
│   └── 99-glossary.md                             # Canonical terms + forbidden legacy vocabulary
├── 02-decision-ledger/
│   ├── 00-rejected-alternatives.md                # Why tempting options were rejected
│   └── 01-experiential-red-lines.md               # Hard-won UX, data, and ops red lines
├── 03-contract-baseline/
│   ├── 00-tech-stack-and-runtime.md               # Swap ONLY this file when porting across stacks
│   ├── 01-ux-and-interaction-baseline.md          # Layout, states, feedback rules
│   ├── 03-domain-state-and-api-contracts.md       # Entity boundaries, state machines, API schemas
│   └── 04-acceptance-criteria-matrix.md           # Canonical **AC-01**..**AC-NN** matrix
├── 04-build-snapshot/
│   ├── 00-current-focus-board.md                  # <= 100 lines; rewritten in place every turn
│   ├── 01-acceptance-seal-table.md                # 100% 1-to-1 AC status & test evidence
│   └── 02-active-migrations.md                    # Bounded MIG-00..MIG-NN Migration Cards
├── 99-historical-archive/
│   └── README.md                                  # Read-only vault for retired legacy docs
└── scripts/
    ├── check_blueprint_health.py                  # Structural, semantic & staged-diff validator (exit 0)
    └── install_gates.py                           # Physical Git pre-commit & CI workflow gate installer
```

## Thin Pointer Template for Managed Code Repositories (`<= 30` Non-Managed Lines)

```markdown
# Living Blueprint Thin Pointer (Do Not Add Shadow Specs Here)

This repository is governed by the single 4-layer Living Blueprint at `../<Project>-Blueprint`:

1. **Read First**: Start at `04-build-snapshot/00-current-focus-board.md`, then read the relevant Layer 1 End-State Spec and Layer 3 Contract Baseline chapters.
2. **Zero Local Spec Drift**: Never create standalone PRDs, supplemental notes, or handoff files inside this code repository.
3. **Mandatory Exit Gate**: Fold any product or contract change back into the blueprint and pass `python3 ../<Project>-Blueprint/scripts/check_blueprint_health.py`.
```
