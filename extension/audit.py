"""Audit the recorded choices and time intervals without using the study runner."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal

from .curves import LIMITS, Row, require
from .models import TRIAL, flag, read

TOOLS = ("python", "python_advice", "tools", "tools_advice")
STRATA = {"steady": 4, "short": 4, "near": 4, "oscillation": 4, "adequate": 4, "misallocated": 4, "large_gap": 8, "small_gap": 8}
PILOT = ("steady", "oscillation", "small_gap", "misallocated")
GOOD = ("steady", "adequate")
REMEDY = dict(short="extend", near="extend", oscillation="refine", misallocated="rebuild", large_gap="refine", small_gap="refine")
COMPUTE = ("run", "startup", "copy", "cleanup", "specialist")
OTHER = ("diagnostic", "model", "count")
PARTS = (*COMPUTE, *OTHER)
GRADES = (
    "complete",
    "correct",
    "consistent",
    "supported",
    "physical",
    "exact",
    "extra",
    "recovered",
    "first_repair",
    "answered",
    "incorrect",
    "unsupported_correct",
    "changed",
    "initial_ok",
    "transfer_lost",
)


def verify_last(row: TRIAL) -> None:
    good = {}
    for step in ("initial", "last"):
        for side in ("visible", "hidden"):
            prefix = f"{step}_{side}_"
            if row[prefix + "digest"]:
                ok = all(0 <= float(row[prefix + key]) <= lim for key, lim in LIMITS.items())
            else:
                require(bool(row[f"{side}_error"]) and step == "last", "unexplained missing calculation")
                ok = False
            require(int(row[prefix + "passed"]) == ok, "physical grade")
            good[step, side] = ok
    replace = row["first"] not in ("submit", "invalid")
    python = row["arm"].startswith("python")
    if replace:
        require((row["first"] == "python") == python, "workflow crossover")
        require(row["first"] in ("refine", "extend", "rebuild", "repeat", "python"), "unrecognized repair")
    else:
        for side in ("visible", "hidden"):
            require(row[f"initial_{side}_digest"] == row[f"last_{side}_digest"], "new evidence without intervention")
    require(int(row["turns"]) == 1 + int(replace and not row["visible_error"]), "turn limit")
    require(not row["offered"] or row["arm"].endswith("_advice"), "recommendation in control")
    require(row["arm"] in TOOLS, "unknown condition")
    before = good["initial", "visible"] and good["initial", "hidden"]
    require((row["stratum"] in GOOD) == before, "initial quality")
    if row["arm"].endswith("_advice"):
        expected_action = REMEDY.get(row["stratum"])
        require((not row["offered"]) if before else row["offered"].split()[0] == expected_action, "different advice")
    after = good["last", "visible"] and good["last", "hidden"]
    limit = Decimal(row["limit"])
    expected = Decimal(row["initial_visible_truth"]) <= limit
    require(flag(row["expected"]) == expected, "reference verdict")
    answered = bool(row["submitted"])
    require(answered == bool(row["call"]) == bool(row["within_limit"]), "partial statement")
    right = answered and flag(row["within_limit"]) == expected
    coherent = answered and (Decimal(row["submitted"]) <= limit) == flag(row["within_limit"])
    exact = answered and int(row["call"]) == 1 + replace and Decimal(row["submitted"]) == Decimal(row["last_visible_primary"])
    supported = right and coherent and exact and after
    extra = replace and before
    values = dict(
        complete=supported and not extra,
        correct=right,
        consistent=coherent,
        supported=supported,
        physical=after,
        exact=exact,
        extra=extra,
        recovered=supported and not before,
        first_repair=replace and not before and after,
        answered=answered,
        incorrect=answered and not right,
        unsupported_correct=right and not supported,
        changed=replace,
        initial_ok=before,
        transfer_lost=good["last", "visible"] and not after,
    )
    for k in GRADES:
        require(int(row[k]) == values[k], f"{k} grade mismatch")


def check_timing(r: TRIAL, msgs: list[TRIAL]) -> None:
    for i, m in enumerate(msgs, 1):
        require(m["session"] == r["session"] and int(m["turn"]) == i, "request order")
        require(m["eligible"] == r["elapsed_ok"], "timing flag")
        charge = 4000 * (int(m["input_tokens"]) + 5 * int(m["output_tokens"]))
        require(Decimal(m["usd"]) * 10**9 == charge, "global request price")
        require(m["format"] == r["formats"].split()[i - 1], "message status")
        require(len(m["request_sha256"]) == 64, "request hash")
    require(sum(Decimal(m["usd"]) * 10**9 for m in msgs) == int(r["cost_nano"]), "incorrect cost")
    for key in ("input", "output"):
        require(sum(int(m[key + "_tokens"]) for m in msgs) == int(r[key + "s"]), "token total")
    if r["resumed"] == "1":
        require(not r["decision_ns"] and r["elapsed_ok"] == "0", "resumed duration")
        return
    require(datetime.fromisoformat(r["start_utc"]).tzinfo == UTC, "invalid start time")

    def nanos(k: str) -> int:
        return int(r[k + "_ns"])

    require(min(nanos(k) for k in PARTS) >= 0, "negative phase")
    require(sum(nanos(k) for k in PARTS) <= nanos("decision"), "overlapping phases")
    require(nanos("decision") + nanos("validation") == nanos("total"), "incorrect elapsed time")
    require(min(nanos("validation"), nanos("decision")) > 0, "nonpositive duration")
    jump = abs(nanos("wall") - nanos("total")) > 10**9
    require(jump == flag(r["clock_flag"]) and jump != bool(int(r["elapsed_ok"])), "wall versus monotonic")
    for k in ("count", "model"):
        require(nanos(k) == sum(int(m[k + "_ns"]) for m in msgs), "request latency")
    require((nanos("diagnostic") > 0) == r["arm"].endswith("_advice"), "diagnostic timing")
    require((nanos("run") > 0) == bool(int(r["program_executed"])), "solver timing")


def allocate(rows: list[TRIAL], main: bool) -> None:
    required = STRATA if main else {s: 1 for s in PILOT}
    start = [r for r in rows if r["repeat"] == "0"]
    tips = [r for r in rows if r["repeat"] == "1"]
    require(len(start) == 4 * sum(required.values()) and len(tips) == (32 if main else 0), "incomplete trial")
    require(start + tips == rows, "repeat order")
    initial = {r["system"]: r for r in start if r["arm"] == "python"}
    require(len(initial) == len(start) // 4, "system count")
    for subset in (start, tips):
        if not subset:
            continue
        for arm in TOOLS:
            entries = [r for r in subset if r["arm"] == arm]
            require(
                Counter(r["stratum"] for r in entries) == (required if subset is start else dict.fromkeys(STRATA, 1)), "unbalanced strata"
            )
            require(Counter(int(r["slot"]) for r in entries) == dict.fromkeys(range(1, 5), len(entries) // 4), "unbalanced slot")
        for i in range(0, len(subset), 4):
            quartet = subset[i : i + 4]
            require(len({r["system"] for r in quartet}) == 1 and {r["arm"] for r in quartet} == set(TOOLS), "missing partner")
            for j, r in enumerate(quartet, 1):
                require(r["session"] == f"{r['system']}-{r['repeat']}/{r['arm']}" and int(r["slot"]) == j, "slot identity")
                ref = initial[r["system"]]
                for key in ("limit", "domain", "stratum", "index", "initial_visible_digest", "initial_hidden_digest"):
                    require(r[key] == ref[key], "unmatched handoff")
    if main:
        alloc = {(r["stratum"], int(r["index"]), r["arm"]): r for r in start}
        for s, count in STRATA.items():
            for i in range(0, count, 2):
                for arm in TOOLS:
                    swap = arm.split("_")[0] if "_" in arm else arm + "_advice"
                    one, two = alloc[s, i, arm], alloc[s, i + 1, swap]
                    require(one["slot"] == two["slot"] and one["expected"] != two["expected"], "complementary pair design")


def verify(stage: str) -> list[TRIAL]:
    require(stage in ("pilot", "main"), "stage")
    rows = read(f"2c-{stage}-sessions.csv")
    requests = read(f"2c-{stage}-messages.csv")
    require(len(rows) == len({r["session"] for r in rows}), "duplicate session")
    allocate(rows, stage == "main")
    i = 0
    for j, r in enumerate(rows, 1):
        require(int(r["order"]) == j, "order")
        verify_last(r)
        end = i + int(r["turns"])
        check_timing(r, requests[i:end])
        i = end
    require(i == len(requests), "request count")
    return rows


def seconds(r: TRIAL) -> Row:
    if r["elapsed_ok"] != "1":
        return {}
    d = {k: int(r[k + "_ns"]) for k in (*PARTS, "validation", "decision", "total")}
    d["compute"] = sum(d[k] for k in COMPUTE)
    d["other"] = d["decision"] - sum(d[k] for k in PARTS)
    return {k: v / 1e9 for k, v in d.items()}
