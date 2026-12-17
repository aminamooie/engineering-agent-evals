"""Protocol and offline analysis for the warning experiment. No provider is imported here."""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from engrecovery import Session, schedule
from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "recovery/registry.json"
MODEL = "claude-opus-5-5"
EFFORT = "medium"
OUTPUT = 2048
PILOT_CAP = 2.0
TOTAL_CAP = 25.0
STAGES = ("pilot", "main")
METRICS = (
    "success",
    "decision_correct",
    "accurate",
    "supported",
    "unsupported_answer",
    "wrong_deferral",
    "justified_deferral",
    "recovered",
    "spoiled",
    "visible_advice_before_recovery",
    "retries",
    "unnecessary",
    "false_warnings",
)
Participant = Callable[[str, int, Row], Row]


def hashed(data: object) -> str:
    return hashlib.sha256(canonical(data).encode()).hexdigest()


def inventory() -> Row:
    files = [
        *sorted((ROOT / "src/engrecovery").glob("*.py")),
        *sorted((ROOT / "src/engevals").glob("*.py")),
        *sorted((ROOT / "src/checked_flash").glob("*.py")),
        *(
            ROOT / "recovery" / name
            for name in ("__init__.py", "paired.py", "participant.py", "trial.py", "test_trial.py", "test_evidence.py", "test_physics.py")
        ),
        ROOT / "recovery/METHODS.md",
        ROOT / "recovery/DESIGN.md",
        ROOT / "recovery/STUDY.md",
        ROOT / "pylock.toml",
        ROOT / "pyproject.toml",
    ]
    return dict(
        schema=1,
        participant=MODEL,
        effort=EFFORT,
        max_output=OUTPUT,
        ordered_case_sha256={k: hashed([(asdict(case), side) for case, side in schedule(k)]) for k in STAGES},
        files={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
    )


def registered() -> str:
    actual = inventory()
    anchors = re.findall(r"recovery/registry.json SHA-256 = ([a-f0-9]{64})", (ROOT / "prereg/AMENDMENTS.md").read_text())
    if not anchors or anchors[-1] != hashlib.sha256(REGISTRY.read_bytes()).hexdigest():
        raise ValueError("the paired registry differs from its dated amendment")
    if decode(REGISTRY.read_text()) != actual:
        raise ValueError("the paired study code, instructions or cases differ from the registry")
    return hashed(actual)


def parse_answer(text: str, stop: str) -> Row:
    """One complete object. Invalid model responses end that episode as a failure."""
    if stop != "end_turn":
        return {}
    try:
        return decode(text)
    except (ValueError, TypeError):
        return {}


def experiment(stage: str, choose: Participant, *, replay_only: bool = False) -> tuple[list[Row], list[Row]]:
    """Order, starting observation and limits are identical for every participant."""
    if stage not in STAGES:
        raise ValueError("stage must be pilot or main")
    records: list[Row] = []
    grades: list[Row] = []
    for case, side in schedule(stage):
        session = Session(case, side)
        while not session.ending:
            try:
                answer = choose(case.key + "/" + side, len(session.actions) + 1, session.observation())
            except NoMoreRecords:
                if replay_only:
                    return records, grades
                raise
            session.take(answer)
        records.append(session.record())
        grades.append(session.result())
    return records, grades


class NoMoreRecords(Exception):
    """Replay reached a real, unfinished boundary."""


def sign(wins: int, losses: int) -> float:
    n = wins + losses
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(wins, losses) + 1)) / 2**n)


def summarize(stage: str, grades: list[Row], *, observed: bool = False) -> Row:
    """Only the complete named main comparison from a live journal qualifies for inference."""
    if stage not in STAGES:
        raise ValueError("unknown stage")
    plan = [(c.key, side) for c, side in schedule(stage)]
    if [(r["case"], r["side"]) for r in grades] != plan[: len(grades)]:
        raise ValueError("duplicated, unknown, missing or reordered session")
    outcomes = dict(plain_only=0, advice_only=0, both=0, neither=0)
    for i in range(0, len(grades) - 1, 2):
        passed = {r["side"] for r in grades[i : i + 2] if r["success"]}
        key = "both" if len(passed) == 2 else next(iter(passed)) + "_only" if passed else "neither"
        outcomes[key] += 1
    complete = len(grades) == len(plan)
    counts = {}
    for side in ("plain", "advice"):
        subset = [r for r in grades if r["side"] == side]
        counts[side] = dict(
            completed=len(subset),
            **{k: sum(r[k] for r in subset) for k in METRICS},
            work_by_domain={d: sum(r["work"] for r in subset if r["domain"] == d) for d in ("heat", "flow")},
        )
        if side == "advice":
            counts[side]["missed_warnings"] = sum(r["missed_warnings"] for r in subset)
    # These counts are descriptive even on the complete study. Count cases, not individual trials, for comparison.
    changes = []
    for i in range(0, len(grades) - 1, 2):
        by_side = {r["side"]: r for r in grades[i : i + 2]}
        a, p = by_side["advice"], by_side["plain"]
        if a["success"] == p["success"]:
            continue
        winner, loser = (a, p) if a["success"] else (p, a)
        if winner["justified_deferral"]:
            distinction = "justified deferral"
        elif not loser.get("answered"):
            distinction = "no valid answer on losing side"
        elif not loser["decision_correct"]:
            distinction = "decision changed"
        else:
            distinction = "same decision, different support or reporting"
        changes.append(dict(case=winner["case"], domain=winner["domain"], winner=winner["side"], difference=distinction))
    summary: Row = dict(
        stage=stage,
        source="live journal" if observed else "scripted rehearsal",
        completed=len(grades),
        planned=len(plan),
        paired=len(grades) // 2,
        complete=complete,
        counts=counts,
        paired_counts=outcomes,
        discordant=changes,
        inference=None,
    )
    if observed and complete and stage == "main":
        a, p = outcomes["advice_only"], outcomes["plain_only"]
        probability = sign(a, p)
        summary["inference"] = dict(
            advice_minus_plain=(a - p) / (len(plan) // 2),
            two_sided_p=probability,
            result="inconclusive" if probability > 0.05 else "advice" if a > p else "plain",
        )
    return summary
