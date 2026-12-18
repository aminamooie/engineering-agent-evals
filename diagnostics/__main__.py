"""Compare recommendations using only measurements a participant can see."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from typing import Any

from environments.cases import problems
from environments.experiment import initial
from environments.physics import advise, physical

from .advice import suggest
from .convergence import diagnose

Row = dict[str, Any]


def example(name: str) -> Row:
    """Reconstruct one public handoff, excluding its grade, hidden transfer input and expected answer."""
    q = next((p for p in problems("main") if p.condition == name), None)
    if q is None:
        raise ValueError("unknown example")
    return dict(domain=q.domain, physical=physical(q.domain, q.case().inputs), measurement=initial(q)["measurement"])


def review(row: Row) -> Row:
    if not isinstance(row, dict) or set(row) != {"domain", "physical", "measurement"}:
        raise ValueError("expected domain, physical and measurement only")
    if not isinstance(row["physical"], dict) or not isinstance(row["measurement"], dict):
        raise ValueError("physical and measurement must be objects")
    readings = row["measurement"].get("readings")
    if not isinstance(readings, dict) or set(readings) != {"primary", "check"}:
        raise ValueError("expected readings on exactly two grids")
    args = (row["domain"], row["physical"], row["measurement"])
    revised = suggest(*args)
    return dict(
        original=advise(*args),
        revised=asdict(revised),
        current=asdict(diagnose(row["physical"], row["measurement"]) if row["domain"] == "flow" else revised),
        reminder="Recheck the measurements after each change. A quiet check cannot certify a calculation.",
    )


def unique(pairs: list[tuple[str, Any]]) -> Row:
    if len(pairs) != len(dict(pairs)):
        raise ValueError("duplicate JSON key")
    return dict(pairs)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--example", choices=("coarse", "misplaced", "short", "oscillation"))
    inputs.add_argument("--stdin", action="store_true", help="Read one visible measurement record from standard input.")
    parser.add_argument("--show-input", action="store_true", help="Emit the input for reuse instead of the comparison.")
    args = parser.parse_args()
    try:
        if args.example:
            row = example(args.example)
        else:
            raw = sys.stdin.buffer.read(65537)
            if len(raw) > 65536:
                raise ValueError("expected a measurement summary of at most 64 KiB")
            row = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        comparison = review(row)
        print(json.dumps(row if args.show_input else comparison, allow_nan=False, indent=2))
    except (TypeError, ValueError, RecursionError) as err:
        print("Invalid measurement.", str(err), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
