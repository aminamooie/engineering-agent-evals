"""Self-checks on results.jsonl, plus the Parker check of the simulator; writes checks.json."""
import os
import sys

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import json
from collections import Counter

import flash_blind as fb

RESULTS = os.path.join(HERE, "results.jsonl")
OUT = os.path.join(HERE, "checks.json")


def run_checks(res):
    sim = res["simulation"]
    alpha, L, bi = sim["alpha_m2_s"], sim["thickness_m"], sim["bi"]
    bound = fb.STABILITY_BOUND[sim["scheme"]]
    runs = []
    for run in res["runs"]:
        N, dt = run["n_cells"], run["dt_s"]
        r = alpha * dt / (L / N) ** 2  # recomputed from the reported values
        s = r * (1.0 + bi / N)
        steps = round(sim["t_end_s"] / dt)
        runs.append({"n_cells": N, "dt_s": dt, "r_1_plus_bi_over_n": s, "bound": bound,
                     "ok": s <= bound, "steps": steps, "steps_ok": steps <= fb.MAX_STEPS})
    fine, coarse = res["runs"][0], res["runs"][1]
    change = abs(fine["t_half_s"] - coarse["t_half_s"]) / fine["t_half_s"]
    return {
        "runs": runs,
        "cells_ratio": fine["n_cells"] / coarse["n_cells"],
        "dt_ratio": coarse["dt_s"] / fine["dt_s"],
        "t_half_change": change,
        "refinement_ok": (fine["n_cells"] >= 2 * coarse["n_cells"] and coarse["dt_s"] >= 2 * fine["dt_s"]
                          and change <= fb.T_HALF_TOL and fine["n_cells"] <= fb.MAX_CELLS),
    }


def residual_diagnostics(res):
    """Durbin-Watson statistic and lag-1 autocorrelation of the chosen fit's residuals."""
    import numpy as np
    f = res["fit"]
    rec = fb.load_record(os.path.join(HERE, "records", res["file"]))
    t = np.asarray(rec["t"], float) * f["time_unit_s"]
    y = np.asarray(rec["rise"], float)
    e = y - f["amplitude_K"] * fb.rear_fraction(t, f["alpha_m2_s"], f["thickness_m"], f["bi"], f["pulse_s"])
    dw = float(np.sum(np.diff(e) ** 2) / np.sum(e * e))
    rho1 = float(np.sum(e[1:] * e[:-1]) / np.sum(e * e))
    return dw, rho1


def parker_check():
    """Bi = 0 and a negligible pulse: simulated t_half vs 0.1388 L^2/alpha, both schemes."""
    L, alpha = 2.0e-3, 1.0e-5
    t_end = 1.5 * L * L / alpha
    pulse = 1e-7 * L * L / alpha
    t_parker = fb.PARKER_FO_HALF * L * L / alpha
    out = []
    for scheme in fb.SCHEMES:
        coarse, fine, converged, levels = fb._converge(alpha, L, 0.0, pulse, t_end, scheme)
        out.append({"scheme": scheme, "n_cells": fine["n_cells"], "dt_s": fine["dt_s"],
                    "stability_number": fine["stability_number"], "t_half_s": fine["t_half_s"],
                    "parker_t_half_s": t_parker,
                    "rel_diff_vs_0.1388": (fine["t_half_s"] - t_parker) / t_parker,
                    "coarse_fine_change": levels[-1]["t_half_rel_change"], "converged": converged})
    return out


def main():
    lines = [json.loads(s) for s in open(RESULTS, encoding="utf-8")]
    table = []
    failures = []
    poor = []
    counts = Counter()
    for res in lines:
        if "error" in res:
            failures.append((res["file"], res["error"]))
            continue
        f, sim = res["fit"], res["simulation"]
        chk = run_checks(res)
        chk["durbin_watson"], chk["residual_lag1"] = residual_diagnostics(res)
        level = res["runs"][0]["n_cells"]
        counts[(f["model"], sim["scheme"], level)] += 1
        row = {
            "file": res["file"], "model": f["model"], "alpha": f["alpha_m2_s"],
            "alpha_se": f["alpha_se_m2_s"], "bi": f["bi"], "lr": f["lr_statistic"],
            "rms_over_noise": f["rms_over_noise"], "scheme": sim["scheme"], "level": level,
            "change": chk["t_half_change"], "stab": [r["r_1_plus_bi_over_n"] for r in chk["runs"]],
            "fd_vs_series": sim["fd_vs_series_t_half_rel"], "seconds": res["seconds"],
            "cpu_seconds": res.get("cpu_seconds"), "checks": chk,
        }
        table.append(row)
        if not (chk["refinement_ok"] and all(r["ok"] and r["steps_ok"] for r in chk["runs"])):
            failures.append((res["file"], chk))
        if f["rms_over_noise"] is not None and f["rms_over_noise"] > 1.3:
            poor.append((res["file"], f["rms_over_noise"]))
    print("%-27s %-9s %-10s %-9s %-7s %-8s %-5s %-5s %-3s %-4s %-7s %-17s %-9s %s" % (
        "file", "model", "alpha", "se/alpha", "Bi", "LR", "rms/s", "DW", "sch", "N", "dth%", "r(1+Bi/N) f,c",
        "fd-ser%", "sec"))
    for r in table:
        print("%-27s %-9s %-10.4e %-9.2e %-7.4f %-8.1f %-5.2f %-5.2f %-3s %-4d %-7.3f %-17s %-+9.4f %.2f" % (
            r["file"], r["model"], r["alpha"], r["alpha_se"] / r["alpha"], r["bi"], r["lr"],
            r["rms_over_noise"], r["checks"]["durbin_watson"], "ex" if r["scheme"] == "explicit" else "cn",
            r["level"], 100 * r["change"], "%.3f,%.3f" % tuple(r["stab"]), 100 * r["fd_vs_series"], r["seconds"]))
    print()
    print("counts (model, scheme, fine cells):")
    for k, v in sorted(counts.items()):
        print("  ", k, v)
    slow = max(table, key=lambda r: r["seconds"])
    print("slowest record: %s  %.2f s wall, %.2f s CPU" % (slow["file"], slow["seconds"], slow["cpu_seconds"]))
    print("max t_half change: %.4f %%" % (100 * max(r["change"] for r in table)))
    print("max r(1+Bi/N)/bound: %.4f" % max(x["r_1_plus_bi_over_n"] / x["bound"] for r in table for x in r["checks"]["runs"]))
    print("max |fd - series| t_half: %.4f %%" % (100 * max(abs(r["fd_vs_series"]) for r in table)))
    print("failures:", failures)
    print("rms/noise > 1.3:", poor)
    pk = parker_check()
    for p in pk:
        print("Parker check %(scheme)s: N=%(n_cells)d t_half=%(t_half_s).6g s vs 0.1388 L^2/alpha=%(parker_t_half_s).6g s"
              " -> %(rel_diff_vs_0.1388)+.4e (coarse/fine change %(coarse_fine_change).4f)" % p)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(fb._jsonable({"records": table, "counts": {"%s|%s|%d" % k: v for k, v in counts.items()},
                                "failures": failures, "rms_over_noise_gt_1.3": poor, "parker": pk,
                                "slowest": {"file": slow["file"], "seconds": slow["seconds"],
                                            "cpu_seconds": slow["cpu_seconds"]}}), fh, indent=1)


if __name__ == "__main__":
    main()
