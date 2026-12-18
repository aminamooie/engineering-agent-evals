"""Verify the prospective 1B protocol alongside the independently registered 1A study."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from recovery import diagnosis
from recovery.paired import EFFORT, MODEL, OUTPUT, ROOT, hashed

import engevals
import engjudgment
import engrecovery
from engevals import runner
from engrecovery.contracts import Row

from .account import PILOT_CAP, TOTAL_CAP
from .cases import SCHEMA, STAGES, max_requests, schedule
from .protocol import TOLERANCE

HERE = Path(__file__).resolve().parent
INDEX = HERE / "registry.json"
ANCHOR = ROOT / "prereg/AMENDMENTS.md"
EARLIER = "c99bda25e164349d6ca33ed43d7912d3e2721ff57939c56a167a080d309e1cae"


def sha(path: Path) -> str:
    if path.is_symlink():
        raise ValueError("a registered file was redirected")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory() -> Row:
    if HERE != ROOT / "study1b" or any(
        Path(package.__file__ or "").resolve().parent != ROOT / "src" / package.__name__ for package in (engrecovery, engjudgment, engevals)
    ):
        raise ValueError("run from the registered checkout with its own src on PYTHONPATH")
    if diagnosis.check() != EARLIER:
        raise ValueError("the prior recovery or diagnosis study differs")
    files = [
        ROOT / "recovery/reference_check.py",
        ROOT / "recovery/diagnosis-registry.json",
        *sorted((ROOT / "src/engjudgment").glob("*.py")),
        *sorted(
            p
            for p in HERE.iterdir()
            if p != INDEX and p.is_file() and p.suffix in (".py", ".md", ".json", ".jsonl", ".csv", ".in", ".html", ".svg", ".pdf")
        ),
    ]
    return dict(
        schema=SCHEMA,
        earlier=EARLIER,
        participant=dict(model=MODEL, effort=EFFORT, thinking="adaptive", max_output=OUTPUT),
        price=dict(usd_per_million=runner.PRICE, geo_factor=runner.GEO_FACTOR, count_margin=runner.COUNT_MARGIN),
        limits_usd=dict(pilot=PILOT_CAP, cumulative=TOTAL_CAP),
        witness_absolute_tolerance=TOLERANCE,
        allocation={
            k: dict(
                ordered_spec_sha256=hashed([t.spec() for t in schedule(k)]),
                max_messages=max_requests(k),
                systems=len(schedule(k)) // 3,
                versions=len(schedule(k)),
            )
            for k in STAGES
        },
        files={p.relative_to(ROOT).as_posix(): sha(p) for p in files},
    )


def inventory_text() -> str:
    return json.dumps(inventory(), indent=2, sort_keys=True, allow_nan=False) + "\n"


def check() -> str:
    digest = sha(INDEX)
    anchors = re.findall(r"study1b/registry.json SHA-256 = ([0-9a-f]{64})", ANCHOR.read_text())
    if not anchors or anchors[-1] != digest:
        raise ValueError("the 1B registration differs from the dated amendment")
    if INDEX.read_bytes() != inventory_text().encode():
        raise ValueError("the registered 1B code, cases, controls, or schedule changed")
    return digest
