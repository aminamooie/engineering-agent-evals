"""Cross-check quantitative claims, grade boundaries and linkage without executing participant code."""

from __future__ import annotations

import copy
import csv
import gzip
import json
import math
from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from extension.audit import TOOLS

from . import analysis, audit, ceiling, resolution, site, tally
from .__main__ import fingerprints, integrity, reproduce
from .audit import DATA, E_ARMS, ROOT


def test_all_four_plans_and_stages_have_a_fixed_inventory():
    integrity()
    assert len(fingerprints()) == 26
    assert len({audit.DIGEST, audit.E_SHA, resolution.REG, audit.G_SHA}) == 4
    for key, digest in (
        ("haiku-repair-76", audit.DIGEST),
        ("haiku-allowance-77", audit.E_SHA),
        ("haiku-decision-78", resolution.REG),
        ("haiku-confirmation-79", audit.G_SHA),
    ):
        assert f"{key}.json SHA-256 = {digest}" in (ROOT / "prereg/AMENDMENTS.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("change", ["additional", "missing", "changed", "symlink"])
def test_nested_evidence_change_or_link_fails_closed(tmp_path: Path, change: str):
    root = tmp_path / "set"
    file = root / "nested" / "file"
    file.parent.mkdir(parents=True)
    file.write_bytes(b"abc")
    root.with_name("manifest.json").write_text(json.dumps(fingerprints(root)))
    integrity(root)
    if change == "additional":
        (root / "unexpected").write_bytes(b"abc")
    elif change == "missing":
        file.unlink()
    elif change == "changed":
        file.write_bytes(b"new")
    else:
        real = tmp_path / "source"
        file.rename(real)
        file.symlink_to(real)
    with pytest.raises(ValueError):
        integrity(root)


@pytest.mark.parametrize("study,stage", [("2C", "main"), ("2D", "preflight")])
def test_unknown_questions_are_refused(study: str, stage: str):
    with pytest.raises(ValueError, match="unknown comparison"):
        reproduce(study, stage)


@pytest.mark.parametrize("a", [False, True])
def test_pilot_separation_session_receipts_and_first_actions(a: bool):
    rows, proof = audit.verify("pilot", allowance=a)
    assert proof["sessions"] == 16 and proof["systems"] == 4
    stats = (ceiling if a else analysis).analyze("pilot", rows)
    assert stats["inference"] is None
    assert stats["billed"]["n"] == 16
    assert sum(r["n"] for r in stats["arms"].values()) == 16
    if not a:
        assert stats["billed"]["messages"] == 20
        assert sum(r["cut_short"] for r in stats["arms"].values()) == 3
        assert sum(analysis.failure(r) == "truncated_turn_1" for r in rows) == 3
    with pytest.raises(ValueError):
        (ceiling if a else analysis).analyze("main", rows)


def test_model_arm_cost_timing_and_action_consistency():
    record = audit.read("pilot", "sessions")[0]
    call = audit.read("pilot", "messages")[0]
    audit.timing(record, [call], 4096)
    for k, v in {
        "session": "another session",
        "usd": "-0.0001",
        "geo": "elsewhere",
        "request_sha256": "abc",
        "stop": "max_tokens",
        "output_tokens": "4097",
        "thinking_tokens": "-1",
    }.items():
        with pytest.raises(ValueError):
            audit.message(record, {**call, k: v}, 1, 4096)
    for k, v in {"first": "invalid", "turns": "2", "resumed": "1", "total_ns": "0", "clock_flag": "True", "outputs": "-1"}.items():
        with pytest.raises(ValueError):
            audit.timing({**record, k: v}, [call], 4096)


def test_wrong_citations_and_fabricated_completions_do_not_survive():
    record = audit.read("pilot", "sessions")[0]
    assert record["complete"] == "1"
    for k, v in {"call": "2", "expected": "False", "submitted": record["initial_visible_check"], "complete": "0"}.items():
        with pytest.raises(ValueError):
            audit.verify_last({**record, k: v})


def test_temperature_and_pressure_controls_do_not_leak_a_response_limit():
    with gzip.open(DATA / "pilot-openings.json.gz", "rt") as f:
        openings = json.load(f)
    with gzip.open(DATA / "pilot-curves.json.gz", "rt") as f:
        systems = json.load(f)["systems"]
    tasks = json.loads(audit.REG.read_text())["schedule"]["pilot"]["systems"]
    rows = audit.read("pilot", "sessions")
    calls = {m["session"]: m for m in audit.read("pilot", "messages") if m["turn"] == "1"}
    for r in rows:
        req = openings[calls[r["session"]]["request_sha256"]]
        c = next(s for s in tasks if s["key"] == r["system"])
        args = (c, systems[c["key"]], 4096)
        obs = audit.opening(r, req, *args)
        assert "available" not in obs and "recommendations" not in obs["calls"][0]
        with pytest.raises(ValueError):
            audit.opening(r, {**req, "max_tokens": 12288}, *args)
        with pytest.raises(ValueError):
            audit.opening({**r, "offered": "fake"}, req, *args)


def signed_orientations(rows: list[dict[str, str]], which: str) -> tuple[int, float]:
    """Enumerate the frequencies by numbers of unit and double increments, independent of convolution."""
    result: Counter[tuple[str, int, Any]] = Counter()
    for r in rows:
        pair = int(r["index"]) // 2
        arm = r["arm"]
        if which == "2G" and not arm.startswith("python"):
            continue
        if which != "2E":
            unit, treated = arm.removesuffix("_advice"), arm.endswith("_advice")
        else:
            unit, treated = arm.endswith("_advice"), "_long" in arm
        result[r["stratum"], pair, unit] += (1 if treated else -1) * int(r["complete"])
    assert len(result) == {"2D": 120, "2E": 40, "2G": 60}[which]
    a = sum(abs(d) == 1 for d in result.values())
    b = sum(abs(d) == 2 for d in result.values())
    observed = sum(result.values())
    tail = sum(
        math.comb(a, i) * math.comb(b, j) for i in range(a + 1) for j in range(b + 1) if abs(2 * i - a + 4 * j - 2 * b) >= abs(observed)
    )
    return observed, tail / (2 ** (a + b))


@pytest.mark.parametrize("code,total,study_arms", [("2D", 512, TOOLS), ("2E", 160, E_ARMS), ("2G", 512, TOOLS)])
def test_counts_against_saved_evidence_and_independent_exact_test(code: str, total: int, study_arms: tuple[str, ...]):
    module = ceiling if code == "2E" else analysis
    rows, proof = audit.verify("main", allowance=code == "2E", confirmation=code == "2G")
    assert proof["sessions"] == total
    out = analysis.analyze("main", rows, confirmation=True) if code == "2G" else module.analyze("main", rows)
    primary = [r for r in rows if r["repeat"] == "0"]
    assert set(out["arms"]) == set(study_arms)
    cold = [r for r in primary if r["offered"]]
    assert len(cold) == (192 if code != "2E" else 64)
    assert all(not int(r["initial_ok"]) for r in cold)
    assert out["original"] == (480 if code != "2E" else 160)
    assert out["repeats"] == total - out["original"]
    points, tail = signed_orientations(primary, code)
    effect = out["inference"]["advice_difference_points" if code == "2D" else "delta_points"]
    assert effect == pytest.approx((400 if code == "2G" else 200) * points / len(primary))
    assert out["inference"]["two_sided_p"] == tail
    plain = tally.compare(rows, allowance=code == "2E", confirmation=code == "2G")
    assert plain["added"] == points and float(plain["p"]) == tail
    for name, values in plain["counts"].items():
        assert all(out["arms"][name][k] == values[k] for k in ("complete", "answered", "supported", "correct", "first_repair", "extra"))
    assert out["billed"]["cost_usd"] == pytest.approx(float(sum(Decimal(r["cost_nano"]) for r in rows) / 10**9))
    assert proof["messages"] == sum(int(r["turns"]) for r in rows)
    assert sum(int(r["complete"]) for r in primary) == sum(row["complete"] for row in out["arms"].values())
    assert Counter(analysis.failure(r) for r in primary) == sum((Counter(row["outcome"]) for row in out["arms"].values()), Counter())
    if code == "2G":
        assert out["inference"]["contrast"] == "python_advice minus python"
        revised = [dict(r, complete=str(1 - int(r["complete"]))) if r["arm"].startswith("tools") else r for r in primary]
        assert analysis.estimates(revised, confirmation=True) == out["inference"]
        assert plain["per_level"] == 120
    if code != "2E":
        wrong = 120 if code == "2D" else 104
        assert Counter(analysis.start(r) for r in primary) == dict(adequate=96, right_but_inadequate=384 - wrong, wrong=wrong)
        assert out["stability"]["n"] == 32
        # Sound evidence in the flow stratum must not be counted twice when it also belongs to a cross-domain group.
        buckets = out["subsets"]
        for arm in study_arms:
            assert buckets["adequate"]["arms"][arm]["n"] == 24
            assert buckets["stratum/adequate"]["arms"][arm]["n"] == 12
            assert sum(v["arms"][arm]["n"] for k, v in buckets.items() if k.startswith("stratum/")) == 120
            assert sum(buckets[k]["arms"][arm]["n"] for k in ("adequate", "right_but_inadequate", "wrong")) == 120
    assert len(site.quartet(primary[:4], study_arms)["record"]) == 4
    with pytest.raises(ValueError):
        site.quartet(primary[:3], study_arms)
    with pytest.raises(ValueError):
        module.estimates(primary[:-1])
    with pytest.raises(ValueError):
        module.estimates([*primary[:-1], primary[0]])


def test_pure_numerical_reader_script_can_never_terminate_its_tag():
    assert "<" not in site.js("data", {"key": "</script>"})
    with pytest.raises(ValueError):
        site.js("data", math.inf)


@pytest.mark.parametrize(
    "limit,n,expected", [(105, 128, "allow"), (95, 128, "refine"), (95, 4096, "withhold"), (94, 128, "reject"), (104, 4096, "withhold")]
)
def test_closed_interval_boundaries(limit: int, n: int, expected: str):
    assert resolution.policy([n, 100, 5], limit) == expected


def test_every_pressure_intervention_has_a_path_and_a_checked_reference():
    data = json.loads(resolution.INDEX.read_text())["schedule"]["main"]
    for s in data["systems"]:
        ref = resolution.targets(s)
        _, a, b = s["estimates"]
        assert set(s["limits"]) == set(resolution.CATEGORIES)
        assert len(set(s["limits"].values())) == 8
        seen = []
        for limit in s["limits"].values():
            first = resolution.policy(a, limit)
            end = resolution.policy(b, limit) if first == "refine" else first
            assert end == "withhold" or (end == "allow") == (ref <= limit / 1e6)
            seen.append((first, end))
        assert Counter(t[0] for t in seen) == dict(refine=6, allow=1, reject=1)
        assert sum(t[1] == "withhold" for t in seen) == 2
        assert all(x[1] < s["limits"]["false_comfort"] < ref * 1e6 for x in s["estimates"][:2])
        for col in (1, 2):
            wrong = copy.deepcopy(s)
            wrong["estimates"][1][col] += 10
            with pytest.raises(ValueError):
                resolution.targets(wrong)


@pytest.mark.parametrize("stage,n", [("pilot", 16), ("main", 192)])
def test_pressure_answers_exact_citation_usage_and_timing(stage: str, n: int):
    rows, proof = resolution.verify(stage)
    assert len(rows) == proof["sessions"] == n
    assert proof["messages"] == sum(r["turns"] for r in rows)
    z = resolution.analyze(rows)
    assert z["ties"] + z["interval_only"] + z["radius_only"] == n // 2
    for a in resolution.ARMS:
        arm = z["arms"][a]
        assert arm["required"] == 3 * n // 8 and arm["should_withhold"] == n // 8
    r = next(r for r in rows if r["grade"]["complete"])
    s = next(s for s in json.loads(resolution.INDEX.read_text())["schedule"][stage]["systems"] if s["key"] == r["system"])
    ref = resolution.targets(s)
    bad = copy.deepcopy(r)
    bad["calls"][0]["answer"]["radius_bar"] += 0.000001
    with pytest.raises(ValueError, match="decision grades"):
        resolution.adjudicate(s, bad, ref)
    bad = copy.deepcopy(r)
    bad["calls"][0]["cost_nano"] += 1
    with pytest.raises(ValueError, match="call usage"):
        resolution.accounting(bad)


def test_export_avoids_ids_programs_and_free_text_answers():
    for path in DATA.rglob("*-sessions.csv"):
        with path.open(newline="") as f:
            fields = set(next(csv.reader(f)))
        assert not fields.intersection({"code", "api_key", "id", "text", "program", "response", "journal", "provider"})
    for path in DATA.rglob("*-messages.csv"):
        assert "msg_" not in path.read_text()
    for path in (DATA / "decision").glob("*.json.gz"):
        with gzip.open(path, "rt") as f:
            entries = json.load(f)["records"]
        for r in entries:
            for m in r["calls"]:
                assert set(m["answer"]) <= {"action", "estimate_bar", "radius_bar"}


def test_confirmation_is_distinct_from_the_motivating_comparison():
    with pytest.raises(ValueError, match="select one"):
        audit.verify("pilot", allowance=True, confirmation=True)
    older = set()
    for name in ("", "allowance"):
        for stage in ("pilot", "main"):
            older.update(r["system"] for r in audit.read(stage, "sessions", DATA / name))
    for stage in ("pilot", "main"):
        rows = audit.read(stage, "sessions", DATA / "confirmation")
        assert {r["system"] for r in rows}.isdisjoint(older)
        older.update(r["system"] for r in rows)
        with pytest.raises(ValueError):
            audit.confirm_schedule(stage, rows)
        with pytest.raises(ValueError):
            audit.confirm_schedule(stage, rows, audit.G_INDEX, audit.E_SHA)
