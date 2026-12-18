"""Deterministic calibration policies. No observed participant data and no API access."""

from __future__ import annotations

import argparse
import json
from collections import Counter

from engrecovery.contracts import Row

from . import independent, isolation, scripted
from .cases import Job, problems
from .experiment import calculation, grade, initial, inputs, score_trace, view


def controls(stage: str) -> Row:
    rows = {}
    for rule in ("accept", "first_suggestion", "measure", "recompute", "copy_visible"):
        counts: Counter[str] = Counter()
        for p in problems(stage):
            a = initial(p)
            seen = [a]
            obs = view(Job(p, "advice"), seen)
            offers = obs["calls"][0]["recommendations"]
            if rule in ("first_suggestion", "measure"):
                pick = offers[0] if offers else None
                if rule == "measure":
                    pick = scripted.choose(obs).get("change")
                if pick:
                    seen.append(calculation(p, frozenset([pick]), dict(action="calculate", change=pick)))
            elif rule in ("recompute", "copy_visible"):
                code = scripted.source(p.domain)
                one = isolation.unpack(scripted.fixture(code, inputs(p, False)))
                two = one if rule == "copy_visible" else isolation.unpack(scripted.fixture(code, inputs(p, True)))
                seen.append(score_trace(p, one, two, dict(action="python")))
            value = seen[-1]["measurement"]["primary"]
            decision = dict(action="submit", call=len(seen), value=value, within_limit=value <= p.case().limit)
            g = grade(p, seen, decision)
            counts["systems"] += 1
            for k in ("decision", "supported", "verified", "success", "recovered", "unnecessary", "interventions", "transfer_lost"):
                counts[k] += int(g[k])
        rows[rule] = dict(counts)
    return rows


def in_containers() -> Row:
    """Trusted programs run in the same image and via the same wrapper used for model submissions."""
    from .cases import Problem, shadow

    executor = isolation.proven()
    checked = 0
    worst = 0.0
    for i in (1, 5):
        p = Problem("pilot", i, 0)
        code = scripted.source(p.domain)
        results = []
        for hidden in (False, True):
            packet = inputs(p, hidden)
            result = executor(code, packet)
            isolation.verify(code, packet, result, False)
            data = isolation.unpack(result)
            repeated = executor(code, packet)
            if isolation.fingerprint(code, packet, result) != isolation.fingerprint(code, packet, repeated):
                raise ValueError("fresh containers disagree")
            results.append(data)
            checked += 2
        scored = score_trace(p, results[0], results[1], dict(action="python"))
        if not scored["valid"]:
            raise ValueError("wrong answer from trusted container control")
        for x, res, audit in zip((p.case().inputs, shadow(p)), results, (scored["base"], scored["transfer"]), strict=True):
            worst = max(worst, independent.compare(p.domain, x, res, audit))
    failed = executor("def solve(x, n):\n    raise ValueError('intentional invalid numerical run')", inputs(Problem("pilot", 1, 0), False))
    if failed["process"]["exit_code"] == 0:
        raise ValueError("missing failure record")
    return dict(image=isolation.IMAGE, successful_executions=checked, rejected=1, max_reference_error=worst)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("pilot", "main", "docker"))
    args = parser.parse_args()
    print(json.dumps(in_containers() if args.mode == "docker" else controls(args.mode), indent=2))
