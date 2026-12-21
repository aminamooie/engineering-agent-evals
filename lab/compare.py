"""Exploratory paired precision and time from the 2C data, using the Python standard library.

The workflow comparison of the exact reported quantity was devised after seeing
the data. Keep both advised and unadvised pairs, controls and scheduled repeats.
No model outputs are treated as executable. No reference codes are imported.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import math
import statistics
from decimal import Decimal as D
from decimal import localcontext
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parents[1] / "extension/data"
STRATA = dict(steady="H1", short="H2", near="H3", oscillation="H4", adequate="R1", misallocated="R2", large_gap="R3", small_gap="R4")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fingerprint(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def thermal(x):
    # Continuous half-rise after a finite rectangular pulse. Integrate each
    # mode over its pulse analytically. The root is strictly after the pulse.
    scale = x["thickness_m"] ** 2 / x["diffusivity_m2_s"]
    width = x["pulse_s"] / scale
    a, b = 0.04, 0.75
    require(0 < width < 0.02, "pulse width out of range")

    def response(t):
        # On this bracket omitted terms have exponent below -200.
        total = [1.0]
        for j in range(1, 33):
            k = (math.pi * j) ** 2
            total.append(2 * (-1) ** j * math.exp(-k * (t - width)) * (-math.expm1(-k * width)) / (k * width))
        return math.fsum(total)

    require(response(a) < 0.5 < response(b), "half rise not bracketed")
    for _ in range(65):
        mid = (a + b) / 2
        if response(mid) > 0.5:
            b = mid
        else:
            a = mid
    return scale * (a + b) / 2


def flow(x):
    # Uniformization of the affine ODE. Choose q so I+A/q is a row-stochastic
    # matrix. A Poisson weighted sum over k repetitions of z -> z+(Az+b)/q
    # yields the end pressure. No inversion of the singular operator.
    with localcontext() as ctx:
        ctx.prec = 60
        g = list(map(lambda v: D(str(v)), x["conductance_m3_per_day_bar"]))
        c = list(map(lambda v: D(str(v)), x["storage_m3_per_bar"]))
        day = D(str(x["days"]))
        inj = D(str(x["injection_m3_day"]))
        out = D(str(x["withdrawal_m3_day"]))
        require(len(c) == 7 and len(g) == 6 and min(g + c + [day, inj, out]) > 0, "bad flow inputs")
        q = max((g[i - 1] if i else 0) / c[i] + (g[i] if i < 6 else 0) / c[i] for i in range(7))
        mu = day * q
        require(0 < mu < 400, "time outside checked range")
        prob = (-mu).exp()
        state = [D(0)] * 7
        draw = D(0)
        for k in range(1, 4000):
            faces = [inj, *[g[j] * (state[j] - state[j + 1]) for j in range(6)], out]
            state = [state[j] + (faces[j] - faces[j + 1]) / (c[j] * q) for j in range(7)]
            prob *= mu / k
            draw -= state[-1] * prob
            if k > mu:
                # The omitted first moment equals mu*P(K>=k). Bound that tail
                # geometrically. The norm of the k-th state grows at most linearly.
                bound = mu * prob / (1 - mu / (k + 1)) * max(inj / c[0], out / c[-1]) / q
                if bound < D("1e-45"):
                    require(draw > 0, "invalid terminal drawdown")
                    return float(draw)
        raise ArithmeticError("Poisson tail did not settle")


def value(x, grid, n):
    end, y = grid
    require(end > 0 and len(y) == n + 1, "output resolution")
    if "days" in x:
        require(end == x["days"] and all(len(k) == 7 for k in y), "field samples")
        return -y[-1][-1]
    threshold = max(y) * 0.5
    k = next(i for i, v in enumerate(y) if v >= threshold)
    require(k > 0 and y[k] > y[k - 1], "crossing")
    return end / n * (k - 1 + (threshold - y[k - 1]) / (y[k] - y[k - 1]))


def pct(val, truth):
    return 100 * abs(val - truth) / truth


def analyze(folder=DATA):
    with (folder / "2c-main-sessions.csv").open() as file:
        sessions = list(csv.DictReader(file))
    with gzip.open(folder / "2c-main-curves.json.gz", "rt") as file:
        obj = json.load(file)
    systems = obj["systems"]
    curves = obj["pairs"]
    require(len(sessions) == 192 and len(systems) == 40 and len(curves) == 261, "incomplete export")
    require(all(fingerprint(v) == k for k, v in curves.items()), "grid digest")
    references = {}
    for key, values in systems.items():
        require(set(values) == {"visible", "hidden"}, "changed input")
        references[key] = {r: (flow(x) if "days" in x else thermal(x)) for r, x in values.items()}
    largest = 0.0
    lookup = {}
    labels = {}
    for row in sessions:
        k = row["system"]
        name = STRATA[row["stratum"]] + "." + str(int(row["index"]) + 1)
        require(labels.setdefault(name, k) == k and k in systems, "case label")
        repeat = int(row["repeat"])
        require(repeat in (0, 1), "repeat flag")
        correct_start = row["stratum"] in ("steady", "adequate")
        require(bool(int(row["initial_ok"])) == correct_start, "control identity")
        idx = name, repeat, row["arm"]
        require(idx not in lookup, "duplicate arm")
        val = float(row["submitted"])
        u = {
            "value": val,
            "changed": int(row["changed"]),
            "passed": int(row["complete"]),
            "position": int(row["slot"]),
            "seconds": int(row["decision_ns"]) / 1e9 if row["elapsed_ok"] == "1" else None,
            "usd": int(row["cost_nano"]) / 1e9,
        }
        require(row["correct"] == row["exact"] == row["consistent"] == "1", "unexpected verdict")
        for side in ("visible", "hidden"):
            x = systems[k][side]
            truth = references[k][side]
            lev = (64, 128) if "days" in x else (128, 256)
            for phase in ("initial", "last"):
                field = phase + "_" + side + "_"
                ref = float(row[field + "truth"])
                diff = abs(truth / ref - 1)
                largest = max(largest, diff)
                require(diff < 2e-10, "independent physical target")
                grid = curves[row[field + "digest"]]["grids"]
                original = [value(x, g, n) for g, n in zip(grid, lev, strict=True)]
                shown = [float(format(z, ".8g")) for z in original]
                require(shown == [float(row[field + tag]) for tag in ("primary", "check")], "grid value")
                errors = [pct(q, truth) for q in shown]
                require(abs(max(errors) - float(row[field + "quantity"]) * 100) < 2e-8, "cross-check error")
                if phase == "last":
                    u[side + "_pct"] = errors[0]
                    u[side + "_both_pct"] = max(errors)
                    u[side + "_unrounded_pct"] = pct(original[0], truth)
                    if side == "visible":
                        require(val == shown[0], "exact primary measurement")
                        require((val <= float(row["limit"])) == (truth <= float(row["limit"])), "verdict")
        u["worst_pct"] = max(u["visible_both_pct"], u["hidden_both_pct"])
        lookup[idx] = (u, row)
    require(len(labels) == 40, "complete systems")
    pairs = []
    for name, repeat in sorted({(i, j) for i, j, _ in lookup}):
        for advised in (0, 1):
            suffix = "_advice" if advised else ""
            py, pr = lookup[name, repeat, "python" + suffix]
            sp, sr = lookup[name, repeat, "tools" + suffix]
            for key in ["system", "domain", "stratum", "limit", "initial_visible_digest", "initial_hidden_digest", "offered", "initial_ok"]:
                require(pr[key] == sr[key], key)
            k = pr["system"]
            record = dict(
                case=name,
                system=k,
                domain=pr["domain"],
                stratum=pr["stratum"],
                repeat=repeat,
                advice=advised,
                adequate=int(pr["initial_ok"]),
                offered=pr["offered"],
                reference=references[k]["visible"],
                hidden_reference=references[k]["hidden"],
                limit=float(pr["limit"]),
            )
            for tag, arm in [("python", py), ("tools", sp)]:
                record.update({tag + "_" + k: v for k, v in arm.items()})
            pairs.append(record)
    require(len(pairs) == 96 and sum(x["repeat"] for x in pairs) == 16, "pair coverage")
    return pairs, largest


def counts(rows):
    def compare(k, small="python"):
        other = "tools" if small == "python" else "python"
        scored = [(r[small + "_" + k], r[other + "_" + k]) for r in rows if None not in (r[small + "_" + k], r[other + "_" + k])]
        return dict(
            n=len(scored),
            lower=sum(a < b for a, b in scored),
            equal=sum(a == b for a, b in scored),
            other_lower=[
                r["case"] for r in rows if None not in (r[small + "_" + k], r[other + "_" + k]) and r[small + "_" + k] > r[other + "_" + k]
            ],
            median_difference=statistics.median(b - a for a, b in scored),
        )

    out: dict[str, Any] = {"pairs": len(rows)}
    for var in ("visible_pct", "visible_unrounded_pct", "hidden_pct", "visible_both_pct", "hidden_both_pct", "worst_pct"):
        out[var] = compare(var)
    out["quicker_tools"] = compare("seconds", "tools")
    out["cheaper_tools"] = compare("usd", "tools")
    for arm in ("python", "tools"):
        out[arm] = dict(
            complete=sum(q[arm + "_passed"] for q in rows),
            replaced=sum(q[arm + "_changed"] for q in rows),
            total_usd=round(sum(q[arm + "_usd"] for q in rows), 9),
            median_pct=statistics.median(q[arm + "_visible_pct"] for q in rows),
            median_seconds=statistics.median(x for q in rows if (x := q[arm + "_seconds"]) is not None),
        )
    return out


def outputs(rows, delta):
    d = {"largest_reference_difference_relative": delta, "comparisons": {}}
    for repeat in (0, 1):
        for advice in (0, 1):
            sub = [r for r in rows if r["repeat"] == repeat and r["advice"] == advice]
            faulty = [r for r in sub if not r["adequate"]]
            name = ("repeat_" if repeat else "main_") + ("advised" if advice else "unadvised")
            d["comparisons"][name] = {
                "all": counts(sub),
                "adequate": counts([r for r in sub if r["adequate"]]),
                "faults": counts(faulty),
                **{k: counts([r for r in faulty if r["domain"] == k]) for k in ("heat", "flow")},
            }
    # Separate by order to check whether earlier sessions dominate the time result.
    sub = [r for r in rows if not r["adequate"] and r["advice"] and not r["repeat"]]
    d["comparisons"]["paired_order"] = {
        str(k): counts([r for r in sub if (r["python_position"] < r["tools_position"]) == k]) for k in (True, False)
    }
    d["request_test"] = dict(
        advised_faults=len(sub), tools_lower_error_ids=[r["case"] for r in sub if r["tools_visible_pct"] < r["python_visible_pct"]]
    )
    csv_content = io.StringIO()
    w = csv.DictWriter(csv_content, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return {"paired-precision.csv": csv_content.getvalue(), "paired-precision.json": json.dumps(d, indent=2, allow_nan=False) + "\n"}
