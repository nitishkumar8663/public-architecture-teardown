"""Reproducible benchmarks.

A benchmark is a list of tasks with expected outcomes. Running it
produces a report that is a pure function of its inputs: the same
benchmark, the same task functions, the same seed produce the
byte-identical report. That is the whole point - a reader can re-run
``python demo/teardown_demo.py`` (or any project's own test command)
and get the same verdicts, and can diff two reports to see exactly
what changed.

How reproducibility is kept:

- Tasks run in a seeded order (``random.Random(seed).shuffle``), so
  ordering is deterministic without depending on dict or filesystem
  order.
- The report carries no wall-clock timestamps and no absolute paths:
  only the benchmark name, the seed, per-task results (id, name,
  expected, passed, duration_ms, cost_usd, detail) and the totals.
- Durations and costs come from the task functions themselves. A task
  whose function returns fixed values is bit-reproducible; a task
  that measures real wall time is reproducible in *verdict* (pass/fail
  and expected outcome) but its duration fields will vary run to run
 - the report says so. Tests use fixed-value tasks, so they assert
  byte-identical reports.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field


@dataclass
class TaskResult:
    """What one benchmark task returned."""

    passed: bool
    duration_ms: float = 0.0
    cost_usd: float = 0.0
    detail: str = ""

    def to_dict(self):
        return {
            "passed": self.passed,
            "duration_ms": self.duration_ms,
            "cost_usd": round(self.cost_usd, 6),
            "detail": self.detail,
        }


@dataclass
class BenchmarkTask:
    """One task in a benchmark.

    ``run_fn`` is a zero-argument callable returning a
    :class:`TaskResult` (or a ``(passed, duration_ms)`` tuple, or a
    plain bool). ``expected`` is the outcome the benchmark expects:
    a task passes the benchmark when ``result.passed == expected``.
    """

    id: str
    name: str
    run_fn: object = None
    expected: bool = True

    def run(self):
        raw = self.run_fn()
        if isinstance(raw, TaskResult):
            return raw
        if isinstance(raw, tuple):
            passed, duration_ms = raw[0], raw[1]
            return TaskResult(passed=bool(passed), duration_ms=float(duration_ms))
        return TaskResult(passed=bool(raw))


@dataclass
class Benchmark:
    """A named, seeded list of tasks with expected outcomes."""

    name: str
    tasks: list = field(default_factory=list)
    seed: int = 0

    def ordered_tasks(self):
        tasks = list(self.tasks)
        random.Random(self.seed).shuffle(tasks)
        return tasks


def run_benchmark(benchmark):
    """Run a benchmark and return its report (a plain dict).

    The report is deterministic for deterministic task functions:
    no timestamps, no absolute paths, tasks in seeded order, keys
    sorted on serialisation (see :func:`canonical_report_json`).
    """
    results = []
    for task in benchmark.ordered_tasks():
        result = task.run()
        results.append(
            {
                "id": task.id,
                "name": task.name,
                "expected": task.expected,
                "benchmark_pass": result.passed == task.expected,
                **result.to_dict(),
            }
        )
    passed = sum(1 for r in results if r["benchmark_pass"])
    total_duration = sum(r["duration_ms"] for r in results)
    total_cost = sum(r["cost_usd"] for r in results)
    return {
        "benchmark": benchmark.name,
        "seed": benchmark.seed,
        "tasks_run": len(results),
        "tasks_passed": passed,
        "tasks_failed": len(results) - passed,
        "pass_rate": (passed / len(results)) if results else None,
        "total_duration_ms": total_duration,
        "total_cost_usd": round(total_cost, 6),
        "results": results,
    }


def canonical_report_json(report):
    """Serialise a report deterministically (sorted keys, indent 2).

    Two runs of the same benchmark with the same task functions
    produce byte-identical output from this function.
    """
    return json.dumps(report, indent=2, sort_keys=True) + "\n"


def render_report_text(report):
    """Human-readable one-page rendering of a report."""
    lines = [
        f"Benchmark: {report['benchmark']} (seed {report['seed']})",
        f"Tasks: {report['tasks_run']} run, "
        f"{report['tasks_passed']} passed, {report['tasks_failed']} failed",
    ]
    if report["pass_rate"] is not None:
        lines.append(f"Pass rate: {report['pass_rate']:.0%}")
    lines.append(
        f"Total duration: {report['total_duration_ms']} ms; "
        f"total cost: ${report['total_cost_usd']:.6f}"
    )
    for r in report["results"]:
        verdict = "PASS" if r["benchmark_pass"] else "FAIL"
        lines.append(
            f"  [{verdict}] {r['id']} {r['name']} "
            f"({r['duration_ms']} ms, ${r['cost_usd']:.6f})"
            + (f" - {r['detail']}" if r["detail"] else "")
        )
    return "\n".join(lines) + "\n"
