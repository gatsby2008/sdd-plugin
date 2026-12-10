# Spec Archive

Archive a feature `spec.md` in the service repo at `docs/specs/`. This is the
**standalone / vibe-coding** counterpart to the SDD pipeline's `/sdd:mr`, which
already archives the spec there (and commits it into the MR) when a `.specwork/`
artifact exists. Authoring is still `/sdd:spec`.

## When to use it

- You wrote a spec by hand (or outside the SDD pipeline) and want it kept with the code.
- You want to re-store an existing `.specwork` spec without re-running `/sdd:mr`.

If you ran the pipeline through `/sdd:mr`, the spec is already in `docs/specs/` — you
do not need this skill.

## Usage

```bash
/sdd:doc-spec my-feature-spec.md   # store a specific spec file
/sdd:doc-spec                      # auto-detect the active .specwork spec
/sdd:doc-spec list                 # list the specs in this repo's docs/specs/
```

The spec is copied to `docs/specs/<slug>-spec.md` at the repo root and left for you to
commit with the change. The docs-registry keeps no copy: after the MR merges,
`/sdd:doc-catalog` lists the spec in the service catalog's **Decisions & Specs** index,
which is how `/sdd:ask` finds it from other services.

## Notes

- **Store-only.** It copies the file verbatim — it never generates a spec from
  your diff and never rewrites your content.
- The destination filename always ends in `-spec.md` (that is what the catalog
  index picks up).
- For a useful archive, the spec should follow the canonical SDD sections
  (`## Summary`, `## Why`, `## Scope`, `## Behavior`, `## Success Criteria`,
  `## Implementation Context`, `## Safe Constraints`, `## Open Questions`), but they
  are not required.

See `SKILL.md` for the full step-by-step behavior.
