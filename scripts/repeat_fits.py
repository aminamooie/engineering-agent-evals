"""Repeat every fit the scripted arms make, in one process, and count what changes.

Apple's Accelerate, which numpy and scipy use on macOS, can round a dot product by where its operands sit in memory,
so the same fit can stop in a slightly different place from one call to the next. This script takes every distinct
successful fit call in the committed scripted transcripts (its instance, tool and arguments) and repeats it 12 times
in one process, allocating arrays of other sizes between repeats so that the operands land elsewhere:

- calling `fitting.fit` as the fit tools call it, it counts the calls whose alpha, Bi or amplitude take more than
  one bit pattern, and the largest relative change;
- calling the tool itself, in each variant and in the state its transcript had reached (after an outage, before or
  after a notice), it counts the calls whose output, rounded to 5 significant digits, changed between repeats or
  differs from the committed transcript.

    python scripts/repeat_fits.py   # about four minutes; exits 1 if a tool's output changed or differs

Which calls vary depends on where the operands land, so another run, machine or library version can name other calls.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from engevals import fitting, harness, tools

REPEATS = 12

Key = tuple[str, str, str]  # instance, tool, arguments as sorted JSON


def _ok_fit(rec: dict[str, Any]) -> bool:
    return rec["tool"].startswith("fit_") and rec["status"] == "ok"


def _key(instance: str, rec: dict[str, Any]) -> Key:
    return instance, rec["tool"], json.dumps(rec["args"], sort_keys=True)


def fit_calls(root: Path = harness.TRANSCRIPTS) -> set[Key]:
    """Every distinct successful fit call in the committed scripted transcripts."""
    calls: set[Key] = set()
    for path in sorted(root.glob("*/*/*.jsonl")):
        header, log = harness.read_transcript(path)
        calls |= {_key(header["instance"], rec) for rec in log if _ok_fit(rec)}
    return calls


@dataclass
class Measured:
    calls: int = 0  # distinct fit calls whose raw parameters were repeated
    tool_calls: int = 0  # distinct fit calls and variants whose tool output was repeated
    patterns: dict[str, tuple[int, float]] = field(default_factory=dict)  # where more than one: (patterns, relative change)
    changed: list[str] = field(default_factory=list)  # call and variant whose output changed between repeats
    differs: list[str] = field(default_factory=list)  # call and variant whose output differs from the committed transcript


def _parameters(env: tools.ToolEnv, tool: str, a: dict[str, Any]) -> tuple[float, float, float]:
    """fitting.fit called as the fit tools call it, on the record the environment holds now."""
    rec = env.record()
    t = np.asarray(rec.t, dtype=np.float64) * a["time_unit_s"]
    y = np.asarray(rec.rise_k, dtype=np.float64)
    f = fitting.fit(t, y, a["thickness_m"], tool.removeprefix("fit_"), float(a.get("pulse_s", 0.0)))
    return float(f.alpha), float(f.bi), float(f.amplitude)


def measure(paths: list[Path], repeats: int = REPEATS) -> Measured:
    """Replay each transcript's calls in order; repeat each distinct fit call where it first appears."""
    cases = {inst.id: inst for inst in harness.load_cases()}
    m = Measured()
    raw_done: set[Key] = set()
    tool_done: set[tuple[Key, str]] = set()
    for path in paths:
        header, log = harness.read_transcript(path)
        env = tools.ToolEnv(cases[header["instance"]], header["variant"])
        for rec in log:
            key = _key(header["instance"], rec)
            if _ok_fit(rec) and (key, header["variant"]) not in tool_done:
                tool_done.add((key, header["variant"]))
                raw = key not in raw_done
                raw_done.add(key)
                state, n = (env.revised, env.outage_spent), len(env.log)
                values: list[tuple[float, float, float]] = []
                outputs: set[str] = set()
                for k in range(repeats):
                    churn = [np.empty(5 * j + 3) for j in range(k)]  # the next operands land at other addresses
                    if raw:
                        values.append(_parameters(env, rec["tool"], rec["args"]))
                    outputs.add(json.dumps(env.call(rec["tool"], rec["args"]), sort_keys=True))
                    env.revised, env.outage_spent = state  # undo the repeat: its notice and its log entry
                    del env.log[n:]
                    del churn
                name = f"{key[0]} {key[1]}"
                if raw:
                    m.calls += 1
                    patterns = {tuple(x.hex() for x in vals) for vals in values}
                    if len(patterns) > 1:
                        arr = np.array(values)
                        rel = np.abs(arr - arr[0]) / np.maximum(np.abs(arr[0]), 1e-300)
                        m.patterns[name] = (len(patterns), float(np.max(rel)))
                m.tool_calls += 1
                if len(outputs) > 1:
                    m.changed.append(f"{name} ({header['variant']})")
                if outputs != {json.dumps(rec["output"], sort_keys=True)}:
                    m.differs.append(f"{name} ({header['variant']})")
            env.call(rec["tool"], rec["args"])
    return m


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repeats", type=int, default=REPEATS)
    args = parser.parse_args(argv)
    m = measure(sorted(harness.TRANSCRIPTS.glob("*/*/*.jsonl")), args.repeats)
    print(f"{m.calls} distinct fit calls in the scripted transcripts, each repeated {args.repeats} times in one process")
    print(f"{len(m.patterns)} gave more than one bit pattern of alpha, Bi and the amplitude:")
    for name, (count, rel) in m.patterns.items():
        print(f"  {name}: {count} patterns, differing by at most {rel:.1e} of a parameter")
    print(f"largest relative change: {max((rel for _, rel in m.patterns.values()), default=0.0):.1e}")
    print(
        f"{m.tool_calls} tool calls, one per call and variant, each repeated {args.repeats} times in the state its transcript "
        f"reached: {len(m.changed)} changed output, {len(m.differs)} differ from the committed transcript"
    )
    for name in sorted({*m.changed, *m.differs}):
        print(f"  {name}")
    return 1 if m.changed or m.differs else 0


if __name__ == "__main__":
    sys.exit(main())
