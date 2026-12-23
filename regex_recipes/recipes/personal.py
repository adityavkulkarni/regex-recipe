"""Personal and financial data: phone numbers, postal codes, card numbers, IBAN, SSN.

These recipes check the *format* only. They are handy for validating forms and for
finding (and redacting) personal data in logs, but they do not prove a number exists.
"""

from __future__ import annotations

from regex_recipes.charclass import AsciiDigit, CharSet, Letter, Range, Uppercase
from regex_recipes.core import NamedGroup, OneOf, Optional, Str
from regex_recipes.numeric import NumberRange
from regex_recipes.recipes._recipe import Recipe, register

__all__ = [
    "phone_e164",
    "us_phone",
    "us_zip",
    "uk_postcode",
    "ca_postal_code",
    "india_pin_code",
    "us_ssn",
    "credit_card",
    "iban",
]

CATEGORY = "personal & finance"

_d = AsciiDigit()

phone_e164 = register(
    Recipe(
        "phone_e164",
        "+",
        Range("1", "9"),
        _d.between(1, 14),
        title="International phone number (E.164)",
        description="A phone number in E.164 format: + then up to 15 digits, no spaces.",
        category=CATEGORY,
        examples=["+14155552671", "+442071838750", "+919876543210", "+81312345678"],
        counterexamples=["14155552671", "+0123456", "+1234567890123456", "+1 415 555 2671", "+"],
        references=["https://www.itu.int/rec/T-REC-E.164"],
    )
)

_sep = Optional(CharSet("-. ")).labeled("an optional separator (- . or space)")
_area = (Range("2", "9") + _d.times(2)).labeled("a 3-digit area code (not starting with 0 or 1)")

us_phone = register(
    Recipe(
        "us_phone",
        Optional(Optional("+") + "1" + _sep),
        OneOf("(" + _area + ")" + Optional(" "), _area + _sep),
        (Range("2", "9") + _d.times(2)).labeled("a 3-digit exchange (not starting with 0 or 1)"),
        _sep,
        _d.times(4).labeled("a 4-digit line number"),
        title="US phone number",
        description=(
            "A North American (NANP) phone number in common formats: (415) 555-2671, "
            "415-555-2671, 415.555.2671, +1 415 555 2671. Parentheses must be balanced."
        ),
        category=CATEGORY,
        examples=[
            "(415) 555-2671",
            "415-555-2671",
            "415.555.2671",
            "4155552671",
            "+1 415 555 2671",
            "1-800-555-0199",
        ],
        counterexamples=[
            "555-1234",
            "(415) 555-267",
            "015-555-2671",
            "415-155-2671",
            "(415 555-2671",
        ],
        references=["https://www.nanpa.com/"],
        notes=["To normalize a match, keep only its digits: re.sub(r'\\D', '', text)."],
    )
)

us_zip = register(
    Recipe(
        "us_zip",
        _d.times(5),
        Optional("-" + _d.times(4)),
        title="US ZIP code",
        description="A US ZIP code or ZIP+4: 12345 or 12345-6789.",
        category=CATEGORY,
        examples=["12345", "12345-6789", "00501"],
        counterexamples=["1234", "123456", "12345-678", "12345 6789", "ABCDE"],
    )
)

uk_postcode = register(
    Recipe(
        "uk_postcode",
        Letter().between(1, 2),
        _d,
        Optional(Letter() | _d),
        Optional(" "),
        _d,
        Letter().times(2),
        title="UK postcode",
        description="A UK postcode such as SW1A 1AA or M1 1AE (space optional, any case).",
        category=CATEGORY,
        examples=["SW1A 1AA", "M1 1AE", "B33 8TH", "CR2 6XH", "DN55 1PT", "EC1A1BB", "w1a 0ax"],
        counterexamples=["SW1A 1AAA", "12345", "SW1A", "1W1A 1AA", "SW1A-1AA"],
        notes=["A format check: it does not apply the per-position letter restrictions."],
    )
)

_ca_first = CharSet("ABCEGHJKLMNPRSTVXY")
_ca_letter = CharSet("ABCEGHJKLMNPRSTVWXYZ")

ca_postal_code = register(
    Recipe(
        "ca_postal_code",
        _ca_first,
        _d,
        _ca_letter,
        Optional(" "),
        _d,
        _ca_letter,
        _d,
        title="Canadian postal code",
        description="A Canadian postal code such as K1A 0B1 (uppercase, space optional).",
        category=CATEGORY,
        examples=["K1A 0B1", "M5V 3L9", "H0H 0H0", "V6B1A1"],
        counterexamples=["D1A 0B1", "K1A 0B", "K1A-0B1", "W1A 0B1", "K1A 0D1"],
        references=["https://www.canadapost-postescanada.ca/"],
    )
)

india_pin_code = register(
    Recipe(
        "india_pin_code",
        Range("1", "9"),
        _d.times(2),
        Optional(" "),
        _d.times(3),
        title="Indian PIN code",
        description="An Indian postal PIN code: 6 digits not starting with 0 (e.g. 110001 or 110 001).",
        category=CATEGORY,
        examples=["110001", "400 001", "560034"],
        counterexamples=["011001", "11001", "1100011", "11-0001"],
    )
)

us_ssn = register(
    Recipe(
        "us_ssn",
        NamedGroup("area", OneOf(NumberRange(1, 665, width=3), NumberRange(667, 899, width=3))),
        "-",
        NamedGroup("group", NumberRange(1, 99, width=2)),
        "-",
        NamedGroup("serial", NumberRange(1, 9999, width=4)),
        title="US Social Security number",
        description=(
            "A US SSN as AAA-GG-SSSS, excluding numbers the SSA never issues (area 000, 666 or "
            "900-999; group 00; serial 0000). Groups: area, group, serial."
        ),
        category=CATEGORY,
        examples=["123-45-6789", "001-01-0001", "899-99-9999", "665-12-3456"],
        counterexamples=[
            "000-12-3456",
            "666-12-3456",
            "900-12-3456",
            "123-00-6789",
            "123-45-0000",
            "123456789",
        ],
        references=["https://www.ssa.gov/employer/randomization.html"],
    )
)

_cards = OneOf(
    NamedGroup("visa", Str("4") + _d.times(12) + _d.times(3).at_most(2)),
    NamedGroup(
        "mastercard",
        OneOf(Str("5") + Range("1", "5") + _d.times(2), NumberRange(2221, 2720)) + _d.times(12),
    ),
    NamedGroup("amex", Str("3") + CharSet("47") + _d.times(13)),
    NamedGroup(
        "discover",
        Str("6")
        + OneOf("011", Str("5") + _d.times(2), Str("4") + Range("4", "9") + _d)
        + _d.times(12),
    ),
    NamedGroup(
        "diners", Str("3") + OneOf(Str("0") + Range("0", "5"), CharSet("68") + _d) + _d.times(11)
    ),
    NamedGroup("jcb", OneOf("2131", "1800", Str("35") + _d.times(3)) + _d.times(11)),
)

credit_card = register(
    Recipe(
        "credit_card",
        _cards,
        title="Credit card number",
        description=(
            "A Visa, Mastercard, American Express, Discover, Diners Club or JCB card number "
            "(digits only). The matching group name tells you the brand: match.lastgroup."
        ),
        category=CATEGORY,
        examples=[
            "4111111111111111",
            "4012888888881881",
            "4222222222222",
            "5555555555554444",
            "2223003122003222",
            "378282246310005",
            "6011111111111117",
            "30569309025904",
            "3530111333300000",
        ],
        counterexamples=[
            "1234567890123456",
            "4111 1111 1111 1111",
            "411111111111111",
            "5655555555554444",
            "37828224631000",
            "6011-1111-1111-1117",
        ],
        notes=[
            "Remove spaces and dashes before matching.",
            "Does not run the Luhn checksum.",
        ],
    )
)

iban = register(
    Recipe(
        "iban",
        NamedGroup("country", Uppercase().times(2)),
        NamedGroup("check", _d.times(2)),
        NamedGroup("account", (Uppercase() | _d).between(11, 30)),
        title="IBAN",
        description=(
            "An International Bank Account Number in electronic format (no spaces): country "
            "code, 2 check digits, then 11-30 letters or digits. Groups: country, check, account."
        ),
        category=CATEGORY,
        examples=[
            "DE89370400440532013000",
            "GB82WEST12345698765432",
            "FR1420041010050500013M02606",
        ],
        counterexamples=[
            "de89370400440532013000",
            "DE8937040044",
            "D89370400440532013000",
            "GB82 WEST 1234 5698 7654 32",
        ],
        references=["https://www.iso.org/standard/81090.html"],
        notes=["Checks the structure only; it does not verify the mod-97 check digits."],
    )
)
