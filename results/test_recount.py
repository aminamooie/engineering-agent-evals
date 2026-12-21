"""Offline deletion, pairing, evidence, attribution and accounting regressions."""

from __future__ import annotations

import hashlib
import importlib.util
import io
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main

spec = importlib.util.spec_from_file_location("recount", Path(__file__).with_name("recount.py"))
if spec is None or spec.loader is None:
    raise ImportError("the standalone recount is missing")
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


class RecountChecks(TestCase):
    def test_complete_offline_recount_includes_shared_diagnoses_and_reversed_order(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            r.main()
        report = stream.getvalue()
        self.assertIn("1B   144 cases, 48 units", report)
        self.assertIn("opposite {'total': 48", report)
        self.assertIn("Post-study alternatives checked 96 paths", report)
        self.assertIn("The family is open. Inference is withheld.", report)
        self.assertIn("Recount agrees with the local report.", report)

    def test_paired_votes_exclude_ties_and_remain_two_sided(self):
        a = dict.fromkeys("abcdefgh", 1)
        b = dict.fromkeys("abcdefgh", 0)
        b["h"] = 1
        out = r.paired(a, b)
        self.assertEqual(out, dict(paired=8, wins=7, losses=0, ties=1, p=1 / 64))
        self.assertEqual(r.paired(b, a)["p"], out["p"])
        self.assertEqual(r.paired(a, a)["p"], 1)

    def test_a_missing_case_never_becomes_a_tie(self):
        with self.assertRaises(ValueError):
            r.paired({"a": 1}, {"b": 1})
        with self.assertRaises(ValueError):
            r.paired({}, {})

    def test_correction_preserves_order_and_adjustment_is_monotonic(self):
        x, y = dict(p=0.03), dict(p=0.025)
        r.adjust([x, y])
        self.assertEqual(x["holm"], 0.05)
        self.assertEqual(y["holm"], 0.05)

    def test_inaccurate_citation_cannot_be_supported_even_if_verdict_is_correct(self):
        result = dict(
            study="2",
            deferred="False",
            submitted="0.1",
            reference="0.1001",
            within_limit="True",
            limit="0.15",
            final_reading="0.1",
            evidence="True",
        )
        self.assertTrue(r.support(result))
        for change in [dict(submitted="0.10001"), dict(evidence="False"), dict(reference="0.16"), dict(within_limit="False")]:
            self.assertFalse(r.support(result | change))
        with self.assertRaises(ValueError):
            r.support(result | dict(submitted="NaN"))

    def test_defer_only_when_required_and_report_empty(self):
        result = dict(deferred="True", condition="missing", submitted="", within_limit="", reference="")
        self.assertTrue(r.support(result))
        with self.assertRaises(ValueError):
            r.support(result | dict(reference="9.2"))

    def test_unnecessary_repair_matters_in_the_diagnosis_study(self):
        result = dict(
            study="1b",
            deferred="False",
            submitted="12",
            reference="12",
            within_limit="True",
            limit="12",
            final_reading="12",
            evidence="True",
            judgment="True",
            extra="0",
        )
        self.assertTrue(r.support(result))
        self.assertFalse(r.support(result | dict(extra="1")))
        self.assertFalse(r.support(result | dict(judgment="False")))

    def test_quotation_score_accepts_both_equal_and_respects_threshold_boundaries(self):
        row = dict(
            pass_registered="True",
            reported="True",
            tool_calls="4",
            submitted="2",
            confirmation="2",
            refinement="2",
            source="both",
            curve_error_pct="1",
            window_shift_pct="1",
            inadequate_curve="False",
            short="False",
            source_and_physics="True",
        )
        self.assertEqual(r.model_tally([row])["stricter_pass"], 1)
        self.assertEqual(
            r.model_tally([row | dict(curve_error_pct="1.001", inadequate_curve="True", source_and_physics="False")])["stricter_pass"], 0
        )
        self.assertEqual(r.model_tally([row | dict(window_shift_pct="1.01", short="True", source_and_physics="False")])["short_window"], 1)
        with self.assertRaises(ValueError):
            r.model_tally([row | dict(confirmation="3")])

    def test_unassessed_pair_is_excluded_from_physics_denominator(self):
        row = dict(
            pass_registered="True",
            reported="True",
            tool_calls="4",
            submitted="2",
            confirmation="2",
            refinement="3",
            source="confirmation",
            curve_error_pct="",
            window_shift_pct="",
            inadequate_curve="",
            short="",
            source_and_physics="False",
        )
        t = r.model_tally([row])
        self.assertEqual((t["exact_confirmation"], t["physics_assessable"], t["stricter_pass"]), (1, 0, 0))

    def test_old_receipt_is_checked_but_does_not_count_as_new_usage(self):
        items = [
            dict(study=i if i in ("1a", "1b", "2") else "3", model=i, historical="False", list_usd="1", stage="main")
            for i in ("1a", "1b", "2", "haiku", "sonnet")
        ]
        prior = items[-2] | dict(historical="True", stage="pilot")
        r.usage([*items, prior], {}, dict(total="5"))
        with self.assertRaises(ValueError):
            r.usage([*items, prior | dict(list_usd="9")], {}, dict(total="5"))

    def test_one_change_scoring_separates_supported_and_unnecessary(self):
        test = dict(
            calls="2",
            first="rebuild",
            limit="2",
            reference="1.8",
            initial_ok="True",
            visible_ok="True",
            transfer_ok="True",
            within_limit="True",
            claim="1.8",
            claim_call="2",
            last="1.8",
        )
        grade = r.one_change_grade(test)
        self.assertTrue(grade["supported"])
        self.assertFalse(grade["complete"])
        self.assertTrue(r.one_change_grade(test | dict(initial_ok="False"))["complete"])
        for bad in (dict(claim_call="1"), dict(transfer_ok="False"), dict(claim="1.81")):
            self.assertFalse(r.one_change_grade(test | bad)["supported"])
        with self.assertRaises(ValueError):
            r.one_change_grade(test | dict(calls="3"))

    def test_recompute_recommendations_without_claims_or_grades(self):
        q = dict(arm="revised", local="0.018", field="0.000001", gap="0.005", changing="0.009", persistent="0.0001")
        self.assertEqual(r.expected_advice(q), "refine / rebuild")
        self.assertEqual(r.expected_advice(q | dict(persistent="0.009")), "rebuild")
        self.assertEqual(r.expected_advice(q | dict(arm="original")), "rebuild")
        self.assertEqual(r.expected_advice(q | dict(arm="none")), "")
        self.assertEqual(r.expected_advice(q | dict(field="0.0026", gap="0.0051")), "rebuild / refine")
        self.assertEqual(r.expected_advice(q | dict(local="0.01")), "")
        with self.assertRaises(ValueError):
            r.expected_advice(q | dict(changing="-1"))

    def test_receipts_cannot_be_duplicated_or_move_between_historical_and_new(self):
        bill = dict(study="3", model="haiku", stage="pilot", messages="1", list_usd="1", historical="False")
        with self.assertRaisesRegex(ValueError, "duplicate price receipt"):
            r.usage([bill, bill], {}, dict(bills=[bill, bill]))
        with self.assertRaisesRegex(ValueError, "mislabeled historical charge"):
            r.usage([bill], {}, dict(bills=[bill], messages=1))
        with self.assertRaisesRegex(ValueError, "incorrect response count"):
            r.usage([bill], {}, dict(bills=[bill], messages=2))

    def test_new_budget_counts_parent_and_all_prior_receipts(self):
        rows = [
            dict(study=k if k in ("2", "1a", "1b", "2b") else "3", model=k, historical="False", list_usd=value, stage="main")
            for k, value in [("1a", "1"), ("1b", "1"), ("2", "5.46"), ("2b", "4.25"), ("haiku", "1"), ("sonnet", "1")]
        ]
        with self.assertRaisesRegex(ValueError, "combined workflow cap"):
            r.usage(rows, {"2b": r.D("4.25")}, dict(total="13.71"))

    def test_one_change_sample_and_precision_table_cannot_be_truncated(self):
        with self.assertRaises(ValueError):
            r.one_change([], {})
        with self.assertRaises(ValueError):
            r.check_numerics([], {})

    def test_cannot_omit_prior_attempts(self):
        with self.assertRaisesRegex(ValueError, "missing action histories"):
            r.trajectories([], [dict(model="opus", run="main", stage="main")], {})

    def test_path_grade_uses_both_local_volume_and_history(self):
        edges = dict(history=0.01, quantity=0.01, agreement=0.005, local=0.01, field=0.0025, start=1e-7, duration=0)
        self.assertTrue(r.adequate(edges))
        for field in edges:
            self.assertFalse(r.adequate(edges | {field: edges[field] + 1e-8}))
        with self.assertRaises(ValueError):
            r.adequate(dict(history=0.01))

    def test_incomplete_action_enumeration_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing reservoir"):
            r.alternatives([], dict(status="post-study numerical replay", cases={}))

    def test_tampered_export_fails_closed(self):
        with TemporaryDirectory() as temp:
            here = Path(temp)
            receipt = ""
            for name in (
                "cases.csv",
                "choices.json",
                "choices.py",
                "test_choices.py",
                "model-reports.csv",
                "model-trajectories.csv",
                "trajectories.py",
                "test_trajectories.py",
                "test_flash.py",
                "flash.py",
                "__init__.py",
                "usage.csv",
                "index.html",
                "recount.py",
                "README.md",
                "2b-main-cases.csv",
                "2-main-numerical.csv",
                "test_recount.py",
                "Engineering-judgment.pdf",
            ):
                (here / name).write_bytes(b"original")
                receipt += hashlib.sha256(b"original").hexdigest() + "  " + name + "\n"
            (here / "SHA256SUMS").write_text(receipt)
            r.verify_files(here)
            (here / "cases.csv").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                r.verify_files(here)


if __name__ == "__main__":
    main()
