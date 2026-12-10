---
name: ask
description: One query over the docs-registry — service catalogs (with their index of each repo's ADRs and specs), investigations, and the ADRs and specs of the repo you are in. Loads only the documents that match the question (within a budget), grounds every claim in `raw/`, and navigates the `wiki/` backlinks when that layer exists. Optional `type:` / `service:` filters. Ask "who consumes the LeadCreated event and why did we design it that way?", "which specs have open questions?", "have we seen ReportToken reuse before?".
argument-hint: "free-text question  [type:catalog|adr|spec|investigation]  [service:<name>]"
allowed-tools: Read, Bash(python3 ${CLAUDE_PLUGIN_ROOT}/lib/registry.py:*), Bash(ls:*), Bash(find:*), Bash(grep:*), Bash(cat:*), Bash(git rev-parse:*), Bash(git remote:*)
---

# Ask — unified knowledge query

One query for the whole registry. `lib/registry.py` picks what to read; you answer
from it, grounding every claim in `raw/`.

## Core rule — wiki is the index, raw is the truth

- **`raw/` (`$CLAUDE_DOC_HOME`) is the source of truth.** The `doc-*` commands write it
  directly, so it is always current. Every claim must cite a `raw/` file, or an ADR or spec of the repo you are in.
- **ADRs and specs live in each service's repo** (`docs/adr/`, `docs/specs/`). The
  registry holds only an index of them: the **Decisions & Specs** section at the end of
  each catalog — title, status, one line, and the file's path in that repo. The engine
  reads those of the repo you are in; `docs/adr/…` and `docs/specs/…` paths in its output
  are relative to that repo's root, not to the registry.
- **`wiki/` (a sibling of `raw/`, when present) is a compiled navigation index** of
  `[[backlinks]]`, refreshed by `/sdd:doc-ingest`. It can lag `raw/`. Navigate it; never
  answer from it alone.

---

## Step 1 — Retrieve

Run the engine with the arguments **verbatim** — do not add `type:` or `service:`
yourself; without filters it searches everything and ranks by relevance:

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/lib/registry.py ask "$ARGUMENTS"
```

It prints, in order:

| Block | What it is |
|---|---|
| `WIKI:` (+ `⚠ The wiki is behind`) | Only when a `wiki/` layer exists: its path, last ingest, and raw docs changed since |
| `INDEX` | Every in-scope doc: path, title, date — always complete |
| `LOADED` | The best-matching docs (large ones trimmed to their matching `##` sections) up to a budget; or every doc when the scope fits; or only unresolved Open Questions for "which specs have open questions?" |
| `ALSO MATCHED` | Other matches by path, not loaded |
| `HINTS` | How to read each registry type that loaded |
| `tip:` | When matches concentrate in one registry, the `type:` that would narrow it |

## Step 2 — Fill gaps

- An `INDEX` title or `ALSO MATCHED` path looks relevant but was not loaded → `cat` it
  (`<Registry>/<path>`; a `docs/` path is in this repo). Do this especially when `LOADED` says none matched: term search
  misses synonyms and Spanish questions over English docs; titles don't.
- A section you need was `[omitted …]` from a trimmed doc → read the file.
- A **Decisions & Specs** row answers the question only in part (the one line is the
  gist, not the reasoning) → read the document in its repo:
  - the row's service is the repo you are in (its `origin` matches the catalog's
    `Repo:` line, or `git rev-parse --show-toplevel` has that service's name) → `cat`
    the path from the repo root;
  - otherwise answer from the one line, cite the catalog row with its `Repo:` and path,
    and say the full reasoning is in that file. Never guess its content.

## Step 3 — Navigate the wiki (only if a `WIKI:` line was printed)

For cross-cutting questions (spanning catalog + ADR + spec + investigation):
1. Read `wiki/wiki.md` and the folder-notes (`entities.md`, `concepts.md`, `sources.md`)
   to find the pages for the question's entities.
2. Read those pages and follow their `[[wikilinks]]` one hop.
3. Their `## Source` links point at `raw/` files — read any that were not loaded.

A missing wiki page means "not compiled yet", not "no data" — `raw/` still decides.

## Step 4 — Answer and cite

Answer `$ARGUMENTS`, citing a `raw/` path for every claim (and the wiki pages you
navigated through, when they added cross-links). If the engine printed
`⚠ The wiki is behind`, relay it in one line and suggest `/sdd:doc-ingest`.

```
Question: Who consumes LeadCreated, and why did we design it that way?

Consumed by (service-catalog/marketing-service.md, service-catalog/consent-service.md):
  marketing-service ← SQS marketing-lead-events-queue
  consent-service   ← SQS consent-lead-events-queue
Design rationale (service-catalog/leads-service.md, Decisions & Specs →
leads-service repo, docs/adr/PROJ-12-ADR-002-sns-fanout.md):
  Fan-out via SNS decouples consumers from the lead write path. The full
  reasoning (alternatives, consequences) is in that ADR.
```

If the registry does not cover the question, say what you read (the `INDEX` size and
what you opened) and offer to widen — never invent.

---

## Related Skills

- `/sdd:doc-ingest` — builds/refreshes the `wiki/` layer this skill navigates.
- `/sdd:doc-catalog` · `/sdd:doc-investigation` — write the `raw/` registries answers are
  grounded in; the catalog indexes the ADRs (`/sdd:doc-adr`) and specs (`/sdd:mr`,
  `/sdd:doc-spec`) that live in each service repo.
