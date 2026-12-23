"""Finding matches faster than :mod:`re` alone, for any pattern.

CPython's ``re`` tries a match at every position of the text unless the pattern starts
with literal text or a character set. Most patterns contain literal text that every match
needs somewhere else: ``@`` in an email pattern, ``Holmes`` in ``\\w+\\s+Holmes``,
``x`` in ``[a-q][^u-z]{13}x``. This module reads the pattern's parse tree to find such
text and where it can sit inside a match. Searching then jumps between occurrences of
that text with ``str.find``, which runs at memory speed, and starts the regex engine only
where a match can begin.

Every match still comes from ``re``, so results are identical; :func:`_matches` explains
why each skip is safe. Only the ``pos`` and ``endpos`` attributes of a match object can
differ, because they record the window that was searched.
"""

from __future__ import annotations

import importlib
import re
from itertools import chain, islice
from typing import (
    Any,
    Callable,
    Dict,
    FrozenSet,
    Generator,
    Iterable,
    Iterator,
    List,
    Match,
    NamedTuple,
    Optional,
    Pattern,
    Tuple,
    Union,
)


def _module(new: str, old: str) -> Any:
    try:
        return importlib.import_module(new)
    except ImportError:  # Python 3.9 and 3.10
        return importlib.import_module(old)


_p: Any = _module("re._parser", "sre_parse")
_c: Any = _module("re._constants", "sre_constants")
_sre: Any = importlib.import_module("_sre")

LITERAL = _c.LITERAL
NOT_LITERAL = _c.NOT_LITERAL
ANY = _c.ANY
IN = _c.IN
AT = _c.AT
BRANCH = _c.BRANCH
SUBPATTERN = _c.SUBPATTERN
MAX_REPEAT = _c.MAX_REPEAT
MIN_REPEAT = _c.MIN_REPEAT
ASSERT = _c.ASSERT
ASSERT_NOT = _c.ASSERT_NOT
GROUPREF = _c.GROUPREF
GROUPREF_EXISTS = _c.GROUPREF_EXISTS
FAILURE = _c.FAILURE
CATEGORY = _c.CATEGORY
NEGATE = _c.NEGATE
RANGE = _c.RANGE
MAXREPEAT = _c.MAXREPEAT
_REPEATS = {MAX_REPEAT, MIN_REPEAT}
_GROUPS = set()


def _possessive_ok() -> bool:
    """Whether ``re`` matches possessive repeats correctly. Early 3.11 releases did not
    (CPython gh-100061): there a match can depend on where the search starts, so no
    shortcut could promise the same results, and such patterns run without any."""
    try:
        m = re.match(r"(((?!C).)++)", "ABC")
        return m is not None and m.group() == "AB" and re.match(r"(?:(?!b).)*+b", "aab") is not None
    except re.error:
        return False


if hasattr(_c, "POSSESSIVE_REPEAT") and _possessive_ok():  # Python 3.11+
    _REPEATS.add(_c.POSSESSIVE_REPEAT)
    _GROUPS.add(_c.ATOMIC_GROUP)
_CATEGORIES = {
    _c.CATEGORY_DIGIT: r"\d",
    _c.CATEGORY_NOT_DIGIT: r"\D",
    _c.CATEGORY_SPACE: r"\s",
    _c.CATEGORY_NOT_SPACE: r"\S",
    _c.CATEGORY_WORD: r"\w",
    _c.CATEGORY_NOT_WORD: r"\W",
}
_OPPOSITES = {
    (_c.CATEGORY_DIGIT, _c.CATEGORY_NOT_DIGIT),
    (_c.CATEGORY_SPACE, _c.CATEGORY_NOT_SPACE),
    (_c.CATEGORY_WORD, _c.CATEGORY_NOT_WORD),
}
_TYPE_FLAGS = re.ASCII | re.LOCALE | re.UNICODE

INF = 1 << 60  # an unbounded width or offset
_ALL = "\x00any"  # atom: any character at all
_LINE = "."  # atom: any character except a newline

_MAX_PATTERN = 20_000  # longer patterns are not analysed (parsing them twice costs too much)
SHORT = 256  # shorter strings go straight to re after the quick rejection check
_CHECK = 64  # candidates between checks that skipping still pays off
_FEW_STARTS = 3  # windows this narrow try each start with match()


class _Unsupported(Exception):
    """Syntax the analysis does not model: the pattern runs without shortcuts."""


_Atoms = FrozenSet[str]


class _Lit(NamedTuple):
    """Text that every match contains, starting ``lo``..``hi`` characters after the match
    start. ``before`` lists, in order, what the parts of a match before the text can
    consume: each part consumes only characters matched by one of its atoms."""

    text: str
    lo: int
    hi: int
    before: Tuple[_Atoms, ...]


class _Info(NamedTuple):
    lo: int  # shortest text a match of this part consumes
    hi: int  # longest (INF: unbounded)
    exact: Optional[str]  # the text it always consumes, if fixed ("" for assertions)
    lits: Tuple[_Lit, ...]  # literals every match of this part contains
    atoms: _Atoms  # one-character patterns covering everything it can consume
    alts: Tuple[_Lit, ...] = ()  # every match contains at least one of these


_ZERO = _Info(0, 0, "", (), frozenset())
_MAX_ALTS = 16  # alternations with more branches are left to re


def _cost(alts: Tuple[_Lit, ...]) -> float:
    return sum(frequency(lit.text) for lit in alts)


def _best(cands: List[_Lit]) -> _Lit:
    return min(cands, key=lambda lit: (frequency(lit.text), -len(lit.text)))


def _add(a: int, b: int) -> int:
    return INF if a >= INF or b >= INF else min(INF, a + b)


def _mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return INF if a >= INF or b >= INF else min(INF, a * b)


def _combine_flags(flags: int, add: int, remove: int) -> int:
    if add & _TYPE_FLAGS:
        flags &= ~_TYPE_FLAGS
    return (flags | add) & ~remove


def _cased(code: int, flags: int) -> bool:
    if flags & re.ASCII:
        return bool(_sre.ascii_iscased(code))
    return bool(_sre.unicode_iscased(code))


def _char(code: int) -> str:
    return f"\\U{code:08x}"


def _atom(text: str, flags: int) -> str:
    letters = ("i" if flags & re.IGNORECASE else "") + ("a" if flags & re.ASCII else "")
    return f"(?{letters}:{text})" if letters else text


def _class(items: Any, flags: int) -> str:
    parts: List[str] = []
    negate = False
    categories = set()
    for op, av in items:
        if op is NEGATE:
            negate = True
        elif op is LITERAL:
            parts.append(_char(av))
        elif op is RANGE:
            parts.append(_char(av[0]) + "-" + _char(av[1]))
        elif op is CATEGORY and av in _CATEGORIES:
            parts.append(_CATEGORIES[av])
            categories.add(av)
        else:
            raise _Unsupported(op)
    if not negate and any(a in categories and b in categories for a, b in _OPPOSITES):
        return _ALL
    return _atom("[" + ("^" if negate else "") + "".join(parts) + "]", flags)


def _data(sub: Any) -> Any:
    return getattr(sub, "data", sub)


class _Analyzer:
    """Walks a parse tree, computing an :class:`_Info` for every part."""

    def __init__(self) -> None:
        self.reach = 0  # furthest any lookahead looks past the point it is tested at

    def seq(self, items: Any, flags: int) -> _Info:
        lo = hi = 0
        parts: List[_Atoms] = []  # what each consuming part so far can consume
        exact: Optional[List[str]] = []
        lits: List[_Lit] = []
        run: List[str] = []  # adjacent fixed text, joined into one literal
        run_at: Tuple[int, int, Tuple[_Atoms, ...]] = (0, 0, ())
        alts: Tuple[_Lit, ...] = ()
        for op, av in _data(items):
            info = self.node(op, av, flags)
            if info.exact is not None:
                if info.exact:
                    if not run:
                        run_at = (lo, hi, tuple(parts))
                    run.append(info.exact)
                if exact is not None:
                    exact.append(info.exact)
            else:
                exact = None
                if run:
                    lits.append(_Lit("".join(run), *run_at))
                    run = []
                for lit in info.lits:
                    lits.append(
                        _Lit(lit.text, _add(lo, lit.lo), _add(hi, lit.hi), (*parts, *lit.before))
                    )
                if info.alts:
                    moved = tuple(
                        _Lit(a.text, _add(lo, a.lo), _add(hi, a.hi), (*parts, *a.before))
                        for a in info.alts
                    )
                    if not alts or _cost(moved) < _cost(alts):
                        alts = moved
            lo, hi = _add(lo, info.lo), _add(hi, info.hi)
            if info.atoms:
                parts.append(info.atoms)
        if run:
            lits.append(_Lit("".join(run), *run_at))
        atoms = frozenset().union(*parts)
        joined = None if exact is None else "".join(exact)
        return _Info(lo, hi, joined, tuple(lits), atoms, alts)

    def node(self, op: Any, av: Any, flags: int) -> _Info:
        if op is LITERAL:
            if flags & re.IGNORECASE and _cased(av, flags):
                return _Info(1, 1, None, (), frozenset({_atom(_char(av), flags)}))
            return _Info(1, 1, chr(av), (), frozenset({_char(av)}))
        if op is NOT_LITERAL:
            return _Info(1, 1, None, (), frozenset({_atom("[^" + _char(av) + "]", flags)}))
        if op is ANY:
            return _Info(1, 1, None, (), frozenset({_ALL if flags & re.DOTALL else _LINE}))
        if op is IN:
            return _Info(1, 1, None, (), frozenset({_class(av, flags)}))
        if op is CATEGORY:
            return _Info(1, 1, None, (), frozenset({_class([(op, av)], flags)}))
        if op is AT or op is FAILURE:
            return _ZERO
        if op is SUBPATTERN:
            _, add, remove, sub = av
            return self.seq(sub, _combine_flags(flags, add, remove))
        if op in _GROUPS:
            return self.seq(av, flags)
        if op in _REPEATS:
            return self.repeat(av[0], av[1], self.seq(av[2], flags))
        if op is BRANCH:
            return self.branch([self.seq(alt, flags) for alt in av[1]])
        if op is GROUPREF_EXISTS:
            no = self.seq(av[2], flags) if av[2] is not None else _ZERO
            return self.branch([self.seq(av[1], flags), no])
        if op is ASSERT or op is ASSERT_NOT:
            body = self.seq(av[1], flags)
            if av[0] == 1:  # lookahead
                self.reach = max(self.reach, body.hi)
            return _ZERO
        if op is GROUPREF:  # a backreference can repeat any text
            return _Info(0, INF, None, (), frozenset({_ALL}))
        raise _Unsupported(op)

    @staticmethod
    def repeat(low: int, high: int, body: _Info) -> _Info:
        unbounded = high == MAXREPEAT
        hi = (INF if body.hi else 0) if unbounded else _mul(high, body.hi)
        atoms = body.atoms if high else frozenset()
        if body.exact is not None and low == high and len(body.exact) * low <= 1000:
            return _Info(len(body.exact) * low, hi, body.exact * low, (), atoms)
        lits: Tuple[_Lit, ...] = ()
        alts: Tuple[_Lit, ...] = ()
        if low:
            lits = body.lits  # the first repetition's literals, at the same offsets
            alts = body.alts
            if body.exact:
                copies = max(1, min(low, 1000 // len(body.exact)))
                lits = (_Lit(body.exact * copies, 0, 0, ()),)
        return _Info(_mul(low, body.lo), hi, None, lits, atoms, alts)

    @staticmethod
    def branch(alts: List[_Info]) -> _Info:
        lo = min(a.lo for a in alts)
        hi = max(a.hi for a in alts)
        atoms = frozenset().union(*(a.atoms for a in alts))
        first = alts[0].exact
        if first is not None and all(a.exact == first for a in alts):
            return _Info(lo, hi, first, (), atoms)
        # text every alternative contains (re already factors out a common prefix)
        found: List[Dict[str, _Lit]] = []
        for a in alts:
            by_text: Dict[str, _Lit] = {}
            if a.exact:
                by_text[a.exact] = _Lit(a.exact, 0, 0, ())
            for lit in a.lits:
                by_text.setdefault(lit.text, lit)
            found.append(by_text)
        lits = []
        for text in found[0]:
            if all(text in f for f in found[1:]):
                group = [f[text] for f in found]
                before = frozenset().union(*(a for x in group for a in x.before))
                lits.append(
                    _Lit(
                        text,
                        min(x.lo for x in group),
                        max(x.hi for x in group),
                        (before,) if before else (),
                    )
                )
        if lits or len(alts) > _MAX_ALTS:
            return _Info(lo, hi, None, tuple(lits), atoms)
        # no common text: every match contains the text of the branch it took
        any_of: List[_Lit] = []
        for a in alts:
            cands = list(a.lits) + ([_Lit(a.exact, 0, 0, ())] if a.exact else [])
            best = _best(cands) if cands else None
            if a.alts and (best is None or _cost(a.alts) < frequency(best.text)):
                any_of.extend(a.alts)
            elif best is not None:
                any_of.append(best)
            else:
                return _Info(lo, hi, None, (), atoms)
        if len(any_of) > _MAX_ALTS:
            return _Info(lo, hi, None, (), atoms)
        return _Info(lo, hi, None, (), atoms, tuple(any_of))


# ---- what re does by itself -------------------------------------------------------------


def _literal_prefix(items: Any, flags: int) -> Tuple[str, bool]:
    """Leading literal text as CPython's compiler finds it, and whether that is all of
    ``items``. ``re`` scans for such a prefix by itself."""
    out: List[str] = []
    for op, av in _data(items):
        if op is LITERAL:
            if flags & re.IGNORECASE and _cased(av, flags):
                return "".join(out), False
            out.append(chr(av))
        elif op is SUBPATTERN:
            _, add, remove, sub = av
            text, whole = _literal_prefix(sub, _combine_flags(flags, add, remove))
            out.append(text)
            if not whole:
                return "".join(out), False
        else:
            return "".join(out), False
    return "".join(out), True


def _charset_prefix(items: Any, flags: int) -> Optional[float]:
    """How often the set of possible first characters occurs, if CPython's compiler
    finds such a set (``re`` then skips ahead to it by itself); ``None`` otherwise."""
    data = _data(items)
    while data and data[0][0] is SUBPATTERN:
        _, add, remove, sub = data[0][1]
        flags = _combine_flags(flags, add, remove)
        data = _data(sub)
    if not data:
        return None
    op, av = data[0]
    ignore = flags & re.IGNORECASE
    if op is IN:
        return None if ignore and _cased_class(av, flags) else _set_frequency(av)
    if op is LITERAL:
        return None if ignore and _cased(av, flags) else _char_freq(chr(av))
    if op is BRANCH:
        total = 0.0
        for alt in av[1]:
            first = _data(alt)
            if not first or first[0][0] is not LITERAL:
                return None
            if ignore and _cased(first[0][1], flags):
                return None
            total += _char_freq(chr(first[0][1]))
        return min(total, 1.0)
    return None


_CATEGORY_FREQ = {
    _c.CATEGORY_DIGIT: 0.03,
    _c.CATEGORY_NOT_DIGIT: 0.97,
    _c.CATEGORY_SPACE: 0.18,
    _c.CATEGORY_NOT_SPACE: 0.82,
    _c.CATEGORY_WORD: 0.8,
    _c.CATEGORY_NOT_WORD: 0.2,
}


def _set_frequency(items: Any) -> float:
    """Rough share of ordinary text that a character set (``[...]``) matches."""
    total = 0.0
    negate = False
    for op, av in items:
        if op is NEGATE:
            negate = True
        elif op is LITERAL:
            total += _char_freq(chr(av))
        elif op is RANGE:
            if av[1] - av[0] > 256:
                total += 0.5
            else:
                total += sum(_char_freq(chr(c)) for c in range(av[0], av[1] + 1))
        else:
            total += _CATEGORY_FREQ.get(av, 0.5)
    total = min(total, 1.0)
    return 1.0 - total if negate else total


def _cased_class(items: Any, flags: int) -> bool:
    for op, av in items:
        if op is LITERAL and _cased(av, flags):
            return True
        if op is RANGE:
            if av[1] - av[0] > 256 or any(_cased(c, flags) for c in range(av[0], av[1] + 1)):
                return True
    return False


def _start_anchored(items: Any, flags: int) -> bool:
    """re tries a match only at the start of the text: the pattern begins with ``\\A``, or
    with ``^`` without MULTILINE. re's own search gives up after that one attempt."""
    data = _data(items)
    if not data:
        return False
    op, av = data[0]
    return op is AT and (
        av is _c.AT_BEGINNING_STRING or (av is _c.AT_BEGINNING and not flags & re.MULTILINE)
    )


def _end_anchored(items: Any, flags: int) -> bool:
    """Every match ends at the end of the text (``\\Z``, or ``$`` without MULTILINE)."""
    data = _data(items)
    if not data:
        return False
    op, av = data[-1]
    if op is AT:
        return av is _c.AT_END_STRING or (av is _c.AT_END and not flags & re.MULTILINE)
    if op is SUBPATTERN:
        return _end_anchored(av[3], _combine_flags(flags, av[1], av[2]))
    if op is BRANCH:
        return all(_end_anchored(alt, flags) for alt in av[1])
    return False


# ---- choosing a literal -----------------------------------------------------------------

_FREQ = {
    " ": 0.15,
    "e": 0.09,
    "t": 0.065,
    "a": 0.06,
    "o": 0.06,
    "i": 0.055,
    "n": 0.055,
    "s": 0.05,
    "h": 0.045,
    "r": 0.045,
    "d": 0.03,
    "l": 0.03,
    "\n": 0.02,
    "u": 0.02,
    "c": 0.02,
    "m": 0.02,
    "w": 0.015,
    "f": 0.015,
    "g": 0.015,
    "y": 0.015,
    "p": 0.015,
    ",": 0.01,
    ".": 0.01,
    "b": 0.01,
    "v": 0.008,
    "k": 0.006,
    "_": 0.005,
    "\t": 0.004,
    '"': 0.004,
    "'": 0.004,
    "-": 0.004,
    "=": 0.003,
    "(": 0.003,
    ")": 0.003,
    "/": 0.003,
    ":": 0.003,
    "x": 0.002,
    "j": 0.002,
    "0": 0.005,
    "1": 0.005,
    "2": 0.004,
}


def _char_freq(ch: str) -> float:
    f = _FREQ.get(ch)
    if f is not None:
        return f
    if ch.isdigit():
        return 0.003
    if "A" <= ch <= "Z":
        return _FREQ.get(ch.lower(), 0.001) / 8
    return 0.001 if ch.isascii() else 0.0005


def frequency(text: str) -> float:
    """Rough share of positions in ordinary text where ``text`` starts (lower is rarer).

    Characters of real text are far from independent ("ing", "the"), so each character
    after the rarest counts only by its square root."""
    fs = sorted(_char_freq(ch) for ch in text)
    est = fs[0]
    for f in fs[1:]:
        est *= f**0.5
    return est


_Back = Callable[[str, int, int], Optional[Match[str]]]


def _back_scanners(before: Tuple[_Atoms, ...]) -> Tuple[Optional[_Back], ...]:
    """One matcher per part before the text, nearest part first. ``back(s, pos, x)``
    matches up to the last character in ``s[pos:x]`` the part cannot consume, so the run
    of characters it can consume that ends at ``x`` starts at the match's end. ``None``
    stands for a part that consumes anything but newlines (``str.rfind`` finds it)."""
    merged: List[_Atoms] = []
    for atoms in before:
        if not merged or merged[-1] != atoms:
            merged.append(atoms)
    out: List[Optional[_Back]] = []
    for atoms in reversed(merged):
        if atoms == {_LINE}:
            out.append(None)
        else:
            alts = "|".join(sorted(atoms))
            out.append(re.compile(f"(?s:.*)(?!(?:{alts}))(?s:.)").match)
    return tuple(out)


class _One(NamedTuple):
    """``text`` starts ``lo``..``hi`` characters after the start of a match; with ``hi``
    unbounded, ``back`` finds where such a match can start (see :func:`_matches`)."""

    text: str
    lo: int
    hi: int
    back: Tuple[Optional[_Back], ...]


class _Scan(NamedTuple):
    """How to jump to candidates: every match contains the text of one of ``lits`` (just
    one: every match contains it). Matches examine at most ``reach`` characters from
    their start (INF: unknown)."""

    lits: Tuple[_One, ...]
    reach: int
    gap: float  # jumping pays off while candidates are at least this far apart
    span: int  # where they are closer, re takes over for at least this many characters


def _one(lit: _Lit) -> _One:
    return _One(lit.text, lit.lo, lit.hi, _back_scanners(lit.before) if lit.hi >= INF else ())


def _usable(lit: _Lit) -> bool:
    return lit.hi < INF or all(_ALL not in atoms for atoms in lit.before)


class Facts(NamedTuple):
    needle: Optional[str]  # text every match contains, for quick rejection
    scan: Optional[_Scan]
    tail: Optional[int]  # matches start within this many characters of the end
    any_of: Optional[Tuple[str, ...]] = None  # without a needle: every match has one
    check: bool = True  # looking for that text first beats re's own scan of long text


def _attempt(items: Any, flags: int, free: bool = False) -> Tuple[float, float]:
    """Rough cost of one match attempt: how many characters it examines, and the chance
    that it gets past ``items``. With ``free``, the first character is known to fit (re
    only tries where it does)."""
    steps, p = 0.0, 1.0
    for op, av in _data(items):
        if p < 0.01:
            break
        if op is SUBPATTERN:
            s, q = _attempt(av[3], _combine_flags(flags, av[1], av[2]), free)
        elif op in _GROUPS:
            s, q = _attempt(av, flags, free)
        elif op in _REPEATS:
            low, high, body = av
            s1, q1 = _attempt(body, flags)
            q1 = min(q1, 0.9)
            reps = min(high, 50, max(low, q1 / (1 - q1)))
            s = (reps + 1) * s1 * 2  # a greedy run, then backtracking through it
            q = q1 ** min(low, 50)
        elif op is BRANCH:
            alts = [_attempt(alt, flags, free) for alt in av[1]]
            s = sum(x for x, _ in alts)
            q = min(1.0, sum(y for _, y in alts))
        elif op is LITERAL or op is NOT_LITERAL:
            ch = chr(av)
            q = _char_freq(ch)
            if flags & re.IGNORECASE:
                q += _char_freq(ch.swapcase())
            s, q = 1.0, (q if op is LITERAL else 1.0 - q)
        elif op is IN:
            s, q = 1.0, _set_frequency(av)
        elif op is ANY:
            s, q = 1.0, 0.98
        elif op is ASSERT or op is ASSERT_NOT:
            s, q = _attempt(av[1], flags)[0], 0.5
        elif op is AT:
            s, q = 0.5, 0.3
        else:
            s, q = 1.0, 1.0
        if free and op is not AT and not (op is ASSERT or op is ASSERT_NOT):
            free = False
            if op is not SUBPATTERN and op not in _GROUPS and op is not BRANCH:
                q = 1.0
        steps += p * s
        p *= q
    return steps, p


# Costs on CPython 3.11, in nanoseconds: re skipping text, per character, and what this
# module spends per candidate (one literal; several literals). benchmarks/ has the
# measurements.
_FIND = 0.35  # one str.find pass, per character
_CANDIDATE = 600.0
_CANDIDATE_ANY = 900.0
_CANDIDATE_EACH = 150.0


def _skip_cost(parsed: Any, flags: int, prefix: str, first: Optional[float]) -> float:
    """Nanoseconds per character re spends finding matches by itself."""
    steps = _attempt(parsed, flags, free=bool(prefix) or first is not None)[0]
    attempt = 1.5 + 1.3 * steps
    if prefix:
        return 0.2 + 7 * _char_freq(prefix[0]) + frequency(prefix) * attempt
    if first is not None:
        return 2.0 + first * attempt
    return attempt


def _plan_scan(lits: List[_Lit], skip: float, reach: int) -> Optional[_Scan]:
    """A scan over ``lits`` when the cost model expects it to beat re (``skip``)."""
    k = len(lits)
    find = _FIND * k
    per = _CANDIDATE if k == 1 else _CANDIDATE_ANY + _CANDIDATE_EACH * k
    # words recur far more often than letter frequencies suggest
    rate = max(_cost(tuple(lits)), 1e-4 * k)
    if (find + rate * per) * 1.5 >= skip:
        return None
    gap = per / (skip - find)
    return _Scan(tuple(_one(lit) for lit in lits), reach, gap, int(_CHECK * gap))


def analyze(pattern: str, flags: int) -> Facts:
    """Facts about a compiled pattern (``re.compile(pattern, flags)``) that let searching
    skip text. Raises an exception for syntax the analysis does not cover."""
    if len(pattern) > _MAX_PATTERN:
        return Facts(None, None, None)
    parsed = _p.parse(pattern, flags)
    gflags = parsed.state.flags
    analyzer = _Analyzer()
    info = analyzer.seq(parsed, gflags)

    tail = None
    if info.hi < INF and _end_anchored(parsed, gflags):
        tail = info.hi + 2  # "$" also matches before a final newline

    lits = list(info.lits)
    if info.exact:
        lits.append(_Lit(info.exact, 0, 0, ()))
    any_of = None
    if lits:
        needle: Optional[str] = _best(lits).text
    else:
        needle = None
        if info.alts:
            any_of = tuple(dict.fromkeys(lit.text for lit in info.alts))
    if needle is None and any_of is None:
        return Facts(None, None, tail)
    if _start_anchored(parsed, gflags):
        # re tries the start alone, so looking through long text would only add time
        return Facts(needle, None, tail, any_of, False)

    # Looking for literal text first, or jumping between its occurrences, pays off when
    # re would spend longer by itself: re skips ahead to a literal prefix or a set of
    # first characters, if the pattern has one, and otherwise tries every position.
    prefix = _literal_prefix(parsed, gflags)[0]
    first = None if prefix else _charset_prefix(parsed, gflags)
    skip = _skip_cost(parsed, gflags, prefix, first)
    check = skip > 2 * _FIND * (1 if any_of is None else len(any_of))
    if info.lo == 0:
        return Facts(needle, None, tail, any_of, check)
    reach = _add(_add(info.hi, analyzer.reach), 2)
    if reach > 1 << 20:
        reach = INF
    scan = None
    usable = [lit for lit in lits if _usable(lit)]
    if usable:
        best = min(usable, key=lambda lit: (frequency(lit.text), lit.hi - lit.lo))
        scan = _plan_scan([best], skip, reach)
    if scan is None and info.alts and all(_usable(a) for a in info.alts):
        scan = _plan_scan(list(info.alts), skip, reach)
    return Facts(needle, scan, tail, any_of, check)


# ---- searching --------------------------------------------------------------------------


_WINDOW = 256  # first window when looking for text that may be missing


def has_any(string: str, texts: Tuple[str, ...]) -> bool:
    """Whether ``string`` contains one of ``texts``. Looks in growing windows, so the time
    taken follows where the first one is rather than the length of ``string``."""
    n = len(string)
    if n <= SHORT:
        for text in texts:
            if text in string:
                return True
        return False
    start, end = 0, _WINDOW
    find = string.find
    while True:
        for text in texts:
            if find(text, max(0, start - len(text) + 1), end) >= 0:
                return True
        if end >= n:
            return False
        start, end = end, end * 8


_Chunk = Iterable[Match[str]]


_BATCH = 256  # matches handed over at a time: few, so they stay in the CPU cache


def _dense(
    p: Pattern[str], string: str, pos: int, stop: int, reach: int
) -> Generator[List[Match[str]], None, int]:
    """The matches starting by ``stop``, in batches, as ``re`` finds them by itself
    (where candidates are dense it is as fast). Returns where jumping resumes, or -1
    when no match is left."""
    if reach < INF:  # exact up to ``stop``, for the reason _matches gives
        n = len(string)
        end = stop + reach
        found = p.finditer(string, pos, end if end < n else n)
        while True:
            batch = list(islice(found, _BATCH))
            if not batch:
                return max(pos, stop + 1)
            if batch[-1].start() > stop:  # the rest may be cut short by the window
                cut = len(batch) - 1
                while cut and batch[cut - 1].start() > stop:
                    cut -= 1
                if cut:
                    yield batch[:cut]
                    pos = batch[cut - 1].end()
                return max(pos, stop + 1)
            yield batch
            pos = batch[-1].end()
    found = p.finditer(string, pos)
    while True:
        batch = list(islice(found, _BATCH))
        if not batch:
            return -1
        yield batch
        if batch[-1].start() > stop:
            return batch[-1].end()


def _matches(p: Pattern[str], scan: _Scan, string: str, pos: int = 0) -> Iterator[Match[str]]:
    """The matches ``p.finditer(string, pos)`` gives, found by jumping between occurrences
    of the literal in ``scan`` (patterns that cannot match empty text only).

    Why each skip is safe: let ``i`` be the first occurrence of the text at or after
    ``pos + lo``. A match starting at ``s >= pos`` contains the text at some ``q`` with
    ``s + lo <= q <= s + hi``; since ``q >= pos + lo``, ``q >= i``.

    * With ``hi`` bounded, ``s >= q - hi >= i - hi``: no match starts before ``i - hi``.
    * With ``hi`` unbounded, the text between ``s`` and ``q`` is consumed by the parts of
      the pattern before the literal, in order, each consuming only characters it can.
      Read backwards from ``q`` that text is a run of the last part's characters, then a
      run of the part before it's, and so on; runs can be empty. So is ``s..i`` when
      ``s <= i``. Taking each run as long as possible, back from ``i``, gives the
      earliest start any match can have (``scan.back``, one matcher per part).
    * Matches that start at most ``i - lo`` and examine at most ``reach`` characters see
      the same text when the search stops at ``i - lo + reach``; so a bounded search
      finds exactly the full-text matches that start by ``i - lo``. When it finds none,
      no match starts by ``i - lo``, and the next candidate is the next occurrence.

    Matches come in chunks that :func:`itertools.chain` takes apart in C: one match at
    a time while jumping, and ``re``'s own matches in bulk where candidates are dense.
    """
    chunks = _chunks_any if len(scan.lits) > 1 else _chunks_one
    return chain.from_iterable(chunks(p, scan, string, pos))


def _chunks_one(p: Pattern[str], scan: _Scan, string: str, pos: int) -> Iterator[_Chunk]:
    find = string.find
    search = p.search
    ((text, lo, hi, back),) = scan.lits
    reach, gap = scan.reach, scan.gap
    n = len(string)
    checks = streak = 0
    mark = pos
    span = base = scan.span
    while True:
        i = find(text, pos + lo)
        if i < 0:
            return
        last = i - lo  # the last start this occurrence can serve
        if hi < INF:
            first = i - hi
            if first < pos:
                first = pos
        else:
            first = i
            for part in back:
                if part is None:  # anything but a newline
                    first = string.rfind("\n", pos, first) + 1
                else:
                    b = part(string, pos, first)
                    first = pos if b is None else b.end()
                if first <= pos:
                    first = pos
                    break
        if reach < INF:
            end = last + reach
            m = search(string, first, end if end < n else n)
            if m is not None and m.start() <= last:
                yield (m,)
                pos = m.end()
            else:
                pos = last + 1
        elif last - first < _FEW_STARTS:
            match = p.match
            for start in range(first, last + 1):
                m = match(string, start)
                if m is not None:
                    yield (m,)
                    pos = m.end()
                    break
            else:
                pos = last + 1
        else:
            m = search(string, first)
            if m is None:
                return
            yield (m,)
            pos = m.end()
        checks += 1
        if checks == _CHECK:
            if pos - mark < _CHECK * gap:  # dense candidates: re's own scan is as fast
                streak += 1
                if reach >= INF and streak > 3:  # dense throughout, it seems
                    yield p.finditer(string, pos)
                    return
                pos = yield from _dense(p, string, pos, pos + span, reach)
                if pos < 0:
                    return
                span *= 2  # dense for longer each time it stays dense
            else:
                streak = 0
                span = base
            checks = 0
            mark = pos


def _earliest(string: str, pos: int, i: int, one: _One) -> int:
    """The earliest start (at least ``pos``) of a match whose literal is at or after ``i``."""
    if one.hi < INF:
        return max(pos, i - one.hi)
    first = i
    for part in one.back:
        if part is None:
            first = string.rfind("\n", pos, first) + 1
        else:
            b = part(string, pos, first)
            first = pos if b is None else b.end()
        if first <= pos:
            return pos
    return first


def _chunks_any(p: Pattern[str], scan: _Scan, string: str, pos: int) -> Iterator[_Chunk]:
    """Like :func:`_chunks_one` when every match contains one of several literals (a
    match of ``a|b`` contains the text of the branch it took).

    Each literal ``j`` has a next occurrence ``i_j`` and allows matches starting from
    ``start_j``, worked out as in :func:`_matches`. No match starts before the smallest
    ``start_j``, and a bounded search up to the smallest ``i_j - lo_j`` finds every
    match that starts by then. An occurrence is looked up again only once the search
    has passed it, so each literal's text is scanned about once.

    Lookups stop at a growing limit, so one text that is missing or far away does not
    cost a pass over the whole string before a nearby match is found. When none starts
    before the limit, ``i_j`` is the limit itself: every match using that text still
    has it at or after ``i_j``, which is all the reasoning above needs. A limit is not
    a candidate, though: when it is the nearest, the lookup goes on from there.
    """
    find = string.find
    search = p.search
    lits = scan.lits
    reach, gap = scan.reach, scan.gap
    n = len(string)
    k = len(lits)
    nxt = [-2] * k  # next occurrence (-1: none left, -2: not looked up yet)
    real = [True] * k  # False: nxt is only the limit of a lookup that found nothing
    starts = [0] * k
    window = [_WINDOW] * k  # how far ahead to look: a missing text costs little
    checks = streak = 0
    mark = pos
    span = base = scan.span

    def look(j: int, at: int) -> None:
        one = lits[j]
        limit = at + window[j]
        if limit >= n:
            i = find(one.text, at)
            if i < 0:
                nxt[j] = -1
                return
            real[j] = True
        else:
            i = find(one.text, at, limit + len(one.text) - 1)
            real[j] = i >= 0
            if i < 0:  # none starts before limit: a match needs one at or after
                i = limit
                window[j] *= 8
        nxt[j] = i
        starts[j] = _earliest(string, pos, i, one)

    while True:
        first = last = INF
        near = -1
        for j in range(k):
            i = nxt[j]
            if i == -1:
                continue
            one = lits[j]
            if i < pos + one.lo:
                look(j, pos + one.lo)
                i = nxt[j]
                if i == -1:
                    continue
            start = starts[j] if starts[j] > pos else pos
            if start < first:
                first = start
            if i - one.lo < last:
                last = i - one.lo
                near = j
        if first == INF:
            return
        if not real[near]:  # no occurrence yet, only a limit: look further, search nothing
            look(near, nxt[near])
            continue
        if reach < INF:
            end = last + reach
            m = search(string, first, end if end < n else n)
            if m is not None and m.start() <= last:
                yield (m,)
                pos = m.end()
            else:
                pos = last + 1
        elif last - first < _FEW_STARTS:
            match = p.match
            for start in range(first, last + 1):
                m = match(string, start)
                if m is not None:
                    yield (m,)
                    pos = m.end()
                    break
            else:
                pos = last + 1
        else:
            m = search(string, first)
            if m is None:
                return
            yield (m,)
            pos = m.end()
        checks += 1
        if checks == _CHECK:
            if pos - mark < _CHECK * gap:
                streak += 1
                if reach >= INF and streak > 3:
                    yield p.finditer(string, pos)
                    return
                pos = yield from _dense(p, string, pos, pos + span, reach)
                if pos < 0:
                    return
                span *= 2
            else:
                streak = 0
                span = base
            checks = 0
            mark = pos


class Plan:
    """A compiled pattern with the shortcuts its analysis allows.

    For strings up to ``jump`` characters long (or any length when ``jump`` is None),
    callers check ``needle`` or ``any_of`` themselves (text without it cannot match) and
    then call the compiled pattern, so short strings pay almost nothing extra. Longer
    strings go to ``search_long`` / ``iter_long``, which apply the analysis, or are re's
    own methods where long text gets no shortcut.
    """

    __slots__ = (
        "pattern",
        "facts",
        "needle",
        "any_of",
        "jump",
        "p_search",
        "p_finditer",
        "search_long",
        "iter_long",
        "_scan",
        "_tail",
        "_long_needle",
        "_skips",
    )

    def __init__(self, pattern: Pattern[str]) -> None:
        self.pattern = pattern
        self.facts = facts = facts_for(pattern)
        self.needle = facts.needle
        # several texts cost a check each: only where re's own scan is slower
        self.any_of = facts.any_of if facts.check else None
        # on long text, needle in text is a scan of its own: only where re's is slower
        self._long_needle = facts.needle if facts.check else None
        self._scan = facts.scan
        self._tail = facts.tail
        self._skips = facts.scan is not None or facts.tail is not None  # skips text
        self.jump: Optional[int] = None  # None: long strings need nothing different
        if (
            facts.scan is not None
            or facts.tail is not None
            or self.any_of is not None
            or self._long_needle != facts.needle
        ):
            self.jump = SHORT
        self.p_search = pattern.search
        self.p_finditer = pattern.finditer
        # ``pattern.search(string)`` and ``pattern.finditer(string)`` for strings longer
        # than ``jump``. Where long text gets no shortcut (it only skips the needle
        # check, which re's own scan makes redundant), they are re's methods themselves.
        self.search_long: Callable[[str], Optional[Match[str]]] = self._search_long
        self.iter_long: Callable[[str], Iterator[Match[str]]] = self._iter_long
        if not self._skips and self.any_of is None and self._long_needle is None:
            self.search_long = pattern.search
            self.iter_long = pattern.finditer

    def iter_from(self, string: str, pos: int = 0) -> Iterator[Match[str]]:
        """``pattern.finditer(string, pos)``, jumping ahead where the analysis allows."""
        p = self.pattern
        if type(string) is not str or len(string) - pos <= SHORT:
            return p.finditer(string, pos)
        tail = self._tail
        if tail is not None:
            return p.finditer(string, max(pos, len(string) - tail))
        scan = self._scan
        if scan is None:
            return p.finditer(string, pos)
        return _matches(p, scan, string, pos)

    def search_from(self, string: str, pos: int = 0) -> Optional[Match[str]]:
        """``pattern.search(string, pos)``, jumping ahead where the analysis allows."""
        p = self.pattern
        if type(string) is not str or len(string) - pos <= SHORT:
            return p.search(string, pos)
        tail = self._tail
        if tail is not None:
            return p.search(string, max(pos, len(string) - tail))
        scan = self._scan
        if scan is None:
            return p.search(string, pos)
        for m in _matches(p, scan, string, pos):
            return m
        return None

    def rejects(self, string: str) -> bool:
        """``True`` if ``string`` lacks text every match needs (checked where it pays)."""
        if type(string) is not str:
            return False  # re reports the error
        needle = self.needle if len(string) <= SHORT else self._long_needle
        if needle is not None:
            return needle not in string
        any_of = self.any_of
        return any_of is not None and not has_any(string, any_of)

    def _search_long(self, string: str) -> Optional[Match[str]]:
        if type(string) is not str:
            return self.p_search(string)  # re reports the error
        needle = self._long_needle
        if needle is not None:
            if needle not in string:
                return None
        elif self.any_of is not None and not has_any(string, self.any_of):
            return None
        tail = self._tail
        if tail is not None:
            return self.p_search(string, max(0, len(string) - tail))
        scan = self._scan
        if scan is None:
            return self.p_search(string)
        for m in _matches(self.pattern, scan, string, 0):
            return m
        return None

    def _iter_long(self, string: str) -> Iterator[Match[str]]:
        if type(string) is not str:
            return self.p_finditer(string)  # re reports the error
        needle = self._long_needle
        if needle is not None:
            if needle not in string:
                return iter(())
        elif self.any_of is not None and not has_any(string, self.any_of):
            return iter(())
        tail = self._tail
        if tail is not None:
            return self.p_finditer(string, max(0, len(string) - tail))
        scan = self._scan
        if scan is None:
            return self.p_finditer(string)
        return _matches(self.pattern, scan, string, 0)

    def finditer(self, string: str) -> Iterator[Match[str]]:
        if self.rejects(string):
            return iter(())
        return self.iter_from(string)

    def search(self, string: str) -> Optional[Match[str]]:
        if self.rejects(string):
            return None
        return self.search_from(string)

    def findall(self, string: str) -> List[Any]:
        if self.rejects(string):
            return []
        p = self.pattern
        if not self._skips or type(string) is not str or len(string) <= SHORT:
            return p.findall(string)
        it = self.iter_from(string)
        groups = p.groups
        if groups == 0:
            return [m.group() for m in it]
        if groups == 1:
            return [m.group(1) or "" for m in it]
        return [m.groups("") for m in it]

    def subn(
        self, repl: Union[str, Callable[[Match[str]], str]], string: str, count: int = 0
    ) -> Tuple[str, int]:
        p = self.pattern
        literal = type(repl) is str and "\\" not in repl
        if type(string) is not str or count < 0 or not (literal or callable(repl)):
            return p.subn(repl, string, count)  # templates are checked even without matches
        if self.rejects(string):
            return string, 0
        if not self._skips or len(string) <= SHORT:
            return p.subn(repl, string, count)
        out: List[str] = []
        last = n = 0
        for m in self.iter_from(string):
            out.append(string[last : m.start()])
            out.append(repl if literal else repl(m))  # type: ignore[arg-type,operator]
            last = m.end()
            n += 1
            if n == count:
                break
        if not n:
            return string, 0
        out.append(string[last:])
        return "".join(out), n

    def split(self, string: str, maxsplit: int = 0) -> List[Any]:
        p = self.pattern
        if type(string) is not str or maxsplit < 0:
            return p.split(string, maxsplit)
        if self.rejects(string):
            return [string]
        if not self._skips or len(string) <= SHORT:
            return p.split(string, maxsplit)
        out: List[Any] = []
        last = n = 0
        groups = p.groups
        for m in self.iter_from(string):
            out.append(string[last : m.start()])
            if groups:
                out.extend(m.groups())
            last = m.end()
            n += 1
            if n == maxsplit:
                break
        out.append(string[last:])
        return out


_FACTS: Dict[Tuple[str, int], Facts] = {}
_NONE = Facts(None, None, None)


def facts_for(pattern: Pattern[str]) -> Facts:
    """The (cached) analysis of a compiled pattern."""
    key = (pattern.pattern, pattern.flags)
    facts = _FACTS.get(key)
    if facts is None:
        try:
            facts = analyze(pattern.pattern, pattern.flags)
        except Exception:  # syntax the analysis does not model: no shortcuts
            facts = _NONE
        if len(_FACTS) >= 512:
            _FACTS.clear()
        _FACTS[key] = facts
    return facts
