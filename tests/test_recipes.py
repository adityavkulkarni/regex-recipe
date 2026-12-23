"""Recipe tests: documented examples, plus equivalence with authoritative implementations.

Where a standard library parser or an official regex exists, hypothesis generates
thousands of inputs and checks the recipe agrees with it exactly.
"""

from __future__ import annotations

import datetime as dt
import ipaddress
import json
import re
import uuid as uuid_module

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from regex_recipes import Regex, Str, recipes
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
    assert recipes.ipv4.extract(log) == ["10.0.0.7", "192.168.1.20", "99.1.1.1"]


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
