"""Internet and network formats: email, domains, URLs, IP addresses, ports."""

from __future__ import annotations

from regex_recipes.charclass import (
    Alphanumeric,
    AsciiDigit,
    CharClass,
    CharSet,
    HexDigit,
    Letter,
    Whitespace,
)
from regex_recipes.core import Component, NamedGroup, OneOf, Optional, Str, ZeroOrMore
from regex_recipes.numeric import NumberRange
from regex_recipes.recipes._recipe import Recipe, register

__all__ = [
    "email",
    "domain",
    "url",
    "ipv4",
    "ipv6",
    "ipv4_cidr",
    "ipv6_cidr",
    "mac_address",
    "port",
    "slug",
]

CATEGORY = "internet"

_alnum = Alphanumeric()
_alnum_hyphen = Alphanumeric() | "-"


def _dns_label() -> Component:
    # RFC 1123 label: 1-63 letters/digits/hyphens, not starting or ending with a hyphen.
    return (_alnum + Optional(_alnum_hyphen.at_most(61) + _alnum)).labeled(
        "a domain label (letters, digits and inner hyphens, up to 63 characters)"
    )


# --------------------------------------------------------------------------------------

email = register(
    Recipe(
        "email",
        (_alnum | CharSet(".!#$%&'*+/=?^_`{|}~-"))
        .one_or_more()
        .labeled("the local part (letters, digits and .!#$%&'*+/=?^_`{|}~-)"),
        "@",
        _dns_label(),
        ZeroOrMore(Str(".") + _dns_label()),
        title="Email address",
        description=(
            "An email address as browsers validate <input type=email> (the WHATWG HTML "
            "definition): practical, and deliberately simpler than RFC 5322."
        ),
        category=CATEGORY,
        examples=[
            "user@example.com",
            "first.last+tag@sub.example.co.uk",
            "x_y-z@my-domain.org",
            "o'brien@example.ie",
            "a@b",
        ],
        counterexamples=[
            "plainaddress",
            "@example.com",
            "user@",
            "user@-example.com",
            "user@example-.com",
            "user@example..com",
            "user name@example.com",
            "user@exa_mple.com",
        ],
        references=["https://html.spec.whatwg.org/multipage/input.html#valid-e-mail-address"],
        notes=[
            "Accepts single-label domains such as user@localhost, like browsers do.",
            "Quoted local parts and IP-literal domains (RFC 5322) are not accepted.",
        ],
    )
)

_tld = (Letter() + _alnum_hyphen.at_most(61) + _alnum).labeled(
    "a top-level domain (starts with a letter, at least 2 characters)"
)

domain = register(
    Recipe(
        "domain",
        (_dns_label() + ".").one_or_more(),
        _tld,
        title="Domain name",
        description="A fully qualified domain name with at least one dot, e.g. example.com.",
        category=CATEGORY,
        examples=[
            "example.com",
            "sub.domain.co.uk",
            "xn--bcher-kva.example",
            "a-b.io",
            "x.y.museum",
        ],
        counterexamples=[
            "localhost",
            "-bad.com",
            "bad-.com",
            "exa mple.com",
            "example.c",
            "1.2.3.4",
        ],
        references=["https://www.rfc-editor.org/rfc/rfc1123#section-2.1"],
        notes=["Internationalized names must be given in punycode (xn--...)."],
    )
)

_octet = NumberRange(0, 255).labeled("a number from 0 to 255")

ipv4 = register(
    Recipe(
        "ipv4",
        _octet,
        (Str(".") + _octet).times(3),
        title="IPv4 address",
        description="A dotted-decimal IPv4 address such as 192.168.0.1.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["192.168.1.1", "0.0.0.0", "255.255.255.255", "10.0.0.254", "8.8.8.8"],
        counterexamples=["256.1.1.1", "1.2.3", "1.2.3.4.5", "01.2.3.4", "1.2.3.-4", "a.b.c.d"],
        references=["https://www.rfc-editor.org/rfc/rfc3986#section-3.2.2"],
        notes=["Leading zeros are rejected (01.2.3.4 is ambiguous), as Python's ipaddress does."],
    )
)


def _ipv6() -> Component:
    # RFC 3986 section 3.2.2 IPv6address grammar, alternative by alternative.
    h16 = HexDigit().between(1, 4)
    ls32 = OneOf(h16 + ":" + h16, ipv4.without_captures())

    def head(n: int) -> Component:
        return (h16 + ":").times(n)

    def prefix(n: int) -> Component:  # [ *n( h16 ":" ) h16 ]
        return Optional((h16 + ":").at_most(n) + h16)

    forms = [
        head(6) + ls32,
        "::" + head(5) + ls32,
        Optional(h16) + "::" + head(4) + ls32,
        prefix(1) + "::" + head(3) + ls32,
        prefix(2) + "::" + head(2) + ls32,
        prefix(3) + "::" + h16 + ":" + ls32,
        prefix(4) + "::" + ls32,
        prefix(5) + "::" + h16,
        prefix(6) + "::",
    ]
    return OneOf(*forms).labeled("an IPv6 address (any RFC 4291 text form)")


ipv6 = register(
    Recipe(
        "ipv6",
        _ipv6(),
        title="IPv6 address",
        description=(
            "An IPv6 address in any standard text form: full, ::-compressed, or with an "
            "embedded IPv4 address (::ffff:192.0.2.1)."
        ),
        category=CATEGORY,
        examples=[
            "2001:0db8:85a3:0000:0000:8a2e:0370:7334",
            "2001:db8:85a3::8a2e:370:7334",
            "::1",
            "::",
            "fe80::",
            "1::8",
            "1:2:3:4:5:6:7::",
            "::ffff:192.0.2.128",
            "64:ff9b::192.0.2.33",
        ],
        counterexamples=[
            "2001:db8:85a3::8a2e::7334",
            "1:2:3:4:5:6:7:8:9",
            "12345::",
            "::ffff:256.0.0.1",
            "gggg::",
            ":1:2::",
            "1.2.3.4",
        ],
        references=[
            "https://www.rfc-editor.org/rfc/rfc4291#section-2.2",
            "https://www.rfc-editor.org/rfc/rfc3986#section-3.2.2",
        ],
        notes=[
            "Zone indexes (fe80::1%eth0) are not accepted.",
            "Validate with fullmatch(); when searching text, surround it with boundaries.",
        ],
    )
)

ipv4_cidr = register(
    Recipe(
        "ipv4_cidr",
        ipv4.without_captures(),
        "/",
        NumberRange(0, 32).labeled("a prefix length from 0 to 32"),
        title="IPv4 CIDR block",
        description="An IPv4 network in CIDR notation, e.g. 10.0.0.0/8.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["10.0.0.0/8", "192.168.1.0/24", "0.0.0.0/0", "255.255.255.255/32"],
        counterexamples=["10.0.0.0/33", "10.0.0.0", "10.0.0/8", "10.0.0.0/08", "10.0.0.0/"],
        references=["https://www.rfc-editor.org/rfc/rfc4632#section-3.1"],
    )
)

ipv6_cidr = register(
    Recipe(
        "ipv6_cidr",
        ipv6.without_captures(),
        "/",
        NumberRange(0, 128).labeled("a prefix length from 0 to 128"),
        title="IPv6 CIDR block",
        description="An IPv6 network in CIDR notation, e.g. 2001:db8::/32.",
        category=CATEGORY,
        examples=["2001:db8::/32", "::/0", "fe80::/10", "::1/128"],
        counterexamples=["2001:db8::/129", "2001:db8::", "2001:db8::/-1", "::1/0128"],
        references=["https://www.rfc-editor.org/rfc/rfc4291#section-2.3"],
    )
)

_hex2 = HexDigit().times(2)
_hex4 = HexDigit().times(4)

mac_address = register(
    Recipe(
        "mac_address",
        OneOf(
            (_hex2 + ":").times(5) + _hex2,
            (_hex2 + "-").times(5) + _hex2,
            (_hex4 + ".").times(2) + _hex4,
        ),
        title="MAC address",
        description=(
            "A 48-bit MAC address: 00:1A:2B:3C:4D:5E, 00-1A-2B-3C-4D-5E or Cisco-style "
            "001a.2b3c.4d5e (one separator style throughout)."
        ),
        category=CATEGORY,
        examples=["00:1A:2B:3C:4D:5E", "00-1a-2b-3c-4d-5e", "001a.2b3c.4d5e", "ff:ff:ff:ff:ff:ff"],
        counterexamples=[
            "00:1A:2B:3C:4D",
            "00:1A-2B:3C:4D:5E",
            "001A2B3C4D5E",
            "00:1G:2B:3C:4D:5E",
        ],
        references=["https://standards.ieee.org/products-programs/regauth/"],
    )
)

port = register(
    Recipe(
        "port",
        NumberRange(0, 65535),
        title="Port number",
        description="A TCP/UDP port number from 0 to 65535.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["0", "22", "80", "443", "8080", "65535"],
        counterexamples=["65536", "-1", "080", "99999", "http"],
        references=["https://www.rfc-editor.org/rfc/rfc6335#section-6"],
    )
)

_lower_alnum = CharSet("abcdefghijklmnopqrstuvwxyz0123456789")

slug = register(
    Recipe(
        "slug",
        _lower_alnum.one_or_more(),
        ZeroOrMore("-" + _lower_alnum.one_or_more()),
        title="URL slug",
        description="A lowercase URL slug: words of letters and digits joined by single hyphens.",
        category=CATEGORY,
        examples=["hello-world", "my-post-2024", "a", "regex-recipes"],
        counterexamples=[
            "Hello-World",
            "hello--world",
            "-hello",
            "hello-",
            "hello_world",
            "hello world",
        ],
    )
)

# A path may contain punctuation but not end with it, so links in prose don't swallow
# the sentence's "." or ")"; balanced parentheses are kept (Wikipedia-style links).
_url_char = CharClass(Whitespace(), CharSet('()<>"'), negate=True)
_url_last_char = CharClass(Whitespace(), CharSet("()<>\".,:;!?'*]}"), negate=True)
_url_parens = Str("(") + _url_char.zero_or_more() + ")"
_url_path = (
    CharSet("/?#")
    + Optional(
        ZeroOrMore(OneOf(_url_char, _url_parens)),
        OneOf(_url_last_char, _url_parens),
    )
).labeled("a path, query or fragment (not ending in punctuation)")

url = register(
    Recipe(
        "url",
        NamedGroup("scheme", Str("http") + Optional("s")),
        "://",
        NamedGroup(
            "host",
            OneOf(
                domain.without_captures(),
                ipv4.without_captures(),
                "localhost",
                Str("[") + ipv6.without_captures() + "]",
            ),
        ),
        Optional(":" + NamedGroup("port", NumberRange(0, 65535))),
        Optional(NamedGroup("path", _url_path)),
        title="Web URL",
        description=(
            "An http or https URL with a domain, IPv4, [IPv6] or localhost host, an optional "
            "port, and an optional path/query/fragment. Groups: scheme, host, port, path."
        ),
        category=CATEGORY,
        examples=[
            "https://example.com",
            "http://localhost:8000/api?x=1#top",
            "https://192.168.0.1/path",
            "https://sub.example.co.uk/a/b.html?q=regex&lang=en",
            "http://[::1]:8080/",
            "https://en.wikipedia.org/wiki/Python_(programming_language)",
            "https://example.com/search?q=a,b;c",
        ],
        counterexamples=[
            "ftp://example.com",
            "https//example.com",
            "http://",
            "http://exa mple.com",
            "http://example.com:99999",
            "example.com",
        ],
        references=["https://www.rfc-editor.org/rfc/rfc3986"],
        notes=[
            "Userinfo (user:pass@host) is not accepted.",
            "A URL may not end with . , : ; ! ? ' * ] } or an unbalanced ), so URLs "
            "extracted from prose leave out the sentence's punctuation.",
        ],
    )
)
