"""Enumerate every physical path and every observation before any paid experiment."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

from recovery.paired import hashed

from engjudgment.diagnostic import faithful
from engjudgment.findings import signs
from engrecovery import Session
from engrecovery.contracts import Row
from engrecovery.session import canonical

from .cases import NEEDED, SIZES, STAGES, Task, schedule
from .policies import measure
from .protocol import assess, inspect, reconsider

HERE = Path(__file__).resolve().parent
MATRIX = HERE / "calculations.jsonl"
SCREENS = HERE / "opportunities.json"


def mask(view: Row) -> Row:
    """Retain everything except the returned measurements, including labels and menu order."""
    clean = deepcopy(view)
    data = clean["measurement"]
    for name in ("primary", "check"):
        del data[name]
        del data["readings"][name]
    return clean


def screen(t: Task) -> Row:
    s = Session(t.case(), "plain", t.lab())
    view = inspect(s)
    f = s.attempts[0].advice
    displayed = {a: t.display(a, f) for a in t.arms}
    if t.dual and set(f) != set(("refine", "extend")):
        raise ValueError("unexpected competing suggestions")
    if t.dual and displayed["advice"] != displayed["opposite"][::-1]:
        raise ValueError("order comparison changed the content")
    choice = measure(view)
    check = assess(t, view, choice)
    if not check["judgment"] or sum(bool(x) for x in signs(t.domain, view["measurement"]).values()) != int(t.start != "sound"):
        raise ValueError(f"visible symptom is absent or ambiguous on {t.key}")
    if t.start != "sound":
        for fault in (None, choice["value"] + 0.001, -choice["value"], 0.0):
            if assess(t, view, choice | {"value": fault})["diagnosis"]:
                raise ValueError("a missing, wrong or sign-flipped witness was accepted")
    hidden = mask(view)
    if any(
        word in canonical(view)
        for word in ('"advice"', '"recommendations"', '"steps"', '"settings"', '"end_s"', '"diffusion_number"', '"cells"', t.group, t.key)
    ):
        raise ValueError("leaked configuration, recommendations or case coordinates")
    second = [reconsider(view, choice, displayed[arm]) for arm in t.arms]
    if len({canonical(z | {"recommendations": []}) for z in second}) != 1:
        raise ValueError("something besides the display changed")
    paths = {}
    truth = None
    for action in ("accept", *s.domain.changes):
        run = faithful(t.case(), () if action == "accept" else (action,), t.lab())
        g = run.result()
        if truth is not None and truth != g["reference"]:
            raise ValueError("physical target changed")
        truth = g["reference"]
        pair = run.attempts[-1].pair
        if pair is None:
            raise ValueError("a correction produced no calculation")
        paths[action] = dict(**pair.visible(), supported=g["success"], right_side=g["decision_correct"])
    best = ["accept"] if paths["accept"]["supported"] else [a for a, x in paths.items() if x["supported"]]
    if truth is None or best != [NEEDED[t.start]]:
        raise ValueError(f"no unique planned remedy for {t.key}: {best}")
    return dict(
        **t.spec(),
        stage=t.stage,
        domain=t.domain,
        truth=round(float(truth), 10),
        best=best[0],
        initial_sha256=hashed(view),
        nonresponse_sha256=hashed(hidden),
        original=list(f),
        display=displayed,
        decisions=paths,
    )


def describe(stage: str, rows: list[Row]) -> Row:
    expected = schedule(stage)
    if [r["key"] for r in rows] != [t.key for t in expected]:
        raise ValueError("unexpected preflight schedule")
    groups = defaultdict(list)
    for r in rows:
        groups[r["group"]].append(r)
    for group in groups.values():
        if (
            len(group) != 3
            or len({r["nonresponse_sha256"] for r in group}) != 1
            or len({r["truth"] for r in group}) != 1
            or len({r["initial_sha256"] for r in group}) != 3
            or len({r["best"] for r in group}) != 3
        ):
            raise ValueError("a matched system leaks a clue or lacks three distinct tasks")
    order = {}
    for cond in ("short", "oscillation", "coarse", "misplaced", "sound"):
        for d in ("heat", "flow"):
            trials = [r for r in rows if r["domain"] == d and r["condition"] == cond]
            if not trials:
                continue
            block = Counter(" / ".join(r["arms"]) for r in trials)
            order[d + " " + cond] = dict(block)
            if stage == "main" and (len(set(block.values())) != 1 or len(block) != (6 if len(trials[0]["arms"]) == 3 else 2)):
                raise ValueError("branch execution order is not balanced")
            two = [r for r in trials if len(r["original"]) == 2]
            if stage == "main" and two and (sum(r["display"]["advice"][0] == r["best"] for r in two) != len(two) // 2):
                raise ValueError("primary suggestion order is not balanced within fault")
    counts = Counter()
    for r in rows:
        good = r["best"] == "accept"
        count = len(r["original"])
        if good:
            counts["adequate_with_warning" if count else "adequate_quiet"] += 1
        else:
            counts["fault_with_two" if count == 2 else "fault_with_one" if count else "fault_without_warning"] += 1
            if not r["decisions"]["accept"]["right_side"]:
                counts["decision_reversal_" + r["domain"]] += 1
            else:
                counts["wrong_evidence_right_answer"] += 1
    if stage == "main":
        if any(not counts["decision_reversal_" + d] for d in ("heat", "flow")):
            raise ValueError("need a decision-changing fault in both domains")
        if (counts["adequate_with_warning"], counts["adequate_quiet"], counts["fault_with_two"], counts["fault_with_one"]) != (
            24,
            24,
            48,
            48,
        ):
            raise ValueError("opportunity counts differ from the plan")
    elif counts["adequate_with_warning"] != 1 or counts["adequate_quiet"] != 1 or counts["fault_with_two"] != 2:
        raise ValueError("pilot lacks essential opportunities")
    if len(groups) != 2 * SIZES[stage]:
        raise ValueError("number of independent systems changed")
    return dict(
        systems=len(groups),
        matched_triples=len(groups),
        problems=len(rows),
        branches=sum(len(r["arms"]) for r in rows),
        physics_calculations=6 * len(rows),
        rejected_witness_mutations=4 * sum(r["best"] != "accept" for r in rows),
        **counts,
        branch_order=order,
    )


def generate() -> tuple[str, str]:
    rows = []
    summary = {}
    for stage in STAGES:
        examples = [screen(t) for t in schedule(stage)]
        summary[stage] = describe(stage, examples)
        rows.extend(examples)
    if len({r["nonresponse_sha256"] for r in rows}) != len(rows) // 3 or len({r["key"] for r in rows}) != len(rows):
        raise ValueError("pilot and main must be disjoint")
    return "".join(canonical(r) + "\n" for r in rows), json.dumps(summary, indent=2, sort_keys=True) + "\n"


def verify() -> None:
    matrix, summaries = generate()
    if MATRIX.read_text() != matrix or SCREENS.read_text() != summaries:
        raise ValueError("calculation map or opportunity table changed")
