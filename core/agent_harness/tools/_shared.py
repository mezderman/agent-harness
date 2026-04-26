# tools/_shared.py
# Optional shared helpers used by multiple tools.

from time import perf_counter


def now_ms() -> int:
    return int(perf_counter() * 1000)
