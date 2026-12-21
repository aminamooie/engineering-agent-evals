"""Reconstruct seven historical Git IDs in a checkout or source ZIP.

Git orders directories as if their names ended in '/'. All historical files here
are ordinary, non-executable files. The receipt gives the IDs of four replaced
documents, never their contents. Use SHA-1 only to reproduce Git's object names.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

from .lessons import require

BASE = "cd14994eca72d8785fb797045c0d1820ed6b1ad4"
SOURCE = "22716baa3600c84e32f9a3d7b4163710fa857e2c"
RECEIPT = "6b30eb769bb0163c376802cc8d3e27acd136585f4d5b05458910e882470abba9"
DOCUMENTS = {"extension/README.md", "results/README.md", "results/index.html", "results/Engineering-judgment.pdf"}


def object_id(kind: str, data: bytes) -> str:
    return hashlib.sha1(f"{kind} {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()


def tree_id(entries: dict[str, str]) -> str:
    """Recreate the directory objects from a flat set of source file IDs."""
    items = {}
    children: dict[str, dict[str, str]] = defaultdict(dict)
    for name, oid in entries.items():
        top, slash, rest = name.partition("/")
        require(top not in {"", ".", ".."} and "\0" not in top, "invalid source path")
        require(re.fullmatch("[a-f0-9]{40}", oid), "invalid Git object name")
        if slash:
            children[top][rest] = oid
        else:
            items[top] = b"100644 " + top.encode() + b"\0" + bytes.fromhex(oid)
    for top, part in children.items():
        require(top not in items, "file conflicts with directory")
        items[top + "/"] = b"40000 " + top.encode() + b"\0" + bytes.fromhex(tree_id(part))
    return object_id("tree", b"".join(items[k] for k in sorted(items)))


def reconstruct(entries: dict[str, str], record: dict) -> list[str]:
    """Verify each commit and move backwards to the tree immediately before the export."""
    steps = record["history"]
    require(len(steps) == 7 and steps[-1]["id"] == SOURCE, "source history range")
    require(set(record["presentation"]) == DOCUMENTS and entries.keys().isdisjoint(DOCUMENTS), "excluded presentation files")
    current = entries | record["presentation"]
    parents = [BASE] + [step["id"] for step in steps[:-1]]
    verified = []
    for step, parent in reversed(list(zip(steps, parents, strict=True))):
        message = f"tree {tree_id(current)}\nparent {parent}\nauthor {step['author']}\ncommitter {step['committer']}\n\n{step['message']}"
        commit = object_id("commit", message.encode())
        require(commit == step["id"], "source history mismatch at " + step["id"])
        verified.append(commit)
        for name in step["added"]:
            require(name in current, "unrecorded addition")
            del current[name]
        require(step["previous"].keys() <= current.keys(), "unrecorded edit")
        current.update(step["previous"])
    require(tree_id(current) == record["before"], "original parent tree")
    return verified[::-1]


def verify(entries: dict[str, str], archive: Path) -> list[str]:
    data = (archive / "revisions.json").read_bytes()
    require(hashlib.sha256(data).hexdigest() == RECEIPT, "source history receipt changed")
    return reconstruct(entries, json.loads(data))
