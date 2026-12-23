"""regex-recipes: readable, composable, tested regular expressions.

Build patterns from named parts instead of cryptic strings, use ready-made recipes
for common formats, explain any pattern in plain English, and export it to
JavaScript, Go, Java, .NET, PCRE or Rust.

    >>> from regex_recipes import Regex, Digit, recipes
    >>> print(Regex(Digit().times(3), "-", Digit().times(4)).pattern)
    \\d{3}-\\d{4}
    >>> recipes.ipv4.is_valid("192.168.0.1")
    True
"""

__version__ = "0.2.0"
__author__ = "Aditya Kulkarni"

from regex_recipes import recipes
from regex_recipes.builder import Builder, R
from regex_recipes.components import (
    AllChars,
    Alphanumeric,
    AnyChar,
    AsciiDigit,
    Atomic,
    BackRef,
    CharClass,
    CharSet,
    Component,
    Digit,
    Digits,
    Either,
    EndOfLine,
    EndOfString,
    Group,
    HexDigit,
    Labeled,
    Letter,
    Lookahead,
    Lookbehind,
    Lowercase,
    NamedGroup,
    NegativeLookahead,
    NegativeLookbehind,
    NonCapturingGroup,
    NotDigit,
    NotWhitespace,
    NotWordBoundary,
    NotWordChar,
    NumberRange,
    OneOf,
    OneOrMore,
    Optional,
    Range,
    Raw,
    Regex,
    Repeat,
    Sequence,
    Standalone,
    StartOfLine,
    StartOfString,
    Str,
    Uppercase,
    Whitespace,
    WordBoundary,
    WordChar,
    ZeroOrMore,
)
from regex_recipes.flavors import FLAVORS, Flavor, UnsupportedFeatureError, get_flavor
from regex_recipes.recipes import Recipe

__all__ = [
    # Core
    "Component",
    "Regex",
    "Builder",
    "R",
    # Literals
    "Str",
    "Raw",
    # Character classes
    "CharClass",
    "CharSet",
    "Range",
    "Digit",
    "Digits",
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
    "AllChars",
    "AnyChar",
    # Numbers
    "NumberRange",
    # Groups
    "Group",
    "NonCapturingGroup",
    "NamedGroup",
    "Atomic",
    "BackRef",
    # Quantifiers
    "ZeroOrMore",
    "OneOrMore",
    "Optional",
    "Repeat",
    # Anchors
    "StartOfLine",
    "EndOfLine",
    "StartOfString",
    "EndOfString",
    "WordBoundary",
    "NotWordBoundary",
    # Logical
    "Either",
    "OneOf",
    "Sequence",
    # Lookarounds
    "Lookahead",
    "NegativeLookahead",
    "Lookbehind",
    "NegativeLookbehind",
    # Explanation
    "Labeled",
    "Standalone",
    # Recipes
    "recipes",
    "Recipe",
    # Flavors
    "FLAVORS",
    "Flavor",
    "UnsupportedFeatureError",
    "get_flavor",
]
