"""Build the standalone, searchable review. Only render the small Markdown subset used in these two reports."""

from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

from .check import BASE, check, rows


def inline(text: str) -> str:
    safe = html.escape(text)
    safe = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", safe)
    safe = re.sub(r"\x60([^\x60]+)\x60", r"<code>\1</code>", safe)

    def link(m: re.Match[str]) -> str:
        title, address = m.groups()
        if not address.startswith(("https://", "../")) and not re.fullmatch(r"[\w.\-]+", address):
            raise ValueError(address)
        return f'<a href="{address}" target="_blank" rel="noopener noreferrer">{title}</a>'

    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, safe)


def report(name: str) -> str:
    out = []
    for block in (BASE / name).read_text().strip().split("\n\n"):
        lines = block.splitlines()
        if block.startswith("|"):

            def line(s: str, t: str) -> str:
                return "<tr>" + "".join(f"<{t}>" + inline(cell.strip()) + f"</{t}>" for cell in s.strip("|").split("|")) + "</tr>"

            out.append(
                '<div class="scroll"><table><thead>'
                + line(lines[0], "th")
                + "</thead><tbody>"
                + "".join(line(s, "td") for s in lines[2:])
                + "</tbody></table></div>"
            )
        elif block.startswith("#"):
            n = len(block.split()[0])
            out.append(f"<h{n + 1}>" + inline(block.strip("# ")) + f"</h{n + 1}>")
        elif block.startswith("* "):
            out.append("<ul>" + "".join("<li>" + inline(s[2:]) + "</li>" for s in lines) + "</ul>")
        else:
            out.append("<p>" + inline(block) + "</p>")
    return "\n".join(out)


def page() -> str:
    check()
    records = rows("records")
    data = json.dumps(records, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    shell = (BASE / "library.html.in").read_text()
    return shell.replace("@@REVIEW@@", report("README.md")).replace("@@METHODS@@", report("methods.md")).replace("@@RECORDS@@", data)


def render(path: Path, verify: bool = False) -> None:
    result = page()
    if verify:
        if path.read_text() != result:
            raise ValueError("review browser does not match the study map")
    else:
        path.write_text(result)
    print("Review browser", len(result), "characters")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    render(BASE / "index.html", ap.parse_args().check)
