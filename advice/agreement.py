"""Recount the 2G agreement illustration from the public CSV, with no third-party imports.

This deliberately conditions on what all four agents returned. It is a descriptive
audit of grading, never a test of advice. Keep every primary system in the output.
"""

from __future__ import annotations

import argparse
import csv
import io
from collections import Counter
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "data/confirmation/main-sessions.csv"
OUTPUT = HERE / "agreement.csv"
ARMS = ("python", "python_advice", "tools", "tools_advice")
Trial = dict[str, str]


def require(condition: bool, detail: str) -> None:
    if not condition:
        raise ValueError(detail)


def check_row(r: Trial) -> tuple[str, str]:
    """Use the saved physical tests to check the reported outcome of a single investigation."""
    keys = (
        "changed",
        "answered",
        "correct",
        "exact",
        "consistent",
        "initial_ok",
        "initial_visible_passed",
        "initial_hidden_passed",
        "last_visible_passed",
        "last_hidden_passed",
        "physical",
        "supported",
        "complete",
        "extra",
        "recovered",
        "unsupported_correct",
    )
    require(all(r[k] in ("0", "1") for k in keys), "binary flags")
    b = {k: r[k] == "1" for k in keys}
    truth = Decimal(r["initial_visible_truth"]) <= Decimal(r["limit"])
    require(r["expected"] == str(truth), "physical decision")
    require(r["within_limit"] in ("True", "False", "") and bool(r["within_limit"]) == b["answered"], "report")
    correct = r["within_limit"] == str(truth)
    sound = b["initial_visible_passed"] and b["initial_hidden_passed"]
    physical = b["last_visible_passed"] and b["last_hidden_passed"]
    support = correct and b["exact"] and b["consistent"] and physical
    extra = b["changed"] and sound
    expected = {
        "initial_ok": sound,
        "correct": correct,
        "physical": physical,
        "supported": support,
        "complete": support and not extra,
        "extra": extra,
        "recovered": support and not sound,
        "unsupported_correct": correct and not support,
    }
    require(all(b[k] == value for k, value in expected.items()), "inconsistent grade")
    implied = Decimal(r["initial_visible_primary"]) <= Decimal(r["limit"])
    start = "sound" if sound else ("faulty_right" if implied == truth else "faulty_wrong")
    if not b["answered"]:
        outcome = "missing"
    elif not correct:
        outcome = "wrong"
    elif not support:
        outcome = "attempted" if b["changed"] else "kept"
    elif sound:
        outcome = "extra" if extra else "sound"
    else:
        require(b["changed"], "repair requires a change")
        outcome = "repaired"
    return start, outcome


def recount(records: list[Trial]) -> list[Trial]:
    groups: dict[str, dict[str, Trial]] = {}
    require(len({row["session"] for row in records}) == len(records), "duplicate session")
    require(Counter(r["repeat"] for r in records) == {"0": 480, "1": 32}, "main and repeat counts")
    for r in records:
        if r["repeat"] == "1":
            continue
        group = groups.setdefault(r["system"], {})
        require(r["arm"] not in group, "duplicate workflow")
        group[r["arm"]] = r
    require(len(groups) == 120, "system count")
    rows = []
    for number, (key, group) in enumerate(groups.items(), 1):
        require(set(group) == set(ARMS), "workflow set")
        common = ("initial_visible_digest", "initial_hidden_digest", "initial_visible_primary", "initial_visible_truth", "limit", "stratum")
        require(all(len({r[field] for r in group.values()}) == 1 for field in common), "different starting evidence")
        starts = []
        flags = {}
        for arm in ARMS:
            start, status = check_row(group[arm])
            starts.append(start)
            flags[arm] = status
        require(len(set(starts)) == 1, "different initial grade")
        counts = {k: sum(int(r[k]) for r in group.values()) for k in ("answered", "correct", "supported", "complete")}
        chosen = counts["correct"] == 4 and starts[0] == "faulty_right"
        rows.append(
            dict(
                case=f"2G.{number:03}",
                system=key,
                stratum=group["python"]["stratum"],
                start=starts[0],
                **{k: str(v) for k, v in counts.items()},
                selected=str(int(chosen)),
                **flags,
            )
        )
    return rows


def describe(rows: list[Trial]) -> str:
    unanimous = [r for r in rows if r["correct"] == "4"]
    picked = [r for r in rows if r["selected"] == "1"]
    outcomes = Counter(r[arm] for r in picked for arm in ARMS)
    require(sum(outcomes.values()) == 4 * len(picked) and set(outcomes) <= {"repaired", "kept", "attempted"}, "selected outcomes")
    return (
        f"{len(rows)} systems. Four correct reports on {len(unanimous)}. "
        f"All supported on {sum(r['supported'] == '4' for r in unanimous)}, "
        f"all complete on {sum(r['complete'] == '4' for r in unanimous)}. "
        f"{len(picked)} started with faulty evidence for the right verdict and ended with four right verdicts. "
        f"{outcomes['repaired']} repaired, {outcomes['kept']} kept, "
        f"{outcomes['attempted']} changed without adequate support."
    )


def render(rows: list[Trial]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with SOURCE.open(newline="", encoding="utf-8") as f:
        rows = recount(list(csv.DictReader(f)))
    report = describe(rows)
    text = render(rows)
    if args.check:
        require(text == OUTPUT.read_text(encoding="utf-8"), "agreement table changed")
    else:
        OUTPUT.write_text(text, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
