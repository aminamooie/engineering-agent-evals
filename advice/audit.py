"""Audit saved measurements independently of the collection and grading implementations."""

from __future__ import annotations

import csv
import gzip
import json
import re
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
from itertools import islice
from pathlib import Path

from extension.audit import PARTS, TOOLS, verify_last
from extension.curves import Row, audit, fingerprint, require
from extension.models import TRIAL, flag
from extension.openings import rank

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(__file__).resolve().parent / "data"
REG = ROOT / "prereg" / "haiku-repair-76.json"
DIGEST = "0921116096ce1ffb1fb01aa63c1fd11b16155d6633dd4a8af7473e83921ff8ab"
E_INDEX = ROOT / "prereg" / "haiku-allowance-77.json"
E_SHA = "d4eac741488297437d943fba31d74bc01aee4e42bcfe3070fc2739fafbb413be"
G_INDEX = ROOT / "prereg" / "haiku-confirmation-79.json"
G_SHA = "4ea1382c5f2b668d6180f89b579b646462bf5b6e4b62ea7fd0f6348a9d883343"
E_ARMS = ("python", "python_long", "python_advice", "python_long_advice")
HEAT = ("thickness_m", "diffusivity_m2_s", "pulse_s")
FLOW = ("storage_m3_per_bar", "conductance_m3_per_day_bar", "injection_m3_day", "withdrawal_m3_day", "days")


def read(stage: str, what: str, root: Path = DATA) -> list[TRIAL]:
    with (root / f"{stage}-{what}.csv").open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def confirm_schedule(stage: str, rows: list[TRIAL], reg: Path = REG, digest: str = DIGEST) -> dict[str, Row]:
    require(sha256(reg.read_bytes()).hexdigest() == digest, "registration fingerprint")
    doc = json.loads(reg.read_text(encoding="utf-8"))
    plan = doc["schedule"][stage]
    require(doc["model"] == "claude-haiku-5-5" and doc["effort"] == "medium", "registered participant")
    require([r["session"] for r in rows] == plan["sessions"], "missing or reordered investigation")
    cases = {c["key"]: c for c in plan["systems"]}
    seen: dict[str, tuple[str, str]] = {}
    for i, r in enumerate(rows):
        c = cases[r["system"]]
        require(
            r["arm"] in (E_ARMS if digest == E_SHA else TOOLS) and r["session"] == f"{r['system']}-{r['repeat']}/{r['arm']}", "identity"
        )
        require(int(r["order"]) == i + 1 and int(r["slot"]) == i % 4 + 1, "order")
        require((int(r["index"]), r["stratum"], float(r["limit"])) == (c["index"], c["stratum"], c["limit"]), "initial conditions")
        require(r["domain"] == ("heat" if "pulse_s" in c["x"] else "flow"), "domain")
        pair = r["initial_visible_digest"], r["initial_hidden_digest"]
        require(seen.setdefault(c["key"], pair) == pair, "unmatched input evidence")
    require(set(seen) == cases.keys(), "systems")
    return cases


def opening(r: TRIAL, q: Row, c: Row, inputs: Row, cap: int) -> Row:
    require(q["model"] == "claude-haiku-5-5" and q["max_tokens"] == cap and q["thinking"] == {"type": "adaptive"}, "participant")
    require(q["output_config"]["effort"] == "medium" and q["output_config"]["format"]["type"] == "json_schema", "interface")
    require(len(q["messages"]) == 1 and q["messages"][0]["role"] == "user", "fresh context")
    obs = json.loads(q["messages"][0]["content"])
    require(obs["remaining"] == 1 and obs["stage"] == "investigate" and len(obs["calls"]) == 1, "one intervention")
    for role, src in (("visible", "x"), ("hidden", "other")):
        fields = HEAT if r["domain"] == "heat" else FLOW
        require(inputs[role] == {k: c[src][k] for k in fields}, "physical record")
    require(obs["physical"] == inputs["visible"] and obs["limit"] == c["limit"], "opening inputs")
    call = obs["calls"][0]
    require(call["status"] == "ok" and call["method"] == {"action": "handoff"}, "inherited result")
    require(all(call[n] == float(r["initial_visible_" + n]) for n in ("primary", "check")), "measurement")
    offer = call.pop("recommendations")
    require(offer == r["offered"].split() and offer == (rank(obs) if r["arm"].endswith("_advice") else []), "advice")
    menu = obs.pop("available")
    expected = {"python"} if r["arm"].startswith("python") else {"refine", "repeat", "extend" if r["domain"] == "heat" else "rebuild"}
    require(set(menu) == expected, "action set")
    return obs


def message(r: TRIAL, m: TRIAL, n: int, cap: int) -> None:
    require(m["session"] == r["session"] and int(m["turn"]) == n and r["elapsed_ok"] == m["eligible"], "message link")
    require(re.fullmatch("[a-f0-9]{64}", m["request_sha256"]), "request checksum")
    require(m["geo"] in ("global", "us"), "tariff area")
    i, o = int(m["input_tokens"]), int(m["output_tokens"])
    require(0 < i <= 100_000 and 0 <= o <= cap, "token limits")
    require(0 <= int(m["thinking_tokens"] or "0") <= o, "token breakdown")
    rate = 100 if m["geo"] == "global" else 110
    require(Decimal(m["usd"]) * 10**9 == rate * (i + 5 * o), "charge")
    require((m["stop"] == "max_tokens") == (m["format"] == "truncated"), "stop code")
    require(m["format"] != "accepted" or m["stop"] == "end_turn", "incomplete output")


def timing(r: TRIAL, msgs: list[TRIAL], cap: int) -> None:
    for n, m in enumerate(msgs, 1):
        message(r, m, n, cap)
    require(len(msgs) == int(r["turns"]) and " ".join(m["format"] for m in msgs) == r["formats"], "turn accounting")
    require((msgs[0]["format"] != "accepted") == (r["first"] == "invalid"), "action status")
    require(bool(int(r["answered"])) == (msgs[-1]["format"] == "accepted" and not r["visible_error"]), "report status")
    require(sum(Decimal(m["usd"]) for m in msgs) * 10**9 == int(r["cost_nano"]), "session price")
    for name in ("input", "output"):
        require(sum(int(m[name + "_tokens"]) for m in msgs) == int(r[name + "s"]), "token accounting")
    if r["resumed"] == "1":
        require(r["elapsed_ok"] == "0" and not r["decision_ns"], "interrupted timing")
        return
    require(r["resumed"] == "0" and datetime.fromisoformat(r["start_utc"]).tzinfo == UTC, "start")
    times = {k: int(r[k + "_ns"]) for k in (*PARTS, "decision", "wall", "validation", "total")}
    require(min(times.values()) >= 0 and sum(times[k] for k in PARTS) <= times["decision"], "phase accounting")
    require(times["decision"] + times["validation"] == times["total"] and min(times["decision"], times["validation"]) > 0, "latency")
    jump = abs(times["wall"] - times["total"]) > 10**9
    require(jump == flag(r["clock_flag"]) and r["elapsed_ok"] == str(int(not jump)), "clock status")
    for name in ("count", "model"):
        vals = [int(m[name + "_ns"]) for m in msgs]
        require(min(vals) >= 0 and sum(vals) == times[name], "request timing")
    require((times["diagnostic"] > 0) == r["arm"].endswith("_advice"), "diagnostics")
    require((times["run"] > 0) == bool(int(r["program_executed"])), "execution")


def verify(stage: str, root: Path = DATA, *, allowance: bool = False, confirmation: bool = False) -> tuple[list[TRIAL], Row]:
    require(not (allowance and confirmation), "select one registered comparison")
    if confirmation:
        root = root / "confirmation"
    if allowance:
        root = root / "allowance"
    rows = read(stage, "sessions", root)
    reg, digest = (G_INDEX, G_SHA) if confirmation else (E_INDEX, E_SHA) if allowance else (REG, DIGEST)
    cases = confirm_schedule(stage, rows, reg, digest)
    calls = read(stage, "messages", root)
    items = iter(calls)
    with gzip.open(root / f"{stage}-openings.json.gz", "rt") as f:
        packets = json.load(f)
    source = root / f"{stage}-curves.json.gz"
    with gzip.open(source, "rt") as f:
        physical = json.load(f)["systems"]
    require({m["request_sha256"] for m in calls if m["turn"] == "1"} == packets.keys(), "opening coverage")
    require(all(fingerprint(v) == k for k, v in packets.items()), "opening fingerprint")
    shared: dict[str, Row] = {}
    prompts: dict[str, str] = {}
    identical: dict[str, str] = {}
    for r in rows:
        cap = 12288 if confirmation or "_long" in r["arm"] else 4096
        verify_last(dict(r, arm=r["arm"].replace("_long", "")))
        require(not int(r["program_executed"]) or r["first"] == "python", "program receipt")
        for side in ("visible", "hidden"):
            require(bool(r[side + "_error"]) != bool(r["last_" + side + "_digest"]), "calculation result")
            require(
                r[side + "_error"] in ("", "program failed", "source length or encoding", "timeout", "invalid grids"),
                "program classification",
            )
        msgs = list(islice(items, int(r["turns"])))
        timing(r, msgs, cap)
        key = r["system"]
        digest = msgs[0]["request_sha256"]
        obs = opening(r, packets[digest], cases[key], physical[key], cap)
        require(obs == shared.setdefault(key, obs), "unequal observations")
        if allowance:
            normalized = fingerprint(packets[digest] | dict(max_tokens=4096))
            partner = key + str(r["arm"].endswith("_advice"))
            require(normalized == identical.setdefault(partner, normalized), "prompt drift by allowance")
        if not r["offered"]:
            require(digest == prompts.setdefault(key + r["arm"].removesuffix("_advice"), digest), "silent condition changed prompt")
    require(next(items, None) is None, "surplus call")
    proof = audit(source, rows)
    proof.update(sessions=len(rows), messages=len(calls), openings=len(packets), stops=dict(Counter(m["stop"] for m in calls)))
    return rows, proof
