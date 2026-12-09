"""budget-optimizer.py must really maximise the projected revenue it reports."""
from __future__ import annotations

import random
import unittest

from _helpers import import_script, run_json

bo = import_script("budget-optimizer.py", module_name="budget_optimizer_under_test")

CHANNELS = [
    {"name": "Search", "spend": 4000, "conversions": 160, "revenue": 16000},
    {"name": "Social", "spend": 3000, "conversions": 60, "revenue": 6000},
    {"name": "Email", "spend": 500, "conversions": 50, "revenue": 7000},
]


def total_revenue(channels, alloc):
    return sum(bo.projected_revenue(c["revenue"], c["spend"], x) for c, x in zip(channels, alloc))


class TestOptimum(unittest.TestCase):
    def test_beats_random_allocations_and_keeps_the_budget(self):
        rng = random.Random(7)
        for _ in range(150):
            n = rng.randint(1, 5)
            ch = [{"name": str(i), "spend": rng.uniform(10, 5000), "conversions": 1,
                   "revenue": rng.uniform(10, 20000)} for i in range(n)]
            budget, floor, pct = rng.uniform(1000, 20000), rng.choice([0, 50, 200]), rng.choice([0, 10, 25])
            alloc, test = bo.optimise(ch, budget, floor, pct)
            pool = budget - test
            self.assertAlmostEqual(sum(alloc), pool, delta=0.02)
            if floor * n > pool:
                continue
            self.assertTrue(all(a >= floor - 0.01 for a in alloc))
            best = total_revenue(ch, alloc)
            for _ in range(30):
                w = [rng.random() for _ in ch]
                spread = pool - floor * n
                other = [floor + spread * x / sum(w) for x in w]
                self.assertLessEqual(total_revenue(ch, other), best * (1 + 1e-5) + 0.05)

    def test_allocation_follows_revenue_squared_over_spend_not_roas(self):
        a = {"name": "a", "spend": 1000, "conversions": 1, "revenue": 4000}    # ROAS 4, r^2/s = 16000
        b = {"name": "b", "spend": 100, "conversions": 1, "revenue": 500}      # ROAS 5, r^2/s = 2500
        alloc, _ = bo.optimise([a, b], 1000, 0, 0)
        self.assertGreater(alloc[0], alloc[1])           # old ROAS-proportional rule favoured b

    def test_zero_signal_channels_get_only_the_minimum(self):
        ch = [{"name": "live", "spend": 100, "conversions": 1, "revenue": 500},
              {"name": "dead", "spend": 0, "conversions": 0, "revenue": 0}]
        alloc, _ = bo.optimise(ch, 1000, 50, 0)
        self.assertEqual(alloc[1], 50)
        self.assertAlmostEqual(sum(alloc), 1000, delta=0.01)

    def test_all_channels_without_signal_split_evenly(self):
        ch = [{"name": "x", "spend": 0, "conversions": 0, "revenue": 0}] * 2
        alloc, _ = bo.optimise(ch, 1000, 0, 0)
        self.assertEqual(alloc, [500.0, 500.0])

    def test_large_extrapolation_is_flagged(self):
        import json
        data, code = run_json("budget-optimizer.py", "--channels", json.dumps(CHANNELS), "--total-budget", "7500")
        self.assertEqual(code, 0)
        self.assertTrue(any("Email" in w for w in data["warnings"]))
        self.assertIn("model_note", data)


if __name__ == "__main__":
    unittest.main()
