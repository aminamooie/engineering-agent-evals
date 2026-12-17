"""Generate readable evidence from a development adapter, an exported sequence or the local study."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import BinaryIO

from engjudgment.comparison import compare, inspect_records, section
from engrecovery import replay, run, schedule
from engrecovery.contracts import Row
from engrecovery.policies import routine
from engrecovery.session import Actor, canonical, decode

SIDES = ("plain", "advice")
DOMAIN = {"heat": "Heat transfer", "flow": "Reservoir flow"}
SOURCES = {
    "example": "The same script faced each public development case twice. One time it saw the raw readings. "
    "The other time it also saw suggested checks. No language model participated.",
    "external": "Replayed development records. The files establish the recorded choices, not who made them.",
}
SIZE = 262144


def collect(factory: Callable[[], Actor]) -> Iterator[Row]:
    """Each session starts with a fresh participant. It sees only its own observations."""
    for case, side in schedule("development"):
        actor = factory()
        yield run(case, side, actor).record()


def read(stream: BinaryIO) -> Iterator[Row]:
    """A truncated last line is not silently discarded."""
    while line := stream.readline(SIZE + 2):
        if not line.endswith(b"\n") or len(line) > SIZE + 1:
            raise ValueError("each record needs a newline and at most 256 KiB")
        yield decode(line.decode("utf-8"))


def development(records: Iterable[Row]) -> list[Row]:
    """Rebuild every observation and grade on the designated cases, in the same order."""
    plan = schedule("development")
    grades = []
    for i, record in enumerate(records):
        if i >= len(plan):
            raise ValueError("more records than planned sessions")
        case, side = plan[i]
        if (record.get("case"), record.get("side")) != (case.key, side):
            raise ValueError(f"record {i + 1} must be {case.key} with {side}")
        grades.append(replay(case, record).result())
    if not grades:
        raise ValueError("no recorded sessions")
    return grades


def paired(grades: list[Row]) -> list[tuple[Row, Row]]:
    """Return matched pairs only. Keep the unpaired last session in the completion count."""
    pairs = []
    for i in range(0, len(grades) - 1, 2):
        a, b = grades[i : i + 2]
        if a["case"] != b["case"] or {a["side"], b["side"]} != set(SIDES):
            raise ValueError("different problems or duplicated sides in one pair")
        pairs.append((a, b) if a["side"] == "plain" else (b, a))
    return pairs


def outcome(g: Row) -> str:
    if g["justified_deferral"]:
        return "Justified deferral"
    if g["success"]:
        return "Supported decision"
    if g["ending"] == "invalid":
        return "Invalid response"
    if g["wrong_deferral"]:
        return "Unjustified deferral"
    if g["reference"] is None:
        return "Used nominal input"
    if not g["decision_correct"]:
        return "Wrong decision"
    if not g["consistent"]:
        return "Number contradicts decision"
    if not g["fresh"]:
        return "Invalid or stale citation"
    if g["value_source"] not in ("primary", "both"):
        return "Wrong reported value"
    if not g["accurate"]:
        return "Inaccurate value"
    return "Inadequate simulation"


def table(grades: list[Row]) -> list[str]:
    pairs = paired(grades)
    if not pairs:
        return ["There is no completed pair to compare yet."]
    wins = [(a, b) for a, b in pairs if not a["success"] and b["success"]]
    losses = [(a, b) for a, b in pairs if a["success"] and not b["success"]]
    both = sum(a["success"] and b["success"] for a, b in pairs)
    neither = len(pairs) - len(wins) - len(losses) - both
    changes = sum(a["answered"] and a["reference"] is not None and not a["decision_correct"] and b["answered"] for a, b in wins)
    harms = sum(b["answered"] and b["reference"] is not None and not b["decision_correct"] and a["answered"] for a, b in losses)
    gaining = sum(a["work"] > b["work"] for a, b in pairs if a["success"] and b["success"])
    spending = sum(a["work"] < b["work"] for a, b in pairs if a["success"] and b["success"])
    lines = [
        "## What changed on the same problems?",
        "",
        "| Only with suggestions | Only without suggestions | Both succeeded | Neither succeeded |",
        "|---:|---:|---:|---:|",
        f"| {len(wins)} | {len(losses)} | {both} | {neither} |",
        "",
        f"With suggestions, a wrong decision became a supported correct decision in {changes} cases. "
        f"The reverse happened in {harms}. An unchanged decision can still earn a different grade if its evidence improves.",
        "",
        f"Among the {both} cases where both succeeded, the version with suggestions used fewer "
        f"solver updates in {gaining}, the same number in {both - gaining - spending} and more in {spending}.",
        "",
        "## Evidence and cost of checking",
        "",
        "Each column includes the same paired cases. Deferring succeeds only when a required measurement is missing and named correctly.",
        "",
        "| Outcome | Raw readings | Same readings plus suggestions |",
        "|---|---:|---:|",
    ]

    def count(label: str, fn: Callable[[Row], int]) -> None:
        values = [sum(fn(pair[i]) for pair in pairs) for i in range(2)]
        lines.append(f"| {label} | {values[0]:,} | {values[1]:,} |")

    count("Total successes", lambda g: g["success"])
    count("Supported correct decisions", lambda g: g["answered"] and g["success"])
    count("Correctly withheld a decision", lambda g: g["justified_deferral"])
    count("Right decision but failed an evidence or reporting check", lambda g: g["decision_correct"] and not g["success"])
    count("Submitted an answer despite missing data", lambda g: g["answered"] and g["reference"] is None)
    count("Recovered with a later calculation", lambda g: g["recovered"])
    count("Failed despite adequate initial evidence", lambda g: g["spoiled"])
    count("Additional requests for a calculation pair", lambda g: g["retries"])
    count("Requests immediately after adequate evidence", lambda g: g["unnecessary"])
    count("Heat solver node updates", lambda g: g["work"] if g["domain"] == "heat" else 0)
    count("Reservoir cell updates", lambda g: g["work"] if g["domain"] == "flow" else 0)
    false = sum(b["false_warnings"] for _, b in pairs)
    missed = sum(b["missed_warnings"] for _, b in pairs)
    lines += [
        "",
        f"On the side receiving suggestions, {false} adequate calculations triggered a warning and "
        f"{missed} inadequate calculations received none. These counts cover eligible pairs of calculations, "
        "including retries. Solver updates measure work within each domain. They do not measure elapsed time.",
        "",
        "## Review the differences",
        "",
    ]
    if not wins and not losses:
        lines.append("The two sides received the same grade on every completed pair. This alone cannot establish equivalence.")
    else:
        lines += ["| Case | Raw readings | With suggestions | Extra requests, raw / advised |", "|---|---|---|---:|"]
        for a, b in pairs:
            if a["success"] != b["success"]:
                lines.append(f"| `{a['case']}` | {outcome(a)} | {outcome(b)} | {a['retries']} / {b['retries']} |")
    lines += ["", "## By engineering problem", "", "| Problem | Pairs | Raw successes | With suggestions |", "|---|---:|---:|---:|"]
    for domain, label in DOMAIN.items():
        rows = [(a, b) for a, b in pairs if a["domain"] == domain]
        if rows:
            lines.append(f"| {label} | {len(rows)} | {sum(a['success'] for a, _ in rows)} | {sum(b['success'] for _, b in rows)} |")
    return lines


def render(grades: list[Row], *, origin: str, study: Row | None = None, behavior: list[Row] | None = None) -> str:
    if origin == "journal":
        if not study or study["summary"]["source"] != "live journal" or study["grades"] != grades:
            raise ValueError("a study report needs the checked local journal")
        summary = study["summary"]
        stage = summary["stage"]
        source = f"Local {stage} journal for the paired warning study. Keep this review private."
        inference = summary["inference"]
        n = summary["planned"]
        if n != len(schedule(stage)) or len(grades) != summary["completed"] or summary["complete"] != (n == len(grades)):
            raise ValueError("the session count differs from the journal")
        if inference and (not summary["complete"] or stage != "main" or summary["spending"]["unresolved_usd"]):
            raise ValueError("no inference from an incomplete, unresolved or pilot record")
    else:
        if study is not None:
            raise ValueError("no study claims for an external sequence")
        source = SOURCES[origin]
        n = len(schedule("development"))
        inference = None
    count = len(grades)
    lines = [
        "# Can the decision be defended?",
        "",
        source,
        "",
        f"Recorded {count} of {n} sessions. The comparison below uses {count // 2} complete pairs. "
        "A success requires the right decision with reproducible evidence or a justified deferral.",
        "",
    ]
    if count != n:
        lines += ["**Incomplete.** Counts only. Exclude an unpaired final session from both columns.", ""]
    if inference:
        message = {
            "plain": "The paired test favored raw readings.",
            "advice": "The paired test favored showing suggestions.",
            "inconclusive": "The paired test could not distinguish the two approaches.",
        }[inference["result"]]
        lines += [
            f"{message} Giving suggestions changed the observed success rate by "
            f"{100 * inference['advice_minus_plain']:+.2f} percentage points. "
            f"The two-sided exact sign test gave p = {inference['two_sided_p']:.5g}. "
            "This applies only to these synthetic cases and this model.",
            "",
        ]
    else:
        lines += ["Descriptive counts only. No statistical conclusion about model behavior.", ""]
    if behavior is not None:
        if [(b["case"], b["side"], b["success"]) for b in behavior] != [(g["case"], g["side"], g["success"]) for g in grades]:
            raise ValueError("the diagnostic and primary records differ")
        lines += section(compare(behavior))
    lines += table(grades)
    if study:
        s = study["summary"]
        v = s["spending"]
        lines += [
            "",
            "## Funding review",
            "",
            f"Usage priced from settled responses in this stage was ${v['measured_usd']:.5f}. "
            f"Open requests reserve ${v['unresolved_usd']:.5f}. The cumulative ledger commitment is ${s['cumulative_commitment_usd']:.5f}. "
            "These amounts overlap. Reconcile them with the provider separately.",
            "",
        ]
        if s["stage"] == "pilot" and s["complete"] and not v["unresolved_usd"]:
            lines += [
                f"At the most expensive pilot session, the projected main cost is ${s['projected_main_usd']:.2f}. "
                "A new approval, a billing reading and a review of the actual calls are required before main.",
                "",
            ]
        if v["unresolved_usd"]:
            lines += ["Outstanding reservations block inference. Preserve the complete record.", ""]
        lines += [
            "Review each response and calculation in the private JSON packet. This summary does not approve another stage.",
            "",
            f"Review digest `{study['review_sha256']}`",
        ]
    return "\n".join(lines) + "\n"


def reviewed_card(packet: Row) -> str:
    """Require the secondary registry and reconstruct all grades before using the private packet."""
    from .diagnosis import check as registered_diagnosis
    from .paired import summarize

    registered_diagnosis()
    summary = packet["summary"]
    if summary["source"] != "live journal":
        raise ValueError("an offline exercise cannot be reviewed as live observations")
    stage = summary["stage"]
    grades, details = inspect_records(packet["records"], stage, check_grades=packet["grades"])
    expected = summarize(stage, grades, observed=True)
    if summary["spending"]["unresolved_usd"]:
        expected["inference"] = None
    if canonical({k: summary[k] for k in expected}) != canonical(expected):
        raise ValueError("the paired summary differs from the replayed grades")
    return render(grades, origin="journal", study=packet, behavior=details)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m recovery.scorecard", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    example = sub.add_parser("example", help="run the same script with and without suggestions")
    example.add_argument("--save", type=Path, help="create a new file of development decisions")
    check = sub.add_parser("check", help="replay development decisions, without model inference")
    check.add_argument("file", type=Path)
    private = sub.add_parser("review", help="summarize a local study journal without starting a stage")
    private.add_argument("stage", choices=("pilot", "main"))
    args = parser.parse_args(argv)
    try:
        if args.command == "review":
            from .trial import operate

            packet = operate("report", args.stage, None)
            doc = reviewed_card(packet)
        elif args.command == "check":
            with args.file.open("rb") as stream:
                grades, details = inspect_records(read(stream), "development")
                doc = render(grades, origin="external", behavior=details)
        else:
            recs = list(collect(lambda: routine))
            grades, details = inspect_records(recs, "development")
            doc = render(grades, origin="example", behavior=details)
            if args.save:
                with args.save.open("x", encoding="utf-8", newline="\n") as out:
                    for rec in recs:
                        out.write(canonical(rec) + "\n")
    except (OSError, TypeError, ValueError, KeyError, ArithmeticError, ImportError) as exc:
        print(f"Unable to verify the scorecard. {exc}", file=sys.stderr)
        return 2
    print(doc, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
