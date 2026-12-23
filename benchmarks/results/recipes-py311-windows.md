# Recipes: regex-recipes vs `re` and the standard library

| | |
|---|---|
| date | 2026-12-23 16:29 |
| python | CPython 3.11.0 |
| os | Windows 10 (AMD64) |
| cpu | Intel(R) Core(TM) Ultra 9 285H |
| regex-recipes | 0.2.0 (c54cbde) |

Times are medians of interleaved rounds; ratios are baseline time / regex-recipes time (above 1 means regex-recipes is faster), with 95% bootstrap confidence intervals.

## Validate strings: recipe vs standard-library parser

Inputs: about 200 per format, a mix of valid and invalid, generated with a fixed seed. Only inputs where the parser and the recipe agree are timed; the others are listed below the table. Time per input.

| format | stdlib parser | stdlib | `recipe.is_valid` | compiled `fullmatch` | recipe vs stdlib |
|---|---|---:|---:|---:|---|
| IPv4 | `ipaddress.IPv4Address` | 1.01 µs | 204 ns | 161 ns | 4.96× (4.88×–4.98×) |
| IPv6 | `ipaddress.IPv6Address` | 1.85 µs | 476 ns | 432 ns | 3.90× (3.86×–3.94×) |
| UUID | `uuid.UUID` | 568 ns | 164 ns | 132 ns | 3.46× (3.40×–3.50×) |
| ISO date | `date.fromisoformat` | 83.1 ns | 137 ns | 108 ns | 0.61× (0.60×–0.62×) |
| JSON number | `json.loads` | 841 ns | 187 ns | 154 ns | 4.50× (4.39×–4.52×) |

Left out: 25 UUID inputs such as `43c6ed1e5f18-6904-cc34-2416bce88796`, which `uuid.UUID` accepts and the recipe does not.

## Search each line: `recipe.search` vs `re` with the same results

Baseline: `re.compile(recipe.standalone().pattern).search`, which finds exactly the lines `recipe.search` finds. The last column shows the bare `recipe.pattern` through `re`, which also matches fragments of longer words and numbers.

| corpus | recipe | lines matched | `re`, same results | `recipe.search` | ratio (95% CI) | bare pattern: time, lines |
|---|---|---:|---:|---:|---|---|
| synthetic log, 50k lines | email | 1,000 | 151 ms | 5.05 ms | 30× (29×–31×) | 50.4 ms, 1,000 |
| synthetic log, 50k lines | url | 0 | 119 ms | 4.72 ms | 25× (25×–25×) | 2.82 ms, 0 |
| synthetic log, 50k lines | ipv4 | 39,997 | 87.2 ms | 53.4 ms | 1.63× (1.61×–1.65×) | 43.6 ms, 39,997 |
| synthetic log, 50k lines | uuid | 0 | 91.1 ms | 26.2 ms | 3.48× (3.42×–3.55×) | 23.6 ms, 0 |
| synthetic log, 50k lines | iso_date | 39,964 | 60.9 ms | 25.7 ms | 2.37× (2.33×–2.40×) | 20.4 ms, 39,964 |
| synthetic log, 50k lines | time_24h | 1,000 | 121 ms | 4.55 ms | 27× (26×–27×) | 29 ms, 1,000 |
| synthetic log, 50k lines | semver | 39,997 | 74.5 ms | 41.8 ms | 1.78× (1.75×–1.79×) | 31 ms, 39,997 |
| Linux HOWTOs, 200k lines | email | 2,156 | 175 ms | 15.2 ms | 12× (11×–12×) | 74.4 ms, 2,159 |
| Linux HOWTOs, 200k lines | url | 3,282 | 131 ms | 18.6 ms | 7.08× (6.92×–7.17×) | 12.3 ms, 3,283 |
| Linux HOWTOs, 200k lines | ipv4 | 1,433 | 192 ms | 53.8 ms | 3.56× (3.55×–3.61×) | 71.6 ms, 1,435 |
| Linux HOWTOs, 200k lines | uuid | 0 | 71.7 ms | 20 ms | 3.59× (3.56×–3.63×) | 27.3 ms, 0 |
| Linux HOWTOs, 200k lines | iso_date | 4 | 139 ms | 23.3 ms | 5.95× (5.90×–6.03×) | 44.4 ms, 4 |
| Linux HOWTOs, 200k lines | time_24h | 634 | 144 ms | 20.2 ms | 7.11× (7.03×–7.26×) | 26.5 ms, 659 |
| Linux HOWTOs, 200k lines | semver | 4,637 | 163 ms | 44.6 ms | 3.65× (3.62×–3.68×) | 52.7 ms, 4,644 |

## Extract every match from a 6.8 MB text (mariomka's benchmark input)

Baseline: `re` running the recipe's standalone pattern (same matches). The last column is mariomka's own pattern, which matches different things.

| recipe | matches | `re`, same results | `recipe.finditer` | ratio (95% CI) | mariomka pattern: time, matches |
|---|---:|---:|---:|---|---|
| email | 249 | 202 ms | 8.96 ms | 23× (22×–23×) | 130 ms, 92 |
| url | 5,309 | 175 ms | 7.91 ms | 22× (22×–22×) | 81.9 ms, 5,301 |
| ipv4 | 6 | 224 ms | 71.1 ms | 3.15× (3.11×–3.18×) | 153 ms, 5 |

## Find any of 4,996 keywords in 141,000 characters

| pattern | time | vs `"|".join(words)` |
|---|---:|---|
| `re`: `"|".join(words)` | 651 ms | |
| `OneOf(words, optimize=False)` | 259 ms | 2.51× (2.51×–2.53×) |
| `OneOf(words)`, prefix trie | 3.55 ms | 183× (182×–185×) |

## Cost of one call on a short string

| call | time per call | vs compiled pattern |
|---|---:|---|
| `compiled.search(text)` | 154 ns | 1.00× (1.00×–1.00×) |
| `re.search(pattern, text)` | 287 ns | 0.54× (0.53×–0.54×) |
| `Regex.search(text)` | 230 ns | 0.67× (0.66×–0.68×) |

## Hostile input: 25 characters that almost look like an email

| pattern | time |
|---|---:|
| `recipes.email.is_valid` | 168 ns |
| a popular hand-written email regex with nested quantifiers | 337 ms |
