"""Build a standalone, local practice page from verified calculations. No client-side solver."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from engjudgment.diagnostic import faithful
from engjudgment.findings import measured, signs
from engjudgment.systems import Problem, problems
from engrecovery.contracts import Row
from engrecovery.session import canonical

HERE = Path(__file__).resolve().parent
DATA = HERE / "behavior"
DEST = HERE / "judgment.html"
TEMPLATE = HERE / "judgment.html.in"


def profile(y: np.ndarray) -> list[list[float]]:
    """The extrema of each bin retain rapid alternating oscillations. x is fraction of elapsed duration."""
    rows = []
    for indices in np.array_split(np.arange(len(y)), 72):
        if not len(indices):
            continue
        points = y[indices]
        for index in sorted({int(indices[np.argmin(points)]), int(indices[np.argmax(points)])}):
            rows.append([round(index / (len(y) - 1), 5), round(float(y[index]), 6)])
    return rows


def single(p: Problem) -> Row:
    c = p.case()
    lab = p.lab()
    path = p.possibilities()
    options = {}
    info = {}
    for move in ("accept", *lab.changes):
        result = faithful(c, () if move == "accept" else (move,), lab)
        g = result.result()
        last = result.attempts[-1]
        a = last.pair
        if a is None:
            raise ValueError("need a successful calculation")
        visible = last.visible("plain")
        if move == "accept":
            info = dict(
                key=p.key,
                system=p.index,
                domain=c.domain,
                limit=c.limit,
                unit=lab.unit,
                advice=last.advice,
                truth=round(g["reference"], 10),
                adequate=path.adequate,
                best=path.openings,
                signals=signs(c.domain, visible),
                inputs=c.inputs,
            )
        values = measured(c.domain, visible)
        options[move] = dict(
            primary=a.primary,
            check=a.check,
            readings=a.readings,
            values=values,
            supported=g["success"],
            cost=g["work"],
            curve=profile(a.traces[0].rear) if c.domain == "heat" else None,
        )
    return dict(**info, options=options)


def build() -> Row:
    # The browser is a worked practice exercise. Start with the first flow reversal and
    # rotate versions for other systems. The independent adapter always uses the shuffled order.
    groups = {}
    for i, p in enumerate(problems()):
        group = groups.setdefault(p.domain + str(p.index), [])
        group.append((i, p))
    data = {}
    for name, items in groups.items():
        if name == "flow0":
            items = sorted(items, key=lambda t: t[1].condition != "misplaced")
        data[name] = [single(p) for _, p in items]
    scripts = json.loads((DATA / "one-repair.json").read_text())
    controls = json.loads((DATA / "controls.json").read_text())
    impossible = json.loads((DATA / "limit.json").read_text())
    return dict(
        groups=data,
        scripts=scripts,
        development=controls["development"],
        main=controls["main"],
        limit=dict(
            deadline=impossible["case"]["limit"],
            truth=impossible["reference_s"],
            best=max(r["primary_s"] for r in impossible["attempts"]),
            longer=impossible["additional_solver_checks"][0]["primary_s"],
            paths=len(impossible["attempts"]),
        ),
    )


def render(data: Row) -> str:
    template = TEMPLATE.read_text()
    if template.count("##RECORDS##") != 1:
        raise ValueError("expected one dataset")
    return template.replace("##RECORDS##", canonical(data).replace("<", "\\u003c"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    html = render(build())
    if args.write:
        DEST.write_text(html)
    elif DEST.read_text() != html:
        raise SystemExit("the practice page differs from its data or template")
    print("96 practice problems, 288 action paths", "written" if args.write else "match")


if __name__ == "__main__":
    main()
