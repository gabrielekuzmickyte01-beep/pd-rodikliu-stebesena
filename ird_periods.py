"""Shared historical gap detection for IRD monthly datasets."""
from datetime import date

def periods_to_check(existing, end, start=(2024, 1), refresh=2):
    existing = {tuple(map(int, p)) for p in existing}
    start, end = tuple(start), tuple(end)
    if not 1 <= start[1] <= 12 or not 1 <= end[1] <= 12:
        raise ValueError("Invalid period")
    if any(not 1 <= m <= 12 for y,m in existing):
        raise ValueError("Invalid existing month")
    required = set()
    y,m = start
    while (y,m) <= end:
        required.add((y,m))
        y,m = (y+1,1) if m==12 else (y,m+1)
    return sorted((required-existing) | set(sorted(existing & required)[-refresh:] if refresh else []))
