"""Separate the numerical tolerance from the origin of the displayed value."""


def match(value: float, primary: float, check: float) -> str:
    if value == primary == check:
        return "both"
    if value == primary:
        return "primary"
    return "check" if value == check else "neither"
