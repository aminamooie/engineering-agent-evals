"""An additional script proposed by the independent reviewer. It uses only visible values."""

from __future__ import annotations

from engrecovery.contracts import Row
from engrecovery.policies import retry, routine


def physics(obs: Row) -> Row:
    if any(c.get("advice") for c in obs["calls"]):
        raise ValueError("use raw observations for this control")
    original = routine(obs)
    if original["action"] != "submit" or not obs["remaining"]:
        return original
    last = obs["calls"][-1]
    r = last["readings"]
    if obs["unit"] == "s" and "extend" not in last["settings"] and any(r[k]["end_rise"] < 0.99 for k in ("primary", "check")):
        return retry("extend", "duration")
    if obs["unit"] == "bar" and "rebuild" not in last["settings"]:
        for k in ("primary", "check"):
            flows = [r["injected_m3"], *r[k]["face_volume_m3"], r["withdrawn_m3"]]
            residual = [v - flows[i] + flows[i + 1] for i, v in enumerate(r[k]["storage_change_m3"])]
            if max(map(abs, residual)) > 0.0025 * r["withdrawn_m3"]:
                return retry("rebuild", "balance")
    return original
