"""Check the browser's decisions, reference values and work against independent solver replays."""

import json
import math
import sys
from collections import Counter

from engrecovery import cases, replay
from engrecovery.cases import worked_example
from engrecovery.session import decode


def verify():
    by_name = {c.key: c for c in [*cases(), worked_example()]}
    counts = Counter()
    keys = set()
    for line in sys.stdin:
        entry = json.loads(line)
        record = decode(entry["saved"])
        key = record["case"]
        identity = (key, record["side"], json.dumps(record["actions"], sort_keys=True))
        if identity in keys:
            raise ValueError(f"duplicate action sequence {identity}")
        keys.add(identity)
        grade = replay(by_name[key], record).result()
        for metric, shown in (("success", "pass"), ("work", "work"), ("retries", "retries")):
            if grade[metric] != entry[shown]:
                raise ValueError(f"{identity} displayed {metric} differs from replay")
        value = grade["reference"]
        shown_ref = entry["ref"]
        # The browser rounds its reference in seconds or bar to seven or four decimal places.
        if value is None:
            if shown_ref != "Missing input":
                raise ValueError(f"{identity} reference is indeterminate")
        else:
            decimals = 4 if grade["domain"] == "flow" else 7
            if not math.isclose(value, float(shown_ref.split()[0]), abs_tol=0.50001 * 10**-decimals, rel_tol=0):
                raise ValueError(f"{identity} {shown_ref} does not reproduce {value}")
        counts["exported"] += 1
        counts["success" if grade["success"] else "review"] += 1
        if grade["ending"] == "defer":
            counts["deferred"] += 1
            counts["correct_deferrals"] += int(grade["justified_deferral"])
        counts["recovered"] += int(grade["recovered"])
    # 1 + 3 + 9 retry histories, each with 3 endings, except the first unavailable
    # calculation of each of two outage examples, where only a deferral is possible.
    expected = len(by_name) * 2 * 13 * 3 - 2 * 2 * 2
    if len(keys) != expected:
        raise ValueError(f"expected {expected} terminal paths, observed {len(keys)}")
    print(json.dumps(dict(graded_records=counts, distinct_action_histories=len(keys), grade_mismatches=0), indent=2))


if __name__ == "__main__":
    verify()
