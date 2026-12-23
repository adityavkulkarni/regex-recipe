"""Numeric ranges as regular expressions.

``NumberRange(0, 255)`` matches exactly the integers 0 to 255, written without
leading zeros. Longer alternatives come first, so a search never stops early at
``25`` in ``255``::

    >>> print(NumberRange(0, 255))
    (?:1[0-9]{2}|2[0-4][0-9]|25[0-5]|[1-9][0-9]|[0-9])
    >>> print(NumberRange(1, 12, width=2))
    (?:1[0-2]|0[1-9])

The splitting algorithm follows the approach of the JavaScript ``to-regex-range``
package: break the range at every ``...9`` / ``...0`` boundary so that each piece is
a fixed-length run of digit classes.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from regex_recipes.core import ATOM, Component, _analyze_raw, _Ctx

__all__ = ["NumberRange", "number_range_pattern"]


def _count_nines(n: int, k: int) -> int:
    text = str(n)
    return int(text[:-k] + "9" * k)


def _count_zeros(n: int, k: int) -> int:
    return n - n % int(10**k)


def _split(lo: int, hi: int) -> List[int]:
    stops = {hi}
    nines = 1
    stop = _count_nines(lo, nines)
    while lo <= stop < hi:
        stops.add(stop)
        nines += 1
        stop = _count_nines(lo, nines)
    zeros = 1
    stop = _count_zeros(hi + 1, zeros) - 1
    while lo < stop <= hi:
        stops.add(stop)
        zeros += 1
        stop = _count_zeros(hi + 1, zeros) - 1
    return sorted(stops)


def _piece(start: int, stop: int) -> str:
    """Pattern for [start, stop] where both have the same number of digits."""
    if start == stop:
        return str(start)
    pattern = ""
    any_digits = 0
    for a, b in zip(str(start), str(stop)):
        if a == b:
            pattern += a
        elif a != "0" or b != "9":
            pattern += f"[{a}-{b}]" if int(b) - int(a) > 1 else f"[{a}{b}]"
        else:
            any_digits += 1
    if any_digits:
        pattern += "[0-9]" + (f"{{{any_digits}}}" if any_digits > 1 else "")
    return pattern


def _non_negative(lo: int, hi: int, width: Optional[int]) -> List[str]:
    pieces: List[Tuple[int, str]] = []
    start = lo
    for stop in _split(lo, hi):
        digits = len(str(stop))
        text = _piece(start, stop)
        if width is not None:
            text = "0" * (width - digits) + text
        pieces.append((digits, text))
        start = stop + 1
    pieces.sort(key=lambda p: -p[0])  # longest first; stable within a length
    return [text for _, text in pieces]


def _alternatives(lo: int, hi: int, width: Optional[int]) -> List[str]:
    if lo >= 0:
        return _non_negative(lo, hi, width)
    if hi < 0:
        return ["-" + alt for alt in _non_negative(-hi, -lo, None)]
    negative = ["-" + alt for alt in _non_negative(1, -lo, None)]
    return negative + _non_negative(0, hi, None)


def number_range_pattern(lo: int, hi: int, *, width: Optional[int] = None) -> str:
    """Return a regex string matching the integers ``lo`` to ``hi`` inclusive."""
    return NumberRange(lo, hi, width=width).build()


class NumberRange(Component):
    """Matches an integer between ``lo`` and ``hi`` inclusive.

    * Numbers are written without leading zeros, unless ``width`` is given, in which
      case they are zero-padded to exactly ``width`` digits (``NumberRange(1, 12,
      width=2)`` matches ``01`` to ``12``).
    * Negative bounds are supported (``-`` sign, no ``+``).
    * Only ASCII digits are used, so the result means the same in every flavor.

    The pattern does not stop the number from continuing: ``NumberRange(0, 255)``
    finds ``25`` inside ``2550`` with ``search()``. Use ``fullmatch()`` or surround it
    with boundaries (for example ``WordBoundary()``) when that matters.
    """

    def __init__(self, lo: int, hi: int, *, width: Optional[int] = None) -> None:
        for name, value in (("lo", lo), ("hi", hi)):
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be an int, got {type(value).__name__}")
        if lo > hi:
            raise ValueError(f"lo must be <= hi, got lo={lo}, hi={hi}")
        if width is not None:
            if lo < 0:
                raise ValueError("width (zero padding) is only supported for non-negative ranges")
            if width < len(str(hi)):
                raise ValueError(f"width={width} is too small for {hi}")
        self.lo = lo
        self.hi = hi
        self.width = width
        self._alts = _alternatives(lo, hi, width)

    def _emit(self, ctx: _Ctx) -> str:
        if len(self._alts) == 1:
            return self._alts[0]
        return "(?:" + "|".join(self._alts) + ")"

    def _kind(self) -> str:
        if len(self._alts) == 1:
            return _analyze_raw(self._alts[0])
        return ATOM

    def _describe(self) -> str:
        text = f"a number from {self.lo} to {self.hi}"
        if self.width is not None:
            text += f", zero-padded to {self.width} digits"
        return text

    def __repr__(self) -> str:
        width = f", width={self.width}" if self.width is not None else ""
        return f"NumberRange({self.lo}, {self.hi}{width})"
