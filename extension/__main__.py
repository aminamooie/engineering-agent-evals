"""Offline entry point. Only reads the data bundled beside this file."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from . import audit, curves, effects, models, openings
from .curves import Row, require
from .models import DATA, TRIAL

HOME = Path(__file__).parent


def verify_files() -> int:
    manifest = HOME / "data.sha256"
    listed = {}
    for line in manifest.read_text().splitlines():
        h, path = line.split("  ", 1)
        require(path.startswith("data/") and Path(path).name == path[5:] and path not in listed, "unsafe or duplicate data name")
        listed[path] = h
    actual = {"data/" + p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in DATA.iterdir() if p.is_file()}
    require(actual == listed, "data do not match manifest")
    return len(actual)


def stage(name: str, rows: list[TRIAL]) -> Row:
    offline = curves.audit(DATA / f"2c-{name}-curves.json.gz", rows)
    stats = effects.summary(rows, name == "main")
    return dict(
        physics=offline,
        prompts=openings.replay(name, rows),
        statistics=stats,
        cost_usd=sum(int(r["cost_nano"]) for r in rows) / 1e9,
        requests=sum(int(r["turns"]) for r in rows),
        timed=sum(int(r["elapsed_ok"]) for r in rows),
        programs=sum(int(r["program_executed"]) for r in rows),
    )


def run() -> Row:
    count = verify_files()
    pilot = audit.verify("pilot")
    main = audit.verify("main")
    require(not ({r["system"] for r in pilot} & {r["system"] for r in main}), "overlapping pilot")
    return {"verified_files": count, "2c_pilot": stage("pilot", pilot), "2c_main": stage("main", main), "model_family": models.summarize()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="Show all table, timing and inference details")
    args = ap.parse_args()
    result = run()
    if args.json:
        print(json.dumps(result, indent=2, allow_nan=False))
        return
    print(f"Verified {result['verified_files']} data files.")
    for key in ("2c_pilot", "2c_main"):
        part = result[key]
        print(key, part["physics"]["pairs"], "unique pairs of numerical grids.", part["requests"], "API responses.")
    s = result["2c_main"]["statistics"]
    print("Opus primary sessions by condition")
    for arm, r in s["combined"]["arms"].items():
        latency = r["times"]["phases"]["decision"]
        print(f"{arm:16} {r['complete']}/{r['n']} complete, median {latency['p50']:.2f} s, USD {r['cost_usd']:.4f}")
    test = s["inference"]
    print(f"Mean advice effect {test['advice_difference_points']:+g} points. Two-sided p = {test['two_sided_p']:.8g}.")
    print("Matched heat-transfer trials")
    for name, x in result["model_family"]["models"].items():
        print(f"{name:16} {x['registered']}/{x['runs']} registered, {x['strict']} with additional checks, USD {x['cost_usd']:.5f}")
    for name, x in result["model_family"]["vs_opus"].items():
        print(f"{name:16} vs Opus  +{x['wins']}/-{x['losses']}, {x['ties']} ties, Holm p = {x['holm']:.8g}.")


if __name__ == "__main__":
    main()
