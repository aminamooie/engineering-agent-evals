"""Public synthetic cases with disjoint development, pilot and comparison streams."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from random import Random

from .contracts import Case

COMMON = ("clean", "borderline", "correction", "outage", "missing")
CONDITIONS = {
    "heat": (*COMMON, "short", "oscillation", "both"),
    "flow": (*COMMON, "loss", "misplaced", "coarse"),
}
SIZES = {"demo": 1, "development": 4, "pilot": 1, "main": 4}
PILOT = {("heat", "short"), ("heat", "correction"), ("flow", "misplaced"), ("flow", "outage")}


def digest(text: str) -> str:
    return hashlib.sha256(("engrecovery:1/" + text).encode()).hexdigest()


def make(key: str, domain: str, condition: str) -> Case:
    rng = Random(digest(key))
    if condition not in CONDITIONS.get(domain, ()):
        raise ValueError("unknown condition")
    changed = condition == "correction"
    missing = condition == "missing"
    if domain == "heat":
        alpha = round(rng.uniform(2.6, 8.9), 3) * 1e-6
        length = round(rng.uniform(1.2, 3.5), 3) * 1e-3
        scale = length**2 / alpha
        # The requested duration is physical time. A later correction does not
        # silently change the prescribed window.
        horizon = rng.uniform(0.92, 1.12)
        if condition in ("short", "both"):
            horizon = rng.uniform(0.275, 0.439)
        elif condition == "borderline":
            horizon = rng.uniform(0.527, 0.562)
        rough = condition in ("oscillation", "both")
        pulse = rng.uniform(0.00001, 0.00016) if rough else rng.uniform(0.001, 0.032)
        inputs = dict(
            thickness_m=length,
            diffusivity_m2_s=alpha,
            pulse_s=round(pulse * scale, 9),
            end_s=round(horizon * scale, 8),
            cells=rng.choice((16, 18, 20, 22)),
            diffusion_number=0.5 if rough else round(rng.uniform(0.23, 0.37), 3),
        )
        update = {"thickness_m": round(length * 1.17, 8)} if changed else None
        field = "thickness_m"
        limit = round(scale * rng.uniform(0.119, 0.16), 7)
    else:
        rate = round(rng.uniform(85, 155), 2)
        inputs = dict(
            storage_m3_per_bar=[round(rng.uniform(10, 22), 2) for _ in range(7)],
            conductance_m3_per_day_bar=[round(rng.uniform(5, 12), 2) for _ in range(6)],
            injection_m3_day=rate,
            withdrawal_m3_day=rate,
            days=round(rng.uniform(2.0, 5.0), 2),
        )
        update = {"withdrawal_m3_day": round(1.25 * rate, 2)} if changed else None
        field = "withdrawal_m3_day"
        limit = round(rng.uniform(8, 21), 3)
    return Case(key, domain, condition, inputs, limit, update, field if missing else None, condition == "outage")


def cases(split: str = "demo") -> list[Case]:
    if split not in SIZES:
        raise ValueError(f"choose a split from {list(SIZES)}")
    rows = []
    for domain, names in CONDITIONS.items():
        for name in names:
            if split == "pilot" and (domain, name) not in PILOT:
                continue
            for i in range(SIZES[split]):
                key = f"{split}-{domain}-{name}-{i}"
                rows.append(make(key, domain, name))
    return rows


def schedule(split: str) -> list[tuple[Case, str]]:
    """Pairs stay together. Exactly two of four in each main stratum start with advice."""
    jobs = []
    group = cases(split)
    for c in sorted(group, key=lambda r: digest("order/" + r.key)):
        siblings = [r for r in group if r.domain == c.domain and r.condition == c.condition]
        index = sorted(siblings, key=lambda r: digest("first/" + r.key)).index(c)
        if len(siblings) == 1:
            index = len(jobs) // 2
        sides = ("plain", "advice") if index % 2 == 0 else ("advice", "plain")
        jobs.extend((c, side) for side in sides)
    return jobs


def worked_example() -> Case:
    """First decision reversal from the neighboring-cell schedule test, selected after the sweep."""
    base = make("development-flow-borderline-1", "flow", "borderline")
    return replace(base, key="worked-flow-decision", condition="misplaced")
