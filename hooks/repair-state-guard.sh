#!/usr/bin/env bash
# PreToolUse(Bash|Edit|Write|MultiEdit|NotebookEdit) hook entrypoint: locate a
# Python 3 interpreter and hand the hook payload (JSON on stdin) to
# repair-state-guard.py, which denies writes to the repair loop's state and the
# validation stamp. Same interpreter resolution as push-gate.sh. Fails open
# (exit 0) when no interpreter is found.
set -uo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

pick_python() {
  if command -v python3 >/dev/null 2>&1; then echo "python3"; return 0; fi
  if [ -x "${HOME}/.claude/bin/python3" ]; then echo "${HOME}/.claude/bin/python3"; return 0; fi
  if command -v python >/dev/null 2>&1 \
     && python -c 'import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)' 2>/dev/null; then
    echo "python"; return 0
  fi
  if command -v py >/dev/null 2>&1 && py -3 -c "" 2>/dev/null; then echo "py -3"; return 0; fi
  return 1
}

PY="$(pick_python)" || exit 0
exec $PY "$DIR/repair-state-guard.py"
