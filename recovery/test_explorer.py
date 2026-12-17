"""Guard against a polished example quietly diverging from the benchmark."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from xml.etree import ElementTree

import pytest

from engrecovery import Session, cases
from engrecovery.cases import worked_example
from engrecovery.session import canonical

from .explorer import HERE

PAGE = (HERE / "index.html").read_text()
DATA = json.loads(PAGE.split('id="observations" type="application/json">', 1)[1].split("</script>", 1)[0])


def test_browser_exposes_only_demo_states_and_every_practice_call_starts_identically():
    samples = [worked_example(), *cases()]
    assert [s["key"] for s in DATA["labs"]] == [s.key for s in samples]
    assert len(samples) == 17 and len(DATA["archive"]) == 160
    for sample, saved in zip(samples, DATA["labs"], strict=True):
        initial = saved["nodes"][saved["start"]]
        for side in ("plain", "advice"):
            observed = Session(sample, side).observation()["calls"][0]
            assert canonical(observed) == initial["call"][side]
        for row in saved["nodes"].values():
            visible = json.loads(row["call"]["plain"])
            offered = json.loads(row["call"]["advice"])
            if visible["status"] == "ok":
                offered["advice"] = []
            assert visible == offered
            assert set(row["next"].values()) <= saved["nodes"].keys()
            assert bool(row["next"]) == (visible["call"] < 3)


def test_summary_counts_distinguish_retrospective_flags_from_a_change_of_action():
    history = DATA["archive"]
    assert sum(r["replaced"] for r in history) == 35
    assert sum(r["shape"] or r["window"] for r in history) == 3
    assert not {r["key"] for r in history if r["shape"]} & {r["key"] for r in history if r["window"]}
    assert len(DATA["development"]["advice_only"]) == 13
    assert len(DATA["development"]["advice_wins_that_corrected_decision"]) == 2
    assert DATA["development"]["plain_only"] == []
    by_domain = DATA["development"]["by_domain"]
    for rule, expected in [("routine", (51, 32, 0)), ("advised", (64, 52, 7)), ("thorough", (64, 112, 59))]:
        assert tuple(sum(domain[rule][col] for domain in by_domain.values()) for col in ("success", "retries", "unnecessary")) == expected
    assert [DATA["transfer"][key]["usable"] for key in ("original", "shape", "full_rise")] == [34, 36, 37]


def test_temperature_examples_are_actual_citations():
    source = {r["run"]: r for r in csv.DictReader((HERE / "history.csv").read_text().splitlines())}
    for report in DATA["heat"]["rows"]:
        row = source[report["key"]]
        assert report["pair"] == [row["confirmation"], row["refinement"]]
        assert report["observed"] == pytest.approx(1000 * float(row["observed_s"]))
        assert report["points"][-1][0] == pytest.approx(1000 * float(row["end_s"]))


def test_color_and_size_variants_are_valid_svg_named_by_the_readme():
    images = list(HERE.glob("overview*.svg"))
    assert len(images) == 4
    readme = (HERE.parent / "README.md").read_text()
    for path in images:
        root = ElementTree.fromstring(path.read_bytes())
        assert root.attrib["role"] == "img" and path.name in readme
        assert "16.63" in path.read_text() and "19.05" in path.read_text() and "18.502" in path.read_text()


def test_recovery_links_stay_local_or_point_to_a_public_source():
    for f in [HERE.parent / "README.md", *HERE.glob("*.md")]:
        for target in re.findall(r"\]\(([^)]+)\)", f.read_text()):
            if target.startswith(("https://", "#")):
                continue
            assert not Path(target).is_absolute() and (f.parent / target.split("#")[0]).exists(), (f, target)
    assert 'src="http' not in PAGE and "fetch(" not in PAGE
