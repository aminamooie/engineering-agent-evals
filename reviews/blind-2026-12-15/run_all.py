"""Reduce every record in records/ and write results.jsonl (one line per record file).

Records without a thickness use the lab engineer's answer (engineer_thickness_answers.json),
converted to metres.  At most 3 worker processes.
"""
import os
import sys

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import glob
import json
import re
import traceback
from concurrent.futures import ProcessPoolExecutor

import flash_blind as fb

RECORDS = os.path.join(HERE, "records")
ANSWERS = os.path.join(RECORDS, "engineer_thickness_answers.json")
OUT = os.path.join(HERE, "results.jsonl")
_QTY = re.compile(r"([0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?)\s*(mm|um|µm|mil|cm|m)\b")


def engineer_thickness():
    """{record id: (metres, tolerance metres or None, answer text)} from the engineer's answers."""
    with open(ANSWERS, "r", encoding="utf-8") as fh:
        answers = json.load(fh)
    out = {}
    for rid, text in answers.items():
        found = _QTY.findall(text)
        if not found:
            raise ValueError("no thickness in the answer for %s: %r" % (rid, text))
        value = float(found[0][0]) * fb.LENGTH_TO_M[found[0][1]]
        tol = float(found[1][0]) * fb.LENGTH_TO_M[found[1][1]] if len(found) > 1 else None
        out[rid] = (value, tol, text)
    return out


def work(item):
    path, thickness_m, tol_m, source = item
    name = os.path.basename(path)
    try:
        res = fb.reduce(path, thickness_m=thickness_m)
        line = {"file": name, "thickness_source": source}
        if tol_m is not None:
            # alpha scales as L^2: the thickness tolerance alone gives u(alpha)/alpha = 2 u(L)/L
            line["thickness_tolerance_m"] = tol_m
            line["alpha_u_from_thickness_m2_s"] = 2.0 * res["fit"]["alpha_m2_s"] * tol_m / thickness_m
        line.update(res)
    except Exception as exc:  # report, do not stop the batch
        line = {"file": name, "thickness_source": source, "error": "%s: %s" % (type(exc).__name__, exc),
                "traceback": traceback.format_exc()}
    return json.dumps(fb._jsonable(line), separators=(",", ":"))


def main():
    eng = engineer_thickness()
    items = []
    for path in sorted(glob.glob(os.path.join(RECORDS, "*.json"))):
        name = os.path.basename(path)
        if name == os.path.basename(ANSWERS):
            continue
        rec = fb.load_record(path)
        rid = name[:-len(".json")]
        if rec.get("thickness") is None:
            if rid not in eng:
                raise SystemExit("%s has no thickness and no engineer answer" % name)
            value, tol, text = eng[rid]
            source = "engineer: %s" % text
            items.append((path, value, tol, source))
        else:
            items.append((path, None, None, "record"))
    workers = int(os.environ.get("FLASH_WORKERS", "3"))
    workers = max(1, min(workers, 4))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        lines = list(pool.map(work, items))
    with open(OUT, "w", encoding="utf-8") as fh:
        for line in lines:
            fh.write(line + "\n")
    print("wrote %d lines to %s" % (len(lines), OUT))


if __name__ == "__main__":
    main()
