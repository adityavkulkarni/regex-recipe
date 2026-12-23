"""Cross-engine verification: exported patterns must behave exactly like Python's.

For every flavor whose runtime is installed (node, go, java, php, dotnet), every recipe
and a set of tricky core patterns are exported, run through that language's own regex
engine on the recipe's examples and counterexamples, and compared with Python's
fullmatch() result. Engines that are not installed are skipped, so this runs fully in
CI and partially on a laptop.
"""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pytest

from regex_recipes import (
    AllChars,
    AnyChar,
    BackRef,
    CharSet,
    Digit,
    EndOfString,
    Group,
    Lookahead,
    NamedGroup,
    NegativeLookbehind,
    NotDigit,
    NotWhitespace,
    NumberRange,
    OneOf,
    Regex,
    Standalone,
    StartOfString,
    Str,
    UnsupportedFeatureError,
    Whitespace,
    WordChar,
    recipes,
)

ENGINES_DIR = Path(__file__).parent / "engines"


def _which(*names: str) -> Optional[str]:
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def _dotnet_fsi_available() -> bool:
    exe = _which("dotnet")
    if not exe:
        return False
    try:
        probe = subprocess.run([exe, "fsi", "--help"], capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return probe.returncode == 0


Runner = Callable[[Path], List[str]]


def _runner(*command: str) -> Runner:
    def run(cases: Path) -> List[str]:
        proc = subprocess.run(
            [*command, str(cases)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=600,
            cwd=ENGINES_DIR,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"{command[0]} failed:\n{proc.stderr[-2000:]}")
        return proc.stdout.splitlines()

    return run


def _engines() -> Dict[str, Optional[Runner]]:
    node = _which("node")
    go = _which("go")
    java = _which("java")
    php = _which("php")
    return {
        "javascript": _runner(node, "check.js") if node else None,
        "go": _runner(go, "run", "check.go") if go else None,
        "java": _runner(java, "Check.java") if java else None,
        "pcre": _runner(php, "check.php") if php else None,
        "dotnet": _runner(_which("dotnet") or "dotnet", "fsi", "check.fsx")
        if _dotnet_fsi_available()
        else None,
    }


ENGINES = _engines()

# Tricky core patterns: escaping, classes, flags, groups, anchors, lookarounds, tries.
CORE_CASES: List[Tuple[str, Regex, List[str]]] = [
    (
        "metacharacters",
        Regex(Str(".^$*+?()[]{}|\\/-#&~ ")),
        [".^$*+?()[]{}|\\/-#&~ ", "x^$*+?()[]{}|\\/-#&~ "],
    ),
    ("class escapes", Regex(CharSet("-^]\\[/").one_or_more()), ["-^]\\[/", "a"]),
    ("negated class", Regex(NotDigit().one_or_more()), ["abc", "a1c"]),
    ("ignore case", Regex(Str("Hello")).ignore_case(), ["hello", "HELLO", "help"]),
    ("scoped flags", Regex("id:", Regex("abc").ignore_case()), ["id:ABC", "ID:abc"]),
    (
        "named backref",
        Regex(NamedGroup("q", CharSet("'\"")), WordChar().one_or_more(), BackRef("q")),
        ["'abc'", '"abc"', "'abc\""],
    ),
    ("numbered backref + digit", Regex(Group(Digit()), BackRef(1), "0"), ["110", "120", "11"]),
    ("lookahead", Regex(Digit().one_or_more(), Lookahead("px"), "px"), ["10px", "10em"]),
    ("lookbehind", Regex(NegativeLookbehind("$"), Digit().one_or_more()), ["12", "a"]),
    ("string anchors", Regex(StartOfString(), "ab", EndOfString()), ["ab", "abc"]),
    ("lazy", Regex(Str("<"), AllChars().one_or_more(lazy=True), Str(">")), ["<a>", "<>"]),
    ("number range", Regex(NumberRange(-300, 7000)), ["-300", "6999", "7001", "-301", "007"]),
    (
        "standalone",
        Regex(AnyChar(), Standalone(Digit().one_or_more()), AnyChar()),
        [" 12 ", "a12 ", " 12a", "$12%", "_1_"],
    ),
    (
        "standalone, punctuation edge",
        Regex(AnyChar(), Standalone("$", Digit().one_or_more()), AnyChar()),
        ["S$5 ", " $5x", " $5 "],
    ),
    (
        "trie",
        Regex(OneOf(["alpha", "alphabet", "beta", "be", "gamma", "g", "a.b", "a+b"])),
        ["alphabet", "be", "a+b", "a.b", "axb", "alph"],
    ),
]


_ANYTHING = Whitespace() | NotWhitespace()  # [\s\S]: any character, newlines included


def _cases(flavor: str) -> List[Tuple[str, str, str, bool]]:
    """(label, exported pattern, input, python_result) for every exportable case."""
    rows: List[Tuple[str, str, str, bool]] = []
    for recipe in recipes.catalog():
        try:
            exported = recipe.to(flavor)
        except UnsupportedFeatureError:
            continue
        for text in (*recipe.examples, *recipe.counterexamples):
            rows.append((recipe.name, exported, text, recipe.is_valid(text)))
        # Searching text: "is there a standalone match anywhere?" as a full match of
        # [\s\S]*?(?:standalone)[\s\S]*, compared with Python's recipe.test().
        try:
            anywhere = Regex(
                _ANYTHING.zero_or_more(lazy=True), recipe.standalone(), _ANYTHING.zero_or_more()
            ).to(flavor)
        except UnsupportedFeatureError:
            continue
        for ex in (*recipe.examples[:3], *recipe.counterexamples[:3]):
            for text in (f"see {ex}.", f"x{ex}", f"{ex}0"):
                rows.append((f"{recipe.name} (search)", anywhere, text, recipe.test(text)))
    for label, rx, inputs in CORE_CASES:
        try:
            exported = rx.to(flavor)
        except UnsupportedFeatureError:
            continue
        for text in inputs:
            rows.append((label, exported, text, rx.fullmatch(text) is not None))
    return rows


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


@pytest.mark.parametrize("flavor", sorted(ENGINES))
def test_exported_patterns_match_like_python(flavor: str, tmp_path: Path) -> None:
    run = ENGINES[flavor]
    if run is None:
        if os.environ.get("REGEX_RECIPES_REQUIRE_ENGINES"):
            pytest.fail(f"no {flavor} runtime found, and REGEX_RECIPES_REQUIRE_ENGINES is set")
        pytest.skip(f"no {flavor} runtime installed")
    rows = _cases(flavor)
    cases = tmp_path / "cases.txt"
    cases.write_text(
        "".join(f"{_b64(pattern)}\t{_b64(text)}\n" for _, pattern, text, _ in rows),
        encoding="utf-8",
    )
    results = run(cases)
    assert len(results) == len(rows), results[-5:]
    problems = [
        f"{label}: {text!r} -> {flavor} says {got}, Python says {int(expected)}  [{pattern}]"
        for (label, pattern, text, expected), got in zip(rows, results)
        if got != str(int(expected))
    ]
    assert not problems, "\n".join(problems[:40])
