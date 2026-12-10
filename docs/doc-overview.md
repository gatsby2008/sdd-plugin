# Documentation Skills

A bundle of six skills that together form a documentation and cross-service architecture-discovery workflow. The documents split by **where they belong**:

- **Per-change documents live in the service repo**, next to the code they explain: **ADRs** in `docs/adr/` (`/sdd:doc-adr`) and **feature specs** in `docs/specs/` (`/sdd:mr`, or `/sdd:doc-spec` outside the pipeline). They are reviewed in the MR that ships the change, versioned with its code, and visible to anyone who clones the repo.
- **Cross-service documents live in the docs-registry** (`$CLAUDE_DOC_HOME`): **service catalogs** (`/sdd:doc-catalog`) and **investigations** (`/sdd:doc-investigation`). A catalog is the living description of a service — what it exposes, what it calls, what it owns — and ends with a **Decisions & Specs** index of that repo's ADRs and specs: one line each, with its path in the repo. The registry never copies them.

**`/sdd:ask`** answers with one query over the registry: catalogs (and through their index, the ADRs and specs of every service), investigations, and any ADRs/specs still in the legacy registries. **`/sdd:doc-ingest`** adds an optional second knowledge layer (see *Two-layer vault* below).

## Members

| Slash command | Purpose |
|---------------|---------|
| `/sdd:doc-catalog` | Generate a service catalog for the current microservice (Java Spring Boot or frontend) — scans controllers, listeners, clients, schedulers, and config, states what the service owns and what it leaves to others, and indexes `docs/adr/` and `docs/specs/` — and store it at `~/.claude/service-catalog/<service>.md`. `list` shows the registry. |
| `/sdd:doc-adr` | Capture an architectural decision as an ADR in the repo's `docs/adr/` (not committed: it goes in your commit, with the change). Modes: free text, from a Jira ticket, or from resolved Open Questions on the current branch. `list` shows `docs/adr/`. |
| `/sdd:doc-spec` | Archive a hand-written or standalone `spec.md` in the repo's `docs/specs/`. Authoring is `/sdd:spec`; the SDD pipeline's `/sdd:mr` archives specs there automatically — this is the counterpart for vibe-coding / non-pipeline flows. `list` shows `docs/specs/`. |
| `/sdd:doc-investigation` | Capture the current session into a fixed-shape document — `bug` (Problem → … → Fix), `exploration` (Question → … → Future Signals), or `improvements` (Goal → Gap Analysis → Plan → Out of Scope), a forward-looking remediation plan — and store it at `~/.claude/investigation-registry/<service>/`. Synthesizes from the conversation; run it in any repo, even one that isn't yours. |
| `/sdd:ask` | **One query** across the registry. `lib/registry.py` loads only the documents that match the question, within a budget (an index of every doc is always printed). Grounds every answer in `raw/` — for an ADR or spec, the catalog's index row, plus the file itself when you are in its repo — and, when a `wiki/` layer exists, follows its `[[backlinks]]` for cross-cutting questions ("who consumes X *and* why we designed it that way"). Warns when the wiki is stale; optional `type:` / `service:` filters. |
| `/sdd:doc-ingest` | Compile `raw/` → `wiki/` in a two-layer vault: extract entities + concepts, write pages with `[[backlinks]]`, update indexes + log. The *producer* that keeps `/sdd:ask` sharp. No-op on a plain registry (no `wiki/` layer). |

## Why ADRs and specs stay in the repo

- **Reviewed with the change.** The spec (what changed and why) and any ADR it produced land in the same MR as the code.
- **Versioned with the code.** A revert takes them with it; each branch holds the decisions that apply to it.
- **No drift.** A single copy cannot disagree with itself. The registry index holds one line per document — little enough that `/sdd:doc-catalog` rebuilds it from the repo on every run.
- **Readable without the plugin.** Anyone who clones the repo finds `docs/adr/` and `docs/specs/`.

What the registry keeps is what no single repo can hold: the map across services (catalogs) and investigations that cross service — or team — boundaries.

## Two-layer vault (optional, powers `/sdd:ask`)

When `$CLAUDE_DOC_HOME` is a **two-layer knowledge vault** (Karpathy's "LLM Knowledge Bases" model) — a `wiki/` directory beside `raw/` — the registries above live under `raw/` (the source of truth), and a compiled `wiki/` layer (`entities/`, `concepts/`, `sources/` with `[[backlinks]]`) sits next to it:

```
$CLAUDE_DOC_HOME (raw/)  ──/sdd:doc-ingest──►  ../wiki/  ──/sdd:ask navigates──►  answer (grounded in raw/)
  service-catalog/                              entities/ concepts/ sources/
  investigation-registry/                       + indexes + log.md
  (adr-registry/ spec-registry/: legacy)
```

- `raw/` is always current (the `doc-*` commands write it directly).
- `wiki/` is an **explainable-RAG index** — explicit backlinks you can audit — refreshed by `/sdd:doc-ingest`.
- `/sdd:ask` **navigates the wiki but grounds answers in raw/**, so it stays correct even if the wiki is stale (it warns and answers from `raw/`).

On a plain registry (the default `~/.claude`, no `wiki/`), `/sdd:doc-ingest` is a no-op and `/sdd:ask` just reads the `raw/` registries directly.

## Workflow

```
Specs (one per change) — in the service repo:
  /sdd:mr (sdd)           →  docs/specs/<slug>-spec.md, committed into the MR
  /sdd:doc-spec           →  same destination, outside the pipeline (you commit it)

ADRs (many per service) — in the service repo:
  /sdd:doc-adr            →  docs/adr/<TICKET>-ADR-NNN-*.md (you commit it with the change)

Catalogs (one per service) — in the registry:
  /sdd:doc-catalog        →  ~/.claude/service-catalog/<service>.md
                             endpoints, events, calls, jobs, Owns / Doesn't own,
                             + Decisions & Specs: one line per docs/adr/ and docs/specs/ file
       │
       ▼
  /sdd:ask                →  cross-service questions: who calls what, who consumes
                             which event, and which decision or spec explains it

Investigations (many per service) — in the registry:
  /sdd:doc-investigation  →  ~/.claude/investigation-registry/<service>/<date>-<slug>.md
       │                     (capture + write happen in one step, from the session)
       ▼
  /sdd:ask type:investigation  →  recall / recurrence questions across findings
```

Run `/sdd:doc-catalog` on the target branch after an MR that adds an endpoint, an event, an ADR or a spec merges — `/sdd:mr` prints that hint when the diff calls for it. The catalog describes merged code; the per-change documents travel with the change itself.

## Registry location

All registry skills resolve their path from a single environment variable:

```bash
REGISTRY_HOME="${CLAUDE_DOC_HOME:-$HOME/.claude}"
# service-catalog        → $REGISTRY_HOME/service-catalog/
# investigation-registry → $REGISTRY_HOME/investigation-registry/
# adr-registry, spec-registry → legacy, read-only (see below)
```

| `CLAUDE_DOC_HOME` | Resolves to | Use case |
|-------------------|-------------|----------|
| not set (default) | `~/.claude/service-catalog/`, `~/.claude/investigation-registry/` | Solo developer, local only. |
| `~/repos/docs-registry` (any path) | `~/repos/docs-registry/service-catalog/`, `~/repos/docs-registry/investigation-registry/` | Team-shared registry — e.g., a cloned GitLab repo committed and pulled by the whole team. |

All registries always move together — there is no per-skill override. ADRs and specs do not depend on this variable: they are always in the repo.

## Moving ADRs and specs into the service repos

Before this layout, `/sdd:doc-adr` wrote ADRs only to `$CLAUDE_DOC_HOME/adr-registry/<service>/`, and `/sdd:mr` / `/sdd:doc-spec` also copied specs to `$CLAUDE_DOC_HOME/spec-registry/<service>/`. `/sdd:ask` still reads both folders, so nothing breaks if you leave them. To move them, once per service — by hand, because only you know which repo and branch each one belongs to:

```bash
REG="${CLAUDE_DOC_HOME:-$HOME/.claude}"
SERVICE=leads-service                        # the registry key of this repo
cd ~/repos/leads-service && git switch -c docs/move-adrs-and-specs

# 1. See what there is
ls "$REG/adr-registry/$SERVICE" "$REG/spec-registry/$SERVICE" 2>/dev/null

# 2. ADRs: the registry was their only copy — move them in
mkdir -p docs/adr && cp "$REG/adr-registry/$SERVICE"/*.md docs/adr/

# 3. Specs: /sdd:mr already committed most of them to docs/specs/ — copy only the
#    missing ones, and diff any name that exists in both before choosing one
mkdir -p docs/specs
for f in "$REG/spec-registry/$SERVICE"/*-spec.md; do
  [ -e "docs/specs/$(basename "$f")" ] || cp "$f" docs/specs/
done

# 4. Review, commit, open an MR — then, after it merges:
/sdd:doc-catalog                             # rebuilds the Decisions & Specs index

# 5. Only after every service is moved, retire the legacy folders
rm -rf "$REG/adr-registry/$SERVICE" "$REG/spec-registry/$SERVICE"
```

ADR numbers stay as they are: the counter now scans `docs/adr/`, so new ADRs continue after the highest moved number.

## Team-shared registry (optional)

To share catalogs and investigations across a team via a GitLab project:

### One-time setup (per developer)

```bash
# 1. Clone the team's docs registry into any path you prefer
git clone git@gitlab.com:<group>/docs-registry.git ~/repos/docs-registry

# 2. Point the skills at it (add to ~/.zshenv on macOS so non-interactive shells see it too)
echo 'export CLAUDE_DOC_HOME=~/repos/docs-registry' >> ~/.zshenv
source ~/.zshenv

# 3. Verify
/sdd:doc-catalog list      # should list catalogs from the GitLab repo
```

### Migrating existing local data (one-time)

If you already have registries under `~/.claude/`, copy them into the new registry (the skills do not auto-migrate). Move ADRs and specs into their repos instead (see above):

```bash
# Copy (safer than mv until you confirm the new flow works)
for r in service-catalog investigation-registry; do
  mkdir -p "$CLAUDE_DOC_HOME/$r"
  cp -r ~/.claude/"$r"/. "$CLAUDE_DOC_HOME/$r/" 2>/dev/null
done

# Commit + push the seed data
cd "$CLAUDE_DOC_HOME"
git add service-catalog investigation-registry
git commit -m "seed: initial registries from <your-machine>"
git push

# Once you're confident the new flow works, clean up the originals
rm -rf ~/.claude/service-catalog ~/.claude/investigation-registry
```

### Day-to-day flow

```bash
# In any service repo, after an MR merges:
/sdd:doc-catalog        # regenerate the catalog + its Decisions & Specs index

# Share with the team:
cd "$CLAUDE_DOC_HOME"
git add -A && git commit -m "publish: <what changed>" && git push

# Pull other people's updates:
cd "$CLAUDE_DOC_HOME" && git pull
```

### Suggested GitLab repo layout

```
docs-registry/                  ← repo root
├── README.md                   ← onboarding for the team
├── service-catalog/            ← one flat file per service
│   ├── consent-service.md
│   ├── leads-service.md
│   └── ...
└── investigation-registry/     ← per-service subdir, date-prefixed findings
    ├── consumer-portal-service/
    │   └── 2026-06-10-consumer-login-stuck-…md
    └── sdd-plugin/
        └── 2026-06-13-where-hooks-fit-and-adr-auto-capture.md
```

The repo may also hold other team docs (e.g. `architecture/`, `product/`, `templates/`) outside the registry folders — the doc skills only read and write the registry folders above.

Conflicts are rare because catalogs are one file per service and investigations each have their own file under a per-service subdir. When two devs publish the same file on the same day, git's normal merge resolution applies — the files are plain markdown.

## Install

These commands ship inside the **sdd** plugin and install with the rest of the
pipeline via `/plugin`:

```text
/plugin marketplace add https://github.com/gatsby2008/sdd-plugin
/plugin install sdd@gatsby
```

## Integration with the SDD pipeline

`/sdd:mr` (in the `sdd` bundle) archives the spec in `docs/specs/` inside the MR, and prints two hints: `/sdd:doc-adr open-questions` when the spec has resolved Open Questions (the most common form of architectural decision worth an ADR — it joins the same MR), and `/sdd:doc-catalog` when the diff changes what the catalog describes. The other doc skills are independent of the SDD pipeline and can be run on any branch at any time.
