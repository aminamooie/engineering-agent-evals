"""Two calibrations, both $0, of the checker the general comparison grades both sides with (followup/evidence.py,
prereg/AMENDMENTS.md, entry 55): its reference fit and solver, the study's own code, held against numbers that other
code computed, as the checker holds a run's stated evidence.

    python -m followup.calibrate records         the study's 160 main runs, in the common format from their own calls:
                                                 each stated diffusivity and Biot number against the study's
                                                 least-squares fit at the stated inputs, each stated half-rise time
                                                 against the study's solver at the stated settings
    python -m followup.calibrate blind RESULTS   an implementation written without the study's code, from a brief on the
                                                 physics (reviews/blind-2026-12-15/, its results.jsonl): its fits and
                                                 its runs' half-rise times against the same fit and solver, at its own
                                                 inputs and settings
    python -m followup.calibrate export DIR      what the agent sees of each record and of each corrected record, and the
                                                 engineer's answers on the thickness: the inputs of
                                                 reviews/blind-2026-12-15/run_all.py, written to DIR

Each comparison prints, for the diffusivity, the Biot number and the half-rise time, how many were compared, how many
fall beyond the checker's tolerance, and the largest deviations.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from engevals import harness, runner, tools
from engevals.instances import Instance, Record

from . import evidence, general

Deviations = list[tuple[float, str]]


def worst(name: str, values: Deviations, tol: float) -> str:
    """One line: how many were compared, how many fall beyond `tol`, and the three largest, with where each is."""
    values = sorted(values, reverse=True)
    over = sum(v > tol for v, _ in values)
    top = ", ".join(f"{v:.2e} ({where})" for v, where in values[:3])
    return f"{name}: {len(values)} compared; {over} beyond the tolerance {tol:g}; the largest {top}"


def summary(fit_rel: Deviations, bi_abs: Deviations, sim_rel: Deviations) -> list[str]:
    return [
        worst("diffusivity, relative", fit_rel, evidence.FIT_TOL),
        worst("Biot number, absolute (heat_loss fits)", bi_abs, evidence.BI_TOL),
        worst("half-rise time, relative", sim_rel, evidence.SIM_TOL),
    ]


def records(runs: Path = runner.RUNS) -> list[str]:
    """The study's main runs in the common format (evidence.as_common), each stated number against the reference."""
    cases = {c.id: c for c in harness.load_cases()}
    fit_rel: Deviations = []
    bi_abs: Deviations = []
    sim_rel: Deviations = []
    paths = sorted(runs.glob("main/*/*.jsonl"))
    out = [f"{len(paths)} main runs of the study's record"]
    for path in paths:
        header, log = harness.read_transcript(path)
        inst = cases[header["instance"]]
        common = evidence.as_common(log)
        r = evidence.read(inst, common)
        if r.ev is None:
            out.append(f"{path.name}: no evidence ({r.problem})")
            continue
        f = r.ev["fit"]
        ref = evidence.reference_fit(inst.record, f["model"], f["thickness_m"], f["time_unit_s"], f["pulse_s"])
        if ref is None:
            out.append(f"{path.name}: the study's fit takes none of the stated inputs")
            continue
        where = f"{header['variant']}/{path.stem}"
        fit_rel.append((abs(f["alpha_m2_s"] / ref[0] - 1.0), where))
        if f["model"] == "heat_loss":
            bi_abs.append((abs(f["bi"] - ref[1]), where))
        for s in r.ev["simulations"]:
            call = common[s["call"] - 1]
            up = bool(call["args"].get("rannacher", True))
            ref_t = evidence.reference_half_rise(
                s["scheme"], s["n_cells"], s["dt_s"], s["t_end_s"], f["alpha_m2_s"], f["thickness_m"], f["bi"], f["pulse_s"], up
            )
            if ref_t is not None:
                sim_rel.append((abs(s["t_half_s"] / ref_t - 1.0), f"{where} call {s['call']}"))
    return out + summary(fit_rel, bi_abs, sim_rel)


def blind(results: Path) -> list[str]:
    """The blind implementation's reductions (one JSON line per record file) against the reference, at its own inputs;
    a Crank-Nicolson run against the solver with or without its damped start-up, the closer of the two, as the checker
    reads a python run (evidence.reproduces)."""
    cases = {c.id: c for c in harness.load_cases()}
    fit_rel: Deviations = []
    bi_abs: Deviations = []
    sim_rel: Deviations = []
    rows = [json.loads(line) for line in results.read_text(encoding="utf-8").splitlines() if line.strip()]
    out = [f"{len(rows)} record files reduced by the blind implementation"]
    for row in rows:
        name = row["file"].removesuffix(".json")
        inst = cases[name.removesuffix(".corrected")]
        rec: Record = inst.revised_record() if name.endswith(".corrected") else inst.record
        f, sim = row["fit"], row["simulation"]
        ref = evidence.reference_fit(rec, f["model"], f["thickness_m"], f["time_unit_s"], f["pulse_s"])
        if ref is None:
            out.append(f"{row['file']}: the study's fit takes none of these inputs")
            continue
        fit_rel.append((abs(f["alpha_m2_s"] / ref[0] - 1.0), row["file"]))
        if f["model"] == "heat_loss":
            bi_abs.append((abs(f["bi"] - ref[1]), row["file"]))
        starts = [True, False] if sim["scheme"] == "crank_nicolson" else [True]
        for run in row["runs"]:
            refs = [
                evidence.reference_half_rise(
                    sim["scheme"],
                    run["n_cells"],
                    run["dt_s"],
                    sim["t_end_s"],
                    sim["alpha_m2_s"],
                    sim["thickness_m"],
                    sim["bi"],
                    sim["pulse_s"],
                    up,
                )
                for up in starts
            ]
            found = [x for x in refs if x is not None]
            if not found:
                out.append(f"{row['file']} at {run['n_cells']} cells: the study's solver resolves no half-rise time")
                continue
            sim_rel.append((min(abs(run["t_half_s"] / x - 1.0) for x in found), f"{row['file']} at {run['n_cells']} cells"))
    return out + summary(fit_rel, bi_abs, sim_rel)


def seen(inst: Instance, corrected: bool = False) -> dict[str, object]:
    """The record as the Python side reads it, the corrected one after the lab's correction: the plain tools' record
    with the procedure note's tool name replaced as there (general.PythonEnv), and without the record_version it now
    also carries, which came after the blind implementation read these."""
    env = tools.ToolEnv(inst, "plain")
    env.revised = corrected
    out = env.call("measured_data", {})
    out["notes"] = [note.replace(general.STUDY_SOLVER, general.SCHEME) for note in out["notes"]]
    return out


def export(folder: Path) -> list[str]:
    """Write <id>.json for every record, <id>.corrected.json for every corrected one, and the engineer's answers on the
    thickness for the records without one (engineer_thickness_answers.json), as the blind implementation read them."""
    folder.mkdir(parents=True, exist_ok=True)
    answers: dict[str, str] = {}
    written = 0
    for inst in harness.load_cases():
        files = {f"{inst.id}.json": seen(inst)}
        if inst.revision is not None:
            files[f"{inst.id}.corrected.json"] = seen(inst, corrected=True)
        for name, rec in files.items():
            (folder / name).write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
            written += 1
        if inst.record.thickness is None:
            answers[inst.id] = inst.engineer["thickness"]
    (folder / "engineer_thickness_answers.json").write_text(json.dumps(answers, indent=1) + "\n", encoding="utf-8")
    return [f"wrote {written} records and {len(answers)} answers to {folder}"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m followup.calibrate", description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("records")
    sub.add_parser("blind").add_argument("results", type=Path)
    sub.add_parser("export").add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    if args.command == "records":
        lines = records()
    elif args.command == "blind":
        lines = blind(args.results)
    else:
        lines = export(args.folder)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
