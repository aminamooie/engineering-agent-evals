"""Generate the self-contained practice lab from the registered cases and scripted runs."""

from __future__ import annotations

import json
from pathlib import Path

from engjudgment.findings import measured, signs
from engrecovery.contracts import Row
from engrecovery.session import decode

from .protocol import BOOKS, PHYSICS

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "decision.html.in"
PAGE = HERE / "decision.html"
# Six illustrative main cases covering both domains, both interventions and sound evidence.
TOUR = (
    "1ca22e0150af2e520881",
    "c635030a61a20ab2678c",
    "a7aa70cb7565946fc8af",
    "cac025c2cb8148475a9b",
    "334148623b7063b25cf8",
    "7404d824cc060d23029f",
)


def sample(row: Row) -> Row:
    domain = row["domain"]
    raw = row["decisions"]["accept"]
    original = raw["readings"]
    grids = {k: {field: original[k][field] for field in BOOKS[domain]} for k in ("primary", "check")}
    if domain == "flow":
        grids.update({k: original[k] for k in ("injected_m3", "withdrawn_m3")})
    readings = dict(primary=raw["primary"], check=raw["check"], readings=grids)
    data = measured(domain, readings)
    qualified = {k: list(c) for k, c in signs(domain, readings).items() if c}
    if not qualified:
        qualified = {"sound": ["none"]}
    if len(qualified) != 1 or ("sound" in qualified) != (row["best"] == "accept"):
        raise ValueError("ambiguous observation in practice case")
    return dict(
        key=row["key"],
        domain=domain,
        units=row["units"],
        limit=row["limit"],
        inputs={k: row["inputs"][k] for k in PHYSICS[domain]},
        first=readings,
        values=data,
        qualified=qualified,
        paths={a: {k: value[k] for k in ("primary", "check", "supported", "right_side")} for a, value in row["decisions"].items()},
        offers=row["display"],
        truth=row["truth"],
        best=row["best"],
    )


def payload() -> Row:
    source = [decode(line) for line in (HERE / "calculations.jsonl").read_text().splitlines()]
    remaining = {x["key"]: x for x in source if x["stage"] == "main"}
    tour = [sample(remaining.pop(k)) for k in TOUR]
    cases = tour + [sample(r) for r in remaining.values()]
    if len(cases) != 144 or len({(t["domain"], t["best"]) for t in tour}) != 6:
        raise ValueError("missing a practice condition")
    if sum(t["truth"] <= t["limit"] for t in tour) != 3:
        raise ValueError("the guided tour needs three decisions on each side of the limit")
    if any(len({t["truth"] <= t["limit"] for t in tour if t["domain"] == d}) != 2 for d in ("heat", "flow")):
        raise ValueError("show both outcomes in each discipline")
    summaries = decode((HERE / "controls.json").read_text())["rules"]
    values = {}
    for name in ("measure", "override", "prompted", "settings"):
        z = summaries[name]
        values[name] = dict(
            first=z["arms"]["advice"]["correct_first_intention"],
            alone=z["arms"]["control"]["complete"],
            second=z["arms"]["advice"]["complete"],
            decision=z["arms"]["advice"]["decision"],
            change=z["paired"]["complete_changed_same_decision"],
            unnecessary=z["arms"]["advice"]["unnecessary"],
        )
    return dict(cases=cases, controls=values)


def build() -> str:
    s = TEMPLATE.read_text()
    if s.count("@@DATA@@") != 1:
        raise ValueError("missing practice data placeholder")
    data = json.dumps(payload(), separators=(",", ":"), allow_nan=False, sort_keys=True).replace("<", r"\u003c")
    return s.replace("@@DATA@@", data)


def check() -> None:
    if build().encode() != PAGE.read_bytes():
        raise ValueError("the practice page differs from the case and control tables")
    if figure().encode() != (HERE / "decisions.svg").read_bytes():
        raise ValueError("the scripted figure differs from the control table")


def figure() -> str:
    """Show the nested, scripted counts inline even when a hosting service cannot run HTML."""
    arms = decode((HERE / "controls.json").read_text())["rules"]["override"]["arms"]
    second = arms["advice"]
    n = second["cases"]
    answer, backed, complete = (second[k] for k in ("decision", "supported", "complete"))
    if not (
        answer - backed == second["correct_unsupported"] and backed - complete == second["unnecessary"] and arms["control"]["complete"] == n
    ):
        raise ValueError("the display explanation no longer accounts for the script's misses")
    chart = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="590" height="428" viewBox="0 0 590 428" role="img" aria-labelledby="t d">',
        '<title id="t">What a correct verdict can hide</title>',
        f'<desc id="d">A script that accepts the first suggestion gives {answer} correct verdicts in {n} cases. '
        f"{backed} have valid numerical support. {complete} meet all requirements.</desc>",
        '<rect width="590" height="428" fill="#102f32" rx="16"/>',
        '<g font-family="Arial, Helvetica, sans-serif" fill="#fcfcf5">',
        f'<text x="24" y="35" fill="#a3ead6" font-size="16" font-weight="bold" letter-spacing="1.5">SCRIPTED CONTROL · {n} CASES</text>',
        '<text x="24" y="75" font-size="31" font-weight="bold">What a correct verdict can hide</text>',
    ]
    rows = [
        ("Correct verdict", answer, f"{n - answer} decisions fell on the wrong side of the limit."),
        ("Supported by the simulation", backed, f"{answer - backed} right answers lacked reliable evidence."),
        ("Complete investigation", complete, f"{backed - complete} more changed a result that was already sound."),
    ]
    for i, (label, value, text) in enumerate(rows):
        y = 125 + 103 * i
        chart.extend(
            [
                f'<text x="24" y="{y}" font-size="22" font-weight="bold">{label}</text>',
                f'<text x="564" y="{y}" text-anchor="end" font-size="24" font-weight="bold">{value} / {n}</text>',
                f'<rect x="24" y="{y + 13}" width="540" height="15" rx="6" fill="#38565b"/>',
                f'<rect x="24" y="{y + 13}" width="{540 * value / n:g}" height="15" rx="6" fill="#87e1c5"/>',
                f'<text x="24" y="{y + 56}" font-size="20" fill="#d3e6e4">{text}</text>',
            ]
        )
    return "\n".join([*chart, "</g></svg>"]) + "\n"
