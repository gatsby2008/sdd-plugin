#!/usr/bin/env python3
"""
Triage classifier for the SDD pipeline. Reads a spec and classifies the ticket
into one of four advisory complexity tiers, then writes the recommended pipeline
path to .specwork/_state/<slug>-path.json.

Advisory, with one exception: the high-risk tier stamps ``plan_required`` and
/sdd:implement blocks until a plan exists (gates.py check-plan-required).
/sdd:spec prints the summary on the first draft; /sdd:state reads path.json
(when present) to pick the first pending step.

The tier can be forced with --tier (and a mandatory --reason). The forced tier
drives everything downstream (path, plan_required, the high-risk auditor); the
automatic result is kept under ``override`` for traceability. An override is
sticky: re-running triage without --tier re-applies it. ``--tier auto`` drops it.

The override's source of truth is a ``## Triage`` section at the end of the
spec, written and removed only by this script. The spec is what /sdd:mr
publishes to docs/specs/ and the registry, so the reason outlives /sdd:close,
which wipes path.json. path.json mirrors it for the gates. A pipeline whose
override exists only in path.json (written before this, or a re-drafted spec)
has it copied back into the spec on the next run. Writing the section restores
the spec's mtime, and gates.spec_fingerprint ignores it, so an override never
marks a plan stale.

Standalone:
  python3 triage.py <slug>                 # reads .specwork/_spec/<slug>-spec.md
  python3 triage.py <slug> --spec-dir DIR  # custom .specwork root
  python3 triage.py <slug> --tier focused --reason "only logs, no publish"
  python3 triage.py <slug> --tier auto     # drop a previous override
  python3 triage.py <slug> --mr-note       # read-only: the MR description line for an override
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gates import TRIAGE_HEADING, risk_signals, section_text, strip_section

# Canonical layers, ordered shallow→deep. Each entry: (name, trigger regex).
LAYERS = [
    ("controller", r"\b(controller|endpoint|rest\s+api|@(get|post|put|patch|delete)mapping|@restcontroller)\b"),
    ("service", r"\b(service|business\s+logic|use\s+case|domain\s+logic)\b"),
    ("repository", r"\b(repository|\bdao\b|persistence|@query|jpa\s+entity|\bentity\b)\b"),
    ("listener", r"\b(listener|consumer|@sqslistener|@kafkalistener|subscriber)\b"),
    ("processor", r"\b(processor|message\s+handler|scheduler|\bjob\b|cron)\b"),
    ("client", r"\b(feign|webclient|resttemplate|external\s+api|http\s+client)\b"),
]

# High-risk triggers beyond gates.risk_signals (async/eventing surface).
ASYNC_EVENT = r"\b(asynchronous|@async|sqs|kafka|message\s+queue|event[- ]driven|publish[- ]subscribe|pub/sub|saga)\b"
TRANSACTIONAL = r"\b(@transactional|distributed\s+transaction|two[- ]phase\s+commit)\b"


def detect_layers(text):
    low = text.lower()
    return [name for name, pat in LAYERS if re.search(pat, low)]


def high_risk_reasons(text):
    """Return ordered, deduped list of high-risk reasons (empty = not high-risk)."""
    low = text.lower()
    reasons = []
    if re.search(ASYNC_EVENT, low):
        reasons.append("async/eventing")
    if re.search(TRANSACTIONAL, low):
        reasons.append("transactional")
    risks = risk_signals(text)
    if "db-migration" in risks:
        reasons.append("db-migration")
    if "auth-security" in risks:
        reasons.append("security")
    if "data-destructive" in risks:
        reasons.append("data-destructive")
    if "concurrency" in risks:
        reasons.append("concurrency")
    return list(dict.fromkeys(reasons))


def estimate_files(num_layers, text):
    """~2 files (impl + test) per layer, but never below explicit file mentions."""
    explicit = len(set(re.findall(r"`[\w/.-]+\.(?:java|kt|kts|sql)`", text)))
    return max(num_layers * 2, explicit, 1)


PATHS = {
    "trivial": ["/sdd:commit", "/sdd:mr"],
    "focused": ["/sdd:implement", "/sdd:commit", "/sdd:mr"],
    "standard": ["/sdd:plan", "/sdd:implement", "/sdd:commit", "/sdd:mr"],
    "high-risk": ["/sdd:plan", "/sdd:implement", "/sdd:test-design", "/sdd:test-impl", "/sdd:commit", "/sdd:mr"],
}
COMPLEXITY = {"trivial": "LOW", "focused": "LOW", "standard": "MEDIUM", "high-risk": "HIGH"}

# Triggers that imply real business logic (distinguishes focused from trivial).
LOGIC = r"\b(validat|calculat|transform|enrich|filter|aggregat|persist|dispatch|orchestrat|retry|fallback)\w*"


def classify(text):
    layers = detect_layers(text)
    risks = high_risk_reasons(text)
    est_files = estimate_files(len(layers), text)

    if risks or len(layers) >= 4 or est_files >= 7:
        ticket_type = "high-risk"
        why = "high-risk (" + ", ".join(risks) + ")" if risks else f"{len(layers)} layer(s) / {est_files} files"
    elif len(layers) >= 2:
        ticket_type = "standard"
        why = f"{len(layers)} layer(s): {', '.join(layers)} · ~{est_files} files expected"
    elif len(layers) == 1 or re.search(LOGIC, text.lower()):
        ticket_type = "focused"
        layer_desc = layers[0] if layers else "logic only"
        why = f"{len(layers)} layer(s): {layer_desc} · ~{est_files} files expected"
    else:
        ticket_type = "trivial"
        why = "no business logic detected · copy/rename change"

    path = PATHS[ticket_type]
    # Plan is REQUIRED (not merely recommended) for high-risk / architectural work:
    # /sdd:implement blocks until a plan exists. Trivial/focused/standard keep the
    # optional vibe-coding path (gap 2 of the Boris-Cherny gist alignment).
    plan_required = ticket_type == "high-risk"
    return {
        "ticket_type": ticket_type,
        "complexity": COMPLEXITY[ticket_type],
        "layers": layers,
        "estimated_files": est_files,
        "high_risk_signals": risks,
        "path": path,
        "plan_required": plan_required,
        "next": path[0],
        "why": why,
    }


def apply_override(classification, tier, reason):
    """Return a copy of ``classification`` forced to ``tier``.

    Every tier-derived field (path, plan_required, next, complexity) follows the
    forced tier so downstream gates read one consistent answer. The automatic
    tier and its reason are preserved under ``override``.
    """
    if tier not in PATHS:
        raise ValueError(f"unknown tier: {tier}")
    reason = (reason or "").strip()
    if not reason:
        raise ValueError("a tier override needs a reason")
    path = PATHS[tier]
    return {
        **classification,
        "ticket_type": tier,
        "complexity": COMPLEXITY[tier],
        "path": path,
        "plan_required": tier == "high-risk",
        "next": path[0],
        "why": f"override: {reason}",
        "override": {
            "tier": tier,
            "reason": reason,
            "auto_tier": classification["ticket_type"],
            "auto_why": classification["why"],
        },
    }


def read_override(path_json):
    """The ``override`` block of an existing path.json, or None."""
    try:
        data = json.loads(Path(path_json).read_text(encoding="utf-8"))
    except Exception:
        return None
    ov = data.get("override") if isinstance(data, dict) else None
    if isinstance(ov, dict) and ov.get("tier") in PATHS and (ov.get("reason") or "").strip():
        return ov
    return None


TRIAGE_NOTE = "<!-- Written by /sdd:spec --tier; remove with /sdd:spec --tier auto. Do not edit by hand. -->"


def render_triage_section(override):
    """The spec's ``## Triage`` section for an override block."""
    reason = " ".join(override["reason"].split())
    auto_why = " ".join(str(override.get("auto_why", "")).split())
    return (
        f"## {TRIAGE_HEADING}\n\n"
        f"{TRIAGE_NOTE}\n\n"
        f"- **Override**: {override['tier']}\n"
        f"- **Reason**: {reason}\n"
        f"- **Automatic tier**: {override.get('auto_tier', '')}\n"
        f"- **Automatic reason**: {auto_why}\n"
    )


def read_spec_override(text):
    """Parse the spec's ``## Triage`` section.

    Returns ``(present, override)``: ``present`` is whether the section exists;
    ``override`` is ``{"tier", "reason"}`` or None when absent or malformed.
    """
    if not re.search(rf"(?m)^## {re.escape(TRIAGE_HEADING)}\b", text):
        return False, None
    body = section_text(text, TRIAGE_HEADING)
    tier = re.search(r"(?m)^- \*\*Override\*\*:\s*(\S+)\s*$", body)
    reason = re.search(r"(?m)^- \*\*Reason\*\*:\s*(.*?)\s*$", body)
    if tier and reason and tier.group(1) in PATHS and reason.group(1):
        found = {"tier": tier.group(1), "reason": reason.group(1)}
        for key, label in (("auto_tier", "Automatic tier"), ("auto_why", "Automatic reason")):
            m = re.search(rf"(?m)^- \*\*{label}\*\*:\s*(.*?)\s*$", body)
            if m and m.group(1):
                found[key] = m.group(1)
        return True, found
    return True, None


def mr_note(text):
    """One MR-description line for the spec's tier override, or "" when there is none."""
    _, ov = read_spec_override(text)
    if not ov:
        return ""
    auto = ""
    if ov.get("auto_tier"):
        auto = " (classifier: `{}`{})".format(
            ov["auto_tier"], " — " + ov["auto_why"] if ov.get("auto_why") else "")
    return "- Triage override: `{}`{}. Reason: {}".format(ov["tier"], auto, ov["reason"])


def write_spec_triage(spec_path, override):
    """Put (``override``) or remove (None) the spec's ``## Triage`` section.

    Writes only when the text changes, and restores the spec's mtime so the
    legacy mtime staleness check does not see an edit.
    """
    text = spec_path.read_text(encoding="utf-8")
    present, _ = read_spec_override(text)
    if not override and not present:
        return
    body = strip_section(text, TRIAGE_HEADING).rstrip("\n")
    new = body + "\n"
    if override:
        new = body + "\n\n" + render_triage_section(override)
    if new == text:
        return
    st = spec_path.stat()
    spec_path.write_text(new, encoding="utf-8")
    os.utime(spec_path, ns=(st.st_atime_ns, st.st_mtime_ns))


def build_path_json(slug, classification):
    return {"schema_version": 1, "id": slug, **classification}


def render_summary(classification):
    plan_line = (
        "Plan:    REQUIRED before /sdd:implement (high-risk)\n"
        if classification.get("plan_required")
        else ""
    )
    ov = classification.get("override")
    override_line = (
        f"Override: forced {ov['tier']} (auto: {ov['auto_tier']} — {ov['auto_why']})\n"
        if ov
        else ""
    )
    return (
        f"Triage:  {classification['ticket_type']} ({classification['complexity']})\n"
        f"Path:    {' → '.join(classification['path'])}\n"
        f"{plan_line}"
        f"{override_line}"
        f"Why:     {classification['why']}"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description="Classify a spec into a pipeline path.")
    parser.add_argument("slug")
    parser.add_argument("--spec-dir", default=".specwork")
    parser.add_argument("--tier", choices=sorted(PATHS) + ["auto"],
                        help="force the tier (needs --reason); 'auto' drops an override")
    parser.add_argument("--reason", default="", help="why the tier is forced")
    parser.add_argument("--mr-note", action="store_true",
                        help="print the MR description line for the spec's override (read-only)")
    args = parser.parse_args(argv)

    if args.mr_note:
        spec_path = Path(args.spec_dir) / "_spec" / f"{args.slug}-spec.md"
        try:
            note = mr_note(spec_path.read_text(encoding="utf-8"))
        except OSError:
            note = ""
        if note:
            print(note)
        return 0

    if args.tier and args.tier != "auto" and not args.reason.strip():
        print("--tier needs --reason: say why the automatic tier is wrong.", file=sys.stderr)
        return 2

    spec_path = Path(args.spec_dir) / "_spec" / f"{args.slug}-spec.md"
    if not spec_path.exists():
        print(f"Spec not found: {spec_path}", file=sys.stderr)
        return 1

    text = spec_path.read_text(encoding="utf-8")
    # Classify on Summary + Behavior when present; fall back to full spec,
    # minus the Triage section (its reason would feed the keyword match).
    scoped = "\n\n".join(filter(None, [section_text(text, "Summary"), section_text(text, "Behavior")]))
    classification = classify(scoped or strip_section(text, TRIAGE_HEADING))

    out = Path(args.spec_dir) / "_state" / f"{args.slug}-path.json"
    malformed = False
    if args.tier and args.tier != "auto":
        classification = apply_override(classification, args.tier, args.reason)
    elif not args.tier:
        # The spec is the source of truth; path.json is the fallback for an
        # override recorded before it lived in the spec (or a re-drafted spec).
        present, previous = read_spec_override(text)
        malformed = present and not previous
        if malformed:
            print(f"warning: ignoring malformed ## {TRIAGE_HEADING} section in {spec_path}; "
                  "re-run with --tier <level> --reason \"...\" or --tier auto", file=sys.stderr)
        elif not present:
            previous = read_override(out)
        if previous:
            classification = apply_override(classification, previous["tier"], previous["reason"])
    # Keep the spec's Triage section in step with the result; a malformed one
    # is left for the user to fix, not overwritten.
    if not malformed:
        write_spec_triage(spec_path, classification.get("override"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(build_path_json(args.slug, classification), indent=2) + "\n", encoding="utf-8")

    print(render_summary(classification))
    return 0


if __name__ == "__main__":
    sys.exit(main())
