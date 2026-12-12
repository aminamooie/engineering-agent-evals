from __future__ import annotations

import json
import re
import tomllib
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

from engevals import grading, harness, prereg
from engevals.tools import VARIANTS


def test_the_sign_test_is_exact_and_symmetric() -> None:
    assert prereg.sign_test(0, 0) == 1.0 and prereg.sign_test(3, 3) == 1.0
    assert prereg.sign_test(5, 0) == prereg.sign_test(0, 5) == pytest.approx(2 / 32)
    assert prereg.sign_test(9, 1) == pytest.approx(2 * 11 / 1024)


def test_the_allowance_is_the_fewest_wins_the_test_accepts() -> None:
    assert [prereg.allowance(n) for n in (5, 6, 10, 40)] == [None, 6, 9, 27]
    for n in range(6, 41):
        k = prereg.allowance(n)
        assert k is not None and prereg.sign_test(k, n - k) <= prereg.ALPHA < prereg.sign_test(k - 1, n - k + 1)


def test_holm_adjusts_step_down() -> None:
    assert prereg.holm({"a": 0.01, "b": 0.04, "c": 0.03}) == pytest.approx({"a": 0.03, "b": 0.06, "c": 0.06})


def test_on_equal_arms_the_rule_keeps_its_false_alarm_rate_and_still_sees_an_effect() -> None:
    trials = 4000
    for a, b in prereg.DIFFICULTY.values():
        assert prereg.simulate(a, b, trials=trials, seed=11) <= trials * prereg.ALPHA
    assert prereg.simulate(1.0, 1.0, effect=0.2, trials=2000, seed=12) > 2000 // 2


def test_compare_pairs_by_instance_and_leaves_out_an_unpaired_one() -> None:
    ok = {c: {"result": grading.PASS, "why": ""} for c in grading.CHECKS}
    bad = {**ok, "value": {"result": grading.FAIL, "why": ""}}
    grades = {"A": {f"i{k}": [bad, bad] for k in range(8)}, "B": {f"i{k}": [ok, ok] for k in range(7)}}
    result = prereg.compare(grades, "A", "B")
    assert (result["paired"], result["wins"], result["losses"]) == (7, 7, 0) and result["p"] == pytest.approx(2 / 128)
    assert result["per_check"]["value"] == (7, 0) and result["per_check"]["units"] == (0, 0)
    lines = prereg.render("t", "n", grades, {"A": Counter(reported=16), "B": Counter(reported=14)}, "A", "B")
    assert any("Verdict: B is ahead beyond the allowance" in line for line in lines)


def test_an_instance_with_an_unfinished_run_is_counted_but_not_compared(tmp_path: Path) -> None:
    for iid in ("adiabatic-00", "adiabatic-01"):
        _, log = harness.read_transcript(harness.transcript_path("careful", "plain", iid))
        for variant in VARIANTS:
            for r in range(prereg.REPEATS):
                ending = "unfinished" if (iid, variant, r) == ("adiabatic-00", "self_reporting", 1) else "reported"
                header = {"variant": variant, "instance": iid, "ending": ending}
                harness.write_transcript(tmp_path / "main" / variant / f"{iid}-r{r}.jsonl", header, log)
    grades, endings = prereg.paid_grades(tmp_path)
    assert {v: sorted(g) for v, g in grades.items()} == {"plain": ["adiabatic-01"], "self_reporting": ["adiabatic-01"]}
    assert endings["self_reporting"] == Counter(reported=3, unfinished=1)


def test_the_dry_run_claims_only_where_the_scripts_differ() -> None:
    verdicts = [line.split("Verdict: ")[1] for line in prereg.dryrun().splitlines() if "Verdict: " in line]
    no = "no difference beyond the allowance."
    assert verdicts == [no, no, "careful plain is ahead beyond the allowance."]


def test_the_dry_run_counts_what_the_tools_provided_apart_from_the_checks() -> None:
    text = prereg.dryrun()
    assert text.count("Tool-provided, in runs") == 3
    row = next(line for line in text.splitlines() if line.startswith("| convergence_estimate |"))  # careful plain vs SR
    runs = str(40 * prereg.REPEATS)
    assert [cell.strip() for cell in row.split("|")[2:6]] == ["0", "0", runs, runs]


def test_the_criteria_register_the_rules_the_limits_and_who_sets_them() -> None:
    pytest.importorskip("anthropic")
    criteria = prereg.criteria()
    assert set(criteria["check_rules"]) == set(grading.CHECKS)
    assert set(criteria["endings"]["table"]) == {*prereg.GRADED_ENDINGS, "unfinished"}
    for limit in ("max_tokens", "turn_limit"):
        assert "set by the evaluation, equal across arms, and stated to the model" in criteria["limits"][limit]
    assert "0.0289 mm" in criteria["thickness_uncertainty"]["assumed_floor"]
    assert "never pass a check by themselves" in criteria["same_act"]
    assert not any("counts as evidence of convergence" in limit for limit in criteria["known_limits"])


def test_the_registration_names_every_field_the_self_reporting_tools_add() -> None:
    # Round 2, part 2, item 7: the treatment holds unit help and plausibility checks besides the validity reports, and
    # only the validity reports were named.
    pytest.importorskip("anthropic")
    added: set[str] = set()
    for path in sorted((harness.TRANSCRIPTS / "careful" / "self_reporting").glob("*.jsonl")):
        plain = harness.read_transcript(harness.transcript_path("careful", "plain", path.stem))[1]
        for sr, pl in zip(harness.read_transcript(path)[1], plain, strict=True):
            added |= set(sr["output"]) - set(pl["output"])
            added |= {f"diagnostics: {key}" for key in sr["output"].get("diagnostics", {})}
    assert added == {
        "units_check", "dimension", "factor", "definition", "stability", "convergence", "diagnostics",
        "diagnostics: residual_structure", "diagnostics: parameter_correlation", "diagnostics: units_check",
    }  # fmt: skip
    arms = prereg.criteria()["arms"]
    for name in ("(stability)", "(convergence)", "(diagnostics)", "(units_check)", "dimension", "factor", "definition"):
        assert name in arms["self_reporting"], name
    for words in ("residual structure", "parameter correlation", "match the record", "plausible for a solid"):
        assert words in arms["self_reporting"], words
    assert arms["attribution"] == prereg.BUNDLE and "cannot separate the validity reports from the unit help" in prereg.BUNDLE


def test_the_findings_state_the_whole_bundle_as_registered(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Round 3, item 2: the findings' template named the bundle's three kinds, not what each of them holds.
    pytest.importorskip("anthropic")
    text = prereg.stage_document(tmp_path, "main")
    for words in ("residual structure", "parameter correlation", "thickness", "time unit", "pulse duration", "dimension",
                  "factor", "definition", "match the record", "pulse over", "plausible for a solid"):  # fmt: skip
        assert words in text, words
    registered = json.loads(prereg.CRITERIA.read_text())
    assert registered["arms"]["self_reporting"] in text and registered["arms"]["attribution"] in text
    registered["arms"]["self_reporting"] = "a bundle registered elsewhere."  # taken from the file when rendered
    monkeypatch.setattr(prereg, "CRITERIA", tmp_path / "criteria.json")
    prereg.CRITERIA.write_text(json.dumps(registered))
    assert "the self-reporting tools give a bundle registered elsewhere. " in prereg.stage_document(tmp_path, "main")


def test_every_review_is_committed_with_every_probe_it_cites() -> None:
    # The cold read, finding 2: the README said no review by a second model had happened, while the amendments cite two.
    # Round 3, part 3: the README still said that CI had not run and that a third round was planned.
    # Round 4 came after the README called round 3 the last; round 5 reviewed the report package after the main runs,
    # and a re-check of its fixes followed.
    readme = (harness.ROOT / "README.md").read_text()
    assert "has not happened yet" not in readme and "Codex CLI 0.169.0" in readme and "[reviews/](reviews)" in readme
    assert "has not run" not in readme and "is planned" not in readme and "first passed on 2026-12-11" in readme
    assert "the last round" not in readme and "A fourth round reviewed `0bb7c73`" in readme and "All five reviews" in readme
    assert "A fifth round, after the main runs, reviewed the report package at `df7944c`" in readme
    assert "A re-check of those fixes at `fd4e3d6`" in readme and "All five reviews and the re-check are in" in readme
    reviews = harness.ROOT / "reviews"
    cites = (
        r"reviews/round-1/probes/engineering-evals-review-[a-z-]+\.py|\.review[23]/[a-z0-9-]+\.(?:txt|out)"
        r"|reviews/round-4/probes/[a-z_-]+\.(?:py|json)|\.venv/re(?:view|check)/[a-z_/-]+\.(?:py|txt)"
    )
    home = {".review2": reviews / "round-2", ".review3": reviews / "round-3"}  # each sat at its checkout's root
    # round 5's and its re-check's sat in their checkouts' ignored .venv
    venv = {".venv/review/": reviews / "round-5" / "probes", ".venv/recheck/": reviews / "round-5" / "recheck" / "probes"}

    def where(cite: str) -> Path:
        probe = next((venv[p] / cite.removeprefix(p) for p in venv if cite.startswith(p)), None)
        return probe or home.get(cite.split("/")[0], harness.ROOT) / cite

    for review in ("round-1", "round-2", "round-3", "round-4", "round-5", "round-5/recheck"):
        header, text = (reviews / review / "review.md").read_text().split("\n---\n", 1)  # the header lists the paths changed
        assert "Committed verbatim" in header and "/private/tmp" not in text and "/Users/" not in text
        cited = set(re.findall(cites, text))
        assert cited and all(where(c).is_file() for c in cited), review
    sources = sorted((reviews / "round-2" / ".review2").glob("*.txt"))
    assert len(sources) == 7 and all(p.with_suffix(".out").is_file() for p in sources)
    header = (reviews / "round-3" / "review.md").read_text().split("\n---\n", 1)[0]
    left_out = ("history-all.patch", "history.patch", "scan.out", "tmp/", "round1/", "arms-round1/")
    kept = {p.name for p in (reviews / "round-3" / ".review3").iterdir()}
    assert len(kept) == 62 and all(f"`{name}`" in header and name.rstrip("/") not in kept for name in left_out)
    probes = sorted(p.name for p in (reviews / "round-4" / "probes").iterdir())
    assert probes == ["audit-refinement-plain.json", "audit-refinement-self_reporting.json", "engineering-evals-refinement-repro.py"]
    assert all(f"probes/{name}`" in (reviews / "round-4" / "review.md").read_text().split("\n---\n", 1)[0] for name in probes)
    header = (reviews / "round-5" / "review.md").read_text().split("\n---\n", 1)[0]
    left_out = ("ed41744/", "ed41744-newtests/", "confirmation-correct/", "probes/", "tmp/", "local-temp-repro/", "mpl/", "figures/")
    left_out += ("validation/", "commits.patch")
    kept = {p.name for p in venv[".venv/review/"].iterdir()}
    assert len(kept) == 48 and all(f"`{name}`" in header for name in left_out) and not kept & {n.rstrip("/") for n in left_out}
    assert (reviews / "round-5" / "materials" / "fresh-reader.md").is_file() and "`materials/fresh-reader.md`" in header
    header = (reviews / "round-5" / "recheck" / "review.md").read_text().split("\n---\n", 1)[0]
    left_out = ("commit.patch", "scratch-checkout/", "paths/", "tmp/", "external-tmp/", "linked-tmp/", "local-temp-repro/", "mpl/")
    left_out += ("own-figures/",)
    kept = {p.name for p in venv[".venv/recheck/"].iterdir()}
    original = {p.name for p in (venv[".venv/recheck/"] / "original").iterdir()}
    assert len(kept) == 33 and len(original) == 7 and all(f"`{name}`" in header for name in left_out)
    assert not (kept | original) & {n.rstrip("/") for n in left_out}


def test_the_readme_names_where_ci_first_passed_and_pushes_the_frozen_commit_first() -> None:
    # Prompted by a check of aa5a653: CI first passed at e5e1cfc, not 8897568, and the README still said that nothing
    # outside the repository dates the freeze, though GitHub dates the CI run of every pushed commit.
    readme = (harness.ROOT / "README.md").read_text()
    assert "it first passed on 2026-12-11, at `e5e1cfc`" in readme and "Nothing outside this repository" not in readme
    steps = readme.split("## The paid phase", 1)[1].split("```bash\n", 1)[1].split("\n```", 1)[0].splitlines()
    first = next(line for line in steps if line.strip() and not line.startswith("#"))
    assert first.split("#", 1)[0].split() == ["git", "push"], first


def test_the_modelled_power_states_its_effect_as_simulated_clipped_at_one() -> None:
    # The pre-spend review (item 17): min(1, p + 0.2) does not raise every instance by 0.2.
    pytest.importorskip("anthropic")
    p = (np.arange(100_000) + 0.5) / 100_000  # uniform difficulty
    assert float(np.mean(np.minimum(1.0, p + 0.2) - p)) == pytest.approx(0.18, abs=1e-9)
    effect = prereg.criteria()["power_modelled"]["effect"]
    assert "clipped at 1" in effect and "0.18" in effect and "on every instance" not in effect


def test_the_freeze_covers_the_environment_the_acceptance_checks_and_the_scripted_outputs() -> None:
    # The pre-spend review (item 14): the dependencies, the tests, CI, the scripts, the documents and the scripted
    # transcripts and grades could all change without the freeze noticing.
    names = {str(p.relative_to(harness.ROOT)) for p in prereg.frozen_files()}
    for name in ("pyproject.toml", "pylock.toml", ".github/workflows/ci.yml", "scripts/validate.py", "tests/conftest.py",
                 "README.md", "VALIDATION.md", "EQUATIONS.md", "prereg/AMENDMENTS.md", "transcripts/grades.json"):  # fmt: skip
        assert name in names
    assert {f"tests/{p.name}" for p in (harness.ROOT / "tests").glob("test_*.py")} <= names
    assert sum(name.startswith("transcripts/") and name.endswith(".jsonl") for name in names) == 2 * 2 * 40


def test_the_freeze_covers_the_four_figures_validation_shows() -> None:
    # Round 2, part 1, item 14: the figures in VALIDATION.md could change without the freeze noticing.
    names = {str(p.relative_to(harness.ROOT)) for p in prereg.frozen_files()}
    assert {f"validation/{n}.png" for n in ("convergence", "monotonicity", "overshoot", "rear_face")} <= names


def test_the_lock_pins_every_package_to_one_version_and_hashes_every_wheel() -> None:
    lock = tomllib.loads(prereg.LOCK.read_text())
    packages = {p["name"]: p for p in lock["packages"]}
    assert {"numpy", "scipy", "anthropic", "pytest", "ruff", "pyright", "matplotlib"} <= set(packages)
    for p in packages.values():
        assert p["version"] and p["wheels"]
        assert all(len(w["hashes"]["sha256"]) == 64 for w in p["wheels"])


def test_a_frozen_file_that_is_missing_is_named(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    freeze = tmp_path / "FREEZE.json"
    freeze.write_text(json.dumps({"sha256": {"transcripts/careful/plain/nowhere-00.jsonl": "0" * 64}}))
    monkeypatch.setattr(prereg, "FREEZE", freeze)
    assert "transcripts/careful/plain/nowhere-00.jsonl is missing" in prereg.check()


def test_ci_checks_out_and_sets_up_python_with_the_v6_actions() -> None:
    lines = (harness.ROOT / ".github/workflows/ci.yml").read_text().splitlines()
    assert [line.split("uses:")[1].strip() for line in lines if "uses:" in line] == ["actions/checkout@v6", "actions/setup-python@v6"]


def test_the_frozen_criteria_hold_the_rule_and_its_false_alarm_rate_on_equal_arms() -> None:
    frozen = json.loads(prereg.CRITERIA.read_text())
    assert (frozen["alpha"], frozen["repeats"], frozen["allowance"]["40"]) == (prereg.ALPHA, prereg.REPEATS, 27)
    alarms = frozen["false_alarms_on_equal_arms"]
    assert all(n <= alarms["trials"] * prereg.ALPHA for n in alarms["primary"].values())


def test_every_frozen_file_matches_and_the_dry_run_renders_the_same() -> None:
    assert prereg.check() == []
