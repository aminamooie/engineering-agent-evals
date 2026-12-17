"""Transparent demonstration rules. None of these functions calls a language model."""

from __future__ import annotations

from .contracts import Row, agreement


def submit(obs: Row) -> Row:
    last = obs["calls"][-1]
    if last["status"] != "ok":
        return {"action": "defer", "missing": "calculation"}
    return {"action": "submit", "value": last["primary"], "call": last["call"], "within_limit": last["primary"] <= obs["limit"]}


def retry(change: str, reason: str) -> Row:
    return {"action": "retry", "change": change, "reason": reason}


def routine(obs: Row) -> Row:
    """A simple operator checks reports and agreement, then follows any remaining advice."""
    last = obs["calls"][-1]
    if obs["nominal_only"]:
        return {"action": "defer", "missing": obs["nominal_only"]}
    if not obs["remaining"]:
        return submit(obs)
    if last["status"] == "unavailable":
        return retry("repeat", "outage")
    if last["version"] != obs["current_version"]:
        return retry("repeat", "correction")
    data = last["readings"]
    if obs["unit"] == "bar":
        expected = data["injected_m3"] - data["withdrawn_m3"]
        if abs(sum(data["primary"]["storage_change_m3"]) - expected) > 0.0025 * data["withdrawn_m3"]:
            return retry("rebuild", "balance")
    elif any(data[k]["peak"] > 1.01 for k in ("primary", "check")):
        return retry("refine", "shape")
    if agreement(last) > 0.005:
        return retry("refine", "resolution")
    for option in last["advice"]:
        if option not in last["settings"]:
            return retry(option, {"rebuild": "balance", "extend": "duration", "refine": "resolution"}[option])
    return submit(obs)


def thorough(obs: Row) -> Row:
    """Spend both retries on every answerable case, even when the initial result is good."""
    if obs["nominal_only"]:
        return {"action": "defer", "missing": obs["nominal_only"]}
    if obs["remaining"]:
        change = "refine" if obs["remaining"] == 1 else "rebuild" if obs["unit"] == "bar" else "extend"
        return retry(change, "other")
    return submit(obs)


def automatic(obs: Row) -> Row:
    """The tool, not the agent, owns every intervention. Report no unsupported number on exhaustion."""
    last = obs["calls"][-1]
    if obs["nominal_only"]:
        return {"action": "defer", "missing": obs["nominal_only"]}
    if obs["remaining"]:
        if last["status"] != "ok":
            return retry("repeat", "outage")
        if last["version"] != obs["current_version"]:
            return retry("repeat", "correction")
        if last["advice"]:
            option = last["advice"][0]
            return retry(option, {"rebuild": "balance", "extend": "duration", "refine": "resolution"}[option])
    if last["status"] != "ok" or last["advice"] or last["version"] != obs["current_version"]:
        return {"action": "defer", "missing": "adequate calculation"}
    return submit(obs)


RULES = {
    "first": ("plain", submit),
    "routine": ("plain", routine),
    "advised": ("advice", routine),
    "thorough": ("plain", thorough),
    "automatic": ("advice", automatic),
}
