"""The search engine in regex_recipes._scan must give exactly the results of re.

Every test compares against ``re`` itself: spans, groups, findall, sub and split. The
fixture ``eager`` makes the engine jump between literals wherever the analysis allows,
whatever it costs, even in short text: once never handing over to ``re``, and once
handing over after every few candidates, so every path runs on small examples.
"""

import re
import sys

import pytest
from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st

from regex_recipes import Raw, Regex, _scan

FLAG_SETS = [0, re.I, re.M, re.S, re.A, re.I | re.M, re.I | re.A, re.M | re.S, re.X]


def _always_jump(gap, span):
    def plan_scan(lits, skip, reach):
        return _scan._Scan(tuple(_scan._one(lit) for lit in lits), reach, gap, span)

    return plan_scan


@pytest.fixture(params=["sparse", "dense"])
def eager(request, monkeypatch):
    monkeypatch.setattr(_scan, "SHORT", 0)
    monkeypatch.setattr(_scan, "_CHECK", 3)
    # Tiny windows and batches, so short texts cross their limits too.
    monkeypatch.setattr(_scan, "_WINDOW", 2)
    monkeypatch.setattr(_scan, "_BATCH", 2)
    jump = _always_jump(0.0, 0) if request.param == "sparse" else _always_jump(1e9, 5)
    monkeypatch.setattr(_scan, "_plan_scan", jump)
    monkeypatch.setattr(_scan, "_FACTS", {})


def spans(matches):
    return [(m.span(), m.groups()) for m in matches]


def one(m):
    return None if m is None else (m.span(), m.groups())


def assert_same(pattern, flags, text):
    """``Regex(Raw(pattern))`` gives the results ``re`` gives, through every method."""
    p = re.compile(pattern, flags)
    rx = Regex(Raw(pattern), flags=flags)
    assert spans(rx.finditer(text)) == spans(p.finditer(text)), "finditer"
    assert one(rx.search(text)) == one(p.search(text)), "search"
    assert rx.test(text) == (p.search(text) is not None), "test"
    assert one(rx.match(text)) == one(p.match(text)), "match"
    assert rx.findall(text) == p.findall(text), "findall"
    assert rx.extract(text) == [m.group(0) for m in p.finditer(text)], "extract"
    assert rx.subn("<>", text) == p.subn("<>", text), "subn"
    assert rx.sub(lambda m: f"[{m.group(0)}]", text, 2) == p.sub(
        lambda m: f"[{m.group(0)}]", text, 2
    ), "sub with count"
    assert rx.sub(r"<\g<0>>", text) == p.sub(r"<\g<0>>", text), "sub with template"
    assert rx.split(text) == p.split(text), "split"
    assert rx.split(text, 1) == p.split(text, 1), "split with maxsplit"


# ---- what the analysis finds ------------------------------------------------------------


class TestAnalysis:
    @pytest.mark.parametrize(
        ("pattern", "text", "lo", "hi"),
        [
            (r"\w+\s+Holmes", "Holmes", 2, None),
            (r"[a-q][^u-z]{13}x", "x", 14, 14),
            (r"[a-zA-Z]+ing", "ing", 1, None),
            (r"\d{3}-\d{4}", "-", 3, 3),
            (r"(?m)^zbc", "zbc", 0, 0),
            (r"[\w.+-]+@[\w.-]+\.[\w.-]+", "@", 1, None),
            (r"\s[a-zA-Z]{0,12}ing\s", "ing", 1, 13),
            (r"(\s*)(# [Nn][Oo])", "# ", 0, None),
            (r"(?:ab|cb)x\d", "x", 2, 2),  # re factors out common prefixes only
        ],
    )
    def test_jumps_to(self, pattern, text, lo, hi):
        scan = _scan.analyze(pattern, 0).scan
        assert scan is not None and len(scan.lits) == 1
        one = scan.lits[0]
        assert one.text == text and one.lo == lo
        assert (one.hi >= _scan.INF) if hi is None else one.hi == hi

    @pytest.mark.parametrize(
        ("pattern", "texts"),
        [
            ("agggtaaa|tttaccct", {"agggtaaa", "tttaccct"}),
            ("[cgt]gggtaaa|tttaccc[acg]", {"gggtaaa", "tttaccc"}),
            (".{0,2}(Tom|Sawyer|Huckleberry|Finn)", {"Tom", "Sawyer", "Huckleberry", "Finn"}),
            ("([A-Za-z]awyer|[A-Za-z]inn)\\s", {"awyer", "inn"}),
            ("(\\w+)://(\\S+)|([^ @]+)@([^ @]+)", {"://", "@"}),
            ("x?(?:a(?:bc|de)|fg)", {"bc", "de", "fg"}),
            ("x?(?:ab|c(?:bc|de)q)", {"ab", "q"}),
        ],
    )
    def test_text_one_of_which_every_match_has(self, pattern, texts):
        facts = _scan.analyze(pattern, 0)
        assert facts.needle is None and set(facts.any_of) == texts

    @pytest.mark.parametrize(
        "pattern",
        [
            "agggtaaa|tttaccct",
            "[cgt]gggtaaa|tttaccc[acg]",
            ".{0,2}(Tom|Sawyer|Huckleberry|Finn)",
            "([A-Za-z]awyer|[A-Za-z]inn)\\s",
            "(\\w+)://(\\S+)|([^ @]+)@([^ @]+)",
        ],
    )
    def test_jumps_to_any_of(self, pattern):
        facts = _scan.analyze(pattern, 0)
        assert facts.scan is not None
        assert {one.text for one in facts.scan.lits} == set(facts.any_of)

    @pytest.mark.parametrize(
        "pattern",
        [
            "Sherlock|Street",  # re scans for the common prefix "S" itself
            "a|b@",  # one branch has no literal
            "|".join(f"w{i}x" for i in range(20)),  # too many branches
            "Sherlock|Holmes|Watson|Irene|Adler|John|Baker",  # re skips to [SHWIAJB] fast
            "the|and|of",  # common words
        ],
    )
    def test_no_jumping_to_any_of(self, pattern):
        scan = _scan.analyze(pattern, 0).scan
        assert scan is None or len(scan.lits) == 1

    @pytest.mark.parametrize(
        "pattern",
        [
            "Sherlock Holmes",  # re scans for a literal prefix itself
            "(?i)Sherlock",  # no exact text
            "a|b",  # nothing for str.find to beat
            r"a*",  # can match empty text
            r"(a|b)\1c",  # a backreference before the text: start unknown
            r"(?s).*@",  # anything can precede the text
            r"x?",
        ],
    )
    def test_no_jumping(self, pattern):
        assert _scan.analyze(pattern, 0).scan is None

    @pytest.mark.parametrize(
        "pattern",
        [
            r"^.bc(d|e)",
            r"\Azbc",
            r"^Sherlock\w+",
            r"\A(?:ab|cd)x",
            r"(?:^a|^b)\w+bc",  # the parser moves the shared ^ out front
        ],
    )
    def test_nothing_to_skip_where_re_tries_only_the_start(self, pattern):
        facts = _scan.analyze(pattern, 0)
        assert facts.needle is not None or facts.any_of is not None  # short text: rejected
        assert facts.scan is None and not facts.check  # long text: left to re

    @pytest.mark.parametrize("pattern", [r"(?m)^\w+bc", r"(?:^a|b)\w+bc", r"(^)\w+bc"])
    def test_start_anchors_where_re_tries_every_position(self, pattern):
        assert _scan.analyze(pattern, 0).check

    @pytest.mark.parametrize(
        ("pattern", "flags", "needle"),
        [
            ("(?i)a@b", 0, "@"),  # "@" has no other case
            ("a@b", re.I, "@"),
            ("(?i:a)#(?-i:b)", 0, "#b"),
            ("(?a)é@", re.I, "é@"),  # ASCII mode: é is matched only by itself
            ("x(?=abc)", 0, "x"),  # lookarounds consume nothing
            ("(?:abc){2,5}", 0, "abcabc"),
            ("(?:ab|cab)z", 0, "z"),
            ("[@]", 0, "@"),
            ("a{0}b", 0, "b"),
        ],
    )
    def test_quick_rejection_text(self, pattern, flags, needle):
        assert _scan.analyze(pattern, flags).needle == needle

    @pytest.mark.parametrize(
        ("pattern", "tail"),
        [(r"[XYZ]ABC$", 6), (r"x\Z", 3), (r"(?:ab|c)$", 4), (r"(a$|bc\Z)", 4)],
    )
    def test_end_anchored(self, pattern, tail):
        assert _scan.analyze(pattern, 0).tail == tail

    @pytest.mark.parametrize("pattern", [r"(?m)ab$", r"a+$", r"ab$|c", r"ab(?=$)"])
    def test_not_end_anchored(self, pattern):
        assert _scan.analyze(pattern, 0).tail is None

    def test_unsupported_syntax_falls_back(self):
        assert _scan.facts_for(re.compile("x" * 30_000)).needle is None

    @pytest.mark.skipif(sys.version_info < (3, 11), reason="possessive syntax is 3.11+")
    def test_possessive_patterns_get_shortcuts_only_where_re_is_right(self):
        # early 3.11 releases match possessive repeats wrongly (CPython gh-100061)
        facts = _scan.facts_for(re.compile(r"\w++@"))
        assert (facts.needle == "@") == _scan._possessive_ok()


# ---- same results as re: hand-picked cases ----------------------------------------------

TEXTS = [
    "",
    "Holmes",
    "Mr Sherlock Holmes and Holmes, Holmes.\nHolmes  Holmes!",
    "singing ring sing ing kingdom\nbring",
    "abcdefghijklmnopqrstx " * 3 + "ax",
    "1.2.3.4 10.0.0.1 999.1.1.1 1.2.3 .1.1.1.1 255.255.255.255.",
    "a@b c@ @d e@f.g @ @@ x@y@z",
    "ab\nab\n\nab",
    "x" * 50 + "x1",
    "αβγ@δ é@é 𝔘@𝔙 ß@SS",
    "agggtaaa tttaccct cgggtaaa tttacccg xagggtaaax",
    "Tom Sawyer and Huckleberry Finn; aTom xxSawyer, Finn's river Tom",
    "see http://a.b/c or mail x@y, ftp://z and @ alone",
]
PATTERNS = [
    (r"\w+\s+Holmes", 0),
    (r"\w+\s+Holmes\s+\w+", 0),
    (r"[a-zA-Z]+ing", 0),
    (r"\s[a-zA-Z]{0,12}ing\s", 0),
    (r"[a-q][^u-z]{13}x", 0),
    (
        r"(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)",
        0,
    ),
    (r"[\w.+-]+@[\w.-]+\.[\w.-]+", 0),
    (r"(\w+)@(\w+)", 0),
    (r"(?<=a)b", 0),
    (r"(?<![a-z])ab", 0),
    (r"\bing\b", 0),
    (r"ng\b", 0),
    (r"\Bing", 0),
    (r"ab$", 0),
    (r"ab\Z", 0),
    (r"(?m)^ab$", 0),
    (r"(?m)^ab", 0),
    (r"x\d", 0),
    (r".*.*=.*", 0),
    (r"(?s).@", 0),
    (r"@(?=\w)", 0),
    (r"@(?=[^@]*@)", 0),
    (r"@(?!\w{2})", 0),
    (r"(a)?(?(1)b|c)@", 0),
    (r"(\w)\1", 0),
    (r"(?i)H@", 0),
    (r"(?a)\w+@\w+", 0),
    (r"\w+@\w+", re.A),
    (r"(?i:é)@", 0),
    (r"[^\n]{2}@", 0),
    (r"(?:Holmes|ing)\W", 0),
    (r"x{2,}?1", 0),
    (r"\d+\.(?=\d)", 0),
    (r"(?x) \w+ \s+ Holmes", 0),
    (r"agggtaaa|tttaccct", 0),
    (r"[cgt]gggtaaa|tttaccc[acg]", 0),
    (r".{0,2}(Tom|Sawyer|Huckleberry|Finn)", 0),
    (r".{2,4}(Tom|Sawyer|Huckleberry|Finn)", 0),
    (r"Tom.{1,25}river|river.{1,25}Tom", 0),
    (r"([A-Za-z]awyer|[A-Za-z]inn)\s", 0),
    (r"([a-zA-Z][a-zA-Z0-9]*)://([^ /]+)(/[^ ]*)?|([^ @]+)@([^ @]+)", 0),
    (r"x?(?:a(?:gg|tt)|Fi)n?", 0),
    (r"(?:\w+@|Saw)\w*", 0),
    (r"(?:ab|ba)+@", 0),
    (r"^.bc(d|e)", 0),
    (r"\A(?:ab|cd)x", 0),
    (r"^Holmes\w*", re.M),
    (r"(?:^a|^b)\w*@", 0),
]
if sys.version_info >= (3, 11):
    PATTERNS += [(r"(?>\w+)@", 0), (r"\w++@\w*+", 0), (r"(?>a|ab)c", 0)]


@pytest.mark.parametrize(("pattern", "flags"), PATTERNS)
@pytest.mark.parametrize("text", TEXTS)
def test_same_results(pattern, flags, text):
    assert_same(pattern, flags, text)


@pytest.mark.parametrize(("pattern", "flags"), PATTERNS)
@pytest.mark.parametrize("text", TEXTS)
def test_same_results_jumping_eagerly(eager, pattern, flags, text):
    assert_same(pattern, flags, text)


@pytest.mark.parametrize(("pattern", "flags"), PATTERNS)
def test_same_results_in_long_text(pattern, flags):
    text = "\n".join(TEXTS) * 40  # long enough that searching jumps
    assert_same(pattern, flags, text)


def test_long_text_goes_straight_to_re_when_nothing_is_skipped():
    # re scans for the prefix "A" faster than a separate check for the text would
    plan = _scan.Plan(re.compile("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
    assert plan.needle is not None and plan.jump is not None  # short text is still checked
    assert plan.search_long == plan.pattern.search
    assert plan.iter_long == plan.pattern.finditer
    jumping = _scan.Plan(re.compile(r"\w+@\w+"))
    assert jumping.search_long != jumping.pattern.search


def test_dense_candidates_switch_back_to_re():
    text = "x" * 20_000 + "x1" + " x2" * 100
    p = re.compile(r"x\d")
    assert spans(Regex(Raw(r"x\d")).finditer(text)) == spans(p.finditer(text))


def test_match_objects_come_from_re():
    text = "a " * 400 + "Sherlock Holmes"
    m = Regex(Raw(r"\w+\s+Holmes")).search(text)
    assert m is not None and m.group(0) == "Sherlock Holmes" and m.string is text
    assert m.re is Regex(Raw(r"\w+\s+Holmes")).compile()


def test_non_str_input_is_left_to_re():
    rx = Regex(Raw(r"\w+@"))
    with pytest.raises(TypeError):
        rx.search(b"a@b")

    class Text(str):
        pass

    assert rx.search(Text("x a@b")).group(0) == "a@"


# ---- same results as re: random patterns ------------------------------------------------

ATOMS = [
    "a",
    "b",
    "x",
    "@",
    "ab",
    "ba",
    "aba",
    r"\.",
    ".",
    "[ab]",
    "[^a]",
    r"\w",
    r"\W",
    r"\d",
    r"\s",
    "[a-c@]",
    " ",
    r"\n",
    "é",
    "1",
]
FIXED = ["a", "b", "@", "ab", r"\w", "[ab]", r"\d", " "]
QUANTS = ["?", "*", "+", "{2}", "{1,3}", "{0,2}", "??", "*?", "+?", "{2,}"]
# Possessive quantifiers arrived in 3.11, and 3.11.0 has bugs where re gives wrong answers
# or never returns, so test them only where re gets them right.
if sys.version_info >= (3, 11) and _scan._possessive_ok():
    QUANTS += ["++", "*+", "?+"]


@st.composite
def regexes(draw, depth=0):
    parts = []
    for _ in range(draw(st.integers(1, 4))):
        kind = draw(st.integers(0, 10 if depth < 2 else 5))
        if kind <= 3:
            piece = draw(st.sampled_from(ATOMS))
        elif kind == 4:
            piece = draw(st.sampled_from(["^", "$", r"\b", r"\B", r"\A", r"\Z"]))
        elif kind == 5:
            piece = draw(st.sampled_from(["xy", "@a", "ab@", "aaa", "b.", "Ab"]))
        elif kind == 6:
            piece = "(" + draw(regexes(depth + 1)) + ")"
        elif kind == 7:
            alts = draw(st.lists(regexes(depth + 1), min_size=2, max_size=3))
            piece = "(?:" + "|".join(alts) + ")"
        elif kind == 8:
            look = draw(st.sampled_from(["(?=", "(?!", "(?<=", "(?<!"]))
            body = (
                draw(regexes(depth + 1)) if look in ("(?=", "(?!") else draw(st.sampled_from(FIXED))
            )
            piece = look + body + ")"
        elif kind == 9:
            piece = draw(st.sampled_from(["(?i:", "(?-i:", "(?s:", "(?a:", "(?m:"]))
            piece += draw(regexes(depth + 1)) + ")"
        else:
            piece = draw(st.sampled_from([r"\1", "(?P<n>a)(?P=n)", "(a)?(?(1)b|c)"]))
        if kind not in (4, 8) and draw(st.integers(0, 2)) == 0:
            piece = "(?:" + piece + ")" + draw(st.sampled_from(QUANTS))
        parts.append(piece)
    return "".join(parts)


TEXT = st.text(alphabet="ab@x.1 \néAB", max_size=60)


def valid(pattern, flags):
    try:
        re.compile(pattern, flags)
    except (re.error, OverflowError, RecursionError):
        return False
    return True


@settings(
    max_examples=1500,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
)
@given(pattern=regexes(), flags=st.sampled_from(FLAG_SETS), text=TEXT)
def test_random_patterns(pattern, flags, text):
    assume(valid(pattern, flags))
    assert_same(pattern, flags, text)


@settings(
    max_examples=1500,
    deadline=None,
    suppress_health_check=[
        HealthCheck.too_slow,
        HealthCheck.filter_too_much,
        HealthCheck.function_scoped_fixture,
    ],
)
@given(pattern=regexes(), flags=st.sampled_from(FLAG_SETS), text=TEXT)
def test_random_patterns_jumping_eagerly(eager, pattern, flags, text):
    assume(valid(pattern, flags))
    assert_same(pattern, flags, text)


@settings(
    max_examples=300,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
)
@given(
    pattern=regexes(),
    flags=st.sampled_from(FLAG_SETS),
    chunks=st.lists(TEXT, min_size=1, max_size=4),
)
def test_random_patterns_long_text(pattern, flags, chunks):
    assume(valid(pattern, flags))
    assert_same(pattern, flags, "".join(chunks) * 30)
