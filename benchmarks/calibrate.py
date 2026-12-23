"""Measure the costs behind the search engine's cost model, on this machine.

regex_recipes._scan decides per pattern whether jumping between literal text beats letting
``re`` scan by itself. It weighs what ``re`` spends per character of text against what
jumping spends: one ``str.find`` pass per literal, plus a fixed cost per candidate. This
script measures those quantities on a real text, next to the model's own estimates and
constants, so they can be checked on another machine or Python version.

    python benchmarks/calibrate.py

Uses the Sherlock Holmes haystack from rebar (benchmarks/rebar.py downloads and caches
it); falls back to generated text if that is not available.
"""

from __future__ import annotations

import re
import statistics
import sys
import time
from functools import partial
from pathlib import Path
from typing import Callable, List, Pattern

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from regex_recipes import _scan  # noqa: E402


def text() -> str:
    for path in sorted((Path(__file__).parent / ".cache").glob("rebar-*/haystacks/sherlock.txt")):
        return path.read_text(encoding="utf-8")
    words = "the of and to a in that it his was he with is for as had you not be her on".split()
    return " ".join(words[(i * 7919) % len(words)] for i in range(100_000))


def median_time(fn: Callable[[], object], reps: int = 9) -> float:
    out: List[float] = []
    for _ in range(reps):
        start = time.perf_counter()
        fn()
        out.append(time.perf_counter() - start)
    return statistics.median(out)


def count(p: Pattern[str], scan: _scan._Scan, hay: str) -> int:
    return sum(1 for _ in _scan._matches(p, scan, hay))


def model(pattern: str) -> float:
    parsed = _scan._p.parse(pattern, 0)
    flags = parsed.state.flags
    prefix = _scan._literal_prefix(parsed, flags)[0]
    first = None if prefix else _scan._charset_prefix(parsed, flags)
    return _scan._skip_cost(parsed, flags, prefix, first)


def main() -> None:
    hay = text()
    n = len(hay)
    print(f"Python {sys.version.split()[0]}, {n:,} characters of text\n")

    print("re scanning text without a match, ns per character (measured vs model):")
    for pattern in [
        r"Qzqxj",
        r"ezqxj",
        r"[QZ]zqxj",
        r"[aeiou]zqxj",
        r"[a-z]zqxj",
        r".zqxj",
        r"\w{0,2}zqxj",
        r"[a-zA-Z]+zqxj",
        r"\w+zqxj",
        r".*zqxj",
    ]:
        measured = median_time(partial(re.compile(pattern).search, hay)) / n * 1e9
        print(f"  {pattern:16} {measured:7.2f}   model {model(pattern):7.2f}")

    find = median_time(partial(hay.find, "zqxj")) / n * 1e9
    print(
        f"\nstr.find pass, ns per character: {find:.2f}   (model {_scan._FIND}, which also "
        "covers the Python call per occurrence)"
    )

    print(
        "\njumping, ns per candidate (model: one literal "
        f"{_scan._CANDIDATE:.0f}, k literals {_scan._CANDIDATE_ANY:.0f} + "
        f"{_scan._CANDIDATE_EACH:.0f} k):"
    )
    words = ["the", "and", "you", "that", "was", "his", "with"]
    for k in (1, 2, 4, 7):
        pattern = r"[0-9]{3}(?:" + "|".join(words[:k]) + ")"  # candidates, never a match
        p = re.compile(pattern)
        lits = tuple(_scan._One(w, 3, 3, ()) for w in words[:k])
        scan = _scan._Scan(lits, 3 + 4 + 2, 0.0, 0)  # gap 0: never hand over to re
        candidates = sum(hay.count(w) for w in words[:k])
        dt = median_time(partial(count, p, scan, hay))
        print(f"  k={k}  {candidates:7,} candidates  {dt / candidates * 1e9:7.0f}")


if __name__ == "__main__":
    main()
