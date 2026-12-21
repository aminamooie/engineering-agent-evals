"""Normalize public metadata and retain every search route. Full abstracts stay in local working files."""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any
from urllib.parse import unquote

H = Path(__file__).parent
Row = dict[str, Any]


def norm(text: str) -> str:
    return re.sub("[^a-z0-9]", "", unicodedata.normalize("NFKD", text.lower()))


def parse(item: Row, source: str) -> Row:
    if source == "oa":
        inv = item.get("abstract_inverted_index") or {}
        pairs = sorted((k, w) for w, ix in inv.items() for k in ix)
        a = " ".join(t[1] for t in pairs)
        authors = item.get("authorships") or [{}]
        au = (authors[0].get("author") or {}).get("display_name", "")
        doi = item.get("doi") or ""
        href = (item.get("primary_location") or {}).get("landing_page_url") or item["id"]
        day = item["publication_date"]
        sid = item["id"]
        arxiv = ""
    elif source == "ss":
        ids = item.get("externalIds") or {}
        a = item.get("abstract") or ""
        au = (item.get("authors") or [{}])[0].get("name", "")
        doi = ids.get("DOI") or ""
        href = sid = item["url"]
        arxiv = ids.get("ArXiv") or ""
        day = item.get("publicationDate") or str(item.get("year") or "")
    else:
        a = item.get("abstract") or ""
        au = item.get("author", "")
        doi = ""
        arxiv = item["arxiv"]
        href = sid = "https://arxiv.org/abs/" + arxiv
        day = item.get("date", "")
    doi = unquote(doi).lower().removeprefix("https://doi.org/")
    m = re.search(r"(?:arxiv[.:]|arxiv.org/(?:abs|pdf)/)(\d{4}\.\d{4,5})", doi + " " + href.lower())
    arxiv = m[1] if m else re.sub(r"v[0-9]+$", "", arxiv)
    return dict(
        title=" ".join((item["title"] or "").split()),
        author=au or "",
        date=day,
        abstract=" ".join(a.split()),
        doi=doi,
        arxiv=arxiv,
        source_id=sid,
        href=href,
    )


def raw(folder: Path) -> list[Row]:
    items = []
    for file in sorted(folder.glob("??-Q?-???.json")):
        src, q, p = file.stem.split("-")
        data = json.loads(file.read_bytes())
        for rank, v in enumerate(data["results" if src == "oa" else "data"], 1):
            items.append(parse(v, src) | dict(source=src, query=q, page=int(p) + 1, rank=rank))
    lookup = json.loads((folder / "arxiv.json").read_text()) if (folder / "arxiv.json").exists() else {}
    supplement = json.loads((H / "supplement.json").read_text())
    for r in supplement:
        entry = lookup.get(r["arxiv"], r)
        items.append(parse(entry, "arxiv") | dict(source="literature", query=r["query"], rank=r["rank"], page=1))
    for i, arx in enumerate(json.loads((H / "queries.json").read_text())["prior"], 1):
        entry = lookup.get(arx, {"arxiv": arx, "title": arx})
        items.append(parse(entry, "prior") | dict(source="prior", query="prior", page=1, rank=i))
    return items


def collect(items: list[Row]) -> list[Row]:
    linked: dict[tuple[str, str], int] = {}
    parent = list(range(len(items)))

    def root(k: int) -> int:
        while parent[k] != k:
            k = parent[k]
        return k

    for i, r in enumerate(items):
        for field in ("arxiv", "doi", "source_id", "title"):
            key = norm(r[field]) if field == "title" else r[field]
            if key:
                other = linked.setdefault((field, key), i)
                x, y = root(other), root(i)
                parent[max(x, y)] = min(x, y)
    groups: dict[int, list[Row]] = {}
    for i, r in enumerate(items):
        groups.setdefault(root(i), []).append(r)
    records = []
    for k, rows in enumerate(groups.values(), 1):
        name = f"R{k:04}"
        for r in rows:
            r["record"] = name

        def union(field: str, rows: list[Row] = rows) -> list[str]:
            return sorted({r[field] for r in rows if r[field]})

        titles = union("title")
        arx = union("arxiv")
        doi = sorted(d for d in union("doi") if "10.48550/arxiv" not in d)
        url = "https://arxiv.org/abs/" + arx[0] if arx else "https://doi.org/" + doi[0] if doi else rows[0]["href"]
        records.append(
            dict(
                record=name,
                title=max(titles, key=len) if titles else "Unknown",
                titles=titles,
                author=next(iter(union("author")), ""),
                date=next(iter(union("date")), ""),
                arxiv=" ".join(arx),
                doi=" ".join(doi),
                url=url,
                abstract=max(union("abstract"), key=len, default=""),
                sources=" ".join(union("source")),
                routes=len(rows),
            )
        )
    return records


def table(path: Path, rows: list[Row]) -> None:
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def write(folder: Path, delivery: Path) -> None:
    values = raw(folder)
    entries = collect(values)
    table(
        delivery / "routes.csv",
        [{k: r[k] for k in ("record", "source", "query", "page", "rank", "source_id", "title", "arxiv", "doi")} for r in values],
    )
    table(delivery / "candidates.csv", [{k: v for k, v in r.items() if k not in ("titles", "abstract")} for r in entries])
    (folder / "screen.json").write_text(json.dumps(entries, ensure_ascii=False))
    print(len(values), "retrieved,", len(entries), "candidates,", sum(not r["abstract"] for r in entries), "without an abstract")
    for x in entries:
        if len(x["titles"]) > 1 and len({norm(k) for k in x["titles"]}) > 1:
            print("Check merged", x["record"], [k[:60] for k in x["titles"]])
    for a, b in itertools.combinations(entries, 2):
        p, q = norm(a["title"]), norm(b["title"])
        if len(p) > 18 and len(q) > 18 and (p[:16] == q[:16] or p[-16:] == q[-16:]) and SequenceMatcher(None, p, q).ratio() > 0.61:
            print("Check near", a["record"], b["record"], p[:42], q[:42])
    print("index", hashlib.sha256((delivery / "candidates.csv").read_bytes()).hexdigest())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    write(args.folder, args.out)
