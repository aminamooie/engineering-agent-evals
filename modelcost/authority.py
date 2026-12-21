"""One admission per bounded stage. Reuse the frozen study's model plans, price swaps and transport."""

from __future__ import annotations

import fcntl
import json
import math
import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from followup import models as m
from investigations import registration as shared
from investigations.trial import LIVE
from recovery.paired import ROOT, hashed

from engevals import grading, harness, prereg, runner
from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

HERE = Path(__file__).resolve().parent
INDEX = HERE / "registry.json"
H = m.HAIKU.id
S = m.SONNET.id
POLICY = "standing-sub-ten-flash-v1"
LIMITS = {(H, "main"): 5.0, (S, "pilot"): 2.0, (S, "main"): 9.80}
PILOT = "0f361205c35be53727644681ec7910d13b468d65ddd0b2acf87c576d3d05b432"
REFERENCE = "f76d6c32f7784231598d94961e92290149c26959"
NAMES = {"haiku": H, "sonnet": S}
STUDY = "a20be3f253b1dfcb129903c5a5249bc505540a2287cbb63a339f8f67b1629ec2"
EXTENSION = ROOT / "prereg/sonnet-72.json"
S72 = "owner-sonnet-main-13-v1"
S72_LIMIT = 13.0
S72_REVIEW = "9c8f976acf1690cfc1554f06068e953133e5d5584825a8d70416745c91222628"
REVISED = {"modelcost/authority.py", "modelcost/README.md", "modelcost/test_continuation.py"}


def inventory() -> Row:
    files = sorted(p for p in HERE.iterdir() if p != INDEX and p.is_file() and p.suffix in (".py", ".md", ".json"))
    return dict(
        policy=POLICY,
        original_haiku=dict(id=PILOT, commit=REFERENCE),
        limits_usd={model + "/" + stage: amount for (model, stage), amount in LIMITS.items()},
        participants=[dict(model=x.id, effort=x.effort, price=x.price, long_prompt=x.over) for x in m.MODELS.values()],
        sample={model + "/" + stage: hashed([name for name, _, _ in m.plan_of(model, stage)]) for model, stage in LIMITS},
        files={
            str(p.relative_to(ROOT)): shared.sha(p)
            for p in (
                *files,
                m.REGISTRY,
                ROOT / "recovery/history.py",
                ROOT / "followup/citations.py",
                ROOT / "followup/pair_audit.py",
                ROOT / "followup/compare.py",
                ROOT / "investigations/registration.py",
                ROOT / "prereg/structured-65.json",
            )
        },
    )


def administrative_inventory() -> Row:
    """Pin the original scientific design and admit just the three listed operational edits."""
    old = json.loads(INDEX.read_bytes())
    if shared.verify_index(INDEX, old) != STUDY:
        raise ValueError("unknown model registration")
    new = inventory()
    before, after = old.pop("files"), new.pop("files")
    changed = {path for path in set(before) | set(after) if before.get(path) != after.get(path)}
    if changed != REVISED or old != new:
        raise ValueError("only the funding amendment is permitted")
    return dict(
        amendment=72,
        predecessor=STUDY,
        applies=dict(model=S, stage="main", policy=S72, cumulative_usd=S72_LIMIT, reviewed_pilot=S72_REVIEW),
        files={p: after[p] for p in sorted(REVISED)},
    )


def check() -> str:
    problems = m.registered()
    if problems or not m.registered_runner() or HERE != ROOT / "modelcost":
        raise ValueError("prior study or runner has changed")
    shared.verify_index(EXTENSION, administrative_inventory())
    return STUDY


def original() -> None:
    """Every original pilot response, tool log, admission, journal entry and review must still match."""
    if m.order_file().exists() or m.order_problem() or m.started(m.GENERAL):
        raise ValueError("another legacy queue was selected or started")
    if json.loads(m._pilot_anchor())["pilot_sha256"] != PILOT:
        raise ValueError("earlier Haiku pilot has changed")


def validate_authority(a: Row, key: str, stage: str, reg: str) -> float:
    if (key, stage) not in LIMITS:
        raise ValueError("the historical pilot is closed or the study is unknown")
    extended = a.get("policy") == S72
    fields = {"policy", "mode", "model", "stage", "registration", "cap_usd", "review", "admission_id"}
    if extended:
        fields.add("amendment")
        if (key, stage, reg) != (S, "main", STUDY) or a.get("review") != S72_REVIEW or a.get("amendment") != shared.sha(EXTENSION):
            raise ValueError("wrong scope for Sonnet funding exception")
    if set(a) != fields:
        raise ValueError("wrong admission fields")
    if (a["policy"], a["mode"], a["model"], a["stage"], a["registration"]) != (S72 if extended else POLICY, "live", key, stage, reg):
        raise ValueError("wrong model, stage or registration")
    if not isinstance(a["admission_id"], str) or not a["admission_id"].strip():
        raise ValueError("missing admission identifier")
    cap = a["cap_usd"]
    if (
        type(cap) not in (int, float)
        or not math.isfinite(cap)
        or cap <= 0
        or cap > (S72_LIMIT if extended else LIMITS[key, stage])
        or m.cap_problem(key, stage, cap)
    ):
        raise ValueError("unauthorized amount")
    if not isinstance(a["review"], str) or len(a["review"]) != (64 if stage == "main" else 0):
        raise ValueError("review identifier differs from the stage")
    return float(cap)


def sonnet_pilot(root: Path, stage: str) -> str:
    """Counts and the actual admission record. A standing spending limit is not a new balance reading."""
    if root != m.folder(S) or stage != "pilot" or runner.MODEL != S:
        raise ValueError("wrong stage for Sonnet pilot summary")
    ledger = m.ledger_of(root, LIMITS[S, "main"])
    paid = m.spending(ledger.rows, "pilot")
    cases = {c.id: c for c in harness.load_cases()}
    lines = [
        "# Sonnet pilot",
        "",
        "These live runs are excluded from the main comparison.",
        f"Model `{S}`, effort {runner.EFFORT}. All grades use the original rules.",
        "",
        "| Transcript | Ending | Turns | Requests | Usage USD | Reserved USD | Passed |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for path in sorted((root / "pilot").glob("*/*.jsonl")):
        head, log = harness.read_transcript(path)
        run = head["run"]
        value = "ungraded"
        if head["ending"] in prereg.GRADED_ENDINGS:
            value = "yes" if prereg.passes(grading.grade(cases[head["instance"]], log)) else "no"
        used = paid.usage.get(run, 0.0)
        held = paid.reserved.get(run, 0.0)
        lines.append(f"| {run}.jsonl | {head['ending']} | {head['turns']} | {head['requests']} | {used:.8f} | {held:.8f} | {value} |")
    lines += [
        "",
        f"The {paid.calls} calls used an estimated ${paid.usage_total:.8f} at list prices. "
        f"The ledger reserves ${paid.reserved_total:.8f} for {paid.unpriced} unpriced calls.",
        "",
        "| Standing policy | UTC start | Cumulative limit USD | Previously committed USD |",
        "|---|---|---:|---:|",
    ]
    for start in m.stage_records(S):
        if start["stage"] == "pilot":
            lines.append(
                f"| {start['authority']['policy']} | {start['started']} | {start['cap']:.2f} | {start['committed_at_start']:.8f} |"
            )
    lines += ["", "## Unfinished attempts", ""]
    unfinished = [p for p in sorted((root / "pilot").rglob("*.jsonl")) if harness.read_transcript(p)[0]["ending"] == "unfinished"]
    lines += [f"- {p.relative_to(root)} ({harness.read_transcript(p)[0].get('error')})" for p in unfinished] or ["None."]
    cost, why = runner.pilot_cost(ledger, root)
    if cost is None:
        lines += ["", "Projection withheld. " + why]
    else:
        total = cost * len(m.plan_of(S, "main")) + m.pilot_committed(ledger)
        lines += [
            "",
            f"At ${cost:.8f} per run, the most expensive pilot, the 160 main runs plus pilot would cost ${total:.8f}. "
            f"The standing limit is ${LIMITS[S, 'main']:.2f}.",
            "",
            m.stop_line(S),
        ]
    return "\n".join(lines) + "\n"


@contextmanager
def settings(key: str) -> Iterator[None]:
    with m.swap(key):
        if key == S:
            prereg.stage_document = sonnet_pilot
        yield


def ledger_problems(key: str) -> None:
    problems = m.validate(key)
    if problems:
        raise ValueError("invalid live records: " + problems[0])
    root = m.folder(key)
    journal = root / "journal.jsonl"
    if m.stopped_by(key):
        raise ValueError("the batch was permanently stopped")
    if root.is_symlink() or journal.is_symlink() or (root / "stages.jsonl").is_symlink():
        raise ValueError("redirected record")
    starts = m.stage_records(key)
    if starts and not journal.is_file():
        raise ValueError("missing spending journal")
    if not starts and journal.is_file() and journal.stat().st_size:
        raise ValueError("unadmitted calls")
    if not starts:
        return
    with settings(key):
        ledger = m.ledger_of(root, m.CAPS[key])
        if ledger.breaches():
            raise ValueError("unresolved reservation overrun")
        if ledger.committed() > starts[-1]["cap"] + 1e-9:
            raise ValueError("journal exceeds last authorized cap")
        for stage in ("pilot", "main"):
            if m.spending(ledger.rows, stage).unpriced:
                raise ValueError("unresolved past charge")


def review_id(key: str) -> str:
    root = m.folder(key)
    with settings(key):
        ledger = m.ledger_of(root, m.CAPS[key])
        cost, why = runner.pilot_cost(ledger, root)
        missing = runner.pilot_reports(root)
        if cost is None or missing:
            raise ValueError("pilot review incomplete: " + (why or str(missing)))
        files = [root / "PILOT.md", root / "PILOT_READ.md", *sorted(p for p in (root / "pilot").rglob("*") if p.is_file())]
        return hashed(
            dict(
                files={p.relative_to(root).as_posix(): shared.sha(p) for p in files},
                responses=[e for e in ledger.rows if e["run"].startswith("pilot/")],
                admissions=[r for r in m.stage_records(key) if r["stage"] == "pilot"],
            )
        )


def verify_admissions(reg: str) -> set[str]:
    ids = set()
    for key in (H, S):
        records = m.stage_records(key)
        journal = m.ledger_of(m.folder(key), m.CAPS[key]).rows
        named = {r["stage"] for r in records}
        if any(j["run"].split("/", 1)[0] not in named for j in journal):
            raise ValueError("call without a stage admission")
        if any(r["stage"] == "pilot" and any(p["stage"] == "main" for p in records[:i]) for i, r in enumerate(records)):
            raise ValueError("pilot after main")
        boundary = 0
        for i, row in enumerate(records):
            if key == H and row.get("stage") == "pilot":
                continue  # verified by original()
            a = row["authority"]
            cap = validate_authority(a, key, row["stage"], reg)
            if row.get("batch") != key or row["cap"] != cap or not 0 <= row["committed_at_start"] < cap or a["admission_id"] in ids:
                raise ValueError("invalid or duplicate admission")
            start = row["journal_lines"]
            end = records[i + 1]["journal_lines"] if i + 1 < len(records) else len(journal)
            if type(start) is not int or type(end) is not int or not boundary <= start <= end <= len(journal):
                raise ValueError("journal boundary changed")
            if (i == 0 and start) or row["journal_sha256"] != hashed(journal[:start]):
                raise ValueError("spending history changed")
            if any(not j["run"].startswith(row["stage"] + "/") for j in journal[start:end]):
                raise ValueError("wrong stage for a call")
            if key == H and i == 1 and any(not j["run"].startswith("pilot/") for j in journal[:start]):
                raise ValueError("unexpected spending before first enrollment")
            with settings(key):
                charges = runner.journal_charges(journal[:start])
                if abs(sum(charges.values()) - row["committed_at_start"]) > 1e-9:
                    raise ValueError("starting commitment does not match")
                if sum(runner.journal_charges(journal[:end]).values()) > cap + 1e-9:
                    raise ValueError("admission exceeded its cap")
            boundary = end
            ids.add(a["admission_id"])
            if row["stage"] == "main" and a["review"] != review_id(key):
                raise ValueError("review changed after launch")
    return ids


def readiness(key: str, stage: str, reg: str, a: Row) -> Row:
    """The standing budget replaces only the request for a new Console reading."""
    cap = validate_authority(a, key, stage, reg)
    original()
    for k in (H, S):
        ledger_problems(k)
    ids = verify_admissions(reg)
    if a["admission_id"] in ids:
        raise ValueError("previously used admission")
    if key == S and (m.state(H) != "finished" or m.interrupted(H)):
        raise ValueError("finish the earlier comparison first")
    if key == H and m.started(S):
        raise ValueError("later model already started")
    root = m.folder(key)
    plan = m.plan_of(key, stage)
    todo = sum(not m.graded(root, r) for r, _, _ in plan)
    if not todo:
        raise ValueError("this stage is closed")
    if stage == "pilot" and any(r["stage"] == "main" for r in m.stage_records(key)):
        raise ValueError("main already started")
    if stage == "main":
        if a["review"] != review_id(key):
            raise ValueError("review changed")
        paths = [root / (r + ".jsonl") for r, _, _ in m.plan_of(key, "pilot")]
        if harness.replay(harness.load_cases(), paths):
            raise ValueError("pilot execution changed")
    with settings(key):
        ledger = m.ledger_of(root, cap)
        before = ledger.committed()
        if cap <= before:
            raise ValueError("no remaining budget")
        why = "pilot"
        if stage == "main":
            fits, why = runner.fits(ledger, todo, root)
            if not fits:
                raise ValueError("main cannot fit: " + why)
    return dict(
        batch=key,
        stage=stage,
        cap=cap,
        committed_at_start=before,
        journal_lines=len(ledger.rows),
        journal_sha256=hashed(ledger.rows),
        authority=a,
        started=datetime.now(UTC).isoformat(),
        forecast=why,
        points=[],
    )


def admit(record: Row) -> None:
    """Only after validation. Do not silently recreate a lost journal or truncate any record."""
    root = m.folder(record["batch"])
    path = root / "journal.jsonl"
    starts = root / "stages.jsonl"
    if hashed(m.ledger_of(root, record["cap"]).rows) != record["journal_sha256"]:
        raise ValueError("journal changed before admission")
    if not path.exists():
        if starts.exists() or record["batch"] != S or record["stage"] != "pilot":
            raise ValueError("cannot recreate a journal")
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("x") as f:
            os.fsync(f.fileno())
    with starts.open("a") as f:
        f.write(canonical(record) + "\n")
        f.flush()
        os.fsync(f.fileno())


@contextmanager
def exclusive() -> Iterator[None]:
    guard = LIVE / "operator.lock"
    if guard.is_symlink() or not guard.is_file():
        raise ValueError("designated workspace required")
    with guard.open("rb") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def run(key: str, stage: str, approval: Path) -> Row:
    reg = check()
    a = decode(approval.read_text())
    with exclusive():
        record = readiness(key, stage, reg, a)
        routes = tuple(r for r in runner.ROUTES if r[1] != "/v1/messages")
        with runner.make_client(routes=routes) as client:
            ok, preflight = m.preflight(key, client)
        if not ok:
            raise ValueError("provider model identity changed")
        admit(record)
        with settings(key), runner.make_client() as client:
            lines = runner.run_stage(stage, record["cap"], client, m.folder(key))
        errors = m.validate(key)
        if errors:
            raise ValueError("stage stopped with inconsistent records: " + errors[0])
        original()
        verify_admissions(reg)
        return dict(
            preflight=preflight,
            model=key,
            stage=stage,
            lines=lines,
            graded=sum(m.graded(m.folder(key), r) for r, _, _ in m.plan_of(key, stage)),
            committed=m.committed(key),
            limit=record["cap"],
            state=m.state(key),
        )
