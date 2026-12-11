"""Write VALIDATION.md and its plots from the oracle's own checks.

    python scripts/validate.py           # rewrite VALIDATION.md and validation/*.png
    python scripts/validate.py --check   # recompute; fail if VALIDATION.md differs, or, where pylock.toml's
                                         # wheels are installed, if a redrawn figure differs by a byte

Numbers are printed to 3 significant figures so the text is the same on every platform. A figure's bytes depend
on the versions that drew it (matplotlib writes its own into each file), so the figures are compared only in the
environment pylock.toml pins; prereg check covers them everywhere by digest.
"""

from __future__ import annotations

import argparse
import math
import sys
import tempfile
import tomllib
from importlib import metadata
from pathlib import Path

import numpy as np

from engevals import numerics as nm
from engevals import series as s

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "VALIDATION.md"
PLOTS = ROOT / "validation"
LOCK = ROOT / "pylock.toml"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = ["#257de0", "#f47230", "#00b894", "#6a4ce2"]  # dataviz reference slots 1-3 and 7, validated light
SAMPLE_FO = np.array([0.1, 0.15, 0.2, 0.3, 0.5])
SCHEMES = {nm.EXPLICIT: "explicit (FTCS)", nm.CRANK_NICOLSON: "Crank-Nicolson", nm.BACKWARD_EULER: "backward Euler"}


def g(x: float) -> str:
    return f"{x:.3g}"


ROUNDING = 1e-12  # the bound tests/test_oracle.py asserts for the energy and the plateau


def rounding(x: float) -> str:
    """An error at rounding level, as a bound: its digits differ between platforms and BLAS libraries."""
    return f"< {ROUNDING:g}" if x < ROUNDING else g(x)


def space_study() -> list[tuple[str, float, float, float, list[float]]]:
    rows = []
    for theta, r, bi, pulse in [(0.5, 1.0, 0.0, 0.0), (0.5, 0.9, 0.3, 0.03), (0.0, 0.4, 0.0, 0.0), (1.0, 1.0, 0.1, 0.0)]:
        exact = s.rear_face(SAMPLE_FO, bi, pulse)
        errs = [
            float(np.abs(nm.run(n, r / n**2, 0.5 + 1e-12, bi, pulse, theta).sample(SAMPLE_FO) - exact).max()) for n in (20, 40, 80, 160)
        ]
        rows.append((SCHEMES[theta], r, bi, pulse, errs))
    return rows


STEPS = (0.01, 0.005, 0.0025, 0.00125)


def time_study() -> list[tuple[str, list[float]]]:
    sample = np.array([0.1, 0.2, 0.3, 0.4])
    rows = []
    cases = [
        ("Crank-Nicolson, Rannacher start-up", 0.5, True),
        ("Crank-Nicolson, no start-up", 0.5, False),
        ("backward Euler", 1.0, False),
    ]
    for label, theta, rann in cases:
        vals = [nm.run(200, k, 0.4 + 1e-12, 0.1, 0.0, theta, rann).sample(sample) for k in STEPS]
        rows.append((label, [float(np.abs(vals[i] - vals[i + 1]).max()) for i in range(len(vals) - 1)]))
    return rows


def front_face_study() -> list[tuple[str, list[float]]]:
    fo = np.array([0.1, 0.2, 0.3, 0.4])
    k = np.arange(1, 400)
    exact = 1.0 + 2.0 * np.exp(-np.outer(fo, k**2) * math.pi**2).sum(axis=1)
    rows = []
    for label, rann in [("Crank-Nicolson, no start-up", False), ("Crank-Nicolson, Rannacher start-up", True)]:
        errs = []
        for dfo in STEPS:
            run = nm.run(200, dfo, 0.4 + 1e-12, 0.0, 0.0, 0.5, rann, keep_states=True)
            assert run.states is not None
            idx = [int(np.argmin(np.abs(run.fo - f))) for f in fo]
            errs.append(float(np.abs(run.states[idx, 0] - exact).max()))
        rows.append((label, errs))
    return rows


def agreement_study() -> list[tuple[float, float, float, float]]:
    rows = []
    for bi, pulse in [(0.0, 0.0), (0.1, 0.0), (0.5, 0.0), (0.1, 0.03)]:
        n = 160
        run = nm.run(n, 1.0 / (n**2 * (1.0 + bi / n)), 1.2, bi, pulse)
        fo = np.linspace(0.02, 1.2, 60)
        dv = float(np.abs(run.sample(fo) - s.rear_face(fo, bi, pulse)).max())
        fo_half, _ = run.half_rise()
        rows.append((bi, pulse, dv, abs(fo_half / s.half_rise_fo(bi, pulse, fo_end=1.2) - 1.0)))
    return rows


def energy_study() -> list[tuple[str, float, float]]:
    rows = []
    for pulse in (0.0, 0.05):
        run = nm.run(50, 1.0 / 2500, 4.0, 0.0, pulse, nm.CRANK_NICOLSON, track_energy=True)
        assert run.energy is not None
        after = run.fo > pulse + 1e-12
        label = "instantaneous pulse" if pulse == 0 else f"pulse of Fo {pulse}"
        rows.append((label, float(np.abs(run.energy[after] - 1).max()), abs(run.rear[-1] - 1.0)))
    return rows


def monotonicity_study() -> list[tuple[str, float, float, bool, bool, bool]]:
    rows = []
    for theta in (nm.EXPLICIT, nm.CRANK_NICOLSON):
        for beta in (0.0, 0.01, 0.2):
            bound = nm.formula_bound(theta, beta)
            inside = nm.monotonicity(40, beta * 40, bound * (1 - 1e-8) / 1600, theta, verify_inverse=True)
            outside = nm.monotonicity(40, beta * 40, bound * (1 + 1e-8) / 1600, theta, verify_inverse=True)
            m_ok = inside.m_matrix and outside.m_matrix
            rows.append((SCHEMES[theta], beta, bound, m_ok, inside.explicit_nonnegative, outside.explicit_nonnegative))
    return rows


def overshoot_study() -> tuple[float, float, float]:
    n, r = 400, 60.0
    init = np.zeros(n + 1)
    init[n // 2] = 1.0
    plain = nm.run(n, r / n**2, r / n**2, 0.0, 0.0, 0.5, rannacher=False, keep_states=True, initial=init).states
    damped = nm.run(n, r / n**2, 4 * r / n**2, 0.0, 0.0, 0.5, rannacher=True, keep_states=True, initial=init).states
    assert plain is not None and damped is not None
    return float(plain[-1, n // 2]), -1.0 + 2.0 / math.sqrt(1.0 + 2.0 * r), float(damped[1:].min())


def order(errs: list[float]) -> str:
    return f"{math.log2(errs[-2] / errs[-1]):.2f}"


def render() -> str:
    space, time_rows, front, agree, energy = space_study(), time_study(), front_face_study(), agreement_study(), energy_study()
    mono, (spike, spike_exact, damped_min) = monotonicity_study(), overshoot_study()
    out = [
        "# Validation of the oracle",
        "",
        "Written by `python scripts/validate.py`; CI reruns it with `--check`, which fails if any number here changes.",
        "The same checks run as tests in `tests/test_oracle.py`. In the environment `pylock.toml` pins, `--check` also",
        "redraws the four figures and fails if one differs by a byte; elsewhere it says it did not, since a figure's",
        "bytes depend on the versions that drew it, and `python -m engevals.prereg check` covers the figures by digest.",
        "Both paid stages of the runner refuse to start unless `--check` passes, run in the runner's own process; the",
        "offline grading of the scripted arms does not wait on it.",
        "",
        "The oracle has two independent parts:",
        "",
        "- **Series solutions** (`src/engevals/series.py`): Parker et al. (1961) for the adiabatic slab, and the heat-loss",
        "  solution of Cowan (1963) and Cape and Lehman (1963) with a rectangular pulse of finite duration. Each eigenvalue",
        "  is bisected inside its own interval (j pi, (j + 1) pi) to within 1e-12; the truncated tail is bounded below 1e-12",
        "  of the plateau.",
        "- **A finite-difference reference** (`src/engevals/numerics.py`): the theta-scheme on a half-cell grid (explicit,",
        "  Crank-Nicolson with Rannacher start-up, backward Euler). Its monotonicity is checked on the assembled matrices.",
        "",
        "Units: Fo = alpha t / L^2; V is the rear-face rise as a fraction of the adiabatic plateau Q / (rho c L).",
        "",
        "## Convergence under grid refinement",
        "",
        "Maximum rear-face error against the series at Fo = 0.1, 0.15, 0.2, 0.3, 0.5, with r = alpha dt / dx^2 held fixed.",
        "",
        "| scheme | r | Bi | pulse (Fo) | N = 20 | 40 | 80 | 160 | observed order |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    out += [f"| {lab} | {r} | {bi} | {p} | " + " | ".join(g(e) for e in errs) + f" | {order(errs)} |" for lab, r, bi, p, errs in space]
    out += [
        "",
        "![Grid and step refinement](validation/convergence.png)",
        "",
        "## Convergence under step refinement",
        "",
        "N = 200, Bi = 0.1. Differences between successive runs (the step in Fo, Δτ = alpha dt / L^2, halved each time), so",
        "the spatial error cancels.",
        "",
        "| scheme | Δτ 0.01 vs 0.005 | 0.005 vs 0.0025 | 0.0025 vs 0.00125 | observed order |",
        "| --- | --- | --- | --- | --- |",
    ]
    out += [f"| {lab} | " + " | ".join(g(d) for d in diffs) + f" | {order(diffs)} |" for lab, diffs in time_rows]
    out += [
        "",
        "Crank-Nicolson without start-up also converges at the rear face: the pulse's stiff modes, which it multiplies by",
        "nearly -1 each step, stay near the front face where the pulse landed. There they do not decay:",
        "",
        "| front-face error, Bi = 0, N = 200 | Δτ 0.01 | 0.005 | 0.0025 | 0.00125 |",
        "| --- | --- | --- | --- | --- |",
    ]
    out += [f"| {lab} | " + " | ".join(g(e) for e in errs) + " |" for lab, errs in front]
    out += [
        "",
        "## Series and numerical solutions agree",
        "",
        "Crank-Nicolson, N = 160, r (1 + h dx / k) = 1, against the series over 0.02 <= Fo <= 1.2.",
        "",
        "| Bi | pulse (Fo) | max abs difference in V | half-rise time, relative difference |",
        "| --- | --- | --- | --- |",
    ]
    out += [f"| {bi} | {p} | {g(dv)} | {g(dt)} |" for bi, p, dv, dt in agree]
    out += [
        "",
        "![Rear-face rise](validation/rear_face.png)",
        "",
        "## Energy balance: the adiabatic plateau equals Q / (rho c L)",
        "",
        "With Bi = 0 the half-cell grid conserves sum(w_i V_i) dx exactly, so every step keeps the pulse's energy and the",
        "late rear face settles on the plateau. N = 50, r = 1, Fo up to 4. Both errors are rounding, whose digits differ",
        "between platforms and BLAS libraries, so they are shown as the bound `tests/test_oracle.py` asserts.",
        "",
        "| case | max abs (energy - 1) after the pulse | abs(V_rear(Fo = 4) - 1) |",
        "| --- | --- | --- |",
    ]
    out += [f"| {lab} | {rounding(de)} | {rounding(dp)} |" for lab, de, dp in energy]
    out += [
        "",
        "The series gives the plateau exactly: its Bi = 0 plateau mode has weight 1.",
        "",
        "## Monotonicity, checked on the assembled matrices",
        "",
        "For the scheme as built (half cells at the faces) and a step of Δτ in Fo, E = I + (1 - theta) Δτ A is nonnegative",
        "exactly when r <= 1 / (2 (1 - theta)) inside and r (1 + h dx / k) <= 1 / (2 (1 - theta)) in the boundary rows,",
        "with k the conductivity: r <= 1 for Crank-Nicolson, tightened to r (1 + h dx / k) <= 1 by heat loss, and half of",
        "each for the explicit scheme. The code checks the matrices' entries, not the formula; the table shows the two agree",
        "one part in 1e8 either side of the bound (N = 40). The implicit matrix M = I - theta Δτ A was an M-matrix in every",
        "case (Z pattern, positive diagonal, strictly dominant rows, and a nonnegative inverse formed explicitly).",
        "",
        "| scheme | beta = h dx / k | bound on r | M is an M-matrix | E >= 0 just inside | E >= 0 just outside |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    out += [f"| {lab} | {beta} | {g(bound)} | {m} | {i} | {o} |" for lab, beta, bound, m, i, o in mono]
    out += [
        "",
        "![The smallest entry of E crosses zero at the bound](validation/monotonicity.png)",
        "",
        "The maximum principle (nonnegative data stay nonnegative; the maximum never grows without a source) is tested",
        "only where the matrices pass: explicit r = 0.45 with Bi = 0.3, Crank-Nicolson r = 0.95 with Bi = 0.5, backward",
        "Euler r = 50 with Bi = 1, five random nonnegative starts each, 60 steps",
        "(`test_maximum_principle_holds_where_its_conditions_hold`).",
        "",
        "The explicit default the tools use, dt = dx^2 / (2 alpha), sits on the interior limit r = 1/2. With heat loss",
        "its boundary rows have the entry -h dx / k and the iteration's spectral radius exceeds 1",
        "(`test_textbook_explicit_limit_fails_once_the_boundary_loses_heat`). One study instance family is built on this.",
        "",
        "## Crank-Nicolson above the bound can overshoot",
        "",
        f"At r = 60, one Crank-Nicolson step from a unit spike on a long line (N = 400) gives {spike:.6f} at the spike;",
        f"the closed form -1 + 2 / sqrt(1 + 2 r) gives -9/11 = {spike_exact:.6f} there. With the four backward-Euler half",
        f"steps of the Rannacher start-up the same spike stays nonnegative (smallest value {g(damped_min)}).",
        "",
        "![Crank-Nicolson overshoot](validation/overshoot.png)",
        "",
        "## Limits",
        "",
        "- One dimension, constant properties, linear heat loss equal on both faces, a rectangular pulse absorbed at the",
        "  surface. Radial loss, temperature-dependent properties, semitransparent samples and other pulse shapes are not",
        "  modelled.",
        "- The series is the reference for every synthetic measurement, so the study cannot find an error the series and",
        "  the finite-difference reference share. They share only the problem statement.",
        "- Orders are measured on smooth rear-face output after the pulse; they say nothing about very early times.",
        "",
    ]
    return "\n".join(out)


def plots(out: Path = PLOTS) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.edgecolor": INK2,
            "axes.labelcolor": INK,
            "xtick.color": INK2,
            "ytick.color": INK2,
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "lines.linewidth": 2.0,
            "legend.frameon": False,
            "savefig.dpi": 110,
        }
    )
    out.mkdir(exist_ok=True)

    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    fo = np.linspace(0.0, 1.2, 400)
    cases = [(0.0, 0.0, "Bi = 0 (Parker)"), (0.1, 0.0, "Bi = 0.1"), (0.5, 0.0, "Bi = 0.5"), (0.0, 0.05, "Bi = 0, pulse Fo 0.05")]
    for color, (bi, pulse, label) in zip(SERIES, cases, strict=True):
        ax.plot(fo, s.rear_face(fo, bi, pulse), color=color, label=label)
        run = nm.run(80, 1.0 / (6400 * (1 + bi / 80)), 1.2, bi, pulse)
        pts = np.linspace(0.05, 1.15, 14)
        ax.plot(pts, run.sample(pts), "o", color=color, markersize=5, markeredgecolor="white", markeredgewidth=1.0)
    ax.set(xlabel="Fo = alpha t / L^2", ylabel="rear-face rise / plateau", ylim=(-0.02, 1.25))
    ax.set_title("Rear-face rise: series (lines), Crank-Nicolson N = 80 (markers)")
    ax.legend(fontsize=7, ncol=4, loc="upper center")
    fig.tight_layout()
    fig.savefig(out / "rear_face.png")
    plt.close(fig)

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 3.4))
    cells = np.array([20, 40, 80, 160])
    for color, (lab, r, bi, p, errs) in zip(SERIES, space_study(), strict=True):
        a1.loglog(cells, errs, "o-", color=color, markersize=5, label=f"{lab}, r = {r}, Bi = {bi}" + (f", pulse {p}" if p else ""))
    a1.loglog(cells, 0.25 * cells**-2.0, color=INK2, linestyle="--", linewidth=1.0, label="slope -2")
    a1.set(xlabel="cells N", ylabel="max rear-face error", title="Grid refinement at fixed r")
    a1.set_xticks(cells, [str(c) for c in cells])
    a1.minorticks_off()
    a1.legend(fontsize=6.5)
    steps = np.array(STEPS[:-1])
    for color, (lab, diffs) in zip(SERIES, time_study(), strict=False):
        a2.loglog(steps, diffs, "o-", color=color, markersize=5, label=lab)
    a2.loglog(steps, 4 * steps**2, color=INK2, linestyle="--", linewidth=1.0, label="slope 2")
    a2.loglog(steps, 0.4 * steps, color=INK2, linestyle=":", linewidth=1.0, label="slope 1")
    a2.set(xlabel="step Δτ (in Fo)", ylabel="difference to the run at Δτ / 2", title="Step refinement, N = 200")
    a2.set_xticks(steps, [f"{x:g}" for x in steps])
    a2.minorticks_off()
    a2.legend(fontsize=6.5)
    fig.tight_layout()
    fig.savefig(out / "convergence.png")
    plt.close(fig)

    fig, (b1, b2) = plt.subplots(1, 2, figsize=(7.6, 3.2), sharey=False)
    for ax_, theta in ((b1, nm.CRANK_NICOLSON), (b2, nm.EXPLICIT)):
        for color, beta in zip(SERIES, (0.0, 0.1, 0.3), strict=False):
            bound = nm.formula_bound(theta, beta)
            rs = np.linspace(0.5 * bound, 1.5 * bound, 41)
            mins = [nm.monotonicity(40, beta * 40, r / 1600, theta).explicit_min_entry for r in rs]
            ax_.plot(rs, mins, color=color, label=f"beta = {beta}")
            ax_.axvline(bound, color=color, linestyle="--", linewidth=1.0)
        ax_.axhline(0.0, color=INK2, linewidth=1.0)
        ax_.set(xlabel="r = alpha dt / dx^2", ylabel="smallest entry of E", title=f"{SCHEMES[theta]}: dashed = formula bound")
        ax_.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "monotonicity.png")
    plt.close(fig)

    n, r = 400, 60.0
    init = np.zeros(n + 1)
    init[n // 2] = 1.0
    plain = nm.run(n, r / n**2, r / n**2, 0.0, 0.0, 0.5, rannacher=False, keep_states=True, initial=init).states
    damped = nm.run(n, r / n**2, r / n**2 * 2, 0.0, 0.0, 0.5, rannacher=True, keep_states=True, initial=init).states
    assert plain is not None and damped is not None
    x = np.arange(n + 1) - n // 2
    window = np.abs(x) <= 25
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    ax.plot(x[window], plain[-1][window], "o-", color=SERIES[1], markersize=4, label="one Crank-Nicolson step, r = 60")
    ax.plot(x[window], damped[2][window], "o-", color=SERIES[0], markersize=4, label="two backward-Euler half steps (Rannacher)")
    ax.axhline(0.0, color=INK2, linewidth=1.0)
    spike = plain[-1][n // 2]
    line = {"arrowstyle": "-", "color": INK2}
    ax.annotate(f"{spike:.3f} = -9/11", xy=(0, spike), xytext=(6, -0.7), color=INK, arrowprops=line)
    ax.set(xlabel="node, relative to the spike", ylabel="value after the step")
    ax.set_title("A unit spike after one step of length r = 60")
    ax.legend(fontsize=7, loc="lower left")
    fig.tight_layout()
    fig.savefig(out / "overshoot.png")
    plt.close(fig)


def _tags(wheel: str) -> set[str]:
    """The tags a wheel's file name declares, as python-abi-platform; each part may be a dotted set."""
    py, abi, plat = wheel.removesuffix(".whl").split("-")[-3:]
    return {f"{a}-{b}-{c}" for a in py.split(".") for b in abi.split(".") for c in plat.split(".")}


def off_lock(lock: Path = LOCK) -> list[str]:
    """How this environment differs from the one the lock pins, or nothing: every package the lock names must be
    installed at its version, from a wheel built for the platform of the lock's wheel."""
    out = []
    for package in tomllib.loads(lock.read_text())["packages"]:
        name, version = package["name"], package["version"]
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            out.append(f"{name} is not installed (pinned {version})")
            continue
        if dist.version != version:
            out.append(f"{name} {dist.version} (pinned {version})")
            continue
        wanted = {tag for wheel in package.get("wheels", []) for tag in _tags(wheel["name"])}
        built = {line.split(":", 1)[1].strip() for line in (dist.read_text("WHEEL") or "").splitlines() if line.startswith("Tag:")}
        if wanted and not built & wanted:
            platform = ", ".join(sorted(built)) or "an unrecorded platform"
            out.append(f"{name} {version} is built for {platform} (pinned {', '.join(sorted(wanted))})")
    return out


def check(doc: Path = DOC, figures: Path = PLOTS, lock: Path = LOCK) -> list[str]:
    """What differs from a fresh render of the oracle's checks; empty when everything reproduces. Where off_lock()
    finds nothing, the figures are redrawn into a scratch folder and compared byte for byte; elsewhere they are not
    compared, and prereg check's digests cover them. The paid runner calls this in its own process before either
    paid stage."""
    if not doc.exists():
        out = [f"{doc.name} is missing: run python scripts/validate.py"]
    else:
        out = [] if doc.read_text() == render() else [f"{doc.name} differs from a fresh render: run python scripts/validate.py"]
    if off_lock(lock):
        return out
    with tempfile.TemporaryDirectory() as scratch:
        fresh = Path(scratch)
        plots(fresh)
        for name in sorted({p.name for p in fresh.glob("*.png")} | {p.name for p in figures.glob("*.png")}):
            if not (figures / name).exists():
                out.append(f"{figures.name}/{name} is missing: run python scripts/validate.py")
            elif not (fresh / name).exists():
                out.append(f"{figures.name}/{name} is no longer drawn: delete it")
            elif (figures / name).read_bytes() != (fresh / name).read_bytes():
                out.append(f"{figures.name}/{name} differs from a fresh render: run python scripts/validate.py")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if VALIDATION.md, or a figure, is out of date")
    args = parser.parse_args()
    if args.check:
        problems, differences = check(), off_lock()
        if differences:
            how = differences[0] if len(differences) == 1 else f"{len(differences)} differences; the first: {differences[0]}"
            print(f"the figures were not redrawn: this is not the environment pylock.toml pins ({how}); prereg check covers them by digest")
        matched = "VALIDATION.md matches" if differences else "VALIDATION.md and the figures match"
        print("\n".join(problems) if problems else f"{matched} the oracle", file=sys.stderr if problems else sys.stdout)
        return 1 if problems else 0
    DOC.write_text(render())
    plots()
    print(f"wrote {DOC.name} and {len(list(PLOTS.glob('*.png')))} plots")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
