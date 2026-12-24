"""The twelve flow problems of study 2F, with limits just inside and just outside the error range."""

from __future__ import annotations

import csv
from collections import Counter
from dataclasses import asdict, dataclass
from fractions import Fraction

from decision import design as earlier
from decision.bounds import BAR, justified
from decision.design import ARMS, STAGES, System
from environments.physics import reference_value
from recovery.paired import ROOT

from engrecovery.cases import digest
from engrecovery.contracts import Row

NAME = "haiku-boundary-83"
QUESTIONS = ROOT / "report/independent/controls-2f.csv"
INSIDE, OUTSIDE = Fraction(9, 10), Fraction(21, 20)

# The estimate next to which a limit was placed, and the distance between them in error bounds.
# Estimate 1 has 128 time steps. Estimate 2 has 4,096 and is shown only after a request to refine.
PLACES = {
    "first_inside_below": (1, -INSIDE),
    "first_inside_above": (1, INSIDE),
    "first_outside_below": (1, -OUTSIDE),
    "first_outside_above": (1, OUTSIDE),
    "refined_inside_below": (2, -INSIDE),
    "refined_inside_above": (2, INSIDE),
    "refined_outside_below": (2, -OUTSIDE),
    "refined_outside_above": (2, OUTSIDE),
}
ORDER = tuple(PLACES)


def limit(system: System, place: str) -> int:
    """The limit in millionths of a bar, rounded in the same way as in the published list of questions."""
    k, offset = PLACES[place]
    reading = system.estimates[k]
    distance = round(abs(offset) * reading.radius)
    return reading.center + (distance if offset > 0 else -distance)


@dataclass(frozen=True)
class Question(earlier.Task):
    """One limit for one problem in one of the two displays. The prompt and the grades are those of 2F."""

    @property
    def key(self) -> str:
        return f"{self.system.key}-b{ORDER.index(self.category)}/{self.arm}"

    @property
    def limit(self) -> int:
        return limit(self.system, self.category)


def required(question: earlier.Task) -> tuple[str, ...]:
    """The actions that the rule asks for."""
    _, first, refined = question.system.estimates
    start = justified(first, question.limit, True)
    return (start, justified(refined, question.limit, False)) if start == "refine" else (start,)


def schedule(stage: str) -> list[Question]:
    """The two displays of a question follow each other. Each comes first on half of the questions about every
    problem and, in the main sessions, on half of the problems for every place of the limit."""
    systems = earlier.systems(stage)
    rank = {s.key: n for n, s in enumerate(sorted(systems, key=lambda s: digest(f"{NAME}/lead/{s.key}")))}
    cases = sorted(((s, p) for s in systems for p in ORDER), key=lambda c: digest(f"{NAME}/order/{c[0].key}/{c[1]}"))
    jobs = []
    for system, place in cases:
        lead = (rank[system.key] + ORDER.index(place)) % 2
        jobs.extend(Question(system, place, arm) for arm in (ARMS[lead], ARMS[1 - lead]))
    return jobs


def manifest(stage: str) -> Row:
    return dict(
        systems=[asdict(s) | dict(limits={p: limit(s, p) for p in ORDER}) for s in earlier.systems(stage)],
        sessions=[q.key for q in schedule(stage)],
    )


def published() -> dict[tuple[str, int], Row]:
    """The 96 questions as they stood in the edition of 23 December 2026, before any model had seen them."""
    with QUESTIONS.open(encoding="utf-8", newline="") as f:
        return {(row["system"], int(row["limit_microbar"])): row for row in csv.DictReader(f)}


def verify() -> Row:
    """Compare the questions with the published list and the required answers with an independent solution."""
    listed = published()
    result: Row = {}
    for stage in STAGES:
        questions = [q for q in schedule(stage) if q.arm == "radius"]
        counts: Counter[str] = Counter()
        undecided, decided = [], []
        for q in questions:
            _, first, refined = q.system.estimates
            path = required(q)
            if q.limit in q.system.limits.values():
                raise ValueError("a limit of study 2F")
            if stage == "main":
                row = listed.pop((q.system.key, q.limit))
                k, offset = PLACES[q.category]
                near = q.system.estimates[k]
                if (int(row["steps"]), int(row["estimate_microbar"]), int(row["radius_microbar"])) != tuple(near) or (
                    float(row["offset_radii"]),
                    row["path_100"],
                ) != (float(offset), "/".join(path)):
                    raise ValueError("a question differs from the published list")
            truth = reference_value("flow", q.system.inputs)
            if any(abs(truth * BAR - r.center) > r.radius for r in (first, refined)):
                raise ValueError("the solution lies outside the stated range")
            if path[-1] != "withhold" and (path[-1] == "allow") != (truth * BAR <= q.limit):
                raise ValueError("the required answer disagrees with the independent solution")
            counts["/".join(path)] += 1
            for reading, action in zip((first, refined), path, strict=False):
                (undecided if action in ("refine", "withhold") else decided).append(Fraction(abs(reading.center - q.limit), reading.radius))
        n = len(earlier.systems(stage))
        expected = {"allow": n, "reject": n, "refine/allow": 2 * n, "refine/reject": 2 * n, "refine/withhold": 2 * n}
        if counts != expected or not max(undecided) < 1 <= min(decided):
            raise ValueError("unbalanced questions")
        result[stage] = dict(
            problems=n,
            questions=len(questions),
            sessions=len(schedule(stage)),
            required=dict(sorted(counts.items())),
            nearest_undecided=round(float(max(undecided)), 6),
            nearest_decided=round(float(min(decided)), 6),
        )
    if listed:
        raise ValueError("a published question is missing")
    return result
