"""Tests for the cost model: exact arithmetic, breakdowns, comparison."""

import unittest

from teardown.cost import (
    PriceTable,
    StepUsage,
    analyse_task,
    compare_local_vs_cloud,
)
from teardown.errors import CostError


class TestCostArithmetic(unittest.TestCase):
    def test_one_gpu_hour_is_the_rate(self):
        # 3600 s at $0.50/GPU-hour = exactly $0.50.
        result = analyse_task([StepUsage("run", 3600.0)])
        self.assertAlmostEqual(result.total_usd, 0.50, places=6)
        self.assertAlmostEqual(result.compute_usd, 0.50, places=6)

    def test_half_hour(self):
        result = analyse_task([StepUsage("run", 1800.0)])
        self.assertAlmostEqual(result.total_usd, 0.25, places=6)

    def test_custom_rate(self):
        prices = PriceTable(gpu_hour_usd=2.00)
        result = analyse_task([StepUsage("run", 900.0)], prices)
        self.assertAlmostEqual(result.total_usd, 0.50, places=6)

    def test_zero_wall_time_is_zero(self):
        result = analyse_task([StepUsage("run", 0.0)])
        self.assertEqual(result.total_usd, 0.0)

    def test_breakdown_sums_to_total(self):
        steps = [StepUsage("fetch", 600.0), StepUsage("analyse", 1200.0)]
        result = analyse_task(steps)
        self.assertAlmostEqual(
            sum(b["usd"] for b in result.breakdown), result.total_usd, places=9
        )
        self.assertEqual([b["step"] for b in result.breakdown], ["fetch", "analyse"])
        self.assertAlmostEqual(result.breakdown[0]["usd"], 600 / 3600 * 0.50, places=9)

    def test_cost_per_task_and_per_success(self):
        # $0.50 over 4 runs, 2 succeeded.
        result = analyse_task(
            [StepUsage("run", 3600.0)], tasks_run=4, tasks_succeeded=2
        )
        self.assertAlmostEqual(result.cost_per_task, 0.125, places=6)
        self.assertAlmostEqual(result.cost_per_successful_task, 0.25, places=6)

    def test_cost_per_success_none_when_nothing_succeeded(self):
        result = analyse_task(
            [StepUsage("run", 3600.0)], tasks_run=2, tasks_succeeded=0
        )
        self.assertIsNone(result.cost_per_successful_task)
        self.assertAlmostEqual(result.cost_per_task, 0.25, places=6)

    def test_token_reference_price(self):
        # 1M input + 1M output tokens at the default estimate rates:
        # $3.00 + $15.00 = $18.00, reported as token_usd (hosted price).
        result = analyse_task(
            [StepUsage("call", 0.0, input_tokens=1_000_000,
                       output_tokens=1_000_000)]
        )
        self.assertAlmostEqual(result.token_usd, 18.00, places=6)
        # Local total stays the compute cost ($0 here): local models
        # bill no per-token price.
        self.assertEqual(result.total_usd, 0.0)

    def test_to_dict_round_numbers(self):
        result = analyse_task([StepUsage("run", 3600.0)])
        d = result.to_dict()
        self.assertEqual(d["total_usd"], 0.5)
        self.assertEqual(d["cost_per_task"], 0.5)


class TestCostValidation(unittest.TestCase):
    def test_negative_wall_time_rejected(self):
        with self.assertRaises(CostError):
            StepUsage("run", -1.0)

    def test_negative_tokens_rejected(self):
        with self.assertRaises(CostError):
            StepUsage("run", 1.0, input_tokens=-5)

    def test_negative_rate_rejected(self):
        with self.assertRaises(CostError):
            PriceTable(gpu_hour_usd=-1.0)

    def test_more_successes_than_runs_rejected(self):
        with self.assertRaises(CostError):
            analyse_task([StepUsage("run", 1.0)], tasks_run=1, tasks_succeeded=2)


class TestLocalVsCloud(unittest.TestCase):
    def test_local_only_task_cloud_is_zero(self):
        out = compare_local_vs_cloud([StepUsage("run", 3600.0)])
        self.assertEqual(out["local_usd"], 0.5)
        self.assertEqual(out["cloud_usd"], 0.0)
        self.assertEqual(out["cloud_minus_local_usd"], -0.5)
        self.assertEqual(out["ratio_cloud_over_local"], 0.0)
        self.assertIn("estimate", out["note"])

    def test_token_heavy_task_cloud_dominates(self):
        # 10s local ($0.001389) vs 1M in + 1M out tokens hosted ($18).
        out = compare_local_vs_cloud(
            [StepUsage("call", 10.0, input_tokens=1_000_000,
                       output_tokens=1_000_000)]
        )
        self.assertAlmostEqual(out["cloud_usd"], 18.0, places=6)
        self.assertAlmostEqual(out["local_usd"], 10 / 3600 * 0.50, places=6)
        self.assertGreater(out["ratio_cloud_over_local"], 1000)

    def test_zero_local_cost_ratio_is_none(self):
        out = compare_local_vs_cloud([StepUsage("call", 0.0)])
        self.assertIsNone(out["ratio_cloud_over_local"])


if __name__ == "__main__":
    unittest.main()
