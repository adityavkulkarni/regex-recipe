"""Recipe tests: documented examples, plus equivalence with authoritative implementations.

Where a standard library parser or an official regex exists, hypothesis generates
thousands of inputs and checks the recipe agrees with it exactly.
"""

from __future__ import annotations

import datetime as dt
import ipaddress
import json
import re
import time
import uuid as uuid_module

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from regex_recipes import CharSet, Regex, Str, recipes
from regex_recipes.flavors import FLAVORS, UnsupportedFeatureError

ALL = recipes.catalog()
IDS = [r.name for r in ALL]


# --------------------------------------------------------------------------------------
# Catalog integrity
# --------------------------------------------------------------------------------------


def test_catalog_size_and_uniqueness():
    assert len(ALL) >= 50
    assert len(set(IDS)) == len(IDS)


@pytest.mark.parametrize("recipe", ALL, ids=IDS)
def test_metadata(recipe):
    assert recipe.title and recipe.description and recipe.category
    assert recipe.examples, "every recipe needs examples"
    assert recipe.counterexamples, "every recipe needs counterexamples"
    for ref in recipe.references:
        assert ref.startswith("https://")


@pytest.mark.parametrize("recipe", ALL, ids=IDS)
def test_examples_match(recipe):
    for text in recipe.examples:
        assert recipe.is_valid(text), f"{recipe.name} should match {text!r}"


@pytest.mark.parametrize("recipe", ALL, ids=IDS)
def test_counterexamples_do_not_match(recipe):
    for text in recipe.counterexamples:
        assert not recipe.is_valid(text), f"{recipe.name} should not match {text!r}"


@pytest.mark.parametrize("recipe", ALL, ids=IDS)
def test_exports_or_explains_why_not(recipe):
    supported = recipe.supported_flavors()
    assert "python" in supported
    for key, flavor in FLAVORS.items():
        if key in supported:
            assert recipe.to(flavor)
            assert recipe.to_code(flavor)
        else:
            with pytest.raises(UnsupportedFeatureError):
                recipe.to(flavor)


def test_portable_recipes_export_everywhere():
    """Only recipes that genuinely need lookarounds may be missing from Go/Rust."""
    not_portable = {r.name for r in ALL if "go" not in r.supported_flavors()}
    assert not_portable == {"password"}


@pytest.mark.parametrize("recipe", ALL, ids=IDS)
def test_explain(recipe):
    text = recipe.explain()
    assert text.startswith(recipe.title)
    text.encode("ascii")


@pytest.mark.parametrize("recipe", ALL, ids=IDS)
def test_composable_and_reusable(recipe):
    twice = Regex(recipe.prefix_names("a_"), Str(" | "), recipe.prefix_names("b_"))
    sample = recipe.examples[0]
    assert twice.fullmatch(f"{sample} | {sample}")


# --------------------------------------------------------------------------------------
# Registry API
# --------------------------------------------------------------------------------------


def test_lookup():
    assert recipes.get("IPv4") is recipes.ipv4
    assert recipes.get("hex-color") is recipes.hex_color
    with pytest.raises(KeyError, match="Did you mean"):
        recipes.get("ip")
    assert recipes.ipv4 in recipes.search("ip")
    assert "internet" in recipes.categories()


def test_extract_from_text():
    log = "Failed login from 10.0.0.7 and 192.168.1.20; next try 999.1.1.1"
    # 999.1.1.1 is not an address, and "99.1.1.1" inside it is not reported
    assert recipes.ipv4.extract(log) == ["10.0.0.7", "192.168.1.20"]


def test_named_groups():
    m = recipes.semver.fullmatch("1.4.2-rc.1+build.7")
    assert m and m.group("major", "minor", "patch") == ("1", "4", "2")
    assert m.group("prerelease") == "rc.1" and m.group("buildmetadata") == "build.7"
    m = recipes.iso_datetime.fullmatch("2024-01-31T09:30:15.25+05:30")
    assert m and m.group("year") == "2024" and m.group("fraction") == "25"
    assert m.group("offset") == "+05:30"
    m = recipes.credit_card.fullmatch("378282246310005")
    assert m and m.lastgroup == "amex"
    m = recipes.url.fullmatch("https://example.com:8443/a?b=1")
    assert m and m.group("host") == "example.com" and m.group("port") == "8443"


def test_password_factory():
    strict = recipes.password(min_length=12, symbol=True)
    assert strict.is_valid("Correct-Horse-9")
    assert not strict.is_valid("CorrectHorse9")
    assert not strict.is_valid("Sh0rt!")
    assert strict.params["min_length"] == 12
    assert (
        recipes.password(lowercase=False, uppercase=False, digit=False).is_valid("        x")
        is False
    )
    assert recipes.password(allow_spaces=True).is_valid("pass Word 1")
    with pytest.raises(TypeError):
        recipes.email(strict=True)
    with pytest.raises(ValueError):
        recipes.password(min_length=0)


def test_password_lookaheads_do_not_backtrack_catastrophically():
    import time

    start = time.perf_counter()
    recipes.password.is_valid("a" * 50_000)
    assert time.perf_counter() - start < 0.5


# --------------------------------------------------------------------------------------
# Equivalence with authoritative implementations
# --------------------------------------------------------------------------------------

WHATWG_EMAIL = re.compile(
    r"^[a-zA-Z0-9.!#$%&'*+\/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*$"
)

SEMVER_ORG = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<prerelease>(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+(?P<buildmetadata>[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)


def _accepts(parser, text):
    try:
        parser(text)
    except ValueError:
        return False
    return True


@settings(max_examples=3000)
@given(st.text(alphabet="ab1-.@_+'Z", max_size=20))
def test_email_equals_whatwg(text):
    assert recipes.email.is_valid(text) == bool(WHATWG_EMAIL.fullmatch(text))


@settings(max_examples=3000)
@given(st.text(alphabet="0123aZ-+.", max_size=16))
def test_semver_equals_semver_org(text):
    ours = recipes.semver.fullmatch(text)
    official = SEMVER_ORG.fullmatch(text)
    assert bool(ours) == bool(official)
    if ours and official:
        assert ours.groupdict() == official.groupdict()


@settings(max_examples=3000)
@given(st.text(alphabet="0123456789.", max_size=17))
def test_ipv4_equals_ipaddress_on_random_text(text):
    assert recipes.ipv4.is_valid(text) == _accepts(ipaddress.IPv4Address, text)


@given(st.integers(0, 2**32 - 1))
def test_ipv4_accepts_every_address(n):
    assert recipes.ipv4.is_valid(str(ipaddress.IPv4Address(n)))


@settings(max_examples=2000)
@given(st.integers(0, 2**128 - 1))
def test_ipv6_accepts_every_address_form(n):
    addr = ipaddress.IPv6Address(n)
    for text in (str(addr), addr.exploded, addr.compressed.upper()):
        assert recipes.ipv6.is_valid(text), text


@settings(max_examples=3000)
@given(st.text(alphabet="0af:.1F", max_size=24))
def test_ipv6_equals_ipaddress_on_random_text(text):
    assert recipes.ipv6.is_valid(text) == _accepts(ipaddress.IPv6Address, text)


@settings(max_examples=500)
@given(st.integers(0, 2**32 - 1), st.integers(0, 32))
def test_ipv4_cidr(n, prefix):
    assert recipes.ipv4_cidr.is_valid(f"{ipaddress.IPv4Address(n)}/{prefix}")


@given(st.uuids())
def test_uuid_accepts_generated(value):
    assert recipes.uuid.is_valid(str(value))
    assert recipes.uuid.is_valid(str(value).upper())
    assert uuid_module.UUID(str(value)) == value


def _json_number(text):
    if not text or text.strip() != text:
        raise ValueError
    value = json.loads(text)
    if not isinstance(value, (int, float)):
        raise ValueError
    return value


@settings(max_examples=3000)
@given(st.text(alphabet="0123456789-+.eE", max_size=12))
def test_json_number_equals_json_loads(text):
    assert recipes.json_number.is_valid(text) == _accepts(_json_number, text)


@settings(max_examples=3000)
@given(st.text(alphabet="0123456789-+.eE", max_size=12))
def test_float_number_equals_python_float(text):
    assert recipes.float_number.is_valid(text) == _accepts(float, text)


@given(st.dates())
def test_iso_date_accepts_every_real_date(day):
    assert recipes.iso_date.is_valid(day.isoformat())


_OFFSETS = st.integers(-(23 * 60 + 59), 23 * 60 + 59).map(
    lambda minutes: dt.timezone(dt.timedelta(minutes=minutes))
)


@given(st.datetimes(timezones=st.none() | _OFFSETS))
def test_iso_datetime_and_rfc3339_accept_python_isoformat(moment):
    text = moment.isoformat()
    assert recipes.iso_datetime.is_valid(text), text
    assert recipes.rfc3339.is_valid(text) == (moment.tzinfo is not None), text


# --- searching text: standalone matches -------------------------------------------------


@pytest.mark.parametrize("recipe", [r for r in recipes.catalog() if r.name != "password"], ids=str)
def test_examples_are_extracted_whole_from_prose(recipe):
    for ex in recipe.examples:
        for text in (f"see {ex} here", f"({ex})", f"{ex}, {ex}.", f"\t{ex}\n"):
            assert ex in recipe.extract(text), (text, recipe.extract(text))


@pytest.mark.parametrize(
    ("name", "text", "expected"),
    [
        (
            "ipv4",
            "300.1.1.1 1.2.3.400 1.2.3.4 10.0.0.1, 10.0.0.2.",
            ["1.2.3.4", "10.0.0.1", "10.0.0.2"],
        ),
        ("semver", "released v1.2.3-rc.1 and 2.0.0.", ["1.2.3-rc.1", "2.0.0"]),
        ("semver", "1.0.0-0A.is.legal", ["1.0.0-0A.is.legal"]),
        ("iso_date", "2024-01-01T10:30:00Z 2024-13-01 12024-01-01", ["2024-01-01"]),
        ("time_24h", "at 2024-01-01T10:30:00Z", ["10:30:00"]),
        ("hex_color", "#fff #fffff #a1b2c3;", ["#fff", "#a1b2c3"]),
        ("usd_amount", "US$5 and $1,000.50", ["$5", "$1,000.50"]),
        ("uuid", "x123e4567-e89b-12d3-a456-426614174000", []),
        ("email", "mailto:ada@example.com, (bob@x.org).", ["ada@example.com", "bob@x.org"]),
        (
            "url",
            "See https://x.org/a. Also (https://en.wikipedia.org/wiki/A_(b)) and [d](https://e.com/f?x=1).",
            ["https://x.org/a", "https://en.wikipedia.org/wiki/A_(b)", "https://e.com/f?x=1"],
        ),
    ],
)
def test_search_finds_standalone_matches(name, text, expected):
    assert recipes.get(name).extract(text) == expected


def test_standalone_search_methods_agree():
    text = "a 300.1.1.1 b 10.0.0.1 c"
    ip = recipes.ipv4
    assert ip.search(text).group(0) == "10.0.0.1"
    assert ip.test(text) and not ip.test("300.1.1.1")
    assert ip.findall(text) == ["10.0.0.1"]
    assert [m.group(0) for m in ip.finditer(text)] == ["10.0.0.1"]
    assert ip.sub("IP", text) == "a 300.1.1.1 b IP c"
    assert ip.subn("IP", text) == ("a 300.1.1.1 b IP c", 1)
    assert ip.split(text) == ["a 300.1.1.1 b ", " c"]
    assert ip.match("10.0.0.1x") is not None and ip.match("10.0.0.12") is not None
    assert ip.match("10.0.0.256") is None
    # validation and the bare pattern are unaffected
    assert ip.is_valid("10.0.0.1") and ip.fullmatch("10.0.0.1")
    assert ip.compile().search("300.1.1.1").group(0) == "0.1.1.1"


def test_standalone_pattern_exports():
    js = recipes.ipv4.standalone().to("javascript")
    assert js.startswith("/(?:(?<![0-9])|(?![0-9]))")
    with pytest.raises(UnsupportedFeatureError):
        recipes.ipv4.standalone().to("go")
    assert recipes.ipv4.standalone() is recipes.ipv4.standalone()  # cached
    loose = recipes.ipv4.standalone(boundary=CharSet("."))
    assert loose.search("300.1.1.1").group(0) == "300.1.1.1"[2:]  # only '.' is refused now


def test_standalone_cache_is_dropped_on_copy():
    ci = recipes.uuid.with_flags(re.IGNORECASE)
    assert ci.standalone() is not recipes.uuid.standalone()
    assert ci.extract("ID 123E4567-E89B-12D3-A456-426614174000") != []


_BOUNDARY_TEXT = st.text(alphabet="0123456789abcdefABCDEF.:-_/#$@% ()\n", max_size=60)


@pytest.mark.parametrize("recipe", [r for r in recipes.catalog() if r.name != "password"], ids=str)
@settings(max_examples=60, deadline=None)
@given(noise=_BOUNDARY_TEXT, which=st.integers(0, 10**6))
def test_fast_search_equals_inline_standalone_pattern(recipe, noise, which):
    """Recipe search methods skip the start check inside the regex for speed; they must
    find exactly what the single exported standalone pattern finds."""
    sample = (recipe.examples + recipe.counterexamples)[
        which % len(recipe.examples + recipe.counterexamples)
    ]
    cut = which % (len(noise) + 1)
    text = noise[:cut] + sample + noise[cut:]
    inline = recipe.standalone().compile()
    assert [m.span() for m in recipe.finditer(text)] == [m.span() for m in inline.finditer(text)]
    assert recipe.findall(text) == inline.findall(text)
    assert recipe.sub("<\\g<0>>", text) == inline.sub("<\\g<0>>", text)
    assert recipe.subn(lambda m: "#", text, count=1) == inline.subn(lambda m: "#", text, count=1)
    assert recipe.split(text, maxsplit=2) == inline.split(text, maxsplit=2)
    first = inline.search(text)
    assert (recipe.search(text) and recipe.search(text).span()) == (first and first.span())
    head = inline.match(text)
    assert (recipe.match(text) and recipe.match(text).span()) == (head and head.span())


def test_no_recipe_matches_empty_text():
    for recipe in recipes.catalog():
        assert not recipe.is_valid(""), recipe.name


def _hostile_inputs(recipe):
    """Inputs that make backtracking engines explode on nested quantifiers: runs of a
    recipe's own characters and fragments, ending where a match has to fail. Each extra
    character doubles the time of an exponential pattern: 28 take seconds, yet finish."""
    chars = sorted({c for ex in recipe.examples for c in ex})
    samples = [c * 28 + tail for c in chars for tail in ("!", "\x00", " ")]
    for ex in recipe.examples[:5]:
        samples.append(ex * 6 + "\x00")
        samples += [ex[i : i + 2] * 12 + "!" for i in range(min(len(ex) - 1, 24))]
        if len(ex) > 1:
            samples.append(ex[:-1] * 8)
    return samples


def _hostile_seconds(recipe):
    compiled = recipe.compile()
    start = time.perf_counter()
    for text in _hostile_inputs(recipe):
        compiled.fullmatch(text)
        recipe.search(text)
        recipe.findall(text)
    return time.perf_counter() - start


@pytest.mark.parametrize("recipe", ALL, ids=IDS)
def test_no_catastrophic_backtracking(recipe):
    assert _hostile_seconds(recipe) < 0.5


def test_hostile_inputs_would_catch_a_catastrophic_pattern():
    from regex_recipes import OneOrMore, Recipe

    bad = Recipe(
        "nested",
        OneOrMore(OneOrMore("a")),  # (?:a+)+b: the classic exponential pattern
        "b",
        title="t",
        description="d",
        category="test",
        examples=["aab"],
    )
    assert "a" * 28 + "!" in _hostile_inputs(bad)
    # 23 characters of that shape already take about 0.1 s (28 take seconds)
    start = time.perf_counter()
    bad.compile().fullmatch("a" * 23 + "!")
    assert time.perf_counter() - start > 0.02
