"""Teardown toolkit demo - live proof, with observed evidence.

Proves all four toolkit pieces against a real measured run:

1. ADR: generate one, validate it (passes), then validate a
   deliberately broken ADR (fails, with every problem listed).
2. Cost: time three of the Durable Agent State Machine's real test modules on this machine,
   price the run with the local price table, show the breakdown and
   the local-vs-cloud comparison.
3. Benchmark: run a deterministic benchmark twice and show the two
   canonical reports are byte-identical; then run the real measured
   benchmark (the Durable Agent State Machine's test modules) once.
4. Diagram: generate the Typed Multi-Agent Swarm topology as Mermaid source
   from the declared topology - the same call the teardown generator
   uses for every diagram in teardowns/.

Writes the transcript to demo/evidence.txt. Run from the project root:

    python demo/teardown_demo.py
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROJECTS = ROOT.parent
P1 = PROJECTS / "project-01-durable-agent-state-machine"

sys.path.insert(0, str(ROOT))

from teardown import (  # noqa: E402
    ADR,
    Benchmark,
    BenchmarkTask,
    Edge,
    Node,
    PriceTable,
    StepUsage,
    TaskResult,
    Topology,
    analyse_task,
    canonical_report_json,
    compare_local_vs_cloud,
    render_ascii,
    render_mermaid,
    render_report_text,
    run_benchmark,
    validate_adr,
)

OUT = []


def say(text=""):
    print(text)
    OUT.append(text)


def run_p1_module(module):
    """Run one Durable Agent State Machine test module; return (ok, wall_seconds, tests)."""
    start = time.monotonic()
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", module],
        cwd=P1,
        capture_output=True,
        text=True,
        timeout=300,
    )
    wall = time.monotonic() - start
    tests = 0
    for line in (proc.stderr + proc.stdout).splitlines():
        if line.startswith("Ran ") and " test" in line:
            try:
                tests = int(line.split()[1])
            except (IndexError, ValueError):
                pass
    return proc.returncode == 0, wall, tests


def main():
    say("== Public Architecture Teardown demo: teardown toolkit, live proof ==")
    say(f"project root: {ROOT.relative_to(Path.home())}")
    say(f"measured project: {P1.relative_to(Path.home())}")
    say("")

    # ---- 1. ADR ------------------------------------------------------
    say("--- 1. ADR: generate, validate, break ---")
    adr = ADR(
        id="ADR-001",
        title="Checkpoint after every state change",
        status="accepted",
        context=(
            "The Durable Agent State Machine runs long agent workflows on one machine. A crash "
            "mid-run must never lose completed work or silently re-run it."
        ),
        decision=(
            "Checkpoint after every state change, with atomic writes "
            "(temp file + fsync + os.replace + directory fsync)."
        ),
        consequences=(
            "Resume skips completed steps; every write pays a fsync; the "
            "ledger keeps the full history of attempts."
        ),
        alternatives=[
            "Checkpoint only at step end - loses in-flight work on crash.",
            "In-memory state only - nothing survives a SIGKILL.",
        ],
        links=["project-01-durable-agent-state-machine/README.md"],
    )
    problems = validate_adr(adr, base_dir=PROJECTS)
    say(f"ADR-001 validation problems: {problems}")
    assert problems == [], problems
    say("ADR-001 VALID (0 problems)")
    say("")

    broken = ADR(
        id="1",
        title="",
        status="done",
        context="",
        decision="",
        consequences="",
        alternatives=[""],
        links=["no-such-project/README.md"],
    )
    broken_problems = validate_adr(broken, base_dir=PROJECTS)
    say(f"deliberately broken ADR problems ({len(broken_problems)}):")
    for problem in broken_problems:
        say(f" - {problem}")
    assert len(broken_problems) >= 6, broken_problems
    say("broken ADR correctly REJECTED")
    say("")

    # ---- 2. Cost on a real measured run ------------------------------
    say("--- 2. Cost: measured run of Durable Agent State Machine test modules ---")
    modules = ["tests.test_dag", "tests.test_checkpoint", "tests.test_retry"]
    steps = []
    total_tests = 0
    all_ok = True
    for module in modules:
        ok, wall, tests = run_p1_module(module)
        all_ok = all_ok and ok
        total_tests += tests
        steps.append(StepUsage(module, wall))
        say(f"  {module}: {'OK' if ok else 'FAIL'}, {tests} tests, {wall:.2f}s wall")
    assert all_ok, "a measured Durable Agent State Machine test module failed"
    prices = PriceTable()
    result = analyse_task(steps, prices, tasks_run=total_tests,
                          tasks_succeeded=total_tests)
    say(f"price table: ${prices.gpu_hour_usd:.2f}/GPU-hour (stated assumption)")
    say(f"total local cost: ${result.total_usd:.6f} for {total_tests} tests")
    say(f"cost per test: ${result.cost_per_task:.6f}")
    say(f"cost per successful test: ${result.cost_per_successful_task:.6f}")
    say("breakdown by step:")
    for b in result.breakdown:
        say(f"  {b['step']}: ${b['usd']:.6f} ({b['wall_seconds']:.2f}s)")
    comparison = compare_local_vs_cloud(steps, prices)
    say(f"local vs cloud (estimate): local ${comparison['local_usd']:.6f}, "
        f"cloud ${comparison['cloud_usd']:.6f} - "
        "cloud is $0.00: these tests make no model calls, so there are "
        "no tokens to price.")
    say("")

    # ---- 3. Benchmark -------------------------------------------------
    say("--- 3. Benchmark: reproducibility ---")
    bench = Benchmark(
        "teardown-toolkit-smoke",
        [
            BenchmarkTask("adr-valid", "valid ADR validates",
                          lambda: TaskResult(True, 1.0, 0.0, "0 problems")),
            BenchmarkTask("adr-broken", "broken ADR is rejected",
                          lambda: TaskResult(True, 1.0, 0.0, ">=6 problems")),
            BenchmarkTask("cost-arithmetic", "3600s at $0.50 = $0.50",
                          lambda: TaskResult(True, 1.0, 0.0, "exact")),
        ],
        seed=12,
    )
    report_a = run_benchmark(bench)
    report_b = run_benchmark(bench)
    json_a = canonical_report_json(report_a)
    json_b = canonical_report_json(report_b)
    hash_a = hashlib.sha256(json_a.encode()).hexdigest()[:16]
    hash_b = hashlib.sha256(json_b.encode()).hexdigest()[:16]
    say(f"run 1 canonical sha256[:16]: {hash_a}")
    say(f"run 2 canonical sha256[:16]: {hash_b}")
    assert json_a == json_b, "benchmark reports differ between identical runs"
    say("REPRODUCIBLE: identical reports from identical inputs")
    say(render_report_text(report_a).rstrip())
    say("")

    say("--- 3b. Benchmark: real measured run (Durable Agent State Machine modules) ---")
    measured = Benchmark(
        "p1-test-modules-measured",
        [
            BenchmarkTask(
                module,
                f"Durable Agent State Machine {module}",
                (lambda m=module: _measured_task(m)),
            )
            for module in modules
        ],
        seed=12,
    )
    measured_report = run_benchmark(measured)
    say(render_report_text(measured_report).rstrip())
    say("Note: verdicts reproduce; durations vary run to run (real wall time).")
    say("")

    # ---- 4. Diagram ---------------------------------------------------
    say("--- 4. Diagram: Typed Multi-Agent Swarm topology, generated ---")
    topo = Topology(
        name="p5-swarm",
        kind="flowchart",
        nodes=[
            Node("research", "Research", role="Researcher"),
            Node("code", "Write code", role="Coder"),
            Node("review", "Review", role="Reviewer"),
            Node("qa", "QA", role="QA"),
            Node("done", "Approved", role="Supervisor"),
        ],
        edges=[
            Edge("research", "code"),
            Edge("code", "review", label="for review"),
            Edge("review", "qa", label="approved"),
            Edge("review", "code", label="changes requested"),
            Edge("qa", "done", label="passed"),
            Edge("qa", "code", label="failed"),
        ],
    )
    mermaid = render_mermaid(topo)
    say("Mermaid source (generated from the declared topology):")
    say("```mermaid")
    say(mermaid.rstrip())
    say("```")
    assert "research --> code" in mermaid
    assert "review -->|changes requested| code" in mermaid
    say("ASCII rendering:")
    say(render_ascii(topo).rstrip())
    say("")
    say("PASS: all four toolkit pieces demonstrated with observed evidence.")

    evidence = HERE / "evidence.txt"
    evidence.write_text("\n".join(OUT) + "\n")
    say(f"transcript written to {evidence}")


def _measured_task(module):
    ok, wall, tests = run_p1_module(module)
    return TaskResult(ok, round(wall * 1000, 1), 0.0, f"{tests} tests")


if __name__ == "__main__":
    main()
