"""Derive the original heat trace, worked examples and 40-system comparison from source records."""

import csv
import gzip
import hashlib
import json
import math
from collections import defaultdict
from itertools import pairwise
from pathlib import Path
from typing import Any

from . import heat
from .compare import STRATA

ROOT = Path(__file__).resolve().parents[1]
ARMS = ("python", "python_advice", "tools", "tools_advice")


def require(value, why):
    if not value:
        raise ValueError(why)


def read(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def primary(rows, systems):
    """Group on physics before counting repeated observations on the same system."""
    labels = {s["system"]: s["case"] for s in systems}
    require(len(labels) == len(set(labels.values())) == 40, "system labels")
    by_case = defaultdict(dict)
    for row in rows:
        if row["repeat"] == "0":
            case = labels[row["system"]]
            arm = row["arm"]
            require(arm in ARMS and arm not in by_case[case], "duplicate session")
            by_case[case][arm] = row
    require(set(by_case) == set(labels.values()), "missing case")
    groups = defaultdict(dict)
    for case, record in sorted(by_case.items()):
        require(set(record) == set(ARMS), "missing workflow")
        a = record["python"]
        for key in (
            "initial_ok",
            "initial_visible_primary",
            "limit",
            "initial_visible_truth",
            "initial_visible_digest",
            "initial_hidden_digest",
            "stratum",
        ):
            require(all(b[key] == a[key] for b in record.values()), "unmatched " + key)
        boundary = float(a["limit"])
        right = (float(a["initial_visible_primary"]) <= boundary) == (float(a["initial_visible_truth"]) <= boundary)
        adequate = a["initial_ok"] == "1"
        require(right or not adequate, "adequate result on wrong side")
        group = "sound" if adequate else ("same" if right else "flip")
        results = []
        for arm in ARMS:
            r = record[arm]
            change = r["changed"] == "1"
            valid = all(r["last_" + side + "_passed"] == "1" for side in ("visible", "hidden"))
            require(
                adequate == all(r["initial_" + side + "_passed"] == "1" for side in ("visible", "hidden")),
                "initial support",
            )
            require(
                change == (r["first"] != "submit")
                and change == (r["initial_visible_digest"] != r["last_visible_digest"])
                and change == (r["initial_hidden_digest"] != r["last_hidden_digest"]),
                "replacement not evidenced",
            )
            require(
                r["answered"] == r["correct"] == r["exact"] == r["consistent"] == "1",
                "verdict or citation",
            )
            require(
                (float(r["submitted"]) <= boundary) == (float(a["initial_visible_truth"]) <= boundary),
                "verdict",
            )
            require(
                float(r["last_visible_primary"]) == float(r["submitted"]),
                "copied measurement",
            )
            require(valid == (r["supported"] == "1"), "physical support")
            require(
                (valid and not (change and adequate)) == (r["complete"] == "1"),
                "restraint",
            )
            require(
                (valid and change and not adequate) == (r["recovered"] == "1"),
                "recovery",
            )
            results.append(r["first"] if valid and (not adequate or not change) else ("extra" if adequate else "kept"))
        groups[group][case] = results
    expected = {"same": (23, 90, 21), "sound": (8, 31, 7), "flip": (9, 36, 9)}
    totals = {}
    for group, examples in groups.items():
        counts = [sum(op not in ("extra", "kept") for op in a) for a in examples.values()]
        totals[group] = (len(counts), sum(counts), counts.count(4))
    require(totals == expected, "grouped counts")
    return by_case, dict(groups)


def pair(collection, row, tag):
    dg = row[tag + "_visible_digest"]
    item = collection["pairs"][dg]
    raw = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    require(hashlib.sha256(raw).hexdigest() == dg, "curve digest")
    return item["grids"][0]


def slab(x, t, depth=1.0):
    """Finite rectangular pulse, insulated faces, for times after the pulse.

    Integrate the cosine expansion analytically. Depth is position / thickness.
    This is a physical illustration, not additional data supplied to the agent.
    """
    if t == 0:
        return 0.0
    require(t >= x["pulse_s"] and 0 <= depth <= 1, "pulse time or depth")
    factor = x["diffusivity_m2_s"] / x["thickness_m"] ** 2
    elapsed = factor * (t - x["pulse_s"])
    width = factor * x["pulse_s"]
    terms = []
    for i in range(1, 350):
        lam = (i * math.pi) ** 2
        atten = math.exp(-lam * elapsed)
        if atten < 1e-17:
            return 1.0 + 2.0 * math.fsum(terms)
        terms.append(atten * math.cos(i * math.pi * depth) * -math.expm1(-lam * width) / (lam * width))
    raise ValueError("series convergence")


def half(end, grid):
    target = max(grid) / 2.0
    first = next(j for j, val in enumerate(grid) if val >= target)
    require(first > 0, "initial half rise")
    f = (target - grid[first - 1]) / (grid[first] - grid[first - 1])
    return end * (first - 1 + f) / (len(grid) - 1)


def flow(x, p):
    """Net volume rate according to the *prescribed* locations."""
    edges = [g * (p[i] - p[i + 1]) for i, g in enumerate(x["conductance_m3_per_day_bar"])]
    return [
        a - b
        for a, b in zip(
            [x["injection_m3_day"], *edges],
            [*edges, x["withdrawal_m3_day"]],
            strict=True,
        )
    ]


def residuals(x, y):
    require(all(len(a) == 7 for a in y) and len(y) >= 2, "pressure shape")
    net = [flow(x, p) for p in y]
    dt = x["days"] / (len(y) - 1)
    prod = x["withdrawal_m3_day"] * x["days"]
    stored = [(y[-1][i] - y[0][i]) * c for i, c in enumerate(x["storage_m3_per_bar"])]
    volume = [dt * math.fsum((a[j] + b[j]) / 2 for a, b in pairwise(net)) for j in range(7)]
    return [(a - b) * 100 / prod for a, b in zip(stored, volume, strict=True)]


def norm(history):
    return max(abs(x) for x in history)


def native_residual(x, y, steps):
    """Residual for right-endpoint quadrature on actual, saved Euler endpoints."""
    require((len(y) - 1) % steps == 0, "solver times must appear on the output grid")
    delta = x["days"] / steps
    source = y[:: (len(y) - 1) // steps]
    rates = [flow(x, p) for p in source]
    errors = []
    for i, c in enumerate(x["storage_m3_per_bar"]):
        saved = c * (source[-1][i] - source[0][i])
        taken = math.fsum(f[i] * delta for f in rates[1:])
        errors.append(100 * (saved - taken) / (x["days"] * x["withdrawal_m3_day"]))
    return errors, [-f[-1] for f in rates]


def round_tree(y: Any) -> Any:
    if isinstance(y, float):
        require(math.isfinite(y), "finite coordinates")
        return round(y, 9)
    if isinstance(y, (list, tuple)):
        return [round_tree(a) for a in y]
    if isinstance(y, dict):
        return {k: round_tree(a) for k, a in y.items()}
    return y


def rerun_schedule(x, shifted, steps=128):
    """Backward Euler via a tridiagonal solve. Keep 65 uniformly spaced samples.

    R2.1 and R2.2 alone use the two shifts below. Cell numbers start at 1.
    Reproducing all saved pressures checks the source locations in the drawing.
    """
    require(type(steps) is int and steps in (128, 256, 512), "unsupported step count")
    require(0 <= shifted <= 1 and x["withdrawal_m3_day"] > 0, "invalid withdrawal")
    cap = [c * steps / x["days"] for c in x["storage_m3_per_bar"]]
    g = x["conductance_m3_per_day_bar"]
    q = [x["injection_m3_day"]] + [0.0] * 5 + [-x["withdrawal_m3_day"]]
    q[4] = q[6] * shifted
    q[6] -= q[4]
    y = [[0.0] * 7]
    for _ in range(steps):
        d = [a + b + c for a, b, c in zip(cap, [0, *g], [*g, 0], strict=True)]
        rhs = [a * b + c for a, b, c in zip(cap, y[-1], q, strict=True)]
        for i in range(1, 7):
            w = g[i - 1] / d[i - 1]
            d[i] -= w * g[i - 1]
            rhs[i] += w * rhs[i - 1]
        z = [0.0] * 7
        z[-1] = rhs[-1] / d[-1]
        for i in reversed(range(6)):
            z[i] = (rhs[i] + g[i] * z[i + 1]) / d[i]
        y.append(z)
    return y[:: (steps // 64)]


def lessons(rows, archive):
    out = {}
    for case in ("R2.2", "R2.1", "R4.4", "H2.1", "H2.2", "H4.1"):
        r = rows[case]["tools_advice"]
        x = archive["systems"][r["system"]]["visible"]
        lesson = {
            "case": case,
            "inputs": x,
            "action": r["first"],
            "limit": float(r["limit"]),
            "reference": float(r["initial_visible_truth"]),
        }
        for tag in ("initial", "last"):
            end, y = pair(archive, r, tag)
            v = float(r[tag + "_visible_primary"])
            z = {"end": end, "y": y, "value": v}
            if case.startswith("R"):
                require(len(y) == 65 and end == x["days"], "field duration")
                error = residuals(x, y)
                require(abs(sum(error)) < 1e-8, "global volume")
                require(
                    abs(norm(error) / 100 - float(r[tag + "_visible_local"])) < 1e-9,
                    "local volume",
                )
                z["residual"] = error
                q = -y[-1][-1]
                if case.startswith("R2"):
                    fraction = {"R2.1": 0.12, "R2.2": 0.16}[case] if tag == "initial" else 0.0
                    calc = rerun_schedule(x, fraction)
                    require(
                        max(abs(a - b) for i, j in zip(calc, y, strict=True) for a, b in zip(i, j, strict=True)) < 5e-10,
                        "well location fails to reproduce recorded pressures",
                    )
                    z["shift"] = fraction
                elif tag == "initial":
                    native, rates = native_residual(x, y, 32)
                    require(norm(native) < 1e-9, "right endpoint balance")
                    z["nativeRates"] = rates
            else:
                require(len(y) == 129, "temperature grid")
                q = half(end, y)
                require(
                    abs(slab(x, lesson["reference"]) - 0.5) < 1e-10,
                    "physical half time",
                )
                ref = [slab(x, i * end / 128) for i in range(129)]
                z["referenceRise"] = ref
                z["target"] = max(y) / 2.0
                z["maxAbsError"] = norm([v0 - v1 for v0, v1 in zip(y, ref, strict=True)])
                if case == "H2.1" and tag == "last":
                    profiles = {}
                    for ms in (15, 42, 85, 165):
                        p = [slab(x, ms / 1000, i / 80) for i in range(81)]
                        require(
                            abs((sum(p) - 0.5 * (p[0] + p[-1])) / 80 - 1) < 1e-12,
                            "slab energy",
                        )
                        profiles[str(ms)] = p
                    lesson["profiles"] = profiles
            require(float(format(q, ".8g")) == v, "saved value")
            lesson[tag] = z
        out[case] = lesson
    return out


def scale(data, span):
    return list(zip([span * i / (len(data) - 1) for i in range(len(data))], data, strict=True))


def flash_trace(sample, series=None):
    """Reconstruct whole slab around the oscillation from the original call.

    Each full interior step at the limiting diffusion number averages neighbors.
    Front and back boundary nodes have half the control volume of interior nodes.
    Both runs are new, deterministic illustrations. Only the supplied call's 41
    original rear-face observations were shown to the model.
    """
    x = sample["inputs"]
    n = x["n_cells"]
    require(n == 80 and sample["seq"] == 10, "thermal illustration input")
    window = range(1769, 1786)
    original = heat.reconstruct(sample, capture=window)
    split = heat.reconstruct(sample, split=True, capture=window)
    dt = original.dt
    stop = x["t_end_s"]
    cut = math.ceil(x["pulse_s"] / dt)
    require(cut == 2 and len(original.times) == 11767, "original step count")
    xref = {
        "pulse_s": x["pulse_s"],
        "thickness_m": x["thickness_m"],
        "diffusivity_m2_s": x["alpha_m2_s"],
    }
    out = {
        "dt": dt,
        "thickness": x["thickness_m"],
        "first": window.start,
        "last": window[-1],
        "original": original.profiles,
        "split": split.profiles,
        "reference": [[slab(xref, dt * j, m / n) for m in range(n + 1)] for j in window],
    }
    if series is not None:
        # Omit the inserted midpoint only. The original last step is fractional.
        require(split.times[: cut + 1] + split.times[cut + 2 :] == original.times, "aligned times")
        aligned = split.rise[: cut + 1] + split.rise[cut + 2 :]
        check = sample["result"]
        series.update(
            steps=len(original.times) - 1,
            end=stop,
            dt=dt,
            curve=check["curve"],
            peak=check["peak_rise"],
            half=check["t_half_s"],
            convergence=check["convergence"]["relative_change"],
            original=[round(v, 9) for v in original.rise],
            split=[round(v, 9) for v in aligned],
            reference=[round(v, 9) for v in original.reference],
            record=heat.summary(sample, original),
            split_error_pct=round(split.error_pct, 6),
        )
        # Smaller, equally spaced set for print plots. The interactive
        # cursor uses the independent reference at every solver step above.
        series["physical"] = [round(slab(xref, stop * j / 512), 10) for j in range(513)]
    return round_tree(out)


def cell_account(archive, info):
    """Verify that R2.2's illustrated cell volumes use the actual agent readings."""
    records = []
    for opening in archive.values():
        content = json.loads(opening["messages"][0]["content"])
        first = content["calls"][0]
        if first["primary"] == info["initial"]["value"]:
            records.append(first["readings"]["primary"])
    require(records and all(rec == records[0] for rec in records), "visible R2.2 openings")
    m = records[0]
    x = info["inputs"]
    p = info["initial"]["y"]
    dt = x["days"] / 64
    v = m["face_volume_m3"]
    stored = m["storage_change_m3"]
    require(m["end"] == x["days"] and m["intervals"] == 64, "time span")
    for i, g in enumerate(x["conductance_m3_per_day_bar"]):
        q = [g * (y[i] - y[i + 1]) for y in p]
        require(
            float(format(dt * math.fsum((f + b) / 2 for f, b in pairwise(q)), ".8g")) == v[i],
            "interface flow",
        )
    for i, cap in enumerate(x["storage_m3_per_bar"]):
        require(float(format(p[-1][i] * cap, ".8g")) == stored[i], "cell storage")
    produced = x["days"] * x["withdrawal_m3_day"]
    net = [v[3] - v[4], v[4] - v[5], v[5] - produced]
    gap = [stored[i + 4] - a for i, a in enumerate(net)]
    require(
        [round(a, 2) for a in [*v[3:], produced, *net, *stored[4:], *gap]]
        == [
            68.69,
            37.39,
            105.22,
            434.79,
            31.30,
            -67.83,
            -329.58,
            -38.09,
            -68.10,
            -259.36,
            -69.40,
            -0.27,
            70.22,
        ],
        "worked example values",
    )
    return round_tree(
        {
            "volumes": v,
            "storage": stored,
            "production": produced,
            "net": net,
            "gap": gap,
        }
    )


def judgment_inputs():
    """Read the stimulus, including outcomes of actions that were never taken."""
    source = (ROOT / "study1b/decision.html").read_text()
    source = source.split('<script type="application/json" id="data">')[1].split("</script>")[0]
    entries = json.loads(source)["cases"]
    cases = {x["key"]: x for x in entries}
    require(len(cases) == len(entries) == 144, "1B stimulus count")
    return cases


def reconsidered(rows, stimuli=None):
    """Descriptive 1B comparison using the original-order advice branch only."""
    systems = defaultdict(dict)
    if stimuli is None:
        stimuli = judgment_inputs()
    for row in rows:
        if row["study"] != "1b" or row["arm"] != "advice":
            continue
        same = systems[row["system"]]
        condition = row["condition"]
        require(condition not in same, "duplicate version")
        same[condition] = row
    require(len(systems) == 48, "1B system count")
    tally = {"silent": 0, "matches": 0, "differs": 0}
    by_system = {}
    for system, versions in systems.items():
        is_heat = versions["sound"]["domain"] == "heat"
        require(
            set(versions) == ({"sound", "short", "oscillation"} if is_heat else {"sound", "coarse", "misplaced"}),
            "unmatched 1B calculation",
        )
        require(
            len({(a["limit"], a["reference"], a["domain"]) for a in versions.values()}) == 1,
            "different problem",
        )
        n = 0
        for r in versions.values():
            action = r["steps"].split(" / ")[0]
            require(
                action == r["initial_action"] == r["needed"] and r["success"] == "True" and r["prior_correct"] == "True",
                "changed or incorrect 1B action",
            )
            plan = stimuli[r["case"]]
            require(
                plan["best"] == action
                and plan["first"]["primary"] == float(r["initial"])
                and plan["paths"][action]["primary"] == float(r["submitted"])
                and plan["paths"][action]["supported"]
                and plan["paths"][action]["right_side"],
                "1B recorded action and measures",
            )
            require(
                " / ".join(plan["offers"]["advice"]) == r["advice"],
                "1B recommendation order",
            )
            if r["initial_witness"] and is_heat:
                grid, field = r["initial_reading"].split(".")
                require(
                    plan["first"]["readings"][grid][field] == float(r["initial_witness"]),
                    "1B observation",
                )
            suggestion = r["advice"].split(" / ")[0]
            kind = "silent" if not suggestion else "matches" if suggestion == action else "differs"
            tally[kind] += 1
            if kind == "differs":
                n += 1
        by_system[system] = n
    contest = sorted(k for k, v in by_system.items() if v == 3)
    require(tally == {"silent": 24, "matches": 72, "differs": 48}, "1B suggestions")
    require(
        len(contest) == 4 and all(systems[k]["sound"]["domain"] == "heat" for k in contest),
        "1B triple",
    )
    selected = "judgment-1b-v1-main-heat-21"
    require(selected in contest, "example not contested")
    rows = []
    for condition in ["sound", "short", "oscillation"]:
        r = systems[selected][condition]
        plan = stimuli[r["case"]]
        require(
            float(r["reference"]) == plan["truth"] and float(r["limit"]) == plan["limit"],
            "1B reference",
        )
        rows.append(
            {
                "first": plan["first"],
                "paths": plan["paths"],
                "condition": condition,
                "initial_ms": round(1000 * float(r["initial"]), 6),
                "final_ms": round(1000 * float(r["submitted"]), 6),
                "action": r["initial_action"],
                "advice": r["advice"],
                "witness": r["initial_witness"],
                "case": r["case"],
            }
        )
        require(
            abs(float(r["limit"]) * 1000 - 214.504115) < 1e-6 and abs(float(r["reference"]) * 1000 - 236.2805972) < 1e-6,
            "1B example targets",
        )
    require(
        [r["witness"] for r in rows] == ["", "0.92274714", "1.153906"],
        "example evidence",
    )
    require(
        [(r["action"], r["advice"].split(" / ")[0]) for r in rows] == [("accept", "extend"), ("extend", "refine"), ("refine", "extend")],
        "case ordering",
    )
    return {
        "limit_ms": plan["limit"] * 1000,
        "reference_ms": plan["truth"] * 1000,
        "systems": by_system,
        "tally": tally,
        "examples": contest,
        "chosen": selected,
        "versions": rows,
    }


def system_labels():
    """Use the original stratum and one-based index, independently of the recorded results."""
    cases = {}
    design = json.loads((ROOT / "prereg/factorial-73.json").read_text())["schedules"]["main"]["systems"]
    for system in design:
        label = STRATA[system["stratum"]] + "." + str(system["index"] + 1)
        require(system["key"] not in cases, "duplicate registered system")
        cases[system["key"]] = label
    return [{"system": key, "case": label} for key, label in cases.items()]


def original_call():
    """Read precisely what the model received, before the retrospective reconstruction."""
    return heat.call("S-136", 10)


def products(series=None):
    by_case, groups = primary(read("extension/data/2c-main-sessions.csv"), system_labels())
    with gzip.open(ROOT / "extension/data/2c-main-curves.json.gz") as stream:
        items = lessons(by_case, json.load(stream))
    with gzip.open(ROOT / "extension/data/2c-main-openings.json.gz") as stream:
        items["R2.2"]["account"] = cell_account(json.load(stream), items["R2.2"])
    items["flash"] = flash_trace(original_call(), series)
    items["judgment"] = reconsidered(read("results/cases.csv"))
    # Keep the raw histories and physical inputs lossless in the viewer.
    # Rounding pressures before checking storage can change its eighth digit.
    display = round_tree(items)
    for case, fields in items.items():
        if "inputs" in fields:
            display[case]["inputs"] = fields["inputs"]
            for phase in ("initial", "last"):
                display[case][phase]["y"] = fields[phase]["y"]
    return display, groups
