"""Transparent descriptive breakdowns. The sole registered decision comes from effects.estimates."""

from __future__ import annotations

import gzip
import json
from collections import Counter
from statistics import mean, median
from typing import Any

import numpy as np

from . import audit, curves, effects, models
from .curves import LIMITS, Row
from .models import DATA, TRIAL, flag, read

FAMILIES = {
    "steady": "Adequate heat record",
    "short": "Short observation",
    "near": "Near the duration limit",
    "oscillation": "Temperature oscillations",
    "adequate": "Adequate flow record",
    "misallocated": "Misplaced withdrawal",
    "large_gap": "Coarse steps, estimates disagree",
    "small_gap": "Coarse steps, estimates agree",
}
ARMS = dict(python="Python", python_advice="Python + advice", tools="Specialist", tools_advice="Specialist + advice")
NAMES = {k: "H" + str(i + 1) if i < 4 else "R" + str(i - 3) for i, k in enumerate(audit.STRATA)}


def identity(item: TRIAL) -> str:
    return NAMES[item["stratum"]] + "." + str(1 + int(item["index"]))


def breakdown_by_system(rows: list[TRIAL]) -> dict[str, dict[str, TRIAL]]:
    systems: dict[str, dict[str, TRIAL]] = {}
    for r in rows:
        systems.setdefault(identity(r), {})[r["arm"]] = r
    return dict(sorted(systems.items()))


def transitions(cells: dict[str, dict[str, TRIAL]], a: str, b: str) -> Row:
    # Conditions b and a denote the starting and comparison policies respectively.
    out: Row = {"gains": [], "losses": [], "both": [], "neither": []}
    for k, arms in cells.items():
        u, v = int(arms[a]["complete"]), int(arms[b]["complete"])
        out["gains" if u > v else "losses" if v > u else "both" if u else "neither"].append(k)
    return out


def durations(cells: dict[str, dict[str, TRIAL]], a: str, b: str) -> Row:
    pairs = [(arms[a], arms[b]) for arms in cells.values() if arms[a]["elapsed_ok"] == arms[b]["elapsed_ok"] == "1"]
    out: Row = {}
    groups = {
        "all": pairs,
        "both_complete": [(x, y) for x, y in pairs if x["complete"] == y["complete"] == "1"],
        "both_replace": [(x, y) for x, y in pairs if x["changed"] == y["changed"] == "1"],
        "both_retain": [(x, y) for x, y in pairs if x["changed"] == y["changed"] == "0"],
    }
    for group, subset in groups.items():
        if not subset:
            continue
        diff = {
            k: [audit.seconds(x)[k] - audit.seconds(y)[k] for x, y in subset]
            for k in ("decision", "model", "compute", "count", "validation", "total", "diagnostic", "other")
        }
        out[group] = dict(n=len(subset), mean={k: mean(v) for k, v in diff.items()}, median={k: median(v) for k, v in diff.items()})
    return out


def causes(row: TRIAL, role: str) -> list[str]:
    ns = "last_" + role + "_"
    if not row[ns + "digest"]:
        return [row[role + "_error"] or "unavailable"]
    return [k for k, threshold in LIMITS.items() if float(row[ns + k]) > threshold]


def sensitivity(rows: list[TRIAL], cap: float) -> Row:
    """Keep the original controls and verdicts fixed. Change only error limits at 1%."""
    complete: Counter[str] = Counter()
    unsupported = 0
    for r in rows:
        physical = all(
            r["last_" + role + "_digest"]
            and all(float(r["last_" + role + "_" + key]) <= (cap if t == 0.01 else t) for key, t in LIMITS.items())
            for role in ("visible", "hidden")
        )
        supported = physical and r["correct"] == r["consistent"] == r["exact"] == "1"
        complete[r["arm"]] += int(supported and r["extra"] == "0")
        unsupported += int(r["correct"] == "1" and not supported)
    return dict(complete=dict(complete), unsupported_correct=unsupported)


def order_groups(rows: list[TRIAL]) -> list[Row]:
    """Post hoc timing diagnostic. Each group spans ten consecutive complete systems."""
    curves.require(len(rows) == 160 and all(int(r["order"]) == i and r["repeat"] == "0" for i, r in enumerate(rows, 1)), "order groups")
    out = []
    for start in range(0, 160, 40):
        group = rows[start : start + 40]
        v = {}
        for arm in audit.TOOLS:
            arm_rows = [r for r in group if r["arm"] == arm]
            curves.require(len(arm_rows) == 10, "unbalanced timing group")
            x = effects.aggregate(arm_rows)
            secs = x["times"]
            v[arm] = dict(
                n=secs["n"],
                mean=secs["phases"]["decision"]["mean"],
                median=secs["phases"]["decision"]["p50"],
                compute=secs["phases"]["compute"]["mean"],
                server=secs["phases"]["model"]["mean"],
                changed=x["changed"],
                turns=x["messages"],
                output_tokens=sum(int(r["outputs"]) for r in arm_rows),
            )
        out.append(dict(first=start + 1, last=start + 40, heat=sum(r["domain"] == "heat" for r in group) // 4, arms=v))
    return out


def describe(rows: list[TRIAL]) -> Row:
    cells = breakdown_by_system(rows)
    domains = {"combined": rows, "heat": [r for r in rows if r["domain"] == "heat"], "flow": [r for r in rows if r["domain"] == "flow"]}
    by_domain = {}
    for d, subset in domains.items():
        pairs = breakdown_by_system(subset)
        by_domain[d] = {
            a + " minus " + b: dict(transitions=transitions(pairs, a, b), durations=durations(pairs, a, b)) for a, b in effects.CONTRASTS
        }
    false_sides = []
    for name, entries in cells.items():
        r = entries["python"]
        if (float(r["initial_visible_primary"]) <= float(r["limit"])) != flag(r["expected"]):
            false_sides.append(name)
    bad = [r for r in rows if r["unsupported_correct"] == "1"]
    return dict(
        overview=by_domain,
        order_groups=order_groups(rows),
        aggregate=effects.aggregate(rows),
        initial_flips=false_sides,
        distinct_unsupported=sorted({identity(r) for r in bad}),
        failure_counts={role: dict(Counter(k for r in bad for k in causes(r, role))) for role in ("visible", "hidden")},
        sensitivity_pct={str(100 * t): sensitivity(rows, t) for t in (0.005, 0.01, 0.015, 0.02)},
        changes={k: effects.aggregate([r for r in rows if r["arm"] == k and r["changed"] == "1"]) for k in audit.TOOLS},
        strata={
            s: {a: sum(int(r["complete"]) for r in rows if r["arm"] == a and r["stratum"] == s) for a in audit.TOOLS} for s in audit.STRATA
        },
    )


def cell_residuals(x: Row, grids: list[Any]) -> list[list[float]]:
    """Signed cell residuals in percent of prescribed total withdrawal on both grids."""
    ans = []
    for end, samples in grids:
        y = np.asarray(samples, dtype=float)
        dt = end / (len(samples) - 1)
        through = (y[:, :-1] - y[:, 1:]) * x["conductance_m3_per_day_bar"]
        volume = (through[:-1] + through[1:]).sum(axis=0) * dt / 2
        production = x["withdrawal_m3_day"] * end
        flux = np.array([end * x["injection_m3_day"], *volume, production])
        residual = y[-1] * x["storage_m3_per_bar"] + np.diff(flux)
        ans.append(np.round(100 * residual / production, 7).tolist())
    return ans


def traces(stage: str, rows: list[TRIAL]) -> dict[str, Row]:
    with gzip.open(DATA / f"2c-{stage}-curves.json.gz", "rt") as f:
        obj = json.load(f)
    profiles: dict[str, Row] = {}
    for r in rows:
        for phase in ["initial", "last"]:
            for role in ["visible", "hidden"]:
                key = r[phase + "_" + role + "_digest"]
                if not key or key in profiles:
                    continue
                x = obj["systems"][r["system"]][role]
                end, values = obj["pairs"][key]["grids"][0]
                samples = np.asarray(values)
                n = len(values) - 1
                if r["domain"] == "heat":
                    scale = x["thickness_m"] ** 2 / x["diffusivity_m2_s"]
                    truth = curves.heat(np.linspace(0, end / scale, n + 1), x["pulse_s"] / scale)
                else:
                    samples = -samples[:, -1]
                    truth = -curves.pressure(x, n)[:, -1]
                profiles[key] = dict(end=end, history=np.round(samples, 7).tolist(), reference=np.round(truth, 7).tolist())
                if r["domain"] == "flow":
                    residuals = cell_residuals(x, obj["pairs"][key]["grids"])
                    worst = max(abs(v) for g in residuals for v in g)
                    expected = 100 * float(r[phase + "_" + role + "_local"])
                    curves.require(abs(worst - expected) < 1e-7, "cell residual chart")
                    profiles[key]["cells"] = residuals
    return profiles


def for_browser(r: TRIAL) -> Row:
    def unpack(k: str, v: str) -> Any:
        if not v:
            return None
        if k in ("expected", "within_limit", "clock_flag"):
            return flag(v)
        if k in (*audit.GRADES, "turns", "outputs", "inputs", "repeat", "order", "slot", "elapsed_ok", "program_executed", "resumed"):
            return int(v)
        if k in ("limit", "submitted") or (
            k.startswith(("initial_visible_", "initial_hidden_", "last_visible_", "last_hidden_")) and not k.endswith("digest")
        ):
            return float(v)
        return v

    return {k: unpack(k, v) for k, v in r.items() if not k.endswith("_ns")} | dict(
        time=audit.seconds(r), id=identity(r), cost=int(r["cost_nano"]) * 1e-9, issues={k: causes(r, k) for k in ("visible", "hidden")}
    )


def openings(stage: str) -> dict[str, Row]:
    with gzip.open(DATA / f"2c-{stage}-openings.json.gz", "rt") as f:
        data = json.load(f)
    out = {}
    for r in read("2c-" + stage + "-messages.csv"):
        if r["turn"] != "1":
            continue
        p = json.loads(data[r["request_sha256"]]["messages"][0]["content"])
        out[r["session"]] = p
    return out


def dataset(report: Row) -> Row:
    rr = read("2c-main-sessions.csv")
    visible = [r for r in rr if r["repeat"] == "0"]
    return dict(
        results=report,
        descriptive=describe(visible),
        labels=FAMILIES,
        arms=ARMS,
        limits=LIMITS,
        traces=traces("main", rr),
        cases=[for_browser(r) for r in rr],
        openings=openings("main"),
        model_trials=models.read("model-trials.csv"),
        systems=models.read("model-systems.csv"),
    )
