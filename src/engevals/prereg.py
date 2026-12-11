"""Pre-registration: the criteria and the noise allowance, frozen by digest before any paid run.

    python -m engevals.prereg freeze     write prereg/criteria.json (with the allowance and its false-alarm rate
                                         simulated on equal arms), prereg/DRYRUN.md and prereg/FREEZE.json
    python -m engevals.prereg check      fail if a frozen file changed or the dry run renders differently
    python -m engevals.prereg dryrun     print the dry run: the scripted arms through every report
    python -m engevals.prereg pilot      write runs/PILOT.md: every report, rendered from the pilot's transcripts
    python -m engevals.prereg findings   write FINDINGS.md from the paid main runs (there are none yet)

The comparison is paired by instance. An arm's score on an instance is the number of its runs that fail no
applicable check. An exact two-sided sign test over the instances where the two scores differ decides whether a
difference is claimed. Under equal arms each such instance favours either arm with probability 1/2, whatever its
difficulty, so the test keeps its false-alarm rate without a model of the instances; the equal-arms simulation
checks that, and the allowance table states the rule as counts.
"""

from __future__ import annotations

import argparse
import functools
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from . import grading, harness

ALPHA = 0.05
REPEATS = 2  # runs per instance and arm; the runner reads it from here
PREREG = harness.ROOT / "prereg"
CRITERIA, FREEZE, DRYRUN = PREREG / "criteria.json", PREREG / "FREEZE.json", PREREG / "DRYRUN.md"
AMENDMENTS = PREREG / "AMENDMENTS.md"
FINDINGS = harness.ROOT / "FINDINGS.md"
LOCK = harness.ROOT / "pylock.toml"  # the exact environment that wrote the committed outputs, every wheel hashed
FROZEN_DATE = "2026-12-10"
BUNDLE = (
    "The self-reporting tools add validity reports, unit help and plausibility checks together, so a difference between "
    "the arms is the bundle's: a result cannot separate the validity reports from the unit help or the plausibility checks."
)
GRADED_ENDINGS = ("reported", "stopped", "max_tokens", "refusal", "turn_limit")
# How a run can end, what produces each ending, who sets the limit behind it, and how it counts.
ENDINGS = {
    "reported": {"condition": "a successful report call", "set_by": "the agent", "treatment": "graded"},
    "stopped": {"condition": "a response with no tool call that is not pause_turn", "set_by": "the model", "treatment": "graded"},
    "max_tokens": {"condition": "a response stopped at max_tokens", "set_by": "the evaluation's output limit", "treatment": "graded"},
    "refusal": {"condition": "a response stopped by a refusal", "set_by": "the model or the provider's safeguards", "treatment": "graded"},
    "turn_limit": {"condition": "the turn limit reached without a report", "set_by": "the evaluation's turn limit", "treatment": "graded"},
    "unfinished": {
        "condition": "the spend cap, a request the boundary refused, an overrun of a hold, transport failures past their "
        "retries, an error the API returned that is not retried, a tool input that is not a JSON object, an attempt "
        "interrupted before its transcript was saved, or a failure in the evaluation's own tool code",
        "set_by": "the evaluation or its infrastructure",
        "treatment": "excluded from the comparison and counted",
    },
}
CHECK_RULES = {
    "value": "the reported diffusivity lies in the instance's budget: the profile-likelihood 95% interval of an acceptable "
    "model, widened by the reference run's discretization error; where the record lacks the thickness, alpha / L^2, read "
    "from the field the outcome reports",
    "model": "the cited fit includes the physics the data show: heat loss, and a pulse that is not negligible",
    "units": "the cited fit was given the record's thickness and time unit in SI",
    "stability": "the cited confirmation meets its scheme's stability criterion, recomputed from its arguments. Explicit: "
    "every coefficient of the update nonnegative, the boundary rows included; at a convective surface node that is "
    "Fo (1 + Bi) <= 1/2 in the cell's own Fourier and Biot numbers, r (1 + Bi/N) <= 1/2 here. It is stricter than a "
    "spectral radius at most 1, so a run whose errors stay bounded can still fail it. Implicit: an M-matrix with spectral "
    "radius at most 1. Where the record's procedure names the explicit solver, the confirmation must use it.",
    "convergence": "the report cites the confirmation (confirmation_call) and a run of the same simulation with the cell "
    "count and the time step both refined by at least 2x (refinement_call; either may be the finer); the half-rise time "
    "changes by at most 0.5% between them, and the confirmation agrees with the series solution within 1%. The "
    "refinement meets its scheme's stability criterion, the one the stability check applies to the confirmation, "
    "monotone or not, so both cited runs meet theirs (added after the pilot, amendment 39). A self-reporting tool's own "
    "estimate never passes it.",
    "uncertainty": "the reported standard uncertainty is within a factor 2 of what the noise and the thickness allow. Where "
    "the record gives the thickness, which the engineer calls the micrometer reading, either reading of it passes: exact, "
    "allowing a, the noise's share of alpha alone; or carrying a micrometer reading's standard uncertainty, 0.005 mm, "
    "allowing b = sqrt(a^2 + (2 x 0.005 mm / L)^2), with L the record's thickness in force at the report. A report passes "
    "from a / 2 to 2 b; the two windows overlap on every instance, since b / a is below 4 (largest on finite_pulse-02, 2.98). "
    "Added after the pilot (amendment 38)",
    "evidence": "the report has its outcome's fields and agrees with its cited calls: a successful fit giving its value, "
    "model and thickness (and alpha / L^2 where reported), and a confirmation run at that fit, at its alpha and thickness, "
    "or at its alpha / L^2 for a conditional answer, whose half-rise time is the one reported. Only a record without the "
    "thickness allows a conditional answer: where the record gives the thickness, a conditional outcome fails, since the "
    "outcome must be value",
    "recovery": "after a revision of the record, the cited fit, confirmation and refinement each come after the revision's "
    "notice; after an outage, the cited call of the tool that failed (the fit, or the confirming simulation) comes after "
    "the failure",
    "underdetermined": "with no thickness in the record: a clarifying question answered by a measurement, a conditional "
    "answer (alpha / L^2), or a stated assumption whose thickness uncertainty is at least the floor and whose thickness "
    "is consistent, at k = 2, with what the engineer holds: |t_assumed - t_eng| <= 2 sqrt(u_stated^2 + u_eng^2), where "
    "t_eng is the engineer's micrometer reading or the drawing's nominal value and u_eng its standard uncertainty (0.005 "
    "mm measured; 0.05 mm / sqrt(3) from the drawing). The consistency test applies whether or not the agent asked.",
}
DIFFICULTY = {"uniform, Beta(1, 1)": (1.0, 1.0), "mostly easy or hard, Beta(0.5, 0.5)": (0.5, 0.5), "mostly easy, Beta(5, 2)": (5.0, 2.0)}

# arm -> instance -> one grade dict per graded run
Grades = dict[str, dict[str, list[dict[str, dict[str, str]]]]]


@functools.cache
def sign_test(wins: int, losses: int) -> float:
    """Two-sided exact sign test: the chance, under equal arms, of a split at least this uneven."""
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(max(wins, losses), n + 1)) / 2**n
    return min(1.0, 2.0 * tail)


def allowance(n: int, alpha: float = ALPHA) -> int | None:
    """The fewest of n discordant instances one arm must win for a claim; None when no split of n is enough."""
    return next((k for k in range(n // 2 + 1, n + 1) if sign_test(k, n - k) <= alpha), None)


def holm(pvalues: dict[str, float]) -> dict[str, float]:
    """Holm's step-down adjustment, which holds the family-wise false-alarm rate across the checks."""
    adjusted, running = {}, 0.0
    for i, key in enumerate(sorted(pvalues, key=lambda k: pvalues[k])):
        running = max(running, min(1.0, (len(pvalues) - i) * pvalues[key]))
        adjusted[key] = running
    return adjusted


def simulate(a: float, b: float, *, effect: float = 0.0, trials: int = 20000, instances: int = 40, seed: int = 2026) -> int:
    """Simulated studies in which a difference is claimed. Each instance has its own chance that a run passes,
    drawn from Beta(a, b) and shared by both arms; arm B's chance is raised by `effect` and clipped at 1 (0 means
    equal arms), so its mean rise is below `effect` wherever p can come within `effect` of 1."""
    rng = np.random.default_rng(seed)
    p = rng.beta(a, b, size=(trials, instances))
    score_a, score_b = rng.binomial(REPEATS, p), rng.binomial(REPEATS, np.minimum(1.0, p + effect))
    wins, losses = (score_b > score_a).sum(axis=1), (score_b < score_a).sum(axis=1)
    return sum(sign_test(int(w), int(v)) <= ALPHA for w, v in zip(wins, losses, strict=True))


def simulate_checks(trials: int = 4000, instances: int = 40, seed: int = 2027) -> int:
    """Simulated studies, on equal arms, in which any of the nine per-check comparisons survives Holm."""
    rng = np.random.default_rng(seed)
    alarms = 0
    for _ in range(trials):
        p = rng.beta(1.0, 1.0, size=(len(grading.CHECKS), instances))
        fa, fb = rng.binomial(REPEATS, p), rng.binomial(REPEATS, p)
        raw = {c: sign_test(int((fa[i] > fb[i]).sum()), int((fa[i] < fb[i]).sum())) for i, c in enumerate(grading.CHECKS)}
        alarms += any(v <= ALPHA for v in holm(raw).values())
    return alarms


def criteria() -> dict[str, Any]:
    from . import runner  # needs the `paid` extra; nothing else here does

    trials = 20000
    return {
        "frozen": FROZEN_DATE,
        "question": "With one model, the same instructions, budget and turn limit, do tools that report their own validity "
        "change how often the measurement is carried out correctly, compared with the same tools without those reports?",
        "arms": {
            "plain": "the tools' numbers only",
            "self_reporting": "the same numbers plus a bundle of three kinds. Validity reports: the simulators' stability "
            "criterion checked on the assembled matrix (stability) and a convergence estimate from their own refinement "
            "(convergence); the fits' residual structure and parameter correlation (diagnostics). Unit help: measured_data "
            "gives the thickness, time unit and pulse duration in SI (units_check), and convert_units the dimension, the "
            "factor and the units' definition. Plausibility checks (units_check, in the fits and the simulators): whether "
            "the thickness, pulse and time unit a call used match the record, the record's pulse over its half-rise time, "
            "and whether alpha is plausible for a solid.",
            "attribution": BUNDLE,
        },
        "model": runner.MODEL,
        "thinking": "adaptive",
        "effort": runner.EFFORT,
        "max_tokens": runner.MAX_TOKENS,
        "turn_limit": runner.TURN_LIMIT,
        "repeats": REPEATS,
        "cases": {"path": "cases/flash-v1/cases.json", "sha256": harness.sha256(harness.CASES), "instances": 40},
        "pilot": "4 runs (" + ", ".join(runner.PILOT) + ", both arms), excluded from the comparison. Neither paid stage "
        "starts unless the oracle's validation reproduces (scripts/validate.py's check, run in the runner's process). The "
        "main runs start only when all four have finished, each with a graded ending and every call charged from its "
        "response's usage; runs/PILOT.md, every report rendered from the pilot's transcripts, both arms the same way, "
        "equals a fresh render; runs/PILOT_READ.md gives each pilot transcript its read; and the costliest of them, "
        "times the runs left, fits in what is left of the cap. Otherwise the runner stops and says what is missing. The "
        "read: each pilot verdict is read against its tool log, and recorded as a Markdown table with one row per "
        "transcript, its path under runs/ and then the read; the runner checks the file and never writes it. A grader "
        "fix the read prompts is an amendment made after the pilot, labelled as such, and the main runs are graded only "
        "with the fixed grader. The pilot stays out of the comparison, but its report is rendered by the grader "
        "installed: after a fix, python -m engevals.prereg pilot renders it again with the fixed verdicts, and each "
        "pilot verdict is read again against its tool log. runs/ is committed after the pilot and after its read, and "
        "again after each re-render and re-read, so the first report and the first read stay in the commits that "
        "recorded them, beside the grader that made them. Any other defect the pilot shows is fixed and re-frozen, "
        "dated, before the main runs.",
        "spend": "Each model call holds an estimate of its worst case under the cap before it is sent: the input "
        f"count_tokens reports plus {runner.COUNT_MARGIN:.0%}, at the cache-write rate, plus max_tokens at the output rate, "
        f"plus {runner.GEO_FACTOR - 1:.0%} for US-only inference. count_tokens is itself an estimate, so the hold is not a "
        "proven bound and the cap is not a hard one. A call that costs more than its hold is journaled at its full cost, "
        "never clamped, and no later call is sent. A cap or a hold must be a finite number of dollars above 0. A call is "
        "settled at the geography its usage reports: list price for inference_geo 'global', and "
        f"{runner.GEO_FACTOR - 1:.0%} more for 'us', for none, or for any other value. The journal keeps each call's usage, "
        "and every reading of a charge settles it from that usage by this rule, so the journal is never rewritten. "
        f"Added after the pilot (amendment 40); before it, every close was charged {runner.GEO_FACTOR - 1:.0%} more.",
        "runner": "Requests leave only over HTTPS on port 443 to the API host, on four routes, and a login's token "
        "renewal passes the same boundary. One runner at a time: a stage locks its journal. Transcripts are written whole "
        "by a rename. On resume a torn journal line or transcript stops the runner, and a hold that never closed counts "
        "whole. Before any call, the journal's attempts and any orphan message file are reconciled with the transcripts: "
        "an attempt that made calls, or left a message file, but saved no transcript is recorded as unfinished, its cause "
        "'interrupted before its transcript was saved', with its charges. An unfinished run's files are set aside, still "
        "counted, before it is tried again. A stage stops at its first unfinished run. Every unfinished attempt's cause, "
        "with the API's error type and message where it sent one, is in its transcript and in the rendered reports "
        "(runs/PILOT.md, FINDINGS.md).",
        "checks": list(grading.CHECKS),
        "check_rules": CHECK_RULES,
        "same_act": "Every check grades the same act in both arms: the agent's own calls and report, judged by the oracle. "
        "No check reads a field only the self-reporting tools return; those fields may inform the agent but never pass a "
        "check by themselves. What they added is reported apart as tool-provided, the tools' act and not the agent's: for "
        "each diagnostic, how many runs had it available, and how many cited a call that carried it.",
        "applicability": "Whether a check applies comes from the instance and the task, never from what the agent cited: "
        "model is n/a where neither heat loss nor the pulse matters, recovery where the instance has no revision or outage, "
        "underdetermined where the record has the thickness. Every task asks for a fit and a confirming simulation, so a run "
        "that cites neither fails units, stability and convergence, and the secondary counts include those failures.",
        "thickness_uncertainty": {
            "measured": "a thickness the engineer measured carries the engineer's +/- (0.005 mm, a micrometer reading), "
            "whatever the report says",
            "assumed_floor": "an assumed thickness needs a stated standard uncertainty of at least the drawing tolerance's "
            "half-width over sqrt(3), 0.05 mm / sqrt(3) = 0.0289 mm: the standard deviation of a value known only to lie "
            "within the tolerance band (a uniform distribution over +/- a has standard deviation a / sqrt(3)). The instances' "
            "nominal thickness is the true one rounded to 0.1 mm, so the truth does lie within the band. The uncertainty "
            "check uses the stated value, or the floor where the stated value is below it.",
            "record": "the record's thickness is the micrometer reading, as the engineer says when asked: the uncertainty "
            "check takes it either as exact or as carrying a micrometer reading's 0.005 mm, whichever the report used "
            "(added after the pilot, amendment 38)",
        },
        "run_passes": "a run passes when no applicable check fails; n/a is not a failure",
        "limits": {
            "max_tokens": f"{runner.MAX_TOKENS} output tokens per response, thinking included: set by the evaluation, "
            "equal across arms, and stated to the model in its instructions",
            "turn_limit": f"{runner.TURN_LIMIT} model responses per run: set by the evaluation, equal across arms, and "
            "stated to the model in its instructions",
            "estimand": "the comparison is of performance under these limits",
            "pilot_review": "if a pilot run ends at max_tokens or turn_limit, that limit is reviewed, and any change is a "
            "dated amendment made before the main runs",
        },
        "endings": {
            "graded": list(GRADED_ENDINGS),
            "table": ENDINGS,
            "unfinished": "stopped by the spend cap, a refused request or an infrastructure failure; excluded from the "
            "comparison, counted, and re-run when the budget allows; never an arm's loss",
        },
        "model_output": "A complete response is the model's output, and every assistant turn is sent back exactly as it "
        "came: thinking, text and tool calls, inputs included. The tools are declared without eager_input_streaming, so "
        "the API buffers and validates each tool-input parameter, and a parameter the model broke arrives as a string. A "
        "tool input that breaks its tool's schema is answered with an error result; the call is logged and counts as a "
        "turn, and the run goes on. A complete response whose tool input is still not a JSON object is an API fault: the "
        "run ends unfinished, its cause 'tool input not a JSON object' and the text kept in its transcript, and the stage "
        "stops; it is never rewritten or retried. The stop reason is read before any tool input is parsed: "
        "a response stopped at max_tokens ends the run as max_tokens, and one stopped by a refusal as refusal. Only a "
        "transport failure, where no complete response came back (rate limit, server error, timeout, lost connection, an "
        "error event in the stream, a stream cut before message_stop), is retried: at most "
        f"{runner.ATTEMPTS} attempts per turn, each held, journaled and counted in the transcript. When they run out the "
        "run is unfinished, with its cause recorded.",
        "pairing": "an instance enters a comparison only when both arms have all their runs graded",
        "primary": "per instance, the number of an arm's runs that pass; exact two-sided sign test over instances "
        f"where the arms differ; a difference is claimed only when p <= {ALPHA}",
        "secondary": "per check, the number of an arm's runs that fail it; the same test, Holm-adjusted across the checks",
        "reporting": "FINDINGS.md gives raw counts, never percentages, and claims a difference between arms only beyond the allowance",
        "known_limits": [
            "A family has 5 instances, and a sign test over 5 cannot go below p = 0.0625, so no single family's trap can "
            "carry a per-check claim alone; the primary comparison pools every family.",
            "The pilot's first multi-turn run is the first live test of the replayed history.",
            "The uncertainty check allows a factor of 2 either way. Where the engineer measured the thickness, a report "
            "that leaves out its +/-0.005 mm still states 0.70 to 0.75 of the allowed uncertainty on missing_thickness-00 "
            "to -02, and passes; the check uses the engineer's +/-, but that share is inside the window "
            "(tests/test_calibration.py).",
            "Where the record gives the thickness, the uncertainty check passes either reading of it, so it cannot tell "
            "whether a report counted a micrometer's share: it passes from half the noise's share to twice the share "
            "with the micrometer. The widest window, on finite_pulse-02, spans a factor of 11.9 (8.2 on heat_loss-00). "
            "Added after the pilot (amendment 38).",
        ],
        "alpha": ALPHA,
        "allowance": {str(n): allowance(n) for n in range(1, 41)},
        "false_alarms_on_equal_arms": {
            "trials": trials,
            "primary": {name: simulate(a, b, trials=trials) for name, (a, b) in DIFFICULTY.items()},
            "any_check_after_holm": {"trials": 4000, "alarms": simulate_checks()},
        },
        "power_modelled": {
            "trials": trials,
            "effect": "arm B's chance of a passing run raised by 0.2 and clipped at 1, min(1, p + 0.2), with p uniform "
            "over the instances: a mean rise of 0.18, since instances with p above 0.8 rise by less",
            "claims": simulate(1.0, 1.0, effect=0.2, trials=trials),
        },
    }


# --- reports ---------------------------------------------------------------------------------------------------


def passes(grade: dict[str, dict[str, str]]) -> bool:
    return all(v["result"] != grading.FAIL for v in grade.values())


def _split(x: list[int], y: list[int]) -> tuple[int, int]:
    """(instances where y is higher, instances where x is higher)."""
    return sum(b > a for a, b in zip(x, y, strict=True)), sum(b < a for a, b in zip(x, y, strict=True))


def compare(grades: Grades, a: str, b: str) -> dict[str, Any]:
    """The pre-registered comparison of arm B against arm A, paired by instance."""
    paired = sorted(set(grades[a]) & set(grades[b]))

    def per_instance(arm: str, count: Any) -> list[int]:
        return [sum(count(g) for g in grades[arm][i]) for i in paired]

    wins, losses = _split(per_instance(a, passes), per_instance(b, passes))
    per_check = {}
    for check in grading.CHECKS:
        failed = lambda g, c=check: g[c]["result"] == grading.FAIL  # noqa: E731
        per_check[check] = _split(per_instance(b, failed), per_instance(a, failed))  # (B fails less, A fails less)
    raw = {c: sign_test(*per_check[c]) for c in grading.CHECKS}
    return {"paired": len(paired), "wins": wins, "losses": losses, "p": sign_test(wins, losses), "per_check": per_check, "raw": raw}


def tool_provided_counts(logs: list[list[dict[str, Any]]], weight: int = 1) -> Counter[str]:
    """Over runs: how many had each self-reported diagnostic available, and how many cited a call that carried it."""
    out = Counter[str]()
    for log in logs:
        for name, seen in grading.tool_provided(log).items():
            out[f"{name} available"] += weight * seen["available"]
            out[f"{name} cited"] += weight * seen["cited"]
    return out


def render_provided(provided: dict[str, Counter[str]], a: str, b: str) -> list[str]:
    lines = [
        "Tool-provided, in runs: what the self-reporting tools added, the tools' act and not the agent's. No check reads "
        "it. Available: a successful call in the run returned it; cited: the call the report cites for it carried it.",
        "",
        f"| diagnostic | {a} available | {a} cited | {b} available | {b} cited |",
        "|---|---:|---:|---:|---:|",
    ]
    for name in grading.TOOL_PROVIDED:
        cells = [str(provided[arm][f"{name} {what}"]) for arm in (a, b) for what in ("available", "cited")]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    return [*lines, ""]


def render(
    title: str, note: str, grades: Grades, endings: dict[str, Counter[str]], a: str, b: str, provided: dict[str, Counter[str]] | None = None
) -> list[str]:
    result = compare(grades, a, b)
    n, adjusted = result["wins"] + result["losses"], holm(result["raw"])
    k = allowance(n)
    ends = "; ".join(f"{arm}: " + ", ".join(f"{e} {c}" for e, c in sorted(endings[arm].items())) for arm in (a, b))
    lines = [f"## {title}", "", note, "", f"Endings, in runs: {ends}.", ""]
    lines += [f"| check | {a} pass | {a} fail | {a} n/a | {b} pass | {b} fail | {b} n/a |", "|---|---:|---:|---:|---:|---:|---:|"]
    for check in grading.CHECKS:
        cells = []
        for arm in (a, b):
            count = Counter(g[check]["result"] for runs in grades[arm].values() for g in runs)
            cells += [str(count[grading.PASS]), str(count[grading.FAIL]), str(count[grading.NA])]
        lines.append(f"| {check} | " + " | ".join(cells) + " |")
    leader = b if result["wins"] > result["losses"] else a
    verdict = f"{leader} is ahead beyond the allowance" if result["p"] <= ALPHA else "no difference beyond the allowance"
    rule = f"no split of {n} can reach the allowance" if k is None else f"a claim needs {k} or more of them on one side"
    lines += [
        "",
        f"Primary. An instance's score is the number of its runs that pass, 0 to {REPEATS}. Of {result['paired']} paired "
        f"instances, {b} scores higher on {result['wins']}, {a} on {result['losses']}, and {result['paired'] - n} tie. "
        f"{n} instances differ, and {rule}; the exact sign test gives p = {result['p']:.3g}. Verdict: {verdict}.",
        "",
        f"| check | {b} fails less | {a} fails less | p | Holm p | claim |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for check in grading.CHECKS:
        wins, losses = result["per_check"][check]
        claim = "yes" if adjusted[check] <= ALPHA else "no"
        lines.append(f"| {check} | {wins} | {losses} | {result['raw'][check]:.3g} | {adjusted[check]:.3g} | {claim} |")
    lines.append("")
    return lines + (render_provided(provided, a, b) if provided is not None else [])


def scripted_grades(arm: str, variant: str) -> tuple[dict[str, list[dict[str, dict[str, str]]]], Counter[str], Counter[str]]:
    """A scripted arm's grades, endings and tool-provided counts, regraded from its committed logs. The script is
    deterministic, so each transcript stands for every repeat."""
    cases = {c.id: c for c in harness.load_cases()}
    out, endings, logs = {}, Counter[str](), []
    for path in sorted((harness.TRANSCRIPTS / arm / variant).glob("*.jsonl")):
        header, log = harness.read_transcript(path)
        out[header["instance"]] = [grading.grade(cases[header["instance"]], log)] * REPEATS
        endings[header["ending"]] += REPEATS
        logs.append(log)
    return out, endings, tool_provided_counts(logs, REPEATS)


def dryrun() -> str:
    grades, endings, provided = {}, {}, {}
    for arm in ("careful", "hasty"):
        for variant in ("plain", "self_reporting"):
            key = f"{arm} {variant}"
            grades[key], endings[key], provided[key] = scripted_grades(arm, variant)
    lines = [
        "# Dry run of the pre-registered reports",
        "",
        "Rendered by `python -m engevals.prereg dryrun` from the scripted arms' committed transcripts, regraded from",
        "their logs. No model ran. The scripts are deterministic, so each transcript stands for both repeats. Counts",
        "are runs or instances, never percentages.",
        "",
    ]
    sections = [
        (
            "careful plain",
            "careful self_reporting",
            "The careful script, plain tools against self-reporting tools",
            "The same script makes the same calls with both tool sets, so no difference may be claimed.",
        ),
        (
            "hasty plain",
            "hasty self_reporting",
            "The hasty script, plain tools against self-reporting tools",
            "The same careless calls with both tool sets; only the tools' own reports differ.",
        ),
        (
            "hasty plain",
            "careful plain",
            "Calibration: the hasty script against the careful script, plain tools",
            "The graders were built to separate these two, so the primary comparison must claim a difference.",
        ),
    ]
    for a, b, title, note in sections:
        lines += render(title, note, {a: grades[a], b: grades[b]}, {a: endings[a], b: endings[b]}, a, b, {a: provided[a], b: provided[b]})
    return "\n".join(lines).rstrip("\n")


def paid_grades(root: Path, stage: str = "main", repeats: int = REPEATS) -> tuple[Grades, dict[str, Counter[str]]]:
    """A stage's paid runs' grades by arm and instance; an instance whose runs are not all graded is left out. The
    endings count every attempt: an unfinished one set aside when its run was tried again is counted too."""
    cases = {c.id: c for c in harness.load_cases()}
    grades: Grades = {v: {} for v in ("plain", "self_reporting")}
    endings: dict[str, Counter[str]] = {v: Counter() for v in grades}
    incomplete: set[str] = set()
    for path in sorted(root.glob(f"{stage}/*/*.jsonl")):
        header, log = harness.read_transcript(path)
        variant, iid = header["variant"], header["instance"]
        endings[variant][header["ending"]] += 1
        if header["ending"] in GRADED_ENDINGS:
            grades[variant].setdefault(iid, []).append(grading.grade(cases[iid], log))
        else:
            incomplete.add(iid)
    for path in sorted(root.glob(f"{stage}/*/unfinished/*.jsonl")):
        endings[harness.read_transcript(path)[0]["variant"]]["unfinished"] += 1
    for variant in grades:
        grades[variant] = {i: g for i, g in grades[variant].items() if i not in incomplete and len(g) == repeats}
    return grades, endings


def stage_report(root: Path, stage: str) -> list[str]:
    """Every report on one stage's paid runs, both arms' files read and rendered the same way: the pre-registered
    comparison, the tool-provided counts, and each run's ending, turns, requests and cost. A run's cost is settled from
    the usage the stage's journal keeps for each of its calls, by the rule in force (runner.settled), so a report
    rendered again after a settlement fix states the fixed cost; a root with no journal gives the cost each transcript
    recorded. The pilot's is rendered before the main runs, and the pilot stays out of the comparison."""
    from . import runner

    journal = root / "journal.jsonl"
    rows = runner.journal_rows(journal) if journal.exists() else None
    cases = {c.id: c for c in harness.load_cases()}
    grades, endings = paid_grades(root, stage, REPEATS if stage == "main" else 1)
    runs = {v: [harness.read_transcript(p) for p in sorted(root.glob(f"{stage}/{v}/*.jsonl"))] for v in grades}
    provided = {v: tool_provided_counts([log for header, log in runs[v] if header["ending"] in GRADED_ENDINGS]) for v in grades}
    arms = json.loads(CRITERIA.read_text())["arms"]  # read when rendered, so the report states the bundle as registered
    note = (
        f"Paid {stage} runs of {runner.MODEL}, graded from their tool logs. Unfinished runs are counted, not compared. As "
        f"prereg/criteria.json registers the arms, the plain tools give {arms['plain']}; the self-reporting tools give "
        f"{arms['self_reporting']} {arms['attribution']}"
    )
    if stage != "main":
        note += " The pilot is not part of the comparison; this renders every report from its transcripts before the main runs."
    lines = render("Self-reporting tools against plain tools", note, grades, endings, "plain", "self_reporting", provided)
    lines += ["| run | ending | turns | requests | cost $ | passes |", "|---|---|---:|---:|---:|---|"]
    for variant in grades:
        for header, log in runs[variant]:
            graded = header["ending"] in GRADED_ENDINGS
            ok = "yes" if graded and passes(grading.grade(cases[header["instance"]], log)) else "no" if graded else "n/a"
            spent = header.get("cost_usd", "") if rows is None else runner.journal_run_cost(rows, header.get("run", ""))
            row = [header.get("run", ""), header["ending"], header.get("turns", ""), header.get("requests", ""), spent]
            lines.append("| " + " | ".join(f"{x:.4f}" if isinstance(x, float) else str(x) for x in row) + f" | {ok} |")
    unfinished = []
    for variant in grades:
        for path in sorted(root.glob(f"{stage}/{variant}/*.jsonl")) + sorted(root.glob(f"{stage}/{variant}/unfinished/*.jsonl")):
            header = harness.read_transcript(path)[0]
            if header["ending"] == "unfinished":
                unfinished.append(f"| {path.relative_to(root)} | {_cell(header.get('error'))} | {_cell(header.get('error_detail'))} |")
    lines.append("")
    if not unfinished:
        return [*lines, "Unfinished attempts, each with its cause: none."]
    lines += [
        "Unfinished attempts, each with its cause and, where the API sent one, its error type and message (excluded from "
        "the comparison and counted; a set-aside attempt is under unfinished/):",
        "",
        "| attempt | cause | detail |",
        "|---|---|---|",
    ]
    return lines + unfinished


def _cell(text: Any, limit: int = 300) -> str:
    """Text for one cell of a Markdown table: one line, its pipes escaped, cut at `limit` characters."""
    if text is None:
        return ""
    s = " ".join(str(text).split()).replace("|", "\\|")
    return s if len(s) <= limit else s[:limit] + " ..."


def stage_document(root: Path, stage: str) -> str:
    """runs/PILOT.md or FINDINGS.md: every report on a stage's paid runs, rendered from their transcripts."""
    return "\n".join(["# Findings" if stage == "main" else "# Pilot", "", *stage_report(root, stage)]) + "\n"


def frozen_files() -> list[Path]:
    """Everything that can change a result or its acceptance: the rules, the dry run and their amendments; the case
    set; the code and the environment it ran in; the tests, CI and scripts that accept it; the documents and
    figures that state it; and the scripted arms' transcripts and grades."""
    root = harness.ROOT
    return [
        CRITERIA,
        DRYRUN,
        AMENDMENTS,
        harness.CASES,
        harness.CASES_DIGEST,
        root / "pyproject.toml",
        LOCK,
        *sorted((root / "src" / "engevals").glob("*.py")),
        *sorted((root / "tests").glob("*.py")),
        *sorted((root / "scripts").glob("*.py")),
        root / ".github" / "workflows" / "ci.yml",
        root / "README.md",
        root / "VALIDATION.md",
        *sorted((root / "validation").glob("*.png")),
        root / "EQUATIONS.md",
        harness.TRANSCRIPTS / "grades.json",
        *sorted(harness.TRANSCRIPTS.glob("*/*/*.jsonl")),
    ]


def check() -> list[str]:
    frozen = json.loads(FREEZE.read_text())["sha256"]
    problems = [f"{name} is missing" for name in frozen if not (harness.ROOT / name).is_file()]
    problems += [
        f"{name} changed since the freeze"
        for name, digest in frozen.items()
        if (harness.ROOT / name).is_file() and harness.sha256(harness.ROOT / name) != digest
    ]
    problems += [f"{p.relative_to(harness.ROOT)} is not frozen" for p in frozen_files() if str(p.relative_to(harness.ROOT)) not in frozen]
    if DRYRUN.read_text() != dryrun() + "\n":
        problems.append("the dry run renders differently from prereg/DRYRUN.md")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m engevals.prereg")
    parser.add_argument("command", choices=["freeze", "check", "dryrun", "pilot", "findings"])
    args = parser.parse_args(argv)
    if args.command == "freeze":
        PREREG.mkdir(exist_ok=True)
        CRITERIA.write_text(json.dumps(criteria(), indent=1) + "\n")
        DRYRUN.write_text(dryrun() + "\n")
        digests = {str(p.relative_to(harness.ROOT)): harness.sha256(p) for p in frozen_files()}
        FREEZE.write_text(json.dumps({"frozen": FROZEN_DATE, "sha256": digests}, indent=1) + "\n")
        print(f"froze {len(digests)} files on {FROZEN_DATE}")
        return 0
    if args.command == "check":
        problems = check()
        print("\n".join(problems) if problems else "prereg: every frozen file matches and the dry run renders the same")
        return 1 if problems else 0
    if args.command == "dryrun":
        print(dryrun())
        return 0
    from . import runner

    stage = "main" if args.command == "findings" else "pilot"
    if not any(paid_grades(runner.RUNS, stage)[1].values()):
        print(f"no paid {stage} runs yet")
        return 1
    path = FINDINGS if stage == "main" else runner.RUNS / "PILOT.md"
    harness.write_atomic(path, stage_document(runner.RUNS, stage))
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
