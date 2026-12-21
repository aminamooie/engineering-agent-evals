"""Rebuild the self-contained results explorer. Plotted curves are rounded for display only."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from . import context, inspect_data
from .__main__ import run
from .models import read

BASE = Path(__file__).resolve().parent


def clean(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items() if k != "max_deviation"}
    if isinstance(obj, list):
        return [clean(k) for k in obj]
    if isinstance(obj, float):
        return float(format(obj, ".12g"))
    return obj


def build(destination: Path, verify: bool = False) -> None:
    data = inspect_data.dataset(run())
    data["context"] = context.supplemental(read("2c-main-sessions.csv"), read("2c-main-messages.csv"))
    values = json.dumps(clean(data), separators=(",", ":"), ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    shell = (BASE / "dashboard.html.in").read_text()
    out = shell.replace("@@RESULTS@@", values)
    if verify:
        if destination.read_text() != out:
            raise ValueError("rebuild extension/index.html")
    else:
        destination.write_text(out)
    print("Results browser", len(out), "characters")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    build(BASE / "index.html", ap.parse_args().check)
