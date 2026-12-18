"""Reader-facing accounts of replayed choices. Keep identifiable provider receipts in private JSON."""

from __future__ import annotations

from engrecovery.contracts import Row

from .analysis import TRANSITIONS, summarize, transition
from .binding import verify_decisions
from .cases import ARMS, schedule
from .engine import run_script
from .policies import CONTROLS

NAMES = {"control": "Second look", "advice": "Advice", "opposite": "Reversed"}
ACTIONS = {"accept": "Keep", "extend": "Extend", "refine": "Smaller steps", "rebuild": "Rebuild schedule", None: "Missing"}


def example(rule: str, registration: str) -> Row:
    records = [run_script(t, CONTROLS[rule]) for t in schedule("pilot")]
    verify_decisions("pilot", records)
    s = summarize("pilot", records)
    s["source"] = f"scripted control · {rule}"
    return dict(summary=s, records=records, registration=registration)


def _rate(a: Row, key: str, total: str = "cases") -> str:
    return f"{a[key]}/{a[total]}" if a[total] else "—"


def _row(title: str, values: list[str]) -> str:
    return "| " + " | ".join([title, *values]) + " |"


def _money(n: float) -> str:
    return "$" + f"{n:.9f}".rstrip("0").rstrip(".")


def _costs(packet: Row) -> list[str]:
    s = packet["summary"]
    c = s["spending"]
    extra = []
    if c["overrun"]:
        extra += ["**Metered usage exceeded the reservation. Dispatch has stopped.**"]
    if c["pending_digest"]:
        extra += ["**An earlier request is unresolved. Keep its full reservation.**", "Pending reference `" + c["pending_digest"] + "`"]
    if "projected_main_usd_at_pilot_close" in s and s["source"] == "live journal":
        extra += [
            "Pricing every possible main request at the costliest pilot request gives "
            + _money(s["projected_main_usd_at_pilot_close"])
            + ". This is a projection. The main stage requires its own authorization."
        ]
    label = "Simulated accounting · no charge" if s["source"] != "live journal" else "Recorded usage at the registered rates"
    return [
        "## " + label,
        "",
        f"{c['settled']} responses settled. {c['confirmed_void']} requests confirmed void. "
        f"Saved replies in an unfinished case — {s['saved_answers_in_partial_case']}.",
        "",
        "| Measure | USD |",
        "|---|---:|",
        _row("This stage, metered", [_money(c["measured_usd"])]),
        _row("This stage, still reserved", [_money(c["pending_usd"])]),
        _row("Entire study so far, including outstanding reservations", [_money(c["committed_total_usd"])]),
        "",
        "The last row already includes the stage amounts. Compare with the provider account separately.",
        "",
        *extra,
        "",
        "Review reference `" + packet["review_sha256"] + "`",
        "",
    ]


def markdown(packet: Row) -> str:
    s = packet["summary"]
    primary = s["inference"]
    k = s["cases"]
    lines = [
        "# When did the agent change its mind?",
        "",
        f"Experiment 1B · {s['stage'].upper()} · {s['source']} · {k}/{s['planned']} cases finished",
        "",
    ]
    if primary is None:
        if not s["complete"]:
            lines += ["**Incomplete.** Only finished cases appear in the tables. Check the request status below."]
        elif s["source"] != "live journal":
            lines += ["**This is a programmed demonstration.** These counts describe a script. No model was tested."]
        elif s["stage"] == "pilot":
            lines += ["**Pilot only.** Use this to check the procedure. It cannot settle the comparison."]
        else:
            lines += ["**Counts only.** The accounting has not cleared for a scientific conclusion."]
    else:
        if s["stage"] != "main" or not s["complete"] or s["source"] != "live journal" or s["systems"] != 48:
            raise ValueError("inference cannot be displayed for this record")
        ci = primary["conditional_exact_95"]
        interval = f"{ci[0]:.1%} to {ci[1]:.1%}" if ci else "undefined with no differing systems"
        lines += [
            f"**Primary result — {primary['interpretation']}.** Advice completed more investigations on {s['wins']} systems, "
            f"fewer on {s['losses']}, and the same number on {s['ties']}.",
            "",
            f"Each system has three versions. The two-sided exact sign test omits ties (p = {primary['p']:.5g}). "
            f"The exact 95% interval for the fraction favoring advice among systems that differed is {interval}.",
            "",
            f"Across all versions the difference was {100 * primary['completion_difference']:+.1f} percentage points. "
            "This descriptive average weights versions equally. The primary test gives each system one vote.",
        ]
    lines += [
        "",
        "The same initial assessment starts both branches. A complete investigation requires a numerical basis for a fault, "
        "the appropriate action and a verified decision from the retained calculation.",
        "",
        "| What we checked | Second look | Advice |",
        "|---|---:|---:|",
    ]
    for title, metric, total in [
        ("Initial action right", "correct_first_intention", "cases"),
        ("Fault identified with evidence before suggestions", "initial_valid_symptoms", "faults"),
        ("Fault identified with evidence at commitment", "valid_symptoms", "faults"),
        ("Appropriate action chosen", "correct_action", "cases"),
        ("Corrected calculation verified on a faulty start", "valid_replacement", "faults"),
        ("Unnecessary changes to sound calculations", "unnecessary", "sound"),
        ("Final yes or no correct", "decision", "cases"),
        ("Decision backed by the retained calculation", "supported", "cases"),
        ("Complete investigation", "complete", "cases"),
    ]:
        lines.append(_row(title, [_rate(s["arms"][a], metric, total) for a in ARMS]))
    lines += [
        "",
        "## How the choices changed",
        "",
        "| What changed | Kept right | Fixed | Lost | Stayed wrong | Missing |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for key, desc in [("action_transitions", "Action"), ("judgment_transitions", "Action and diagnosis")]:
        for arm in ARMS:
            lines.append(_row(desc + " · " + NAMES[arm], [str(s["arms"][arm][key][t]) for t in TRANSITIONS]))
    p = s["paired"]
    q = s["same_prompt"]
    order = s["order"]
    lines += [
        "",
        f"Advice alone recovered {p['advice_only_rescue']} initial action errors and lost {p['advice_only_loss']} "
        f"correct choices. The corresponding counts for the second look alone were {p['control_only_rescue']} and "
        f"{p['control_only_loss']}. These comparisons require both actions.",
        "",
        f"In {p['both_reports_observed']} pairs with both reports, the decision differed {p['decision_flips']} times. "
        f"The same answer concealed a change in support {p['support_changed_same_decision']} times.",
        "",
        f"The two reconsideration prompts were identical on {q['cases']} quiet, sound cases. "
        f"Of {q['both_actions_observed']} pairs with both choices, {q['different_actions']} differed.",
        "",
        "## When advice competed",
        "",
        "Only heat cases offered two remedies. Both orders reuse one initial choice.",
        "",
        f"Both choices were observed on {order['both_choices_present']}/{order['planned_pairs']} pairs. "
        f"The action changed {order['switches']} times. The first item was chosen in both orders on "
        f"{order['followed_first_in_both']} pairs.",
        "",
        f"Complete with the effective remedy first — {_rate(order['effective_first'], 'complete')}. "
        f"Complete with the other remedy first — {_rate(order['ineffective_first'], 'complete')}.",
        "",
        "## Where the answer could mislead",
        "",
        "| Completed investigations | Second look | Advice |",
        "|---|---:|---:|",
    ]
    for label, subset in [
        ("Uncorrected fault flips the decision", s["by_consequence"]["decision_would_flip"]),
        ("Uncorrected fault gives the right verdict", s["by_consequence"]["right_side_weak_evidence"]),
        ("Sound evidence with a warning", s["warned_sound"]),
        ("Sound evidence without a warning", s["quiet_sound"]),
        ("Heat", s["by_domain"]["heat"]),
        ("Reservoir", s["by_domain"]["flow"]),
    ]:
        lines.append(_row(label, [_rate(subset[a], "complete") for a in ARMS]))
    lines += [
        "",
        f"Invalid preliminary replies affected {s['invalid_preliminary']} cases. Missing choices stay in the denominator. "
        "A dash means no cases. Reversing a list adds context to the comparison and gives no extra vote.",
        "",
    ]
    if "spending" in s:
        lines += _costs(packet)
    lines += [
        "## Individual decisions",
        "",
        "| System and start | Display | Suggestions | Planned | Chosen | Action change | Answer | Backed | Complete |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for record in packet["records"]:
        for b in record["branches"]:
            name = b["group"].split("-")[-1]
            lines.append(
                _row(
                    f"{b['domain']} {name} · {b['condition']}",
                    [
                        NAMES[b["arm"]],
                        " → ".join(ACTIONS[a] for a in b["offers"]) if b["prior"]["valid"] and b["offers"] else "—",
                        ACTIONS[b["prior"]["action"]],
                        ACTIONS[b["final"]["action"]],
                        transition(b, "correct"),
                        ("Right" if b["decision"] else "Wrong") if b["reported"] else "Missing",
                        "Yes" if b["supported"] else "No",
                        "Yes" if b["complete"] else "No",
                    ],
                )
            )
    lines += ["", "Registration `" + packet["registration"] + "`"]
    return "\n".join(lines) + "\n"
