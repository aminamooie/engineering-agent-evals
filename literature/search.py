"""Collect public bibliographic metadata. No API keys, model calls or full texts."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

PLAN = json.loads((Path(__file__).parent / "queries.json").read_text())
Row = dict[str, Any]


def query(name: str, engine: str) -> str:
    conjunction, union = (" AND ", " OR ") if engine == "oa" else (" + ", " | ")
    return conjunction.join("(" + union.join('"' + term + '"' for term in PLAN["groups"][g]) + ")" for g in PLAN["queries"][name])


def build(engine: str, q: str, cursor: str) -> str:
    start, end = PLAN["start"], PLAN["cutoff"]
    if engine == "oa":
        base = "https://api.openalex.org/works"
        opts = {
            "search.title_and_abstract": query(q, engine),
            "filter": f"from_publication_date:{start},to_publication_date:{end}",
            "select": "id,title,doi,publication_date,primary_location,abstract_inverted_index,ids,open_access,authorships",
            "per_page": "100",
            **({"page": cursor} if cursor else {"cursor": "*"}),
        }
    else:
        base = "https://api.semanticscholar.org/graph/v1/paper/search/bulk"
        opts = {
            "query": query(q, engine),
            "year": start[:4] + "-" + end[:4],
            "fields": "title,abstract,externalIds,publicationDate,year,authors,url,openAccessPdf",
        }
        if cursor:
            opts["token"] = cursor
    return base + "?" + urlencode(opts)


def fetch(folder: Path, key: str, url: str) -> Row:
    p = folder / (key + ".json")
    if p.exists():
        return json.loads(p.read_bytes())
    for delay in (2, 15, 45):
        time.sleep(delay)
        stamp = datetime.now(UTC).isoformat()
        request = subprocess.run(
            ["curl", "-sSL", "--compressed", "-A", "Engineering-evidence-review/1.0", "--max-time", "95", "-w", "\n%{http_code}", url],
            capture_output=True,
        )
        data, _, status = request.stdout.rpartition(b"\n")
        log = dict(
            key=key,
            at=stamp,
            url=url,
            code=status.decode(errors="ignore"),
            rc=request.returncode,
            sha256=hashlib.sha256(data).hexdigest(),
            size=len(data),
        )
        with (folder / "requests.jsonl").open("a") as f:
            f.write(json.dumps(log) + "\n")
        if status == b"200" and request.returncode == 0:
            try:
                obj = json.loads(data)
            except ValueError:
                continue
            if isinstance(obj, dict) and ("results" in obj or "data" in obj):
                p.write_bytes(data)
                return obj
        print(key, status, request.returncode, data[:180], flush=True)
        if status in (b"400", b"401", b"403"):
            break
    return {}


def collect(folder: Path) -> None:
    folder.mkdir(exist_ok=True, parents=True)
    for q in PLAN["queries"]:
        for engine in ("ss", "oa"):
            page, count, cursor = 0, 0, ""
            while True:
                key = f"{engine}-{q}-{page:03}"
                obj = fetch(folder, key, build(engine, q, cursor))
                if not obj:
                    print(key, "incomplete", flush=True)
                    break
                records = obj["results" if engine == "oa" else "data"]
                meta = obj.get("meta", {})
                expected = meta.get("count", obj.get("total"))
                count += len(records)
                print(key, len(records), count, expected, flush=True)
                nex = str(page + 2) if engine == "oa" else obj.get("token")
                if not records or not nex or nex == cursor or (engine == "oa" and count >= expected):
                    break
                cursor = nex
                page += 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    collect(ap.parse_args().folder)
