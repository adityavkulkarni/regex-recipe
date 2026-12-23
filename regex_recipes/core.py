"""Core building blocks: the :class:`Component` base class and structural components.

Every pattern is a tree of components. A component renders itself for a given
regex flavor (``_emit``) and reports its *precedence kind* so that parents know
when a non-capturing group is needed. That is what makes ``Str("ab").one_or_more()``
render as ``(?:ab)+`` rather than the wrong ``ab+``.
"""

from __future__ import annotations

import copy
import re
from typing import (
    Any,
    Callable,
    Dict,
    Iterator,
    List,
    Match,
    Pattern,
    Tuple,
    TypeVar,
    Union,
)
from typing import Optional as _Opt
from typing import Sequence as _Seq

from regex_recipes import _scan
from regex_recipes.flavors import PYTHON, Flavor, get_flavor

__all__ = [
    "Component",
    "ComponentLike",
    "coerce",
    "Str",
    "Raw",
    "AllChars",
    "AnyChar",
    "Sequence",
    "Either",
    "OneOf",
    "Repeat",
    "ZeroOrMore",
    "OneOrMore",
    "Optional",
    "Group",
    "NonCapturingGroup",
    "NamedGroup",
    "Atomic",
    "BackRef",
    "StartOfLine",
    "EndOfLine",
    "StartOfString",
    "EndOfString",
    "WordBoundary",
    "NotWordBoundary",
    "Lookahead",
    "NegativeLookahead",
    "Lookbehind",
    "NegativeLookbehind",
    "Labeled",
    "Standalone",
    "Regex",
]

# --------------------------------------------------------------------------------------
# Precedence kinds
# --------------------------------------------------------------------------------------

#: Can take a quantifier directly: ``a``, ``\d``, ``[a-z]``, ``(...)``.
ATOM = "atom"
#: Concatenation or an already-quantified expression: ``ab``, ``a+``. Needs ``(?:...)``
#: before a quantifier is applied.
COMPOUND = "compound"
#: A top-level alternation ``a|b``. Needs ``(?:...)`` when concatenated or quantified.
ALTERNATION = "alternation"
#: Zero-width assertion: ``^``, ``$``, ``\b``, lookarounds.
ASSERTION = "assertion"

ComponentLike = Union["Component", str]
_C = TypeVar("_C", bound="Component")


class _Ctx:
    """Rendering context passed down the component tree."""

    __slots__ = ("flavor", "verbose")

    def __init__(self, flavor: Flavor = PYTHON, verbose: bool = False) -> None:
        self.flavor = flavor
        self.verbose = verbose


class _Unset:
    def __repr__(self) -> str:
        return "<unset>"


_UNSET: Any = _Unset()

# --------------------------------------------------------------------------------------
# Escaping helpers
# --------------------------------------------------------------------------------------

_META = frozenset(".^$*+?()[]{}|\\")
_CLASS_META = frozenset("\\]^-[")
_CONTROL = {"\n": r"\n", "\r": r"\r", "\t": r"\t", "\f": r"\f", "\v": r"\x0b"}


def _escape_control(ch: str) -> _Opt[str]:
    if ch in _CONTROL:
        return _CONTROL[ch]
    code = ord(ch)
    if code < 0x20 or code == 0x7F:
        return f"\\x{code:02x}"
    return None


def escape_literal(text: str, ctx: _Ctx) -> str:
    """Escape ``text`` so it matches literally in every supported flavor.

    Only regex metacharacters are escaped (unlike :func:`re.escape`), which keeps the
    output readable and valid in strict dialects such as JavaScript's ``u`` mode.
    """
    out: List[str] = []
    for ch in text:
        if ch in _META:
            out.append("\\" + ch)
            continue
        control = _escape_control(ch)
        if control is not None:
            out.append(control)
        elif ctx.verbose and ch in " #":
            out.append("\\" + ch)
        else:
            out.append(ch)
    return "".join(out)


def escape_class_char(ch: str) -> str:
    """Escape one character for use inside ``[...]``."""
    if ch in _CLASS_META:
        return "\\" + ch
    control = _escape_control(ch)
    if control is not None:
        return control
    if ch == " ":
        return " "
    return ch


def _quote(text: str) -> str:
    """Quote text for human-readable explanations."""
    shown = "".join(_CONTROL.get(ch, ch) for ch in text).replace('"', '\\"')
    return f'"{shown}"'


# --------------------------------------------------------------------------------------
# Raw pattern analysis
# --------------------------------------------------------------------------------------


def _skip_class(p: str, i: int) -> int:
    """Given ``p[i] == '['``, return the index just past the closing ``]``."""
    j = i + 1
    n = len(p)
    if j < n and p[j] == "^":
        j += 1
    if j < n and p[j] == "]":
        j += 1
    while j < n and p[j] != "]":
        j += 2 if p[j] == "\\" else 1
    return min(j + 1, n)


def _skip_group(p: str, i: int) -> int:
    """Given ``p[i] == '('``, return the index just past the matching ``)``."""
    depth = 0
    j = i
    n = len(p)
    while j < n:
        c = p[j]
        if c == "\\":
            j += 2
            continue
        if c == "[":
            j = _skip_class(p, j)
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    return n


_QUANT_BRACE = re.compile(r"\{\d*(?:,\d*)?\}")
_ASSERT_ESCAPES = frozenset("bBAZzG")


def _analyze_raw(p: str) -> str:
    """Classify a hand-written pattern string by precedence kind (conservatively)."""
    if not p:
        return COMPOUND
    tokens = 0
    assertions = 0
    quantified = False
    i = 0
    n = len(p)
    while i < n:
        c = p[i]
        if c == "|":
            return ALTERNATION
        if c == "\\":
            if i + 1 >= n:
                return COMPOUND
            nxt = p[i + 1]
            j = i + 2
            if nxt == "x":
                j = p.find("}", i) + 1 if p[i + 2 : i + 3] == "{" else i + 4
            elif nxt == "u":
                j = i + 6
            elif nxt == "U":
                j = i + 10
            elif nxt in "NpPkg" and p[i + 2 : i + 3] in ("{", "<"):
                close = "}" if p[i + 2] == "{" else ">"
                j = p.find(close, i) + 1 or n
            elif nxt in "pP":
                j = i + 3
            elif nxt.isdigit():
                while j < n and p[j].isdigit():
                    j += 1
            if nxt in _ASSERT_ESCAPES:
                assertions += 1
            tokens += 1
            i = max(j, i + 2)
        elif c == "[":
            tokens += 1
            i = _skip_class(p, i)
        elif c == "(":
            end = _skip_group(p, i)
            if p.startswith(("(?=", "(?!", "(?<=", "(?<!"), i):
                assertions += 1
            tokens += 1
            i = end
        elif c in "*+?":
            quantified = True
            i += 1
        elif c == "{" and _QUANT_BRACE.match(p, i):
            quantified = True
            i = _QUANT_BRACE.match(p, i).end()  # type: ignore[union-attr]
        elif c in "^$":
            tokens += 1
            assertions += 1
            i += 1
        else:
            tokens += 1
            i += 1
    if tokens == 1 and not quantified:
        return ASSERTION if assertions else ATOM
    return COMPOUND


# --------------------------------------------------------------------------------------
# Coercion
# --------------------------------------------------------------------------------------


def coerce(value: Any) -> Component:
    """Turn ``value`` into a component.

    * components are returned unchanged;
    * ``str`` becomes a literal :class:`Str` (special characters are escaped);
    * a compiled :class:`re.Pattern` becomes :class:`Raw` (keeping its flags);
    * anything with a ``__regex_component__()`` method (such as :class:`Builder`)
      is converted by calling it.
    """
    if isinstance(value, Component):
        return value
    if isinstance(value, str):
        return Str(value)
    if isinstance(value, Pattern):
        raw = Raw(value.pattern)
        extra = value.flags & ~re.UNICODE
        return Regex(raw, flags=extra) if extra else raw
    hook = getattr(value, "__regex_component__", None)
    if callable(hook):
        result = hook()
        if isinstance(result, Component):
            return result
    raise TypeError(f"Expected a regex component or a str, got {type(value).__name__}: {value!r}")


def _coerce_all(values: _Seq[Any]) -> Tuple[Component, ...]:
    return tuple(coerce(v) for v in values)


def _flatten_sequence(values: _Seq[Any]) -> Tuple[Component, ...]:
    parts: List[Component] = []
    for value in values:
        comp = coerce(value)
        if type(comp) is Sequence:
            parts.extend(comp._parts)
        else:
            parts.append(comp)
    return tuple(parts)


def _join(parts: _Seq[Component], ctx: _Ctx) -> str:
    """Concatenate rendered parts, grouping alternations and disambiguating backrefs."""
    many = len(parts) > 1
    out: List[str] = []
    prev: _Opt[Component] = None
    for part in parts:
        text = part._emit(ctx)
        if many and part._kind() == ALTERNATION:
            text = f"(?:{text})"
        if out and isinstance(prev, BackRef) and isinstance(prev.ref, int) and text[:1].isdigit():
            out[-1] = f"(?:{out[-1]})"
        out.append(text)
        prev = part
    return "".join(out)


def _sequence_kind(parts: _Seq[Component]) -> str:
    if len(parts) == 1:
        return parts[0]._kind()
    return COMPOUND


def _check_count(name: str, value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if value < 0:
        raise ValueError(f"{name} must be >= 0, got {value}")
    return value


# --------------------------------------------------------------------------------------
# Base class
# --------------------------------------------------------------------------------------


def _seq_exact(parts: _Seq[Component]) -> _Opt[str]:
    texts = []
    for part in parts:
        exact = part._exact()
        if exact is None:
            return None
        texts.append(exact)
    return "".join(texts)


def _seq_literals(parts: _Seq[Component]) -> List[str]:
    """Required literals of a sequence; adjacent exact parts are joined ("http" + "://")."""
    found: List[str] = []
    run: List[str] = []
    for part in parts:
        exact = part._exact()
        if exact is not None:
            run.append(exact)
            continue
        if run:
            found.append("".join(run))
            run = []
        found.extend(part._literals())
    if run:
        found.append("".join(run))
    return [text for text in found if text]


def _leading_text(component: Component) -> str:
    """Exact text every match starts with ("" if none): CPython's ``re`` already scans
    ahead for such a prefix at C speed."""
    parts = component._parts if isinstance(component, (Sequence, Regex, _Container)) else ()
    if isinstance(component, Regex) and component._flags & re.IGNORECASE:
        return ""
    if isinstance(component, _Lookaround):
        return ""
    if not parts:
        return component._exact() or ""
    out = []
    for part in parts:
        exact = part._exact()
        if exact is None:
            out.append(_leading_text(part))
            break
        out.append(exact)
    return "".join(out)


def _rarity(text: str) -> int:
    """Rough score of how rarely ``text`` occurs in ordinary text (higher = rarer)."""
    return sum(1 if ch.isalnum() or ch in " .-_/,\n" else 4 for ch in text)


class Component:
    """Base class for every pattern building block.

    Components are immutable values: combine them with ``+`` (sequence) and ``|``
    (alternation), quantify them with methods such as :meth:`one_or_more`, and use the
    matching methods (:meth:`search`, :meth:`fullmatch`, ...) directly.
    """

    _parts: Tuple[Component, ...] = ()

    # -- rendering -------------------------------------------------------------------

    def _emit(self, ctx: _Ctx) -> str:
        # Backwards compatibility: subclasses written for 0.1 only override build().
        if type(self).build is not Component.build:
            return self.build()
        raise NotImplementedError(f"{type(self).__name__} must implement _emit()")

    def _emit_root(self, ctx: _Ctx) -> str:
        return self._emit(ctx)

    def _kind(self) -> str:
        return _analyze_raw(self._emit(_Ctx()))

    # -- literal analysis: lets matching skip text that cannot contain a match --------

    def _exact(self) -> _Opt[str]:
        """The exact text this always matches (case-sensitively), or ``None``."""
        return None

    def _literals(self) -> List[str]:
        """Strings that appear in every match (case-sensitively)."""
        exact = self._exact()
        return [exact] if exact else []

    def build(self, flavor: Union[str, Flavor] = "python") -> str:
        """Render the pattern string (Python syntax unless ``flavor`` is given)."""
        return self._emit_root(_Ctx(get_flavor(flavor)))

    @property
    def pattern(self) -> str:
        """The pattern string in Python syntax."""
        return self.build()

    def __str__(self) -> str:
        return self.build()

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.build()!r})"

    # -- composition -----------------------------------------------------------------

    def __add__(self, other: ComponentLike) -> Sequence:
        return Sequence(self, other)

    def __radd__(self, other: ComponentLike) -> Sequence:
        return Sequence(other, self)

    def __or__(self, other: ComponentLike) -> Component:
        return Either(self, other)

    def __ror__(self, other: ComponentLike) -> Component:
        return Either(other, self)

    # -- quantifiers -----------------------------------------------------------------

    def repeat(self, min: int, max: Any = _UNSET, *, lazy: bool = False) -> Repeat:
        """Repeat ``min`` times exactly, or ``min`` to ``max`` times.

        ``repeat(3)`` is ``{3}``, ``repeat(2, 5)`` is ``{2,5}`` and ``repeat(2, None)``
        is ``{2,}`` (no upper bound).
        """
        upper = min if max is _UNSET else max
        return Repeat(self, min=min, max=upper, lazy=lazy)

    def times(self, n: int) -> Repeat:
        """Exactly ``n`` times: ``{n}``."""
        return Repeat(self, min=n, max=n)

    def at_least(self, n: int, *, lazy: bool = False) -> Repeat:
        """``n`` or more times: ``{n,}``."""
        return Repeat(self, min=n, max=None, lazy=lazy)

    def at_most(self, n: int, *, lazy: bool = False) -> Repeat:
        """Zero to ``n`` times: ``{0,n}``."""
        return Repeat(self, min=0, max=n, lazy=lazy)

    def between(self, low: int, high: int, *, lazy: bool = False) -> Repeat:
        """``low`` to ``high`` times (inclusive): ``{low,high}``."""
        return Repeat(self, min=low, max=high, lazy=lazy)

    def zero_or_more(self, *, lazy: bool = False) -> ZeroOrMore:
        """Zero or more times: ``*`` (``*?`` when ``lazy``)."""
        return ZeroOrMore(self, lazy=lazy)

    def one_or_more(self, *, lazy: bool = False) -> OneOrMore:
        """One or more times: ``+`` (``+?`` when ``lazy``)."""
        return OneOrMore(self, lazy=lazy)

    def optional(self, *, lazy: bool = False) -> Optional:
        """Zero or one time: ``?`` (``??`` when ``lazy``)."""
        return Optional(self, lazy=lazy)

    # -- groups and assertions -------------------------------------------------------

    def capture(self, name: _Opt[str] = None) -> Component:
        """Wrap in a capturing group, named if ``name`` is given."""
        return NamedGroup(name, self) if name is not None else Group(self)

    def followed_by(self, other: ComponentLike) -> Sequence:
        """This, only if followed by ``other`` (lookahead, not consumed)."""
        return Sequence(self, Lookahead(other))

    def not_followed_by(self, other: ComponentLike) -> Sequence:
        """This, only if not followed by ``other``."""
        return Sequence(self, NegativeLookahead(other))

    def preceded_by(self, other: ComponentLike) -> Sequence:
        """This, only if preceded by ``other`` (lookbehind)."""
        return Sequence(Lookbehind(other), self)

    def not_preceded_by(self, other: ComponentLike) -> Sequence:
        """This, only if not preceded by ``other``."""
        return Sequence(NegativeLookbehind(other), self)

    def labeled(self, description: str) -> Labeled:
        """Attach a human-readable description used by :meth:`explain`."""
        return Labeled(self, description)

    def standalone(self, boundary: _Opt[ComponentLike] = None) -> Standalone:
        """Only match where this isn't glued to a longer word or number.

        ``NumberRange(0, 255).standalone()`` finds ``25`` in ``"25 apples"`` but not
        in ``"256"``. See :class:`Standalone`.
        """
        return Standalone(self, boundary=boundary)

    # -- tree transforms -------------------------------------------------------------

    def _after_copy(self) -> None:
        """Drop derived state cached on the instance (called on every copy)."""
        self.__dict__.pop("_regex_cache", None)

    def _clone(self: _C) -> _C:
        new = copy.copy(self)
        new._after_copy()
        return new

    def _transform(self, fn: Callable[[Component], Component]) -> Component:
        if not self._parts:
            return fn(self)
        new = self._clone()
        new._parts = tuple(p._transform(fn) for p in self._parts)
        return fn(new)

    def without_captures(self) -> Component:
        """Return a copy where every capturing group becomes non-capturing.

        Useful when reusing a pattern that has named groups more than once in the same
        regex (duplicate group names are an error).
        """

        def strip(c: Component) -> Component:
            if isinstance(c, BackRef):
                raise ValueError("Cannot remove captures from a pattern with backreferences")
            if isinstance(c, (Group, NamedGroup)):
                return NonCapturingGroup(*c._parts)
            return c

        return self._transform(strip)

    def prefix_names(self, prefix: str) -> Component:
        """Return a copy with every named group (and named backreference) renamed to
        ``prefix + name``, so the same pattern can be used twice in one regex."""

        def rename(c: Component) -> Component:
            if isinstance(c, NamedGroup):
                return NamedGroup(prefix + c.name, *c._parts)
            if isinstance(c, BackRef) and isinstance(c.ref, str):
                return BackRef(prefix + c.ref)
            return c

        return self._transform(rename)

    # -- matching (delegates to a compiled re.Pattern) -------------------------------

    def _as_regex(self) -> Regex:
        # Components are immutable, so the wrapping Regex (and its compiled pattern) is
        # cached on the instance; copies drop it in _after_copy().
        rx: _Opt[Regex] = self.__dict__.get("_regex_cache")
        if rx is None:
            rx = Regex(self)
            self.__dict__["_regex_cache"] = rx
        return rx

    def compile(self, flags: int = 0) -> Pattern[str]:
        """Compile to a :class:`re.Pattern` (cached)."""
        return self._as_regex().compile(flags)

    def validate(self) -> None:
        """Raise :class:`ValueError` if the pattern does not compile in Python."""
        try:
            self.compile()
        except re.error as exc:
            raise ValueError(f"Invalid regex pattern {self.build()!r}: {exc}") from exc

    def match(self, string: str, flags: int = 0) -> _Opt[Match[str]]:
        """Match at the beginning of ``string``."""
        return self._as_regex().match(string, flags)

    def fullmatch(self, string: str, flags: int = 0) -> _Opt[Match[str]]:
        """Match the whole of ``string``."""
        return self._as_regex().fullmatch(string, flags)

    def search(self, string: str, flags: int = 0) -> _Opt[Match[str]]:
        """Find the first match anywhere in ``string``."""
        return self._as_regex().search(string, flags)

    def test(self, string: str, flags: int = 0) -> bool:
        """``True`` if the pattern matches anywhere in ``string``."""
        return self._as_regex().test(string, flags)

    def findall(self, string: str, flags: int = 0) -> List[Any]:
        """Like :func:`re.findall` (returns groups when the pattern has groups)."""
        return self._as_regex().findall(string, flags)

    def extract(self, string: str, flags: int = 0) -> List[str]:
        """Every whole match in ``string`` as a list of strings (ignores groups)."""
        return self._as_regex().extract(string, flags)

    def finditer(self, string: str, flags: int = 0) -> Iterator[Match[str]]:
        """Iterate over all non-overlapping matches."""
        return self._as_regex().finditer(string, flags)

    def sub(
        self,
        repl: Union[str, Callable[[Match[str]], str]],
        string: str,
        count: int = 0,
        flags: int = 0,
    ) -> str:
        """Replace matches with ``repl``."""
        return self._as_regex().sub(repl, string, count, flags)

    def subn(
        self,
        repl: Union[str, Callable[[Match[str]], str]],
        string: str,
        count: int = 0,
        flags: int = 0,
    ) -> Tuple[str, int]:
        """Replace matches and return ``(new_string, number_of_replacements)``."""
        return self._as_regex().subn(repl, string, count, flags)

    def split(self, string: str, maxsplit: int = 0, flags: int = 0) -> List[Any]:
        """Split ``string`` by occurrences of the pattern."""
        return self._as_regex().split(string, maxsplit, flags)

    # -- flags -----------------------------------------------------------------------

    def with_flags(self, flags: int) -> Regex:
        """Return a :class:`Regex` with additional :mod:`re` flags."""
        return self._as_regex().with_flags(flags)

    def ignore_case(self) -> Regex:
        """Case-insensitive matching (``re.IGNORECASE``)."""
        return self.with_flags(re.IGNORECASE)

    def multiline(self) -> Regex:
        """``^`` and ``$`` match at every line (``re.MULTILINE``)."""
        return self.with_flags(re.MULTILINE)

    def dotall(self) -> Regex:
        """``.`` also matches newlines (``re.DOTALL``)."""
        return self.with_flags(re.DOTALL)

    def verbose(self) -> Regex:
        """Set ``re.VERBOSE`` (literals are escaped so they still match exactly)."""
        return self.with_flags(re.VERBOSE)

    def ascii(self) -> Regex:
        r"""``\d``, ``\w`` and ``\s`` match ASCII only (``re.ASCII``)."""
        return self.with_flags(re.ASCII)

    # -- export and explanation ------------------------------------------------------

    def to(self, flavor: Union[str, Flavor]) -> str:
        """Export for another regex flavor, ready to paste.

        Flags are embedded inline (``(?i)...``), except for JavaScript, which gets a
        ``/pattern/flags`` literal. Raises :class:`UnsupportedFeatureError` when the
        flavor cannot express the pattern.
        """
        return self._as_regex()._export(get_flavor(flavor))

    def to_code(self, flavor: Union[str, Flavor] = "python") -> str:
        """A copy-paste code snippet that compiles this pattern in ``flavor``."""
        from regex_recipes.export import code_snippet

        return code_snippet(self._as_regex(), get_flavor(flavor))

    def explain(self) -> str:
        """Describe the pattern in plain English, one element per line."""
        lines: List[str] = []
        self._explain(lines, 0, root=True)
        return "\n".join(lines)

    def _describe(self) -> str:
        return f"the pattern {self.build()}"

    def _explain(self, out: List[str], depth: int, root: bool = False) -> None:
        out.append("  " * depth + "- " + self._describe())
        for part in self._parts:
            part._explain(out, depth + 1)

    def _explain_wrapper(self, out: List[str], depth: int, prefix: str) -> None:
        """Explain a single-child wrapper, inline when the child is a leaf."""
        child = self._parts[0] if len(self._parts) == 1 else Sequence(*self._parts)
        if _is_leaf(child):
            out.append("  " * depth + f"- {prefix} {child._describe()}")
        else:
            out.append("  " * depth + f"- {prefix.rstrip(':')}:")
            child._explain(out, depth + 1)


def _is_leaf(c: Component) -> bool:
    return not c._parts or isinstance(c, Labeled)


# --------------------------------------------------------------------------------------
# Literals
# --------------------------------------------------------------------------------------


class Str(Component):
    """Literal text; regex special characters are escaped."""

    def __init__(self, text: str) -> None:
        if not isinstance(text, str):
            raise TypeError(f"Str expects a str, got {type(text).__name__}")
        self.text = text

    def _emit(self, ctx: _Ctx) -> str:
        return escape_literal(self.text, ctx)

    def _exact(self) -> _Opt[str]:
        return self.text

    def _kind(self) -> str:
        return ATOM if len(self.text) == 1 else COMPOUND

    def _describe(self) -> str:
        noun = "character" if len(self.text) == 1 else "text"
        return f"the {noun} {_quote(self.text)}"


class Raw(Component):
    """A hand-written regex fragment, inserted without escaping."""

    def __init__(self, pattern: str) -> None:
        if not isinstance(pattern, str):
            raise TypeError(f"Raw expects a str, got {type(pattern).__name__}")
        self._raw = pattern

    def _emit(self, ctx: _Ctx) -> str:
        return self._raw

    def _kind(self) -> str:
        kind: _Opt[str] = self.__dict__.get("_raw_kind")
        if kind is None:
            kind = self.__dict__["_raw_kind"] = _analyze_raw(self._raw)
        return kind

    def _describe(self) -> str:
        return f"the raw pattern {self._raw}"


class AllChars(Component):
    """Any character except a newline (``.``); with ``dotall()`` it matches newlines too."""

    def _emit(self, ctx: _Ctx) -> str:
        return "."

    def _kind(self) -> str:
        return ATOM

    def _describe(self) -> str:
        return "any character except a newline"


#: Alias of :class:`AllChars`.
AnyChar = AllChars

# --------------------------------------------------------------------------------------
# Sequence and alternation
# --------------------------------------------------------------------------------------


class Sequence(Component):
    """Components that must match one after another."""

    def __init__(self, *components: ComponentLike) -> None:
        self._parts = _flatten_sequence(components)

    @property
    def components(self) -> List[Component]:
        return list(self._parts)

    def _emit(self, ctx: _Ctx) -> str:
        return _join(self._parts, ctx)

    def _exact(self) -> _Opt[str]:
        return _seq_exact(self._parts)

    def _literals(self) -> List[str]:
        return _seq_literals(self._parts)

    def _kind(self) -> str:
        return _sequence_kind(self._parts)

    def _explain(self, out: List[str], depth: int, root: bool = False) -> None:
        for part in self._parts:
            part._explain(out, depth)


class Either(Component):
    """Alternation: matches any one of the options, rendered as ``(?:a|b|c)``."""

    _min_options = 2

    def __init__(self, *components: ComponentLike) -> None:
        if len(components) < self._min_options:
            raise ValueError(f"{type(self).__name__} requires at least {self._min_options} options")
        parts: List[Component] = []
        for comp in _coerce_all(components):
            if type(comp) is Either or (isinstance(comp, OneOf) and comp._words is None):
                parts.extend(comp._parts)
            else:
                parts.append(comp)
        self._parts = tuple(parts)

    @property
    def components(self) -> List[Component]:
        return list(self._parts)

    def _emit(self, ctx: _Ctx) -> str:
        return "(?:" + self._emit_bare(ctx) + ")"

    def _emit_bare(self, ctx: _Ctx) -> str:
        """The alternatives without the surrounding group (for use inside a group)."""
        return "|".join(p._emit(ctx) for p in self._parts)

    def _exact(self) -> _Opt[str]:
        return self._parts[0]._exact() if len(self._parts) == 1 else None

    def _kind(self) -> str:
        return ATOM

    def _describe(self) -> str:
        return "one of:"

    def _explain(self, out: List[str], depth: int, root: bool = False) -> None:
        pad = "  " * depth
        if all(isinstance(p, Str) for p in self._parts):
            words = ", ".join(_quote(p.text) for p in self._parts)  # type: ignore[attr-defined]
            out.append(f"{pad}- one of the texts {words}")
            return
        out.append(f"{pad}- one of:")
        for part in self._parts:
            if isinstance(part, Sequence) and len(part._parts) > 1:
                out.append(f"{pad}  - in sequence:")
                part._explain(out, depth + 2)
            else:
                part._explain(out, depth + 1)


class OneOf(Either):
    """Alternation built from strings and/or components.

    Plain strings are matched literally and tried longest first, so
    ``OneOf("cat", "category")`` matches the whole word ``category``.

    With many plain strings (``TRIE_THRESHOLD`` or more, or ``optimize=True``) the
    options are rendered as a prefix tree: ``ca(?:t(?:egory)?|[br])`` instead of
    ``category|cat|car|cab``. It matches exactly the same text, in the same
    longest-first order, but the engine no longer tries every option one by one, which
    makes searching for thousands of keywords several times faster.
    """

    _min_options = 1
    #: Number of plain-string options from which the prefix-tree rendering is used.
    TRIE_THRESHOLD = 8

    def __init__(
        self,
        *options: Union[ComponentLike, _Seq[str]],
        optimize: _Opt[bool] = None,
    ) -> None:
        flat: List[Any] = []
        for opt in options:
            if isinstance(opt, (list, tuple, set, frozenset)):
                flat.extend(opt)
            else:
                flat.append(opt)
        self._words: _Opt[Tuple[str, ...]] = None
        if flat and all(isinstance(o, str) for o in flat):
            flat = sorted(dict.fromkeys(flat), key=len, reverse=True)
            use_trie = len(flat) >= self.TRIE_THRESHOLD if optimize is None else optimize
            if use_trie:
                self._words = tuple(flat)
        elif optimize:
            raise ValueError("optimize=True needs plain-string options")
        super().__init__(*flat)

    def _emit(self, ctx: _Ctx) -> str:
        if self._words is None:
            return super()._emit(ctx)
        return _trie_pattern(self._words, ctx)

    def _emit_bare(self, ctx: _Ctx) -> str:
        if self._words is None:
            return super()._emit_bare(ctx)
        body = _trie_pattern(self._words, ctx)
        if body.startswith("(?:") and _skip_group(body, 0) == len(body):
            return body[3:-1]
        return body


# A trie node maps a character to its child node; the key None marks "a word ends here".
_TrieNode = Dict[_Opt[str], Any]


def _trie_pattern(words: _Seq[str], ctx: _Ctx) -> str:
    """Render literal ``words`` as a compact, longest-first prefix-tree pattern."""
    root: _TrieNode = {}
    for word in words:
        node = root
        for ch in word:
            node = node.setdefault(ch, {})
        node[None] = True
    body = _trie_node(root, ctx)
    if _analyze_raw(body) == ATOM:
        return body
    return f"(?:{body})"


def _trie_node(node: _TrieNode, ctx: _Ctx) -> str:
    branches: List[str] = []
    singles: List[str] = []
    for ch in sorted(k for k in node if k is not None):
        chain = [ch]
        child = node[ch]
        while len(child) == 1 and None not in child:  # collapse unary chains
            ((nxt, child),) = child.items()
            chain.append(nxt)
        if len(child) == 1:  # only the end marker: a leaf
            if len(chain) == 1:
                singles.append(ch)
            else:
                branches.append(escape_literal("".join(chain), ctx))
        else:
            branches.append(escape_literal("".join(chain), ctx) + _trie_node(child, ctx))
    if singles:
        if len(singles) == 1:
            branches.append(escape_literal(singles[0], ctx))
        else:
            branches.append("[" + "".join(escape_class_char(c) for c in singles) + "]")
    if not branches:
        return ""
    optional = None in node
    if len(branches) == 1:
        body = branches[0]
        if not optional:
            return body
        return body + "?" if _analyze_raw(body) == ATOM else f"(?:{body})?"
    return "(?:" + "|".join(branches) + ")" + ("?" if optional else "")


# --------------------------------------------------------------------------------------
# Quantifiers
# --------------------------------------------------------------------------------------


class Repeat(Component):
    """Bounded repetition ``{min,max}``; ``max=None`` means no upper bound."""

    def __init__(
        self,
        component: ComponentLike,
        min: int = 0,
        max: _Opt[int] = None,
        *,
        lazy: bool = False,
    ) -> None:
        low = _check_count("min", min)
        if max is not None:
            _check_count("max", max)
            if max < low:
                raise ValueError(f"max must be >= min, got min={low}, max={max}")
        self._parts = (coerce(component),)
        self.min = low
        self.max = max
        self.is_lazy = lazy

    @property
    def component(self) -> Component:
        return self._parts[0]

    def lazy(self) -> Repeat:
        """Match as few times as possible (non-greedy)."""
        new = self._clone()
        new.is_lazy = True
        return new

    def _quantifier(self) -> str:
        low, high = self.min, self.max
        if high is None:
            q = "*" if low == 0 else "+" if low == 1 else f"{{{low},}}"
        elif low == 0 and high == 1:
            q = "?"
        elif low == high:
            q = f"{{{low}}}"
        else:
            q = f"{{{low},{high}}}"
        return q + ("?" if self.is_lazy else "")

    def _emit(self, ctx: _Ctx) -> str:
        child = self._parts[0]
        inner = child._emit(ctx)
        if child._kind() != ATOM:
            inner = f"(?:{inner})"
        return inner + self._quantifier()

    def _exact(self) -> _Opt[str]:
        if self.max == self.min:
            inner = self._parts[0]._exact()
            if inner is not None:
                return inner * self.min
        return None

    def _literals(self) -> List[str]:
        if self.min < 1:
            return []
        exact = self._exact()
        return [exact] if exact else self._parts[0]._literals()

    def _kind(self) -> str:
        return COMPOUND

    def _phrase(self) -> str:
        low, high = self.min, self.max
        if high is None:
            text = (
                "zero or more times"
                if low == 0
                else "one or more times"
                if low == 1
                else f"at least {low} times"
            )
        elif low == 0 and high == 1:
            text = "optional"
        elif low == high:
            text = "exactly once" if low == 1 else f"exactly {low} times"
        elif low == 0:
            text = f"up to {high} times"
        else:
            text = f"between {low} and {high} times"
        return text + (" (as few as possible)" if self.is_lazy else "")

    def _describe(self) -> str:
        return self._phrase()

    def _explain(self, out: List[str], depth: int, root: bool = False) -> None:
        child = self._parts[0]
        pad = "  " * depth
        if _is_leaf(child):
            phrase = self._phrase()
            if phrase.startswith("optional"):
                out.append(f"{pad}- {child._describe()} ({phrase})")
            else:
                out.append(f"{pad}- {child._describe()}, {phrase}")
        else:
            out.append(f"{pad}- {self._phrase()}:")
            child._explain(out, depth + 1)


def _one(components: _Seq[ComponentLike], name: str) -> ComponentLike:
    if not components:
        raise ValueError(f"{name} needs at least one component")
    return components[0] if len(components) == 1 else Sequence(*components)


class ZeroOrMore(Repeat):
    """Zero or more times (``*``). Several arguments are repeated as one sequence."""

    def __init__(self, *components: ComponentLike, lazy: bool = False) -> None:
        super().__init__(_one(components, "ZeroOrMore"), 0, None, lazy=lazy)


class OneOrMore(Repeat):
    """One or more times (``+``). Several arguments are repeated as one sequence."""

    def __init__(self, *components: ComponentLike, lazy: bool = False) -> None:
        super().__init__(_one(components, "OneOrMore"), 1, None, lazy=lazy)


class Optional(Repeat):
    """Zero or one time (``?``). ``Optional(".", Digit().times(2))`` makes the whole
    sequence optional."""

    def __init__(self, *components: ComponentLike, lazy: bool = False) -> None:
        super().__init__(_one(components, "Optional"), 0, 1, lazy=lazy)


# --------------------------------------------------------------------------------------
# Groups
# --------------------------------------------------------------------------------------


class _Container(Component):
    """A component wrapping a sequence of child components."""

    def __init__(self, *components: ComponentLike) -> None:
        if not components:
            raise ValueError(f"{type(self).__name__} needs at least one component")
        self._parts = _flatten_sequence(components)

    @property
    def component(self) -> Component:
        return self._parts[0] if len(self._parts) == 1 else Sequence(*self._parts)

    def _exact(self) -> _Opt[str]:
        return _seq_exact(self._parts)

    def _literals(self) -> List[str]:
        return _seq_literals(self._parts)

    def _body(self, ctx: _Ctx) -> str:
        if len(self._parts) == 1:
            inner = self._parts[0]
            while isinstance(inner, Labeled):
                inner = inner._parts[0]
            if isinstance(inner, Either):
                return inner._emit_bare(ctx)  # (?P<x>a|b) rather than (?P<x>(?:a|b))
        return _join(self._parts, ctx)


class Group(_Container):
    """Capturing group ``(...)``."""

    def _emit(self, ctx: _Ctx) -> str:
        return f"({self._body(ctx)})"

    def _kind(self) -> str:
        return ATOM

    def _explain(self, out: List[str], depth: int, root: bool = False) -> None:
        self._explain_wrapper(out, depth, "captured as a group:")


class NonCapturingGroup(_Container):
    """Non-capturing group ``(?:...)``."""

    def _emit(self, ctx: _Ctx) -> str:
        return f"(?:{self._body(ctx)})"

    def _kind(self) -> str:
        return ATOM

    def _explain(self, out: List[str], depth: int, root: bool = False) -> None:
        for part in self._parts:
            part._explain(out, depth)


class NamedGroup(_Container):
    """Named capturing group, ``(?P<name>...)`` in Python syntax."""

    def __init__(self, name: str, *components: ComponentLike) -> None:
        if not isinstance(name, str) or not name.isidentifier():
            raise ValueError(f"Invalid group name: {name!r} (must be a valid identifier)")
        super().__init__(*components)
        self.name = name

    def _emit(self, ctx: _Ctx) -> str:
        ctx.flavor.check_group_name(self.name)
        return ctx.flavor.named_group_open.format(name=self.name) + self._body(ctx) + ")"

    def _kind(self) -> str:
        return ATOM

    def _explain(self, out: List[str], depth: int, root: bool = False) -> None:
        self._explain_wrapper(out, depth, f'captured as "{self.name}":')


class Atomic(_Container):
    """Atomic group ``(?>...)``: once matched, never backtracked into.

    Prevents catastrophic backtracking. Python supports it from 3.11.
    """

    def _emit(self, ctx: _Ctx) -> str:
        if not ctx.flavor.atomic_groups:
            raise ctx.flavor.unsupported("Atomic groups")
        return f"(?>{self._body(ctx)})"

    def _kind(self) -> str:
        return ATOM

    def _explain(self, out: List[str], depth: int, root: bool = False) -> None:
        self._explain_wrapper(out, depth, "atomically (no backtracking)")


class BackRef(Component):
    """Match the same text as an earlier group, by number or by name."""

    def __init__(self, ref: Union[int, str]) -> None:
        if isinstance(ref, bool) or not isinstance(ref, (int, str)):
            raise TypeError("BackRef expects a group number or name")
        if isinstance(ref, int) and ref < 1:
            raise ValueError("Group numbers start at 1")
        if isinstance(ref, str) and not ref.isidentifier():
            raise ValueError(f"Invalid group name: {ref!r}")
        self.ref = ref

    def _emit(self, ctx: _Ctx) -> str:
        flavor = ctx.flavor
        if isinstance(self.ref, int):
            if not flavor.numbered_backrefs:
                raise flavor.unsupported("Backreferences")
            return f"\\{self.ref}"
        if flavor.named_backref is None:
            raise flavor.unsupported("Backreferences")
        flavor.check_group_name(self.ref)
        return flavor.named_backref.format(name=self.ref)

    def _kind(self) -> str:
        return ATOM

    def _describe(self) -> str:
        which = f"group {self.ref}" if isinstance(self.ref, int) else f'group "{self.ref}"'
        return f"the same text that {which} matched"


# --------------------------------------------------------------------------------------
# Anchors
# --------------------------------------------------------------------------------------


class _Anchor(Component):
    _text = ""
    _description = ""

    def _emit(self, ctx: _Ctx) -> str:
        return self._text

    def _kind(self) -> str:
        return ASSERTION

    def _describe(self) -> str:
        return self._description


class StartOfLine(_Anchor):
    """``^``: start of the text (start of any line with ``multiline()``)."""

    _text = "^"
    _description = "the start of the line"


class EndOfLine(_Anchor):
    """``$``: end of the text (end of any line with ``multiline()``)."""

    _text = "$"
    _description = "the end of the line"


class WordBoundary(_Anchor):
    r"""``\b``: between a word character and a non-word character."""

    _text = r"\b"
    _description = "a word boundary"


class NotWordBoundary(_Anchor):
    r"""``\B``: anywhere that is not a word boundary."""

    _text = r"\B"
    _description = "a position that is not a word boundary"


class StartOfString(_Anchor):
    r"""Very start of the text, even in multiline mode (``\A``)."""

    _description = "the very start of the text"

    def _emit(self, ctx: _Ctx) -> str:
        return ctx.flavor.start_of_string


class EndOfString(_Anchor):
    r"""Very end of the text, even in multiline mode (``\Z`` in Python, ``\z`` elsewhere)."""

    _description = "the very end of the text"

    def _emit(self, ctx: _Ctx) -> str:
        return ctx.flavor.end_of_string


# --------------------------------------------------------------------------------------
# Lookarounds
# --------------------------------------------------------------------------------------


class _Lookaround(_Container):
    _open = ""
    _feature = ""
    _phrase = ""
    _behind = False

    def _emit(self, ctx: _Ctx) -> str:
        flavor = ctx.flavor
        if not (flavor.lookbehind if self._behind else flavor.lookahead):
            raise flavor.unsupported(self._feature)
        return f"{self._open}{self._body(ctx)})"

    def _exact(self) -> _Opt[str]:
        return None  # consumes nothing

    def _literals(self) -> List[str]:
        return []

    def _kind(self) -> str:
        return ASSERTION

    def _explain(self, out: List[str], depth: int, root: bool = False) -> None:
        self._explain_wrapper(out, depth, self._phrase)


class Lookahead(_Lookaround):
    """``(?=...)``: the text ahead must match, but is not consumed."""

    _open, _feature, _phrase = "(?=", "Lookahead", "followed by"


class NegativeLookahead(_Lookaround):
    """``(?!...)``: the text ahead must not match."""

    _open, _feature, _phrase = "(?!", "Negative lookahead", "not followed by"


class Lookbehind(_Lookaround):
    """``(?<=...)``: the text before must match (fixed width in Python)."""

    _open, _feature, _phrase, _behind = "(?<=", "Lookbehind", "preceded by", True


class NegativeLookbehind(_Lookaround):
    """``(?<!...)``: the text before must not match."""

    _open, _feature, _phrase, _behind = "(?<!", "Negative lookbehind", "not preceded by", True


class Standalone(_Container):
    """Match only where the match is not part of a longer word or number.

    The match may not start or end *between* two word characters (letters, digits,
    ``_``). Unlike ``\\b...\\b`` this works for matches that begin or end with
    punctuation: ``$5`` is found in ``"US$5"``, and ``1.2.3.4`` is not found in
    ``"1.2.3.45"``.

    ``boundary`` replaces the word-character class, e.g. ``AsciiDigit()`` to only
    refuse matches glued to digits. Needs lookbehind, so not available in Go or Rust.
    """

    def __init__(self, *components: ComponentLike, boundary: _Opt[ComponentLike] = None) -> None:
        super().__init__(*components)
        self.boundary: _Opt[Component] = coerce(boundary) if boundary is not None else None

    def _edges(self, ctx: _Ctx) -> Tuple[str, str]:
        flavor = ctx.flavor
        if not (flavor.lookbehind and flavor.lookahead):
            raise flavor.unsupported("Standalone matching (it needs lookbehind)")
        edge = r"\w" if self.boundary is None else self.boundary._emit(ctx)
        return f"(?:(?<!{edge})|(?!{edge}))", f"(?:(?!{edge})|(?<!{edge}))"

    def _inner(self, ctx: _Ctx) -> str:
        body = _join(self._parts, ctx)
        if _sequence_kind(self._parts) == ALTERNATION:
            body = f"(?:{body})"
        return body

    def _emit(self, ctx: _Ctx) -> str:
        start, end = self._edges(ctx)
        return start + self._inner(ctx) + end

    def _python_finder(self, flags: int) -> Tuple[Pattern[str], _Opt[Pattern[str]]]:
        """``(body + end check, start check)`` compiled for Python.

        A leading assertion stops :mod:`re` from scanning ahead for a literal prefix
        (``http``) or first character, so searching with the start check inline is up to
        100x slower. The start check only looks at the two characters around the match
        start, so it can run separately on each candidate; see :func:`standalone_matches`.
        """
        ctx = _Ctx(PYTHON, verbose=bool(flags & re.VERBOSE))
        start, end = self._edges(ctx)
        body = re.compile(self._inner(ctx) + end, flags)
        lead = _leading_text(Sequence(*self._parts))
        edge = r"\w" if self.boundary is None else self.boundary._emit(ctx)
        if lead and re.fullmatch(edge, lead[0], flags) is None:
            return body, None  # the first character can never be glued: no start check
        return body, re.compile(start, flags)

    def _kind(self) -> str:
        return COMPOUND

    def _explain(self, out: List[str], depth: int, root: bool = False) -> None:
        what = "a word character" if self.boundary is None else self.boundary._describe()
        self._explain_wrapper(out, depth, f"not part of a longer run of {what}")


def standalone_matches(
    body: Union[Pattern[str], _scan.Plan], start: _Opt[Pattern[str]], string: str
) -> Iterator[Match[str]]:
    """Matches of ``start + body`` in ``string``, found by searching for ``body`` and
    checking ``start`` at each candidate. Same results as one combined pattern: when the
    start check fails at ``i`` the combined pattern can't match at ``i`` either, so the
    search resumes at ``i + 1``. A :class:`regex_recipes._scan.Plan` for ``body`` lets
    the search jump ahead in long text."""
    finder = body.iter_from if isinstance(body, _scan.Plan) else body.finditer
    if start is None:
        return finder(string)
    return _checked_matches(finder, start.match, string)


def _checked_matches(
    finder: Callable[[str, int], Iterator[Match[str]]],
    ok: Callable[[str, int], _Opt[Match[str]]],
    string: str,
) -> Iterator[Match[str]]:
    pos = 0
    while True:
        for m in finder(string, pos):
            if m.start() and ok(string, m.start()) is None:
                pos = m.start() + 1
                break
            yield m
        else:
            return


# --------------------------------------------------------------------------------------
# Labels
# --------------------------------------------------------------------------------------


class Labeled(Component):
    """A component with a human-readable description for :meth:`explain`.

    Rendering is unchanged; only the explanation is replaced.
    """

    def __init__(self, component: ComponentLike, description: str) -> None:
        self._parts = (coerce(component),)
        self.description = description

    def _emit(self, ctx: _Ctx) -> str:
        return self._parts[0]._emit(ctx)

    def _exact(self) -> _Opt[str]:
        return self._parts[0]._exact()

    def _literals(self) -> List[str]:
        return self._parts[0]._literals()

    def _kind(self) -> str:
        return self._parts[0]._kind()

    def _describe(self) -> str:
        return self.description

    def _explain(self, out: List[str], depth: int, root: bool = False) -> None:
        out.append("  " * depth + "- " + self.description)


# --------------------------------------------------------------------------------------
# Regex: the top-level pattern, with flags
# --------------------------------------------------------------------------------------

_FLAG_NAMES = (
    (re.IGNORECASE, "ignore case"),
    (re.MULTILINE, "multiline (^ and $ match at line breaks)"),
    (re.DOTALL, "dot matches newlines"),
    (re.ASCII, "ASCII-only classes"),
    (re.VERBOSE, "verbose"),
)
_SCOPED_FLAGS = ((re.IGNORECASE, "i"), (re.MULTILINE, "m"), (re.DOTALL, "s"))


class Regex(Component):
    """A complete pattern: a sequence of components plus :mod:`re` flags.

    ``Regex`` is itself a component, so it can be nested, quantified and combined.
    When a ``Regex`` with flags is nested inside another, its flags are scoped to it
    with an inline group such as ``(?i:...)``.
    """

    def __init__(self, *components: ComponentLike, flags: int = 0) -> None:
        self._parts = _flatten_sequence(components)
        self._flags = int(flags)
        self._cache: Dict[int, Pattern[str]] = {}
        self._p0: _Opt[Pattern[str]] = None  # compiled with the pattern's own flags
        self._plans: Dict[int, _scan.Plan] = {}
        self._pl0: _Opt[_scan.Plan] = None  # plan for the pattern's own flags

    @property
    def components(self) -> List[Component]:
        return list(self._parts)

    @property
    def flags(self) -> int:
        """The :mod:`re` flags set on this pattern."""
        return self._flags

    def _after_copy(self) -> None:
        super()._after_copy()
        self._cache = {}
        self._p0 = None
        self._plans = {}
        self._pl0 = None

    def _exact(self) -> _Opt[str]:
        return None if self._flags & re.IGNORECASE else _seq_exact(self._parts)

    def _literals(self) -> List[str]:
        return [] if self._flags & re.IGNORECASE else _seq_literals(self._parts)

    def _needle(self, flags: int = 0) -> _Opt[str]:
        """The rarest literal that every match contains, or ``None``.

        Text without it cannot match, and ``needle in text`` runs at memory speed, so
        searching skips such text without starting the regex engine: the same trick
        grep uses. Most lines of a log, for example, contain no ``@`` at all.
        """
        return self._scan_plan(flags).needle

    def _scan_plan(self, flags: int = 0) -> _scan.Plan:
        """How to search this pattern fast (see :mod:`regex_recipes._scan`), cached per
        flag set. Hand-written fragments are analysed like everything else."""
        plan = self._plans.get(flags)
        if plan is None:
            plan = self._plans[flags] = _scan.Plan(self.compile(flags))
        if not flags:
            self._pl0 = plan
        return plan

    def _as_regex(self) -> Regex:
        return self

    # -- rendering -------------------------------------------------------------------

    def _emit_root(self, ctx: _Ctx) -> str:
        if ctx.flavor is PYTHON and self._flags & re.VERBOSE and not ctx.verbose:
            ctx = _Ctx(ctx.flavor, verbose=True)
        return _join(self._parts, ctx)

    def _scoped_letters(self, flavor: Flavor) -> str:
        letters = "".join(letter for bit, letter in _SCOPED_FLAGS if self._flags & bit)
        if flavor is PYTHON and self._flags & re.ASCII:
            letters += "a"
        return letters

    def _emit(self, ctx: _Ctx) -> str:
        body = _join(self._parts, ctx)
        letters = self._scoped_letters(ctx.flavor)
        if not letters:
            return body
        if not ctx.flavor.scoped_flags:
            raise ctx.flavor.unsupported("Flags scoped to part of a pattern")
        return f"(?{letters}:{body})"

    def _kind(self) -> str:
        if self._scoped_letters(PYTHON):
            return ATOM
        return _sequence_kind(self._parts)

    def _export(self, flavor: Flavor) -> str:
        body = self._emit_root(_Ctx(flavor))
        letters = flavor.flag_string(self._flags)
        if flavor.key == "javascript":
            return "/" + _escape_slashes(body or "(?:)") + "/" + letters
        if letters:
            if not flavor.inline_global_flags:
                raise flavor.unsupported("Inline flags")
            return f"(?{letters}){body}"
        return body

    def __repr__(self) -> str:
        flag_text = f", flags={self._flags}" if self._flags else ""
        return f"{type(self).__name__}({self.build()!r}{flag_text})"

    # -- compilation -----------------------------------------------------------------

    def compile(self, flags: int = 0) -> Pattern[str]:
        """Compile to a :class:`re.Pattern` (the result is cached per flag set).

        For the tightest loops, keep the returned pattern and call its methods
        directly: ``check = recipes.ipv4.compile().fullmatch``.
        """
        if not flags and self._p0 is not None:
            return self._p0
        combined = self._flags | flags
        cached = self._cache.get(combined)
        if cached is None:
            verbose = bool(combined & re.VERBOSE)
            text = self._emit_root(_Ctx(PYTHON, verbose=verbose))
            cached = re.compile(text, combined)
            self._cache[combined] = cached
        if not flags:
            self._p0 = cached
        return cached

    def with_flags(self, flags: int) -> Regex:
        new = self._clone()
        new._flags = self._flags | int(flags)
        return new

    # -- fast paths: skip text that lacks a literal every match needs, and jump between
    # -- that literal's occurrences in long text (regex_recipes._scan) ---------------

    def match(self, string: str, flags: int = 0) -> _Opt[Match[str]]:
        plan = self._pl0
        if plan is None or flags:
            plan = self._scan_plan(flags)
        needle = plan.needle  # only on short strings: match() may stop at the start
        if needle is not None and len(string) <= _scan.SHORT and needle not in string:
            return None
        return plan.pattern.match(string)

    def fullmatch(self, string: str, flags: int = 0) -> _Opt[Match[str]]:
        p = self._p0
        if p is None or flags:
            p = self.compile(flags)
        return p.fullmatch(string)

    def search(self, string: str, flags: int = 0) -> _Opt[Match[str]]:
        plan = self._pl0
        if plan is None or flags:
            plan = self._scan_plan(flags)
        jump = plan.jump
        if jump is not None and len(string) > jump:
            return plan.search_long(string)
        needle = plan.needle
        if needle is not None:
            if needle not in string:
                return None
        elif plan.any_of is not None:  # every match has one of these
            for text in plan.any_of:
                if text in string:
                    break
            else:
                return None
        return plan.p_search(string)

    def test(self, string: str, flags: int = 0) -> bool:
        plan = self._pl0
        if plan is None or flags:
            plan = self._scan_plan(flags)
        jump = plan.jump
        if jump is not None and len(string) > jump:
            return plan.search_long(string) is not None
        needle = plan.needle
        if needle is not None:
            if needle not in string:
                return False
        elif plan.any_of is not None:  # every match has one of these
            for text in plan.any_of:
                if text in string:
                    break
            else:
                return False
        return plan.p_search(string) is not None

    def findall(self, string: str, flags: int = 0) -> List[Any]:
        plan = self._pl0
        if plan is None or flags:
            plan = self._scan_plan(flags)
        return plan.findall(string)

    def finditer(self, string: str, flags: int = 0) -> Iterator[Match[str]]:
        plan = self._pl0
        if plan is None or flags:
            plan = self._scan_plan(flags)
        jump = plan.jump
        if jump is not None and len(string) > jump:
            return plan.iter_long(string)
        needle = plan.needle
        if needle is not None:
            if needle not in string:
                return iter(())
        elif plan.any_of is not None:  # every match has one of these
            for text in plan.any_of:
                if text in string:
                    break
            else:
                return iter(())
        return plan.p_finditer(string)

    def extract(self, string: str, flags: int = 0) -> List[str]:
        plan = self._pl0
        if plan is None or flags:
            plan = self._scan_plan(flags)
        return [m.group(0) for m in plan.finditer(string)]

    def subn(
        self,
        repl: Union[str, Callable[[Match[str]], str]],
        string: str,
        count: int = 0,
        flags: int = 0,
    ) -> Tuple[str, int]:
        plan = self._pl0
        if plan is None or flags:
            plan = self._scan_plan(flags)
        return plan.subn(repl, string, count)

    def sub(
        self,
        repl: Union[str, Callable[[Match[str]], str]],
        string: str,
        count: int = 0,
        flags: int = 0,
    ) -> str:
        plan = self._pl0
        if plan is None or flags:
            plan = self._scan_plan(flags)
        return plan.subn(repl, string, count)[0]

    def split(self, string: str, maxsplit: int = 0, flags: int = 0) -> List[Any]:
        plan = self._pl0
        if plan is None or flags:
            plan = self._scan_plan(flags)
        return plan.split(string, maxsplit)

    # -- explanation -----------------------------------------------------------------

    def _flag_text(self) -> str:
        return ", ".join(name for bit, name in _FLAG_NAMES if self._flags & bit)

    def _explain(self, out: List[str], depth: int, root: bool = False) -> None:
        flag_text = self._flag_text()
        if root:
            if flag_text:
                out.append("  " * depth + f"- (flags: {flag_text})")
            for part in self._parts:
                part._explain(out, depth)
        elif flag_text:
            out.append("  " * depth + f"- with {flag_text}:")
            for part in self._parts:
                part._explain(out, depth + 1)
        else:
            for part in self._parts:
                part._explain(out, depth)


def _escape_slashes(body: str) -> str:
    """Escape unescaped ``/`` for a JavaScript regex literal."""
    out: List[str] = []
    backslashes = 0
    for ch in body:
        if ch == "/" and backslashes % 2 == 0:
            out.append("\\/")
        else:
            out.append(ch)
        backslashes = backslashes + 1 if ch == "\\" else 0
    return "".join(out)
