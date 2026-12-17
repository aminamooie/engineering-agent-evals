"""A citation identifies an actual reading before any new calculation is shown."""

from __future__ import annotations

from engrecovery.contracts import Row, agreement

GRIDS = ("primary", "check")
FINDINGS = {
    "heat": {
        "sound": "I can use these calculations.",
        "window": "The record ends before a smooth rise has settled.",
        "reversal": "The simulated temperature falls after a peak.",
        "unsure": "I have no diagnosis.",
    },
    "flow": {
        "sound": "I can use these calculations.",
        "location": "A cell with no well appears to produce fluid.",
        "resolution": "The two time resolutions disagree.",
        "unsure": "I have no diagnosis.",
    },
}


def selectors(domain: str) -> dict[str, str]:
    keys = {"none": "No suspect reading."}
    if domain == "flow":
        keys["agreement"] = "Absolute difference divided by the finer drawdown."
    for grid in GRIDS:
        if domain == "heat":
            keys[f"{grid}.end_rise"] = f"Final normalized rise on {grid}."
            keys[f"{grid}.largest_drop"] = f"Largest drop from a previous high on {grid}."
        else:
            for cell in range(1, 8):
                keys[f"{grid}.cell.{cell}"] = f"Cell {cell} residual on {grid} as a fraction of withdrawal."
    return keys


def balances(readings: Row, grid: str) -> list[float]:
    """Residual = storage change minus expected net inflow. Extra withdrawal is negative."""
    r = readings[grid]
    through = [readings["injected_m3"], *r["face_volume_m3"], readings["withdrawn_m3"]]
    if len(through) != 8 or len(r["storage_change_m3"]) != 7 or not readings["withdrawn_m3"] > 0:
        raise ValueError("expected seven cells and positive production")
    return [(dv - (through[i] - through[i + 1])) / readings["withdrawn_m3"] for i, dv in enumerate(r["storage_change_m3"])]


def measured(domain: str, initial: Row) -> dict[str, float | None]:
    """Only public, rounded readings enter this table. No case coordinates or fault names."""
    r = initial["readings"]
    values: dict[str, float | None] = {"none": None}
    if domain == "flow":
        values["agreement"] = agreement(initial)
        for grid in GRIDS:
            for cell, residual in enumerate(balances(r, grid), start=1):
                values[f"{grid}.cell.{cell}"] = residual
    elif domain == "heat":
        for grid in GRIDS:
            for item in ("end_rise", "largest_drop"):
                values[f"{grid}.{item}"] = r[grid][item]
    else:
        raise ValueError("unknown domain")
    return values


def signs(domain: str, initial: Row) -> dict[str, tuple[str, ...]]:
    """Qualifying observations for this controlled exercise. These are not general solver tolerances."""
    r = initial["readings"]
    values = measured(domain, initial)
    if domain == "flow":
        return dict(
            location=tuple(
                k for k, x in values.items() if ".cell." in k and 2 <= int(k.rsplit(".", 1)[1]) <= 6 and x is not None and x < -0.0025
            ),
            resolution=("agreement",) if agreement(initial) > 0.005 else (),
        )
    falls = tuple(f"{g}.largest_drop" for g in GRIDS if r[g]["largest_drop"] > 0.005)
    return dict(
        window=tuple(f"{g}.end_rise" for g in GRIDS if not falls and r[g]["end_rise"] < 0.99),
        reversal=falls,
    )


def supports(domain: str, initial: Row, choice: Row, adequate: bool) -> bool:
    if adequate:
        return choice["finding"] == "sound" and choice["reading"] == "none"
    return choice["reading"] in signs(domain, initial).get(choice["finding"], ())
