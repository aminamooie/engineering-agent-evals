"""Build the offline walkthrough from the same observations, histories and grades as the CLI."""

from __future__ import annotations

import argparse
import csv
import json
from copy import deepcopy
from pathlib import Path

import numpy as np
from followup.pair_audit import replay

from engevals import harness
from engrecovery import Case, Session, cases, run
from engrecovery.cases import worked_example
from engrecovery.contracts import Row
from engrecovery.flow import simulate
from engrecovery.policies import retry, routine, submit
from engrecovery.session import canonical

HERE = Path(__file__).resolve().parent


def lab(case: Case) -> Row:
    """Compute the finite decision tree in Python. Keep parseable exact call records for downloads."""
    root = Session(case, "advice")
    obs = root.observation()
    nodes: Row = {}

    def visit(s: Session) -> str:
        call = s.attempts[-1]
        label = str(call.number) + "-" + ",".join(call.settings)
        if label in nodes:
            return label
        record = s.observation()
        complete = deepcopy(s)
        complete.take(submit(record))
        grade = complete.result()
        audit = grade["audits"][-1]
        nodes[label] = dict(
            call={side: canonical(call.visible(side)) for side in ("plain", "advice")},
            supported=grade["supported"],
            reference=round(grade["reference"], 10) if grade["reference"] else None,
            fresh=grade["fresh"],
            decision_correct=grade["decision_correct"],
            success=grade["success"],
            failures=[k for k, ok in audit["tests"].items() if not ok] if audit else [],
            work=call.pair.work if call.pair else 0,
            next={},
        )
        if record["remaining"]:
            for action in record["changes"]:
                another = deepcopy(s)
                another.take(retry(action, "other"))
                nodes[label]["next"][action] = visit(another)
        return label

    start = visit(root)
    return dict(
        key=case.key,
        domain=case.domain,
        unit=obs["unit"],
        limit=case.limit,
        inputs=case.inputs,
        correction=case.correction,
        missing=case.missing,
        changes=obs["changes"],
        start=start,
        nodes=nodes,
    )


def reservoir() -> Row:
    case = worked_example()
    inputs = case.inputs
    ep = run(case, "advice", routine)
    rows = {}
    q = np.zeros((128, 7))
    q[:, 0] = inputs["injection_m3_day"]
    q[:, 6] = -inputs["withdrawal_m3_day"]
    for name in ("neighbor", "specified", "delayed"):
        wells = q.copy()
        if name == "neighbor":
            wells[:, 5] = 0.2 * q[:, 6]
            wells[:, 6] *= 0.8
        if name == "delayed":
            wells[:64, 6] *= 0.8
            wells[64:, 6] *= 1.2
        trace = simulate(inputs, wells, 128)
        data = next(
            r
            for r in csv.DictReader((HERE / "schedules.csv").read_text().splitlines())
            if r["case"] == "development-flow-borderline-1" and r["schedule"] == name
        )
        if abs(float(data["drawdown_bar"]) + trace.pressure[-1, -1]) > 1e-6:
            raise ValueError("pressure in the chart differs from the schedule test")
        rows[name] = dict(
            drop=[round(float(-v), 5) for v in trace.pressure[:, 6]],
            value=float(data["drawdown_bar"]),
            field=data["field_total"] == "True",
            local=data["cells_total"] == "True",
            worst=float(data["max_cell_residual_pct"]),
        )
    return dict(
        limit=case.limit, reference=round(ep.result()["reference"], 6), days=inputs["days"], rate=inputs["injection_m3_day"], rows=rows
    )


def heat(archive: list[Row]) -> Row:
    rows = []
    for key in ("main/self_reporting/finite_pulse-03-r1", "main/plain/finite_pulse-03-r0"):
        row = next(r for r in archive if r["run"] == key)
        _, log = harness.read_transcript(HERE.parent / "runs" / (key + ".jsonl"))
        reading = replay(log[int(row["confirmation"]) - 1])
        time = reading.run.fo / reading.scale
        # Denser around the crossing. The reference in the table is scored on every solver time.
        ticks = np.unique(np.r_[np.linspace(0, float(time[-1]), 240), np.linspace(0.185, 0.205, 80)])
        points = [
            [round(float(x) * 1000, 3), round(float(y), 6)] for x, y in zip(ticks, np.interp(ticks, time, reading.run.rear), strict=True)
        ]
        rows.append(
            dict(
                key=key,
                pair=[row["confirmation"], row["refinement"]],
                end=float(row["end_s"]),
                points=points,
                observed=float(row["observed_s"]) * 1000,
                reference=float(row["reference_full_s"]) * 1000,
                error=float(row["timing_error_pct"]),
                peak=round(float(reading.run.rear.max()), 6),
                earlier=row["earlier_short_calls"],
            )
        )
    return dict(rows=rows, control=json.loads((HERE / "history.json").read_text())["duration_only"][0])


def generate() -> Row:
    history = list(csv.DictReader((HERE / "history.csv").read_text().splitlines()))
    if len(history) != 160 or not all(r["registered_pass"] == "True" for r in history):
        raise ValueError("unexpected old study outcomes")
    archive = [
        dict(
            key=r["run"],
            timing=float(r["timing_error_pct"]),
            curve=float(r["worst_curve_pct"]),
            window=r["window_flag"] == "True",
            shape=r["curve_flag"] == "True",
            replaced=r["longer_replacement"] == "True",
            first=int(r["confirmation"]),
            second=int(r["refinement"]),
        )
        for r in history
    ]
    result: Row = dict(
        reservoir=reservoir(),
        heat=heat(history),
        archive=archive,
        development=json.loads((HERE / "scripted.json").read_text())["development"],
        transfer=json.loads((HERE / "transfer.json").read_text()),
        schedules=json.loads((HERE / "schedules.json").read_text()),
        labs=[lab(c) for c in [worked_example(), *cases()]],
    )
    print(
        f"{len(archive)} historical rows, {len(result['labs'])} practice problems, "
        f"{sum(len(lab['nodes']) for lab in result['labs'])} graded states",
        flush=True,
    )
    return result


def render(data: Row) -> str:
    page = (HERE / "walkthrough.html.in").read_text()
    if page.count("{{DATA}}") != 1:
        raise ValueError("place the data in one location")
    return page.replace("{{DATA}}", canonical(data).replace("<", r"\u003c"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    target = HERE / "index.html"
    page = render(generate())
    if args.write:
        target.write_text(page)
    elif target.read_text() != page:
        raise ValueError("the interactive walkthrough differs from the observations or the template")


if __name__ == "__main__":
    main()
