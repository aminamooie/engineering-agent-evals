"""Run an offline example, your own numerical case, or reproduce the comparisons."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from checked_flash.split import split_step

from .citations import render_citations
from .compare import EXAMPLE, HERE, compare, error, records, render
from .exhibits import exhibits
from .figure import figure
from .front_page import front_page_figures
from .pair_audit import render_pairs
from .score_tool import render_tool
from .trial import render_trials


def example() -> str:
    calls, _ = records()
    lines = [f"Saved run  {EXAMPLE}", "Insulated slab | maximum error in units of the plateau | limit 1%"]
    for seq in (9, 10):
        c = next(c for c in calls if c.name == EXAMPLE and c.seq == seq)
        row, d = compare(c)
        new = split_step(c.args)
        lines.extend(
            [
                f"Call {seq} ({c.cited}, {d.first.n_cells} cells)",
                f"  Original       {100 * float(row['initial_error']):.4f}%   {d.first.steps:,} steps "
                f"  half-rise {row['initial_half_s']} s",
                f"  Output check   {row['flags']} -> {row['decision']}",
                f"  One split      {100 * error(new):.4f}%   {new.steps:,} steps   half-rise {new.output['t_half_s']} s",
            ]
        )
    return "\n".join([*lines, "The model's original grade is unchanged. These are new offline solves."])


def diagram() -> str:
    c = next(c for c in records()[0] if c.name == EXAMPLE and c.seq == 10)
    return figure(compare(c)[1].first, split_step(c.args))


def check_files(files: dict[str, str], folder: Path = HERE) -> list[str]:
    return [name for name, data in files.items() if not (folder / name).is_file() or (folder / name).read_bytes() != data.encode()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check", action="store_true", help="compare all regenerated files, without writing")
    modes.add_argument(
        "--write", action="store_true", help="regenerate only the follow-up CSVs, summaries, explorer data, diagram and front-page figures"
    )
    modes.add_argument("--simulate", type=Path, help="run the split-step tool on a JSON object of explicit solver arguments")
    args = parser.parse_args(argv)
    try:
        if args.simulate:
            request = json.loads(args.simulate.read_bytes())
            if not isinstance(request, dict):
                raise ValueError("the request must be an object")
            r = split_step(request)
            print(
                json.dumps(
                    {
                        "solver": "split_step",
                        "steps": r.steps,
                        "base_dt_s": r.dt,
                        "n_cells": r.n_cells,
                        "rise_unit": "fraction of adiabatic plateau",
                        "time_unit": "s",
                        **r.output,
                    },
                    indent=2,
                    allow_nan=False,
                )
            )
        elif args.check or args.write:
            files = {
                **render(),
                **render_trials(),
                **render_tool(),
                **render_citations(),
                **render_pairs(),
                "waveform.svg": diagram(),
                "exhibits.js": exhibits(),
                **front_page_figures(),
            }
            if args.write:
                for name, text in files.items():
                    (HERE / name).write_text(text, encoding="utf-8")
            if changed := check_files(files):
                print("Changed or missing:", ", ".join(changed))
                return 1
            print(files["comparison.json"], end="")
            print(f"{len(files)} follow-up files match")
        else:
            print(example())
    except (ValueError, OSError, ArithmeticError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
