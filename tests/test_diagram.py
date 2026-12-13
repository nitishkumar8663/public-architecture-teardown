"""Tests for diagram generation from declared topologies."""

import unittest

from teardown.diagram import Edge, Node, Topology, render_ascii, render_mermaid
from teardown.errors import DiagramError


def swarm_topology():
    return Topology(
        name="research-code-review-qa",
        kind="flowchart",
        nodes=[
            Node("research", "Research", role="Researcher"),
            Node("code", "Write code", role="Coder"),
            Node("review", "Review", role="Reviewer"),
            Node("qa", "QA", role="QA"),
        ],
        edges=[
            Edge("research", "code"),
            Edge("code", "review", label="for review"),
            Edge("review", "qa", label="approved"),
            Edge("review", "code", label="changes requested"),
        ],
    )


class TestMermaid(unittest.TestCase):
    def test_flowchart_nodes_and_edges(self):
        text = render_mermaid(swarm_topology())
        self.assertIn("flowchart TD", text)
        for node_id in ("research", "code", "review", "qa"):
            self.assertIn(node_id, text)
        self.assertIn('research["Research (Researcher)"]', text)
        self.assertIn("research --> code", text)
        self.assertIn("code -->|for review| review", text)
        self.assertIn("review -->|changes requested| code", text)

    def test_state_diagram(self):
        topo = Topology(
            name="gate",
            kind="state",
            nodes=[Node("paused", "Paused"), Node("approved", "Approved")],
            edges=[
                Edge("*", "paused", label="gate reached"),
                Edge("paused", "approved", label="approve"),
                Edge("approved", "*"),
            ],
        )
        text = render_mermaid(topo)
        self.assertIn("stateDiagram-v2", text)
        self.assertIn("[*] --> paused : gate reached", text)
        self.assertIn("paused --> approved : approve", text)
        self.assertIn("approved --> [*]", text)

    def test_ascii_lists_nodes_and_edges(self):
        text = render_ascii(swarm_topology())
        self.assertIn("research: Research (Researcher)", text)
        self.assertIn("review --changes requested--> code", text)

    def test_unknown_edge_target_rejected(self):
        topo = Topology("bad", nodes=[Node("a", "A")],
                        edges=[Edge("a", "ghost")])
        with self.assertRaises(DiagramError):
            render_mermaid(topo)

    def test_unknown_edge_source_rejected(self):
        topo = Topology("bad", nodes=[Node("a", "A")],
                        edges=[Edge("ghost", "a")])
        with self.assertRaises(DiagramError):
            render_ascii(topo)

    def test_duplicate_node_ids_rejected(self):
        topo = Topology("bad", nodes=[Node("a", "A"), Node("a", "A2")])
        with self.assertRaises(DiagramError):
            render_mermaid(topo)

    def test_bad_kind_rejected(self):
        topo = Topology("bad", kind="sequence", nodes=[Node("a", "A")])
        with self.assertRaises(DiagramError):
            render_mermaid(topo)

    def test_ids_sanitised(self):
        topo = Topology("x", nodes=[Node("my node", "Label")])
        text = render_mermaid(topo)
        self.assertIn('my_node["Label"]', text)


if __name__ == "__main__":
    unittest.main()
