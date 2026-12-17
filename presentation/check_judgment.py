"""Run the solver again for every exported practice decision. Never use the page's verdict to grade."""

import sys
from collections import Counter

from engjudgment.files import records, verify_receipt
from engjudgment.systems import problems
from engrecovery.session import SIDES


def main() -> None:
    actual = Counter()
    passed = 0
    for item in records(sys.stdin.buffer):
        row = verify_receipt(item["receipt"])
        identity = (row["key"], row["side"], row["first"])
        actual[identity] += 1
        tests = [
            row["diagnosis"],
            row["best"],
            row["retained"] and item["receipt"]["report"]["value"] == item["receipt"]["observed"][-1][0],
            row["decision"],
            row["supported"],
        ]
        if (item["key"], item["side"], item["action"]) != identity or item["tests"] != tests or item["complete"] != row["complete"]:
            raise ValueError(f"practice page and Python disagree on {identity}")
        passed += int(row["complete"])
    expected = Counter((p.key, side, a) for p in problems() for side in SIDES for a in ("accept", *p.lab().changes))
    if actual != expected:
        raise ValueError("omitted or duplicated practice paths")
    print(
        f"All {len(expected)} exports agreed on the choice, five checks and final verdict. "
        f"Designed examples included {passed} passes and {len(expected) - passed} misses."
    )


if __name__ == "__main__":
    main()
