"""Reconstruct screening arithmetic and links, without fetching or copying manuscripts."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from . import deduplicate, search

BASE = Path(__file__).resolve().parent
CODES = tuple("RMTVQDLU")
FEATURES = ("reference", "existing", "control", "restraint", "one_change", "advice", "workflow", "time")
INCLUDE = ("Core", "Adjacent")
Entry = dict[str, str]


def rows(name: str) -> list[Entry]:
    with (BASE / (name + ".csv")).open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))


def require(ok: Any, why: str) -> None:
    if not ok:
        raise ValueError(why)


def routes(raw: list[Entry], pages: list[Entry]) -> None:
    # Reapply DOI, accession, stable ID and normalized-title unions to the frozen route metadata.
    rebuilt: list[dict[str, Any]] = [dict(x, href=x["source_id"], abstract="", author="", date="") for x in raw]
    groups = deduplicate.collect(rebuilt)
    require(len(groups) == 704 and all(x["record"] == y["record"] for x, y in zip(raw, rebuilt, strict=True)), "deduplication mismatch")
    require(len({(x["source"], x["query"], x["page"], x["rank"]) for x in raw}) == len(raw), "duplicate page position")
    n = Counter((x["source"], x["query"], int(x["page"])) for x in raw)
    taken = set()
    for page in pages:
        src, q, num = page["page"].split("-")
        decoded = parse_qs(urlsplit(page["url"]).query)
        key = "query" if src == "ss" else "search.title_and_abstract"
        require(decoded[key] == [search.query(q, src)], "search plan mismatch")
        require(page["utc"][:10] == search.PLAN["cutoff"], "date")
        if page["http"] != "200":
            require(page["http"] == "401" and page["delivery"] == "cursor declined", "unresolved retrieval failure")
            continue
        slot = (src, q, int(num) + 1)
        require(slot not in taken and int(page["returned"]) == n[slot], "response count")
        taken.add(slot)
    require(taken == {k for k in n if k[0] in ("oa", "ss")}, "missing page")
    supplement = json.loads((BASE / "supplement.json").read_text())
    rank = {(x["query"], int(x["rank"])): x["arxiv"] for x in raw if x["source"] == "literature"}
    require(rank == {(x["query"], x["rank"]): x["arxiv"] for x in supplement}, "rank list")
    require({k for k, v in rank} == search.PLAN["web_literature"].keys(), "literature coverage")
    require([x["arxiv"] for x in raw if x["source"] == "prior"] == search.PLAN["prior"], "prior list")


def chart(data: list[Entry], found: set[str], links: list[Entry]) -> dict[str, Any]:
    all_ids = {r["record"] for r in data}
    extra = {x["record"] for x in links if x["already_screened"] == "0"}
    require(len(all_ids) == len(data) and not (found & extra) and all_ids == found | extra, "candidate set")
    require(len({x["referral"] for x in links}) == len(links), "duplicate referral")
    for x in links:
        require(x["origin"] in all_ids and x["record"] in all_ids, "referral identity")
        require((x["record"] in found) == (x["already_screened"] == "1"), "duplicate citation")
    for r in data:
        included = r["decision"] in INCLUDE
        assessed = r["chart"] == "1"
        require(bool(r["finding"] and r["location"]) == assessed, "missing decision rationale")
        require(not included or assessed, "included without chart")
        require(r["decision"] in (*INCLUDE, *CODES) and bool(r["reason"]), "screen decision")
        require("2018" <= r["date"] <= search.PLAN["cutoff"] and bool(r["title"]), "time window")
        require(urlsplit(r["url"]).scheme in ("https", "http") and bool(urlsplit(r["url"]).hostname), "source link")
        require((r["companion_of"] in all_ids) == (r["decision"] == "D"), "duplicate target")
        require(all(r[x] in (("", "+") if included else ("",)) for x in FEATURES), "feature labels")
        require(r["first_screen"] != "F" or assessed, "unresolved primary report")
    work = [r for r in data if r["chart"] == "1"]
    selected = [r for r in work if r["decision"] in INCLUDE]
    return dict(
        candidates=len(data),
        rechecked=sum(bool(r["revisit"]) for r in data),
        screened_out=dict(Counter(r["decision"] for r in data if r["chart"] == "0")),
        assessed=len(work),
        decisions=dict(Counter(r["decision"] for r in work)),
        included=len(selected),
        access=dict(Counter(r["access"] for r in selected)),
        features={g: {k: sum(r[k] == "+" for r in selected if r["decision"] == g) for k in FEATURES} for g in INCLUDE},
    )


def verify() -> dict[str, Any]:
    raw = rows("routes")
    pages = rows("requests")
    data = rows("records")
    links = rows("referrals")
    routes(raw, pages)
    result = chart(data, {r["record"] for r in raw}, links)
    result.update(
        retrieved=dict(Counter(r["source"] for r in raw)),
        attempts=len(pages),
        referrals=len(links),
        duplicates=sum(int(r["already_screened"]) for r in links),
    )
    return result


def check() -> dict[str, Any]:
    for line in (BASE / "map.sha256").read_text().splitlines():
        expected, name = line.split("  ", 1)
        require(name == Path(name).name and hashlib.sha256((BASE / name).read_bytes()).hexdigest() == expected, "different file " + name)
    out = verify()
    require(out == json.loads((BASE / "flow.json").read_text()), "flow changed")
    return out


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
