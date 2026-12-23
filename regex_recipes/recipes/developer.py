"""Developer formats: UUIDs, semantic versions, tokens, encodings, hashes, identifiers."""

from __future__ import annotations

from regex_recipes.charclass import Alphanumeric, AsciiDigit, CharSet, HexDigit, Letter, Range
from regex_recipes.core import Component, NamedGroup, OneOf, Optional, ZeroOrMore
from regex_recipes.recipes._recipe import Recipe, register

__all__ = [
    "uuid",
    "semver",
    "jwt",
    "base64",
    "hex_color",
    "identifier",
    "md5",
    "sha1",
    "sha256",
    "sha512",
    "git_sha",
]

CATEGORY = "developer"

_hex = HexDigit()

uuid = register(
    Recipe(
        "uuid",
        _hex.times(8),
        "-",
        _hex.times(4),
        "-",
        _hex.times(4),
        "-",
        _hex.times(4),
        "-",
        _hex.times(12),
        title="UUID",
        description="A UUID/GUID in its standard 8-4-4-4-12 hexadecimal form (any version).",
        category=CATEGORY,
        examples=[
            "123e4567-e89b-12d3-a456-426614174000",
            "550E8400-E29B-41D4-A716-446655440000",
            "00000000-0000-0000-0000-000000000000",
            "ffffffff-ffff-ffff-ffff-ffffffffffff",
        ],
        counterexamples=[
            "123e4567e89b12d3a456426614174000",
            "123e4567-e89b-12d3-a456-42661417400",
            "123e4567-e89b-12d3-a456-4266141740000",
            "g23e4567-e89b-12d3-a456-426614174000",
            "{123e4567-e89b-12d3-a456-426614174000}",
        ],
        references=["https://www.rfc-editor.org/rfc/rfc9562#section-4"],
        notes=["Braced or URN forms ({...}, urn:uuid:...) are not accepted."],
    )
)

# --- semantic versioning -------------------------------------------------------------

_digits = AsciiDigit()
_numeric_id = OneOf("0", Range("1", "9") + _digits.zero_or_more()).labeled(
    "a number without leading zeros"
)
_ident_char = Alphanumeric() | "-"
# The alphanumeric form is tried first so that searching text finds all of "0A"
# rather than stopping at "0"; it needs a letter or hyphen, so it never takes "0" or "01".
_prerelease_id = OneOf(
    _digits.zero_or_more() + (Letter() | "-") + _ident_char.zero_or_more(),
    _numeric_id,
).labeled("a pre-release identifier (a number, or letters, digits and hyphens)")
_build_id = _ident_char.one_or_more().labeled("a build identifier (letters, digits, hyphens)")

semver = register(
    Recipe(
        "semver",
        NamedGroup("major", _numeric_id),
        ".",
        NamedGroup("minor", _numeric_id),
        ".",
        NamedGroup("patch", _numeric_id),
        Optional("-" + NamedGroup("prerelease", _prerelease_id + ZeroOrMore("." + _prerelease_id))),
        Optional("+" + NamedGroup("buildmetadata", _build_id + ZeroOrMore("." + _build_id))),
        title="Semantic version",
        description=(
            "A Semantic Versioning 2.0.0 version string. Groups: major, minor, patch, "
            "prerelease, buildmetadata. Equivalent to the official semver.org regex."
        ),
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=[
            "0.0.4",
            "1.2.3",
            "10.20.30",
            "1.1.2-prerelease+meta",
            "1.0.0-alpha",
            "1.0.0-alpha.beta.1",
            "1.0.0-rc.1+build.1",
            "1.0.0+0.build.1-rc.10000aaa-kk-0.1",
            "1.0.0-0A.is.legal",
            "99999999999999999999999.999999999999999999.99999999999999999",
        ],
        counterexamples=[
            "1",
            "1.2",
            "1.2.3-0123",
            "1.2.3-0123.0123",
            "01.1.1",
            "1.01.1",
            "1.2.3.DEV",
            "1.2-SNAPSHOT",
            "1.1.2+.123",
            "+invalid",
            "-invalid",
            "alpha",
            "v1.2.3",
        ],
        references=[
            "https://semver.org/#is-there-a-suggested-regular-expression-regex-to-check-a-semver-string"
        ],
        notes=[
            "A leading 'v' is not part of SemVer, so is_valid('v1.2.3') is False; "
            "searching text still finds 1.2.3 inside v1.2.3."
        ],
    )
)

# --- tokens and encodings ------------------------------------------------------------

_b64url = Alphanumeric() | "_" | "-"

jwt = register(
    Recipe(
        "jwt",
        _b64url.one_or_more().labeled("the base64url header"),
        ".",
        _b64url.one_or_more().labeled("the base64url payload"),
        ".",
        _b64url.zero_or_more().labeled("the base64url signature (empty if unsigned)"),
        title="JSON Web Token",
        description="A compact-serialized JWT: three base64url segments separated by dots.",
        category=CATEGORY,
        examples=[
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0."
            "dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U",
            "eyJhbGciOiJub25lIn0.eyJzdWIiOiJ4In0.",
        ],
        counterexamples=["abc.def", "a.b.c.d", "a b.c.d", "eyJ=.eyJ.sig", ".."],
        references=["https://www.rfc-editor.org/rfc/rfc7519#section-3"],
        notes=["Checks the shape only; it does not decode or verify the token."],
    )
)

_b64 = Alphanumeric() | "+" | "/"

base64 = register(
    Recipe(
        "base64",
        _b64.times(4).zero_or_more(),
        OneOf(_b64.times(4), _b64.times(3) + "=", _b64.times(2) + "=="),
        title="Base64 string",
        description="Standard padded base64 (RFC 4648 section 4), at least one 4-character block.",
        category=CATEGORY,
        examples=["TWFu", "TQ==", "TWE=", "aGVsbG8gd29ybGQ=", "SGVsbG8sIFdvcmxkIQ=="],
        counterexamples=["", "TWF", "TQ=", "T===", "====", "aGVsbG8", "TW-u", "TQ==TQ=="],
        references=["https://www.rfc-editor.org/rfc/rfc4648#section-4"],
        notes=["Unpadded and URL-safe (-_) variants are not accepted."],
    )
)

hex_color = register(
    Recipe(
        "hex_color",
        "#",
        OneOf(_hex.times(8), _hex.times(6), _hex.times(4), _hex.times(3)),
        title="Hex color",
        description="A CSS hex color: #rgb, #rgba, #rrggbb or #rrggbbaa.",
        category=CATEGORY,
        examples=["#fff", "#FF5733", "#ffff", "#11223344", "#a1B2c3"],
        counterexamples=["#ff", "#fffff", "fff", "#ggg", "#1234567", "#"],
        references=["https://www.w3.org/TR/css-color-4/#hex-notation"],
    )
)

identifier = register(
    Recipe(
        "identifier",
        Letter() | "_",
        (Alphanumeric() | "_").zero_or_more(),
        title="Identifier",
        description=(
            "An ASCII programming identifier (letters, digits, underscores; not starting with "
            "a digit), as in C, Java, Go and Python."
        ),
        category=CATEGORY,
        examples=["x", "_private", "camelCase", "snake_case_2", "__init__"],
        counterexamples=["2fast", "has-hyphen", "has space", "", "café"],
        notes=["Python and JavaScript also allow non-ASCII identifiers; this recipe does not."],
    )
)


def _hash(name: str, title: str, length: int, example: str) -> Recipe:
    return register(
        Recipe(
            name,
            _hex.times(length),
            title=title,
            description=f"A {title} digest: exactly {length} hexadecimal characters.",
            category=CATEGORY,
            examples=[example, example.upper()],
            counterexamples=[example[:-1], example + "0", "z" + example[1:]],
        )
    )


md5 = _hash("md5", "MD5 hash", 32, "d41d8cd98f00b204e9800998ecf8427e")
sha1 = _hash("sha1", "SHA-1 hash", 40, "da39a3ee5e6b4b0d3255bfef95601890afd80709")
sha256 = _hash(
    "sha256",
    "SHA-256 hash",
    64,
    "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
)
sha512 = _hash(
    "sha512",
    "SHA-512 hash",
    128,
    "cf83e1357eefb8bdf1542850d66d8007d620e4050b5715dc83f4a921d36ce9ce"
    "47d0d13c5d85f2b0ff8318d2877eec2f63b931bd47417a81a538327af927da3e",
)

_lower_hex: Component = CharSet("0123456789abcdef")

git_sha = register(
    Recipe(
        "git_sha",
        _lower_hex.between(7, 40),
        title="Git commit hash",
        description="A full or abbreviated git commit hash: 7 to 40 lowercase hex characters.",
        category=CATEGORY,
        examples=["a1b2c3d", "762cb5e", "da39a3ee5e6b4b0d3255bfef95601890afd80709"],
        counterexamples=[
            "a1b2c3",
            "A1B2C3D",
            "g1b2c3d",
            "da39a3ee5e6b4b0d3255bfef95601890afd807091",
        ],
        notes=["SHA-256 repositories use 64-character hashes, which this recipe does not accept."],
    )
)
