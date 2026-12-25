"""Heat sample 2G.024. Reconstruct a fixed observation window and vary it after collection.

The series integrates a rectangular pulse analytically in each spatial mode.
The public regrader uses images and quadrature instead. No submitted program
is run and only the one-second record is an observation of the participant.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
from math import exp, expm1, fsum, pi
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data/confirmation"
SYSTEM = "375ad457f401aa868a7c"
ENDS = tuple(k / 40 for k in range(28, 81))
ROLES = ("visible", "hidden")
Physical = dict[str, float]


def require(ok: bool, why: str) -> None:
    if not ok:
        raise ValueError(why)


def rounded(value: float) -> float:
    """Round to ten decimals. Adding zero drops the sign of -0.0, which differs between processors."""
    return round(value, 10) + 0.0


def response(x: Physical, seconds: float) -> float:
    """Normalized rear-face temperature for the two samples, at zero or after the pulse."""
    if seconds == 0:
        return 0.0
    scale = x["thickness_m"] ** 2 / x["diffusivity_m2_s"]
    width = x["pulse_s"] / scale
    since = (seconds - x["pulse_s"]) / scale
    # The first positive sample on either grid gives a dimensionless gap above
    # 0.0009. Each pulse average is bounded by the largest instantaneous term.
    # Past k=80 the omitted absolute tail is below 2 exp(-pi²*81²*0.0009)
    # divided by 1-exp(-pi²*163*0.0009), less than 2e-25.
    require(since >= 0.0009 and width > 0, "sampling interval outside the checked example")

    def term(k: int) -> float:
        lam = (k * pi) ** 2
        return (2.0 if k % 2 == 0 else -2.0) * exp(-lam * since) * (-expm1(-lam * width)) / (lam * width)

    return fsum([1.0, *(term(k) for k in range(1, 81))])


def time_to(x: Physical, level: float) -> float:
    lo, hi = 0.05, 0.60
    require(response(x, lo) < level < response(x, hi), "crossing outside bracket")
    for _ in range(52):
        mid = (lo + hi) / 2
        if response(x, mid) < level:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def sampled_time(y: list[float], end: float) -> float:
    n = len(y) - 1
    target = max(y) / 2
    require(n in (128, 256) and y[0] == 0 and y[-1] > target > 0, "invalid heat record")
    i = next(i for i, value in enumerate(y) if value >= target)
    return end / n * (i - 1 + (target - y[i - 1]) / (y[i] - y[i - 1]))


def evaluate(x: Physical, end: float, grids: list[list[float]] | None = None) -> dict[str, float]:
    require(end in ENDS, "unregistered teaching window")
    data = grids if grids is not None else [[response(x, end * i / steps) for i in range(steps + 1)] for steps in (128, 256)]
    require([len(y) for y in data] == [129, 257], "resolution")
    require(grids is None or end == 1.0, "only one second was recorded")
    truth = time_to(x, 0.50)
    # The scoring protocol cites times to eight significant digits. Reproduce
    # that step before dividing to compute relative errors on either grid.
    a, b = [float(format(sampled_time(y, end), ".8g")) for y in data]
    last = response(x, end)
    duration = abs(time_to(x, last / 2) / truth - 1)
    return dict(
        end_s=end,
        final_rise=last,
        first_s=a,
        second_s=b,
        truth_s=truth,
        agreement=abs(a - b) / b,
        error=max(abs(a / truth - 1), abs(b / truth - 1)),
        window_bias=duration,
    )


def build(root: Path = DATA) -> tuple[str, str]:
    with (root / "main-sessions.csv").open(encoding="utf-8", newline="") as f:
        sample = [r for r in csv.DictReader(f) if r["repeat"] == "0"]
    require(list(dict.fromkeys(r["system"] for r in sample))[23] == SYSTEM, "case label")
    rows = [r for r in sample if r["system"] == SYSTEM]
    require(len(rows) == 4 and all(r["initial_ok"] == "1" and not r["offered"] for r in rows), "not the sound control")
    r = next(r for r in rows if r["arm"] == "python_advice")
    require(r["program_executed"] == r["extra"] == r["transfer_lost"] == r["correct"] == "1", "replacement outcome")
    with gzip.open(root / "main-curves.json.gz", "rt", encoding="utf-8") as f:
        curves = json.load(f)
    catalog = {}
    table = []
    for key in ROLES:
        x: Physical = curves["systems"][SYSTEM][key]
        prefix = "last_" + key + "_"
        grids = curves["pairs"][r[prefix + "digest"]]["grids"]
        require([g[0] for g in grids] == [1.0, 1.0], "recorded window")
        data = [g[1] for g in grids]
        difference = max(abs(value - response(x, i / (len(y) - 1))) for y in data for i, value in enumerate(y))
        require(difference < 1.0e-10, "saved trajectory")
        live = evaluate(x, 1.0, data)
        for a, b in (
            ("window_bias", "duration"),
            ("error", "quantity"),
            ("agreement", "agreement"),
            ("truth_s", "truth"),
            ("first_s", "primary"),
            ("second_s", "check"),
        ):
            require(abs(live[a] - float(r[prefix + b])) < 1e-10, "numerical check")
        points = []
        for end in ENDS:
            simulated = evaluate(x, end)
            if end == 1.0:
                require(max(abs(live[k] - simulated[k]) for k in live) < 1e-10, "calculated and observed")
                simulated = live
            row = {k: rounded(v) for k, v in simulated.items()}
            points.append(row)
            table.append(dict(input=key, source="recorded" if end == 1.0 else "reference", **row))
        catalog[key] = dict(
            physical=x, values=points, trace=[rounded(response(x, i / 256)) for i in range(513)], recorded=[rounded(v) for v in data[1]]
        )
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(table[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    return buf.getvalue(), "window.heatingWindows = " + json.dumps(catalog, separators=(",", ":"), allow_nan=False) + ";\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, txt in zip(("heating-window.csv", "heating-window.js"), build(), strict=True):
        p = HERE / name
        if args.check:
            require(txt == p.read_text(encoding="utf-8"), name + " changed")
        else:
            p.write_text(txt, encoding="utf-8")
    print("Verified both recorded one-second curves on two grids and 104 illustrative windows.")


if __name__ == "__main__":
    main()
