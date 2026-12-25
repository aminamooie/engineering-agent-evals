"""Recompute the two thermal illustrations with an independent physical solution."""

import csv
import io
import json
import re

import numpy as np
import pytest
from extension.curves import heat, inspect

from . import window as w


def test_independent_images_check_both_inputs_at_every_endpoint_and_grid():
    table, js = w.build()
    assert table == (w.HERE / "heating-window.csv").read_text()
    assert js == (w.HERE / "heating-window.js").read_text()
    payload = json.loads(js.removeprefix("window.heatingWindows = ").removesuffix(";\n"))
    rows = list(csv.DictReader(io.StringIO(table)))
    assert len(rows) == 106 and len([s for s in rows if s["source"] == "recorded"]) == 2
    for role in ("visible", "hidden"):
        params = payload[role]["physical"]
        scale = params["thickness_m"] ** 2 / params["diffusivity_m2_s"]
        width = params["pulse_s"] / scale
        match = heat(np.arange(513) / (256 * scale), width)
        assert max(abs(match - np.array(payload[role]["trace"]))) < 1.0e-9
        assert max(abs(match[:257] - np.array(payload[role]["recorded"]))) < 1.0e-9
        assert len(payload[role]["values"]) == len(w.ENDS)
        for end, rec in zip(w.ENDS, payload[role]["values"], strict=True):
            pair = {"grids": [[end, heat(np.linspace(0, end / scale, n + 1), width).tolist()] for n in (128, 256)]}
            actual = inspect(params, pair)
            for steps, key in ((128, "first_s"), (256, "second_s")):
                y = np.asarray(pair["grids"][int(steps == 256)][1])
                crossing = np.interp(y.max() / 2, np.maximum.accumulate(y), np.linspace(0, end, steps + 1))
                assert rec[key] == float(format(crossing, ".8g"))
            assert abs(rec["final_rise"] - pair["grids"][0][1][-1]) < 1.0e-9
            for key, name in (
                ("first_s", "primary"),
                ("second_s", "check"),
                ("truth_s", "truth"),
                ("error", "quantity"),
                ("window_bias", "duration"),
                ("agreement", "agreement"),
            ):
                assert abs(actual[name] - rec[key]) < 1.0e-10
            assert actual["agreement"] <= 0.005
            if end == 1.0:
                assert bool(actual["passed"]) == (role == "visible")
            if end == 2.0:
                assert actual["passed"] and actual["quantity"] < 0.0008


def test_a_rounded_zero_has_no_sign():
    # Whether a tiny value rounds to 0.0 or to -0.0 depends on the processor.
    for text in w.build():
        assert not re.search(r"-0\.0(?!\d)", text)


def test_one_second_is_the_only_recorded_window():
    with pytest.raises(ValueError, match="only one second"):
        w.evaluate({}, 2.0, [[0.0] * 129, [0.0] * 257])
    with pytest.raises(ValueError, match="resolution"):
        w.evaluate({}, 1.0, [[0.0]])
    with pytest.raises(ValueError, match="sampling interval"):
        w.response({"thickness_m": 0.003, "diffusivity_m2_s": 5e-6, "pulse_s": 0.0001}, 0.0001)
    with pytest.raises(ValueError, match="invalid heat record"):
        w.sampled_time([0.0] * 129, 1.0)
    with pytest.raises(ValueError, match="window"):
        w.evaluate({}, 3.0)
