# ADR

Captures a technical decision as an Architecture Decision Record — a short,
immutable document that records the context, the decision, and the consequences —
and **stores it in the service repo, at `docs/adr/`**, so it is reviewed in the
same MR as the code that applies it.

ADRs are never edited. If a decision changes, a new ADR supersedes the old one,
preserving the full history of why the system is the way it is.

---

## Usage

```bash
# Start with a description
/sdd:doc-adr "use PostgreSQL instead of Redis for circuit breaker state"

# Extract decisions from a Jira ticket
/sdd:doc-adr PROJ-17097

# Interactive — skill asks for the decision
/sdd:doc-adr

# Show the ADRs in this repo's docs/adr/
/sdd:doc-adr list
```

---

## What It Produces

```
docs/adr/PROJ-17097-ADR-001-use-postgresql-circuit-breaker.md
```

The skill writes the file but does not commit it: commit it with the change. After
the MR merges, `/sdd:doc-catalog` lists it in the service catalog's Decisions & Specs
index, which is how `/sdd:ask` finds it from other services.

File name format: `<TICKET>-ADR-NNN-<slug>.md` (ticket first, then 3-digit ADR number, then slug). Use `NOTICKET` as the prefix if no ticket exists. The ADR counter is repo-wide — it doesn't reset per ticket.

```markdown
# ADR-003: Use PostgreSQL Instead of Redis for Circuit Breaker State

## Status
Accepted

## Context
The DataVendor circuit breaker needs to persist its OPEN/CLOSED state across all
service replicas so that a single Access Denied event halts traffic on every
instance immediately...

## Decision
Use PostgreSQL with a singleton row and pessimistic write lock.
Redis was ruled out because it would introduce a new infrastructure dependency
for a single use case...

## Consequences
- No new infrastructure dependency — PostgreSQL is already required
- Every DataVendor call incurs one extra DB read for isOpen()
- Circuit state survives restarts and replica scaling

## Related
- Jira: [PROJ-17097](https://your-company.atlassian.net/browse/PROJ-17097)
- MR: [!127](https://gitlab.com/acme/services/creditbureau-service/-/merge_requests/127)
```

---

## Why in the repo, not in the registry

Confluence gets stale. Jira tickets get closed. ADRs are the durable record of *why*,
so they belong next to the code they explain:

- **Reviewed with the change.** The decision and the code that applies it land in
  the same MR.
- **Versioned with the code.** A revert takes the ADR with it; a branch shows the
  decisions that hold on that branch.
- **Visible to everyone who clones the repo,** with or without this plugin.

The cross-service view is not lost: the service catalog in the docs-registry carries
a **Decisions & Specs** index (title, status, one-line decision, path in the repo), so
`/sdd:ask` can answer "why PostgreSQL and not Redis?" from another service and point
at the file — without keeping a second copy that drifts.

---

## Independent of the SDD pipeline

This skill has no dependency on `.specwork/` artifacts. It can be used standalone
or alongside the SDD pipeline at any point in the development cycle.
