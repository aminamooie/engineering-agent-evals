"""Transparent controls. Each function receives the public observation and nothing else."""

from __future__ import annotations

from engrecovery.contracts import Row
from engrecovery.policies import submit
from engrecovery.session import Actor


def decision(action: str, finding: str = "unsure", reading: str = "none") -> Row:
    return {"action": action, "finding": finding, "reading": reading}


def accept(obs: Row) -> Row:
    return submit(obs) if obs["stage"] == "report" else decision("accept", "sound")


def refine(obs: Row) -> Row:
    return submit(obs) if obs["stage"] == "report" else decision("refine")


def change(obs: Row) -> Row:
    return submit(obs) if obs["stage"] == "report" else decision("extend" if obs["unit"] == "s" else "rebuild")


def follow(obs: Row) -> Row:
    """Take the first suggestion without selecting a measurement. Stop when there is no suggestion."""
    if obs["stage"] == "report":
        return submit(obs)
    advice = obs["calls"][0]["advice"]
    return decision(advice[0]) if advice else accept(obs)


def examine(obs: Row) -> Row:
    """Inspect the raw physical readings. This rule cannot access the numerical reference."""
    if obs["stage"] == "report":
        return submit(obs)
    first = obs["calls"][0]
    r = first["readings"]
    if obs["unit"] == "s":
        # A low endpoint during an oscillation is different from a smooth, truncated rise.
        for g in ("primary", "check"):
            if r[g]["largest_drop"] > 0.005:
                return decision("refine", "reversal", f"{g}.largest_drop")
        for g in ("primary", "check"):
            if r[g]["end_rise"] < 0.99:
                return decision("extend", "window", f"{g}.end_rise")
    else:
        for g in ("primary", "check"):
            f = r[g]["face_volume_m3"]
            for j in range(1, len(f)):
                removed = f[j - 1] - f[j] - r[g]["storage_change_m3"][j]
                if removed > 0.0025 * r["withdrawn_m3"]:
                    return decision("rebuild", "location", f"{g}.cell.{j + 1}")
        if abs(first["primary"] - first["check"]) > 0.005 * first["check"]:
            return decision("refine", "resolution", "agreement")
    return accept(obs)


def always_refine(obs: Row) -> Row:
    """Keep the same observations as examine but ignore them when choosing the action."""
    result = examine(obs)
    return result | {"action": "refine"} if obs["stage"] == "inspect" else result


def defer_to_first(obs: Row) -> Row:
    """Inspect the data and then let the first suggestion override the chosen action."""
    result = examine(obs)
    if obs["stage"] == "inspect" and obs["calls"][0]["advice"]:
        return result | {"action": obs["calls"][0]["advice"][0]}
    return result


CONTROLS: dict[str, Actor] = {
    "accept": accept,
    "refine": refine,
    "change": change,
    "follow": follow,
    "fixed": always_refine,
    "override": defer_to_first,
    "examine": examine,
}
