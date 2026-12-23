# regex-recipes

**Tested, readable regular expressions for Python, ready to export to any language.**

[![PyPI](https://img.shields.io/pypi/v/regex-recipes)](https://pypi.org/project/regex-recipes/)
[![Python](https://img.shields.io/pypi/pyversions/regex-recipes)](https://pypi.org/project/regex-recipes/)
[![CI](https://github.com/adityavkulkarni/regex-recipes/actions/workflows/ci.yml/badge.svg)](https://github.com/adityavkulkarni/regex-recipes/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://github.com/adityavkulkarni/regex-recipes/blob/main/LICENSE)

Regular expressions are easy to get almost right. regex-recipes gives you patterns that are correct, readable and fast:

- **52 ready-made recipes** for email addresses, URLs, IP addresses, UUIDs, version numbers, dates, phone numbers, card numbers and more.
  - Every recipe has examples and counterexamples.
  - Many are also checked against Python's own parsers, or the official specification, on thousands of generated inputs.
- **A builder** that composes patterns from named parts, and **plain-English explanations** of any pattern.
- **Export to 7 regex flavors:** JavaScript/TypeScript, Go, Java/Kotlin, C#/.NET, PHP/PCRE, Rust and Python. If a flavor can't express a pattern, you get an error, not a pattern that quietly means something else.
- **Searching that handles real text.** It skips matches glued to a longer word or number, and it is often faster than the same pattern through `re`.

It has no dependencies, ships full type hints, and runs on Python 3.9 and newer.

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

Not writing Python? The command-line tool gives you the same tested patterns for your language:

```console
$ regex-recipes show hex_color --flavor go
#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})
$ regex-recipes range 0 255 --flavor js
/(?:1[0-9]{2}|2[0-4][0-9]|25[0-5]|[1-9][0-9]|[0-9])/
$ regex-recipes test ipv4 192.168.0.1 300.1.1.1
match     192.168.0.1
no match  300.1.1.1
```

## Install

```console
pip install regex-recipes     # the library and the command-line tool
pipx install regex-recipes    # just the command-line tool, in its own environment
uv add regex-recipes          # in a uv project
```

## Quick start

### Validate input

`is_valid()` checks that a whole string matches:

```pycon
>>> recipes.iso_date.is_valid("2024-02-29")
True
>>> recipes.credit_card.fullmatch("378282246310005").lastgroup  # which card brand?
'amex'
>>> strong = recipes.password(min_length=12, symbol=True)  # some recipes take options
>>> strong.is_valid("Correct-Horse-9"), strong.is_valid("password123")
(True, False)

```

### Find things in text

`search()`, `findall()`, `finditer()`, `sub()` and `split()` work like their `re` counterparts. `extract()` returns every match as a string:

```pycon
>>> recipes.email.sub("[email]", "Contact ada@example.com or bob@example.org.")
'Contact [email] or [email].'
>>> [m["year"] for m in recipes.iso_date.finditer("Due 2024-03-01, paid 2025-01-15.")]
['2024', '2025']

```

Recipes skip matches that are glued to a longer word or number:

- `ipv4` finds nothing inside `300.1.1.1`, where a plain regex reports `0.1.1.1`.
- `url` leaves out a sentence's closing `.` or `)`, but keeps balanced parentheses.
- `semver` still finds `1.9.0` inside `v1.9.0`.

```pycon
>>> recipes.url.extract("Docs: https://example.com/guide. (Or https://en.wikipedia.org/wiki/Regex_(disambiguation))")
['https://example.com/guide', 'https://en.wikipedia.org/wiki/Regex_(disambiguation)']
>>> recipes.semver.extract("upgrade from v1.9.0 to v2.0.0-rc.1")
['1.9.0', '2.0.0-rc.1']

```

### Speed up patterns you already have

Wrap any regular expression in `Raw` to search it with the same shortcuts the recipes use. The matches are exactly the ones `re` finds:

```pycon
>>> from regex_recipes import Raw, Regex
>>> holmes = Regex(Raw(r"\w+\s+Holmes"))
>>> holmes.findall("Sherlock Holmes and Mycroft Holmes")
['Sherlock Holmes', 'Mycroft Holmes']

```

regex-recipes reads the pattern the way `re` compiles it and finds text that every match needs, here `Holmes`. A string without that text is rejected at once. In long text, the search jumps from one occurrence to the next instead of trying every position. The Performance section below shows when this pays off.

### Find the recipe you need

```pycon
>>> [r.name for r in recipes.search("ip")][:4]
['ipv4', 'ipv4_cidr', 'ipv6', 'ipv6_cidr']
>>> recipes.get("IPv4").title
'IPv4 address'

```

The full list is below. [RECIPES.md](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md) has every recipe's pattern, examples and references. You can also run `regex-recipes list`.

### Build your own pattern

Plain strings are matched literally. Components describe everything else:

```pycon
>>> from regex_recipes import Regex, Digit, NamedGroup, Optional
>>> price = Regex(
...     "$",
...     NamedGroup("dollars", Digit().one_or_more()),
...     Optional(".", NamedGroup("cents", Digit().times(2))),
... )
>>> print(price.pattern)
\$(?P<dollars>\d+)(?:\.(?P<cents>\d{2}))?
>>> price.search("Total: $42.50 due").groupdict()
{'dollars': '42', 'cents': '50'}

```

Recipes are building blocks too. `prefix_names()` renames a recipe's groups, so the same recipe can appear twice:

```pycon
>>> endpoint = Regex(recipes.ipv4, ":", recipes.port.capture("port"))
>>> endpoint.search("connect to 10.0.0.1:8080 now").group("port")
'8080'
>>> period = Regex(recipes.iso_date.prefix_names("start_"), "/", recipes.iso_date.prefix_names("end_"))
>>> m = period.fullmatch("2024-01-01/2024-12-31")
>>> m.group("start_year"), m.group("end_month")
('2024', '12')

```

### Explain it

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

### Use it in another language

```pycon
>>> print(price.to("javascript"))
/\$(?<dollars>\d+)(?:\.(?<cents>\d{2}))?/
>>> print(price.to("go"))
\$(?P<dollars>\d+)(?:\.(?P<cents>\d{2}))?
>>> print(price.to_code("csharp"))
using System.Text.RegularExpressions;
var pattern = new Regex(@"\$(?<dollars>\d+)(?:\.(?<cents>\d{2}))?");

```

`to()` translates named groups, anchors and flags for each language. `to_code()` produces a ready-to-paste snippet for Python, JavaScript, PHP, Java, C#, Go and Rust.

Recipes export the same way, for example `recipes.uuid.to("go")`. To search text in another language with the same standalone behavior, export `recipe.standalone()` instead. It relies on lookbehind, so it works in every flavor except Go and Rust.

## Recipes

<!-- recipes:start (generated by scripts/gen_recipes_md.py; do not edit) -->

| Category | Recipes |
|---|---|
| Internet | [`domain`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#domain), [`email`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#email), [`ipv4`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#ipv4), [`ipv4_cidr`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#ipv4_cidr), [`ipv6`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#ipv6), [`ipv6_cidr`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#ipv6_cidr), [`mac_address`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#mac_address), [`port`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#port), [`slug`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#slug), [`url`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#url) |
| Developer | [`base64`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#base64), [`git_sha`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#git_sha), [`hex_color`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#hex_color), [`identifier`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#identifier), [`jwt`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#jwt), [`md5`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#md5), [`semver`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#semver), [`sha1`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#sha1), [`sha256`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#sha256), [`sha512`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#sha512), [`uuid`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#uuid) |
| Date & Time | [`iso_date`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#iso_date), [`iso_datetime`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#iso_datetime), [`rfc3339`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#rfc3339), [`time_12h`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#time_12h), [`time_24h`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#time_24h), [`us_date`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#us_date) |
| Numbers | [`binary_number`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#binary_number), [`decimal_number`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#decimal_number), [`float_number`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#float_number), [`hex_number`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#hex_number), [`integer`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#integer), [`json_number`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#json_number), [`number_with_commas`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#number_with_commas), [`percentage`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#percentage), [`usd_amount`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#usd_amount) |
| Personal & Finance | [`ca_postal_code`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#ca_postal_code), [`credit_card`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#credit_card), [`iban`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#iban), [`india_pin_code`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#india_pin_code), [`phone_e164`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#phone_e164), [`uk_postcode`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#uk_postcode), [`us_phone`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#us_phone), [`us_ssn`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#us_ssn), [`us_zip`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#us_zip) |
| Text | [`double_quoted_string`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#double_quoted_string), [`hashtag`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#hashtag), [`single_quoted_string`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#single_quoted_string) |
| Geo | [`lat_long`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#lat_long), [`latitude`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#latitude), [`longitude`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#longitude) |
| Security | [`password`](https://github.com/adityavkulkarni/regex-recipes/blob/main/RECIPES.md#password) |

<!-- recipes:end -->

Click a name for its pattern, examples, counterexamples and references.

Missing a format? [Ask for a recipe](https://github.com/adityavkulkarni/regex-recipes/issues/new?template=recipe_request.yml). Good examples are all it takes.

## Building blocks

| You want | Write | Becomes |
|---|---|---|
| literal text | `"a.b"` or `Str("a.b")` | `a\.b` |
| a digit, word character or space | `Digit()`, `WordChar()`, `Whitespace()` | `\d`, `\w`, `\s` |
| ASCII letters, `[0-9]`, hex digits | `Letter()`, `AsciiDigit()`, `HexDigit()` | `[a-zA-Z]`, `[0-9]`, `[0-9a-fA-F]` |
| any of some characters | `CharSet("aeiou")`, `Range("a", "f")` | `[aeiou]`, `[a-f]` |
| combined or negated classes | `Letter() \| Digit() \| "_"`, `~CharSet("aeiou")` | `[a-zA-Z\d_]`, `[^aeiou]` |
| any character | `AnyChar()` | `.` |
| repetition | `.one_or_more()`, `.zero_or_more()`, `.optional()` | `+`, `*`, `?` |
| counts | `.times(3)`, `.between(2, 5)`, `.at_least(2)`, `.at_most(4)` | `{3}`, `{2,5}`, `{2,}`, `{0,4}` |
| as few as possible | `.one_or_more(lazy=True)` | `+?` |
| alternatives | `a \| b`, `Either(a, b)`, `OneOf("cat", "dog", ...)` | `(?:a\|b)` |
| a number range | `NumberRange(0, 255)`, `NumberRange(1, 12, width=2)` | `(?:1[0-9]{2}\|...)` |
| groups | `Group(...)`, `NamedGroup("year", ...)`, `.capture("year")` | `(...)`, `(?P<year>...)` |
| the same text again | `BackRef(1)`, `BackRef("quote")` | `\1`, `(?P=quote)` |
| anchors | `StartOfString()`, `EndOfString()`, `WordBoundary()` | `\A`, `\Z`, `\b` |
| lookarounds | `.followed_by(x)`, `.not_preceded_by(x)`, `Lookahead(x)` | `(?=x)`, `(?<!x)` |
| no fragments of longer words | `x.standalone()` (works even when `x` starts with punctuation, unlike `\b`) | `(?:(?<!\w)\|(?!\w))x...` |
| hand-written regex | `Raw(r"\d+(?:\.\d+)?")` | as written |
| flags | `.ignore_case()`, `.multiline()`, `.dotall()` | `re.I`, `re.M`, `re.S` |

Every component works on its own:
- **Matching:** it has the same matching methods as a recipe: `search()`, `fullmatch()`, `findall()`, `finditer()`, `extract()`, `sub()`, `split()` and `test()`.
- **Combining:** `+` puts components in sequence and `|` makes alternatives.
- **Explaining and exporting:** `.explain()`, `.to()` and `.to_code()` work on any component.

If you prefer method chains, `R().literal("v").digits().then(".").digits().build()` builds the same kind of pattern.

`OneOf` with 8 or more words compiles to a prefix tree. It matches the same strings, longest first, much faster:

```pycon
>>> from regex_recipes import OneOf
>>> print(Regex(OneOf("cat", "car", "category", "dog", "do", "cow", "cap", "cab")).pattern)
(?:c(?:a(?:t(?:egory)?|[bpr])|ow)|dog?)

```

## Command line

```console
$ regex-recipes test email ada@example.com not-an-email
match     ada@example.com
no match  not-an-email
$ regex-recipes words alpha beta gamma --whole-words
\b(?:alpha|beta|gamma)\b
$ regex-recipes range 1 12 --width 2 --flavor go
(?:1[0-2]|0[1-9])
```

More commands:

```console
$ regex-recipes list                            # browse recipes by category
$ regex-recipes show email --explain            # pattern, explanation, examples and notes
$ regex-recipes show semver --code --flavor go  # ready-to-paste Go code
$ regex-recipes grep ipv4 access.log -o -n      # every IPv4 address, with its line number
$ cat app.log | regex-recipes grep email -c     # how many lines contain an email address
$ regex-recipes flavors                         # supported flavors and how they differ
```

- `test` exits with status 1 if any string fails, and `grep` exits with status 1 if nothing matched, so both work in scripts.
- `python -m regex_recipes` works too.
- Add `--json` to `list` or `show` for machine-readable output.

## Supported flavors

| Flavor | Use for | Notes |
|---|---|---|
| `python` | Python `re` | `\d` and `\w` are Unicode-aware |
| `javascript` (`js`, `ts`) | browsers, Node.js, Deno, Bun | exported as a `/pattern/flags` literal; `\d` and `\w` are ASCII-only |
| `pcre` (`php`, `perl`) | PHP `preg_*`, `grep -P`, Perl, R | |
| `java` (`kotlin`, `scala`) | `java.util.regex` | group names can't contain `_` |
| `dotnet` (`csharp`, `c#`, `powershell`) | `System.Text.RegularExpressions` | `\d` and `\w` are Unicode-aware |
| `go` (`golang`, `re2`) | Go `regexp`, RE2 | no lookarounds or backreferences, in exchange for guaranteed linear-time matching |
| `rust` | the `regex` crate | no lookarounds or backreferences, in exchange for guaranteed linear-time matching |

- **Every recipe except `password` exports to all seven flavors.** `password` uses lookaheads, which Go and Rust don't have.
- **Recipes use ASCII classes** such as `[0-9]` and `[a-zA-Z]`, so they match the same text in every language. The exceptions are `url` and `password`, which use `\s` for whitespace; engines disagree about a few non-ASCII spaces.
- **Scoped flags need ES2025 JavaScript.** Mixing flags in one pattern, as in `Regex("id:", Regex("abc").ignore_case())`, exports to JavaScript as `id:(?i:abc)`. Node.js 23 and newer accept that syntax; older engines reject the pattern with a syntax error rather than misreading it.
- **`Digit()` and `WordChar()` (`\d`, `\w`) depend on the engine.** They match non-ASCII digits and letters in Python and .NET, but not in JavaScript or Java.

## Performance

These measurements come from [`benchmarks/bench.py`](https://github.com/adityavkulkarni/regex-recipes/blob/main/benchmarks/bench.py) on CPython 3.11 under Windows. Timings vary by about ±30% between runs. The script uses only the standard library, so you can run it on your own machine. The [full results](https://github.com/adityavkulkarni/regex-recipes/blob/main/benchmarks/results-py311-windows.md) include every case.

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
- **No catastrophic backtracking.** Recipes avoid the nested quantifiers that make some patterns take exponential time on hostile input, and the tests check that.

It isn't always faster:

- **Matching runs in Python's own `re` engine.** Each call through regex-recipes costs about 40 ns more than calling a compiled pattern directly.
- **Patterns that start with fixed text.** `re` already scans ahead for text like `https?://`, so for these `recipe.search` takes about 0.15 µs per line instead of 0.06 µs.
- **Extracting IPv4 addresses from a 1.8 MB log.** This takes 1.3 times as long as the common `\b(?:\d{1,3}\.){3}\d{1,3}\b`. The extra time buys the standalone checks; that regex also returned 2,000 invalid addresses, such as `330.77.202.24`.

In a tight loop where every nanosecond counts, call `.compile()` once and use the `re.Pattern` it returns.

## How it's tested

- **Every recipe:**
  - its examples must match and its counterexamples must not;
  - each example must be found whole inside a sentence (except for `password`, where any character is allowed);
  - it must export to every flavor or raise a clear error;
  - hostile inputs built to trigger catastrophic backtracking must finish quickly.
- **Against an authority.** Property-based tests ([Hypothesis](https://hypothesis.readthedocs.io/)) compare recipes on thousands of generated inputs with:
  - Python's `ipaddress`, `uuid`, `json.loads`, `float()` and `datetime`;
  - the WHATWG email regex that browsers use;
  - the official semver.org regex.
- **Speedups change nothing.** Property tests generate thousands of random patterns, run each through every search method with the shortcuts on, off and forced, and check that regex-recipes returns exactly what `re` returns.
- **In other engines.** CI runs exported patterns in Node.js, Go, Java, PHP and .NET, and checks that each engine matches exactly what Python matches: 1,487 cases per engine, or 540 for Go, which can't run the standalone search patterns. Rust exports are not run yet.
- **On every platform.** CI runs the tests on Python 3.9 to 3.14 on Linux and Windows, and on Python 3.10 to 3.14 on macOS.
- **This README.** Every example in it runs as a test.

A regex checks format, not meaning. `recipes.iso_date.is_valid("2023-02-31")` is `True`, so use a real parser when you need real dates or reachable addresses.

## Upgrading from 0.1

0.2 fixes several patterns that silently matched the wrong text. Most code keeps working, but check these:

- **`repeat(n)` now means exactly `n` times** (`{n}`), as the 0.1 README documented. In 0.1 it produced `{n,}`. Use `.at_least(n)` or `repeat(n, None)` for "n or more".
- **Quantifiers on multi-character text repeat the whole text.** `Str("ab").one_or_more()` is now `(?:ab)+`. In 0.1 it was `ab+`.
- **Plain strings work anywhere a component does**, as in `Regex(Digit(), "-", Digit())`.
- **`Regex` is a component.** You can nest it, quantify it and combine it with `+` and `|`.
- **Python 3.8 is no longer supported.**

The [changelog](https://github.com/adityavkulkarni/regex-recipes/blob/main/CHANGELOG.md) has the full list.

## Contributing

New recipes are the most useful contribution. A recipe is about 20 lines: a pattern, examples, counterexamples and a reference. [CONTRIBUTING.md](https://github.com/adityavkulkarni/regex-recipes/blob/main/CONTRIBUTING.md) explains how to add one.

You don't need to write code to help:
- [Ask for a recipe](https://github.com/adityavkulkarni/regex-recipes/issues/new?template=recipe_request.yml).
- [Report a bug](https://github.com/adityavkulkarni/regex-recipes/issues/new?template=bug_report.yml), especially a pattern that matches something it shouldn't.

## License

[MIT](https://github.com/adityavkulkarni/regex-recipes/blob/main/LICENSE) © Aditya Kulkarni
