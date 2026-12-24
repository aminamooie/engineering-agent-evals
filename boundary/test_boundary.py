"""The questions, the run with scripted agents and the recount of study 2H. Nothing here reaches the network."""

import json
from collections import Counter
from collections.abc import Callable
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from typing import Any

import httpx2
import pytest
from decision import study
from decision.bounds import BAR, Reading, solve
from environments.physics import reference_value
from factorial import runner
from factorial.timing import TimedTape

from engevals import runner as provider

from . import design, records, settings
from .__main__ import export

Row = dict[str, Any]


def test_the_questions_are_those_of_the_published_list():
    counts = design.verify()["main"]
    assert (counts["problems"], counts["questions"], counts["sessions"]) == (12, 96, 192)
    assert counts["nearest_undecided"] < 0.901 and counts["nearest_decided"] > 1.049


def test_a_changed_or_missing_question_is_noticed(monkeypatch: pytest.MonkeyPatch):
    listed = design.published()
    key = next(iter(listed))
    monkeypatch.setattr(design, "published", lambda: {k: v for k, v in listed.items() if k != key})
    with pytest.raises(KeyError):
        design.verify()
    monkeypatch.setattr(design, "published", lambda: listed | {("another", 1): listed[key]})
    with pytest.raises(ValueError, match="missing"):
        design.verify()


def test_each_display_leads_equally_often_and_the_prompt_does_not_reveal_the_place():
    jobs = design.schedule("main")
    assert len(jobs) == len({q.key for q in jobs}) == 192
    leads = jobs[::2]
    assert set(Counter((q.system.key, q.arm) for q in leads).values()) == {4}
    assert set(Counter((q.category, q.arm) for q in leads).values()) == {6}
    for one, two in zip(leads, jobs[1::2], strict=True):
        assert (one.system, one.limit, {one.arm, two.arm}) == (two.system, two.limit, set(design.ARMS))
        bound, both = sorted((one, two), key=lambda q: q.arm == "interval")
        for shown in (2, 3):
            a, b = (study.screen(q, q.system.estimates[:shown]) for q in (bound, both))
            assert b["latest"].pop("range_bar") == [v / BAR for v in one.system.estimates[shown - 1].band()]
            assert a == b and not any(word in json.dumps(a) for word in (one.system.key, "inside", "outside", one.category))


def test_scripts_with_a_smaller_or_larger_share_get_half_of_the_questions_right():
    questions = [q for q in design.schedule("main") if q.arm == "radius"]
    listed = design.published()
    for share, right in ((75, 48), (91, 96), (100, 96), (104, 96), (109, 48)):
        n = 0
        for q in questions:
            pair = tuple((r.center, r.radius) for r in q.system.estimates[1:])
            path = records.follow((pair[0], pair[1]), q.limit, Fraction(share, 100))
            n += path == design.required(q)
            if share in (75, 100, 109):
                assert "/".join(path) == listed[q.system.key, q.limit][f"path_{share}"]
        assert n == right


@pytest.fixture(scope="module")
def plan(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The schedule of the pilot. 'python -m boundary check' compares the complete plan with its digest."""
    path = tmp_path_factory.mktemp("plan") / "plan.json"
    path.write_text(json.dumps(dict(schedule=dict(pilot=design.manifest("pilot")))), encoding="utf-8")
    return path


def using(share: Fraction) -> Callable[[Row], Row]:
    """An agent that applies the rule with a share of the bound."""

    def reply(obs: Row) -> Row:
        shown = obs["latest"]
        reading = (round(shown["estimate_bar"] * BAR), round(shown["radius_bar"] * BAR))
        action = records.rule(reading, round(obs["limit_bar"] * BAR), share, bool(obs["refinements_left"]))
        return dict(action=action, estimate_bar=shown["estimate_bar"], radius_bar=shown["radius_bar"])

    return reply


def miscited(obs: Row) -> Row:
    return using(Fraction(1))(obs) | dict(radius_bar=obs["latest"]["radius_bar"] + 1e-7)


def careless(obs: Row) -> Row:
    """Reads the estimate and ignores the bound."""
    shown = obs["latest"]
    action = "allow" if shown["estimate_bar"] <= obs["limit_bar"] else "reject"
    return dict(action=action, estimate_bar=shown["estimate_bar"], radius_bar=shown["radius_bar"])


SOLVED: dict[str, Reading] = {}


def remembered(inputs: Row, steps: int) -> Reading:
    """The runs below repeat the same refinement many times. Compute each one once."""
    key = json.dumps([inputs, steps], sort_keys=True)
    if key not in SOLVED:
        SOLVED[key] = solve(inputs, steps)
    return SOLVED[key]


def rehearse(folder: Path, plan: Path, stop: str = "end_turn") -> tuple[list[Row], Row]:
    """Send the pilot through the real client, ledger, grader and export with a scripted agent, then recount it."""
    reg = sha256(plan.read_bytes()).hexdigest()
    script = settings.prior.Script("2", 0)

    def answer(request: Any) -> Any:
        response = script(request)
        if request.url.path != "/v1/messages" or stop == "end_turn":
            return response
        return httpx2.Response(200, json=response.json() | dict(stop_reason=stop))

    with settings.participant(reg, folder), pytest.MonkeyPatch.context() as solver:
        solver.setattr(study, "solve", remembered)
        with (
            runner.opened(folder, reg, write=True, initial=True, simulated=True) as journal,
            provider.make_client(httpx2.MockTransport(answer), api_key="offline", base_url=provider.API_URL) as client,
        ):
            approval = runner.fake(reg, "pilot")
            with pytest.raises(ValueError, match="authority outside"):
                runner.admit(journal, "pilot", approval | dict(cap_usd=0.101))
            runner.admit(journal, "pilot", approval)
            tape = TimedTape(journal, "pilot", client, lambda *_: {})
            rows = runner.execute(tape)
        opened = runner.opened

        def simulated(base: Path, reg: str, *, write: bool, initial: bool) -> Any:
            return opened(base, reg, write=write, initial=initial, simulated=True)

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(runner, "opened", simulated)
            patch.setattr(study, "solve", remembered)
            data = export("pilot", reg)
    assert data["records"] == [
        {k: r[k] for k in records.KEPT} | dict(calls=saved["calls"]) for r, saved in zip(rows, data["records"], strict=True)
    ]
    out = folder / "public"
    records.write("pilot", data, out)
    return records.recount("pilot", out, plan)


@pytest.mark.parametrize(
    "agent,inside,outside",
    [
        (using(Fraction(1)), {"complete": 4}, {"complete": 4}),
        (using(Fraction(3, 4)), {"answered too early": 4}, {"complete": 4}),
        (using(Fraction(109, 100)), {"complete": 4}, {"held back without need": 4}),
        (careless, {"answered too early": 4}, {"answered too early": 2, "complete": 2}),
        (miscited, {"wrong citation": 4}, {"wrong citation": 4}),
    ],
)
def test_the_whole_chain_recognizes_each_kind_of_agent(
    agent: Callable[[Row], Row], inside: Row, outside: Row, plan: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(study, "scripted", agent)
    rows, proof = rehearse(tmp_path, plan)
    assert (proof["sessions"], proof["questions"], proof["problems"]) == (16, 8, 1)
    counts = records.analyze(rows)
    assert not counts.keys() & proof.keys() and sum(counts["complete_with"].values()) == proof["questions"]
    for display in counts["displays"].values():
        assert display["inside"] == inside and display["outside"] == outside


def test_cut_off_replies_and_altered_records_are_not_counted_as_complete(plan: Path, tmp_path: Path):
    rows, _ = rehearse(tmp_path, plan, stop="max_tokens")
    assert {r["outcome"] for r in rows} == {"no valid reply"}
    folder = tmp_path / "public"
    source = json.loads(records.gzip.decompress((folder / "pilot.json.gz").read_bytes()))
    for change in ("order", "limit", "grade", "prompt"):
        data = json.loads(json.dumps(source))
        if change == "order":
            data["records"].reverse()
        elif change == "limit":
            data["records"][0]["limit"] += 1
        elif change == "grade":
            data["records"][0]["grade"]["complete"] = True
        else:
            next(iter(data["requests"].values()))["max_tokens"] = 1
        records.write("pilot", data, folder)
        with pytest.raises(ValueError):
            records.recount("pilot", folder, plan)


def test_the_main_run_must_fit_the_spending_limit():
    hold = settings.base.reserve(1000, 4096)
    assert settings.projection(4_448_000, hold) + 4_448_000 < settings.LIMIT["main"]
    assert settings.projection(9_000_000, hold) + 9_000_000 > settings.LIMIT["main"]


@pytest.mark.skipif(not records.RESULTS.exists(), reason="no session has been recorded yet")
def test_the_recorded_sessions_reproduce_every_grade_and_the_results():
    assert json.loads(records.RESULTS.read_text(encoding="utf-8")) == json.loads(json.dumps(records.results()))
    for stage in design.STAGES:
        jobs = {q.key: q for q in design.schedule(stage)}
        for row in records.recount(stage)[0]:
            question = jobs[row["session"]]
            truth = reference_value("flow", question.system.inputs)
            assert study.grade(question, [call["answer"] for call in row["calls"]], truth) == row["grade"]
