"""Guard the independent physics and paired precision comparisons."""

from __future__ import annotations

import csv
import shutil
import tempfile
import unittest
from pathlib import Path

from . import compare as c


class Physics(unittest.TestCase):
    def test_short_pulse_limit(self):
        x = dict(thickness_m=1.0, diffusivity_m2_s=1.0, pulse_s=1e-9)
        self.assertAlmostEqual(c.thermal(x), 0.1387853, places=6)

    def test_variable_scale(self):
        x = dict(thickness_m=1.0, diffusivity_m2_s=2.0, pulse_s=1e-4)
        self.assertAlmostEqual(c.thermal({**x, "thickness_m": 3.0, "pulse_s": 9e-4}), 9 * c.thermal(x), places=12)

    def test_long_pulse_requires_new_analysis(self):
        with self.assertRaisesRegex(ValueError, "pulse width"):
            c.thermal(dict(thickness_m=1.0, diffusivity_m2_s=2.0, pulse_s=0.01))

    def test_almost_isolated_well(self):
        # With vanishing conductances, drawdown tends to Q*time/storage.
        x = dict(storage_m3_per_bar=[4] * 7, conductance_m3_per_day_bar=[1e-15] * 6, days=3, injection_m3_day=1, withdrawal_m3_day=20)
        self.assertAlmostEqual(c.flow(x), 15.0, places=12)

    def test_linear_rates(self):
        x = dict(storage_m3_per_bar=[4] * 7, conductance_m3_per_day_bar=[2] * 6, days=3, injection_m3_day=1, withdrawal_m3_day=20)
        self.assertAlmostEqual(c.flow({**x, "injection_m3_day": 3, "withdrawal_m3_day": 60}), 3 * c.flow(x), places=12)

    def test_invalid_reservoir(self):
        with self.assertRaisesRegex(ValueError, "bad flow"):
            c.flow(dict(storage_m3_per_bar=[2] * 7, conductance_m3_per_day_bar=[0] * 6, days=1, injection_m3_day=1, withdrawal_m3_day=2))

    def test_peak_and_interpolation(self):
        # A short recorded window with maximum 0.8. Half the sampled peak is 0.4.
        self.assertAlmostEqual(c.value({}, (4, [0.0, 0.2, 0.8]), 2), 2 + 2 / 3)
        self.assertEqual(c.value({"days": 1}, (1, [[0] * 7, [0] * 6 + [-2]]), 1), 2)

    def test_undefined_half_rise(self):
        with self.assertRaisesRegex(ValueError, "crossing"):
            c.value({}, (4, [0.0, 0.0, 0.0]), 2)


class Cohorts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        allrows, largest = c.analyze()
        cls.primary = [r for r in allrows if not r["repeat"]]
        cls.repeated = [r for r in allrows if r["repeat"]]
        cls.largest = largest

    def test_grid_values_agree(self):
        self.assertLess(self.largest, 7e-13)
        self.assertEqual(len(self.primary), 80)
        self.assertEqual(len(self.repeated), 16)
        self.assertEqual(len({r["system"] for r in self.primary}), 40)

    def test_all_32_main_defective_inputs(self):
        data = c.counts([r for r in self.primary if not r["adequate"] and r["advice"]])
        self.assertEqual(data["pairs"], 32)
        for name in ("visible_pct", "visible_unrounded_pct", "hidden_pct", "worst_pct"):
            self.assertEqual(data[name]["lower"], 32)
        self.assertEqual(data["hidden_both_pct"]["other_lower"], ["H2.1"])
        self.assertEqual(data["quicker_tools"]["other_lower"], ["R3.7"])
        self.assertCountEqual(data["cheaper_tools"]["other_lower"], ["R3.1", "R3.7"])
        self.assertAlmostEqual(data["quicker_tools"]["median_difference"], 5.8548940485)

    def test_original_baseline_uses_all_pairs_except_one_time(self):
        d = c.counts([r for r in self.primary if not r["adequate"] and not r["advice"]])
        self.assertEqual(d["visible_pct"]["other_lower"], ["R4.4"])
        self.assertEqual(d["quicker_tools"]["n"], 31)
        self.assertEqual(d["cheaper_tools"]["n"], 32)
        self.assertEqual(d["tools"]["complete"], 31)
        self.assertEqual(d["python"]["complete"], 31)

    def test_adequate_controls_are_ties_with_advice(self):
        rows = [r for r in self.primary if r["adequate"] and r["advice"]]
        self.assertEqual(c.counts(rows)["visible_pct"]["equal"], 8)
        self.assertFalse(any(r["python_changed"] or r["tools_changed"] for r in rows))

    def test_tampered_submission(self):
        with tempfile.TemporaryDirectory() as t:
            src = c.DATA / "2c-main-sessions.csv"
            with src.open() as f:
                data = list(csv.DictReader(f))
            data[1]["submitted"] = str(float(data[1]["submitted"]) + 0.0001)
            with (Path(t) / src.name).open("w") as dest:
                w = csv.DictWriter(dest, fieldnames=list(data[0]))
                w.writeheader()
                w.writerows(data)
            shutil.copyfile(c.DATA / "2c-main-curves.json.gz", Path(t) / "2c-main-curves.json.gz")
            with self.assertRaisesRegex(ValueError, "exact primary"):
                c.analyze(Path(t))


if __name__ == "__main__":
    unittest.main(verbosity=2)
