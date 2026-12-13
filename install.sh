#!/usr/bin/env bash
# One-click POSIX installer for Docware Skills, Multi-Entrypoint Bridges (Lock 1), and Physical Gates (Lock 2).
#
# Usage:
#   ./install.sh                                                        # Auto-detect installed agents (global)
#   ./install.sh -a agy,claude,codex,cursor,copilot                     # Install to specific agents
#   ./install.sh -a cn                                                  # Install to domestic coding agents
#   ./install.sh --all                                                  # Install to all 29 supported targets
#   ./install.sh -p /path/to/your/project -a agy,claude,codex --lang zh # Project skills + Lock 1 bridges
#   ./install.sh -p /path/to/your/project -a agy,claude --install-gates # Project skills + Lock 1 + Lock 2 Git/CI gates
#   ./install.sh --list                                                 # List supported agents & detection status
#   ./install.sh -p /path/to/project -a agy,claude --uninstall          # Cleanly remove skills, bridges & gates

set -euo pipefail

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is required to run the Docware installer." >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$SCRIPT_DIR/scripts/install_skills.py" "$@"
