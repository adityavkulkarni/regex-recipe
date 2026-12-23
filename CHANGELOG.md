# Changelog

This project follows [Semantic Versioning](https://semver.org/). Before 1.0, minor versions may change behavior. Each such change is listed under "Changed".

## Unreleased

### Added

- **Faster searching for every pattern, hand-written ones included.** regex-recipes now reads the parse tree that `re` itself compiles, so `Regex(Raw(r"..."))` gets the same shortcuts as a pattern built from components:
  - **Quick rejection.** A string without text that every match needs is rejected before the regex engine starts. 0.2.0 did this only for text the builder could see, never inside `Raw`.
  - **Jumping through long text.** In a long string, searching jumps between occurrences of that text with `str.find`, and starts `re` only where a match can begin. When the branches of an alternation share no text, it jumps to the nearest text of any branch.
  - **Only the end of the text** is searched for a pattern of bounded length that ends with `$` or `\Z`.
  - **Knowing when not to.** A cost model, calibrated against `re`, leaves the search to `re` where its own scan is as fast. That covers patterns that start with literal text, patterns that start with `^` or `\A`, and text where candidates are close together.
- **A benchmark suite** in [`benchmarks/`](benchmarks/README.md). It runs all 145 benchmarks that [rebar](https://github.com/BurntSushi/rebar) defines for Python's `re`, 200 random patterns and the recipes, with interleaved timing and confidence intervals.
  - On rebar's hand-written patterns, regex-recipes averages 2.22 times the speed of `re` (geometric mean). It is faster in 47 benchmarks, the same in 67 and slower in 31, mostly on inputs under 1 KB, where a Python method call costs more than it saves.
  - It replaces `benchmarks/bench.py`.

### Changed

- **A match's `pos` and `endpos` can differ from `re`'s.** Every match still comes from `re`, so the matches are identical, but these two attributes record the stretch of text that was searched.
- **Possessive quantifiers and atomic groups skip the shortcuts** on a Python whose `re` gets them wrong, such as 3.11.0. regex-recipes checks this when it loads.

## 0.2.0 (2026-12-23)

A rewrite. Patterns that 0.1 silently built wrong are now correct, and the library now ships ready-made recipes, export to other languages, explanations and a command-line tool.

### Changed: check these when upgrading

- **`repeat(n)` now matches exactly `n` times** (`{n}`), as documented. 0.1 produced `{n,}`. Use `.at_least(n)` or `repeat(n, None)` for "n or more".
- **A quantifier on multi-character text applies to all of it.** `Str("ab").one_or_more()` is now `(?:ab)+`; 0.1 produced `ab+`. The same fix applies to `Raw("a|b")` and to sequences.
- **`Str("   ")` keeps every space.** 0.1 collapsed runs of spaces to one.
- **`CharSet("[")` and other special characters are escaped correctly** inside classes.
- **Python 3.9 or newer is required.** 0.1 supported 3.8.

### Added

- **52 recipes** for internet, developer, date and time, number, personal and finance, text and geo formats.
  - Each recipe has examples, counterexamples and references.
  - Many are checked against Python's own parsers (`ipaddress`, `uuid`, `json`, `datetime`) or official specs (WHATWG email, semver.org) on thousands of generated inputs.
  - Browse them in [RECIPES.md](RECIPES.md). Find them with `recipes.search()`, `recipes.get()` and `recipes.catalog()`.
- **Standalone search.** A recipe searching text skips matches glued to a longer word or number: `ipv4` finds nothing in `300.1.1.1`, and `url` leaves out trailing punctuation. Use `.standalone()` on any pattern, or the `Standalone` component.
- **Export to 7 flavors** with `.to(flavor)`: Python, JavaScript/TypeScript, PCRE/PHP, Java/Kotlin, .NET/C#, Go/RE2 and Rust.
  - Named groups, anchors and flags are translated for each engine.
  - Scoped flags such as `(?i:...)` export to JavaScript as ES2025 modifiers, which need Node.js 23 or newer.
  - Unsupported features raise `UnsupportedFeatureError` instead of exporting a wrong pattern.
  - `.to_code(flavor)` produces a copy-paste snippet.
- **`.explain()`** describes any pattern in plain English.
- **Command-line tool:** `regex-recipes list | show | test | grep | range | words | flavors`. `python -m regex_recipes` also works.
- **`NumberRange(lo, hi, width=None)`** matches exactly the integers in a range, with optional zero-padding and negative numbers.
- **Character-class algebra:** combine classes with `Letter() | Digit() | "_"` and negate with `~CharSet("aeiou")`.
- **New components:** `Either`, `OneOf`, `Atomic`, `BackRef`, `StartOfString`, `EndOfString`, `NotWordBoundary`, `Labeled` and `Standalone`.
- **New quantifiers and methods:** `at_least`, `at_most`, `between` and `times`, lazy versions of every quantifier, and the `followed_by` / `preceded_by` family.
- **Composable patterns.**
  - Plain strings, `re.Pattern` objects and `Regex` objects all work as components.
  - `prefix_names()` and `without_captures()` let one pattern with named groups be used twice in a regex.
- **Matching methods on every component:** `test`, `extract`, `findall`, `finditer`, `sub`, `subn` and `split`.
- **Full type hints** (`py.typed`). The code passes `mypy --strict`.

### Faster

- **`OneOf` with 8 or more words compiles to a prefix tree.** Finding 5,000 keywords took 4.7 ms instead of 764 ms.
- **Searching skips text that lacks a literal every match needs**, such as the `@` in an email address. Checking 50,000 log lines for email addresses took 6 ms instead of 68 ms with the same pattern through `re`.
- **Compiled patterns are cached**, and matching methods take a fast path.
- **Recipes avoid catastrophic backtracking.**

### Verified

- **Cross-engine checks:** CI runs every exported pattern in Node.js, Go, Java, PHP and .NET and checks that each engine matches exactly what Python matches.
- **Backtracking tests:** every recipe is run on hostile inputs built to trigger catastrophic backtracking.
- **Documentation tests:** README and docstring examples, both Python and command-line, run as tests.

## 0.1.0

First release: `Regex`, `Str`, `Digit`, `WordChar`, `CharSet`, `Range` and other basic components, plus a fluent `Builder`.
