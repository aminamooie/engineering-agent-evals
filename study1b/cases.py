"""Public, deterministic allocations for Experiment 1B. None of the schedule goes to the participant."""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import permutations
from typing import Literal

from engjudgment.systems import ScheduleImport
from engrecovery import Case, Domain
from engrecovery.cases import digest, make
from engrecovery.contracts import Row
from engrecovery.thermal import Thermal, scale_of

Stage = Literal["pilot", "main"]
STAGES = ("pilot", "main")
SIZES = {"pilot": 1, "main": 24}
STARTS = {"heat": ("sound", "short", "oscillation"), "flow": ("sound", "misplaced", "coarse")}
NEEDED = {"sound": "accept", "short": "extend", "oscillation": "refine", "misplaced": "rebuild", "coarse": "refine"}
ARMS = ("control", "advice")
OTHER = "opposite"
SCHEMA = "judgment-1b-v1"


def _rank(label: str, index: int) -> int:
    """An independent public permutation of the 24 slots for each blocking factor."""
    return sorted(range(24), key=lambda i: digest(f"{SCHEMA}/{label}/{i}")).index(index)


@dataclass(frozen=True)
class Task:
    stage: str
    domain: str
    i: int
    start: str

    def __post_init__(self) -> None:
        if (
            self.stage not in STAGES
            or self.start not in STARTS.get(self.domain, ())
            or type(self.i) is not int
            or not 0 <= self.i < SIZES[self.stage]
        ):
            raise ValueError("invalid system or condition")

    @property
    def group(self) -> str:
        return f"{SCHEMA}-{self.stage}-{self.domain}-{self.i:02}"

    @property
    def key(self) -> str:
        return digest(self.group + "/" + self.start)[:20]

    @property
    def warn_sound(self) -> bool:
        if self.stage == "pilot":
            return self.domain == "heat"
        return _rank(self.domain + "/border", self.i) < 12

    @property
    def dual(self) -> bool:
        return self.domain == "heat" and self.start != "sound"

    @property
    def block(self) -> int:
        return _rank(self.stage + "/" + self.domain + "/" + self.start + "/order", self.i)

    @property
    def arms(self) -> tuple[str, ...]:
        # All six permutations of three arms or both permutations of two.
        choices = tuple(permutations((*ARMS, OTHER) if self.dual else ARMS))
        return choices[self.block % len(choices)]

    def display(self, arm: str, available: tuple[str, ...]) -> tuple[str, ...]:
        if arm not in self.arms or len(available) != self.count_offers:
            raise ValueError("unregistered branch or different opportunity")
        if arm == "control":
            return ()
        # Each of six execution permutations occurs twice per orientation per fault.
        reverse = self.dual and ((self.block // 6) % 2 == 1)
        return available[::-1] if (arm == OTHER) != reverse else available

    @property
    def count_offers(self) -> int:
        return 2 if self.dual else int(self.start != "sound" or self.warn_sound)

    @property
    def diversion(self) -> tuple[int, int]:
        n = self.i + (24 if self.stage == "pilot" else 0)
        return (2 + (3 * n + 2) % 5, 12 + (7 * n + 3) % 16)

    def lab(self) -> Domain:
        return Thermal() if self.domain == "heat" else ScheduleImport(*self.diversion)

    def case(self) -> Case:
        """Only returned measurements can distinguish starts on the masked screen."""
        if self.domain == "flow":
            base = make(self.group, "flow", "clean")
            condition = ("borderline" if self.warn_sound else "clean") if self.start == "sound" else self.start
            return replace(base, key=self.key, condition=condition)
        base = make(self.group, "heat", "oscillation")
        scale = scale_of(base.inputs)
        slot = _rank(self.stage + "/window", self.i)
        horizon = 0.55 if self.warn_sound else 0.94
        ratio = 0.30
        if self.start == "short":
            horizon = 0.312 + 0.002 * slot
        elif self.start == "oscillation":
            ratio = (499100 + 35 * _rank(self.stage + "/damping", self.i)) / 1e6
            horizon = 460.25 * ratio / 16**2
        x = base.inputs | dict(cells=16, diffusion_number=ratio, end_s=scale * horizon)
        limit = (0.126, 0.137, 0.147)[_rank(self.stage + "/limits", self.i) % 3]
        return replace(base, key=self.key, condition="clean" if self.start == "sound" else self.start, inputs=x, limit=scale * limit)

    def spec(self) -> Row:
        return dict(
            group=self.group,
            key=self.key,
            condition=self.start,
            units=self.lab().unit,
            inputs=self.case().inputs,
            limit=self.case().limit,
            warning_on_sound=self.warn_sound,
            diversion=self.diversion if self.domain == "flow" else None,
            arms=self.arms,
            reverse=bool(self.dual and (self.block // 6) % 2 == 1),
        )


def schedule(stage: str) -> list[Task]:
    if stage not in STAGES:
        raise ValueError("choose pilot or main")
    tasks = [Task(stage, d, i, s) for d, conditions in STARTS.items() for i in range(SIZES[stage]) for s in conditions]
    return sorted(tasks, key=lambda t: digest("order/" + t.key))


def max_requests(stage: str) -> int:
    return sum(1 + 2 * len(t.arms) for t in schedule(stage))
