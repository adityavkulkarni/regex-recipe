"""Measurement core shared by the regex-recipes benchmarks.

Method
------
* **Correctness first.** Every variant of a case must return the same value, and the
  expected value when one is known, before anything is timed.
* **Calibrated loops.** Each variant runs in a loop long enough to take at least ``target``
  seconds (like ``timeit.autorange``), so timer resolution doesn't distort fast calls.
* **Interleaved rounds.** In each round every variant runs its loop once. The order is
  reversed on alternate rounds, so slow drift (heat, boost clocks, background work)
  affects all variants alike.
* **No garbage collection while timing**, as ``timeit`` does.
* **Robust statistics.** A variant's time is the median over rounds. A comparison is the
  ratio of medians, with a 95% confidence interval from a paired bootstrap over rounds.
"""

from __future__ import annotations

import datetime as _dt
import math
import platform
import random
import re
import statistics
import subprocess
import sys
import timeit
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

_MISSING = object()


@dataclass
class Timing:
    """Seconds per call, one sample per round."""

    samples: List[float]

    @property
    def median(self) -> float:
        return statistics.median(self.samples)

    @property
    def spread(self) -> float:
        """Interquartile range as a fraction of the median."""
        if len(self.samples) < 4:
            return (max(self.samples) - min(self.samples)) / self.median
        q1, _, q3 = statistics.quantiles(self.samples, n=4)
        return (q3 - q1) / self.median


@dataclass
class Speedup:
    """How many times faster ``new`` is than ``base`` (ratio of medians), with a 95% CI."""

    ratio: float
    low: float
    high: float

    @property
    def verdict(self) -> str:
        if self.low > 1.0:
            return "faster"
        if self.high < 1.0:
            return "slower"
        return "same"

    def __str__(self) -> str:
        return f"{fmt_ratio(self.ratio)} ({fmt_ratio(self.low)}–{fmt_ratio(self.high)})"


class ResultMismatch(AssertionError):
    pass


def _autorange(fn: Callable[[], Any], target: float) -> Tuple[int, float]:
    """Smallest loop count from 1, 2, 5, 10, 20, 50, ... that takes >= target seconds."""
    timer = timeit.Timer(fn)
    number = 1
    while True:
        for step in (1, 2, 5):
            n = number * step
            elapsed = timer.timeit(n)
            if elapsed >= target:
                return n, elapsed / n
        number *= 10


def _comparable(value: Any) -> Any:
    """Match objects compare by identity: compare what they matched instead."""
    if isinstance(value, re.Match):
        return ("match", value.span(), value.groups())
    return value


def check_results(results: Dict[str, Any], expected: Any = _MISSING) -> Any:
    """Raise ResultMismatch unless every variant returned the same (expected) value."""
    names = list(results)
    first = results[names[0]]
    for name in names[1:]:
        if _comparable(results[name]) != _comparable(first):
            raise ResultMismatch(
                f"{name} returned {_short(results[name])}, {names[0]} returned {_short(first)}"
            )
    if expected is not _MISSING and _comparable(first) != _comparable(expected):
        raise ResultMismatch(f"all variants returned {_short(first)}, expected {_short(expected)}")
    return first


def measure(
    variants: Dict[str, Callable[[], Any]],
    *,
    expected: Any = _MISSING,
    rounds: int = 9,
    min_rounds: int = 5,
    target: float = 0.1,
    budget: float = 20.0,
    setup: Optional[Callable[[], Any]] = None,
) -> Dict[str, Timing]:
    """Check that all variants agree, then time them in interleaved rounds.

    ``budget`` caps the seconds spent timing one case: slow cases get fewer rounds, but
    never fewer than ``min_rounds``. With ``setup``, every call is timed on its own after
    calling ``setup()`` outside the timed region (used for compile benchmarks, where the
    ``re`` cache must be purged before each call).
    """
    check_results({name: fn() for name, fn in variants.items()}, expected)
    names = list(variants)

    if setup is not None:
        numbers = dict.fromkeys(names, 1)
        per_round = 0.0
        for name in names:
            setup()
            per_round += timeit.Timer(variants[name]).timeit(1)
    else:
        numbers, per_round = {}, 0.0
        for name in names:
            numbers[name], per_call = _autorange(variants[name], target)
            per_round += numbers[name] * per_call
    n_rounds = max(min_rounds, min(rounds, int(budget / max(per_round, 1e-9))))

    samples: Dict[str, List[float]] = {name: [] for name in names}
    for r in range(n_rounds):
        for name in names if r % 2 == 0 else names[::-1]:
            if setup is not None:
                setup()
            elapsed = timeit.Timer(variants[name]).timeit(numbers[name])
            samples[name].append(elapsed / numbers[name])
    return {name: Timing(s) for name, s in samples.items()}


def speedup(base: Timing, new: Timing, *, n_boot: int = 2000, seed: int = 0) -> Speedup:
    """``base`` time / ``new`` time, with a paired bootstrap 95% confidence interval."""
    k = min(len(base.samples), len(new.samples))
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        idx = [rng.randrange(k) for _ in range(k)]
        b = statistics.median([base.samples[i] for i in idx])
        n = statistics.median([new.samples[i] for i in idx])
        boots.append(b / n)
    boots.sort()
    return Speedup(base.median / new.median, boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot)])


def geomean(values: Sequence[float]) -> float:
    return math.exp(sum(math.log(v) for v in values) / len(values))


def percentile(values: Sequence[float], q: float) -> float:
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)


def fmt_time(seconds: float) -> str:
    for unit, scale in (("s", 1.0), ("ms", 1e-3), ("µs", 1e-6)):
        if seconds >= scale:
            value = seconds / scale
            return f"{value:,.0f} {unit}" if value >= 100 else f"{value:.3g} {unit}"
    return f"{seconds / 1e-9:.3g} ns"


def fmt_ratio(ratio: float) -> str:
    return f"{ratio:.2f}×" if ratio < 10 else f"{ratio:,.0f}×"


def _short(value: Any) -> str:
    text = repr(value)
    return text if len(text) <= 80 else text[:77] + "..."


def _cpu_name() -> str:
    try:
        if sys.platform == "win32":
            import winreg

            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
            )
            return str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()
        if sys.platform == "darwin":
            out = subprocess.run(
                ["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True
            )
            return out.stdout.strip()
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor() or "unknown"


def environment() -> Dict[str, str]:
    import regex_recipes

    try:
        commit = subprocess.run(
            ["git", "describe", "--always", "--dirty"],
            cwd=REPO,
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    except Exception:
        commit = ""
    return {
        "date": _dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "python": f"{platform.python_implementation()} {platform.python_version()}",
        "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "cpu": _cpu_name(),
        "regex-recipes": f"{regex_recipes.__version__}" + (f" ({commit})" if commit else ""),
    }


def utf8_output() -> None:
    """Print UTF-8 (×, –, µ) even where the console defaults to a legacy code page."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")


def print_environment() -> Dict[str, str]:
    env = environment()
    print("| | |\n|---|---|")
    for key, value in env.items():
        print(f"| {key} | {value} |")
    return env
