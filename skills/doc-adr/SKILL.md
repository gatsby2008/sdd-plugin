---
name: doc-adr
description: Create an Architecture Decision Record (ADR) for a technical decision and store it in the service repo at docs/adr/, so it is reviewed in the MR and versioned with the code it explains. Use when a significant technical choice was made — library selection, infrastructure trade-off, pattern adoption, security approach — and the reasoning should be preserved. `/sdd:doc-adr list` shows the ADRs already in this repo.
argument-hint: "[list] | decision description | TICKET-ID | open-questions"
allowed-tools: Read, Write, Edit, Bash(find .specwork:*), Bash(cat .specwork/_spec/*), Bash(ls:*), Bash(mkdir:*), Bash(grep:*), Bash(sed:*), Bash(basename:*), Bash(git rev-parse:*), Bash(git branch:*), Bash(git status:*), mcp__atlassian__getJiraIssue
---

# ADR


---

## Description

Captures a technical decision as an Architecture Decision Record (ADR) — a short,
immutable document that records the context, the decision, and the consequences — and
**stores it in the service repo, at `docs/adr/`**. The repo is the single home for
ADRs: the decision is reviewed in the same MR as the code that applies it, it is
versioned with that code (a revert takes the ADR with it), and anyone who clones the
repo finds it, with or without this plugin.

The docs-registry (`$CLAUDE_DOC_HOME`) keeps **no copy**. Other services learn about
the decision through the **Decisions & Specs** index that `/sdd:doc-catalog` builds
from `docs/adr/` — one line per ADR with its path in the repo — so `/sdd:ask` can say
the decision exists and where to read it without duplicating its text.

ADRs never get edited. If a decision changes, a new ADR supersedes the old one.
This gives the team a permanent, searchable history of *why* the system is the way it is.

---

## Modes

| Invocation | Action |
|------------|--------|
| `/sdd:doc-adr` | **Create + store (default)** — prompts for the decision interactively, then writes the ADR to `docs/adr/` in the repo. |
| `/sdd:doc-adr "<description>"` | Start from a one-line decision description. |
| `/sdd:doc-adr TICKET-ID` | Fetch the Jira ticket and extract decisions from it (see Jira Mode). |
| `/sdd:doc-adr open-questions` | Extract resolved Open Questions from the current branch spec and generate ADRs from them. |
| `/sdd:doc-adr list` | **List mode** — print the ADRs in this repo's `docs/adr/`. Read-only; creates nothing. |

`list` is the only reserved literal argument — anything else is treated as a decision
description or ticket ID.

---

## Location

```bash
ADR_DIR="$(git rev-parse --show-toplevel)/docs/adr"
```

Always the repo root's `docs/adr/`, whatever directory the command runs from. Outside
a git repo, stop: "Run /sdd:doc-adr from inside the service repo — ADRs live in its
docs/adr/."

Write the ADR on the branch that implements the decision, so it rides that MR. On
`main`/`development` with no change in flight, write it anyway and tell the user it
needs its own branch and MR.

---

## List Mode

Run when the argument is `list`. Print this repo's ADRs and exit before any create
logic runs. (To ask questions across every service, use `/sdd:ask`.)

```bash
ADR_DIR="$(git rev-parse --show-toplevel)/docs/adr"

if [ ! -d "$ADR_DIR" ] || ! ls "$ADR_DIR"/*.md >/dev/null 2>&1; then
  echo "No ADRs in docs/adr/."
  echo "Run /sdd:doc-adr in this repo to create one."
  exit 0
fi

echo "ADRs in docs/adr/:"
for f in "$ADR_DIR"/*.md; do
  title="$(grep -m1 '^# ADR-' "$f" | sed 's/^# //')"
  printf "  %-52s  %s\n" "$(basename "$f")" "$title"
done
```

The alphabetical sort groups ADRs by ticket prefix (all `IR-*` together, `NOTICKET-*`
last). After listing, exit. Do not proceed to the create steps below.

---

## What It Does

| Step | Action |
|------|--------|
| 1 | Reads `$ARGUMENTS` — decision description, ticket ID, or nothing |
| 2 | If ticket ID → fetches via Jira MCP to extract context (see Jira Mode) |
| 3 | If missing context → asks targeted questions (see Context Gathering) |
| 4 | Resolves `docs/adr/` at the repo root (see Location) |
| 5 | Scans `docs/adr/` to determine the next ADR number |
| 6 | Generates a slug from the title |
| 7 | Prints the ADR and writes it to `docs/adr/<TICKET>-ADR-NNN-<slug>.md` (no confirmation prompt, no commit) |
| 8 | Prints the path and reminds the user to commit it with the change |

---

## Context Gathering

Before drafting, the skill needs four things:

| What | Question asked if missing |
|------|--------------------------|
| **The decision** | "What was decided?" |
| **The context** | "What problem or constraint forced this decision?" |
| **Alternatives** | "What other options were considered and why were they ruled out?" |
| **Consequences** | "What are the trade-offs — what do you gain and what do you give up?" |

If `$ARGUMENTS` provides enough to infer some of these, do not ask — fill them in
and note any inferences as `[INFERRED]` in the draft for the user to confirm.

Ask all missing questions in a single message, not one at a time.

---

## Open Questions Mode

Triggered when `$ARGUMENTS` is `open-questions`.

1. Reads current branch → extracts ticket ID or slug
2. Locates `.specwork/_spec/<id>-spec.md` — aborts if missing
3. Scans `## Open Questions` for resolved items (`- [x]`):

```
- [x] Consent timeout duration — resolved: 30 minutes, confirmed with Legal
- [x] Retry on Access Denied — resolved: no retry, open circuit immediately
```

4. Filters out trivial resolutions (e.g. "confirmed by PM", "no change needed") —
   only surfaces decisions that have architectural consequences.

5. For each non-trivial resolved question, show:

```
Resolved Open Questions that may warrant an ADR:

  1. Consent timeout: 30 minutes confirmed with Legal
     → involves a compliance constraint and a timeout window lifecycle decision

  2. No retry on Access Denied — open circuit immediately
     → affects error handling strategy across all DataVendor callers

Generate ADRs for which? (comma-separated numbers, 'all', or 'none'):
```

6. For each selected question, run the normal ADR draft flow using the question
   text and resolution as the starting context.

---

## Jira Mode

If `$ARGUMENTS` matches `^[A-Z]+-[0-9]+$`, fetch the ticket via
`mcp__atlassian__getJiraIssue`. Extract:

- Decisions embedded in the description or comments
- Alternatives mentioned and reasons for rejection
- Risks or assumptions that represent consequences

If multiple distinct decisions are found in the ticket, list them and ask:

```
Found 3 decisions in PROJ-17097. Which should this ADR cover?

  1. Use PostgreSQL instead of Redis for circuit breaker state
  2. Pessimistic write lock on open() to prevent race conditions
  3. Singleton row pattern (id=1) instead of append-only log

Enter a number, or 'all' to create one ADR per decision:
```

If `all`: create each ADR sequentially, incrementing the number for each.

---

## Numbering and File Name

The ADR number is **repo-wide and monotonic**. Scan `docs/adr/` for files matching
`*-ADR-NNN-*.md`:

```bash
ADR_DIR="$(git rev-parse --show-toplevel)/docs/adr"
ls "$ADR_DIR"/*-ADR-[0-9][0-9][0-9]-*.md 2>/dev/null \
  | grep -oE 'ADR-[0-9]{3}' \
  | sort \
  | tail -1
```

Extract the highest number and increment by 1. If `docs/adr/` has no ADRs yet, start at `ADR-001`. Zero-padding to 3 digits means lexical sort equals numeric sort.

Zero-pad to 3 digits: `ADR-001`, `ADR-012`, `ADR-100`.

**File name format**: `<TICKET>-ADR-NNN-<slug>.md`

The ticket ID comes first, followed by `ADR-NNN`, then the kebab-case slug. Resolve the ticket from `$ARGUMENTS`, the current branch name, or context inference:

```
PROJ-17097-ADR-001-use-postgresql-circuit-breaker.md
IR-36-ADR-002-defer-pii-until-consent-accepted.md
```

If no ticket ID is available, use the literal prefix `NOTICKET`:

```
NOTICKET-ADR-003-adopt-pessimistic-write-lock-for-circuit-open.md
```

The `NOTICKET` prefix keeps `ADR-NNN` in a fixed position (always the second hyphen-separated segment), so the find/grep numbering scan above stays uniform.

The ADR counter is **repo-wide and monotonic** — it does not reset per ticket. A service whose ADRs span tickets IR-64 and IR-65 still numbers them ADR-001, ADR-002, ADR-003 in the order they were created.

**Parallel branches can pick the same number**: each branch only sees the ADRs merged
before it was cut. The ticket prefix keeps the file names distinct, so nothing is
overwritten; if two ADRs end up sharing a number after a rebase, renumber the one that
has not merged yet (file name and `# ADR-NNN` heading) before the MR merges.

---

## ADR Format

```markdown
# ADR-NNN: <Title>

## Status
Accepted

## Context
<One or two paragraphs: the problem, constraint, or situation that forced a decision.
No solution language here — only the "why we had to choose something.">

## Decision
<What was decided. Include the key reason alternatives were ruled out — one sentence
per alternative is enough.>

## Consequences
<Bullet list of trade-offs — both positive and negative. Be specific.
A vague "adds complexity" is less useful than "every DataVendor call now incurs one extra DB read.">

## Related
- Jira: [TICKET-ID](url)   ← omit if none
- MR: [!NNN](url)          ← omit if none
```

---

## Title Rules

- Title Case
- Start with a verb: "Use X", "Replace X with Y", "Adopt X for Y", "Disable X"
- Max 10 words
- Never start with "We decided to" or "Decision to"

Good: `Use PostgreSQL Instead of Redis for Circuit Breaker State`
Bad: `Decision about circuit breaker persistence layer`

---

## Write + Confirm

There is **no yes/no write gate and no commit** — print the full ADR so the user sees
exactly what landed, write it to `docs/adr/`, then print the path:

```bash
ADR_DIR="$(git rev-parse --show-toplevel)/docs/adr"
mkdir -p "$ADR_DIR"
# Write the ADR with the Write tool to "$ADR_DIR/<TICKET>-ADR-NNN-<slug>.md"
ls -1 "$ADR_DIR"/*.md 2>/dev/null | xargs -n1 basename | sort
```

Then print the confirmation block:

```text
Stored: docs/adr/PROJ-17097-ADR-003-use-postgresql-circuit-breaker.md

docs/adr/ now has:
  IR-36-ADR-002-defer-pii-until-consent-accepted.md
  PROJ-17097-ADR-001-use-postgresql-circuit-breaker.md
  PROJ-17097-ADR-003-use-postgresql-circuit-breaker.md

Commit it with the change (/sdd:commit) so it is reviewed in this MR.
After it merges, run /sdd:doc-catalog to list it in the service's Decisions & Specs index.
```

The user can interrupt to edit if something in the ADR is wrong. Never commit it
yourself: it belongs in the user's commit, next to the code it explains.

---

## Superseding an Existing ADR

If the user says "this supersedes ADR-002" (or the skill infers it from context):

1. Update the existing ADR **in `docs/adr/`** — its `## Status` becomes:
   ```
   Superseded by [ADR-NNN](<TICKET>-ADR-NNN-<slug>.md)
   ```
2. Add to the new ADR's `## Status`:
   ```
   Accepted — supersedes [ADR-002](<TICKET>-ADR-002-<slug>.md)
   ```

Never delete or rewrite the old ADR's body — only update its Status line.

---

## Integration with Open Question resolution

When a workflow resolves Open Questions mid-implementation and marks a
`- [ ]` item as `- [x]`, it should check whether the resolution carries
architectural weight (a technology choice, a compliance constraint, a pattern
decision). If so, it prints:

```
⚑  "Consent timeout: 30 minutes confirmed with Legal" looks like an architectural
   decision worth preserving. Run /sdd:doc-adr open-questions to capture it.
```

This is a suggestion only — it never blocks the update flow.

---

## Independence from the SDD Pipeline

This skill has no dependency on `.specwork/` artifacts beyond the optional
Open Questions mode. It does not affect `/sdd:whatnext`, `/sdd:state`, or any other
pipeline skill. It can be run at any point: before implementation, during, or
after merging. It writes only `docs/adr/` in the working tree and never commits.

**ADRs from before this layout** live in the docs-registry at
`$CLAUDE_DOC_HOME/adr-registry/<service>/`. `/sdd:ask` still reads them there; to move
them into their repos, see `docs/doc-overview.md` § "Moving ADRs and specs into the
service repos".

---

## Related Skills

- `doc-catalog` — indexes `docs/adr/` in the service's Decisions & Specs section
- `ask` — finds decisions across services through that index
