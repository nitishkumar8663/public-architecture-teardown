"""Public Architecture Teardown toolkit.

Stdlib-only Python. Four pieces, one per job in the teardown spec:

- ``adr`` - Architecture Decision Records: template, render, validate.
- ``cost`` - cost-per-task analysis over measured resource usage.
- ``bench`` - reproducible benchmarks: same inputs -> same report.
- ``diagram`` - state-machine / topology diagrams generated from a
  declared topology (Mermaid source and ASCII), never hand-drawn.
"""

from .adr import (
    ADR,
    ADR_STATUSES,
    adr_template,
    render_adr,
    validate_adr,
)
from .cost import (
    PriceTable,
    StepUsage,
    TaskCost,
    analyse_task,
    compare_local_vs_cloud,
)
from .bench import (
    Benchmark,
    BenchmarkTask,
    TaskResult,
    canonical_report_json,
    render_report_text,
    run_benchmark,
)
from .diagram import (
    Edge,
    Node,
    Topology,
    render_ascii,
    render_mermaid,
)

__all__ = [
    "ADR",
    "ADR_STATUSES",
    "adr_template",
    "render_adr",
    "validate_adr",
    "PriceTable",
    "StepUsage",
    "TaskCost",
    "analyse_task",
    "compare_local_vs_cloud",
    "Benchmark",
    "BenchmarkTask",
    "TaskResult",
    "canonical_report_json",
    "render_report_text",
    "run_benchmark",
    "Edge",
    "Node",
    "Topology",
    "render_ascii",
    "render_mermaid",
]

__version__ = "0.1.0"
