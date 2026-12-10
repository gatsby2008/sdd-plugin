---
name: doc-spec
description: Archive a feature spec.md in the service repo at docs/specs/, or list the specs archived there. For vibe-coding / standalone flows where the SDD pipeline's /sdd:mr did not archive a spec. Run `/sdd:doc-spec <path>` to archive a spec file, or `/sdd:doc-spec list` to inspect this repo's specs.
argument-hint: "[path-to-spec.md | list]"
allowed-tools: Read, Bash(cp:*), Bash(mkdir:*), Bash(ls:*), Bash(find:*), Bash(git rev-parse:*), Bash(git branch:*), Bash(test:*), Bash(grep:*), Bash(head:*), Bash(sed:*), Bash(tr:*), Bash(basename:*)
---

# Spec Archive


---

## Why this exists

In the SDD pipeline, `/sdd:mr` already archives the feature spec in the repo at
`docs/specs/<slug>-spec.md` and commits it into the MR. This skill is the
**standalone / vibe-coding** counterpart: when you wrote a spec by hand (or outside the
pipeline) and never ran `/sdd:mr`, `/sdd:doc-spec` puts that file in the same place.

Specs live **in the service repo, not in the docs-registry**: each one is the record of
one change — what it does and why — so it is reviewed in that change's MR and
versioned with its code. The registry keeps no copy. Other services find specs
through the **Decisions & Specs** index that `/sdd:doc-catalog` builds from
`docs/specs/`, which is what `/sdd:ask` reads.

Authoring a spec is still the SDD pipeline command `/sdd:spec`. `doc-spec` is
**store-only**: it does not generate a spec from your diff, and it copies the file
verbatim. For a useful archive the spec should follow the canonical SDD sections
(`## Summary`, `## Why`, `## Scope`, `## Behavior`, `## Success Criteria`,
`## Implementation Context`, `## Safe Constraints`, `## Open Questions`), but this skill
never rewrites or enforces them.

---

## Modes

| Invocation | Action |
|------------|--------|
| `/sdd:doc-spec <path>` | **Store mode** — copy the given spec file into `docs/specs/`. |
| `/sdd:doc-spec` (no arg) | **Auto-detect** — store the active pipeline spec (`.specwork/_spec/<slug>-spec.md` for the current branch) if one exists; otherwise stop with usage. |
| `/sdd:doc-spec list` | **List mode** — print the specs in this repo's `docs/specs/`. Read-only. |

Reject any other argument with a usage message.

---

## Location

```bash
SPECS_DIR="$(git rev-parse --show-toplevel)/docs/specs"
```

Always the repo root's `docs/specs/`. Outside a git repo, stop: "Run /sdd:doc-spec
from inside the service repo — specs live in its docs/specs/."

---

## List Mode

Run when the argument is `list`. Print this repo's specs and exit before any store
logic runs. (To ask questions across every service, use `/sdd:ask`.)

```bash
SPECS_DIR="$(git rev-parse --show-toplevel)/docs/specs"

if [ ! -d "$SPECS_DIR" ] || ! ls "$SPECS_DIR"/*-spec.md >/dev/null 2>&1; then
  echo "No specs in docs/specs/."
  echo "Store one with /sdd:doc-spec <path>, or run the SDD pipeline through /sdd:mr."
  exit 0
fi

echo "Specs in docs/specs/:"
for spec in "$SPECS_DIR"/*-spec.md; do
  echo "  $(basename "$spec")"
done
```

After listing, exit. Do not proceed to the store steps below.

---

## Store Mode

| Step | Action |
|------|--------|
| 1 | Resolve the spec file to store (argument path, or auto-detect) |
| 2 | Normalize the destination filename to end in `-spec.md` |
| 3 | Copy into `docs/specs/` (no commit) |
| 4 | Confirm, and remind about the canonical structure |

### Step 1 — Resolve the spec file

- **Argument given**: treat `$ARGUMENTS` as a path. If the file does not exist,
  stop:

  ```
  Spec file not found: <path>
  Pass the path to a spec markdown file: /sdd:doc-spec my-feature-spec.md
  ```

- **No argument**: look for an active pipeline spec for the current branch:

  ```bash
  SPEC="$(find .specwork/_spec -name "*-spec.md" -type f 2>/dev/null | head -1)"
  ```

  If found, use it. If not, stop with usage (do not guess at random files):

  ```
  Nothing to store. Pass a spec file path:

    /sdd:doc-spec my-feature-spec.md

  Or run this from a project with an active SDD pipeline (.specwork/_spec/).
  ```

### Step 2 — Normalize the destination filename

The catalog index and `/sdd:ask` only pick up `*-spec.md` files, so the destination
name **must** end in `-spec.md`:

- If the source basename already matches `*-spec.md`, keep it.
- Otherwise derive a slug and append `-spec.md`:
  - Prefer the current branch name with its type prefix stripped
    (`feature/payment-retry` → `payment-retry`).
  - Else use the source basename without its extension.
  - A bare `spec.md` must not become `spec-spec.md` — fall back to the branch
    slug, or ask the user for a slug if neither a branch nor a meaningful
    basename is available.

Result: `DEST_NAME="<slug>-spec.md"`. If `docs/specs/<DEST_NAME>` already exists and
differs, show the user both and ask before overwriting: an archived spec is the record
of a change that may already have shipped.

### Step 3 — Copy

```bash
SPECS_DIR="$(git rev-parse --show-toplevel)/docs/specs"
mkdir -p "$SPECS_DIR"
cp "<spec-file>" "$SPECS_DIR/<DEST_NAME>"
```

It does **not** commit: the spec belongs in the user's commit, next to the change it
describes.

### Step 4 — Confirm

```bash
ls -1 "$SPECS_DIR"/*-spec.md 2>/dev/null | xargs -n1 basename | sort
```

Then print:

```text
Stored: <spec-file> → docs/specs/<DEST_NAME>

docs/specs/ now has:
  <slug-a>-spec.md
  <slug-b>-spec.md

Commit it with the change (/sdd:commit) so it is reviewed in the MR.
After it merges, run /sdd:doc-catalog to list it in the service's Decisions & Specs index.
```

If the spec is missing canonical sections, add a one-line note (do not fail):
"Tip: the catalog index reads `## Summary`, and `## Why` keeps the reason for the
change — add them for a useful archive."

---

## Rules

- Store-only — never generate or rewrite the spec; copy it verbatim.
- Never commit; never write to the docs-registry.
- Destination filename must end in `-spec.md` or the catalog index will not list it.

**Specs from before this layout** live in the docs-registry at
`$CLAUDE_DOC_HOME/spec-registry/<service>/`. `/sdd:ask` still reads them there; to move
them into their repos, see `docs/doc-overview.md` § "Moving ADRs and specs into the
service repos".

---

## Related Skills

- `mr` (sdd bundle) — archives the pipeline spec in `docs/specs/` automatically
- `spec` (sdd bundle) — authors the `spec.md` this skill stores
- `doc-catalog` — indexes `docs/specs/` in the service's Decisions & Specs section
- `ask` — finds specs across services through that index
