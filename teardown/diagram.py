"""Diagram generation from a declared topology.

Diagrams in the teardowns are generated from the same definitions as
the code, not hand-drawn: declare nodes (with roles) and edges, and
this module emits Mermaid source (``flowchart`` or ``stateDiagram-v2``)
and a plain-ASCII listing. If the topology changes, re-running the
generator updates every diagram that uses it - a diagram can never
silently disagree with the code it describes.

Mermaid node ids are sanitised (letters, digits, underscore only);
labels are quoted, so any text is safe. Edges must reference declared
nodes - an edge to a node that does not exist is an error at
generation time, not a broken diagram in a document.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .errors import DiagramError

_ID_RE = re.compile(r"[^A-Za-z0-9_]")


def _safe_id(node_id):
    safe = _ID_RE.sub("_", node_id)
    if not safe or safe[0].isdigit():
        safe = "n_" + safe
    return safe


@dataclass
class Node:
    """One node in a topology: an id, a display label, an optional role."""

    id: str
    label: str = ""
    role: str = ""

    def display(self):
        text = self.label or self.id
        if self.role:
            text = f"{text} ({self.role})"
        return text


@dataclass
class Edge:
    """A directed edge between two declared nodes, with an optional label."""

    source: str
    target: str
    label: str = ""


@dataclass
class Topology:
    """A declared topology: nodes, edges, and which Mermaid dialect
    to render (``"flowchart"`` for pipelines/swarms, ``"state"`` for
    state machines)."""

    name: str
    nodes: list = field(default_factory=list)
    edges: list = field(default_factory=list)
    kind: str = "flowchart"  # or "state"

    def validate(self):
        problems = []
        ids = [n.id for n in self.nodes]
        if len(set(ids)) != len(ids):
            problems.append("duplicate node ids")
        if self.kind not in ("flowchart", "state"):
            problems.append(f"kind {self.kind!r} must be 'flowchart' or 'state'")
        known = set(ids)
        for edge in self.edges:
            if edge.source not in known and not (
                self.kind == "state" and edge.source == "*"
            ):
                problems.append(f"edge source {edge.source!r} is not a declared node")
            if edge.target not in known and not (
                self.kind == "state" and edge.target == "*"
            ):
                problems.append(f"edge target {edge.target!r} is not a declared node")
        return problems


def render_mermaid(topology):
    """Render a topology as Mermaid source. Raises DiagramError on
    an invalid topology."""
    problems = topology.validate()
    if problems:
        raise DiagramError("; ".join(problems))
    by_id = {n.id: n for n in topology.nodes}
    lines = []
    if topology.kind == "state":
        lines.append("stateDiagram-v2")
        for node in topology.nodes:
            if node.id == "*":
                continue
            lines.append(f"    {_safe_id(node.id)} : {node.display()}")
        for edge in topology.edges:
            src = "[*]" if edge.source == "*" else _safe_id(edge.source)
            dst = "[*]" if edge.target == "*" else _safe_id(edge.target)
            if edge.label:
                lines.append(f"    {src} --> {dst} : {edge.label}")
            else:
                lines.append(f"    {src} --> {dst}")
    else:
        lines.append("flowchart TD")
        for node in topology.nodes:
            lines.append(f'    {_safe_id(node.id)}["{node.display()}"]')
        for edge in topology.edges:
            src, dst = _safe_id(edge.source), _safe_id(edge.target)
            if edge.label:
                lines.append(f"    {src} -->|{edge.label}| {dst}")
            else:
                lines.append(f"    {src} --> {dst}")
    return "\n".join(lines) + "\n"


def render_ascii(topology):
    """Render a topology as plain text: nodes with roles, then edges.
    Raises DiagramError on an invalid topology."""
    problems = topology.validate()
    if problems:
        raise DiagramError("; ".join(problems))
    lines = [f"{topology.name} ({topology.kind})", "Nodes:"]
    for node in topology.nodes:
        lines.append(f"  - {node.id}: {node.display()}")
    lines.append("Edges:")
    for edge in topology.edges:
        label = f" --{edge.label}--> " if edge.label else " --> "
        lines.append(f"  - {edge.source}{label}{edge.target}")
    return "\n".join(lines) + "\n"
