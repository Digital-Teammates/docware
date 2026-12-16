#!/usr/bin/env bash
# One-click POSIX installer for Docware Skills, Unified `docware` CLI, Multi-Agent Bridges, and Physical Gates.
#
# Quick Usage:
#   ./install.sh                                   # Global install: auto-detect agents + install ~/.local/bin/docware
#   ./install.sh /path/to/your/project             # Project lite install: skills + bridges + MEMORY.md + host sync
#   ./install.sh /path/to/your/project --init      # Project full setup: above + embedded ./blueprint
#   ./install.sh /path/to/your/project --init --install-gates  # Full setup + Git pre-commit & CI workflow gates
#   ./install.sh --list                            # List supported agents & detection status
#   ./install.sh /path/to/your/project --uninstall # Cleanly remove skills, bridges & gates

set -euo pipefail

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is required to run the Docware installer." >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$SCRIPT_DIR/scripts/install_skills.py" "$@"
