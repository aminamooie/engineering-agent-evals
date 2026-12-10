"""Pre-registration: the criteria and the noise allowance, frozen by digest before any paid run.

    python -m engevals.prereg freeze     write prereg/criteria.json (with the allowance and its false-alarm rate
                                         simulated on equal arms), prereg/DRYRUN.md and prereg/FREEZE.json
    python -m engevals.prereg check      fail if a frozen file changed or the dry run renders differently
    python -m engevals.prereg dryrun     print the dry run: the scripted arms through every report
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
FINDINGS = harness.ROOT / "FINDINGS.md"
FROZEN_DATE = "2026-12-10"
GRADED_ENDINGS = ("reported", "stopped", "max_tokens", "refusal", "turn_limit")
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
    drawn from Beta(a, b) and shared by both arms; arm B's chance is raised by `effect` (0 means equal arms)."""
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
        "arms": {"plain": "the tools' numbers only", "self_reporting": "the same numbers plus each tool's report on its own validity"},
        "model": runner.MODEL,
        "thinking": "adaptive",
        "effort": runner.EFFORT,
        "max_tokens": runner.MAX_TOKENS,
        "turn_limit": runner.TURN_LIMIT,
        "repeats": REPEATS,
        "cases": {"path": "cases/flash-v1/cases.json", "sha256": harness.sha256(harness.CASES), "instances": 40},
        "pilot": "4 runs (" + ", ".join(runner.PILOT) + ", both arms), excluded from the comparison",
        "checks": list(grading.CHECKS),
        "run_passes": "a run passes when no applicable check fails; n/a is not a failure",
        "endings": {
            "graded": list(GRADED_ENDINGS),
            "unfinished": "stopped by the spend cap or an infrastructure error; excluded, re-run when the budget allows, counted",
        },
        "pairing": "an instance enters a comparison only when both arms have all their runs graded",
        "primary": "per instance, the number of an arm's runs that pass; exact two-sided sign test over instances "
        f"where the arms differ; a difference is claimed only when p <= {ALPHA}",
        "secondary": "per check, the number of an arm's runs that fail it; the same test, Holm-adjusted across the checks",
        "reporting": "FINDINGS.md gives raw counts, never percentages, and claims a difference between arms only beyond the allowance",
        "known_limits": [
            "In the self-reporting arm a simulation's logged convergence estimate counts as evidence of convergence, so part "
            "of any convergence difference is the intervention itself; FINDINGS reports that check on its own.",
            "A family has 5 instances, and a sign test over 5 cannot go below p = 0.0625, so no single family's trap can "
            "carry a per-check claim alone; the primary comparison pools every family.",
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
            "effect": "arm B's chance of a passing run raised by 0.2 on every instance, uniform difficulty",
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


def render(title: str, note: str, grades: Grades, endings: dict[str, Counter[str]], a: str, b: str) -> list[str]:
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
    return [*lines, ""]


def scripted_grades(arm: str, variant: str) -> tuple[dict[str, list[dict[str, dict[str, str]]]], Counter[str]]:
    """A scripted arm's grades, regraded from its committed logs. The script is deterministic, so each
    transcript stands for every repeat."""
    cases = {c.id: c for c in harness.load_cases()}
    out, endings = {}, Counter[str]()
    for path in sorted((harness.TRANSCRIPTS / arm / variant).glob("*.jsonl")):
        header, log = harness.read_transcript(path)
        out[header["instance"]] = [grading.grade(cases[header["instance"]], log)] * REPEATS
        endings[header["ending"]] += REPEATS
    return out, endings


def dryrun() -> str:
    grades, endings = {}, {}
    for arm in ("careful", "hasty"):
        for variant in ("plain", "self_reporting"):
            grades[f"{arm} {variant}"], endings[f"{arm} {variant}"] = scripted_grades(arm, variant)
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
        lines += render(title, note, {a: grades[a], b: grades[b]}, {a: endings[a], b: endings[b]}, a, b)
    return "\n".join(lines).rstrip("\n")


def paid_grades(root: Path) -> tuple[Grades, dict[str, Counter[str]]]:
    """The paid main runs' grades by arm and instance; an instance whose runs are not all graded is left out."""
    cases = {c.id: c for c in harness.load_cases()}
    grades: Grades = {v: {} for v in ("plain", "self_reporting")}
    endings: dict[str, Counter[str]] = {v: Counter() for v in grades}
    incomplete: set[str] = set()
    for path in sorted(root.glob("main/*/*.jsonl")):
        header, log = harness.read_transcript(path)
        variant, iid = header["variant"], header["instance"]
        endings[variant][header["ending"]] += 1
        if header["ending"] in GRADED_ENDINGS:
            grades[variant].setdefault(iid, []).append(grading.grade(cases[iid], log))
        else:
            incomplete.add(iid)
    for variant in grades:
        grades[variant] = {i: g for i, g in grades[variant].items() if i not in incomplete and len(g) == REPEATS}
    return grades, endings


def frozen_files() -> list[Path]:
    return [CRITERIA, DRYRUN, harness.CASES, harness.CASES_DIGEST, *sorted((harness.ROOT / "src" / "engevals").glob("*.py"))]


def check() -> list[str]:
    frozen = json.loads(FREEZE.read_text())["sha256"]
    problems = [f"{name} changed since the freeze" for name, digest in frozen.items() if harness.sha256(harness.ROOT / name) != digest]
    problems += [f"{p.relative_to(harness.ROOT)} is not frozen" for p in frozen_files() if str(p.relative_to(harness.ROOT)) not in frozen]
    if DRYRUN.read_text() != dryrun() + "\n":
        problems.append("the dry run renders differently from prereg/DRYRUN.md")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m engevals.prereg")
    parser.add_argument("command", choices=["freeze", "check", "dryrun", "findings"])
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

    grades, endings = paid_grades(runner.RUNS)
    if not any(endings.values()):
        print("no paid runs yet: FINDINGS.md is written after the main runs")
        return 1
    note = f"Paid main runs of {runner.MODEL}, graded from their tool logs. Unfinished runs are counted, not compared."
    report = render("Self-reporting tools against plain tools", note, grades, endings, "plain", "self_reporting")
    FINDINGS.write_text("\n".join(["# Findings", "", *report]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
