"""Generate the local explorer's data. Preserve extrema and a literal window around the largest error."""

from __future__ import annotations

import json
from itertools import pairwise
from typing import Any

import numpy as np

from checked_flash.guard import Reading
from checked_flash.tool import evaluate
from engevals import series

from .compare import EXAMPLE, Case, error, records
from .score_tool import boundary_cases


def envelope(r: Reading) -> list[list[float]]:
    """A time bin has at least one sample. The time coordinate is its center in seconds."""
    count = min(len(r.run.rear) // 2, 270)
    cuts = np.searchsorted(r.run.fo, np.linspace(0, r.run.fo[-1], count + 1))
    cuts[-1] = len(r.run.rear)
    bounds = []
    for a, b in pairwise(cuts):
        window = r.run.rear[a:b]
        bounds.append([round(float(x), 7) for x in ((r.run.fo[a] + r.run.fo[b - 1]) / 2 / r.scale, window.min(), window.max())])
    return bounds


def exhibit(c: Case) -> dict[str, Any]:
    d = evaluate(c.args)
    original = d.first
    y = original.run.rear
    times = original.run.fo
    ref = np.concatenate([series.rear_face(times[i : i + 2048], pulse_fo=original.pulse_fo) for i in range(0, len(times), 2048)])
    worst = int(np.argmax(np.abs(ref - y)))
    first = max(0, min(worst - 9, len(y) - 19))
    actual = []
    for i in range(first, first + 19):
        # Compare both calculation histories at the same physical time. The retries in the
        # examples all include these original nodes (up to floating-point roundoff).
        t = times[i]
        row = [i, round(float(t / original.scale), 9), round(float(y[i]), 7), round(float(ref[i]), 7)]
        if d.retry:
            k = int(np.argmin(np.abs(d.retry.run.fo - t)))
            if abs(d.retry.run.fo[k] - t) > 1e-10:
                raise ValueError("retry does not include an original observation time")
            row.append(round(float(d.retry.run.rear[k]), 7))
        actual.append(row)
    reply = d.reply()
    return {
        "case": c.name,
        "seq": c.seq,
        "request": c.args,
        "cells": original.n_cells,
        "status": reply["status"],
        "method": d.method,
        "flags": list(d.flags),
        "reason": d.refusal,
        "originalSteps": d.first.steps,
        "retrySteps": d.retry.steps if d.retry else 0,
        "originalError": round(error(original) * 100, 5),
        "returnedError": round(error(d.selected) * 100, 5) if d.selected else None,
        "originalHalf": original.output["t_half_s"],
        "returnedHalf": d.selected.output["t_half_s"] if d.selected else None,
        "duration": round(float(times[-1] / original.scale), 8),
        "envelope": envelope(original),
        "retry": envelope(d.retry) if d.retry else [],
        "index": worst,
        "detail": actual,
    }


def exhibits() -> str:
    saved = {c.seq: c for c in records()[0] if c.name == EXAMPLE}
    new = {c.name: c for c in boundary_cases()}
    examples = [saved[10], saved[9], new["steps60000-w0"], new["n12-r0.5-w4"], new["steps60000-w2"]]
    return "const exhibits = " + json.dumps([exhibit(c) for c in examples], allow_nan=False, separators=(",", ":")) + ";\n"
