# Random patterns: `re` vs regex-recipes

| | |
|---|---|
| date | 2026-12-23 16:07 |
| python | CPython 3.11.0 |
| os | Windows 10 (AMD64) |
| cpu | Intel(R) Core(TM) Ultra 9 285H |
| regex-recipes | 0.2.0 (be4b8d7) |

Corpus: rebar `haystacks/opensubtitles/en-sampled.txt` (898,664 characters, 30,000 lines). 200 patterns, seed 1. Ratio = `re` time / variant time (above 1 means faster than `re`).

<!-- 20 patterns measured -->
<!-- 40 patterns measured -->
<!-- 60 patterns measured -->
<!-- 80 patterns measured -->
<!-- 100 patterns measured -->
<!-- 120 patterns measured -->
<!-- 140 patterns measured -->
<!-- 160 patterns measured -->
<!-- 180 patterns measured -->
<!-- 200 patterns measured -->

## grep: lines with a match

| variant | geometric mean | median | p10 | p90 | best | worst | faster | same | slower |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| regex-recipes | 1.33× | 0.86× | 0.65× | 5.20× | 18× | 0.47× | 40% | 1% | 58% |
| regex-recipes (raw) | 1.33× | 0.86× | 0.64× | 5.38× | 19× | 0.46× | 40% | 2% | 58% |

By kind of pattern (regex-recipes vs `re`):

| kind | patterns | geometric mean | worst |
|---|---:|---:|---:|
| ignore case | 19 | 0.85× | 0.47× |
| no required literal | 55 | 0.90× | 0.61× |
| required literal inside | 66 | 3.07× | 0.91× |
| starts with literal text | 60 | 0.87× | 0.47× |

Biggest wins:

- 18× `.?(?:(?:Frankie|similar|Think|just|is|ll)aboutass|\w{0,4})You`, 1,900 matches
- 15× `(?:\w{0,7}[A-Z]|(?:Bridge|How|Otto|Wisconsin|going|snapped|taken|wo...`, 0 matches
- 10× `\w*\s*(?:You[a-z]{5}flight|amonhave[^ .,!?]?)(heavy[gfhrzt]?judge)`, 0 matches
- 9.32× `[^ .,!?]?(?:However|Irene|Perseus|STOPS|announcer|b(?:ar|ugger)|g(?...`, 0 matches
- 8.36× `(?:(?<!\w)|(?!\w))poo(?:(?!\w)|(?<!\w))`, 0 matches

Worst cases:

- 0.47× `('s)[az]{3,11}` (ignore case), 0 matches
- 0.47× `(Ether.)`, 1 matches
- 0.47× `(Put)se.{2}`, 0 matches
- 0.48× `factto[zcfgy]{2}(Edition, )`, 0 matches
- 0.49× `UPGirl(tand[usjoxe]{3,6})[a-zA-Z]{5}`, 0 matches

## count: all matches

| variant | geometric mean | median | p10 | p90 | best | worst | faster | same | slower |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| regex-recipes | 2.86× | 1.01× | 0.98× | 35× | 181× | 0.96× | 44% | 55% | 2% |
| regex-recipes (raw) | 2.86× | 1.01× | 0.99× | 35× | 178× | 0.96× | 42% | 57% | 2% |

By kind of pattern (regex-recipes vs `re`):

| kind | patterns | geometric mean | worst |
|---|---:|---:|---:|
| ignore case | 19 | 1.00× | 0.98× |
| no required literal | 55 | 1.36× | 0.97× |
| required literal inside | 66 | 12× | 0.97× |
| starts with literal text | 60 | 1.58× | 0.96× |

Biggest wins:

- 181× `.?\w{3,}Evil(neFremenGoa)`, 0 matches
- 129× `\w*\s*(?:You[a-z]{5}flight|amonhave[^ .,!?]?)(heavy[gfhrzt]?judge)`, 0 matches
- 108× `[^ .,!?]?(?:However|Irene|Perseus|STOPS|announcer|b(?:ar|ugger)|g(?...`, 0 matches
- 105× `(?:(?<!\w)|(?!\w))[a-m]?becomeances(?:(?!\w)|(?<!\w))`, 0 matches
- 105× `(?:\w{0,7}[A-Z]|(?:Bridge|How|Otto|Wisconsin|going|snapped|taken|wo...`, 0 matches

Worst cases:

- 0.96× `\. anneighboursay`, 0 matches
- 0.97× `[A-Z]{3,8}?`, 3,100 matches
- 0.97× `((?:Has|Ray|W(?:AILING|ant)|burglaresses|can|discuss|guilty|is|smal...`, 151 matches
- 0.97× `llYes[a-zA-Z]`, 0 matches
- 0.97× `factto[zcfgy]{2}(Edition, )`, 0 matches

Patterns generated: 206; measured: 200; rejected: 6 can match the empty string.
