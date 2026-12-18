"""The only executor for a live program. No host evaluation or local fallback."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from followup import container
from recovery.paired import hashed

from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

IMAGE = "sha256:932fb13c5386ec327c8d3c89ca7e8678a0d7a0001112923fc599f7c218dc9330"
FIXTURE = "trusted-numerical-control"
LIMIT = 90000
MARKER = "==engineering-output-v1=="
DRIVER = """import copy,json,runpy
with open("record.json") as f:
    packet=json.load(f)
fn=runpy.run_path("submission.py")["solve"]
def show(x):
    if hasattr(x, "tolist"): return x.tolist()
    raise TypeError("return JSON-compatible values or numerical arrays")
result={"grids":[fn(copy.deepcopy(packet["physical"]),n) for n in packet["intervals"]]}
print("\\n==engineering-output-v1==")
print(json.dumps(result,default=show,separators=(",",":"),allow_nan=False))
"""


def receipt(code: str, record: Row, image: str, process: Row) -> Row:
    return dict(image=image, program_sha256=hashed(code), inputs_sha256=hashed(record), process=process)


def verify(code: str, record: Row, result: Row, simulated: bool) -> None:
    if result.get("image") != (FIXTURE if simulated else IMAGE) or result != receipt(code, record, result["image"], result["process"]):
        raise ValueError("program, image or physical inputs differ")
    p = result["process"]
    if (
        set(p) != {"stdout", "stderr", "timed_out", "truncated", "exit_code"}
        or not all(isinstance(p[k], str) for k in ("stdout", "stderr"))
        or any(type(p[k]) is not bool for k in ("truncated", "timed_out"))
        or (p["exit_code"] is not None and type(p["exit_code"]) is not int)
    ):
        raise ValueError("invalid execution receipt")


def unpack(result: Row) -> Row:
    p = result["process"]
    if p["timed_out"]:
        raise ValueError("program ran out of time")
    if p["truncated"]:
        raise ValueError("program output exceeds the capture limit")
    if p["exit_code"] != 0:
        detail = p["stderr"].strip().splitlines()
        raise ValueError("program error. " + (" ".join(detail[-3:])[-460:] if detail else "No result."))
    final = p["stdout"].strip().splitlines()
    if len(final) < 2 or final[-2] != MARKER:
        raise ValueError("program did not supply numerical grids")
    try:
        return decode(final[-1])
    except ValueError as exc:
        raise ValueError("expected a finite numerical response") from exc


def probe() -> str:
    if container.image_id(IMAGE) != IMAGE:
        raise ValueError("designated study image unavailable")
    ok, msg = container.probe(IMAGE)
    if not ok:
        raise ValueError("isolation checks failed")
    return msg


def proven() -> Callable[[str, Row], Row]:
    probe()

    def execute(code: str, record: Row) -> Row:
        # Even two calls to the same source use separate, unmounted filesystems.
        with container.Container(image=IMAGE) as job:
            job.put("record.json", canonical(record))
            job.put("submission.py", code)
            process = job.run_python(DRIVER, cpu_seconds=20, wall_seconds=35, max_bytes=LIMIT)
        # Bound the JSON encoding too, since escaped Unicode can occupy more bytes than the source stream.
        if len(canonical(process)) > 220000:
            process = process | dict(truncated=True, stdout=process["stdout"][:6000], stderr=process["stderr"][:6000])
        return receipt(code, record, IMAGE, process)

    return execute


def fingerprint(code: str, record: Row, result: Row) -> str:
    """Numerical replay ignores incidental prints and traceback locations."""
    verify(code, record, result, False)
    p = result["process"]
    try:
        payload: Any = unpack(result)
    except ValueError:
        payload = [p["exit_code"], p["timed_out"], p["truncated"], "no grids"]
    return hashed([result["image"], hashed(code), hashed(record), payload])
