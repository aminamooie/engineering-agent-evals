"""Recheck initial messages. Derive advice solely from measurements displayed to each workflow."""

from __future__ import annotations

import gzip
import json
from math import fsum
from typing import Any

from .curves import Row, fingerprint, require
from .models import DATA, TRIAL, read


def rank(observation: Row) -> list[str]:
    """Independent transcription of the numerical rule on the delivered numbers.

    The live heat checks use unrounded solver times for the two crossings,
    then round both to the same precision used here.
    """
    inputs = observation["physical"]
    call = observation["calls"][0]
    fine, coarse = call["readings"]["check"], call["readings"]["primary"]
    gap = abs(call["primary"] / call["check"] - 1) > 0.005
    if "pulse_s" in inputs:
        unstable = any(g["largest_drop"] > 0.005 or g["peak"] > 1.005 for g in (fine, coarse))
        short = min(g["end_rise"] for g in (fine, coarse)) < 0.99
        if unstable:
            return ["refine", "extend"] if short else ["refine"]
        if gap:
            return ["extend", "refine"] if short else ["refine"]
        if not short:
            return []
        a, b = (g["half_plateau"] for g in (coarse, fine))
        if a is None or b is None or abs(a / b - 1) > 0.005:
            return ["extend"]
        return ["extend"] if max(abs(call["primary"] / a - 1), abs(call["check"] / b - 1)) > 0.01 else []
    extracted = inputs["withdrawal_m3_day"] * inputs["days"]
    injected = inputs["injection_m3_day"] * inputs["days"]

    def residual(view: dict[str, Any]) -> list[float]:
        flux = [injected, *view["face_volume_m3"], extracted]
        return [fsum([v, flux[i + 1], -flux[i]]) / extracted for i, v in enumerate(view["storage_change_m3"])]

    r, s = residual(coarse), residual(fine)
    if max(abs(fsum(r)), abs(fsum(s))) > 0.0025:
        return ["rebuild", "refine"] if gap else ["rebuild"]
    local = max(map(abs, r + s)) > 0.01
    if not local:
        return ["refine"] if gap else []
    shift = max(abs(x - y) for x, y in zip(r, s, strict=True))
    persists = max(abs(2 * y - x) for x, y in zip(r, s, strict=True))
    if gap or shift > persists:
        return ["refine", "rebuild"]
    return ["rebuild"]


def replay(stage: str, rows: list[TRIAL]) -> Row:
    with gzip.open(DATA / f"2c-{stage}-openings.json.gz", "rt") as f:
        packets = json.load(f)
    with gzip.open(DATA / f"2c-{stage}-curves.json.gz", "rt") as f:
        cases = json.load(f)["systems"]
    require(all(fingerprint(q) == k for k, q in packets.items()), "request digest")
    index = {r["session"]: r["request_sha256"] for r in read(f"2c-{stage}-messages.csv") if r["turn"] == "1"}
    require(set(index.values()) == set(packets) and len(index) == len(rows), "incomplete archive")
    screens: dict[str, Row] = {}
    menus: dict[tuple[str, str], Row] = {}
    predictions: dict[str, list[str]] = {}
    silent = 0
    for r in rows:
        key = r["system"]
        domain = r["domain"]
        arm = r["arm"]
        q = packets[index[r["session"]]]
        require(q["model"] == "claude-opus-5-5" and q["max_tokens"] == 4096 and q["output_config"]["effort"] == "medium", "Opus settings")
        require(q["thinking"] == {"type": "adaptive"} and len(q["messages"]) == 1, "unexpected context")
        require(q["messages"][0]["role"] == "user", "message role")
        screen = json.loads(q["messages"][0]["content"])
        require(screen["remaining"] == 1 and screen["stage"] == "investigate" and len(screen["calls"]) == 1, "repair allowance")
        require(screen["physical"] == cases[key]["visible"] and screen["limit"] == float(r["limit"]), "physical inputs")
        call = screen["calls"][0]
        require(call["status"] == "ok" and call["method"] == {"action": "handoff"}, "initial status")
        require(all(call[n] == float(r["initial_visible_" + n]) for n in ("primary", "check")), "inherited values")
        advice = call.pop("recommendations")
        require(advice == r["offered"].split(), "offered list")
        require(rank(screen) == predictions.setdefault(key, rank(screen)), "recommendation changed")
        require(advice == (predictions[key] if arm.endswith("_advice") else []), "exposure differs")
        menu = screen.pop("available")
        expected = {"python"} if arm.startswith("python") else {"refine", "repeat", ("extend" if domain == "heat" else "rebuild")}
        require(set(menu) == expected, "menu")
        require(menu == menus.setdefault((domain, arm.split("_")[0]), menu), "conditional menu")
        require(screen == screens.setdefault(key, screen), "unmatched visible information")
        if arm.endswith("_advice") and not advice:
            silent += 1
            require(index[r["session"].removesuffix("_advice")] == index[r["session"]], "silent prompt differs")
    return dict(common_screens=len(screens), different_requests=len(packets), silent_aided_sessions=silent)
