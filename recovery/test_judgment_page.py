"""The public page and report must agree with the recorded offline controls."""

import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

from .judgment_page import DATA, DEST, profile, render


def embedded():
    html = DEST.read_text()
    return json.loads(html.split('<script type="application/json" id="dataset">')[1].split("</script>")[0])


def test_all_public_paths_are_actual_calculations_and_only_the_exercise_is_used():
    data = embedded()
    assert render(data) == DEST.read_text()
    assert data["scripts"] == json.loads((DATA / "one-repair.json").read_text())
    assert data["main"] == json.loads((DATA / "controls.json").read_text())["main"]
    assert not {"records", "grades", "participants"} & data["main"].keys()
    items = [p for group in data["groups"].values() for p in group]
    assert len(items) == len({p["key"] for p in items}) == 96
    with (DATA / "actions.csv").open() as f:
        actions = {(r["key"], r["action"]): r for r in csv.DictReader(f)}
    assert len(actions) == 288
    for p in items:
        assert len(p["best"]) == 1 and len(p["options"]) == 3
        for k, o in p["options"].items():
            row = actions[p["key"], k]
            assert (o["primary"], o["check"]) == (float(row["primary"]), float(row["check"]))
            assert p["truth"] == pytest.approx(float(row["reference"]), abs=1e-10)
            assert p["limit"] == float(row["limit"]) and p["advice"] == row["initial_advice"].split()
            assert o["supported"] == (row["supported"] == "True") and o["cost"] == int(row["updates"])
            assert (k in p["best"]) == (row["best"] == "True")
            assert (o["primary"] <= p["limit"]) == (p["truth"] <= p["limit"]) or not o["supported"]
            assert (o["curve"] is not None) == (p["domain"] == "heat")
    for group in data["groups"].values():
        assert len({(p["truth"], p["limit"]) for p in group}) == 1
        assert len({p["best"][0] for p in group}) == 3
    assert "https:" not in DEST.read_text() and "fetch(" not in DEST.read_text()


def test_downsampling_cannot_smooth_away_the_problem():
    wave = np.zeros(432)
    wave[1::2] = 2
    points = profile(wave)
    assert len(points) == 144
    assert Counter(v for _, v in points) == Counter({2.0: 72, 0.0: 72})


def test_brief_and_all_four_losses_can_be_traced_to_the_original_observations():
    brief = Path(__file__).with_name("Choosing-a-repair.pdf").read_bytes()
    assert brief.startswith(b"%PDF-")
    example = embedded()["groups"]["flow0"][0]
    assert example["best"] == ["rebuild"] and example["signals"]["location"] == ["primary.cell.4", "check.cell.4"]
    assert example["options"]["accept"]["primary"] < example["limit"] < example["options"]["rebuild"]["primary"]
    paired = json.loads((DATA / "paired.json").read_text())["override"]
    samples = [p for g in embedded()["groups"].values() for p in g if len(p["advice"]) > 1]
    assert len(samples) == 20
    losses = {p["key"] for p in samples if p["advice"][0] not in p["best"]}
    assert losses == {r["key"] for r in paired["changed"]} and len(losses) == 4
