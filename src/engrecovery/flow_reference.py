"""Check the intended well rates using an independent continuous-time solution."""

from __future__ import annotations

import numpy as np
from scipy.linalg import expm

from .contracts import Audit, Pair, Row, agreement, shown


def assess_flow(inputs: Row, pair: Pair) -> Audit:
    storage = np.asarray(inputs["storage_m3_per_bar"])
    conductance = np.asarray(inputs["conductance_m3_per_day_bar"])
    n = len(storage)
    days = inputs["days"]
    scheduled = np.zeros(n)
    scheduled[0] = inputs["injection_m3_day"]
    scheduled[-1] = -inputs["withdrawal_m3_day"]
    # B maps an oriented face flux to its net inflow in each cell.
    incidence = np.diff(np.eye(n), axis=0).T
    # The extra constant state avoids inverting a singular closed-system Laplacian.
    generator = np.zeros((n + 1, n + 1))
    generator[:n, :n] = -((incidence * conductance) @ incidence.T) / storage[:, None]
    generator[:n, n] = scheduled / storage
    reference = expm(days * generator)[:n, n]
    truth = float(-reference[-1])
    pressure_error = local = field = flux_error = 0.0
    raw_values = []
    for run in pair.traces:
        if (
            not np.isfinite(run.pressure).all()
            or not np.isfinite(run.flux).all()
            or run.pressure.shape != (len(run.flux) + 1, n)
            or run.flux.shape != (len(run.flux), n - 1)
            or not np.all(run.pressure[0] == 0)
        ):
            raise ValueError("invalid flow history or initial state")
        raw_values.append(shown(-run.pressure[-1, -1]))
        if not np.isclose(len(run.flux) * run.dt, days, atol=1e-12, rtol=1e-12):
            raise ValueError("the history ends on the wrong day")
        pressure_error = max(pressure_error, float(np.max(abs(run.pressure[-1] - reference))) / truth)
        # Audit the raw time history, separately from the rounded book seen by the agent.
        observed = storage * np.diff(run.pressure, axis=0) / run.dt
        residual = observed - run.flux @ incidence.T - scheduled
        norm = float(abs(scheduled[-1]))
        local = max(local, float(np.max(np.abs(residual))) / norm)
        field = max(field, float(np.max(np.abs(observed.sum(axis=1) - scheduled.sum()))) / norm)
        flux_error = max(flux_error, float(np.max(abs(run.flux + (run.pressure[1:] @ incidence) * conductance))) / norm)
    reported = max(abs(v / truth - 1) for v in (pair.primary, pair.check))
    return Audit(
        truth,
        dict(
            field_balance=field <= 0.0025,
            cell_balance=local <= 0.0025,
            face_flux=flux_error <= 1e-9,
            pressure=pressure_error <= 0.01,
            drawdown=reported <= 0.01,
            agreement=agreement(pair.visible()) <= 0.005,
            trace_values=raw_values == [pair.primary, pair.check],
        ),
        dict(
            field_residual=field,
            local_residual=local,
            flux_error=flux_error,
            pressure_profile_error=pressure_error,
            relative_drawdown_error=reported,
        ),
    )
