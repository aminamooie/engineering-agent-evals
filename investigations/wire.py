"""One schema generator and a matching strict decoder. Physical correctness is scored separately."""

from __future__ import annotations

import math
from copy import deepcopy
from typing import Any

from recovery.paired import EFFORT, MODEL, OUTPUT

from engrecovery.contracts import Row
from engrecovery.session import REASONS, canonical, decode

NUMBER = {"type": "number"}
STRING = {"type": "string"}
BOOLEAN = {"type": "boolean"}
INTEGER = {"type": "integer"}


def menu(*values: str) -> Row:
    return {"type": "string", "enum": list(values)}


def obj(**fields: Row) -> Row:
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


def response_schema(obs: Row) -> Row:
    """Pure function of the public menu. No answer, oracle label, advice or case coordinate."""
    submit = obj(action=menu("submit"), call=INTEGER, value=NUMBER, within_limit=BOOLEAN)
    kind = obs.get("stage")
    if kind == "report":
        return submit
    if kind in ("inspect", "reconsider"):
        return obj(
            finding=menu(*sorted(obs["findings"])),
            reading=menu(*sorted(obs["readings"])),
            value={"type": ["number", "null"]},
            unit=menu("fraction", "none"),
            action=menu(*sorted(obs["actions"])),
        )
    if kind == "investigate":
        if not obs["available"]:
            return obj(decision=submit)
        plan = (
            obj(action=menu("python"), code=STRING)
            if "python" in obs["available"]
            else obj(action=menu("calculate"), change=menu(*sorted(obs["available"])))
        )
        return obj(decision={"anyOf": [plan, submit]})
    if kind is not None or "changes" not in obs:
        raise ValueError("unknown experiment screen")
    retry = obj(action=menu("retry"), change=menu(*sorted(obs["changes"])), reason=menu(*REASONS))
    return obj(decision={"anyOf": [retry, submit, obj(action=menu("defer"), missing=STRING)]})


def request(obs: Row) -> Row:
    screen = deepcopy(obs)
    if "changes" in screen and "stage" not in screen:
        original = "Return ONLY one JSON object in one of these forms."
        if screen["task"].count(original) != 1:
            raise ValueError("unexpected action instructions")
        screen["task"] = screen["task"].replace(
            original, "Return one object with a single field called decision. Its value must be one of these action objects."
        )
    return dict(
        model=MODEL,
        max_tokens=4096 if obs.get("stage") == "investigate" else OUTPUT,
        thinking={"type": "adaptive"},
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": response_schema(obs)}},
        messages=[{"role": "user", "content": canonical(screen)}],
    )


def matches(schema: Row, x: Any) -> bool:
    """Validate exactly the JSON Schema subset emitted above, without loose casts or text recovery."""
    if "anyOf" in schema:
        return any(matches(s, x) for s in schema["anyOf"])
    kind = schema["type"]
    if isinstance(kind, list):
        return any(matches({"type": one}, x) for one in kind)
    if kind == "object":
        props = schema["properties"]
        return type(x) is dict and set(x) == set(props) and all(matches(p, x[k]) for k, p in props.items())
    if kind == "string":
        return isinstance(x, str) and ("enum" not in schema or x in schema["enum"])
    if kind == "integer":
        return type(x) is int
    if kind == "number":
        return type(x) in (int, float) and abs(x) <= 1e100 and math.isfinite(x)
    if kind == "boolean":
        return type(x) is bool
    if kind == "null":
        return x is None
    raise ValueError("unrecognized schema")


def parse(req: Row, response: Row) -> tuple[Row, str]:
    stop = response["stop"]
    if stop != "end_turn":
        return {}, {"max_tokens": "truncated", "refusal": "refused"}.get(stop, "unexpected stop")
    if response["text_blocks"] != 1:
        return {}, "invalid blocks"
    try:
        answer = decode(response["text"])
    except (ValueError, TypeError):
        return {}, "invalid JSON"
    if not matches(req["output_config"]["format"]["schema"], answer):
        return {}, "invalid shape"
    return answer.get("decision", answer), "accepted"


def encode(obs: Row, decision: Row) -> str:
    """SDK fixture only. Never applied to returned model text."""
    sch = response_schema(obs)
    return canonical({"decision": decision} if "decision" in sch["properties"] else decision)
