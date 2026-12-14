# Public Architecture Teardown

Swarm topologies, state-machine diagrams, cost-per-task analysis, ADR
documentation, reproducible benchmarks. Shows: you're a system
designer, not a wrapper importer.

It is two things:

1. **A teardown toolkit** (`teardown/` package, stdlib-only Python):
   ADRs, a cost-per-task model, reproducible benchmarks, and diagrams
   generated from declared topologies.
2. **The teardowns themselves** (`teardowns/`): one per project,
   generated with the toolkit - each with an ADR, a generated Mermaid
   diagram, a cost-per-task analysis, and a reproducible-benchmark
   section. Re-render them any time with
   `python demo/generate_teardowns.py`.

Day 1 is live: Plausible Analytics. The series tears down one system a day, from low usage to high usage.

Day 2 is live: Cal.com.

## The toolkit

### ADRs - `teardown/adr.py`

```python
from teardown import ADR, render_adr, validate_adr

adr = ADR(
    id="ADR-001",
    title="Checkpoint after every state change",
    status="accepted",          # proposed | accepted | deprecated | superseded | rejected
    context="Why a decision is needed.",
    decision="What was decided.",
    consequences="What follows - good and bad.",
    alternatives=["What else was considered, and why not."],
    links=["project-01-durable-agent-state-machine/README.md"],
)
print(validate_adr(adr, base_dir="../"))   # [] - valid
print(render_adr(adr, base_dir="../"))     # Markdown
```

Validation reports **all** problems at once (bad id format, missing
title/context/decision/consequences, unknown status, empty
alternatives, links that do not resolve under the base directory).
`adr_template()` returns a blank ADR as Markdown to fill in.

### Cost per task - `teardown/cost.py`

Local cost is **wall time x a $/GPU-hour rate**. Everything in this
series runs locally, so there is no per-token bill:

```python
from teardown import PriceTable, StepUsage, analyse_task, compare_local_vs_cloud

prices = PriceTable()  # $0.50/GPU-hour - a stated assumption, see below
result = analyse_task(
    [StepUsage("fetch", 600.0), StepUsage("analyse", 1200.0)],
    prices, tasks_run=4, tasks_succeeded=3,
)
result.total_usd                 # 0.25
result.cost_per_task             # 0.0625
result.cost_per_successful_task  # 0.0833… (None when nothing succeeded)
result.breakdown                 # per-step cost, so the expensive step is visible
compare_local_vs_cloud([StepUsage("call", 10.0, input_tokens=1_000_000,
                                   output_tokens=1_000_000)])
# {'local_usd': 0.001389, 'cloud_usd': 18.0, 'ratio_cloud_over_local': 12960.0, ...}
```

**Assumptions, stated plainly:**

- `$0.50/GPU-hour` (default) is a **rental-equivalent assumption**,
  not a measured price - the Spark is owned hardware, there is no
  invoice. Change it with `PriceTable(gpu_hour_usd=...)` and every
  derived figure moves with it; the rate is printed in every cost
  report.
- The cloud comparison prices tokens at **$3.00 / 1M input tokens and
  $15.00 / 1M output tokens** (defaults, configurable). Those are
  **labelled estimates** - typical hosted-API pricing at the time of
  writing, not a quote. Local tasks in this series make zero model
  calls, so their cloud figure is $0.00; the comparison only bites
  for tasks that actually call a model.
- `token_usd` on a `TaskCost` is the hosted-API price of the same
  tokens, reported alongside the local total (which is compute only)
  so a reader can see what the tokens *would* have cost.

### Reproducible benchmarks - `teardown/bench.py`

```python
from teardown import Benchmark, BenchmarkTask, TaskResult, run_benchmark, canonical_report_json

bench = Benchmark("smoke", [
    BenchmarkTask("t1", "valid ADR validates",
                  lambda: TaskResult(True, 1.0, 0.0, "0 problems")),
], seed=12)
report = run_benchmark(bench)
print(canonical_report_json(report))   # deterministic: same inputs -> byte-identical
```

Reproducibility rules: tasks run in seeded order; the report carries
no timestamps and no absolute paths; durations and costs come from
the task functions. A task returning fixed values is
bit-reproducible; a task measuring real wall time reproduces in
*verdict* (pass/fail) while its duration fields vary - the report
says so. A task passes when `result.passed == expected`, so expected
failures are first-class.

### Diagrams - `teardown/diagram.py`

```python
from teardown import Topology, Node, Edge, render_mermaid, render_ascii

topo = Topology("p5-swarm", kind="flowchart", nodes=[
    Node("research", "Research", role="Researcher"),
    Node("code", "Write code", role="Coder"),
], edges=[Edge("research", "code")])
print(render_mermaid(topo))   # flowchart TD ... / stateDiagram-v2 for kind="state"
print(render_ascii(topo))     # plain-text listing
```

Edges must reference declared nodes (in `state` diagrams `*` means
`[*]`); duplicate ids, unknown nodes, and bad kinds raise
`DiagramError` at generation time. If the topology changes,
re-running the generator updates every diagram - a diagram can never
silently disagree with the code it describes.

## The teardowns

`teardowns/01-…md` … `teardowns/11-…md`, one per project, each with:

- an ADR (the project's key architectural decision),
- a topology/state-machine diagram (generated Mermaid),
- a cost-per-task analysis - **measured** full-suite wall time,
  priced at the $0.50/GPU-hour assumption, plus a per-test figure
  and a clearly labelled per-task estimate,
- a reproducible-benchmark section (the project's own test command
  and demo),
- v1 limits, and a verdict.

Measured on the Spark 2026-11-20 (`python -m unittest discover -s tests`,
recorded in `demo/measured_timings.json`):

| # | Project | Tests | Suite wall |
|---|---------|-------|-----------|
| 1 | Durable Agent State Machine | 21 | 3.8s |
| 2 | Raw MCP Tool Server | 78 | 1.6s |
| 3 | Computer-Use GUI Agent | 57 | 8.5s |
| 4 | 3-Tier Memory Engine | 49 | 0.9s |
| 5 | Typed Multi-Agent Swarm | 72 | 0.1s |
| 6 | Sandboxed Code Executor | 44 | 4.9s |
| 7 | Inter-Agent Sanitization Proxy | 83 | 0.1s |
| 8 | Async HITL Gate | 41 | 0.2s |
| 9 | Self-Healing ReAct Loop | 46 | 4.6s |
| 10 | Trajectory Eval CI Gate | 73 | 0.4s |
| 11 | API-to-Browser Fallback Router | 60 | 11.7s |

All eleven suites passed when measured (624 tests total). The
teardowns were verified against each project's README and tests; no
numbers in them are invented - the only figures are the measured
suite timings and the estimates explicitly derived from them.

## Run the demo

```bash
python demo/teardown_demo.py   # writes demo/evidence.txt
```

Proves all four toolkit pieces with observed evidence: a valid ADR
(validates clean) and a deliberately broken one (rejected with 8
listed problems); a cost analysis on a real measured run (three of
the Durable Agent State Machine's test modules, timed live); a deterministic benchmark run
twice with byte-identical canonical reports (matching sha256); a
generated Mermaid diagram for the the Typed Multi-Agent Swarm topology.

## Run the tests

```bash
python -m unittest discover -s tests -v
```

46 tests: ADR validation (valid passes, each missing/invalid field
caught, dangling links caught); cost arithmetic (exact known-input
costs, per-task/per-success figures, local-vs-cloud comparison);
benchmark reproducibility (same inputs twice → identical report);
diagram generation (declared topology → expected Mermaid nodes/edges,
invalid topologies rejected).

## Regenerate the teardowns

```bash
python demo/generate_teardowns.py   # re-renders teardowns/ from demo/measured_timings.json
```

## Layout

```
teardown/
    __init__.py     # public API
    errors.py       # TeardownError, AdrValidationError, DiagramError, CostError
    adr.py          # ADR, template, render, validate
    cost.py         # PriceTable, StepUsage, TaskCost, analyse_task, compare_local_vs_cloud
    bench.py        # Benchmark, BenchmarkTask, TaskResult, run_benchmark, canonical_report_json
    diagram.py      # Topology, Node, Edge, render_mermaid, render_ascii
demo/
    teardown_demo.py       # live proof; transcript in evidence.txt
    generate_teardowns.py  # renders teardowns/ from declared data + measured timings
    measured_timings.json  # full-suite wall times, measured on the Spark 2026-11-20
    evidence.txt           # transcript of the last verified demo run
teardowns/
    01-durable-agent-state-machine.md ... 11-api-to-browser-fallback-router.md
tests/
    test_adr.py test_cost.py test_bench.py test_diagram.py
```

## What it is not (v1 limits)

- **The cost model prices compute time, not hardware.** It does not
  amortise the Spark's purchase price, power, or wear, and it does
  not measure energy. The $/GPU-hour rate is an assumption you can
  (and should) argue with - that is why it is a parameter, not a
  constant buried in code.
- **Cloud figures are estimates**, not quotes, and only meaningful
  for tasks that actually call a hosted model. Nothing in this series does.
- **Per-task costs are estimates derived from suite rates**, except
  where a teardown says a figure was measured directly. The measured
  anchor is always the full test suite.
- **Diagrams are structural, not behavioural**: they show the
  topology (nodes, edges, roles), not timing, data shapes, or failure
  probabilities.
- **Teardowns describe v1 of each project** as built on 2026-11-20.
  If a project changes, re-run the generator - the ADR links are
  re-validated and the cost anchor should be re-measured.
