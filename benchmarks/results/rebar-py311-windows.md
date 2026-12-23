# rebar 463d00f31887: `re` vs regex-recipes

| | |
|---|---|
| date | 2026-12-23 15:55 |
| python | CPython 3.11.0 |
| os | Windows 10 (AMD64) |
| cpu | Intel(R) Core(TM) Ultra 9 285H |
| regex-recipes | 0.2.0 (be4b8d7) |

145 benchmarks. Times are the median of interleaved rounds; the ratio is `re` time / regex-recipes time (above 1 means regex-recipes is faster), with a 95% bootstrap confidence interval.

| benchmark | model | haystack | `re` | regex-recipes | ratio (95% CI) |
|---|---|---:|---:|---:|---|
| curated/01-literal/sherlock-en | count | 899,232 | 231 µs | 232 µs | 0.99× (0.98×–1.04×) |
| curated/01-literal/sherlock-casei-en | count | 899,232 | 2.94 ms | 2.99 ms | 0.98× (0.97×–1.02×) |
| curated/01-literal/sherlock-ru | count | 1,570,556 | 183 µs | 183 µs | 1.00× (0.99×–1.01×) |
| curated/01-literal/sherlock-casei-ru | count | 1,570,556 | 3.43 ms | 3.4 ms | 1.01× (1.00×–1.02×) |
| curated/01-literal/sherlock-zh | count | 813,478 | 55.3 µs | 55.5 µs | 1.00× (0.99×–1.01×) |
| curated/02-literal-alternate/sherlock-en | count | 899,232 | 1.61 ms | 1.61 ms | 1.00× (1.00×–1.01×) |
| curated/02-literal-alternate/sherlock-casei-en | count | 899,232 | 23.5 ms | 23.4 ms | 1.00× (0.96×–1.02×) |
| curated/02-literal-alternate/sherlock-ru | count | 1,570,556 | 2.92 ms | 2.93 ms | 1.00× (0.96×–1.01×) |
| curated/02-literal-alternate/sherlock-casei-ru | count | 1,570,556 | 21.4 ms | 21.6 ms | 0.99× (0.97×–1.00×) |
| curated/02-literal-alternate/sherlock-zh | count | 813,478 | 652 µs | 648 µs | 1.01× (0.99×–1.03×) |
| curated/03-date/ascii | count-spans | 268,796 | 232 ms | 235 ms | 0.99× (0.98×–1.00×) |
| curated/03-date/unicode | count-spans | 268,796 | 266 ms | 267 ms | 1.00× (0.98×–1.01×) |
| curated/03-date/compile-ascii | compile | 10 | 4.28 ms | 4.11 ms | 1.04× (0.98×–1.33×) |
| curated/03-date/compile-unicode | compile | 18 | 4.42 ms | 4.45 ms | 0.99× (0.95×–1.04×) |
| curated/04-ruff-noqa/real | grep-captures | 32,514,634 | 930 ms | 320 ms | 2.91× (2.87×–2.99×) |
| curated/04-ruff-noqa/tweaked | grep-captures | 32,514,634 | 230 ms | 229 ms | 1.00× (0.99×–1.02×) |
| curated/04-ruff-noqa/compile-real | compile | 6 | 76.2 µs | 79.1 µs | 0.96× (0.93×–0.97×) |
| curated/05-lexer-veryl/single | count-captures | 150,600 | 97.1 ms | 97 ms | 1.00× (0.98×–1.03×) |
| curated/05-lexer-veryl/compile-single | compile | 14 | 859 µs | 863 µs | 1.00× (0.99×–1.03×) |
| curated/06-cloud-flare-redos/original | count-spans | 107 | 4.16 µs | 4.28 µs | 0.97× (0.96×–0.98×) |
| curated/06-cloud-flare-redos/simplified-short | count-spans | 102 | 4.09 µs | 4.13 µs | 0.99× (0.96×–1.00×) |
| curated/06-cloud-flare-redos/simplified-long | count-spans | 10,001 | 21.8 ms | 21.7 ms | 1.00× (0.99×–1.04×) |
| curated/07-unicode-character-data/parse-line | grep-captures | 1,913,704 | 40.1 ms | 43.7 ms | 0.92× (0.91×–0.93×) |
| curated/07-unicode-character-data/compile | compile | 80 | 119 µs | 125 µs | 0.96× (0.93×–0.99×) |
| curated/08-words/all-english | count-spans | 76,401 | 2.33 ms | 2.35 ms | 0.99× (0.98×–1.02×) |
| curated/08-words/all-russian | count-spans | 123,942 | 2.91 ms | 2.89 ms | 1.01× (0.99×–1.02×) |
| curated/08-words/long-english | count-spans | 76,401 | 591 µs | 580 µs | 1.02× (1.00×–1.03×) |
| curated/08-words/long-russian | count-spans | 123,942 | 1.07 ms | 1.07 ms | 1.00× (0.98×–1.01×) |
| curated/09-aws-keys/full | grep-captures | 32,514,634 | 255 ms | 212 ms | 1.20× (1.17×–1.22×) |
| curated/09-aws-keys/quick | grep | 32,514,634 | 44.2 ms | 80 ms | 0.55× (0.54×–0.56×) |
| curated/09-aws-keys/compile-full | compile | 64 | 191 µs | 193 µs | 0.99× (0.96×–1.00×) |
| curated/09-aws-keys/compile-quick | compile | 20 | 45.3 µs | 48.8 µs | 0.93× (0.92×–0.95×) |
| curated/10-bounded-repeat/letters-en | count | 151,522 | 2.06 ms | 2.06 ms | 1.00× (0.98×–1.02×) |
| curated/10-bounded-repeat/context | count | 7,384,531 | 107 ms | 106 ms | 1.01× (1.00×–1.03×) |
| curated/10-bounded-repeat/capitals | count | 7,384,531 | 109 ms | 109 ms | 1.01× (0.97×–1.04×) |
| curated/10-bounded-repeat/compile-context | compile | 53 | 52.1 µs | 56.3 µs | 0.93× (0.58×–1.11×) |
| curated/10-bounded-repeat/compile-capitals | compile | 67 | 32.6 µs | 35.8 µs | 0.91× (0.89×–0.96×) |
| curated/11-unstructured-to-json/extract | grep-captures | 23,952 | 177 µs | 189 µs | 0.94× (0.92×–0.95×) |
| curated/11-unstructured-to-json/compile | compile | 193 | 84.4 µs | 87.7 µs | 0.96× (0.95×–0.97×) |
| curated/12-dictionary/single | count | 61,436 | 326 ms | 327 ms | 1.00× (0.99×–1.00×) |
| curated/12-dictionary/compile-single | compile | 16 | 23.4 ms | 23.1 ms | 1.01× (0.99×–1.06×) |
| curated/14-quadratic/1x | count | 100 | 29.6 µs | 29.6 µs | 1.00× (0.98×–1.03×) |
| curated/14-quadratic/2x | count | 200 | 100 µs | 100 µs | 1.00× (0.97×–1.14×) |
| curated/14-quadratic/10x | count | 1,000 | 1.97 ms | 2.01 ms | 0.98× (0.97×–1.00×) |
| imported/leipzig/twain | count | 16,013,977 | 3.89 ms | 3.87 ms | 1.01× (0.99×–1.02×) |
| imported/leipzig/twain-insensitive | count | 16,013,977 | 53.9 ms | 54.9 ms | 0.98× (0.97×–1.01×) |
| imported/leipzig/shing | count | 16,013,977 | 102 ms | 7.45 ms | 14× (13×–14×) |
| imported/leipzig/huck-saw | count | 16,013,977 | 30.3 ms | 26.7 ms | 1.14× (1.12×–1.14×) |
| imported/leipzig/word-ending-nn | count | 16,013,977 | 158 ms | 156 ms | 1.01× (0.99×–1.04×) |
| imported/leipzig/certain-long-strings-ending-x | count | 16,013,977 | 301 ms | 7.63 ms | 39× (39×–57×) |
| imported/leipzig/tom-sawyer-huckle-finn | count | 16,013,977 | 25.8 ms | 25.8 ms | 1.00× (0.98×–1.01×) |
| imported/leipzig/tom-sawyer-huckle-fin-insensitive | count | 16,013,977 | 373 ms | 368 ms | 1.01× (0.98×–1.03×) |
| imported/leipzig/tom-sawyer-huckle-fin-prefix-short | count | 16,013,977 | 325 ms | 28.5 ms | 11× (11×–12×) |
| imported/leipzig/tom-sawyer-huckle-fin-prefix-long | count | 16,013,977 | 328 ms | 28.3 ms | 12× (11×–12×) |
| imported/leipzig/tom-river | count | 16,013,977 | 40.5 ms | 7.27 ms | 5.58× (5.09×–7.53×) |
| imported/leipzig/ing | count | 16,013,977 | 214 ms | 51.1 ms | 4.18× (4.05×–4.23×) |
| imported/leipzig/ing-whitespace | count | 16,013,977 | 142 ms | 44 ms | 3.22× (3.19×–3.26×) |
| imported/leipzig/awyer-inn | count | 16,013,977 | 151 ms | 17.1 ms | 8.83× (8.65×–8.96×) |
| imported/leipzig/quotes-bounded | count | 16,013,977 | 43.6 ms | 44 ms | 0.99× (0.98×–1.01×) |
| imported/leipzig/non-ascii-alternate | count | 16,013,977 | 29.2 ms | 29.3 ms | 1.00× (0.98×–1.07×) |
| imported/leipzig/bounded-strings-ending-z | count-spans | 16,013,977 | 4.03 s | 3.99 s | 1.01× (0.99×–1.01×) |
| imported/lh3lh3-reb/uri | grep | 39,887,114 | 802 ms | 102 ms | 7.87× (7.73×–8.10×) |
| imported/lh3lh3-reb/email | grep | 39,887,114 | 1.54 s | 102 ms | 15× (15×–15×) |
| imported/lh3lh3-reb/date | grep | 39,887,114 | 169 ms | 98 ms | 1.72× (1.70×–1.74×) |
| imported/lh3lh3-reb/uri-or-email | grep | 39,887,114 | 2.37 s | 192 ms | 12× (12×–12×) |
| imported/mariomka/email | count | 6,839,410 | 131 ms | 40.5 ms | 3.24× (3.20×–3.27×) |
| imported/mariomka/uri | count | 6,839,410 | 82.5 ms | 5.12 ms | 16× (16×–16×) |
| imported/mariomka/ip | count | 6,839,410 | 156 ms | 28 ms | 5.56× (5.40×–5.64×) |
| imported/regex-redux/regex-redux | regex-redux | 1,016,745 | 121 ms | 71.9 ms | 1.69× (1.63×–1.71×) |
| imported/rsc/no-exponential | count-spans | 25 | 1.3 s | 1.3 s | 1.00× (0.99×–1.01×) |
| imported/rsc/literal | count-spans | 51 | 391 ns | 485 ns | 0.81× (0.78×–0.85×) |
| imported/rsc/not-literal | count-spans | 51 | 590 ns | 685 ns | 0.86× (0.85×–0.90×) |
| imported/rsc/match-class | count-spans | 81 | 579 ns | 642 ns | 0.90× (0.87×–0.93×) |
| imported/rsc/match-class-in-range | count-spans | 81 | 579 ns | 649 ns | 0.89× (0.87×–0.91×) |
| imported/rsc/anchored-literal-short-non-match | count-spans | 26 | 283 ns | 210 ns | 1.35× (1.32×–1.36×) |
| imported/rsc/anchored-literal-long-non-match | count-spans | 390 | 277 ns | 347 ns | 0.80× (0.78×–0.82×) |
| imported/rsc/anchored-literal-short-match | count-spans | 26 | 454 ns | 547 ns | 0.83× (0.82×–0.86×) |
| imported/rsc/anchored-literal-long-match | count-spans | 390 | 451 ns | 525 ns | 0.86× (0.82×–0.87×) |
| imported/rsc/one-pass-short | count-spans | 17 | 633 ns | 728 ns | 0.87× (0.57×–1.05×) |
| imported/rsc/one-pass-short-not | count-spans | 17 | 618 ns | 713 ns | 0.87× (0.85×–0.87×) |
| imported/rsc/one-pass-long-prefix | count-spans | 26 | 436 ns | 550 ns | 0.79× (0.78×–0.81×) |
| imported/rsc/one-pass-long-prefix-not | count-spans | 26 | 437 ns | 545 ns | 0.80× (0.79×–0.81×) |
| imported/rsc/long-needle1 | count-spans | 100,002 | 114 µs | 203 µs | 0.56× (0.56×–0.57×) |
| imported/rsc/long-needle2 | count-spans | 100,002 | 118 µs | 117 µs | 1.00× (0.98×–1.01×) |
| imported/rsc/easy0-32 | count-spans | 58 | 406 ns | 536 ns | 0.76× (0.74×–0.77×) |
| imported/rsc/easy0-1k | count-spans | 1,050 | 609 ns | 674 ns | 0.90× (0.88×–0.91×) |
| imported/rsc/easy0-32k | count-spans | 32,794 | 7.2 µs | 7.52 µs | 0.96× (0.90×–1.04×) |
| imported/rsc/easy0-1mb | count-spans | 1,048,602 | 217 µs | 214 µs | 1.01× (0.86×–1.02×) |
| imported/rsc/easy1-32 | count-spans | 51 | 467 ns | 558 ns | 0.84× (0.70×–0.92×) |
| imported/rsc/easy1-1k | count-spans | 1,043 | 687 ns | 709 ns | 0.97× (0.84×–1.44×) |
| imported/rsc/easy1-32k | count-spans | 32,787 | 7.26 µs | 679 ns | 11× (10×–11×) |
| imported/rsc/easy1-1mb | count-spans | 1,048,595 | 218 µs | 665 ns | 328× (324×–332×) |
| imported/rsc/medium-32 | count-spans | 59 | 499 ns | 634 ns | 0.79× (0.77×–0.81×) |
| imported/rsc/medium-1k | count-spans | 1,051 | 2.46 µs | 988 ns | 2.49× (2.46×–2.52×) |
| imported/rsc/medium-32k | count-spans | 32,795 | 66 µs | 3.37 µs | 20× (19×–20×) |
| imported/rsc/medium-1mb | count-spans | 1,048,603 | 2.1 ms | 83 µs | 25× (25×–26×) |
| imported/rsc/hard-32 | count-spans | 58 | 498 ns | 629 ns | 0.79× (0.77×–0.80×) |
| imported/rsc/hard-1k | count-spans | 1,050 | 32.8 µs | 1.95 µs | 17× (17×–17×) |
| imported/rsc/hard-32k | count-spans | 32,794 | 1.07 ms | 6.92 µs | 154× (152×–159×) |
| imported/rsc/hard-1mb | count-spans | 1,048,602 | 34.5 ms | 165 µs | 209× (204×–212×) |
| imported/rsc/reallyhard0-32 | count-spans | 58 | 493 ns | 625 ns | 0.79× (0.78×–0.80×) |
| imported/rsc/reallyhard0-1k | count-spans | 1,050 | 32.7 µs | 1.95 µs | 17× (17×–17×) |
| imported/rsc/reallyhard0-32k | count-spans | 32,794 | 1.07 ms | 6.88 µs | 155× (153×–158×) |
| imported/rsc/reallyhard0-1mb | count-spans | 1,048,602 | 34.3 ms | 169 µs | 203× (193×–208×) |
| imported/rsc/reallyreallyhard0-32 | count-spans | 47 | 494 ns | 592 ns | 0.83× (0.81×–0.84×) |
| imported/rsc/reallyreallyhard0-1k | count-spans | 1,039 | 143 µs | 1.7 µs | 84× (84×–87×) |
| imported/rsc/reallyreallyhard0-32k | count-spans | 32,783 | 5.01 ms | 26.3 µs | 190× (187×–195×) |
| imported/rsc/reallyreallyhard0-1mb | count-spans | 1,048,591 | 158 ms | 847 µs | 186× (183×–204×) |
| imported/rsc/reallyreallyreallyhard0-32 | count-spans | 51 | 508 ns | 609 ns | 0.84× (0.83×–0.85×) |
| imported/rsc/reallyreallyreallyhard0-1k | count-spans | 1,043 | 152 µs | 1.72 µs | 88× (87×–89×) |
| imported/rsc/reallyreallyreallyhard0-32k | count-spans | 32,787 | 5 ms | 26 µs | 192× (189×–195×) |
| imported/rsc/reallyreallyreallyhard0-1mb | count-spans | 1,048,595 | 154 ms | 849 µs | 182× (178×–187×) |
| imported/sherlock/name-sherlock | count-spans | 594,933 | 139 µs | 139 µs | 1.00× (0.99×–1.01×) |
| imported/sherlock/name-holmes | count-spans | 594,933 | 180 µs | 179 µs | 1.00× (0.99×–1.02×) |
| imported/sherlock/name-sherlock-holmes | count-spans | 594,933 | 138 µs | 138 µs | 1.00× (0.99×–1.01×) |
| imported/sherlock/name-sherlock-casei | count-spans | 594,933 | 2.15 ms | 2.14 ms | 1.00× (0.99×–1.01×) |
| imported/sherlock/name-holmes-casei | count-spans | 594,933 | 2.27 ms | 2.29 ms | 0.99× (0.99×–1.02×) |
| imported/sherlock/name-sherlock-holmes-casei | count-spans | 594,933 | 1.96 ms | 1.98 ms | 0.99× (0.98×–1.01×) |
| imported/sherlock/name-whitespace | count-spans | 594,933 | 142 µs | 144 µs | 0.99× (0.97×–1.01×) |
| imported/sherlock/name-alt1 | count-spans | 594,933 | 156 µs | 157 µs | 1.00× (0.99×–1.01×) |
| imported/sherlock/name-alt2 | count-spans | 594,933 | 1.2 ms | 1.09 ms | 1.10× (1.08×–1.12×) |
| imported/sherlock/name-alt3 | count-spans | 594,933 | 1.13 ms | 1.12 ms | 1.01× (0.99×–1.02×) |
| imported/sherlock/name-alt3-casei | count-spans | 594,933 | 20.3 ms | 20.3 ms | 1.00× (0.98×–1.02×) |
| imported/sherlock/name-alt4 | count-spans | 594,933 | 1.21 ms | 1.26 ms | 0.96× (0.95×–0.97×) |
| imported/sherlock/name-alt4-casei | count-spans | 594,933 | 6.19 ms | 6.08 ms | 1.02× (0.98×–1.04×) |
| imported/sherlock/name-alt5 | count-spans | 594,933 | 1.01 ms | 1.02 ms | 1.00× (0.98×–1.01×) |
| imported/sherlock/name-alt5-casei | count-spans | 594,933 | 8.34 ms | 8.36 ms | 1.00× (0.98×–1.01×) |
| imported/sherlock/no-match-uncommon | count-spans | 594,933 | 122 µs | 122 µs | 1.00× (1.00×–1.01×) |
| imported/sherlock/no-match-common | count-spans | 594,933 | 392 µs | 132 µs | 2.96× (2.94×–3.02×) |
| imported/sherlock/no-match-really-common | count-spans | 594,933 | 391 µs | 390 µs | 1.00× (0.99×–1.01×) |
| imported/sherlock/the-lower | count-spans | 594,933 | 1.19 ms | 1.19 ms | 1.00× (0.99×–1.03×) |
| imported/sherlock/the-upper | count-spans | 594,933 | 204 µs | 203 µs | 1.01× (0.98×–1.01×) |
| imported/sherlock/the-casei | count-spans | 594,933 | 3.11 ms | 3.1 ms | 1.00× (0.99×–1.01×) |
| imported/sherlock/everything-greedy | count-spans | 594,933 | 4.59 ms | 4.59 ms | 1.00× (0.99×–1.02×) |
| imported/sherlock/everything-greedy-nl | count-spans | 594,933 | 300 µs | 301 µs | 1.00× (0.98×–1.01×) |
| imported/sherlock/words | count-spans | 594,933 | 17 ms | 17 ms | 1.00× (0.95×–1.01×) |
| imported/sherlock/before-holmes | count-spans | 594,933 | 16.5 ms | 594 µs | 28× (27×–28×) |
| imported/sherlock/before-after-holmes | count-spans | 594,933 | 16.7 ms | 9.58 ms | 1.74× (1.70×–1.77×) |
| imported/sherlock/holmes-cochar-watson | count-spans | 594,933 | 1.14 ms | 312 µs | 3.67× (3.61×–3.77×) |
| imported/sherlock/quotes | count-spans | 594,933 | 1.99 ms | 1.96 ms | 1.01× (1.00×–1.03×) |
| imported/sherlock/line-boundary-sherlock-holmes | count-spans | 594,933 | 3.84 ms | 161 µs | 24× (23×–24×) |
| imported/sherlock/word-ending-n | count-spans | 594,933 | 6.85 ms | 6.83 ms | 1.00× (0.98×–1.02×) |
| imported/sherlock/repeated-class-negation | count-spans | 594,933 | 11.1 ms | 237 µs | 47× (45×–48×) |
| imported/sherlock/ing-suffix | count-spans | 594,933 | 7.92 ms | 2.05 ms | 3.87× (3.75×–3.97×) |
| imported/sherlock/ing-suffix-limited-space | count-spans | 594,933 | 5.34 ms | 1.7 ms | 3.14× (3.08×–3.20×) |

## Summary (145 benchmarks timed)

| model | benchmarks | geometric mean ratio | faster | same | slower |
|---|---:|---:|---:|---:|---:|
| compile | 11 | 0.97× | 0 | 5 | 6 |
| count | 36 | 1.92× | 12 | 23 | 1 |
| count-captures | 1 | 1.00× | 0 | 1 | 0 |
| count-spans | 86 | 2.64× | 28 | 37 | 21 |
| grep | 5 | 4.25× | 4 | 0 | 1 |
| grep-captures | 5 | 1.25× | 2 | 1 | 2 |
| regex-redux | 1 | 1.69× | 1 | 0 | 0 |
| all | 145 | 2.22× | 47 | 67 | 31 |
