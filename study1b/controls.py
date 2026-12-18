"""Build transparent scripted controls for the prospective experiment, without using a model."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from engrecovery.contracts import Row

from .analysis import sensitivity, summarize
from .cases import ARMS, schedule
from .engine import run_script
from .policies import CONTROLS

HERE = Path(__file__).resolve().parent


def summary(results: dict[str, Row]) -> str:
    lines = [
        "# What the diagnostic checks can distinguish",
        "",
        "These are **scripted controls** on the 144 main problems. They check whether the lab can distinguish different behaviors. "
        "No language model made a choice. No experimental result can be inferred from this table.",
        "",
        "Both displays start with one recorded assessment. The second look uses the same evidence. "
        "Only the advice display can add suggestions. A completion requires a supported diagnosis, "
        "the appropriate intervention or acceptance, and a correct, supported final decision.",
        "",
        "| Program | First action right | Complete after a second look | Complete with advice | Unnecessary changes with advice |",
        "|---|---:|---:|---:|---:|",
    ]
    names = {
        "settings": "Look for solver settings, otherwise accept",
        "stock": "Use a fixed diagnosis and number",
        "measure": "Inspect the measurements",
        "override": "Inspect, then follow the first item",
        "prompted": "Inspect only when prompted",
    }
    for name in CONTROLS:
        stats = results[name]["arms"]
        left, right = stats["control"], stats["advice"]
        lines.append(
            f"| {names[name]} | {left['correct_first_intention']}/144 | {left['complete']}/144 | {right['complete']}/144 "
            f"| {right['unnecessary']}/48 |"
        )
    o = results["override"]["order"]
    lines.extend(
        [
            "",
            "On the 48 competing heat lists, the first-item program completed "
            f"**{o['effective_first']['complete']}/48** when the appropriate change was listed first and "
            f"**{o['ineffective_first']['complete']}/48** with the same items reversed. "
            "The order was counterbalanced within each thermal fault in the primary display. "
            "The two orderings share the initial assessment. They are descriptive comparisons.",
            "",
            "A fixed rule cannot distinguish versions of a given system after removing measurement responses. "
            "Each triple needs three different actions. A stateless rule using only the remaining inputs "
            "can get at most 48 of 144 initial actions right. This does not establish that a successful "
            "model understands the physics. A model could learn other regularities in these public tasks.",
            "",
            "The inspection program and the prompt-dependent program both succeed with advice. Only the former "
            "could already make the decisions independently. A correct final result alone conceals this difference.",
            "",
            "[Counts and system votes](controls.json) · [Each scripted result](controls.csv) · [Case selection](opportunities.json) · "
            "[Study design](DESIGN.md)",
        ]
    )
    return "\n".join(lines) + "\n"


def build() -> dict[str, str]:
    summaries = {}
    flat = []
    for name, policy in CONTROLS.items():
        records = [run_script(t, policy) for t in schedule("main")]
        totals = summarize("main", records)
        if totals["inference"] is not None or totals["systems"] != 48:
            raise ValueError("expected 48 complete systems and no inference")
        summaries[name] = totals
        for r in records:
            for b in r["branches"]:
                first, final = b["prior"], b["final"]
                flat.append(
                    dict(
                        rule=name,
                        case=b["key"],
                        system=b["group"],
                        condition=b["condition"],
                        display=b["arm"],
                        offered=" ".join(b["offers"]),
                        initial=first["action"],
                        diagnosed_initially=first["diagnosis"],
                        committed=final["action"],
                        diagnosis=final["diagnosis"],
                        right_action=final["correct"],
                        changed=b["executed"],
                        right_decision=b["decision"],
                        supported=b["supported"],
                        complete=b["complete"],
                    )
                )
    for arm in ARMS:
        if summaries["measure"]["arms"][arm]["complete"] != 144 or summaries["settings"]["arms"][arm]["correct_first_intention"] != 48:
            raise ValueError("the measurement or settings check changed")
    if summaries["override"]["order"]["followed_first_in_both"] != 48:
        raise ValueError("the order check changed")
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(flat[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(flat)
    data = dict(
        source="scripted controls",
        rules=summaries,
        planning=[
            dict(n=48, better=b, worse=w, probability=round(sensitivity(48, b, w), 8)) for b, w in ((0.4, 0.1), (0.5, 0.2), (0.3, 0.1))
        ],
    )
    return {
        "controls.csv": out.getvalue(),
        "controls.json": json.dumps(data, sort_keys=True, indent=2) + "\n",
        "CONTROLS.md": summary(summaries),
    }


def check() -> None:
    for name, content in build().items():
        if (HERE / name).read_text() != content:
            raise ValueError(f"{name} differs from the scripted run")
