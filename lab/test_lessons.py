"""Physics, alignment and invalid inputs for the numerical examples."""

import copy
import gzip
import json
import math
import unittest
from pathlib import Path

from . import lessons

ROOT = Path(__file__).resolve().parents[1]


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sessions = lessons.read("extension/data/2c-main-sessions.csv")
        cls.systems = lessons.system_labels()
        cls.rows, cls.groups = lessons.primary(cls.sessions, cls.systems)
        cls.actions = lessons.read("results/cases.csv")
        cls.design = lessons.judgment_inputs()

    def altered(self, case, arm, **updates):
        selected = self.rows[case][arm]
        return [dict(row, **updates) if row is selected else row for row in self.sessions]

    def test_denominators_exclude_repeats_and_group_on_the_system(self):
        self.assertEqual(len(self.sessions), 192)
        self.assertEqual(len(self.rows), 40)
        primary = [r for r in self.sessions if r["repeat"] == "0"]
        self.assertEqual(lessons.primary(primary, self.systems)[1], self.groups)
        self.assertEqual(sum(len(r) for r in self.groups["same"].values()), 92)
        self.assertEqual(sum("kept" not in r for r in self.groups["same"].values()), 21)
        self.assertEqual(sum(r.count("kept") for r in self.groups["same"].values()), 2)
        self.assertEqual({k for k, v in self.groups["same"].items() if "kept" in v}, {"R4.4", "R4.8"})
        self.assertEqual({k for k, v in self.groups["sound"].items() if "extra" in v}, {"H1.3"})
        self.assertEqual(len(self.groups["flip"]), 9)

    def test_duplicating_an_arm_cannot_supply_a_missing_replicate(self):
        row = self.rows["R2.2"]["python"]
        with self.assertRaisesRegex(ValueError, "duplicate session"):
            lessons.primary([*self.sessions, row], self.systems)
        with self.assertRaisesRegex(ValueError, "missing workflow"):
            lessons.primary([r for r in self.sessions if r is not row], self.systems)

    def test_all_workflows_have_to_receive_the_same_original_calculation(self):
        with self.assertRaisesRegex(ValueError, "unmatched"):
            lessons.primary(
                self.altered("H2.1", "tools", initial_hidden_digest="different"),
                self.systems,
            )

    def test_naming_an_action_is_insufficient_without_changed_output(self):
        digest = self.rows["R2.2"]["tools"]["initial_visible_digest"]
        with self.assertRaisesRegex(ValueError, "replacement not evidenced"):
            lessons.primary(self.altered("R2.2", "tools", last_visible_digest=digest), self.systems)

    def test_correct_verdict_with_a_different_measurement_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "copied measurement"):
            lessons.primary(self.altered("R2.2", "tools_advice", submitted="13.55"), self.systems)

    def test_unsupported_or_needless_action_cannot_be_counted_as_a_recovery(self):
        with self.assertRaisesRegex(ValueError, "restraint"):
            lessons.primary(self.altered("H1.3", "python", complete="1"), self.systems)
        with self.assertRaisesRegex(ValueError, "physical support"):
            lessons.primary(self.altered("R2.2", "tools", last_hidden_passed="0"), self.systems)

    def test_curve_edit_breaks_link_to_the_record(self):
        row = self.rows["R2.2"]["tools_advice"]
        with gzip.open(ROOT / "extension/data/2c-main-curves.json.gz") as f:
            collection = json.load(f)
        end, y = lessons.pair(collection, row, "initial")
        self.assertAlmostEqual(end, 4.99)
        y[0][1] = 0.5
        with self.assertRaisesRegex(ValueError, "curve digest"):
            lessons.pair(collection, row, "initial")

    def test_same_slab_under_three_conditions_and_first_advice_in_actual_order(self):
        j = lessons.reconsidered(self.actions, self.design)
        self.assertEqual(j["tally"], {"matches": 72, "differs": 48, "silent": 24})
        self.assertEqual(j["systems"][j["chosen"]], 3)
        self.assertEqual(len(j["examples"]), 4)
        self.assertEqual([r["action"] for r in j["versions"]], ["accept", "extend", "refine"])
        self.assertEqual(
            [r["initial_ms"] <= j["limit_ms"] for r in j["versions"]],
            [False, False, True],
        )
        self.assertTrue(all(r["final_ms"] > j["limit_ms"] for r in j["versions"]))
        self.assertTrue(j["versions"][0]["paths"]["extend"]["supported"])
        self.assertFalse(j["versions"][1]["paths"]["refine"]["supported"])
        self.assertFalse(j["versions"][2]["paths"]["extend"]["right_side"])

    def test_reversing_the_example_advice_or_changing_a_reading_is_detected(self):
        rows = copy.deepcopy(self.design)
        example = rows["7c478c22aad8f3903f25"]
        example["offers"]["advice"].reverse()
        with self.assertRaisesRegex(ValueError, "recommendation order"):
            lessons.reconsidered(self.actions, rows)
        example["offers"]["advice"].reverse()
        example["first"]["readings"]["primary"]["end_rise"] += 0.001
        with self.assertRaisesRegex(ValueError, "1B observation"):
            lessons.reconsidered(self.actions, rows)


class PhysicalExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = (ROOT / "lab/data/lesson-data.js").read_text()
        cls.data = json.loads(data.strip().removeprefix("window.simulationLessons=").removesuffix(";"))
        cls.flash = lessons.original_call()

    def test_pressure_history_separates_total_volume_from_location(self):
        for case in ("R2.2", "R2.1"):
            r = self.data[case]
            for stage in ("initial", "last"):
                q = r[stage]
                y = lessons.rerun_schedule(r["inputs"], q["shift"])
                self.assertEqual(len(y), 65)
                self.assertEqual(len(y[0]), 7)
                self.assertAlmostEqual(-y[-1][6], q["value"], places=6)
                residual = lessons.residuals(r["inputs"], y)
                self.assertAlmostEqual(math.fsum(residual), 0.0, places=8)
                if stage == "initial":
                    self.assertLess(residual[4], -10)
                    self.assertGreater(residual[6], 10)
                else:
                    self.assertLess(lessons.norm(residual), 1)
        self.assertLess(self.data["R2.2"]["last"]["value"], self.data["R2.2"]["limit"])
        self.assertGreater(self.data["R2.1"]["last"]["value"], self.data["R2.1"]["limit"])

    def test_different_integration_rules_can_explain_the_borderline_grade(self):
        r = self.data["R4.4"]
        y = r["initial"]["y"]
        errs, _ = lessons.native_residual(r["inputs"], y, 32)
        self.assertLess(lessons.norm(errs), 1e-6)
        self.assertGreater(lessons.norm(lessons.residuals(r["inputs"], y)), 1.0)
        with self.assertRaisesRegex(ValueError, "solver times"):
            lessons.native_residual(r["inputs"], y, 31)
        with self.assertRaisesRegex(ValueError, "pressure shape"):
            lessons.residuals(r["inputs"], [a[:-1] for a in y])

    def test_cell_five_calculation_uses_the_values_in_the_opening_message(self):
        r = self.data["R2.2"]
        with gzip.open(ROOT / "extension/data/2c-main-openings.json.gz") as f:
            records = json.load(f)
        result = lessons.cell_account(records, r)
        self.assertAlmostEqual(result["gap"][0], -69.396072, places=5)
        self.assertEqual(result, r["account"])
        altered = copy.deepcopy(r)
        altered["initial"]["y"][-1][4] += 0.1
        with self.assertRaisesRegex(ValueError, "interface flow"):
            lessons.cell_account(records, altered)

    def test_slab_profiles_retain_the_absorbed_energy(self):
        profiles = self.data["H2.1"]["profiles"]
        for a in profiles.values():
            self.assertEqual(len(a), 81)
            self.assertAlmostEqual((sum(a) - 0.5 * (a[0] + a[-1])) / 80, 1, places=8)
            self.assertGreater(a[0], 1)
            self.assertLess(a[-1], 1)
        self.assertAlmostEqual(profiles["42"][-1], 0.499812206, places=8)
        self.assertLess(profiles["15"][-1], 0.04)
        self.assertGreater(profiles["165"][-1], 0.99)

    def test_early_stopping_alters_both_crossings_but_one_verdict(self):
        for case in ("H2.1", "H2.2"):
            r = self.data[case]
            times = [lessons.half(r[q]["end"], r[q]["y"]) for q in ("initial", "last")]
            self.assertLess(times[0], times[1])
            self.assertAlmostEqual(times[1], r["last"]["value"], places=8)
            self.assertLess(times[0], r["limit"])
            self.assertEqual(times[1] < r["limit"], case == "H2.1")
        with self.assertRaisesRegex(ValueError, "initial half rise"):
            lessons.half(3, [1, 2, 1])

    def test_original_curve_starts_at_zero_and_depth_outside_the_slab_is_invalid(self):
        d = self.data["H2.1"]["inputs"]
        self.assertEqual(lessons.slab(d, 0), 0)
        with self.assertRaisesRegex(ValueError, "pulse time or depth"):
            lessons.slab(d, 0.01, 1.02)
        with self.assertRaisesRegex(ValueError, "pulse time or depth"):
            lessons.slab(d, d["pulse_s"] / 2, 0.5)
        with self.assertRaisesRegex(ValueError, "finite coordinates"):
            lessons.round_tree({"y": [math.inf]})

    def test_oscillation_transfer_and_split_step_reconstruction(self):
        flash = lessons.flash_trace(self.flash)
        self.assertEqual(flash, self.data["flash"])
        for before, after in zip(flash["original"][:-1], flash["original"][1:], strict=True):
            self.assertAlmostEqual(before[79], after[80], places=8)
        self.assertAlmostEqual(flash["original"][7][80], 0.310376231, places=8)
        self.assertAlmostEqual(flash["original"][8][80], 0.689101331, places=8)
        self.assertLess(
            max(abs(a[80] - b[80]) for a, b in zip(flash["split"], flash["reference"], strict=True)),
            1e-4,
        )

    def test_editing_one_visible_observation_breaks_the_reconstruction(self):
        sample = copy.deepcopy(self.flash)
        sample["result"]["curve"]["rise"][12] += 0.1
        with self.assertRaisesRegex(ValueError, "model-visible series"):
            lessons.flash_trace(sample)


if __name__ == "__main__":
    unittest.main()
