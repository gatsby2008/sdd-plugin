#!/usr/bin/env python3
"""PreToolUse hook: deny tool calls that write the repair loop's bookkeeping.

The repair loop (lib/repair.py) lets the agent fix a red ``check.sh``, and the
loop's limits live in two files the agent could otherwise just edit:

  - ``<git-dir>/sdd-repair-<branch>-<hash>.json`` — base, attempts, re-runs;
  - ``.specwork/_state/<slug>-validated.json`` — the push stamp, and the
    ``repair_pending`` marker that makes missing loop state read as tampering.

Only ``lib/repair.py`` and ``lib/validation.py`` may write them. This hook denies
an Edit/Write/MultiEdit/NotebookEdit on either path, and a Bash command segment
that names one (or globs straight into the git dir) unless the segment runs one
of those two scripts or only reads the file.

It matches the command text, so it raises the bar rather than sealing the
files: a command that builds the path at run time gets through. Wiping the whole
``.specwork/`` (``/sdd:close``) and renaming a pipeline's files by slug
(``/sdd:resync``) never name these files and are unaffected. Fails open (exit 0)
on any internal error; the only blocking exit is code 2 (the PreToolUse "deny"
convention).
"""
import json
import re
import shlex
import sys

# A path the loop owns: the loop state, the validation stamp, or a glob aimed
# straight into the git dir (``rm .git/sdd*``, ``rm .git/*.json``).
PROTECTED = re.compile(
    r"sdd-repair-"
    r"|-validated\.json\b"
    r"|\.git/sdd"
    r"|\.git/[^\s/'\"]*[*?\[]"
)

# The scripts allowed to write those files.
OWNER_SCRIPTS = ("repair.py", "validation.py")
PYTHONS = re.compile(r"^(?:python3?(?:\.\d+)?|py)$")

# Output redirected into a protected path.
REDIRECT_INTO = re.compile(r">>?\s*['\"]?\S*(?:sdd-repair-|-validated\.json|\.git/)")

# Commands that only read; still denied when the segment redirects output.
READ_ONLY = {"cat", "head", "tail", "less", "more", "ls", "stat", "wc", "jq", "grep", "file", "test", "["}

# Command separators that start a new shell segment.
_SEGMENT_SPLIT = re.compile(r"\|\||&&|[;&|\n]")

FILE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


def _words(segment):
    """The segment's words from its command on: leading VAR=value and wrappers dropped."""
    try:
        toks = shlex.split(segment)
    except ValueError:
        toks = segment.split()
    for i, tok in enumerate(toks):
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tok) or tok in {"sudo", "command", "env", "nohup", "time"}:
            continue
        return toks[i:]
    return []


def _first_command(segment):
    words = _words(segment)
    return words[0].rsplit("/", 1)[-1] if words else ""


def runs_owner(segment):
    """True when the segment executes repair.py or validation.py (directly or via python)."""
    words = _words(segment)
    if not words:
        return False
    if words[0].endswith(OWNER_SCRIPTS):
        return True
    if not PYTHONS.match(words[0].rsplit("/", 1)[-1]):
        return False
    for tok in words[1:]:
        if tok.startswith("-"):
            if tok in ("-c", "-m"):
                return False  # inline code or a module, not the script
            continue
        return tok.endswith(OWNER_SCRIPTS)
    return False


def segment_writes_protected(segment):
    """True when one shell segment names a protected path and may write it."""
    if not PROTECTED.search(segment):
        return False
    if runs_owner(segment):
        return False
    if _first_command(segment) in READ_ONLY and not REDIRECT_INTO.search(segment):
        return False
    return True


def command_writes_protected(cmd):
    """True when any segment of a (compound) Bash command may write a protected path."""
    return any(segment_writes_protected(seg) for seg in _SEGMENT_SPLIT.split(cmd or ""))


def path_is_protected(path):
    return bool(path) and bool(PROTECTED.search(path.replace("\\", "/")))


def decide(payload):
    """The denial message for a hook payload, or "" to allow."""
    tool = payload.get("tool_name")
    tool_input = payload.get("tool_input") or {}
    if tool in FILE_TOOLS:
        path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        if path_is_protected(path):
            return "{} on {}".format(tool, path)
        return ""
    if tool == "Bash":
        cmd = tool_input.get("command", "") or ""
        if command_writes_protected(cmd):
            return "Bash: {}".format(cmd.strip().splitlines()[0][:200] if cmd.strip() else "")
    return ""


def main():
    try:
        payload = json.load(sys.stdin)
        what = decide(payload)
    except Exception:
        return 0  # fail open
    if not what:
        return 0
    sys.stderr.write(
        "✗ Blocked by SDD repair-state guard (PreToolUse hook): {}\n"
        "\n"
        "The repair loop's state (.git/sdd-repair-*.json) and the validation stamp\n"
        "(.specwork/_state/*-validated.json) are written only by lib/repair.py and\n"
        "lib/validation.py — editing them would reset the attempt count or fake a\n"
        "green check. Use `repair.py status` to read the loop. If the loop should be\n"
        "dropped, that is a human's call: ask the user to run `repair.py reset`.\n".format(what)
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
