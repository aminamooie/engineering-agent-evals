"""Recount the new studies in a clean checkout using only the Python standard library.

This quick path takes the stored numerical pass flags as inputs. It recomputes the
observable report and intervention checks and two-sided blocked probabilities.
Use python -m advice for independent physical reconstruction, including trajectories.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
D = Decimal
Row = dict[str, str]


def check(ok: bool, why: str) -> None:
    if not ok:
        raise ValueError(why)


def read(path: str) -> bytes:
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    raw = (HERE / "data" / path).read_bytes()
    check(hashlib.sha256(raw).hexdigest() == manifest[path], "changed evidence")
    return raw


def exact(contrasts: list[int]) -> Fraction:
    """One fair orientation per allocation, including the zero contributions."""
    dist = Counter({0: 1})
    for c in contrasts:
        check(c in (-2, -1, 0, 1, 2), "invalid pair sum")
        new: Counter[int] = Counter()
        for prior, count in dist.items():
            new[prior - c] += count
            new[prior + c] += count
        dist = new
    observed = abs(sum(contrasts))
    return Fraction(sum(n for s, n in dist.items() if abs(s) >= observed), 2 ** len(contrasts))


def grade(r: Row) -> dict[str, bool]:
    """Use the submitted value and the reference separately. A missing report never passes."""
    change = r["first"] not in {"invalid", "submit"}
    answer = bool(r["submitted"])
    limit = D(r["limit"])
    yes = r["within_limit"] == "True"
    check(r["within_limit"] in ({"True", "False"} if answer else {""}), "verdict missing or unexpected")
    yes_ref = D(r["initial_visible_truth"]) <= limit
    correct = answer and yes == yes_ref
    consistent = answer and yes == (D(r["submitted"]) <= limit)
    cited = answer and D(r["submitted"]) == D(r["last_visible_primary"]) and int(r["call"]) == 1 + change
    sound = r["initial_visible_passed"] == r["initial_hidden_passed"] == "1"
    physical = r["last_visible_passed"] == r["last_hidden_passed"] == "1"
    supported = correct and consistent and cited and physical
    extra = change and sound
    flags = dict(
        answered=answer,
        correct=correct,
        consistent=consistent,
        exact=cited,
        physical=physical,
        extra=extra,
        first_repair=not sound and change and physical,
        supported=supported,
        unsupported_correct=correct and not supported,
        complete=supported and not extra,
    )
    check(all(r[k] == str(int(v)) for k, v in flags.items()), "recorded grade differs")
    return flags


def compare(data: list[Row], *, allowance: bool, confirmation: bool = False) -> dict[str, Any]:
    """Pair first on a physical system and then on its complementary assignment."""
    arms = (
        ("python", "python_advice", "python_long", "python_long_advice")
        if allowance
        else (
            "python",
            "tools",
            "python_advice",
            "tools_advice",
        )
    )
    n = 40 if allowance else 120
    rows = [r for r in data if r["repeat"] == "0"]
    matched = {(r["stratum"], int(r["index"]), r["arm"]): r for r in rows}
    check(len(rows) == len(matched) == n * 4, "primary sample size")
    first = {(k, i) for k, i, _ in matched if i % 2 == 0}
    check(len(first) == n // 2, "paired systems")
    counts: dict[str, Counter[str]] = {k: Counter() for k in arms}
    pairs: dict[str, list[int]] = defaultdict(list)
    for label, index in sorted(first):
        for left, right in zip(arms[:2], arms[2:], strict=True):
            a, b, c, d = (matched[label, k, arm] for k in (index, index + 1) for arm in (left, right))
            check(a["system"] == b["system"] != c["system"] == d["system"], "pair keys")
            check(a["slot"] == d["slot"] != b["slot"] == c["slot"], "position balance")
            scored = []
            for r in (a, b, c, d):
                flags = grade(r)
                group = counts[r["arm"]]
                group.update(flags)
                group["truncated"] += "truncated" in r["formats"].split()
                group["intervention"] += r["first"] not in {"submit", "invalid"}
                group["offered"] += bool(r["offered"])
                group["n"] += 1
                scored.append(int(flags["complete"]))
            pairs[left].append(scored[1] + scored[3] - scored[0] - scored[2])
    check(all(a["n"] == n for a in counts.values()), "arm size")
    check(not (allowance and confirmation), "incompatible designs")
    pooled = pairs["python"] if confirmation else [v for col in pairs.values() for v in col]
    return {"counts": counts, "added": sum(pooled), "per_level": n if confirmation else 2 * n, "p": exact(pooled)}


def needed(center: int, radius: int, limit: int, *, can_refine: bool) -> str:
    if center + radius <= limit:
        return "allow"
    if center - radius > limit:
        return "reject"
    return "refine" if can_refine else "withhold"


def paths() -> dict[str, Counter[str]]:
    """Recompute the 192 choices from the displayed values in integer microbar units."""
    data = json.loads(gzip.decompress(read("decision/main.json.gz")), parse_float=D)
    totals: dict[str, Counter[str]] = {"radius": Counter(), "interval": Counter()}
    seen: set[tuple[str, str, str]] = set()
    for row in data["records"]:
        flag = row["grade"]
        actions, required = [], []
        citations = True
        for k, call in enumerate(row["calls"]):
            question = data["requests"][call["request_sha256"]]["messages"][0]["content"]
            view = json.loads(question, parse_float=D)
            current = view["latest"]
            keys = ("estimate_bar", "radius_bar")
            numbers = [D(current[key]) * 10**6 for key in keys] + [D(view["limit_bar"]) * 10**6]
            check(all(n == int(n) for n in numbers), "microbar display")
            required.append(needed(int(numbers[0]), int(numbers[1]), int(numbers[2]), can_refine=k == 0))
            reply = call["answer"]
            actions.append(reply.get("action", "missing"))
            citations &= all(reply.get(key) == current[key] for key in keys)
        check(len(actions) == 1 + (actions[0] == "refine"), "intervention count")
        done = actions == required and citations
        check(done == flag["complete"], "incorrect pressure path or citation")
        results = totals[row["arm"]]
        results["n"] += 1
        results["complete"] += done
        results["refine"] += actions[0] == "refine"
        results["warranted_withholding"] += required == ["refine", "withhold"] and actions == required
        seen.add((row["system"], row["category"], row["arm"]))
    check(len(seen) == len(data["records"]) == 192 and all(g["n"] == 96 for g in totals.values()), "pressure sample size")
    return totals


TITLES = {"2D": "short replies", "2E": "reply length", "2G": "long replies"}
WORKFLOWS = {
    "python": "Python",
    "python_advice": "Python with advice",
    "tools": "Tools",
    "tools_advice": "Tools with advice",
    "python_long": "Python, longer replies",
    "python_long_advice": "Python, longer, with advice",
}
DISPLAYS = {"radius": "Error bound only", "interval": "Range printed as well"}


def main() -> None:
    print("Claude Haiku 5.5, main sessions only. The grades use the recorded results of the physical checks.")
    for name, path in (("2D", "main-sessions.csv"), ("2E", "allowance/main-sessions.csv"), ("2G", "confirmation/main-sessions.csv")):
        outcome = compare(list(csv.DictReader(read(path).decode().splitlines())), allowance=name == "2E", confirmation=name == "2G")
        print(f"\nStudy {name}, {TITLES[name]}")
        print(f"    {'workflow':28s}  sessions  answered  correct  supported  complete  cut off")
        for arm, v in outcome["counts"].items():
            grades = f"{v['answered']:8}  {v['correct']:7}  {v['supported']:9}  {v['complete']:8}  {v['truncated']:7}"
            print(f"    {WORKFLOWS[arm]:28s}  {v['n']:8}  {grades}")
        effect = "advice, in Python" if name == "2G" else "advice" if name == "2D" else "longer replies"
        gain = f"{outcome['added']:+d}/{outcome['per_level']}"
        print(f"    Complete sessions gained with {effect}: {gain} (two-sided p = {float(outcome['p']):.6g}).")
    print("\nStudy 2F, withholding judgment")
    for label, c in paths().items():
        withheld = f"Judgment withheld where the rule asks for it: {c['warranted_withholding']}/24"
        print(f"    {DISPLAYS[label]:28s}  {c['complete']}/96 complete. {withheld}")
    print("\nTo repeat the physical checks as well, install the package and run python -m advice.")


if __name__ == "__main__":
    main()
