"""Build the heat experiment slider with real numerical calculations for each stop time."""

from __future__ import annotations

import json
from math import isclose

from environments import independent, physics

from engrecovery.cases import make
from engrecovery.contracts import Row
from engrecovery.thermal import Thermal

from . import plateau, plateau_check
from .advice import suggest


def edited(data: Row) -> Row:
    """A deliberately altered copy. Bend the very early rise while preserving the two crossings."""
    return dict(grids=[[end, [v * v / 0.32 if 0 < v < 0.32 else v for v in curve]] for end, curve in data["grids"]])


def generate() -> Row:
    key = plateau_check.identity("fresh", 0)
    slab = make(key, "heat", "clean")
    x = plateau_check.physical("fresh", 0, "near_tolerance")
    ends = sorted([i / 1000 for i in range(140, 441, 5)] + [x["end_s"]])
    reference = physics.reference_value("heat", x)
    rows = []
    for end in ends:
        params = x | dict(end_s=end)
        pair = Thermal().solve(slab, params, frozenset())
        data = physics.sampled("heat", params, pair)
        observations = plateau.measure(data)
        before = suggest("heat", {}, observations)
        after = plateau.review(data)
        original = physics.measure("heat", params, data)
        audit = physics.audit("heat", params, data)
        independent.compare("heat", params, data, audit, original)
        alternate = edited(data)
        audit2 = physics.audit("heat", params, alternate)
        independent.compare("heat", params, alternate, audit2)
        if plateau.measure(alternate) != observations or plateau.review(alternate) != after:
            raise ValueError("early edit changed either crossing or the advice")
        if audit2["tests"] != (audit["tests"] | dict(history=False)) or not audit["tests"]["history"]:
            raise ValueError("unexpected control trajectory")
        fixed = [obs["half_plateau"] for obs in observations["readings"].values()]
        if None in fixed or not all(isclose(t, end, rel_tol=1e-9) for t, _ in data["grids"]):
            raise ValueError("window does not contain both measured crossings")
        relative = [observations[k] for k in ("primary", "check")]
        rows.append(
            dict(
                end=end,
                rise=before.observations["final_rise"],
                trace=[float(f"{a:.9g}") for a in data["grids"][0][1]],
                altered=[float(f"{a:.9g}") for a in alternate["grids"][0][1]],
                curve_error=audit["errors"]["history"],
                altered_error=audit2["errors"]["history"],
                relative=relative,
                fixed=fixed,
                measured=max(abs(a / b - 1) for a, b in zip(relative, fixed, strict=True)),
                actual=audit["errors"]["duration"],
                adequate=audit["passed"],
                old=list(before.actions),
                new=list(after.actions),
            )
        )
    return dict(system=key, physical=physics.physical("heat", x), index=ends.index(x["end_s"]), reference=reference, windows=rows)


if __name__ == "__main__":
    print(json.dumps(generate(), allow_nan=False, separators=(",", ":")))
