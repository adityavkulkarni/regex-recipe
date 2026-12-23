"""Character classes: sets of characters that match a single character.

Classes combine with ``|`` into one bracket expression and negate with ``~``::

    >>> str(Range("a", "z") | Range("A", "Z") | Digit())
    '[a-zA-Z\\d]'
    >>> str(~CharSet("aeiou"))
    '[^aeiou]'
"""

from __future__ import annotations

from typing import Any, List, Optional, Tuple

from regex_recipes.core import ATOM, Component, ComponentLike, _Ctx, escape_class_char

__all__ = [
    "CharClass",
    "CharSet",
    "Range",
    "Digit",
    "NotDigit",
    "WordChar",
    "NotWordChar",
    "Whitespace",
    "NotWhitespace",
    "Letter",
    "Lowercase",
    "Uppercase",
    "AsciiDigit",
    "HexDigit",
    "Alphanumeric",
]

# An item is ("chars", "abc"), ("range", "a", "z") or ("shorthand", "d").
_Item = Tuple[str, ...]

_SHORTHAND_WORDS = {
    "d": "a digit",
    "D": "a non-digit",
    "w": "a word character",
    "W": "a non-word character",
    "s": "whitespace",
    "S": "a non-whitespace character",
}


def _item_words(item: _Item) -> List[str]:
    kind = item[0]
    if kind == "shorthand":
        return [_SHORTHAND_WORDS[item[1]]]
    if kind == "range":
        return [f"{item[1]}-{item[2]}"]
    return [f'"{ch}"' for ch in item[1]]


class CharClass(Component):
    """A set of characters that matches exactly one character.

    Usually created through the named subclasses (:class:`Digit`, :class:`CharSet`,
    :class:`Range`, ...) and combined with ``|`` and ``~``.
    """

    _items: Tuple[_Item, ...]
    _negated: bool
    _label: Optional[str]

    def __init__(
        self,
        *classes: CharClass,
        negate: bool = False,
        label: Optional[str] = None,
        _items: Tuple[_Item, ...] = (),
    ) -> None:
        items = list(_items)
        for cls in classes:
            if not isinstance(cls, CharClass) or cls._negated:
                raise TypeError("CharClass() combines non-negated character classes")
            items.extend(cls._items)
        if not items:
            raise ValueError("A character class needs at least one character")
        self._items: Tuple[_Item, ...] = tuple(items)
        self._negated = negate
        self._label = label

    @property
    def is_negated(self) -> bool:
        return self._negated

    # -- combination -----------------------------------------------------------------

    @staticmethod
    def _as_class(value: Any) -> Optional[CharClass]:
        if isinstance(value, CharClass):
            return value
        if isinstance(value, str) and len(value) == 1:
            return CharSet(value)
        return None

    def __or__(self, other: ComponentLike) -> Component:
        other_cls = self._as_class(other)
        if other_cls is not None and not self._negated and not other_cls._negated:
            return CharClass(_items=self._items + other_cls._items)
        return super().__or__(other)

    def __ror__(self, other: ComponentLike) -> Component:
        other_cls = self._as_class(other)
        if other_cls is not None and not self._negated and not other_cls._negated:
            return CharClass(_items=other_cls._items + self._items)
        return super().__ror__(other)

    def negate(self) -> CharClass:
        r"""The complement: every character *not* in this class (``\D``, ``[^abc]``)."""
        if len(self._items) == 1 and self._items[0][0] == "shorthand" and not self._negated:
            letter = self._items[0][1].swapcase()
            return CharClass(_items=(("shorthand", letter),))
        return CharClass(_items=self._items, negate=not self._negated)

    def __invert__(self) -> CharClass:
        return self.negate()

    # -- rendering -------------------------------------------------------------------

    def _emit(self, ctx: _Ctx) -> str:
        items = self._items
        if not self._negated and len(items) == 1:
            item = items[0]
            if item[0] == "shorthand":
                return "\\" + item[1]
        body: List[str] = []
        for item in items:
            if item[0] == "shorthand":
                body.append("\\" + item[1])
            elif item[0] == "range":
                body.append(f"{escape_class_char(item[1])}-{escape_class_char(item[2])}")
            else:
                body.extend(escape_class_char(ch) for ch in item[1])
        return "[" + ("^" if self._negated else "") + "".join(body) + "]"

    def _exact(self) -> Optional[str]:
        if not self._negated and len(self._items) == 1:
            item = self._items[0]
            if item[0] == "chars" and len(item[1]) == 1:
                return item[1]
        return None

    def _kind(self) -> str:
        return ATOM

    def _describe(self) -> str:
        if self._label and not self._negated:
            return self._label
        words: List[str] = []
        for item in self._items:
            words.extend(_item_words(item))
        if self._label:
            return f"any character except {self._label}"
        if self._negated:
            return "any character except " + ", ".join(words)
        if len(self._items) == 1 and self._items[0][0] == "range":
            _, start, end = self._items[0]
            return f"a character from {start} to {end}"
        if len(words) == 1:
            return words[0] if self._items[0][0] == "shorthand" else f"the character {words[0]}"
        return "one character from: " + ", ".join(words)


class CharSet(CharClass):
    """Any one of the given characters: ``CharSet("aeiou")`` is ``[aeiou]``.

    Characters are escaped, so ``CharSet("-^]")`` works as expected. Pass
    ``negate=True`` (or use ``~``) for "anything except these".
    """

    def __init__(self, chars: str, *, negate: bool = False) -> None:
        if not isinstance(chars, str):
            raise TypeError(f"CharSet expects a str, got {type(chars).__name__}")
        if not chars:
            raise ValueError("CharSet needs at least one character")
        unique = "".join(dict.fromkeys(chars))
        super().__init__(_items=(("chars", unique),), negate=negate)
        self.chars = chars


class Range(CharClass):
    """A character range: ``Range("a", "z")`` is ``[a-z]``."""

    def __init__(self, start: str, end: str, *, negate: bool = False) -> None:
        if (
            not (isinstance(start, str) and isinstance(end, str))
            or len(start) != 1
            or len(end) != 1
        ):
            raise ValueError("Range start and end must be single characters")
        if ord(start) > ord(end):
            raise ValueError(f"Range start {start!r} comes after end {end!r}")
        super().__init__(_items=(("range", start, end),), negate=negate)
        self.start = start
        self.end = end


class Digit(CharClass):
    r"""A digit (``\d``). Unicode-aware in Python; see :class:`AsciiDigit` for ``[0-9]``."""

    def __init__(self) -> None:
        super().__init__(_items=(("shorthand", "d"),), label="a digit")


class NotDigit(CharClass):
    r"""Any character that is not a digit (``\D``)."""

    def __init__(self) -> None:
        super().__init__(_items=(("shorthand", "D"),), label="a non-digit")


class WordChar(CharClass):
    r"""A word character: letter, digit or underscore (``\w``)."""

    def __init__(self) -> None:
        super().__init__(
            _items=(("shorthand", "w"),), label="a word character (letter, digit or underscore)"
        )


class NotWordChar(CharClass):
    r"""Any character that is not a word character (``\W``)."""

    def __init__(self) -> None:
        super().__init__(_items=(("shorthand", "W"),), label="a non-word character")


class Whitespace(CharClass):
    r"""A whitespace character: space, tab, newline... (``\s``)."""

    def __init__(self) -> None:
        super().__init__(_items=(("shorthand", "s"),), label="a whitespace character")


class NotWhitespace(CharClass):
    r"""Any character that is not whitespace (``\S``)."""

    def __init__(self) -> None:
        super().__init__(_items=(("shorthand", "S"),), label="a non-whitespace character")


class Letter(CharClass):
    """An ASCII letter: ``[a-zA-Z]``."""

    def __init__(self) -> None:
        super().__init__(
            _items=(("range", "a", "z"), ("range", "A", "Z")), label="a letter (a-z or A-Z)"
        )


class Lowercase(CharClass):
    """A lowercase ASCII letter: ``[a-z]``."""

    def __init__(self) -> None:
        super().__init__(_items=(("range", "a", "z"),), label="a lowercase letter (a-z)")


class Uppercase(CharClass):
    """An uppercase ASCII letter: ``[A-Z]``."""

    def __init__(self) -> None:
        super().__init__(_items=(("range", "A", "Z"),), label="an uppercase letter (A-Z)")


class AsciiDigit(CharClass):
    r"""An ASCII digit ``[0-9]`` (portable across flavors, unlike ``\d``)."""

    def __init__(self) -> None:
        super().__init__(_items=(("range", "0", "9"),), label="a digit (0-9)")


class HexDigit(CharClass):
    """A hexadecimal digit: ``[0-9a-fA-F]``."""

    def __init__(self) -> None:
        super().__init__(
            _items=(("range", "0", "9"), ("range", "a", "f"), ("range", "A", "F")),
            label="a hexadecimal digit (0-9, a-f)",
        )


class Alphanumeric(CharClass):
    """An ASCII letter or digit: ``[a-zA-Z0-9]``."""

    def __init__(self) -> None:
        super().__init__(
            _items=(("range", "a", "z"), ("range", "A", "Z"), ("range", "0", "9")),
            label="a letter or digit",
        )
