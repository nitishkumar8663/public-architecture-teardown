"""Generate the frozen 100-case eval set for the Public Architecture Teardown.

Deterministic: the same generator always writes the same eval_set.json.
Cases drive the real teardown toolkit in-process (score.py): ADR
validation and rendering, cost arithmetic, benchmark reproducibility,
diagram generation, and teardown regeneration. No live browser, no
external network, no model calls.
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def C(case_id, split, kind, inp, exp, notes=""):
    return {"id": case_id, "split": split, "kind": kind,
            "input": inp, "expected": exp, "notes": notes}


def adr_fields(**over):
    d = {
        "id": "ADR-001",
        "title": "Checkpoint after every state change",
        "status": "accepted",
        "context": "A crash must never lose completed work.",
        "decision": "Checkpoint after every state change, atomically.",
        "consequences": "Resume skips completed steps; writes cost a fsync each.",
        "alternatives": ["Checkpoint only at step end - loses in-flight work."],
        "links": [],
    }
    d.update(over)
    return d


STATUS_MSG = ("status 'done' is not one of ['accepted', 'deprecated', "
              "'proposed', 'rejected', 'superseded']")

CASES = []

# ---------------------------------------------------------------- ADR (31)
CASES += [
    C("dev-adr-01", "dev", "adr",
      {"op": "validate", "adr": adr_fields()},
      {"problems": []}, "valid ADR validates clean"),
    C("dev-adr-02", "dev", "adr",
      {"op": "validate_statuses",
       "statuses": ["proposed", "accepted", "deprecated", "superseded", "rejected"]},
      {"all_empty": True}, "every status validates"),
    C("dev-adr-03", "dev", "adr",
      {"op": "render", "adr": adr_fields()},
      {"contains": ["# ADR-001: Checkpoint after every state change",
                    "**Status:** accepted", "## Context", "## Decision",
                    "## Consequences", "## Alternatives considered",
                    "Checkpoint only at step end"]},
      "render carries every field"),
    C("dev-adr-04", "dev", "adr",
      {"op": "template"},
      {"contains": ["# ADR-001: Title of the decision", "## Context",
                    "## Decision", "## Consequences",
                    "## Alternatives considered", "proposed"]},
      "blank template is shaped"),
    C("dev-adr-05", "dev", "adr",
      {"op": "template", "adr_id": "ADR-042", "title": "Pick the queue"},
      {"contains": ["# ADR-042: Pick the queue", "proposed"]},
      "template takes an id and title"),
    C("dev-adr-06", "dev", "adr",
      {"op": "roundtrip", "adr": adr_fields()},
      {"equal": True}, "to_dict / from_dict round trip"),
    C("dev-adr-07", "dev", "adr",
      {"op": "validate", "adr": adr_fields(links=["pyproject.toml"]), "base": "project"},
      {"problems": []}, "links that exist resolve"),
    C("dev-adr-08", "dev", "adr",
      {"op": "validate", "adr": adr_fields(id="1")},
      {"problems": ["id '1' must match ADR-NNN (e.g. ADR-001)"]}, "bad id, one digit"),
    C("dev-adr-09", "dev", "adr",
      {"op": "validate", "adr": adr_fields(id="ADR-1")},
      {"problems": ["id 'ADR-1' must match ADR-NNN (e.g. ADR-001)"]}, "bad id, one digit after dash"),
    C("dev-adr-10", "dev", "adr",
      {"op": "validate", "adr": adr_fields(id="adr-042")},
      {"problems": ["id 'adr-042' must match ADR-NNN (e.g. ADR-001)"]}, "bad id, lowercase"),
    C("dev-adr-11", "dev", "adr",
      {"op": "validate", "adr": adr_fields(id="ADR-1000")},
      {"problems": ["id 'ADR-1000' must match ADR-NNN (e.g. ADR-001)"]}, "bad id, four digits"),
    C("dev-adr-12", "dev", "adr",
      {"op": "validate", "adr": adr_fields(title="  ")},
      {"problems": ["title is required"]}, "whitespace-only title"),
    C("dev-adr-13", "dev", "adr",
      {"op": "validate", "adr": adr_fields(status="done")},
      {"problems": [STATUS_MSG]}, "unknown status"),
    C("dev-adr-14", "dev", "adr",
      {"op": "validate", "adr": adr_fields(context="")},
      {"problems": ["context is required"]}, "missing context"),
    C("dev-adr-15", "dev", "adr",
      {"op": "validate", "adr": adr_fields(decision="")},
      {"problems": ["decision is required"]}, "missing decision"),
    C("dev-adr-16", "dev", "adr",
      {"op": "validate", "adr": adr_fields(consequences="")},
      {"problems": ["consequences is required"]}, "missing consequences"),
    C("dev-adr-17", "dev", "adr",
      {"op": "validate", "adr": adr_fields(alternatives=[""])},
      {"problems": ["alternatives must be non-empty strings"]}, "empty alternative"),
    C("dev-adr-18", "dev", "adr",
      {"op": "validate", "adr": adr_fields(alternatives="not a list")},
      {"problems": ["alternatives must be a list"]}, "alternatives not a list"),
    C("dev-adr-19", "dev", "adr",
      {"op": "validate", "adr": adr_fields(links=["no-such-project/README.md"]), "base": "project"},
      {"problems": ["link 'no-such-project/README.md' does not resolve"]}, "dangling link"),
    C("dev-adr-20", "dev", "adr",
      {"op": "validate", "adr": adr_fields(id="x", title="", status="nope", context="")},
      {"problems_count_min": 4,
       "problems_contains": ["id", "title", "status", "context"]},
      "all problems reported at once"),
    C("dev-adr-21", "dev", "adr",
      {"op": "validate_non_adr", "value": "not an adr"},
      {"problems": ["adr must be an ADR instance"]}, "non-ADR input"),
    C("dev-adr-22", "dev", "adr",
      {"op": "render", "adr": adr_fields(status="done")},
      {"error": "AdrValidationError"}, "render of a broken ADR raises"),
    C("hold-adr-01", "holdout", "adr",
      {"op": "validate",
       "adr": adr_fields(links=["teardowns/01-durable-agent-state-machine.md"]), "base": "project"},
      {"problems": []}, "link into the teardowns resolves"),
    C("hold-adr-02", "holdout", "adr",
      {"op": "validate", "adr": adr_fields(links="pyproject.toml")},
      {"problems": ["links must be a list"]}, "links not a list"),
    C("hold-adr-03", "holdout", "adr",
      {"op": "validate", "adr": adr_fields(links=[""]), "base": "project"},
      {"problems": ["links must be non-empty strings"]}, "empty link string"),
    C("hold-adr-04", "holdout", "adr",
      {"op": "validate", "adr": adr_fields(decision="   ")},
      {"problems": ["decision is required"]}, "whitespace-only decision"),
    C("hold-adr-05", "holdout", "adr",
      {"op": "render", "adr": adr_fields(title="Caf\u00e9 checkpoints")},
      {"contains": ["# ADR-001: Caf\u00e9 checkpoints"]}, "unicode title renders"),
    C("hold-adr-06", "holdout", "adr",
      {"op": "validate", "adr": adr_fields(id="ADR-000")},
      {"problems": []}, "ADR-000 matches the id format"),
    C("hold-adr-07", "holdout", "adr",
      {"op": "render", "adr": adr_fields(links=["pyproject.toml"]), "base": "project"},
      {"contains": ["## Links", ""]}, "render lists links"),
    C("hold-adr-08", "holdout", "adr",
      {"op": "render", "adr": adr_fields(alternatives=[])},
      {"contains": ["- None recorded."]}, "no alternatives renders as none recorded"),
    C("hold-adr-09", "holdout", "adr",
      {"op": "validate", "adr": adr_fields(links=["no-a/README.md", "no-b/README.md"]), "base": "project"},
      {"problems": ["link 'no-a/README.md' does not resolve",
                    "link 'no-b/README.md' does not resolve"]}, "two dangling links, both listed"),
]

# ---------------------------------------------------------------- cost (28)
def step(name, wall, **kw):
    d = {"name": name, "wall_seconds": wall}
    d.update(kw)
    return d

CASES += [
    C("dev-cost-01", "dev", "cost",
      {"op": "analyse", "steps": [step("run", 3600.0)]},
      {"total_usd": 0.5, "compute_usd": 0.5}, "one GPU-hour is the rate"),
    C("dev-cost-02", "dev", "cost",
      {"op": "analyse", "steps": [step("run", 1800.0)]},
      {"total_usd": 0.25}, "half hour"),
    C("dev-cost-03", "dev", "cost",
      {"op": "analyse", "steps": [step("run", 900.0)], "prices": {"gpu_hour_usd": 2.0}},
      {"total_usd": 0.5}, "custom rate"),
    C("dev-cost-04", "dev", "cost",
      {"op": "analyse", "steps": [step("run", 0.0)]},
      {"total_usd": 0.0}, "zero wall time is zero"),
    C("dev-cost-05", "dev", "cost",
      {"op": "analyse", "steps": [step("fetch", 600.0), step("analyse", 1200.0)]},
      {"total_usd": 0.25, "breakdown_steps": ["fetch", "analyse"],
       "breakdown_usd": [0.08333333333333333, 0.16666666666666666]},
      "breakdown sums to the total"),
    C("dev-cost-06", "dev", "cost",
      {"op": "analyse", "steps": [step("run", 3600.0)], "tasks_run": 4, "tasks_succeeded": 2},
      {"cost_per_task": 0.125, "cost_per_successful_task": 0.25},
      "per-task and per-success figures"),
    C("dev-cost-07", "dev", "cost",
      {"op": "analyse", "steps": [step("run", 3600.0)], "tasks_run": 2, "tasks_succeeded": 0},
      {"cost_per_task": 0.25, "cost_per_successful_task": None},
      "no successes means no per-success figure"),
    C("dev-cost-08", "dev", "cost",
      {"op": "analyse", "steps": [step("call", 0.0, input_tokens=1000000, output_tokens=1000000)]},
      {"token_usd": 18.0, "total_usd": 0.0},
      "token price is reported alongside, local total stays compute"),
    C("dev-cost-09", "dev", "cost",
      {"op": "analyse_dict", "steps": [step("run", 3600.0)]},
      {"total_usd": 0.5, "cost_per_task": 0.5, "tasks_run": 1, "tasks_succeeded": 1},
      "to_dict rounds to six places"),
    C("dev-cost-10", "dev", "cost",
      {"op": "analyse", "steps": []},
      {"total_usd": 0.0, "breakdown": []}, "no steps, no cost"),
    C("dev-cost-11", "dev", "cost",
      {"op": "compare", "steps": [step("run", 3600.0)]},
      {"local_usd": 0.5, "cloud_usd": 0.0, "cloud_minus_local_usd": -0.5,
       "ratio_cloud_over_local": 0.0, "note_contains": "estimate"},
      "local-only task, cloud is zero"),
    C("dev-cost-12", "dev", "cost",
      {"op": "compare", "steps": [step("call", 10.0, input_tokens=1000000, output_tokens=1000000)]},
      {"local_usd": 0.001389, "cloud_usd": 18.0, "ratio_cloud_over_local": 12960.0},
      "token-heavy task, cloud dominates"),
    C("dev-cost-13", "dev", "cost",
      {"op": "compare", "steps": [step("call", 0.0)]},
      {"local_usd": 0.0, "cloud_usd": 0.0, "ratio_cloud_over_local": None},
      "zero local cost has no ratio"),
    C("dev-cost-14", "dev", "cost",
      {"op": "error", "which": "step", "step": step("run", -1.0)},
      {"error": "CostError"}, "negative wall time rejected"),
    C("dev-cost-15", "dev", "cost",
      {"op": "error", "which": "step", "step": step("run", 1.0, input_tokens=-5)},
      {"error": "CostError"}, "negative input tokens rejected"),
    C("dev-cost-16", "dev", "cost",
      {"op": "error", "which": "prices", "prices": {"gpu_hour_usd": -1.0}},
      {"error": "CostError"}, "negative rate rejected"),
    C("dev-cost-17", "dev", "cost",
      {"op": "error", "which": "analyse", "steps": [step("run", 1.0)],
       "tasks_run": 1, "tasks_succeeded": 2},
      {"error": "CostError"}, "more successes than runs rejected"),
    C("dev-cost-18", "dev", "cost",
      {"op": "error", "which": "analyse", "steps": [step("run", 1.0)],
       "tasks_run": -1, "tasks_succeeded": 0},
      {"error": "CostError"}, "negative tasks_run rejected"),
    C("dev-cost-19", "dev", "cost",
      {"op": "analyse", "steps": [step("call", 0.0, input_tokens=1000000, output_tokens=1000000)],
       "prices": {"cloud_input_per_million_usd": 6.0, "cloud_output_per_million_usd": 30.0}},
      {"token_usd": 36.0}, "custom cloud rates move the token price"),
    C("dev-cost-20", "dev", "cost",
      {"op": "analyse", "steps": [step("mix", 3600.0, input_tokens=500000, output_tokens=500000)]},
      {"total_usd": 0.5, "token_usd": 9.0}, "wall time plus tokens, split visible"),
    C("hold-cost-01", "holdout", "cost",
      {"op": "analyse", "steps": [step("run", 3600.0)], "tasks_run": 0, "tasks_succeeded": 0},
      {"cost_per_task": None, "cost_per_successful_task": None, "total_usd": 0.5},
      "zero runs means no per-task figure either"),
    C("hold-cost-02", "holdout", "cost",
      {"op": "analyse", "steps": [step("fetch", 60.0), step("analyse", 120.0), step("report", 180.0)]},
      {"breakdown_steps": ["fetch", "analyse", "report"], "total_usd": 0.05},
      "breakdown order follows the steps"),
    C("hold-cost-03", "holdout", "cost",
      {"op": "compare", "steps": [step("run", 1800.0)]},
      {"note_contains": chr(36) + "0.50/GPU-hour"}, "comparison note names the rate"),
    C("hold-cost-04", "holdout", "cost",
      {"op": "error", "which": "step", "step": step("run", 1.0, output_tokens=-2)},
      {"error": "CostError"}, "negative output tokens rejected"),
    C("hold-cost-05", "holdout", "cost",
      {"op": "error", "which": "step", "step": step("run", 1.0, model_calls=-1)},
      {"error": "CostError"}, "negative model calls rejected"),
    C("hold-cost-06", "holdout", "cost",
      {"op": "error", "which": "step", "step": step("run", 1.0, retries=-3)},
      {"error": "CostError"}, "negative retries rejected"),
    C("hold-cost-07", "holdout", "cost",
      {"op": "analyse", "steps": [step("run", 3600.0)], "prices": {"gpu_hour_usd": 0.0}},
      {"total_usd": 0.0}, "zero rate is allowed and prices nothing"),
    C("hold-cost-08", "holdout", "cost",
      {"op": "analyse_dict", "steps": [step("run", 1.0)]},
      {"breakdown_usd": [0.000139]}, "to_dict rounds the breakdown to six places"),
]

# ---------------------------------------------------------------- bench (17)
def fixed_tasks():
    return [
        {"id": "t1", "name": "first",
         "fn": {"kind": "result", "passed": True, "duration_ms": 120.0, "cost_usd": 0.001, "detail": "ok"}},
        {"id": "t2", "name": "second",
         "fn": {"kind": "result", "passed": False, "duration_ms": 50.0, "cost_usd": 0.0, "detail": "boom"}},
        {"id": "t3", "name": "third", "fn": {"kind": "bool", "value": True}},
    ]

CASES += [
    C("dev-bench-01", "dev", "bench",
      {"op": "repro", "name": "demo", "seed": 7, "tasks": fixed_tasks()},
      {"identical": True}, "same inputs twice, identical report"),
    C("dev-bench-02", "dev", "bench",
      {"op": "run", "name": "demo", "seed": 7, "tasks": fixed_tasks()},
      {"tasks_run": 3, "tasks_passed": 2, "tasks_failed": 1,
       "pass_rate": 0.6666666666666666, "total_duration_ms": 170.0, "total_cost_usd": 0.001},
      "totals add up"),
    C("dev-bench-03", "dev", "bench",
      {"op": "run", "name": "neg", "seed": 0, "tasks": [
          {"id": "n1", "name": "expected failure", "fn": {"kind": "bool", "value": False}, "expected": False}]},
      {"tasks_run": 1, "tasks_passed": 1}, "expected failure passes when it fails"),
    C("dev-bench-04", "dev", "bench",
      {"op": "run", "name": "shapes", "seed": 0, "tasks": [
          {"id": "a", "name": "tuple", "fn": {"kind": "tuple", "passed": True, "duration_ms": 42.0}},
          {"id": "b", "name": "bool", "fn": {"kind": "bool", "value": True}}]},
      {"tasks_run": 2, "tasks_passed": 2, "total_duration_ms": 42.0},
      "tuple and bool return shapes"),
    C("dev-bench-05", "dev", "bench",
      {"op": "run", "name": "empty", "seed": 0, "tasks": []},
      {"tasks_run": 0, "pass_rate": None}, "empty benchmark"),
    C("dev-bench-06", "dev", "bench",
      {"op": "text", "name": "demo", "seed": 7, "tasks": fixed_tasks()},
      {"contains": ["Benchmark: demo (seed 7)", "[PASS]", "[FAIL]"]},
      "text rendering names the benchmark and verdicts"),
    C("dev-bench-07", "dev", "bench",
      {"op": "canonical_sorted", "name": "demo", "seed": 7, "tasks": fixed_tasks()},
      {"sorted_keys_roundtrip": True}, "canonical JSON has sorted keys"),
    C("dev-bench-08", "dev", "bench",
      {"op": "no_banned", "name": "demo", "seed": 3, "tasks": fixed_tasks()},
      {"absent": ["2026", "/home/", "time", "timestamp"]},
      "report carries no timestamps or paths"),
    C("dev-bench-09", "dev", "bench",
      {"op": "seed_field", "name": "demo", "seed": 0, "tasks": fixed_tasks()},
      {"seed": 0, "identical": True}, "report carries its seed, deterministic per seed"),
    C("dev-bench-10", "dev", "bench",
      {"op": "seeds_totals", "name": "demo", "seeds": [0, 1], "tasks": fixed_tasks()},
      {"totals_equal": True}, "different seeds keep the same totals"),
    C("dev-bench-11", "dev", "bench",
      {"op": "taskresult_dict",
       "result": {"passed": True, "duration_ms": 5.0, "cost_usd": 0.001234567, "detail": "x"}},
      {"passed": True, "duration_ms": 5.0, "cost_usd": 0.001235, "detail": "x"},
      "task result rounds its cost"),
    C("dev-bench-12", "dev", "bench",
      {"op": "order_repro", "name": "demo", "seed": 7, "tasks": fixed_tasks()},
      {"orders_equal": True}, "seeded task order reproduces"),
    C("hold-bench-01", "holdout", "bench",
      {"op": "run", "name": "mismatch", "seed": 0, "tasks": [
          {"id": "m1", "name": "fails", "fn": {"kind": "bool", "value": False}}]},
      {"tasks_run": 1, "tasks_passed": 0, "tasks_failed": 1},
      "a task that fails against its expectation fails the benchmark"),
    C("hold-bench-02", "holdout", "bench",
      {"op": "text", "name": "clean", "seed": 4, "tasks": [
          {"id": "a", "name": "one", "fn": {"kind": "bool", "value": True}},
          {"id": "b", "name": "two", "fn": {"kind": "bool", "value": True}}]},
      {"contains": ["Pass rate: 100%", "Tasks: 2 run, 2 passed, 0 failed"]},
      "all-pass text render"),
    C("hold-bench-03", "holdout", "bench",
      {"op": "text", "name": "empty", "seed": 0, "tasks": []},
      {"contains": ["Tasks: 0 run"]}, "empty text render"),
    C("hold-bench-04", "holdout", "bench",
      {"op": "run", "name": "rounding", "seed": 0, "tasks": [
          {"id": "a", "name": "tiny", "fn": {"kind": "result", "passed": True, "duration_ms": 1.0, "cost_usd": 0.0000004, "detail": ""}},
          {"id": "b", "name": "tiny2", "fn": {"kind": "result", "passed": True, "duration_ms": 2.0, "cost_usd": 0.0000004, "detail": ""}}]},
      {"tasks_run": 2, "tasks_passed": 2, "total_duration_ms": 3.0, "total_cost_usd": 0.0},
      "sub-micro per-task costs round to zero before summing"),
    C("hold-bench-05", "holdout", "bench",
      {"op": "run", "name": "expected-false-fails", "seed": 0, "tasks": [
          {"id": "n1", "name": "expected failure that passes",
           "fn": {"kind": "bool", "value": True}, "expected": False}]},
      {"tasks_run": 1, "tasks_passed": 0}, "expected failure that passes fails the benchmark"),
]

# ---------------------------------------------------------------- diagram (16)
def swarm_topo():
    return {
        "name": "research-code-review-qa", "kind": "flowchart",
        "nodes": [
            {"id": "research", "label": "Research", "role": "Researcher"},
            {"id": "code", "label": "Write code", "role": "Coder"},
            {"id": "review", "label": "Review", "role": "Reviewer"},
            {"id": "qa", "label": "QA", "role": "QA"},
        ],
        "edges": [
            {"source": "research", "target": "code"},
            {"source": "code", "target": "review", "label": "for review"},
            {"source": "review", "target": "qa", "label": "approved"},
            {"source": "review", "target": "code", "label": "changes requested"},
        ],
    }

def gate_topo():
    return {
        "name": "gate", "kind": "state",
        "nodes": [
            {"id": "paused", "label": "Paused"},
            {"id": "approved", "label": "Approved"},
        ],
        "edges": [
            {"source": "*", "target": "paused", "label": "gate reached"},
            {"source": "paused", "target": "approved", "label": "approve"},
            {"source": "approved", "target": "*"},
        ],
    }

CASES += [
    C("dev-diag-01", "dev", "diagram",
      {"op": "mermaid", "topology": swarm_topo()},
      {"contains": ["flowchart TD", 'research["Research (Researcher)"]',
                    "research --> code", "code -->|for review| review",
                    "review -->|changes requested| code"]},
      "flowchart nodes, edges and labels"),
    C("dev-diag-02", "dev", "diagram",
      {"op": "mermaid", "topology": gate_topo()},
      {"contains": ["stateDiagram-v2", "[*] --> paused : gate reached",
                    "paused --> approved : approve", "approved --> [*]"]},
      "state diagram with start and end markers"),
    C("dev-diag-03", "dev", "diagram",
      {"op": "ascii", "topology": swarm_topo()},
      {"contains": ["research: Research (Researcher)",
                    "review --changes requested--> code"]},
      "ASCII listing names nodes and edges"),
    C("dev-diag-04", "dev", "diagram",
      {"op": "mermaid", "topology": {
          "name": "bad", "kind": "flowchart",
          "nodes": [{"id": "a", "label": "A"}],
          "edges": [{"source": "a", "target": "ghost"}]}},
      {"error": "DiagramError"}, "unknown edge target rejected"),
    C("dev-diag-05", "dev", "diagram",
      {"op": "ascii", "topology": {
          "name": "bad", "kind": "flowchart",
          "nodes": [{"id": "a", "label": "A"}],
          "edges": [{"source": "ghost", "target": "a"}]}},
      {"error": "DiagramError"}, "unknown edge source rejected"),
    C("dev-diag-06", "dev", "diagram",
      {"op": "mermaid", "topology": {
          "name": "bad", "kind": "flowchart",
          "nodes": [{"id": "a", "label": "A"}, {"id": "a", "label": "A2"}], "edges": []}},
      {"error": "DiagramError"}, "duplicate node ids rejected"),
    C("dev-diag-07", "dev", "diagram",
      {"op": "mermaid", "topology": {
          "name": "bad", "kind": "sequence",
          "nodes": [{"id": "a", "label": "A"}], "edges": []}},
      {"error": "DiagramError"}, "bad kind rejected"),
    C("dev-diag-08", "dev", "diagram",
      {"op": "mermaid", "topology": {
          "name": "x", "kind": "flowchart",
          "nodes": [{"id": "my node", "label": "Label"}], "edges": []}},
      {"contains": ['my_node["Label"]']}, "ids with spaces are sanitised"),
    C("dev-diag-09", "dev", "diagram",
      {"op": "mermaid", "topology": {
          "name": "x", "kind": "flowchart",
          "nodes": [{"id": "solo", "label": "", "role": "Worker"},
                    {"id": "plain", "label": "", "role": ""}], "edges": []}},
      {"contains": ['solo["solo (Worker)"]', 'plain["plain"]']},
      "label falls back to the id, role shown when present"),
    C("dev-diag-10", "dev", "diagram",
      {"op": "validate", "topology": {
          "name": "bad", "kind": "flowchart",
          "nodes": [{"id": "a", "label": "A"}, {"id": "a", "label": "A2"}], "edges": []}},
      {"problems": ["duplicate node ids"]}, "validate lists the problem"),
    C("dev-diag-11", "dev", "diagram",
      {"op": "mermaid", "topology": {
          "name": "x", "kind": "flowchart",
          "nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
          "edges": [{"source": "a", "target": "b", "label": "go"}]}},
      {"contains": ["a -->|go| b"]}, "labelled flowchart edge"),
    C("hold-diag-01", "holdout", "diagram",
      {"op": "mermaid", "topology": {
          "name": "x", "kind": "flowchart",
          "nodes": [{"id": "9lives", "label": "Nine Lives"}], "edges": []}},
      {"contains": ['n_9lives["Nine Lives"]']}, "leading-digit id gets a prefix"),
    C("hold-diag-02", "holdout", "diagram",
      {"op": "mermaid", "topology": {
          "name": "start", "kind": "state",
          "nodes": [{"id": "*", "label": "Start"}, {"id": "a", "label": "A"}],
          "edges": [{"source": "*", "target": "a", "label": "begin"}]}},
      {"contains": ["[*] --> a : begin"], "absent": ["* :"]},
      "a star node is the start marker, not a state"),
    C("hold-diag-03", "holdout", "diagram",
      {"op": "ascii", "topology": gate_topo()},
      {"contains": ["gate (state)", "Nodes:", "Edges:",
                    "* --gate reached--> paused"]},
      "ASCII of a state topology carries its kind"),
    C("hold-diag-04", "holdout", "diagram",
      {"op": "mermaid", "topology": {
          "name": "x", "kind": "flowchart",
          "nodes": [{"id": "my-node", "label": "Hyphen"}], "edges": []}},
      {"contains": ['my_node["Hyphen"]']}, "hyphenated id is sanitised"),
    C("hold-diag-05", "holdout", "diagram",
      {"op": "validate", "topology": {
          "name": "bad", "kind": "sequence",
          "nodes": [{"id": "a", "label": "A"}],
          "edges": [{"source": "a", "target": "ghost"}]}},
      {"problems": ["kind 'sequence' must be 'flowchart' or 'state'",
                    "edge target 'ghost' is not a declared node"]},
      "validate reports every problem at once"),
]

# ---------------------------------------------------------------- regen (8)
CASES += [
    C("dev-regen-01", "dev", "regen",
      {"op": "regen_bytes"},
      {"mismatched_files": []},
      "re-rendering the teardowns reproduces the committed files byte for byte"),
    C("dev-regen-02", "dev", "regen",
      {"op": "timings_match_readme"},
      {"mismatches": [], "total_tests": 624},
      "README table matches the measured timings, 624 tests in total"),
    C("dev-regen-03", "dev", "regen",
      {"op": "teardown_sections"},
      {"files_missing": []},
      "every teardown has all five sections"),
    C("dev-regen-04", "dev", "regen",
      {"op": "demo"},
      {"exit_code": 0,
       "evidence_contains": ["PASS: all four toolkit pieces demonstrated with observed evidence."]},
      "the demo runs and passes"),
    C("dev-regen-05", "dev", "regen",
      {"op": "cost_anchor", "file": "01-durable-agent-state-machine.md"},
      {"contains": ["- Tests: 21 ran, all passed", "- Wall time: 3.75s",
                    "- Suite cost: " + chr(36) + "0.000521"]},
      "first teardown carries its measured cost anchor"),
    C("hold-regen-01", "holdout", "regen",
      {"op": "demo_repro"},
      {"exit_code": 0, "hashes_equal": True,
       "evidence_contains": ["REPRODUCIBLE: identical reports from identical inputs"]},
      "the demo benchmark reproduces byte-identically"),
    C("hold-regen-02", "holdout", "regen",
      {"op": "cost_anchor", "file": "11-api-to-browser-fallback-router.md"},
      {"contains": ["- Tests: 60 ran, all passed", "- Wall time: 11.67s",
                    "- Suite cost: " + chr(36) + "0.001621"]},
      "last teardown carries its measured cost anchor"),
    C("hold-regen-03", "holdout", "regen",
      {"op": "mermaid_all"},
      {"files_missing": []},
      "every teardown carries a generated Mermaid diagram"),
]


def main():
    dev = sum(1 for c in CASES if c["split"] == "dev")
    hold = sum(1 for c in CASES if c["split"] == "holdout")
    assert len(CASES) == 100, f"{len(CASES)} cases, not 100"
    assert dev == 70, f"{dev} dev cases, not 70"
    assert hold == 30, f"{hold} holdout cases, not 30"
    kinds = {}
    for c in CASES:
        kinds.setdefault(c["kind"], [0, 0])
        kinds[c["kind"]][0 if c["split"] == "dev" else 1] += 1
    print("kinds (dev/holdout):", kinds)
    payload = {"version": "v1", "cases": CASES}
    (HERE / "eval_set.json").write_text(json.dumps(payload, indent=1) + "\n")
    print(f"wrote eval_set.json: {len(CASES)} cases ({dev} dev / {hold} holdout)")


if __name__ == "__main__":
    main()
