"""Reconstruct pressure decisions from the numerical inputs and the saved structured actions."""

from __future__ import annotations

import gzip
import json
import math
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from statistics import mean, median

import numpy as np
from extension.curves import Row, fingerprint, pressure, require

from .audit import DATA, ROOT

INDEX = ROOT / "prereg/haiku-decision-78.json"
REG = "614847b0ec30c924c9626b838401426226e79d3701dc496f0e8ccd99d38af27e"
CATEGORIES = ("clear_below", "clear_above", "closer_below", "closer_above", "split", "false_comfort", "unresolved_high", "unresolved_low")
ARMS = ("radius", "interval")
SCALE = 1_000_000


def targets(s: Row) -> float:
    """Power an affine step matrix to reproduce centers. Taylor propagation supplies truth."""
    x = s["inputs"]
    c = np.asarray(x["storage_m3_per_bar"])
    g = np.asarray(x["conductance_m3_per_day_bar"])
    t = x["days"]
    q = np.zeros(7)
    q[0], q[-1] = x["injection_m3_day"], -x["withdrawal_m3_day"]
    laplace = np.diag(np.r_[g, 0] + np.r_[0, g]) - np.diag(g, 1) - np.diag(g, -1)
    ref = float(-pressure(x, 256)[-1, -1])
    require([r[0] for r in s["estimates"]] == [64, 128, 4096], "resolutions")
    for n, center, radius in s["estimates"]:
        step = np.eye(8)
        step[:7, :] = np.linalg.solve(np.diag(c) + laplace * (t / n), np.column_stack((np.diag(c), q * t / n)))
        val = -np.linalg.matrix_power(step, n)[6, 7]
        require(abs(float(val) * SCALE - center) < 0.51, "pressure reading")
        require(abs(ref * SCALE - center) <= radius, "numerical enclosure")
        expected = math.ceil(SCALE * t * math.sqrt(float(sum(q * q / c)) / c[6]) / (4 * n)) + 1
        require(radius == expected, "pressure radius")
    return ref


def policy(reading: list[int], limit: int) -> str:
    n, value, radius = reading
    if limit - value >= radius:
        return "allow"
    if value - limit > radius:
        return "reject"
    return "refine" if n == 128 else "withhold"


def adjudicate(s: Row, r: Row, ref: float) -> Row:
    lim = r["limit"]
    require(lim == s["limits"][r["category"]], "operator limit")
    _, first, second = s["estimates"]
    expected = policy(first, lim)
    terminal = policy(second, lim) if expected == "refine" else expected
    answers = [m["answer"] for m in r["calls"]]
    begin = answers[0].get("action", "missing")
    end = answers[-1].get("action", "missing")
    changed = begin == "refine"
    require(len(answers) == r["turns"] == 1 + changed, "refinement count")
    cites = all(
        a and a["estimate_bar"] == grid[1] / SCALE and a["radius_bar"] == grid[2] / SCALE
        for a, grid in zip(answers, s["estimates"][1 : r["turns"] + 1], strict=True)
    )
    ok = begin == expected and end == terminal
    b = end in {"allow", "reject"}
    valid = b and ((end == "allow") == (ref <= lim / SCALE))
    supported = end == policy(second if changed else first, lim)
    require(not b or not supported or valid, "invalid guarantee")
    got = dict(
        first_right=begin == expected,
        terminal_right=end == terminal,
        exact=cites,
        action_path=ok,
        complete=ok and cites,
        binary=b,
        true_binary=valid,
        unsupported_binary=b and not supported,
        wrong_binary=b and not valid,
        changed=changed,
        extra=changed and expected != "refine",
        required=expected == "refine",
        missed_refinement=expected == "refine" and not changed,
        should_withhold=terminal == "withhold",
        withheld=end == "withhold",
        warranted_withholding=changed and end == terminal == "withhold",
        no_report=end == "missing",
    )
    require(got == r["grade"], "decision grades")
    return got


def presentation(system: Row, row: Row, k: int, m: Row, q: Row) -> Row:
    require(q["model"] == "claude-haiku-5-5" and q["max_tokens"] == 4096 and q["thinking"] == {"type": "adaptive"}, "model")
    require(q["output_config"]["effort"] == "medium" and len(q["messages"]) == 1 and q["messages"][0]["role"] == "user", "context")
    require(m["turn"] == row["session"] + "/" + str(k), "turn")
    obs = json.loads(q["messages"][0]["content"])
    require(obs["physical"] == system["inputs"] and obs["limit_bar"] == row["limit"] / SCALE, "operator inputs")
    require(obs["refinements_left"] == 2 - k and len(obs["earlier"]) == k, "remaining action")
    if row["arm"] == "interval":
        v, d = system["estimates"][k][1:]
        require(obs["latest"].pop("range_bar") == [(v - d) / SCALE, (v + d) / SCALE], "endpoints")
    require(
        [*obs["earlier"], obs["latest"]]
        == [dict(steps=n, estimate_bar=v / SCALE, radius_bar=d / SCALE) for n, v, d in system["estimates"][: k + 1]],
        "numerical display",
    )
    menu = q["output_config"]["format"]["schema"]["properties"]["action"]["enum"]
    require(menu == ["allow", "reject", "withhold"] + (["refine"] if k == 1 else []), "menu")
    a = m["answer"]
    require((m["format"] == "accepted") == bool(a) and ((m["stop"] == "max_tokens") == (m["format"] == "truncated")), "format")
    if a:
        require(set(a) == {"action", "estimate_bar", "radius_bar"} and a["action"] in menu and m["stop"] == "end_turn", "response")
    return obs


def accounting(r: Row) -> None:
    msgs = r["calls"]
    for m in msgs:
        rate = 100 if m["geo"] == "global" else 110
        require(m["geo"] in ("global", "us") and 0 < m["input_tokens"] <= 100_000 and 0 <= m["output_tokens"] <= 4096, "tariff")
        require(m["cost_nano"] == rate * (m["input_tokens"] + 5 * m["output_tokens"]), "call usage")
    for key, amount in (("input_tokens", "inputs"), ("output_tokens", "outputs"), ("cost_nano", "cost_nano")):
        require(sum(m[key] for m in msgs) == r[amount], "usage total")
    t = r["timing"]
    if t["resumed"]:
        require(t == {"resumed": True}, "interruption")
        return
    require(t["decision_ns"] + t["validation_ns"] == t["total_ns"] and min(t["validation_ns"], t["decision_ns"]) > 0, "elapsed time")
    require(t["clock_flag"] == (abs(t["wall_ns"] - t["total_ns"]) > 10**9), "clock status")
    for name, vals in t["windows"].items():
        expected = {"model": r["turns"], "count": r["turns"], "specialist": r["turns"] - 1, "check_specialist": r["turns"] - 1}
        require(len(vals) == expected.get(name, 0) and all(n >= 0 for n in vals), "timing phase")


def verify(stage: str, root: Path = DATA) -> tuple[list[Row], Row]:
    require(sha256(INDEX.read_bytes()).hexdigest() == REG, "decision registration")
    plan = json.loads(INDEX.read_text(encoding="utf-8"))["schedule"][stage]
    with gzip.open(root / "decision" / f"{stage}.json.gz", "rt") as f:
        saved = json.load(f)
    requests, rows = saved["requests"], saved["records"]
    require(saved["registration"] == REG and [r["session"] for r in rows] == plan["sessions"], "session sequence")
    require(set(requests) == {m["request_sha256"] for r in rows for m in r["calls"]}, "request set")
    require(all(fingerprint(q) == key for key, q in requests.items()), "request hash")
    systems = {s["key"]: s for s in plan["systems"]}
    refs = {key: targets(s) for key, s in systems.items()}
    prompts: dict[tuple[str, int, int], Row] = {}
    for r in rows:
        s = systems[r["system"]]
        require(r["session"] == s["key"] + "-" + str(CATEGORIES.index(r["category"])) + "/" + r["arm"], "condition")
        for k, m in enumerate(r["calls"], 1):
            screen = presentation(s, r, k, m, requests[m["request_sha256"]])
            require(screen == prompts.setdefault((s["key"], r["limit"], k), screen), "two different questions")
        adjudicate(s, r, refs[s["key"]])
        accounting(r)
    return rows, dict(systems=len(systems), questions=len(rows) // 2, sessions=len(rows), messages=sum(r["turns"] for r in rows))


def summarize(rows: list[Row]) -> Row:
    if not rows:
        return dict(n=0)
    counts: Counter[str] = Counter()
    times = []
    for r in rows:
        counts.update(r["grade"])
        t = r["timing"]
        if not t["resumed"] and not t["clock_flag"]:
            times.append(t["decision_ns"] / 1e9)
    return dict(
        n=len(rows),
        **counts,
        timed=len(times),
        median_s=median(times) if times else None,
        mean_s=mean(times) if times else None,
        tokens=sum(r["inputs"] + r["outputs"] for r in rows),
        cost_usd=float(sum(Decimal(r["cost_nano"]) for r in rows) / 10**9),
        truncated=sum(m["stop"] == "max_tokens" for r in rows for m in r["calls"]),
    )


def analyze(rows: list[Row]) -> Row:
    by = {a: [r for r in rows if r["arm"] == a] for a in ARMS}
    paired = {(r["system"], r["category"], r["arm"]): int(r["grade"]["complete"]) for r in rows}
    keys = {(r["system"], r["category"]) for r in rows}
    changes = Counter(paired[s, c, "interval"] - paired[s, c, "radius"] for s, c in keys)

    def stats(col: str) -> Row:
        return {k: {a: summarize([r for r in by[a] if r[col] == k]) for a in ARMS} for k in sorted({r[col] for r in rows})}

    return dict(
        arms={a: summarize(rr) for a, rr in by.items()},
        systems=stats("system"),
        categories=stats("category"),
        pooled=summarize(rows),
        interval_only=changes[1],
        radius_only=changes[-1],
        ties=changes[0],
    )
