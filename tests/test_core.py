"""Tests for the 0.2 core: precedence, escaping, coercion, classes, flavors, explain."""

from __future__ import annotations

import re

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from regex_recipes import (
    AllChars,
    AnyChar,
    AsciiDigit,
    Atomic,
    BackRef,
    Builder,
    CharClass,
    CharSet,
    Digit,
    Digits,
    Either,
    EndOfString,
    Group,
    HexDigit,
    Letter,
    Lookahead,
    Lookbehind,
    NamedGroup,
    NegativeLookahead,
    NotDigit,
    NumberRange,
    OneOf,
    Optional,
    R,
    Range,
    Raw,
    Regex,
    Repeat,
    Standalone,
    StartOfLine,
    StartOfString,
    Str,
    UnsupportedFeatureError,
    WordBoundary,
    WordChar,
    get_flavor,
)


class TestPrecedence:
    """Quantifiers and concatenation must never change the meaning of a part."""

    @pytest.mark.parametrize(
        ("component", "expected"),
        [
            (Str("ab").one_or_more(), "(?:ab)+"),
            (Str("a").one_or_more(), "a+"),
            (Str("").zero_or_more(), "(?:)*"),
            (Raw("a|b").optional(), "(?:a|b)?"),
            (Raw("ab").zero_or_more(), "(?:ab)*"),
            (Raw(r"\d").one_or_more(), r"\d+"),
            (Raw("[a-z]").one_or_more(), "[a-z]+"),
            (Raw("(ab)").one_or_more(), "(ab)+"),
            (Raw("(a)(b)").one_or_more(), "(?:(a)(b))+"),
            (Raw(r"\x41").one_or_more(), r"\x41+"),
            (Raw("a+").optional(), "(?:a+)?"),
            ((Str("a") | Str("b")).one_or_more(), "(?:a|b)+"),
            (Digit().one_or_more().optional(), r"(?:\d+)?"),
            (Regex("ab").one_or_more(), "(?:ab)+"),
            (WordBoundary().optional(), r"(?:\b)?"),
        ],
    )
    def test_quantifier_wrapping(self, component, expected):
        assert str(component) == expected
        re.compile(str(component))

    def test_alternation_is_grouped_in_sequences(self):
        assert str(Raw("a|b") + "c") == "(?:a|b)c"
        assert str(Regex(Raw("a|b"))) == "a|b"  # alone, no grouping needed

    def test_multi_char_literal_repeats_whole_literal(self):
        rx = Regex(Str("ab").one_or_more())
        assert rx.fullmatch("abab")
        assert not rx.fullmatch("abb")

    def test_backref_followed_by_digit_is_disambiguated(self):
        rx = Regex(Group(Digit()), BackRef(1), "0")
        assert rx.pattern == r"(\d)(?:\1)0"
        assert rx.fullmatch("330")


class TestLiterals:
    @given(st.text(max_size=30))
    def test_any_text_matches_itself(self, text):
        assert Regex(Str(text)).fullmatch(text)

    @given(st.text(max_size=30))
    def test_any_text_matches_itself_in_verbose_mode(self, text):
        assert Regex(Str(text)).verbose().fullmatch(text)

    def test_spaces_are_preserved(self):
        assert str(Str("   ")) == "   "
        assert Regex(Str("a  b")).fullmatch("a  b")

    def test_control_characters_are_readable(self):
        assert str(Str("a\tb\n")) == r"a\tb\n"

    def test_only_metacharacters_are_escaped(self):
        assert str(Str("a-b#c d")) == "a-b#c d"
        assert str(Str("1.5*(x)")) == r"1\.5\*\(x\)"


class TestCoercion:
    def test_plain_strings_everywhere(self):
        assert Regex(Digit(), "-", Digit()).pattern == r"\d-\d"
        assert str(Str("a") + "b") == "ab"
        assert str("b" + Str("a")) == "ba"
        assert str("x" | Digit()) == r"[x\d]"
        assert str(Group("a.b")) == r"(a\.b)"
        assert str(Either("a", "b")) == "(?:a|b)"

    def test_builder_is_a_component(self):
        assert str(Regex(R().literal("ab"), "c")) == "abc"

    def test_compiled_pattern(self):
        assert str(Regex(re.compile(r"\d+"), "x")) == r"\d+x"
        rx = Regex(re.compile("abc", re.IGNORECASE))
        assert rx.fullmatch("ABC")

    def test_rejects_other_types(self):
        with pytest.raises(TypeError):
            Regex(42)  # type: ignore[arg-type]


class TestQuantifiers:
    def test_repeat_method_is_exact_by_default(self):
        assert str(Digit().repeat(3)) == r"\d{3}"
        assert str(Digit().repeat(2, 5)) == r"\d{2,5}"
        assert str(Digit().repeat(2, None)) == r"\d{2,}"

    def test_named_shortcuts(self):
        d = Digit()
        assert str(d.times(4)) == r"\d{4}"
        assert str(d.at_least(2)) == r"\d{2,}"
        assert str(d.at_most(3)) == r"\d{0,3}"
        assert str(d.between(1, 3)) == r"\d{1,3}"

    def test_canonical_forms(self):
        assert str(Repeat(Digit(), 0, None)) == r"\d*"
        assert str(Repeat(Digit(), 1, None)) == r"\d+"
        assert str(Repeat(Digit(), 0, 1)) == r"\d?"

    def test_lazy(self):
        assert str(AllChars().zero_or_more(lazy=True)) == ".*?"
        assert str(Digit().between(1, 3).lazy()) == r"\d{1,3}?"
        assert Regex("<", AllChars().one_or_more(lazy=True), ">").extract("<a><b>") == [
            "<a>",
            "<b>",
        ]

    def test_validation(self):
        with pytest.raises(ValueError):
            Digit().repeat(5, 3)
        with pytest.raises(ValueError):
            Digit().times(-1)
        with pytest.raises(TypeError):
            Digit().times(1.5)  # type: ignore[arg-type]

    def test_digits_legacy(self):
        assert str(Digits()) == r"\d+"
        assert str(Digits().repeat(2)) == r"(?:\d+){2}"


class TestCharClasses:
    def test_union_merges_into_one_class(self):
        assert str(Range("a", "z") | Range("A", "Z") | Digit()) == r"[a-zA-Z\d]"
        assert str(Digit() | ".") == r"[\d.]"

    def test_negation(self):
        assert str(~Digit()) == r"\D"
        assert str(~NotDigit()) == r"\d"
        assert str(~CharSet("aeiou")) == "[^aeiou]"
        assert str(~~CharSet("a")) == "[a]"
        assert str(CharSet("abc", negate=True)) == "[^abc]"
        assert str(~Letter()) == "[^a-zA-Z]"

    def test_negated_union_falls_back_to_alternation(self):
        combined = CharSet("a", negate=True) | Digit()
        assert isinstance(combined, Either)
        assert Regex(combined).fullmatch("5")

    @given(st.text(min_size=1, max_size=10))
    def test_charset_matches_exactly_its_characters(self, chars):
        rx = Regex(CharSet(chars))
        for ch in chars:
            assert rx.fullmatch(ch)
        assert not rx.fullmatch(chars + chars) or len(chars) == 0

    def test_special_characters_are_escaped(self):
        rx = Regex(CharSet("-^]["))
        for ch in "-^][":
            assert rx.fullmatch(ch)
        assert not rx.fullmatch("a")

    def test_range_validation(self):
        with pytest.raises(ValueError):
            Range("z", "a")
        with pytest.raises(ValueError):
            Range("ab", "z")

    def test_named_classes(self):
        assert str(AsciiDigit()) == "[0-9]"
        assert str(HexDigit()) == "[0-9a-fA-F]"
        assert isinstance(Letter() | Digit(), CharClass)


class TestOneOf:
    def test_longest_first(self):
        assert str(OneOf("cat", "category", "dog")) == "(?:category|cat|dog)"
        assert Regex(OneOf("cat", "category")).extract("category") == ["category"]

    def test_accepts_lists_and_dedupes(self):
        assert str(OneOf(["a", "b", "a"])) == "(?:a|b)"

    def test_single_option(self):
        assert Regex(OneOf("x.y")).fullmatch("x.y")


class TestNumberRange:
    @pytest.mark.parametrize("lo", range(0, 40, 3))
    @pytest.mark.parametrize("hi", [0, 1, 9, 10, 11, 19, 20, 99, 100, 101, 255, 999, 1000])
    def test_exhaustive_small(self, lo, hi):
        if lo > hi:
            return
        rx = Regex(NumberRange(lo, hi))
        for n in range(0, hi + 30):
            assert bool(rx.fullmatch(str(n))) == (lo <= n <= hi), (lo, hi, n)
        assert not rx.fullmatch("0" + str(hi)) or hi == 0 and lo == 0

    @given(st.integers(0, 10**6), st.integers(0, 10**6), st.integers(0, 10**6))
    def test_random_large(self, a, b, probe):
        lo, hi = min(a, b), max(a, b)
        rx = Regex(NumberRange(lo, hi))
        for n in (lo, hi, probe, lo - 1, hi + 1):
            if n >= 0:
                assert bool(rx.fullmatch(str(n))) == (lo <= n <= hi)

    def test_zero_padding(self):
        rx = Regex(NumberRange(1, 12, width=2))
        assert rx.fullmatch("01") and rx.fullmatch("12")
        assert not rx.fullmatch("1") and not rx.fullmatch("00") and not rx.fullmatch("13")

    @given(st.integers(-500, 500), st.integers(-500, 500), st.integers(-600, 600))
    def test_negative_ranges(self, a, b, probe):
        lo, hi = min(a, b), max(a, b)
        rx = Regex(NumberRange(lo, hi))
        assert bool(rx.fullmatch(str(probe))) == (lo <= probe <= hi)

    def test_search_prefers_longest(self):
        assert Regex(NumberRange(0, 255)).extract("255") == ["255"]

    def test_validation(self):
        with pytest.raises(ValueError):
            NumberRange(5, 1)
        with pytest.raises(ValueError):
            NumberRange(0, 100, width=2)
        with pytest.raises(TypeError):
            NumberRange(0, 1.5)  # type: ignore[arg-type]


class TestRegex:
    def test_nested_flags_are_scoped(self):
        rx = Regex("id:", Regex("abc").ignore_case())
        assert rx.pattern == "id:(?i:abc)"
        assert rx.fullmatch("id:ABC")
        assert not rx.fullmatch("ID:abc")

    def test_compile_is_cached(self):
        rx = Regex(Digit())
        assert rx.compile() is rx.compile()
        assert rx.ignore_case().compile() is not rx.compile()

    def test_matching_helpers_on_any_component(self):
        assert Digit().one_or_more().test("abc 123")
        assert (Str("cat") | Str("dog")).extract("cat and dog") == ["cat", "dog"]
        assert Regex(Group(Digit())).extract("1 2") == ["1", "2"]
        assert Regex(",").split("a,b") == ["a", "b"]

    def test_validate(self):
        Regex(Digit()).validate()
        with pytest.raises(ValueError):
            Regex(Raw("(")).validate()

    def test_without_captures_and_prefix_names(self):
        date = Regex(NamedGroup("y", Digit().times(4)))
        both = Regex(date.prefix_names("start_"), "/", date.prefix_names("end_"))
        m = both.fullmatch("2024/2025")
        assert m and m.group("start_y") == "2024" and m.group("end_y") == "2025"
        assert date.without_captures().pattern == r"(?:\d{4})"
        with pytest.raises(ValueError):
            Regex(Group(Digit()), BackRef(1)).without_captures()


class TestFlavors:
    def test_named_groups(self):
        g = NamedGroup("year", Digit().times(4))
        assert g.to("python") == r"(?P<year>\d{4})"
        assert g.to("js") == r"/(?<year>\d{4})/"
        assert g.to("java") == r"(?<year>\d{4})"
        assert g.to("go") == r"(?P<year>\d{4})"

    def test_named_backrefs(self):
        rx = Regex(NamedGroup("q", CharSet("'\"")), "x", BackRef("q"))
        assert rx.to("python").endswith("(?P=q)")
        assert rx.to("pcre").endswith(r"\k<q>")
        with pytest.raises(UnsupportedFeatureError):
            rx.to("go")

    def test_java_group_names(self):
        with pytest.raises(UnsupportedFeatureError, match="underscores"):
            NamedGroup("my_year", Digit()).to("java")
        assert NamedGroup("my_year", Digit()).to("pcre") == r"(?<my_year>\d)"

    @pytest.mark.parametrize("flavor", ["go", "rust"])
    def test_re2_family_rejects_lookarounds(self, flavor):
        for comp in (Lookahead("a"), NegativeLookahead("a"), Lookbehind("a"), Atomic("a")):
            with pytest.raises(UnsupportedFeatureError):
                Regex("x", comp).to(flavor)

    def test_string_anchors(self):
        rx = Regex(StartOfString(), "x", EndOfString())
        assert rx.to("python") == r"\Ax\Z"
        assert rx.to("pcre") == r"\Ax\z"
        assert rx.to("js") == r"/(?<![\s\S])x(?![\s\S])/"

    def test_flags(self):
        rx = Regex("a/b").ignore_case().multiline()
        assert rx.to("js") == r"/a\/b/im"
        assert rx.to("java") == "(?im)a/b"
        assert rx.to("python") == "(?im)a/b"

    def test_aliases(self):
        assert get_flavor("C#").key == "dotnet"
        assert get_flavor("TS").key == "javascript"
        with pytest.raises(ValueError, match="Unknown regex flavor"):
            get_flavor("cobol")

    def test_code_snippets(self):
        rx = Regex(NamedGroup("area", Digit().times(3))).ignore_case()
        assert rx.to_code("python") == (
            'import re\n\npattern = re.compile(r"(?P<area>\\d{3})", re.IGNORECASE)'
        )
        assert "const pattern = /(?<area>\\d{3})/i;" in rx.to_code("js")
        assert 'Pattern.compile("(?i)(?<area>\\\\d{3})")' in rx.to_code("java")
        assert '@"(?i)(?<area>\\d{3})"' in rx.to_code("c#")
        assert "regexp.MustCompile(`(?i)(?P<area>\\d{3})`)" in rx.to_code("go")
        assert 'Regex::new(r"(?i)(?P<area>\\d{3})")' in rx.to_code("rust")
        assert "'/(?<area>\\\\d{3})/i'" in rx.to_code("php")

    def test_python_snippet_quotes(self):
        assert "r'say \"hi\"'" in Regex('say "hi"').to_code("python")


class TestExplain:
    def test_explains_structure(self):
        rx = Regex(
            StartOfLine(),
            NamedGroup("user", (Letter() | "_").one_or_more()),
            "@",
            OneOf("gmail.com", "outlook.com"),
            Optional(Digit().between(2, 4)),
        ).ignore_case()
        text = rx.explain()
        assert text.splitlines()[0] == "- (flags: ignore case)"
        assert '- captured as "user":' in text
        assert '- the character "@"' in text
        assert '- one of the texts "outlook.com", "gmail.com"' in text
        assert "  - a digit, between 2 and 4 times" in text

    def test_labels_override(self):
        assert Regex(Digit().times(3).labeled("an area code")).explain() == "- an area code"

    def test_explain_is_ascii(self):
        Regex(WordChar().one_or_more(), NumberRange(1, 9)).explain().encode("ascii")


class TestBuilder:
    def test_new_methods(self):
        rx = (
            Builder()
            .start_of_string()
            .letter()
            .one_or_more()
            .literal("-")
            .number_range(1, 12, width=2)
            .one_of("a", "bc")
            .optional()
            .end_of_string()
            .ignore_case()
            .build()
        )
        assert rx.fullmatch("Abc-07bc")
        assert rx.fullmatch("x-12")
        assert not rx.fullmatch("x-13")

    def test_repeat_semantics_match_components(self):
        assert str(R().digit().repeat(3)) == r"\d{3}"
        assert str(R().digit().repeat(3, None)) == r"\d{3,}"
        assert str(R().digit().times(2).literal("x").at_least(2)) == r"\d{2}x{2,}"

    def test_quantify_empty_builder(self):
        with pytest.raises(ValueError):
            R().one_or_more()


class TestTrieOneOf:
    """The prefix-tree rendering must be indistinguishable from plain alternation."""

    def test_renders_compact_trie(self):
        rx = OneOf("cat", "car", "cab", "category", "dog", "do", "a", "b", optimize=True)
        assert rx.build() == "(?:ca(?:t(?:egory)?|[br])|dog?|[ab])"

    def test_threshold(self):
        assert OneOf(*"abcdefg").build() == "(?:a|b|c|d|e|f|g)"
        assert OneOf(*"abcdefgh").build() == "[abcdefgh]"

    def test_optimize_requires_strings(self):
        with pytest.raises(ValueError):
            OneOf("a", Digit(), optimize=True)

    def test_escaping_and_flavors(self):
        words = ["a.b", "a+b", "a/b", "[x]", "tab\there", "#tag", "a b"]
        rx = Regex(OneOf(words, optimize=True))
        for w in words:
            assert rx.fullmatch(w)
        assert not rx.fullmatch("axb")
        assert Regex(OneOf(words, optimize=True)).verbose().fullmatch("a b")
        assert rx.to("js").startswith("/(?:")

    @given(
        st.lists(st.text(alphabet="abc.", min_size=0, max_size=5), min_size=1, max_size=12),
        st.text(alphabet="abc. ", max_size=40),
    )
    def test_equivalent_to_plain_alternation(self, words, text):
        trie = Regex(OneOf(words, optimize=True))
        plain = Regex(OneOf(words, optimize=False))
        assert trie.findall(text) == plain.findall(text)
        for w in [*words, text]:
            assert bool(trie.fullmatch(w)) == bool(plain.fullmatch(w))
        bounded_trie = Regex(WordBoundary(), OneOf(words, optimize=True), "!")
        bounded_plain = Regex(WordBoundary(), OneOf(words, optimize=False), "!")
        assert bounded_trie.findall(text + "!") == bounded_plain.findall(text + "!")


def test_quantifier_classes_accept_sequences():
    assert str(Optional(".", Digit().times(2))) == r"(?:\.\d{2})?"
    from regex_recipes import OneOrMore, ZeroOrMore

    assert str(OneOrMore("a", Digit())) == r"(?:a\d)+"
    assert str(ZeroOrMore("ab", lazy=True)) == "(?:ab)*?"
    with pytest.raises(ValueError):
        Optional()


class TestStandalone:
    def test_render(self):
        assert str(Regex(Standalone(Digit().one_or_more()))) == (
            r"(?:(?<!\w)|(?!\w))\d+(?:(?!\w)|(?<!\w))"
        )
        assert (
            str(Regex(Standalone(Raw("a|bc")))) == r"(?:(?<!\w)|(?!\w))(?:a|bc)(?:(?!\w)|(?<!\w))"
        )
        assert str(Regex(Digit().standalone(AsciiDigit()))).startswith("(?:(?<![0-9])|(?![0-9]))")

    def test_semantics(self):
        num = Regex(Digit().one_or_more().standalone())
        assert num.findall("a1 22 b33c 44") == ["22", "44"]
        money = Regex(Standalone("$", Digit().one_or_more()))
        assert money.findall("US$5 x$6 $7") == ["$5", "$6", "$7"]
        # \b...\b misses a match that starts with punctuation after a space:
        assert Regex(WordBoundary(), "$", Digit().one_or_more()).findall(" $7") == []
        assert money.findall(" $7") == ["$7"]

    def test_flavors(self):
        rx = Regex(Standalone("ab"))
        for flavor in ("javascript", "java", "dotnet", "pcre"):
            assert "(?<!" in rx.to(flavor)
        for flavor in ("go", "rust"):
            with pytest.raises(UnsupportedFeatureError):
                rx.to(flavor)

    def test_explain(self):
        text = Regex(Standalone("ab")).explain()
        assert "not part of a longer run of a word character" in text


class TestRequiredLiterals:
    """Matching skips text that lacks a literal every match needs; the analysis must
    never claim a literal that some match could lack."""

    @pytest.mark.parametrize(
        ("rx", "needle"),
        [
            (Regex(Digit(), "http", Optional("s"), "://", AnyChar().one_or_more()), "://"),
            (Regex(Digit().one_or_more(), "@", Digit()), "@"),
            (Regex(Digit(), Str("ab").times(2), Digit()), "abab"),
            (Regex(Digit(), CharSet("@"), Digit()), "@"),
            (Regex(Digit(), Group("a", Digit(), "%")), "%"),
            (Regex(Digit(), Str("ab").one_or_more()), "ab"),
            (Regex(Raw("@+")), "@"),  # hand-written syntax is analysed too
            (Regex(Raw(r"\w+\s+Holmes")), "Holmes"),
            (Regex("@", flags=re.IGNORECASE), "@"),  # "@" has no other case
            (Regex(Regex("x@").ignore_case(), Digit()), "@"),
            (Regex("http", Optional("s"), "://"), "://"),  # the rarest literal
        ],
    )
    def test_needles(self, rx, needle):
        assert rx._needle() == needle

    @pytest.mark.parametrize(
        "rx",
        [
            Regex(Optional("@"), Digit()),  # optional
            Regex(Str("@").zero_or_more()),  # may repeat zero times
            Regex("a", Lookahead("@")),  # lookarounds consume nothing... and "a" is not rare
            Regex(Either("@", "#")),  # either one, neither required
            Regex(Raw("@*|#")),
            Regex("x", flags=re.IGNORECASE),  # "x" may be "X"
            Regex(Regex("x").ignore_case(), Digit()),  # scoped case-insensitivity
            Regex(CharSet("@#")),
            Regex(Raw("(?:x@)?[bc]")),  # the literals are optional
            Regex(Raw("(?=@)")),
        ],
    )
    def test_no_false_needles(self, rx):
        needle = rx._needle()
        assert needle is None or needle == "a"

    def test_no_jumping_when_re_scans_for_the_text_itself(self):
        # CPython's re already scans ahead for a literal prefix: the literal only serves
        # to reject text quickly
        assert Regex("Sherlock Holmes")._scan_plan().facts.scan is None
        assert Regex(Group("ab"), Digit(), "@")._scan_plan().facts.scan is None
        assert Regex(Raw(r"\w+\s+Holmes"))._scan_plan().facts.scan is not None

    def test_needle_respects_extra_flags(self):
        rx = Regex(Digit(), "x", Digit())
        assert rx._needle() == "x" and rx._needle(re.IGNORECASE) is None
        assert rx.search("1X1", re.IGNORECASE) is not None

    def test_skipping_gives_same_results(self):
        rx = Regex(NamedGroup("user", WordChar().one_or_more()), "@", WordChar().one_or_more())
        for text in ["no at sign here", "a@b and c@d", ""]:
            compiled = rx.compile()
            assert rx.findall(text) == compiled.findall(text)
            assert rx.extract(text) == [m.group(0) for m in compiled.finditer(text)]
            assert rx.sub("X", text) == compiled.sub("X", text)
            assert rx.subn("X", text) == compiled.subn("X", text)
            assert rx.split(text) == compiled.split(text)
            assert list(rx.finditer(text)) == [] or [m.span() for m in rx.finditer(text)] == [
                m.span() for m in compiled.finditer(text)
            ]
            assert (rx.search(text) is None) == (compiled.search(text) is None)
            assert rx.test(text) == (compiled.search(text) is not None)

    def test_components_use_the_same_fast_path(self):
        part = Str("@") + Digit()
        assert part.search("x@1").group(0) == "@1" and part.search("x1") is None
        assert part.sub("#", "a@1") == "a#" and part.split("a@1b") == ["a", "b"]


@settings(max_examples=300, deadline=None)
@given(
    parts=st.lists(
        st.sampled_from(["@", "ab", ".", "x"]).map(Str)
        | st.sampled_from([Digit(), WordChar(), CharSet("@#")])
        | st.sampled_from(["@", "ab"]).map(lambda t: Optional(t))
        | st.sampled_from(["@", "ab"]).map(lambda t: Str(t).one_or_more()),
        min_size=1,
        max_size=4,
    ),
    text=st.text(alphabet="@ab.x1#_ ", max_size=20),
)
def test_needle_never_changes_results(parts, text):
    rx = Regex(*parts)
    compiled = rx.compile()
    assert rx.findall(text) == compiled.findall(text)
    assert rx.test(text) == (compiled.search(text) is not None)
