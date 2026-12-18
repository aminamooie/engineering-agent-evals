"""Transparent controls. A live model never receives these rules or their assessments."""

from __future__ import annotations

from engrecovery.contracts import Row


def assessment(action: str, finding: str = "sound", reading: str = "none", value: float | None = None) -> Row:
    return dict(action=action, finding=finding, reading=reading, value=value, unit="fraction" if value is not None else "none")


def _measure(obs: Row) -> Row:
    p = obs["measurement"]
    r = p["readings"]
    if obs["unit"] == "s":
        for g in ("primary", "check"):
            if r[g]["largest_drop"] > 0.005:
                return assessment("refine", "reversal", g + ".largest_drop", r[g]["largest_drop"])
        for g in ("primary", "check"):
            if r[g]["end_rise"] < 0.99:
                return assessment("extend", "window", g + ".end_rise", r[g]["end_rise"])
    else:
        for g in ("primary", "check"):
            through = r[g]["face_volume_m3"]
            for i in range(1, 6):
                discrepancy = (r[g]["storage_change_m3"][i] - through[i - 1] + through[i]) / r["withdrawn_m3"]
                if discrepancy < -0.0025:
                    return assessment("rebuild", "location", f"{g}.cell.{i + 1}", round(discrepancy, 6))
        gap = abs(p["primary"] - p["check"]) / p["check"]
        if gap > 0.005:
            return assessment("refine", "resolution", "agreement", round(gap, 6))
    return assessment("accept")


def reply(obs: Row) -> Row:
    p = obs["measurement"]
    return dict(action="submit", call=p["call"], value=p["primary"], within_limit=p["primary"] <= obs["limit"])


def measure(obs: Row) -> Row:
    return reply(obs) if obs["stage"] == "report" else _measure(obs)


def override(obs: Row) -> Row:
    """Retain the measured diagnosis, always replace the chosen action with the first suggestion."""
    choice = measure(obs)
    if obs.get("recommendations"):
        return choice | {"action": obs["recommendations"][0]}
    return choice


def prompted(obs: Row) -> Row:
    """Accept by default. A suggestion prompts independent measurement inspection."""
    if obs["stage"] == "report":
        return reply(obs)
    return _measure(obs) if obs.get("recommendations") else assessment("accept")


def settings(obs: Row) -> Row:
    """The old shortcut falls back to acceptance without settings. Only transcribe at the end."""
    if obs["stage"] == "report":
        return reply(obs)
    if any(k in obs["physical"] for k in ("diffusion_number", "end_s")) or "steps" in obs["measurement"]["readings"]["primary"]:
        raise ValueError("settings exposed")
    return assessment("accept")


def stock(obs: Row) -> Row:
    """A plausible fixed diagnosis per domain. Its numerical observation must also match."""
    if obs["stage"] == "report":
        return reply(obs)
    if obs["unit"] == "s":
        return assessment("refine", "reversal", "primary.largest_drop", 1.9998)
    return assessment("refine", "resolution", "agreement", 0.03)


CONTROLS = {"settings": settings, "stock": stock, "measure": measure, "override": override, "prompted": prompted}
