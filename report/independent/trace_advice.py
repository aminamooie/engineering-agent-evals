"""Compare the registered recommendations, the immediate pressure screen and the local balance trend."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path

from diagnostics.advice import suggest
from diagnostics.convergence import diagnose
from triage.cases import assess, systems
from triage.session import suggestions

from .recount import LABELS, check

ROOT = Path(__file__).resolve().parents[2]
TABLE = Path(__file__).with_name("advice-trace.csv")


def reproduce(root: Path = ROOT) -> str:
    reg = json.loads((root / "prereg/triage-69.json").read_text())
    for rel in ("diagnostics/advice.py", "diagnostics/convergence.py", "triage/session.py", "triage/cases.py"):
        check(hashlib.sha256((root / rel).read_bytes()).hexdigest() == reg["files"][rel], rel)
    with (root / "results/2b-main-cases.csv").open(newline="") as f:
        observed = {(r["case"], r["arm"]): r for r in csv.DictReader(f)}
    check(len(observed) == 72, "Registered cases")
    rows = {}
    for c in systems("main"):
        code = LABELS[c.key]
        start = assess(c, "keep")
        measured = start["measurement"]
        preliminary = suggest("flow", c.x, measured)
        final = diagnose(c.x, measured)
        z = final.observations
        for name in ("none", "original", "revised"):
            rec = observed[c.key, name]
            check(rec["offered"] == " / ".join(suggestions(c, name, start)), code + " " + name)
            for external, internal in (
                ("gap", "disagreement"),
                ("field", "total"),
                ("local", "local"),
                ("persistent", "persistent"),
                ("changing", "change"),
            ):
                check(math.isclose(float(rec[external]), float(z[internal]), abs_tol=2e-12), code + " " + external)
        revised = observed[c.key, "revised"]
        original = observed[c.key, "original"]
        if preliminary.actions != final.actions:
            check(
                z["disagreement"] <= 0.005
                and z["change"] > z["persistent"]
                and z["total"] <= 0.0025
                and preliminary.actions == ("rebuild",),
                "Trend condition",
            )
            rule = "local change with refinement"
        elif z["disagreement"] > 0.005 and z["total"] <= 0.0025:
            rule = "pressure disagreement"
        elif final.actions:
            rule = "persistent local imbalance"
        else:
            rule = "no recommendation"
        rows[code] = [
            code,
            c.key,
            measured["primary"],
            measured["check"],
            round(z["disagreement"] * 100, 5),
            original["offered"],
            " / ".join(preliminary.actions),
            revised["offered"],
            rule,
            original["first"],
            revised["first"],
            observed[c.key, "none"]["first"],
        ]
    check(len(rows) == 24 and set(rows) == set(LABELS.values()), "Coverage")
    check(
        all(
            rows["A" + str(i)][8] == "local change with refinement" and rows["B" + str(i)][8] == "pressure disagreement"
            for i in range(1, 7)
        ),
        "Order",
    )
    check(rows["B5"][4] == 4.24813 and rows["A4"][4] == 0.30098 and rows["A5"][4] == 0.48533, "Selected gaps")
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(
        [
            "well",
            "case",
            "primary_bar",
            "check_bar",
            "pressure_gap_percent",
            "original_advice",
            "intermediate_list_inside_revised_rule",
            "revised_advice",
            "basis_for_revised_list",
            "original_action",
            "revised_action",
            "unadvised_action",
        ]
    )
    w.writerows(rows[k] for k in sorted(rows))

    return out.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    values = reproduce() if not parser.parse_args().check else None
    if values is None:
        check(TABLE.read_text(encoding="utf-8") == reproduce(), "Mismatch in the 24-well trace")
        print("Verified all 72 recommendation lists. The trend alone changes the six A lists.")
    else:
        print(values, end="")


if __name__ == "__main__":
    main()
