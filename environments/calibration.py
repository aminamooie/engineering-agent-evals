"""Amendment 68. Protect the original live pilot while extending its schedule in place."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from investigations import trial
from recovery.paired import hashed

from engrecovery.contracts import Row

from . import independent, isolation, physics
from .cases import Problem, shadow

STUDY = "d3d59cd84a94fee45cc37a4c9d3dd8e0226326d3e4afa2b2cfcf429297732e11"
FIRST: Row = dict(
    events=91,
    sessions=18,
    calls=37,
    usd=0.687756,
    events_sha256="9fa0dd5022039845ff66fd8aa5a5bb9568f593a1f890b454f0a7c2e0e381efa6",
    records_sha256="067c873dab28cc573f016cf4c988a44960c7c877096ea742f109f9b68d4ab4a1",
    messages_sha256="b1324e3140e8c716a7b80a0caba0d90a0c63ea2fdd6573b173a9cf45d2d2dbe4",
    executions_sha256="9f4df12650221b9b65a127d27be23ec5e3051332f76cd4d72a83ff9fc67afc36",
    review_sha256="f1f05e74dbf2b98e65f28599265f2aeb3cf790fefb9aeb363f458833d40a2e3f",
)


def require_history(events: list[Row], proof_path: Path | None = None) -> None:
    """A fresh or changed journal cannot skip the original spending or replay receipt."""
    if hashed(events[: FIRST["events"]]) != FIRST["events_sha256"]:
        raise ValueError("the original pilot ledger is missing or changed")
    proof = proof_path or trial.LIVE / "2-pilot-executions.json"
    if proof.is_symlink() or not proof.is_file() or hashed(json.loads(proof.read_bytes())) != FIRST["executions_sha256"]:
        raise ValueError("the original isolated execution review is missing or changed")


def require_prefix(packet: Row) -> None:
    if (
        packet["registration"] != STUDY
        or hashed(packet["records"][: FIRST["sessions"]]) != FIRST["records_sha256"]
        or (hashed(packet["messages"][: FIRST["calls"]]) != FIRST["messages_sha256"])
    ):
        raise ValueError("the original choices or screens changed")


def strip_clock(raw: Row, days: float) -> Row | None:
    """Diagnostic copy only. Accept exactly one redundant, uniformly spaced leading time column."""
    try:
        values = raw["grids"]
        if len(values) != 2:
            return None
        stripped = []
        for n, (end, samples) in zip(physics.RESOLUTIONS["flow"], values, strict=True):
            matrix = np.asarray(samples, dtype=float)
            if not (end == days and matrix.shape == (n + 1, 8) and np.isfinite(matrix).all()):
                return None
            if not np.allclose(matrix[:, 0], np.linspace(0, days, n + 1), atol=1e-15, rtol=1e-15):
                return None
            stripped.append([end, matrix[:, 1:].tolist()])
        return dict(grids=stripped)
    except (TypeError, ValueError, IndexError, KeyError, OverflowError):
        return None


def time_column(p: Problem, attempt: Row, later: Row | None) -> Row | None:
    """Test whether dropping a redundant clock would leave physically valid pressures on both inputs.

    No changes to any returned array, recorded decision or grade. The comparison calls no submitted code.
    """
    if p.domain != "flow" or "error" not in attempt or len(attempt.get("executions", [])) != 2:
        return None
    matches = []
    diffs = []
    for i, x in enumerate((p.case().inputs, shadow(p))):
        try:
            clean = strip_clock(isolation.unpack(attempt["executions"][i]), x["days"])
            if not clean:
                return None
            audit = physics.audit("flow", x, clean)
            if not audit["passed"]:
                return None
            diffs.append(independent.compare("flow", x, clean, audit))
        except (TypeError, ValueError, IndexError, KeyError, ArithmeticError):
            return None
        equal = False
        if later and len(later.get("executions", [])) == 2:
            try:
                value: Any = isolation.unpack(later["executions"][i])
                equal = clean == value
            except ValueError:
                pass
        matches.append(equal)
    return dict(valid_without_clock=True, exact_retry_both=all(matches), max_disagreement=max(diffs))
