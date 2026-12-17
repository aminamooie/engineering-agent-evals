"""Verify the prospective secondary measures independently of the frozen primary comparison."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from engrecovery.contracts import Row
from engrecovery.session import decode

from .paired import REGISTRY, ROOT, registered

HERE = Path(__file__).resolve().parent
INDEX = HERE / "diagnosis-registry.json"
PRIMARY = "267a53b6c782e6ef670c72167828a2554d7dbbb55a926fe34ad2506043c0d2df"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory() -> Row:
    if registered() != PRIMARY:
        raise ValueError("the primary protocol has changed")
    names = [
        "src/engjudgment/__init__.py",
        "src/engjudgment/diagnostic.py",
        "src/engjudgment/comparison.py",
        "recovery/DIAGNOSIS.md",
        "recovery/diagnosis.py",
        "recovery/scorecard.py",
        "recovery/test_diagnosis.py",
        "recovery/test_scorecard.py",
    ]
    return dict(schema=1, primary=PRIMARY, primary_file_sha256=sha(REGISTRY), files={k: sha(ROOT / k) for k in names})


def check() -> str:
    signature = sha(INDEX)
    text = (ROOT / "prereg/AMENDMENTS.md").read_text()
    hashes = re.findall(r"recovery/diagnosis-registry.json SHA-256 = ([a-f0-9]{64})", text)
    if not hashes or hashes[-1] != signature:
        raise ValueError("the secondary registry differs from the amendment")
    if inventory() != decode(INDEX.read_text()):
        raise ValueError("the secondary measures or tests changed")
    return signature


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("check", "inventory"))
    args = p.parse_args()
    try:
        if args.action == "inventory":
            print(json.dumps(inventory(), indent=2, sort_keys=True))
        else:
            print("Primary and secondary registrations match", check())
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
