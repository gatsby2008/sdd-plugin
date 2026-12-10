# Templates

Configuration and scaffold templates for SDD pipeline projects. Not a skill itself — these are templates copied into consumer projects.

## Rule sources used by the SDD pipeline

- `${CLAUDE_PLUGIN_ROOT}/AGENTS.md` contains shared pipeline rules: execution, safety, state usage, and testing behavior.
- `./.claude/rules/*.md` in the active project contains its service rules, one file per topic. Claude Code also loads them by itself. A single `./.claude/service-rules.md` (older layout) is still read.
- `service-rules.md` in this folder is a starting point for a project's rules. Copy it to `./.claude/rules/service-rules.md` and replace its examples, which come from a Java service.

## How they work together

When `/sdd:start` runs, it:

1. reads the shared rules from `${CLAUDE_PLUGIN_ROOT}/AGENTS.md`
2. reads the project's rules, if it has any — it never creates them
3. writes both into `.specwork/_state/<slug>-rules.json` for downstream skills

Downstream skills should consume `rules.json` instead of re-reading the markdown files.

An unedited copy of the template is not read as rules: `/sdd:start` warns and skips it, along with any placeholder line left in an edited copy.
