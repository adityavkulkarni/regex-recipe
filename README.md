# regex-recipes

**Readable, tested regular expressions for Python, ready to export to any language.**

[![PyPI](https://img.shields.io/pypi/v/regex-recipes)](https://pypi.org/project/regex-recipes/)
[![Python](https://img.shields.io/pypi/pyversions/regex-recipes)](https://pypi.org/project/regex-recipes/)
[![CI](https://github.com/adityavkulkarni/regex-recipes/actions/workflows/ci.yml/badge.svg)](https://github.com/adityavkulkarni/regex-recipes/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

regex-recipes gives you:

- **52 ready-made patterns** for emails, URLs, IP addresses, UUIDs, dates, semver, phone numbers and more, each tested against the official spec or standard-library parser.
- **A builder** that composes patterns from named parts instead of cryptic strings.
- **Plain-English explanations** of any pattern.
- **Export to 7 regex flavors**: JavaScript/TypeScript, Go, Java/Kotlin, C#/.NET, PHP/PCRE, Rust and Python.

It has no dependencies and full type hints, and runs on Python 3.9+.

```pycon
>>> from regex_recipes import recipes
>>> recipes.email.is_valid("ada@example.com")
True
>>> recipes.ipv4.extract("from 10.0.0.1 to 10.0.0.2, not 300.1.1.1")
['10.0.0.1', '10.0.0.2']
>>> recipes.semver.fullmatch("1.4.2-rc.1").group("prerelease")
'rc.1'
>>> print(recipes.uuid.to("javascript"))
/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/

```

You don't need to write Python to use it. The command-line tool works with any language:

```console
$ regex-recipes show hex_color --flavor go
#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})
$ regex-recipes range 0 255 --flavor js
/(?:1[0-9]{2}|2[0-4][0-9]|25[0-5]|[1-9][0-9]|[0-9])/
$ regex-recipes test ipv4 192.168.0.1 300.1.1.1
match     192.168.0.1
no match  300.1.1.1
```

## Why regex-recipes?

- **Correct, and checked against an authority.** Every recipe has examples and counterexamples.
  - **Checked against an authority.** Where an authority exists, property-based tests check the recipe agrees with it on thousands of generated inputs: Python's `ipaddress`, the WHATWG email regex browsers use, the semver.org regex, `json.loads`, `float()`, `uuid` and `datetime`.
  - **Run in real engines.** CI exports every recipe and runs it in the real Node.js, Go, Java, PHP and .NET regex engines to confirm they match exactly what Python matches.
- **Readable.** Build patterns from named parts. `.explain()` turns any pattern into a plain-English outline.
- **Portable.** Write a pattern once, then get the right syntax for each language: named groups, end-of-string anchors and flags differ between engines. If an engine can't express something (Go has no lookbehind), you get a clear error instead of a silently wrong pattern.
- **Fast and safe.**
  - **Keyword lists:** they compile to prefix trees. In our benchmark, finding 5,000 keywords took **4.7 ms instead of 764 ms**.
  - **Searching:** text that lacks a character every match needs is skipped without running the regex. That made checking log lines for email addresses about **10× faster** than the same pattern through `re`.
  - **Validation:** recipes check strings **3–6× faster** than parsing them with `ipaddress`, `uuid` or `json`.
  - **Backtracking:** recipes avoid catastrophic backtracking. A popular email regex takes 478 ms on a 25-character hostile input; `recipes.email` takes 0.24 µs.

## Install

```console
pip install regex-recipes          # library + CLI
pipx install regex-recipes         # just the CLI, isolated
uv add regex-recipes               # in a uv project
```

## Quick start

### 1. Use a recipe

```pycon
>>> from regex_recipes import recipes
>>> recipes.credit_card.fullmatch("378282246310005").lastgroup   # which brand?
'amex'
>>> strong = recipes.password(min_length=12, symbol=True)          # configurable recipes
>>> strong.is_valid("Correct-Horse-9"), strong.is_valid("password123")
(True, False)
>>> [r.name for r in recipes.search("ip")][:4]
['ipv4', 'ipv4_cidr', 'ipv6', 'ipv6_cidr']

```

When you search text, recipes only report standalone matches.
- `ipv4` finds nothing inside `300.1.1.1`, where a plain regex reports `0.1.1.1`.
- `url` leaves out a sentence's closing `.` or `)`.

```pycon
>>> recipes.url.extract("Docs: https://example.com/guide. (Or https://en.wikipedia.org/wiki/Regex_(disambiguation))")
['https://example.com/guide', 'https://en.wikipedia.org/wiki/Regex_(disambiguation)']
>>> recipes.semver.extract("upgrade from v1.9.0 to v2.0.0-rc.1")
['1.9.0', '2.0.0-rc.1']

```

`.pattern`, `.to()` and `.compile()` give the bare pattern, for validating and composing. `.standalone()` gives the search pattern, which you can export too.

Browse all 52 in [RECIPES.md](RECIPES.md), or run `regex-recipes list`.

### 2. Build your own pattern

Plain strings are matched literally; components describe everything else.

```pycon
>>> from regex_recipes import Regex, Digit, NamedGroup, Optional
>>> price = Regex(
...     "$",
...     NamedGroup("dollars", Digit().one_or_more()),
...     Optional(".", NamedGroup("cents", Digit().times(2))),
... )
>>> price.pattern
'\\$(?P<dollars>\\d+)(?:\\.(?P<cents>\\d{2}))?'
>>> price.search("Total: $42.50 due").groupdict()
{'dollars': '42', 'cents': '50'}

```

Recipes are building blocks too. This example uses `iso_date` twice, renaming its groups so the names don't clash:

```pycon
>>> period = Regex(recipes.iso_date.prefix_names("start_"), "/", recipes.iso_date.prefix_names("end_"))
>>> m = period.fullmatch("2024-01-01/2024-12-31")
>>> m.group("start_year"), m.group("end_month")
('2024', '12')

```

### 3. Explain it

```pycon
>>> print(price.explain())
- the character "$"
- captured as "dollars":
  - a digit, one or more times
- optional:
  - the character "."
  - captured as "cents":
    - a digit, exactly 2 times

```

### 4. Export it

```pycon
>>> print(price.to("javascript"))
/\$(?<dollars>\d+)(?:\.(?<cents>\d{2}))?/
>>> print(price.to("go"))
\$(?P<dollars>\d+)(?:\.(?P<cents>\d{2}))?
>>> print(price.to_code("csharp"))
using System.Text.RegularExpressions;
<BLANKLINE>
var pattern = new Regex(@"\$(?<dollars>\d+)(?:\.(?<cents>\d{2}))?");

```

`.to_code()` produces a ready-to-paste snippet for Python, JavaScript, PHP, Java, C#, Go and Rust.

## Building blocks

| You want | Write | Becomes |
|---|---|---|
| literal text | `"a.b"` or `Str("a.b")` | `a\.b` |
| a digit / word char / space | `Digit()`, `WordChar()`, `Whitespace()` | `\d`, `\w`, `\s` |
| ASCII letters, `[0-9]`, hex | `Letter()`, `AsciiDigit()`, `HexDigit()` | `[a-zA-Z]`, `[0-9]`, `[0-9a-fA-F]` |
| any of some characters | `CharSet("aeiou")`, `Range("a", "f")` | `[aeiou]`, `[a-f]` |
| combine or negate classes | `Letter() \| Digit() \| "_"`, `~CharSet("aeiou")` | `[a-zA-Z\d_]`, `[^aeiou]` |
| any character | `AnyChar()` | `.` |
| repetition | `.one_or_more()`, `.zero_or_more()`, `.optional()` | `+`, `*`, `?` |
| counts | `.times(3)`, `.between(2, 5)`, `.at_least(2)`, `.at_most(4)` | `{3}`, `{2,5}`, `{2,}`, `{0,4}` |
| as few as possible | `.one_or_more(lazy=True)` | `+?` |
| alternatives | `a \| b`, `Either(a, b)`, `OneOf("cat", "dog", ...)` | `(?:a\|b)` |
| a number range | `NumberRange(0, 255)`, `NumberRange(1, 12, width=2)` | `(?:25[0-5]\|...)` |
| groups | `Group(...)`, `NamedGroup("year", ...)`, `.capture("year")` | `(...)`, `(?P<year>...)` |
| same text again | `BackRef(1)`, `BackRef("quote")` | `\1`, `(?P=quote)` |
| anchors | `StartOfString()`, `EndOfString()`, `WordBoundary()` | `\A`, `\Z`, `\b` |
| lookarounds | `.followed_by(x)`, `.not_preceded_by(x)`, `Lookahead(x)` | `(?=x)`, `(?<!x)` |
| not part of a longer word | `x.standalone()`, also when `x` starts with punctuation | `(?:(?<!\w)\|(?!\w))x...` |
| hand-written regex | `Raw(r"\d+(?:\.\d+)?")` | as written |
| flags | `.ignore_case()`, `.multiline()`, `.dotall()` | `re.I`, `re.M`, `re.S` |

Every component can match directly (`.search()`, `.fullmatch()`, `.findall()`, `.extract()`, `.sub()`, `.split()`, `.test()`), can be combined with `+` and `|`, and can be explained and exported. Prefer method chains? `R().literal("v").digits().then(".").digits().build()` builds the same patterns.

`OneOf` with many words renders as a prefix tree, which matches the same strings, longest first, much faster:

```pycon
>>> from regex_recipes import OneOf
>>> Regex(OneOf("cat", "car", "category", "dog", "do", "cow", "cap", "cab")).pattern
'(?:c(?:a(?:t(?:egory)?|[bpr])|ow)|dog?)'

```

## Command line

```console
$ regex-recipes list                           # browse recipes by category
$ regex-recipes show email --explain           # pattern, explanation, examples
$ regex-recipes show semver --code --flavor go # copy-paste Go code
$ regex-recipes grep ipv4 access.log -o -n     # find IPs in a file (or stdin)
$ regex-recipes words alpha beta gamma -b      # optimized regex for a word list
$ regex-recipes flavors                        # supported flavors and their gotchas
```

`python -m regex_recipes ...` works too. Add `--json` to `list` or `show` for machine-readable output.

## Supported flavors

| Flavor | Use for | Notes |
|---|---|---|
| `python` | Python `re` | `\d`, `\w` are Unicode-aware by default |
| `javascript` (`js`, `ts`) | browsers, Node.js, Deno, Bun | exported as a `/pattern/flags` literal; `\d`, `\w` are ASCII-only |
| `pcre` (`php`, `perl`) | PHP `preg_*`, `grep -P`, Perl, R | |
| `java` (`kotlin`, `scala`) | `java.util.regex` | group names cannot contain `_` |
| `dotnet` (`csharp`, `c#`, `powershell`) | `System.Text.RegularExpressions` | |
| `go` (`golang`, `re2`) | Go `regexp`, RE2 | no lookarounds or backreferences: linear-time guarantee |
| `rust` | the `regex` crate | no lookarounds or backreferences: linear-time guarantee |

All 51 recipes except `password` export to every flavor. `password` uses lookaheads, which RE2-style engines don't have.

## Performance

These measurements are from `benchmarks/bench.py` on CPython 3.11 under Windows. Timings vary by about ±30% between runs. The script uses only the standard library, so you can run it yourself. Full output is in [benchmarks/results-py311-windows.md](benchmarks/results-py311-windows.md).

| Task | Plain `re` or standard library | regex-recipes |
|---|---|---|
| Find 5,000 keywords in 141 KB of text | `"\|".join(words)`: 764 ms | `OneOf(*words)`: **4.7 ms** |
| Check 50,000 log lines for an email address | same pattern through `re`: 68 ms | `recipes.email.search`: **6.0 ms** |
| Check 50,000 log lines for a time | same pattern through `re`: 33 ms | `recipes.time_24h.search`: **5.6 ms** |
| Validate IPv4 addresses | `ipaddress.IPv4Address`: 1.2 µs | `recipes.ipv4.is_valid`: **0.21 µs** |
| Validate JSON numbers | `json.loads`: 1.2 µs | `recipes.json_number.is_valid`: **0.21 µs** |
| Validate UUIDs | `uuid.UUID`: 0.65 µs | `recipes.uuid.is_valid`: **0.23 µs** |
| A 25-character hostile input | a popular email regex: 478 ms | `recipes.email.is_valid`: **0.24 µs** |

The speed comes from three things:

- **Better patterns.** A keyword list compiles to a prefix tree, so the engine follows one branch instead of trying thousands of alternatives.
- **Skipping text that can't match.**
  - Every email address contains `@`, so a line without one can't match, and Python's `in` checks that at memory speed. grep uses the same trick.
  - regex-recipes works out this required text from the pattern itself, for every pattern you build, not just the recipes.
- **No catastrophic backtracking.** Recipes avoid nested quantifiers that can take exponential time on hostile input.

It isn't always faster:

- **Matching runs in Python's `re` engine.** Each call through regex-recipes costs about 40 ns more than calling a compiled pattern directly.
- **Patterns that start with fixed text.** `re` already scans ahead for text like `https?://`, so for these `recipe.search` takes about 0.15 µs per line instead of 0.06 µs.
- **Pulling IPv4 addresses out of a 1.8 MB log** takes 1.3 times as long as `\b(?:\d{1,3}\.){3}\d{1,3}\b`. The extra time buys the standalone checks; that regex also returned 2,000 invalid addresses such as `330.77.202.24`.

For raw speed in a tight loop, call `.compile()` once and use the `re.Pattern` it returns.

A regex checks format, not meaning: `recipes.iso_date` accepts `2023-02-31`. Use a parser when you need real dates or reachable addresses.

## Upgrading from 0.1

0.2 fixes several patterns that silently matched the wrong text. Most code keeps working; check these:

- **`repeat(n)` now means exactly `n`** (`{n}`), as the 0.1 README documented. In 0.1 it produced `{n,}`. Use `.at_least(n)` or `repeat(n, None)` for "n or more".
- **Quantifiers on multi-character text repeat the whole text.** `Str("ab").one_or_more()` is now `(?:ab)+`; it was `ab+`.
- **Plain strings work everywhere a component does,** as in `Regex(Digit(), "-", Digit())`.
- **`Regex` is a component.** You can nest it, quantify it and combine it with `+` and `|`.

The full list is in [CHANGELOG.md](CHANGELOG.md).

## Contributing

New recipes are the most useful contribution. A recipe is about 20 lines: a pattern, examples, counterexamples and a reference. See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports and ideas are welcome in [issues](https://github.com/adityavkulkarni/regex-recipes/issues).

## License

[MIT](LICENSE) © Aditya Kulkarni
