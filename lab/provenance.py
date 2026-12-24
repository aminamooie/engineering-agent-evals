"""Check amendments 1 through 74 and the original evidence in a plain source checkout.

No reference to a local Git object store is needed. Digests detect changes
relative to this release. They do not authenticate the original experiments.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from . import revisions
from .lessons import ROOT, require

SOURCE = "d6202600ab17dda3c69c4cfb96cf6f572f48be9f62115eab1f75c4d4011ae7bb"
CURRENT_RESULTS = "541fc3e4f45d227e100c68892bccebafba959b725e8242d3b49efc4004273f91"
ORIGINAL_PAYLOAD = "fac059172365752b868a123d5bbf191876e757baf6c42706b553bd0fe15a79a4"
MENU = "170568dd5512f6beb43de3dd960a85c0a59ed6b79ccf3624ad10fd7d32188560"
LOG = "prereg/AMENDMENTS.md"
FREEZE = "prereg/FREEZE.json"
PAGES = {"README.md", "index.html", "Engineering-judgment.pdf"}
UPDATED = {LOG, "README.md", ".github/workflows/ci.yml"}
ARCHIVE = {
    "README.md": "README.md.txt",
    ".github/workflows/ci.yml": "ci.yml.txt",
    FREEZE: "FREEZE.json",
    "results/SHA256SUMS": "results.sha256",
}
REPLACED = {*ARCHIVE, LOG, "extension/README.md", *("results/" + name for name in PAGES)}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def manifest(data: bytes, digest: str) -> dict[str, str]:
    """Check the inventory before using any of its paths."""
    require(sha(data) == digest, "changed manifest")
    rows = {}
    for line in data.decode("utf-8").splitlines():
        value, name = line.split("  ")
        require(re.fullmatch(r"[0-9a-f]{64}", value) and name not in rows, "invalid digest or duplicate path")
        require(Path(name).parts and not Path(name).is_absolute() and ".." not in Path(name).parts, "invalid path")
        rows[name] = value
    return rows


def frozen(old: bytes, new: bytes, actual: dict[str, str]) -> None:
    previous, current = json.loads(old), json.loads(new)
    a, b = previous.pop("sha256"), current.pop("sha256")
    require(current == previous and len(a) == 202 and a.keys() == b.keys(), "freeze coverage")
    require({k for k in a if a[k] != b[k]} == UPDATED, "unexpected change to a registered digest")
    for name, expected in b.items():
        require(actual[name] == expected, "frozen file changed: " + name)


def check_log(log: bytes, digest: str) -> None:
    earlier, divider, addition = log.partition(b"\n## 75. ")
    require(divider and sha(earlier) == digest, "earlier amendment changed")
    require(SOURCE.encode() in addition and CURRENT_RESULTS.encode() in addition, "missing release digests")


def check_payload(html: bytes) -> None:
    data = re.findall(rb'<script type="application/json" id="payload">(.*?)</script>', html, re.S)
    require(len(data) == 1 and sha(data[0]) == ORIGINAL_PAYLOAD, "case explorer evidence changed")


def check_results(earlier: dict[str, str], current: dict[str, str], actual: dict[str, str]) -> None:
    require(len(earlier) == 19 and earlier.keys() == current.keys(), "results coverage")
    require({k for k, v in current.items() if earlier[k] != v} == PAGES, "unexpected change in results")
    for name, digest in current.items():
        require(actual["results/" + name] == digest, "results file changed: " + name)


def verify(root: Path = ROOT) -> int:
    archive = root / "prereg/after-74"
    source = manifest((archive / "source.sha256").read_bytes(), SOURCE)
    require(len(source) == 1180 and REPLACED.issubset(source), "experimental source coverage")
    actual: dict[str, str] = {}
    objects = {}
    for name, expected in source.items():
        path = root / name
        require(path.is_file() and not path.is_symlink(), "missing or linked source: " + name)
        data = path.read_bytes()
        actual[name] = sha(data)
        if name not in REPLACED:
            require(actual[name] == expected, "original evidence or code changed: " + name)
            objects[name] = revisions.object_id("blob", data)
    for before, copy in ARCHIVE.items():
        data = (archive / copy).read_bytes()
        require(sha(data) == source[before], "archive differs: " + copy)
        objects[before] = revisions.object_id("blob", data)
    log = (root / LOG).read_bytes()
    check_log(log, source[LOG])
    objects[LOG] = revisions.object_id("blob", log.partition(b"\n## 75. ")[0])
    revisions.verify(objects, archive)
    frozen((archive / "FREEZE.json").read_bytes(), (root / FREEZE).read_bytes(), actual)
    check_payload((root / "results/index.html").read_bytes())
    check_results(
        manifest((archive / "results.sha256").read_bytes(), source["results/SHA256SUMS"]),
        manifest((root / "results/SHA256SUMS").read_bytes(), CURRENT_RESULTS),
        actual,
    )
    require(sha((root / "lab/data/interventions.csv").read_bytes()) == MENU, "action menu changed")
    return len(source) - len(REPLACED)


if __name__ == "__main__":
    print(f"{verify()} original files match byte for byte. Verified all 202 frozen paths, the explorer data and seven historical Git IDs.")
