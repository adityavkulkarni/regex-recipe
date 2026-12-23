"""Fluent, chainable builder API.

``Builder`` reads left to right; quantifier methods apply to the most recently added
element::

    >>> from regex_recipes import R
    >>> print(R().literal("v").digits().then(".").digit().one_or_more().build().pattern)
    v\\d+\\.\\d+
"""

from __future__ import annotations

import builtins
import re
from typing import Any, Callable, List, Pattern, Union

from regex_recipes.charclass import (
    AsciiDigit,
    CharSet,
    Digit,
    HexDigit,
    Letter,
    Lowercase,
    Range,
    Uppercase,
    Whitespace,
    WordChar,
)
from regex_recipes.core import (
    _UNSET,
    AllChars,
    BackRef,
    Component,
    ComponentLike,
    Either,
    EndOfLine,
    EndOfString,
    Group,
    Lookahead,
    Lookbehind,
    NamedGroup,
    NegativeLookahead,
    NegativeLookbehind,
    NonCapturingGroup,
    OneOf,
    OneOrMore,
    Optional,
    Raw,
    Regex,
    Repeat,
    StartOfLine,
    StartOfString,
    Str,
    WordBoundary,
    ZeroOrMore,
    coerce,
)
from regex_recipes.numeric import NumberRange

__all__ = ["Builder", "R"]

_Text = builtins.str


class Builder:
    """Chainable regex builder. Call :meth:`build` to get a :class:`Regex`.

    A ``Builder`` can be passed anywhere a component is accepted.
    """

    def __init__(self) -> None:
        self._components: List[Component] = []
        self._flags = 0

    # -- internals -------------------------------------------------------------------

    def _add(self, component: ComponentLike) -> Builder:
        self._components.append(coerce(component))
        return self

    def _quantify(self, wrap: Callable[[Component], Component]) -> Builder:
        if not self._components:
            raise ValueError("No component to quantify: add something first")
        self._components.append(wrap(self._components.pop()))
        return self

    def __regex_component__(self) -> Regex:
        return self.build()

    # -- literals and raw patterns ---------------------------------------------------

    def literal(self, text: _Text) -> Builder:
        """Add literal text (special characters are escaped)."""
        return self._add(Str(text))

    def str(self, text: _Text) -> Builder:
        """Alias of :meth:`literal`."""
        return self.literal(text)

    def raw(self, pattern: _Text) -> Builder:
        """Add a hand-written regex fragment (no escaping)."""
        return self._add(Raw(pattern))

    def then(self, *components: ComponentLike) -> Builder:
        """Add one or more components or literal strings."""
        for component in components:
            self._add(component)
        return self

    # -- character classes -----------------------------------------------------------

    def char_set(self, chars: _Text) -> Builder:
        """Any one of ``chars``: ``[abc]``."""
        return self._add(CharSet(chars))

    def not_char_set(self, chars: _Text) -> Builder:
        """Any character except ``chars``: ``[^abc]``."""
        return self._add(CharSet(chars, negate=True))

    def range(self, start: _Text, end: _Text) -> Builder:
        """A character range: ``[a-z]``."""
        return self._add(Range(start, end))

    def digit(self) -> Builder:
        r"""A digit ``\d``."""
        return self._add(Digit())

    def digits(self) -> Builder:
        r"""One or more digits ``\d+``."""
        return self._add(OneOrMore(Digit()))

    def ascii_digit(self) -> Builder:
        """An ASCII digit ``[0-9]``."""
        return self._add(AsciiDigit())

    def hex_digit(self) -> Builder:
        """A hexadecimal digit ``[0-9a-fA-F]``."""
        return self._add(HexDigit())

    def letter(self) -> Builder:
        """An ASCII letter ``[a-zA-Z]``."""
        return self._add(Letter())

    def lowercase(self) -> Builder:
        """A lowercase letter ``[a-z]``."""
        return self._add(Lowercase())

    def uppercase(self) -> Builder:
        """An uppercase letter ``[A-Z]``."""
        return self._add(Uppercase())

    def word_char(self) -> Builder:
        r"""A word character ``\w``."""
        return self._add(WordChar())

    def whitespace(self) -> Builder:
        r"""A whitespace character ``\s``."""
        return self._add(Whitespace())

    def any(self) -> Builder:
        """Any character except newline ``.``."""
        return self._add(AllChars())

    def number_range(self, lo: int, hi: int, *, width: Union[int, None] = None) -> Builder:
        """An integer from ``lo`` to ``hi`` (see :class:`NumberRange`)."""
        return self._add(NumberRange(lo, hi, width=width))

    # -- anchors ---------------------------------------------------------------------

    def start_of_line(self) -> Builder:
        """``^``."""
        return self._add(StartOfLine())

    def end_of_line(self) -> Builder:
        """``$``."""
        return self._add(EndOfLine())

    def start_of_string(self) -> Builder:
        r"""``\A``: very start of the text."""
        return self._add(StartOfString())

    def end_of_string(self) -> Builder:
        r"""``\Z``: very end of the text."""
        return self._add(EndOfString())

    def word_boundary(self) -> Builder:
        r"""``\b``."""
        return self._add(WordBoundary())

    # -- groups and alternation ------------------------------------------------------

    def group(self, *components: ComponentLike) -> Builder:
        """A capturing group ``(...)``."""
        return self._add(Group(*components))

    def non_capturing_group(self, *components: ComponentLike) -> Builder:
        """A non-capturing group ``(?:...)``."""
        return self._add(NonCapturingGroup(*components))

    def named_group(self, name: _Text, *components: ComponentLike) -> Builder:
        """A named capturing group."""
        return self._add(NamedGroup(name, *components))

    def backreference(self, ref: Union[int, _Text]) -> Builder:
        """Match the same text as an earlier group (by number or name)."""
        return self._add(BackRef(ref))

    def either(self, *components: ComponentLike) -> Builder:
        """Alternation ``(?:a|b|c)``."""
        return self._add(Either(*components))

    def one_of(self, *options: Any) -> Builder:
        """Alternation of literal strings, longest first (see :class:`OneOf`)."""
        return self._add(OneOf(*options))

    # -- lookarounds -----------------------------------------------------------------

    def lookahead(self, *components: ComponentLike) -> Builder:
        """``(?=...)``."""
        return self._add(Lookahead(*components))

    def negative_lookahead(self, *components: ComponentLike) -> Builder:
        """``(?!...)``."""
        return self._add(NegativeLookahead(*components))

    def lookbehind(self, *components: ComponentLike) -> Builder:
        """``(?<=...)``."""
        return self._add(Lookbehind(*components))

    def negative_lookbehind(self, *components: ComponentLike) -> Builder:
        """``(?<!...)``."""
        return self._add(NegativeLookbehind(*components))

    # -- quantifiers (apply to the last element) -------------------------------------

    def zero_or_more(self, *, lazy: bool = False) -> Builder:
        """``*`` on the last element."""
        return self._quantify(lambda c: ZeroOrMore(c, lazy=lazy))

    def one_or_more(self, *, lazy: bool = False) -> Builder:
        """``+`` on the last element."""
        return self._quantify(lambda c: OneOrMore(c, lazy=lazy))

    def optional(self, *, lazy: bool = False) -> Builder:
        """``?`` on the last element."""
        return self._quantify(lambda c: Optional(c, lazy=lazy))

    def repeat(self, min: int, max: Any = _UNSET, *, lazy: bool = False) -> Builder:
        """``{min}`` or ``{min,max}`` on the last element (``max=None``: no limit)."""
        upper = min if max is _UNSET else max
        return self._quantify(lambda c: Repeat(c, min=min, max=upper, lazy=lazy))

    def times(self, n: int) -> Builder:
        """Exactly ``n`` times."""
        return self.repeat(n)

    def at_least(self, n: int) -> Builder:
        """``n`` or more times."""
        return self.repeat(n, None)

    def between(self, low: int, high: int) -> Builder:
        """``low`` to ``high`` times."""
        return self.repeat(low, high)

    # -- flags and output ------------------------------------------------------------

    def ignore_case(self) -> Builder:
        """Case-insensitive matching."""
        self._flags |= re.IGNORECASE
        return self

    def multiline(self) -> Builder:
        """``^``/``$`` match at line breaks."""
        self._flags |= re.MULTILINE
        return self

    def dotall(self) -> Builder:
        """``.`` matches newlines."""
        self._flags |= re.DOTALL
        return self

    def build(self) -> Regex:
        """Return the finished :class:`Regex`."""
        return Regex(*self._components, flags=self._flags)

    def compile(self, flags: int = 0) -> Pattern[_Text]:
        """Shortcut for ``build().compile()``."""
        return self.build().compile(flags)

    def __str__(self) -> _Text:
        return self.build().build()

    def __repr__(self) -> _Text:
        return f"Builder({self.build().build()!r})"


def R() -> Builder:
    """Start a new :class:`Builder`."""
    return Builder()
