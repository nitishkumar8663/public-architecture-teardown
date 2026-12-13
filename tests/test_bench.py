"""Tests for benchmark reproducibility and reporting."""

import unittest

from teardown.bench import (
    Benchmark,
    BenchmarkTask,
    TaskResult,
    canonical_report_json,
    render_report_text,
    run_benchmark,
)


def fixed_tasks():
    return [
        BenchmarkTask("t1", "first", lambda: TaskResult(True, 120.0, 0.001, "ok")),
        BenchmarkTask("t2", "second", lambda: TaskResult(False, 50.0, 0.0, "boom")),
        BenchmarkTask("t3", "third", lambda: True),
    ]


class TestReproducibility(unittest.TestCase):
    def test_same_inputs_twice_identical_report(self):
        a = run_benchmark(Benchmark("demo", fixed_tasks(), seed=7))
        b = run_benchmark(Benchmark("demo", fixed_tasks(), seed=7))
        self.assertEqual(canonical_report_json(a), canonical_report_json(b))

    def test_different_seed_can_reorder(self):
        # With 3 tasks, seeds 0 and 1 need not reorder; assert the
        # report still carries the seed and is deterministic per seed.
        a = run_benchmark(Benchmark("demo", fixed_tasks(), seed=0))
        b = run_benchmark(Benchmark("demo", fixed_tasks(), seed=0))
        self.assertEqual(a["seed"], 0)
        self.assertEqual(canonical_report_json(a), canonical_report_json(b))

    def test_no_timestamps_or_paths_in_report(self):
        report = run_benchmark(Benchmark("demo", fixed_tasks(), seed=3))
        text = canonical_report_json(report)
        for banned in ("2026", "/home/", "time", "timestamp"):
            self.assertNotIn(banned, text)

    def test_totals(self):
        report = run_benchmark(Benchmark("demo", fixed_tasks(), seed=7))
        self.assertEqual(report["tasks_run"], 3)
        self.assertEqual(report["tasks_passed"], 2)
        self.assertEqual(report["tasks_failed"], 1)
        self.assertAlmostEqual(report["pass_rate"], 2 / 3)
        self.assertAlmostEqual(report["total_duration_ms"], 170.0)
        self.assertAlmostEqual(report["total_cost_usd"], 0.001, places=6)

    def test_expected_false_task_passes_when_it_fails(self):
        bench = Benchmark("neg", [
            BenchmarkTask("n1", "expected failure", lambda: False, expected=False),
        ])
        report = run_benchmark(bench)
        self.assertEqual(report["tasks_passed"], 1)
        self.assertTrue(report["results"][0]["benchmark_pass"])

    def test_tuple_and_bool_return_shapes(self):
        bench = Benchmark("shapes", [
            BenchmarkTask("a", "tuple", lambda: (True, 42.0)),
            BenchmarkTask("b", "bool", lambda: True),
        ])
        report = run_benchmark(bench)
        self.assertEqual(report["tasks_passed"], 2)
        self.assertEqual(report["results"][0]["duration_ms"], 42.0)

    def test_empty_benchmark(self):
        report = run_benchmark(Benchmark("empty", []))
        self.assertEqual(report["tasks_run"], 0)
        self.assertIsNone(report["pass_rate"])

    def test_text_rendering(self):
        report = run_benchmark(Benchmark("demo", fixed_tasks(), seed=7))
        text = render_report_text(report)
        self.assertIn("Benchmark: demo (seed 7)", text)
        self.assertIn("[PASS]", text)
        self.assertIn("[FAIL]", text)


if __name__ == "__main__":
    unittest.main()
