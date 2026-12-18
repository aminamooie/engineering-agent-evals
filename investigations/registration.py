"""Version the structured studies without changing their predecessors or reinterpreting pilot actions."""

from __future__ import annotations

import json
import re
from pathlib import Path

from followup import models
from recovery.paired import EFFORT, MODEL, OUTPUT, ROOT, hashed
from study1b import registration as earlier
from study1b.registration import sha

from engrecovery.contracts import Row

from . import paired
from .ledger import B65, B65_MAX, B65_PILOT, LIMITS, OWNER_MAX, POLICY, STAGES, STUDY_ID, SUITE, UNIT
from .trial import max_messages

HERE = Path(__file__).resolve().parent
INDEX = HERE / "registry.json"
ANCHOR = ROOT / "prereg/AMENDMENTS.md"
PREDECESSOR = "c5e89391c91c0abf3d6fb85978e4a057d61c03b8158c3a4942e8b6ac7e73ced4"
PAIRED = ("1a", "1b")


def inventory() -> Row:
    if HERE != ROOT / "investigations" or earlier.check() != PREDECESSOR:
        raise ValueError("earlier 1A or 1B registration changed")
    files = sorted(p for p in HERE.iterdir() if p != INDEX and p.is_file() and p.suffix in (".py", ".md", ".json", ".jsonl", ".csv"))
    return dict(
        protocol=SUITE,
        predecessor=PREDECESSOR,
        model=MODEL,
        effort=EFFORT,
        thinking="adaptive",
        output_limit=OUTPUT,
        output="native json_schema, strict local validation, no extraction",
        authority=POLICY,
        pilot_limits_usd={k: LIMITS[k] for k in PAIRED},
        ceiling_usd=OWNER_MAX / UNIT,
        allocation={
            s: {
                stage: dict(
                    messages_at_most=max_messages(s, stage),
                    ordered_sha256=hashed(paired.inventory(s, stage)),
                    units=len(paired.inventory(s, stage)),
                )
                for stage in STAGES
            }
            for s in PAIRED
        },
        files={str(p.relative_to(ROOT)): sha(p) for p in files},
    )


def encoded(data: Row) -> str:
    return json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"


def verify_index(index: Path, current: Row) -> str:
    name = str(index.relative_to(ROOT))
    anchors = re.findall(re.escape(name) + r" SHA-256 = ([0-9a-f]{64})", ANCHOR.read_text())
    digest = sha(index)
    if not anchors or anchors[-1] != digest or index.read_bytes() != encoded(current).encode():
        raise ValueError("registration changed for " + name)
    return digest


OPERATIONS = ROOT / "prereg/structured-65.json"
UPDATED = {"investigations/ledger.py", "investigations/registration.py", "investigations/README.md", "investigations/test_financing.py"}


def administrative_inventory() -> Row:
    """Bind a separate operational addendum to the stable study ID used by all existing receipts."""
    old = json.loads(INDEX.read_bytes())
    if verify_index(INDEX, old) != STUDY_ID:
        raise ValueError("unknown predecessor")
    new = inventory()
    before, after = old.pop("files"), new.pop("files")
    differences = {p for p in set(before) | set(after) if before.get(p) != after.get(p)}
    if differences != UPDATED or new != old:
        raise ValueError("the financing amendment cannot change the scientific protocol")
    return dict(
        amendment=65,
        original=STUDY_ID,
        applies=dict(study="1b", stage="main", pilot=B65_PILOT, policy=B65, cumulative_usd=B65_MAX / UNIT),
        files={name: after[name] for name in sorted(UPDATED)},
    )


def check(study: str) -> str:
    if study not in LIMITS:
        raise ValueError("unknown study")
    errors = models.registered()
    if errors:
        raise ValueError("prior study integrity check failed: " + " / ".join(errors))
    verify_index(OPERATIONS, administrative_inventory())
    prior = STUDY_ID
    if study == "2":
        from environments.registration import check_extension

        return check_extension(prior)
    return prior


def history(root: Path, archive: Path) -> Row:
    """Compare the original private exports and journals byte for byte, without opening a database."""
    history = json.loads((HERE / "originals.json").read_bytes())
    for folder, base in (("journals", root), ("evidence", archive)):
        for name, digest in history[folder].items():
            if sha(base / name) != digest:
                raise ValueError("original changed: " + name)
    return dict(verified=sum(len(history[x]) for x in ("journals", "evidence")), totals=history["totals"], source=history["commit"])
