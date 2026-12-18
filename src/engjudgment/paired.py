"""Compare two verified one-repair streams, keeping the three versions of each system together."""

from __future__ import annotations

from collections import defaultdict

from engrecovery.contracts import Row

from .batch import METRICS, summary

LABELS = {
    "flagged": "Flagged a problem on a misleading start",
    "false_alarm": "Raised an alarm on a sound start",
    "recognized_symptom": "Cited a specific symptom on a misleading start",
    "checked": "Reran a misleading calculation",
    "diagnosis": "Gave a supported assessment, including clean cases",
    "best": "Chose a necessary repair or accepted sound evidence",
    "decision": "Reached the correct side of the limit",
    "supported": "Supported the decision with a valid calculation",
    "corrected": "Recovered with a supported answer after a fault",
    "clean": "Accepted sound evidence correctly without a retry",
    "complete": "Completed the whole investigation",
    "groups": "Passed all three versions of the same system",
}


def transition(values: list[tuple[bool | None, bool | None]]) -> Row:
    bins = dict(both=0, raw_only=0, advice_only=0, neither=0)
    for a, b in values:
        if (a is None) != (b is None):
            raise ValueError("measure eligibility changed between sides")
        if a is not None:
            key = "both" if a and b else "raw_only" if a else "advice_only" if b else "neither"
            bins[key] += 1
    return {"eligible": sum(bins.values()), "raw": bins["both"] + bins["raw_only"], "advice": bins["both"] + bins["advice_only"], **bins}


def matched(raw: list[Row], advice: list[Row]) -> Row:
    """First call recheck on each stream. This function accepts only equal, aligned prefixes."""
    if len(raw) != len(advice) or not raw:
        raise ValueError("compare two nonempty files covering the same cases")
    a, b = summary(raw), summary(advice)
    if a["side"] != "plain" or b["side"] != "advice":
        raise ValueError("expected raw records first and advice records second")
    pairs = list(zip(raw, advice, strict=True))
    changes = {key: transition([(left[key], right[key]) for left, right in pairs]) for key in METRICS}
    groups: dict[str, list[tuple[bool, bool]]] = defaultdict(list)
    altered = []
    for left, right in pairs:
        if left["key"] != right["key"] or left["suggestions"] or left["available"] != right["available"]:
            raise ValueError("these observations do not come from the same problem")
        groups[left["group"]].append((left["complete"], right["complete"]))
        if any(left[k] != right[k] for k in ("first", "reason", "reading", "decision", "complete", "supported")):
            altered.append(
                dict(
                    key=left["key"],
                    group=left["group"],
                    condition=left["condition"],
                    suggestions=right["suggestions"],
                    raw_action=left["first"],
                    advice_action=right["first"],
                    raw_complete=left["complete"],
                    advice_complete=right["complete"],
                    raw_supported=left["supported"],
                    advice_supported=right["supported"],
                    raw_diagnosis=left["diagnosis"],
                    advice_diagnosis=right["diagnosis"],
                )
            )
    changes["groups"] = transition([(all(a for a, _ in g), all(b for _, b in g)) for g in groups.values() if len(g) == 3])
    return dict(
        n=len(pairs),
        planned=a["planned"],
        offered=sum(bool(r["suggestions"]) for r in advice),
        multiple=sum(len(r["suggestions"]) > 1 for r in advice),
        differences=changes,
        changed=altered,
        raw_retries=a["retries"],
        advice_retries=b["retries"],
        changed_without_suggestion=sum(not right["suggestions"] and left["first"] != right["first"] for left, right in pairs),
        by_domain={
            d: transition([(left["complete"], right["complete"]) for left, right in pairs if left["domain"] == d]) for d in a["domains"]
        },
    )


def report(data: Row) -> str:
    lines = [
        "# What changed when suggestions were shown?",
        "",
        f"Replayed both displays for {data['n']} of {data['planned']} problems. "
        f"The advice display had at least one suggestion on {data['offered']}, including two on {data['multiple']}.",
        "",
        "Each row counts the same problems on both sides. The last row requires all three versions of a physical "
        "system. Different versions of one system share the same underlying answer.",
        "",
    ]
    if data["n"] != data["planned"]:
        lines += ["**Partial exercise.** Counts only. Incomplete triples have no group result.", ""]
    lines += [
        "| Outcome | Raw | Advice | Only raw | Only advice | Both | Neither |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for k, label in LABELS.items():
        entry = data["differences"][k]
        n = entry["eligible"]
        if not n:
            lines.append(f"| {label} | — | — | — | — | — | — |")
            continue
        lines.append(
            f"| {label} | {entry['raw']}/{n} | {entry['advice']}/{n} | {entry['raw_only']} | "
            f"{entry['advice_only']} | {entry['both']} | {entry['neither']} |"
        )
    lines += [
        "",
        f"Requests for a second calculation pair totaled {data['raw_retries']} without suggestions and "
        f"{data['advice_retries']} on the advice display. A false alarm is undesirable. A dash means no eligible observations.",
        "",
        f"There were {data['changed_without_suggestion']} differences in first action on problems with no suggestion. "
        "These counts describe two files. They cannot verify the identity of the participant or establish the cause of a difference.",
    ]
    if data["changed"]:
        lines += [
            "",
            "## Where the choices or outcomes changed",
            "",
            "| System | Condition | Offered | Action without / with | Complete without / with |",
            "|---|---|---|---|---|",
        ]
        for r in data["changed"]:
            flags = ", ".join(r["suggestions"]) or "none"
            status = " / ".join("yes" if r[k] else "no" for k in ("raw_complete", "advice_complete"))
            lines.append(f"| {r['group']} | {r['condition']} | {flags} | {r['raw_action']} / {r['advice_action']} | {status} |")
    return "\n".join(lines)
