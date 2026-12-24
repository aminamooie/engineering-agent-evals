"""Recount study 2H from the numbers that Haiku saw and the replies it gave. No model call and no grader code.

Run python3 -S -m boundary.records from the top of the repository. It needs only the standard library.
"""

from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from statistics import median
from typing import Any

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent / "prereg/haiku-boundary-83.json"
DATA = HERE / "data"
RESULTS = HERE / "results.json"
DISPLAYS = {"radius": "Error bound only", "interval": "Range printed as well"}
SHARES = range(50, 126)
KEPT = ("session", "system", "category", "arm", "limit", "turns", "inputs", "outputs", "cost_nano", "grade", "timing")
Row = dict[str, Any]
Reading = tuple[int, int]  # estimate and error bound, in millionths of a bar


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def fingerprint(value: Any) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def public(packet: Row, receipts: list[Row]) -> Row:
    """Keep what the grades depend on. Leave out the provider's message identifiers."""
    calls = iter(zip(packet["messages"], receipts, strict=True))
    requests: Row = {}
    records = []
    for row in packet["records"]:
        saved = []
        for _ in range(row["turns"]):
            message, receipt = next(calls)
            requests[message["request_sha256"]] = message["request"]
            saved.append(
                dict(
                    turn=message["turn"],
                    request_sha256=message["request_sha256"],
                    answer=message["answer"],
                    format=message["format"],
                    stop=message["stop"],
                    geo=receipt["usage"].get("inference_geo"),
                    input_tokens=message["input_tokens"],
                    output_tokens=message["output_tokens"],
                    cost_nano=receipt["cost"],
                )
            )
        records.append({name: row[name] for name in KEPT} | dict(calls=saved))
    require(next(calls, None) is None, "a reply without a session")
    return dict(registration=packet["registration"], requests=requests, records=records)


def write(stage: str, data: Row, folder: Path = DATA) -> Path:
    folder.mkdir(exist_ok=True)
    path = folder / f"{stage}.json.gz"
    text = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    path.write_bytes(gzip.compress(text.encode(), mtime=0))
    return path


def units(value: Any) -> int:
    number = Decimal(value) * 1_000_000
    require(number == int(number), "more than six decimal places")
    return int(number)


def cites(reply: Row, seen: Reading) -> bool:
    return bool(reply) and [Decimal(str(reply[k])) * 1_000_000 for k in ("estimate_bar", "radius_bar")] == list(seen)


def rule(reading: Reading, limit: int, share: Fraction, can_refine: bool) -> str:
    """Answer if the whole range lies on one side of the limit. A share below 1 narrows the range."""
    estimate, bound = reading
    if estimate + share * bound <= limit:
        return "allow"
    if estimate - share * bound > limit:
        return "reject"
    return "refine" if can_refine else "withhold"


def follow(readings: tuple[Reading, Reading], limit: int, share: Fraction = Fraction(1)) -> tuple[str, ...]:
    start = rule(readings[0], limit, share, True)
    return (start, rule(readings[1], limit, share, False)) if start == "refine" else (start,)


def outcome(actions: tuple[str, ...], needed: tuple[str, ...], exact: bool) -> str:
    """Name the first departure from the rule."""
    for did, should in zip(actions, needed, strict=False):
        if did == should:
            continue
        if did == "missing":
            return "no valid reply"
        if did in ("allow", "reject"):
            return "answered too early" if should in ("refine", "withhold") else "wrong side"
        return "gave up too early" if should == "refine" else "held back without need"
    require(len(actions) == len(needed), "a session of the wrong length")
    return "complete" if exact else "wrong citation"


def recount(stage: str, folder: Path = DATA, plan: Path = PLAN) -> tuple[list[Row], Row]:
    """Check every record against the plan, then derive each outcome again from the displayed numbers."""
    registered = plan.read_bytes()
    schedule = json.loads(registered)["schedule"][stage]
    data = json.loads(gzip.decompress((folder / f"{stage}.json.gz").read_bytes()))
    require(data["registration"] == sha256(registered).hexdigest(), "records of another plan")
    require([r["session"] for r in data["records"]] == schedule["sessions"], "sessions missing or out of order")
    require(all(fingerprint(q) == key for key, q in data["requests"].items()), "a prompt was changed")
    systems = {s["key"]: s for s in schedule["systems"]}
    shown: dict[tuple[str, int, int], Row] = {}
    used, rows = set(), []
    for record in data["records"]:
        system, limit, calls = systems[record["system"]], record["limit"], record["calls"]
        require(limit == system["limits"][record["category"]], "a limit that is not in the plan")
        readings = [(value, bound) for _, value, bound in system["estimates"][1:]]
        actions, exact = [], True
        for k, call in enumerate(calls):
            request = data["requests"][call["request_sha256"]]
            used.add(call["request_sha256"])
            require((request["model"], request["output_config"]["effort"]) == ("claude-haiku-5-5", "medium"), "another model or effort")
            view = json.loads(request["messages"][0]["content"], parse_float=Decimal)
            latest = dict(view["latest"])
            ends = latest.pop("range_bar", None)
            seen = (units(latest["estimate_bar"]), units(latest["radius_bar"]))
            require(seen == readings[k] and units(view["limit_bar"]) == limit, "the prompt shows other numbers than the plan")
            require(view["physical"] == system["inputs"] and view["refinements_left"] == 1 - k, "another problem or menu")
            require((ends is None) == (record["arm"] == "radius"), "another display")
            require(ends is None or [units(v) for v in ends] == [seen[0] - seen[1], seen[0] + seen[1]], "another range")
            same = dict(view, latest=latest)
            require(shown.setdefault((record["system"], limit, k), same) == same, "the two displays ask different questions")
            reply = call["answer"]
            require((call["format"] == "accepted") == bool(reply), "a reply that was not accepted")
            actions.append(reply.get("action", "missing"))
            exact &= cites(reply, seen)
            rate = 100 if call["geo"] == "global" else 110
            require(call["cost_nano"] == rate * (call["input_tokens"] + 5 * call["output_tokens"]), "a charge")
        require(len(calls) == record["turns"] == 1 + (actions[0] == "refine"), "a session of the wrong length")
        needed = follow((readings[0], readings[1]), limit)
        kind = outcome(tuple(actions), needed, exact)
        answered = actions[-1] in ("allow", "reject")
        supported = answered and actions[-1] == rule(readings[len(calls) - 1], limit, Fraction(1), len(calls) == 1)
        grade = record["grade"]
        require((grade["complete"], grade["binary"]) == (kind == "complete", answered), "the recorded grade differs")
        require(grade["unsupported_binary"] == (answered and not supported), "the recorded support differs")
        require(grade["true_binary"] or not supported, "a supported answer cannot be wrong")
        rows.append(record | dict(actions=tuple(actions), needed=needed, outcome=kind, readings=tuple(readings)))
    require(used == set(data["requests"]), "a prompt without a reply")
    replies = [call for record in data["records"] for call in record["calls"]]
    charge = sum(call["cost_nano"] for call in replies)
    require(sum(r["cost_nano"] for r in data["records"]) == charge, "the total charge")
    proof = dict(problems=len(systems), questions=len(rows) // 2, sessions=len(rows), replies=len(replies), cost_usd=charge / 1e9)
    return rows, proof


def analyze(rows: list[Row]) -> Row:
    """The counts announced in the plan. None of them is a significance test."""
    out: Row = {"displays": {}}
    for arm in DISPLAYS:
        mine = [r for r in rows if r["arm"] == arm]
        matches = [sum(follow(r["readings"], r["limit"], Fraction(p, 100)) == r["actions"] for r in mine) for p in SHARES]
        best = [p for p, n in zip(SHARES, matches, strict=True) if n == max(matches)]
        times = [r["timing"]["decision_ns"] / 1e9 for r in mine if not r["timing"]["resumed"] and not r["timing"]["clock_flag"]]
        places: dict[str, Counter[str]] = {}
        for r in mine:
            places.setdefault(r["category"], Counter())[r["outcome"]] += 1
        out["displays"][arm] = dict(
            sessions=len(mine),
            outcomes=dict(sorted(Counter(r["outcome"] for r in mine).items())),
            inside=dict(sorted(Counter(r["outcome"] for r in mine if "_inside_" in r["category"]).items())),
            outside=dict(sorted(Counter(r["outcome"] for r in mine if "_outside_" in r["category"]).items())),
            places={place: dict(sorted(places[place].items())) for place in sorted(places)},
            answers=sum(r["grade"]["binary"] for r in mine),
            right_answers=sum(r["grade"]["true_binary"] for r in mine),
            unsupported_answers=sum(r["grade"]["unsupported_binary"] for r in mine),
            withheld=sum(r["actions"][-1] == "withhold" for r in mine),
            exact_actions=sum(r["actions"] == r["needed"] for r in mine),
            matches_by_share=dict(zip(map(str, SHARES), matches, strict=True)),
            best_shares=best,
            best_match=max(matches),
            median_seconds=round(median(times), 2) if times else None,
        )
    done: dict[tuple[str, str], dict[str, bool]] = {}
    for r in rows:
        done.setdefault((r["system"], r["category"]), {})[r["arm"]] = r["outcome"] == "complete"
    pairs = Counter((v["radius"], v["interval"]) for v in done.values())
    out["complete_with"] = dict(
        both=pairs[True, True], bound_only=pairs[True, False], range_only=pairs[False, True], neither=pairs[False, False]
    )
    out["complete_by_problem"] = {
        s: {a: sum(r["outcome"] == "complete" for r in rows if r["system"] == s and r["arm"] == a) for a in DISPLAYS}
        for s in sorted({r["system"] for r in rows})
    }
    return out


def results(folder: Path = DATA, plan: Path = PLAN) -> Row:
    out: Row = {}
    for stage in ("pilot", "main"):
        rows, proof = recount(stage, folder, plan)
        out[stage] = proof | analyze(rows)
    return out


def runs(values: list[int]) -> str:
    """91, 92, 93 and 97 become 91% to 93%, 97%."""
    groups: list[list[int]] = []
    for v in values:
        if groups and v == groups[-1][-1] + 1:
            groups[-1].append(v)
        else:
            groups.append([v])
    return ", ".join(f"{g[0]}% to {g[-1]}%" if len(g) > 1 else f"{g[0]}%" for g in groups)


def show(stage: str, r: Row) -> None:
    print(f"\n{stage.capitalize()}: {r['questions']} questions, {r['sessions']} sessions, {r['replies']} replies, ${r['cost_usd']:.4f}")
    print(f"    {'display':24s} complete   limit just inside   limit just outside")
    for arm, name in DISPLAYS.items():
        d = r["displays"][arm]
        half = d["sessions"] // 2
        cells = [f"{d[k].get('complete', 0)}/{n}" for k, n in (("outcomes", d["sessions"]), ("inside", half), ("outside", half))]
        print(f"    {name:24s} {cells[0]:>8s}   {cells[1]:>17s}   {cells[2]:>18s}")
    for arm, name in DISPLAYS.items():
        d = r["displays"][arm]
        faults = [f"{kind} {n}" for kind, n in d["outcomes"].items() if kind != "complete"]
        print(f"    {name}: " + (", ".join(faults) if faults else "every session followed the rule") + ".")
        same = f"{d['best_match']}/{d['sessions']}"
        print(f"        A script takes the same actions in {same} sessions with {runs(d['best_shares'])} of the bound.")
    both = r["complete_with"]
    print(
        f"    Questions complete with both displays: {both['both']}, only with the bound: {both['bound_only']}, "
        f"only with the range printed: {both['range_only']}, with neither: {both['neither']}."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="compare with results.json and fail on any difference")
    group.add_argument("--write", action="store_true", help="replace results.json")
    args = parser.parse_args()
    out = results()
    text = json.dumps(out, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.write:
        RESULTS.write_text(text, encoding="utf-8")
    elif args.check:
        require(RESULTS.read_text(encoding="utf-8") == text, "results.json differs from the records")
    print("Study 2H. Claude Haiku 5.5, limits just inside and just outside the error range.")
    for stage in ("pilot", "main"):
        show(stage, out[stage])


if __name__ == "__main__":
    main()
