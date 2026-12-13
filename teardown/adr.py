"""Architecture Decision Records (ADRs).

An ADR records one architectural decision: its context, the decision
taken, its consequences, and the alternatives considered. Every ADR in
the teardowns is written with this template and checked by
``validate_adr`` - a teardown cannot ship an ADR with a missing field,
an unknown status, or a link pointing at a project path that does not
exist.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .errors import AdrValidationError

#: The only statuses an ADR may carry. ``proposed`` is the draft state;
#: a teardown ships ``accepted`` (or ``superseded`` / ``deprecated`` /
#: ``rejected`` when the decision was later revisited).
ADR_STATUSES = frozenset(
    {"proposed", "accepted", "deprecated", "superseded", "rejected"}
)

_ID_RE = re.compile(r"^ADR-\d{3}$")


@dataclass
class ADR:
    """One architecture decision record.

    ``links`` are paths (relative to a base directory supplied at
    validation time) that the decision refers to - project directories,
    source files, READMEs. They must resolve to something that exists.
    """

    id: str
    title: str
    status: str
    context: str
    decision: str
    consequences: str
    alternatives: list = field(default_factory=list)
    links: list = field(default_factory=list)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "status": self.status,
            "context": self.context,
            "decision": self.decision,
            "consequences": self.consequences,
            "alternatives": list(self.alternatives),
            "links": list(self.links),
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            id=data.get("id", ""),
            title=data.get("title", ""),
            status=data.get("status", ""),
            context=data.get("context", ""),
            decision=data.get("decision", ""),
            consequences=data.get("consequences", ""),
            alternatives=list(data.get("alternatives") or []),
            links=list(data.get("links") or []),
        )


def adr_template(adr_id="ADR-001", title="Title of the decision"):
    """Return a blank ADR, ready to fill in, as Markdown text."""
    return (
        f"# {adr_id}: {title}\n"
        f"\n"
        f"- **Status:** proposed\n"
        f"- **Date:** YYYY-MM-DD\n"
        f"\n"
        f"## Context\n"
        f"\n"
        f"What is the problem, and what constraints force a decision?\n"
        f"\n"
        f"## Decision\n"
        f"\n"
        f"What was decided, in one paragraph.\n"
        f"\n"
        f"## Consequences\n"
        f"\n"
        f"What follows from the decision - good and bad.\n"
        f"\n"
        f"## Alternatives considered\n"
        f"\n"
        f"- Alternative A - why it was not chosen.\n"
        f"- Alternative B - why it was not chosen.\n"
    )


def render_adr(adr, base_dir=None):
    """Render an ADR as Markdown. Raises if it does not validate."""
    problems = validate_adr(adr, base_dir=base_dir)
    if problems:
        raise AdrValidationError(problems)
    lines = [
        f"# {adr.id}: {adr.title}",
        "",
        f"- **Status:** {adr.status}",
        "",
        "## Context",
        "",
        adr.context,
        "",
        "## Decision",
        "",
        adr.decision,
        "",
        "## Consequences",
        "",
        adr.consequences,
        "",
        "## Alternatives considered",
        "",
    ]
    if adr.alternatives:
        for alt in adr.alternatives:
            lines.append(f"- {alt}")
    else:
        lines.append("- None recorded.")
    if adr.links:
        lines += ["", "## Links", ""]
        for link in adr.links:
            lines.append(f"- `{link}`")
    lines.append("")
    return "\n".join(lines)


def validate_adr(adr, base_dir=None):
    """Validate an ADR; return a list of problems (empty = valid).

    Checks: id format (``ADR-NNN``), title present, status in the
    allowed set, context / decision / consequences non-empty,
    alternatives a list of non-empty strings, and every link resolving
    to an existing path under ``base_dir`` (defaults to the current
    working directory). All problems are reported at once, not
    fail-fast - a broken ADR should show everything wrong with it.
    """
    problems = []
    if not isinstance(adr, ADR):
        return ["adr must be an ADR instance"]
    if not adr.id or not _ID_RE.match(adr.id):
        problems.append(f"id {adr.id!r} must match ADR-NNN (e.g. ADR-001)")
    if not adr.title or not adr.title.strip():
        problems.append("title is required")
    if adr.status not in ADR_STATUSES:
        problems.append(
            f"status {adr.status!r} is not one of {sorted(ADR_STATUSES)}"
        )
    for fname in ("context", "decision", "consequences"):
        value = getattr(adr, fname)
        if not value or not str(value).strip():
            problems.append(f"{fname} is required")
    if not isinstance(adr.alternatives, list):
        problems.append("alternatives must be a list")
    else:
        for alt in adr.alternatives:
            if not isinstance(alt, str) or not alt.strip():
                problems.append("alternatives must be non-empty strings")
                break
    if not isinstance(adr.links, list):
        problems.append("links must be a list")
    else:
        base = Path(base_dir) if base_dir is not None else Path.cwd()
        for link in adr.links:
            if not isinstance(link, str) or not link.strip():
                problems.append("links must be non-empty strings")
                break
            if not (base / link).exists():
                problems.append(f"link {link!r} does not resolve")
    return problems
