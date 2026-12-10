from __future__ import annotations

import socket
from typing import Any

import numpy as np
import pytest

from engevals import series
from engevals.instances import Instance, Record, Revision, Truth, round_sig


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test may reach the network: a name lookup or an internet connection fails the test."""

    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError(f"a test tried to reach the network: {args[:2]}")

    real_connect = socket.socket.connect

    def connect(self: socket.socket, address: Any) -> Any:
        if self.family in (socket.AF_INET, socket.AF_INET6):
            refuse(address)
        return real_connect(self, address)

    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    monkeypatch.setattr(socket.socket, "connect", connect)


def make_instance(
    *,
    alpha: float = 1.0e-5,
    thickness_mm: float = 2.0,
    bi: float = 0.0,
    pulse_ms: float = 0.05,
    noise: float = 0.01,
    time_unit: str = "s",
    thickness_unit: str = "mm",
    thickness_value: float | None = None,
    revision: Revision | None = None,
    outage: str | None = None,
    seed: int = 3,
    missing_thickness: bool = False,
) -> Instance:
    """A hand-built instance for tool tests (the study's own instances come from instances.build)."""
    thickness = thickness_mm * 1e-3
    t_half = series.PARKER_HALF_RISE * thickness**2 / alpha
    t = np.linspace(8 * t_half / 100, 8 * t_half, 100)
    rng = np.random.default_rng(seed)
    amp = 2.0
    y = series.rise(t, alpha, thickness, bi, pulse_ms * 1e-3, amp) + noise * amp * rng.standard_normal(t.size)
    scale = 1e3 if time_unit == "ms" else 1.0
    record = Record(
        sample="S-900",
        thickness=None if missing_thickness else (thickness_value if thickness_value is not None else thickness_mm),
        thickness_unit=thickness_unit,
        pulse=pulse_ms,
        pulse_unit="ms",
        time_unit=time_unit,
        notes=("Rear-face rise from an IR detector; baseline subtracted.",),
        t=tuple(round_sig(float(v) * scale) for v in t),
        rise_k=tuple(round_sig(float(v)) for v in y),
    )
    truth = Truth(alpha, thickness, bi, pulse_ms * 1e-3, amp, noise * amp)
    engineer = {"thickness": "The record's thickness is the micrometer reading.", "other": "Nothing to add."}
    return Instance("test-00", "adiabatic", seed, truth, record, revision, outage, engineer)
