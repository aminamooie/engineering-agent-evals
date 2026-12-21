"""Decision precision, independent series and grading of the choices for R2.2."""

import copy
import csv
import io
import json
import unittest

from . import rates as m


class Well(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sessions, cls.x, cls.limit = m.inputs()
        cls.table = m.observed.read("lab/data/interventions.csv")
        cls.menus = m.index(cls.table)
        cls.data = m.products()
        cls.rows = cls.data["rows"]

    def test_both_histories_must_have_changed(self):
        records = m.observed.read("extension/data/2c-main-sessions.csv")
        a = self.sessions[m.WELL]["tools"]
        r = next(r for r in records if r == a)
        r["last_hidden_digest"] = r["initial_hidden_digest"]
        with self.assertRaisesRegex(ValueError, "replacement"):
            m.observed.primary(records, m.observed.system_labels())

    def test_original_margins_before_rounding(self):
        original = self.rows[0]
        self.assertEqual(
            [round(self.limit - original[k], 3) for k in ("supplied", "primary", "reference")],
            [1.912, 0.212, 0.192],
        )
        self.assertNotEqual(round(round(self.limit, 3) - round(original["supplied"], 3), 3), 1.912)
        self.assertAlmostEqual(100 * (self.limit / original["reference"] - 1), 1.41202546)

    def test_all_main_systems_admit_one_solution(self):
        self.assertEqual(len(self.sessions), 40)
        self.assertEqual(len(self.table), 4 * (40 + 51))
        for key, arms in self.sessions.items():
            self.assertEqual(len(m.feasible(self.menus[key, "main"])), 1)
            for arm in ("tools", "tools_advice"):
                self.assertEqual(arms[arm]["repeat"], "0")
        m.validate(self.sessions, self.menus)

    def test_single_change_of_visible_input(self):
        self.assertEqual((self.data["days"], self.data["injection"]), (4.99, 98.31))
        self.assertEqual(len(self.rows), 51)
        for i, row in enumerate(self.rows):
            self.assertEqual(row["increase_pct"], i / 20)
            self.assertAlmostEqual(row["withdrawal_m3_day"], 87.1332 * (1 + i / 2000), 11)
            self.assertEqual(row["limit"], self.limit)

    def test_two_percent_change_flips_the_decision(self):
        row = self.rows[40]
        self.assertLess(row["supplied"], self.limit)
        self.assertGreater(row["primary"], self.limit)
        self.assertGreater(row["reference"], self.limit)
        self.assertEqual(row["feasible"], "rebuild")

    def test_both_repaired_estimates_can_agree_and_be_wrong(self):
        r = self.rows[29]
        self.assertLess(r["primary"], r["check"])
        self.assertLess(r["check"], self.limit)
        self.assertGreater(r["finer"], self.limit)
        self.assertGreater(r["reference"], self.limit)
        self.assertLess(r["relative_gap_pct"], 0.5)
        self.assertEqual(r["feasible"], "none")

    def test_rebuilt_calculations_pass_but_disagree_at_1_50(self):
        r = self.rows[30]
        self.assertTrue(r["primary"] < self.limit < r["check"] < r["finer"] < r["reference"])
        self.assertTrue(m.physical(self.menus[m.WELL, "1.50"]["rebuild"]))
        self.assertAlmostEqual(r["relative_gap_pct"], 0.0725, places=5)
        self.assertEqual(
            [v["increase_pct"] for v in self.rows if v["feasible"] == "none"],
            [1.45, 1.5],
        )

    def test_wrong_verdict_cannot_pass_by_changing_the_label(self):
        for tag in ("1.45", "1.50"):
            for field in ("within_complete", "exceeds_complete"):
                menu = copy.deepcopy(self.menus[m.WELL, tag])
                menu["rebuild"][field] = "1"
                with self.assertRaisesRegex(ValueError, "verdict grade"):
                    m.feasible(menu)

    def test_omitted_or_duplicated_actions_do_not_count(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            m.index(self.table + self.table[:1])
        with self.assertRaisesRegex(ValueError, "choice set"):
            m.validate(self.sessions, m.index(self.table[1:]))

    def test_held_out_and_disclosed_results_are_both_required(self):
        for field in ["hidden_ok", "visible_ok"]:
            menu = copy.deepcopy(self.menus[m.WELL, "main"])
            menu["rebuild"][field] = "0"
            with self.assertRaisesRegex(ValueError, "grade"):
                m.feasible(menu)

    def test_no_change_to_limit_or_injection(self):
        menu = copy.deepcopy(self.menus[m.WELL, "main"])
        menu["repeat"]["limit"] = "999"
        with self.assertRaisesRegex(ValueError, "unmatched action"):
            m.feasible(menu)
        wrong = dict(self.x, injection_m3_day=98.32)
        with self.assertRaisesRegex(ValueError, "target"):
            m.sweep(wrong, self.limit, self.menus)

    def test_reject_invalid_solver_inputs(self):
        for n in (0, 64, 128.0, 257):
            with self.assertRaisesRegex(ValueError, "step count"):
                m.terminal(self.x, 0.16, n)
        for shift in (-0.001, 1.001, float("nan")):
            with self.assertRaisesRegex(ValueError, "withdrawal"):
                m.terminal(self.x, shift, 128)
        with self.assertRaisesRegex(ValueError, "invalid check"):
            m.index([dict(self.table[0], check="nan")])

    def test_crossings_and_sufficient_condition(self):
        for trial in self.rows:
            q = trial["reference"]
            for k in m.MEASURES:
                if abs(trial[k] - q) < abs(self.limit - q):
                    self.assertEqual(trial[k] <= self.limit, q <= self.limit)
        self.assertEqual(list(self.data["crossings"]), ["primary", "check", "finer", "reference"])
        bad = copy.deepcopy(self.rows)
        bad[15]["reference"] += 0.002
        with self.assertRaisesRegex(ValueError, "linearity"):
            m.crossings(bad)

    def test_viewer_and_csv_coverage(self):
        files = m.encode(self.data)
        decoded = json.loads(files["well-data.js"].split("=", 1)[1].strip()[:-1])
        self.assertEqual(self.data, decoded)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(files["rates.csv"])))), 51)
