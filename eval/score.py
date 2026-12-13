"""Score the frozen Public Architecture Teardown eval set (100 cases).

Usage, from this directory (or via evalkit ci):
    python3 score.py --split dev|holdout|all

Exit 0 only when every case in the split passes. Every case drives the
real code in-process (teardown package, demo/generate_teardowns.py,
demo/teardown_demo.py via a subprocess): no live browser, no external
network, no model calls.

Results are written to runs/results-<UTC stamp>.json, never edited.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
PROJECT_DIR = EVAL_DIR.parent
sys.path.insert(0, str(PROJECT_DIR))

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
    adr_template,
    analyse_task,
    canonical_report_json,
    compare_local_vs_cloud,
    render_adr,
    render_ascii,
    render_mermaid,
    render_report_text,
    run_benchmark,
    validate_adr,
)
from teardown.errors import (  # noqa: E402
    AdrValidationError,
    CostError,
    DiagramError,
)

TIMEOUT_S = 300


def load_set():
    with open(EVAL_DIR / "eval_set.json") as fh:
        return json.load(fh)["cases"]


# ---------------------------------------------------------------- compare
def _approx_equal(got, exp, tol=1e-9):
    if isinstance(exp, float) or isinstance(got, float):
        if got is None or exp is None:
            return got is exp
        try:
            return math.isclose(float(got), float(exp), rel_tol=0.0, abs_tol=tol)
        except (TypeError, ValueError):
            return False
    if isinstance(exp, dict) and isinstance(got, dict):
        return (set(got) == set(exp)
                and all(_approx_equal(got[k], exp[k], tol) for k in exp))
    if isinstance(exp, list) and isinstance(got, list):
        return (len(got) == len(exp)
                and all(_approx_equal(g, e, tol) for g, e in zip(got, exp)))
    return got == exp


def _compare(got, exp):
    if _approx_equal(got, exp):
        return []
    return [f"{got!r} != {exp!r}"]


def _subset_compare(got, exp):
    """Compare only the keys the case expects; *_contains is a substring."""
    problems = []
    for key, want in exp.items():
        if key.endswith("_contains"):
            base = key[: -len("_contains")]
            actual = got.get(base) or ""
            if isinstance(want, list):
                for fragment in want:
                    if fragment not in actual:
                        problems.append(f"{base} does not contain {fragment!r}")
            elif want not in actual:
                problems.append(f"{base} {actual!r} does not contain {want!r}")
        elif key == "breakdown_steps":
            actual = [b["step"] for b in got.get("breakdown", [])]
            if actual != want:
                problems.append(f"breakdown steps {actual} != {want}")
        elif key == "breakdown_usd":
            actual = [b["usd"] for b in got.get("breakdown", [])]
            if not _approx_equal(actual, want):
                problems.append(f"breakdown usd {actual} != {want}")
        elif not _approx_equal(got.get(key), want):
            problems.append(f"{key} {got.get(key)!r} != {want!r}")
    return problems


def _contains_check(text, exp):
    problems = []
    for fragment in exp.get("contains", []):
        if fragment not in text:
            problems.append(f"output does not contain {fragment!r}")
    for fragment in exp.get("absent", []):
        if fragment in text:
            problems.append(f"output unexpectedly contains {fragment!r}")
    return problems


# ---------------------------------------------------------------- adr
def _adr_from_spec(spec):
    # Pass alternatives and links through uncoerced: a non-list value
    # must reach validate_adr, which reports it as not-a-list.
    return ADR(
        id=spec.get("id", ""), title=spec.get("title", ""),
        status=spec.get("status", ""), context=spec.get("context", ""),
        decision=spec.get("decision", ""),
        consequences=spec.get("consequences", ""),
        alternatives=spec["alternatives"] if "alternatives" in spec else [],
        links=spec["links"] if "links" in spec else [],
    )


def _base_dir(case):
    return PROJECT_DIR if case["input"].get("base") == "project" else None


def check_adr(case):
    inp, exp = case["input"], case["expected"]
    op = inp["op"]
    if op == "validate":
        problems = validate_adr(_adr_from_spec(inp["adr"]), base_dir=_base_dir(case))
        if "problems" in exp:
            return _compare(problems, exp["problems"])
        out = []
        if "problems_count_min" in exp and len(problems) < exp["problems_count_min"]:
            out.append(f"only {len(problems)} problems, expected at least "
                       f"{exp['problems_count_min']}: {problems}")
        for fragment in exp.get("problems_contains", []):
            if not any(fragment in p for p in problems):
                out.append(f"no problem mentions {fragment!r}: {problems}")
        return out
    if op == "validate_statuses":
        results = [validate_adr(_adr_from_spec({"id": "ADR-001", "title": "T",
                                                "status": s, "context": "c",
                                                "decision": "d", "consequences": "e",
                                                "alternatives": ["a"], "links": []}))
                   for s in inp["statuses"]]
        return _compare({"all_empty": all(r == [] for r in results)}, exp)
    if op == "validate_non_adr":
        return _compare(validate_adr(inp["value"]), exp["problems"])
    if op == "render":
        try:
            text = render_adr(_adr_from_spec(inp["adr"]), base_dir=_base_dir(case))
        except AdrValidationError as exc:
            return _compare({"error": "AdrValidationError"}, exp)
        return _contains_check(text, exp)
    if op == "template":
        text = adr_template(inp.get("adr_id", "ADR-001"),
                            inp.get("title", "Title of the decision"))
        return _contains_check(text, exp)
    if op == "roundtrip":
        adr = _adr_from_spec(inp["adr"])
        return _compare({"equal": ADR.from_dict(adr.to_dict()) == adr}, exp)
    return ["unknown adr op"]


# ---------------------------------------------------------------- cost
def _step_from_spec(spec):
    return StepUsage(
        spec["name"], spec["wall_seconds"],
        input_tokens=spec.get("input_tokens", 0),
        output_tokens=spec.get("output_tokens", 0),
        model_calls=spec.get("model_calls", 0),
        retries=spec.get("retries", 0))


def _prices_from_spec(spec):
    if not spec:
        return PriceTable()
    return PriceTable(
        gpu_hour_usd=spec.get("gpu_hour_usd", 0.50),
        cloud_input_per_million_usd=spec.get("cloud_input_per_million_usd", 3.00),
        cloud_output_per_million_usd=spec.get("cloud_output_per_million_usd", 15.00))


def _result_dict(result):
    return {
        "total_usd": result.total_usd, "compute_usd": result.compute_usd,
        "token_usd": result.token_usd, "breakdown": result.breakdown,
        "cost_per_task": result.cost_per_task,
        "cost_per_successful_task": result.cost_per_successful_task,
    }


def check_cost(case):
    inp, exp = case["input"], case["expected"]
    op = inp["op"]
    if op in ("analyse", "analyse_dict"):
        result = analyse_task(
            [_step_from_spec(s) for s in inp["steps"]],
            _prices_from_spec(inp.get("prices")),
            tasks_run=inp.get("tasks_run", 1),
            tasks_succeeded=inp.get("tasks_succeeded", 1))
        got = result.to_dict() if op == "analyse_dict" else _result_dict(result)
        return _subset_compare(got, exp)
    if op == "compare":
        out = compare_local_vs_cloud(
            [_step_from_spec(s) for s in inp["steps"]],
            _prices_from_spec(inp.get("prices")))
        return _subset_compare(out, exp)
    if op == "error":
        which = inp["which"]
        try:
            if which == "step":
                _step_from_spec(inp["step"])
            elif which == "prices":
                _prices_from_spec(inp["prices"])
            elif which == "analyse":
                analyse_task(
                    [_step_from_spec(s) for s in inp["steps"]],
                    tasks_run=inp.get("tasks_run", 1),
                    tasks_succeeded=inp.get("tasks_succeeded", 1))
            else:
                return [f"unknown error target {which!r}"]
        except CostError:
            return _compare({"error": "CostError"}, exp)
        return ["no CostError raised"]
    return ["unknown cost op"]


# ---------------------------------------------------------------- bench
def _task_from_spec(spec):
    fn = spec["fn"]
    if fn["kind"] == "result":
        run_fn = (lambda f=fn: TaskResult(f["passed"], f["duration_ms"],
                                         f["cost_usd"], f.get("detail", "")))
    elif fn["kind"] == "tuple":
        run_fn = (lambda f=fn: (f["passed"], f["duration_ms"]))
    elif fn["kind"] == "bool":
        run_fn = (lambda f=fn: bool(f["value"]))
    else:
        raise ValueError(f"unknown fn kind {fn['kind']!r}")
    return BenchmarkTask(spec["id"], spec["name"], run_fn,
                         expected=spec.get("expected", True))


def _bench_from_spec(inp):
    return Benchmark(inp.get("name", "bench"),
                     [_task_from_spec(t) for t in inp.get("tasks", [])],
                     seed=inp.get("seed", 0))


def _report_totals(report):
    return {
        "tasks_run": report["tasks_run"],
        "tasks_passed": report["tasks_passed"],
        "tasks_failed": report["tasks_failed"],
        "pass_rate": report["pass_rate"],
        "total_duration_ms": report["total_duration_ms"],
        "total_cost_usd": report["total_cost_usd"],
    }


def check_bench(case):
    inp, exp = case["input"], case["expected"]
    op = inp["op"]
    if op == "run":
        return _subset_compare(_report_totals(run_benchmark(_bench_from_spec(inp))), exp)
    if op == "repro":
        a = canonical_report_json(run_benchmark(_bench_from_spec(inp)))
        b = canonical_report_json(run_benchmark(_bench_from_spec(inp)))
        return _compare({"identical": a == b}, exp)
    if op == "text":
        return _contains_check(
            render_report_text(run_benchmark(_bench_from_spec(inp))), exp)
    if op == "canonical_sorted":
        text = canonical_report_json(run_benchmark(_bench_from_spec(inp)))
        again = json.dumps(json.loads(text), indent=2, sort_keys=True) + "\n"
        return _compare({"sorted_keys_roundtrip": text == again}, exp)
    if op == "no_banned":
        text = canonical_report_json(run_benchmark(_bench_from_spec(inp)))
        problems = []
        for banned in exp["absent"]:
            if banned in text:
                problems.append(f"report contains banned {banned!r}")
        return problems
    if op == "seed_field":
        bench = _bench_from_spec(inp)
        a = run_benchmark(bench)
        b = run_benchmark(_bench_from_spec(inp))
        got = {"seed": a["seed"],
               "identical": canonical_report_json(a) == canonical_report_json(b)}
        return _subset_compare(got, exp)
    if op == "seeds_totals":
        totals = []
        for seed in inp["seeds"]:
            spec = dict(inp, seed=seed)
            totals.append(_report_totals(run_benchmark(_bench_from_spec(spec))))
        return _compare({"totals_equal": totals[0] == totals[1]}, exp)
    if op == "taskresult_dict":
        spec = inp["result"]
        got = TaskResult(spec["passed"], spec["duration_ms"],
                         spec["cost_usd"], spec["detail"]).to_dict()
        return _compare(got, exp)
    if op == "order_repro":
        a = [r["id"] for r in run_benchmark(_bench_from_spec(inp))["results"]]
        b = [r["id"] for r in run_benchmark(_bench_from_spec(inp))["results"]]
        return _compare({"orders_equal": a == b}, exp)
    return ["unknown bench op"]


# ---------------------------------------------------------------- diagram
def _topo_from_spec(spec):
    return Topology(
        spec["name"], kind=spec.get("kind", "flowchart"),
        nodes=[Node(n["id"], n.get("label", ""), n.get("role", ""))
               for n in spec.get("nodes", [])],
        edges=[Edge(e["source"], e["target"], e.get("label", ""))
               for e in spec.get("edges", [])])


def check_diagram(case):
    inp, exp = case["input"], case["expected"]
    topo = _topo_from_spec(inp["topology"])
    if inp["op"] == "validate":
        return _compare(topo.validate(), exp["problems"])
    try:
        text = render_mermaid(topo) if inp["op"] == "mermaid" else render_ascii(topo)
    except DiagramError:
        return _compare({"error": "DiagramError"}, exp)
    return _contains_check(text, exp)


# ---------------------------------------------------------------- regen
def _load_generator():
    path = PROJECT_DIR / "demo" / "generate_teardowns.py"
    spec = importlib.util.spec_from_file_location("gen_teardowns", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _teardown_files():
    return sorted((PROJECT_DIR / "teardowns").glob("*.md"))


def _run_demo():
    proc = subprocess.run(
        [sys.executable, "demo/teardown_demo.py"],
        cwd=str(PROJECT_DIR), capture_output=True, text=True,
        timeout=TIMEOUT_S)
    evidence = PROJECT_DIR / "demo" / "evidence.txt"
    text = evidence.read_text() if evidence.exists() else ""
    return proc.returncode, text


def check_regen(case):
    inp, exp = case["input"], case["expected"]
    op = inp["op"]
    if op == "regen_bytes":
        gen = _load_generator()
        timings = gen.load_timings()
        mismatched = []
        for entry in gen.TEARDOWNS:
            timing = timings[entry["dir"]]
            rendered = gen.render_teardown(entry, timing)
            slug = entry["dir"][len("project-%02d-" % entry["num"]):]
            path = PROJECT_DIR / "teardowns" / ("%02d-%s.md" % (entry["num"], slug))
            if not path.exists() or path.read_text() != rendered:
                mismatched.append(path.name)
        return _compare({"mismatched_files": mismatched}, exp)
    if op == "timings_match_readme":
        timings = json.loads((PROJECT_DIR / "demo" / "measured_timings.json").read_text())
        rows = []
        for line in (PROJECT_DIR / "README.md").read_text().splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 4 and cells[0].isdigit():
                rows.append((int(cells[0]), int(cells[2]), float(cells[3].rstrip("s"))))
        mismatches = []
        dirs = sorted(timings)
        if len(rows) != len(dirs):
            mismatches.append("row count %d != timing count %d" % (len(rows), len(dirs)))
        for (num, tests, wall), dirname in zip(rows, dirs):
            timing = timings[dirname]
            if timing["tests_expected"] != tests or timing["tests_ran"] != tests:
                mismatches.append("%s tests %s != README %d" % (dirname, timing, tests))
            if abs(round(timing["wall_seconds"], 1) - wall) > 1e-9:
                mismatches.append("%s wall %s != README %s" % (dirname, timing["wall_seconds"], wall))
        total = sum(t["tests_expected"] for t in timings.values())
        return _compare({"mismatches": mismatches, "total_tests": total}, exp)
    if op == "teardown_sections":
        sections = ["## ADR", "## Cost per task", "## Topology",
                    "## Reproducible benchmark", "## Verdict"]
        missing = [p.name for p in _teardown_files()
                   if any(s not in p.read_text() for s in sections)]
        return _compare({"files_missing": missing}, exp)
    if op == "demo":
        code, text = _run_demo()
        problems = []
        if code != exp["exit_code"]:
            problems.append("exit_code %s != %s" % (code, exp["exit_code"]))
        problems += _contains_check(text, {"contains": exp["evidence_contains"]})
        return problems
    if op == "demo_repro":
        code, text = _run_demo()
        hashes = re.findall(r"canonical sha256\[:16\]: ([0-9a-f]{16})", text)
        got = {"exit_code": code,
               "hashes_equal": len(hashes) == 2 and hashes[0] == hashes[1]}
        core = {k: v for k, v in exp.items() if k != "evidence_contains"}
        problems = _subset_compare(got, core)
        problems += _contains_check(text, {"contains": exp["evidence_contains"]})
        return problems
    if op == "cost_anchor":
        text = (PROJECT_DIR / "teardowns" / inp["file"]).read_text()
        return _contains_check(text, {"contains": exp["contains"]})
    if op == "mermaid_all":
        missing = []
        for path in _teardown_files():
            text = path.read_text()
            if "```mermaid" not in text or ("flowchart TD" not in text
                                            and "stateDiagram-v2" not in text):
                missing.append(path.name)
        return _compare({"files_missing": missing}, exp)
    return ["unknown regen op"]


CHECKS = {"adr": check_adr, "cost": check_cost, "bench": check_bench,
          "diagram": check_diagram, "regen": check_regen}


def run_split(cases, split):
    selected = [c for c in cases if split == "all" or c["split"] == split]
    results = []
    for case in selected:
        try:
            problems = CHECKS[case["kind"]](case)
        except Exception as exc:  # noqa: BLE001 - a crashing case fails
            problems = ["scorer crashed: %s: %s" % (type(exc).__name__, exc)]
        ok = not problems
        results.append({"id": case["id"], "kind": case["kind"],
                        "split": case["split"], "ok": ok,
                        "problems": problems})
        print(("PASS " if ok else "FAIL ") + case["id"]
              + ("" if ok else ": " + "; ".join(problems)))
    passed = sum(1 for r in results if r["ok"])
    return results, passed, len(results)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["dev", "holdout", "all"],
                        default="all")
    args = parser.parse_args(argv)
    cases = load_set()
    results, passed, total = run_split(cases, args.split)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")
    runs_dir = EVAL_DIR / "runs"
    runs_dir.mkdir(exist_ok=True)
    out_path = runs_dir / ("results-%s.json" % stamp)
    out_path.write_text(json.dumps(
        {"split": args.split, "passed": passed, "total": total,
         "verdict": "GO" if passed == total else "NO-GO",
         "cases": results}, indent=2) + "\n")
    print("%s: %d/%d %s  (%s)" % (
        args.split, passed, total,
        "GO" if passed == total else "NO-GO", out_path.name))
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
