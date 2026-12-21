"""Optional exact program rerun in clean sandboxes. Never run model code on the host."""

from __future__ import annotations

from environments import isolation
from investigations import trial
from modelcost.authority import exclusive
from recovery.paired import hashed

from engrecovery.contracts import Row

from .design import schedule
from .runner import opened, report


def rerun(stage: str, reg: str) -> Row:
    rows = []
    with exclusive(), opened(trial.LIVE, reg, write=False, initial=False) as j:
        packet = report(j, stage)
        if not packet["summary"]["complete"]:
            raise ValueError("rerun requires a completed stage")
        jobs = schedule(stage)
        saved = [e for e in j.book.scope(stage) if e["kind"] == "calculation" and "image" in e["result"]]
        execute = isolation.proven()
        for job, r in zip(jobs, packet["records"], strict=True):
            if not r["executed"]:
                continue
            code = r["first"]["code"]
            for role in ("visible", "check"):
                inputs = job.system.inputs(role == "check")
                binding = hashed([job.key + "/" + role, code, inputs])
                if not saved or saved[0]["binding"] != binding:
                    raise ValueError("missing execution or altered order")
                previous = saved.pop(0)["result"]
                now = execute(code, inputs)
                a = isolation.fingerprint(code, inputs, previous)
                b = isolation.fingerprint(code, inputs, now)
                rows.append(dict(session=job.key, role=role, original=a, repeated=b, match=a == b))
        if saved:
            raise ValueError("extra executions")
    return dict(inputs=len(rows), reproduced=sum(r["match"] for r in rows), review=packet["review_sha256"], checks=rows)
