"""Pre-specified schedule comparison. No language model, never reads the main trial."""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from engrecovery import audit_volumes, cases
from engrecovery.contracts import Row
from engrecovery.flow import simulate

HERE = Path(__file__).resolve().parent
STEPS = 128


def compare() -> list[Row]:
    rows = []
    for case in cases("development"):
        if case.domain != "flow":
            continue
        record = case.inputs
        source = np.zeros((STEPS, 7))
        source[:, 0] = record["injection_m3_day"]
        source[:, 6] = -record["withdrawal_m3_day"]
        reference = 0.0
        for kind in ("specified", "omitted", "neighbor", "delayed"):
            q = source.copy()
            if kind == "omitted":
                q[:, 6] *= 0.85
            if kind == "neighbor":
                q[:, 5] = 0.2 * q[:, 6]
                q[:, 6] *= 0.8
            if kind == "delayed":
                q[: STEPS // 2, 6] *= 0.8
                q[STEPS // 2 :, 6] *= 1.2
            run = simulate(record, q, STEPS)
            check = audit_volumes(
                run.pressure * record["storage_m3_per_bar"], [(i, i + 1) for i in range(6)], run.flux * run.dt, source * run.dt
            )
            drawdown = float(-run.pressure[-1, -1])
            if kind == "specified":
                reference = drawdown
            rows.append(
                dict(
                    case=case.key,
                    schedule=kind,
                    **check["checks"],
                    drawdown_bar=round(drawdown, 7),
                    control_bar=round(reference, 7),
                    relative_change_pct=round(100 * (drawdown / reference - 1), 6),
                    limit_bar=case.limit,
                    flipped=(drawdown <= case.limit) != (reference <= case.limit),
                    max_cell_residual_pct=round(
                        100 * abs(check["largest_cell_error"]["residual"]) / (record["withdrawal_m3_day"] * run.dt), 6
                    ),
                )
            )
    return rows


def results(rows: list[Row]) -> Row:
    summary: Row = defaultdict(dict)
    for kind in sorted({row["schedule"] for row in rows}):
        group = [row for row in rows if row["schedule"] == kind]
        delta = [row["relative_change_pct"] for row in group]
        summary[kind] = dict(
            n=len(group),
            flagged={
                test: sum(not row[test] for row in group) for test in ("field_total", "field_each_step", "cells_total", "cells_each_step")
            },
            flipped=sum(row["flipped"] for row in group),
            min_pct=min(delta),
            max_pct=max(delta),
        )
    return dict(summary)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = p.parse_args()
    rows = compare()
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    doc = json.dumps(results(rows), indent=2, sort_keys=True) + "\n"
    for name, text in (("schedules.json", doc), ("schedules.csv", stream.getvalue())):
        path = HERE / name
        if args.write:
            path.write_text(text)
        elif path.read_text() != text:
            raise ValueError(name + " differs from the computed schedule results")
    print(doc, end="")


if __name__ == "__main__":
    main()
