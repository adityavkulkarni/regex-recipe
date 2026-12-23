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
- **Searching that handles real text.** Recipes skip matches glued to a longer word or number.
- **Faster than `re`, for your own patterns too.** Wrap any pattern in `Raw`, and searching skips text that can't match. On rebar, the standard regex benchmark suite, it averages 2.2 times the speed of `re`, with identical matches.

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

regex-recipes searches with Python's own `re`, so it finds exactly the matches `re` finds. It's faster because it starts `re` less often:

- **It skips text that can't match.** It reads the pattern the way `re` compiles it and finds text that every match needs: the `@` in an email pattern, `Holmes` in `\w+\s+Holmes`. A string without that text is rejected at once by Python's `in`, which runs at memory speed. grep uses the same trick.
- **It jumps through long text.** `re` tries a match at every position, unless the pattern starts with literal text. regex-recipes jumps from one occurrence of the required text to the next with `str.find`, and starts `re` only where a match can begin. Where occurrences are close together, `re` takes over again.
- **It builds better patterns.** A keyword list compiles to a prefix tree, so the engine follows one branch instead of trying thousands of alternatives. Recipes avoid the nested quantifiers that make some patterns take exponential time on hostile input.

The first two apply to every pattern, including your own wrapped in `Raw`.

### Measured

The [benchmark suite](https://github.com/adityavkulkarni/regex-recipes/tree/main/benchmarks) checks that both sides return the same results before timing anything, and reports medians with 95% confidence intervals. These figures come from CPython 3.11 on Windows. Absolute times differ between machines, so compare the ratios.

**Hand-written patterns.** [rebar](https://github.com/BurntSushi/rebar) is the standard benchmark suite for comparing regex engines. It defines 145 benchmarks for Python's `re`, from literal search to log parsing, on real text such as subtitles, novels, source code and logs. Each pattern runs as `Regex(Raw(pattern))`:

| Benchmarks | Geometric mean | Faster | Same | Slower |
|---|---:|---:|---:|---:|
| All 145 | **2.22×** | 47 | 67 | 31 |
| The 90 on 100 KB of text or more | **2.37×** | 34 | 52 | 4 |
| The 24 on under 1 KB | 0.88× | 1 | 5 | 18 |

A benchmark counts as faster or slower only when its whole confidence interval is above or below 1. 26 of them are at least 10 times faster. Some examples:

| Pattern | Text | `re` | regex-recipes |
|---|---|---:|---:|
| `\w+\s+Holmes` | The Adventures of Sherlock Holmes, 595 KB | 16.5 ms | **0.59 ms** |
| `[a-q][^u-z]{13}x` | the same | 11.1 ms | **0.24 ms** |
| `.{0,2}(Tom\|Sawyer\|Huckleberry\|Finn)` | Mark Twain's collected works, 16 MB | 326 ms | **28.5 ms** |
| `[\w]+://[^/\s?#]+[^\s?#]+(?:\?[^\s#]*)?(?:#[^\s]*)?` | mariomka's regex benchmark, 6.8 MB | 82.5 ms | **5.1 ms** |
| `([^ @]+)@([^ @]+)`, line by line | Linux HOWTOs, 1.1 million lines | 1.54 s | **0.10 s** |
| `Sherlock Holmes` | English subtitles, 899 KB | 0.23 ms | 0.23 ms |

The [full results](https://github.com/adityavkulkarni/regex-recipes/blob/main/benchmarks/results/rebar-py311-windows.md) list every benchmark.

**Patterns built with regex-recipes.** For 200 random patterns, finding every match in 899 KB of English subtitles is 2.86 times as fast on average (geometric mean), and no pattern is more than 4% slower. See the [results](https://github.com/adityavkulkarni/regex-recipes/blob/main/benchmarks/results/random-py311-windows.md).

**Recipes,** against `re` running a pattern that gives the same results, and against the standard library:

| Task | Baseline | regex-recipes |
|---|---|---|
| Find any of 4,996 keywords in 141,000 characters | `"\|".join(words)`: 651 ms | `OneOf(words)`: **3.6 ms** |
| Check 50,000 log lines for an email address | `re`, same results: 151 ms | `recipes.email.search`: **5.1 ms** |
| Extract URLs from 6.8 MB of text | `re`, same results: 175 ms | `recipes.url.finditer`: **7.9 ms** |
| Validate IPv4 addresses | `ipaddress.IPv4Address`: 1.01 µs | `recipes.ipv4.is_valid`: **0.20 µs** |
| Validate JSON numbers | `json.loads`: 0.84 µs | `recipes.json_number.is_valid`: **0.19 µs** |
| Validate UUIDs | `uuid.UUID`: 0.57 µs | `recipes.uuid.is_valid`: **0.16 µs** |
| A 25-character hostile input | a popular email regex: 337 ms | `recipes.email.is_valid`: **0.17 µs** |

See the [results](https://github.com/adityavkulkarni/regex-recipes/blob/main/benchmarks/results/recipes-py311-windows.md).

### Where it's slower

- **Each call costs about 0.08 µs more** than calling the compiled pattern directly, for the Python method around `re`. On inputs of a few dozen characters this shows: 18 of rebar's 24 benchmarks under 1 KB run at 0.76 to 0.97 times the speed of `re`.
- **Short lines that `re` rejects by itself.** When a pattern starts with literal text, `re` looks for that text in C and rejects a short line in about 0.05 µs, as fast as a Python method call. Searching the 890,000 lines of CPython's source for AWS keys, `(?:ASIA|AKIA|AROA|AIDA)` followed by 16 characters, takes 1.8 times as long. Across 200 random patterns searched line by line, the median is 0.86 times the speed of `re`, while patterns with required text after their start run 3 times as fast on average.
- **Text built to defeat `str.find`.** For 30 `a`s followed by a `b`, searched in 100 KB of `a`s, `str.find` is slower than `re`'s own search: the search takes 1.8 times as long.
- **ISO dates.** `date.fromisoformat` is written in C and checks a date in 83 ns; `recipes.iso_date.is_valid` takes 137 ns.

In a tight loop over short strings, call `.compile()` once and use the `re.Pattern` it returns.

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
