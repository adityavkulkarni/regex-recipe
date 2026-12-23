"""Numbers: integers, decimals, scientific notation, JSON numbers, currency."""

from __future__ import annotations

from regex_recipes.charclass import AsciiDigit, CharSet, HexDigit, Range
from regex_recipes.core import Component, OneOf, Optional, Str, ZeroOrMore
from regex_recipes.recipes._recipe import Recipe, register

__all__ = [
    "integer",
    "decimal_number",
    "float_number",
    "json_number",
    "number_with_commas",
    "percentage",
    "hex_number",
    "binary_number",
    "usd_amount",
]

CATEGORY = "numbers"

_d = AsciiDigit()
_sign = Optional(CharSet("+-")).labeled("an optional + or - sign")
_no_leading_zero = OneOf("0", Range("1", "9") + _d.zero_or_more()).labeled(
    "a whole number without leading zeros"
)


def _decimal_body() -> Component:
    return OneOf(_d.one_or_more() + Optional("." + _d.one_or_more()), "." + _d.one_or_more())


integer = register(
    Recipe(
        "integer",
        _sign,
        _no_leading_zero,
        title="Integer",
        description="A whole number with an optional sign and no leading zeros: 0, 42, -17, +3.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["0", "42", "-17", "+3", "1234567890"],
        counterexamples=["007", "1.5", "", "--1", "1e5", "1,000", "+"],
    )
)

decimal_number = register(
    Recipe(
        "decimal_number",
        _sign,
        _decimal_body(),
        title="Decimal number",
        description="A number with an optional sign and fractional part: 3.14, -0.5, .5, 42.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["3.14", "-0.5", ".5", "42", "+7.0", "007.5"],
        counterexamples=["1.", ".", "1.2.3", "1e5", "abc", "- 1"],
    )
)

float_number = register(
    Recipe(
        "float_number",
        _sign,
        OneOf(_d.one_or_more() + Optional("." + _d.zero_or_more()), "." + _d.one_or_more()),
        Optional(CharSet("eE") + Optional(CharSet("+-")) + _d.one_or_more()),
        title="Floating-point number",
        description="A float as most languages write it, with optional exponent: 1.5e-3, 2., .5, 6E23.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["1.5e-3", "2.", ".5", "6E23", "-0.0", "42", "1e10"],
        counterexamples=["e10", "1e", "1.5e+", ".", "1.2.3", "0x1F"],
        notes=["inf and nan are not accepted."],
    )
)

json_number = register(
    Recipe(
        "json_number",
        Optional("-"),
        _no_leading_zero,
        Optional("." + _d.one_or_more()),
        Optional(CharSet("eE") + Optional(CharSet("+-")) + _d.one_or_more()),
        title="JSON number",
        description="A number exactly as the JSON grammar (RFC 8259) allows it.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["0", "-0", "42", "3.14", "-1.5e10", "2E-3", "1e+2"],
        counterexamples=["+1", "01", ".5", "1.", "0x10", "NaN", "1e"],
        references=["https://www.rfc-editor.org/rfc/rfc8259#section-6"],
    )
)

_grouped = (Range("1", "9") + _d.at_most(2) + ZeroOrMore("," + _d.times(3))).labeled(
    "digits grouped in threes by commas"
)

number_with_commas = register(
    Recipe(
        "number_with_commas",
        _sign,
        OneOf(_grouped, "0"),
        Optional("." + _d.one_or_more()),
        title="Number with thousands separators",
        description="A number with commas every three digits: 1,234,567.89.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["1,234,567.89", "999", "1,000", "-12,345", "0.5"],
        counterexamples=["1,23", "1234,567", ",123", "1,234,", "01,000", "1.234,56"],
    )
)

percentage = register(
    Recipe(
        "percentage",
        _sign,
        _decimal_body(),
        "%",
        title="Percentage",
        description="A number followed by a percent sign: 50%, 12.5%, -3%.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["50%", "12.5%", "-3%", "100%", ".5%"],
        counterexamples=["50", "%50", "50 %", "fifty%", "1.%"],
    )
)

hex_number = register(
    Recipe(
        "hex_number",
        "0",
        CharSet("xX"),
        HexDigit().one_or_more(),
        title="Hexadecimal literal",
        description="A hexadecimal number with a 0x prefix: 0xFF, 0x1a2b.",
        category=CATEGORY,
        examples=["0xFF", "0x1a2b", "0X0", "0xdeadBEEF"],
        counterexamples=["FF", "0x", "0xG1", "#FF", "x1F"],
    )
)

binary_number = register(
    Recipe(
        "binary_number",
        "0",
        CharSet("bB"),
        CharSet("01").one_or_more(),
        title="Binary literal",
        description="A binary number with a 0b prefix: 0b1010.",
        category=CATEGORY,
        examples=["0b1010", "0B1", "0b0"],
        counterexamples=["1010", "0b", "0b102", "b101"],
    )
)

usd_amount = register(
    Recipe(
        "usd_amount",
        Optional("-"),
        Str("$"),
        OneOf(_grouped, _d.one_or_more()),
        Optional("." + _d.times(2)),
        title="US dollar amount",
        description="A dollar amount with optional thousands separators and cents: $1,234.56.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["$1,234.56", "$0.99", "$1000", "-$5", "$12,000,000"],
        counterexamples=["1,234.56", "$1,23", "$1.5", "$", "USD 5", "$1.234"],
    )
)
