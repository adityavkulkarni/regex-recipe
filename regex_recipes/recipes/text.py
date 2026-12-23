"""Text, geography and security recipes: quoted strings, hashtags, coordinates, passwords."""

from __future__ import annotations

from typing import Any, List, Optional

from regex_recipes.charclass import (
    Alphanumeric,
    AsciiDigit,
    CharClass,
    CharSet,
    Letter,
    Lowercase,
    NotWhitespace,
    Uppercase,
)
from regex_recipes.core import (
    AllChars,
    Component,
    Lookahead,
    NamedGroup,
    OneOf,
    Str,
    ZeroOrMore,
)
from regex_recipes.core import Optional as Maybe
from regex_recipes.numeric import NumberRange
from regex_recipes.recipes._recipe import Recipe, register

__all__ = [
    "double_quoted_string",
    "single_quoted_string",
    "hashtag",
    "latitude",
    "longitude",
    "lat_long",
    "password",
]

# --------------------------------------------------------------------------------------
# Text
# --------------------------------------------------------------------------------------


def _quoted(quote: str) -> List[Component]:
    # Friedl's "unrolled loop": normal* (escape normal*)* runs in linear time.
    normal = CharSet(quote + "\\\n", negate=True).zero_or_more()
    escape = Str("\\") + AllChars()
    return [
        Str(quote),
        (normal + ZeroOrMore(escape + normal)).labeled(
            "any characters except the quote or a line break; backslash escapes allowed"
        ),
        Str(quote),
    ]


double_quoted_string = register(
    Recipe(
        "double_quoted_string",
        *_quoted('"'),
        title="Double-quoted string",
        description='A "double-quoted" string on one line, with backslash escapes (\\" \\\\ \\n).',
        category="text",
        examples=['"hello"', '""', '"say \\"hi\\""', '"C:\\\\path"', '"tab\\tseparated"'],
        counterexamples=[
            '"unterminated',
            "no quotes",
            '"bad"quote"',
            '"line\nbreak"',
            '"trailing\\"',
        ],
    )
)

single_quoted_string = register(
    Recipe(
        "single_quoted_string",
        *_quoted("'"),
        title="Single-quoted string",
        description="A 'single-quoted' string on one line, with backslash escapes.",
        category="text",
        examples=["'hello'", "''", "'it\\'s'", "'a \"mixed\" quote'"],
        counterexamples=["'unterminated", "no quotes", "'bad'quote'", "'trailing\\'"],
    )
)

_tag_char = Alphanumeric() | "_"

hashtag = register(
    Recipe(
        "hashtag",
        "#",
        CharSet("0123456789_").zero_or_more(),
        Letter(),
        _tag_char.zero_or_more(),
        title="Hashtag",
        description="A social-media hashtag: # then letters, digits or underscores, with at least one letter.",
        category="text",
        examples=["#python", "#100DaysOfCode", "#regex_recipes", "#a"],
        counterexamples=["#123", "#", "python", "# python", "#hello-world"],
        notes=["ASCII letters only; non-English hashtags such as #café are not matched."],
    )
)

# --------------------------------------------------------------------------------------
# Geography
# --------------------------------------------------------------------------------------

_frac = Maybe("." + AsciiDigit().one_or_more())
_sign = Maybe(CharSet("+-"))

_latitude_body = OneOf(
    Str("90") + Maybe("." + Str("0").one_or_more()),
    NumberRange(0, 89) + _frac,
).labeled("a latitude from -90 to 90 degrees")

_longitude_body = OneOf(
    Str("180") + Maybe("." + Str("0").one_or_more()),
    NumberRange(0, 179) + _frac,
).labeled("a longitude from -180 to 180 degrees")

latitude = register(
    Recipe(
        "latitude",
        _sign,
        _latitude_body,
        title="Latitude",
        description="A latitude in decimal degrees, -90 to 90: 37.7749, -33.8688, 90.",
        category="geo",
        examples=["37.7749", "-33.8688", "90", "-90.000", "0", "+45.5"],
        counterexamples=["90.1", "91", "-90.5", "45.", "N45", "180"],
    )
)

longitude = register(
    Recipe(
        "longitude",
        _sign,
        _longitude_body,
        title="Longitude",
        description="A longitude in decimal degrees, -180 to 180: -122.4194, 151.2093, 180.",
        category="geo",
        examples=["-122.4194", "151.2093", "180", "-180.0", "0", "+9.5"],
        counterexamples=["180.5", "181", "-181", "1.", "E151"],
    )
)

lat_long = register(
    Recipe(
        "lat_long",
        NamedGroup("latitude", _sign + _latitude_body),
        ",",
        Maybe(" "),
        NamedGroup("longitude", _sign + _longitude_body),
        title="Latitude, longitude pair",
        description="A coordinate pair in decimal degrees: 37.7749, -122.4194. Groups: latitude, longitude.",
        category="geo",
        examples=["37.7749,-122.4194", "37.7749, -122.4194", "-33.8688, 151.2093", "0,0"],
        counterexamples=["37.7749 -122.4194", "91,0", "0,181", "37.7749,", ",-122.4194"],
    )
)

# --------------------------------------------------------------------------------------
# Security
# --------------------------------------------------------------------------------------

_SYMBOL = CharClass(Letter(), AsciiDigit(), CharSet(" \t\r\n"), negate=True)


def _requires(cls: CharClass, what: str) -> Component:
    # (?=[^X]*X) scans once without backtracking, unlike the common (?=.*X).
    return Lookahead(cls.negate().zero_or_more() + cls).labeled(f"requires {what}")


def _password(
    min_length: int = 8,
    max_length: Optional[int] = None,
    lowercase: bool = True,
    uppercase: bool = True,
    digit: bool = True,
    symbol: bool = False,
    allow_spaces: bool = False,
) -> Recipe:
    if min_length < 1:
        raise ValueError("min_length must be at least 1")
    if max_length is not None and max_length < min_length:
        raise ValueError("max_length must be >= min_length")
    checks: List[Any] = []
    rules: List[str] = []
    if lowercase:
        checks.append(_requires(Lowercase(), "a lowercase letter"))
        rules.append("a lowercase letter")
    if uppercase:
        checks.append(_requires(Uppercase(), "an uppercase letter"))
        rules.append("an uppercase letter")
    if digit:
        checks.append(_requires(AsciiDigit(), "a digit"))
        rules.append("a digit")
    if symbol:
        checks.append(_requires(_SYMBOL, "a symbol (not a letter, digit or space)"))
        rules.append("a symbol")
    body_char: Component = AllChars() if allow_spaces else NotWhitespace()
    length = (
        f"{min_length}+ characters"
        if max_length is None
        else f"{min_length}-{max_length} characters"
    )
    body = body_char.repeat(min_length, max_length).labeled(
        length + ("" if allow_spaces else ", no spaces")
    )
    requirement = ", ".join(rules) if rules else "no character-type rules"
    params = {
        "min_length": min_length,
        "max_length": max_length,
        "lowercase": lowercase,
        "uppercase": uppercase,
        "digit": digit,
        "symbol": symbol,
        "allow_spaces": allow_spaces,
    }
    return Recipe(
        "password",
        *checks,
        body,
        title="Password policy",
        description=f"A password with {length} and at least: {requirement}.",
        category="security",
        examples=["Passw0rd", "abcDEF12", "Tr0ub4dor&3"] if params == _DEFAULTS else [],
        counterexamples=(
            ["password", "PASSWORD1", "Pass1", "pass word1A", "12345678"]
            if params == _DEFAULTS
            else []
        ),
        notes=[
            "Call it to set your own policy: recipes.password(min_length=12, symbol=True).",
            "Use is_valid()/fullmatch() on the whole password; lookaheads make it unsuitable "
            "for searching inside text, and not exportable to Go or Rust.",
        ],
        factory=_password,
        params=params,
    )


_DEFAULTS = {
    "min_length": 8,
    "max_length": None,
    "lowercase": True,
    "uppercase": True,
    "digit": True,
    "symbol": False,
    "allow_spaces": False,
}

password = register(_password())
