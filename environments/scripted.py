"""Rehearsal control. Model-provided text never runs through the fixture."""

from __future__ import annotations

from pathlib import Path

from engrecovery.contracts import Row
from engrecovery.session import canonical

from . import flow_program, isolation, physics, thermal_program

PROGRAMS = {"heat": thermal_program, "flow": flow_program}


def source(domain: str) -> str:
    source_path = PROGRAMS[domain].__file__
    if source_path is None:
        raise ValueError("unavailable trusted control")
    return Path(source_path).read_text()


def fixture(code: str, record: Row) -> Row:
    d = "heat" if "thickness_m" in record["physical"] else "flow"
    if code != source(d):
        raise ValueError("offline adapter accepts only the built-in control")
    # Do not interpret code. Invoke a pre-imported, fixed trusted function.
    grids = [PROGRAMS[d].solve(record["physical"], n) for n in record["intervals"]]
    return isolation.receipt(
        code,
        record,
        isolation.FIXTURE,
        dict(
            exit_code=0,
            stdout="\n" + isolation.MARKER + "\n" + canonical(dict(grids=grids)) + "\n",
            stderr="",
            truncated=False,
            timed_out=False,
        ),
    )


def choose(obs: Row) -> Row:
    last = obs["calls"][-1]
    d = "heat" if obs["unit"] == "s" else "flow"
    if len(obs["calls"]) == 1:
        a, b = last["readings"].values()
        change = None
        gap = abs(last["primary"] / last["check"] - 1)
        if d == "heat":
            if max(a["largest_drop"], b["largest_drop"]) > 0.01:
                change = "refine"
            elif min(a["end_rise"], b["end_rise"]) < 0.99:
                change = "extend"
        elif gap > 0.005:
            change = "refine"
        elif "rebuild" in physics.advise(d, obs["physical"], last):
            x = obs["physical"]
            faces = [x["days"] * x["injection_m3_day"], *a["face_volume_m3"], x["days"] * x["withdrawal_m3_day"]]
            if max(abs(v + faces[i + 1] - faces[i]) for i, v in enumerate(a["storage_change_m3"])) > 0.05 * faces[-1]:
                change = "rebuild"
        if change:
            if "python" in obs["available"]:
                return dict(action="python", code=source(d))
            return dict(action="calculate", change=change)
    return dict(action="submit", call=last["call"], value=last["primary"], within_limit=last["primary"] <= obs["limit"])
