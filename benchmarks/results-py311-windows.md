Python 3.11.0 on Windows AMD64

### Wrapper overhead (search a short string)

| case | time | relative |
|---|---:|---:|
| compiled re.Pattern.search | 70 ns | 1.00x |
| re.search(pattern_str, text) | 178 ns | 2.55x |
| Regex.search(text) | 113 ns | 1.62x |
| Regex.test(text) | 114 ns | 1.64x |

### Validation: recipe vs standard-library parser

| format | stdlib parser | stdlib | recipe.is_valid | compiled fullmatch | faster by |
|---|---|---:|---:|---:|---:|
| IPv4 | ipaddress.IPv4Address | 1.2 us | 206 ns | 157 ns | 5.6x |
| IPv6 | ipaddress.IPv6Address | 1.7 us | 985 ns | 688 ns | 1.7x |
| UUID | uuid.UUID | 654 ns | 228 ns | 181 ns | 2.9x |
| ISO date | datetime.date.fromisoformat | 196 ns | 182 ns | 134 ns | 1.1x |
| JSON number | json.loads | 1.2 us | 212 ns | 240 ns | 5.9x |

### Find 5,000 keywords in 141,000 characters (1016 hits)

| case | time | relative |
|---|---:|---:|
| naive '|'.join(words) | 764.2 ms | 1.00x |
| OneOf(words, optimize=False) | 437.7 ms | 0.57x |
| OneOf(words)  [prefix trie] | 4.7 ms | 1/164 |

Pattern size: naive 39,726 chars, trie 34,869 chars; compile time: naive 61.1 ms, trie 42.3 ms

### Extract IPv4 addresses from a 1.8 MB log

| case | time | relative |
|---|---:|---:|
| `\b(?:\d{1,3}\.){3}\d{1,3}\b`: 20000 hits | 33.6 ms | 1.00x |
| `recipes.ipv4.extract`: 18000 hits | 44.4 ms | 1.32x |

The hand-written regex also returned 2000 invalid addresses (e.g. '330.77.202.24'); the recipe returned only valid ones, and no fragments of the invalid ones.

### Check each of 50,000 log lines (2% contain an email and a time)

| recipe | `re.compile(recipe.pattern).search` | `recipe.search` | faster by |
|---|---:|---:|---:|
| email | 68.0 ms | 6.0 ms | 11.3x |
| time_24h | 33.2 ms | 5.6 ms | 5.9x |
| uuid | 36.4 ms | 42.6 ms | 0.9x |
| iso_date | 49.6 ms | 33.3 ms | 1.5x |
| ipv4 | 56.6 ms | 65.0 ms | 0.9x |
| url | 3.0 ms | 7.4 ms | 0.4x |

### Catastrophic backtracking: 25-character hostile input

| case | time | relative |
|---|---:|---:|
| recipes.email.is_valid | 240 ns | 1.00x |
| nested-quantifier email regex | 477.9 ms | 1991138.92x |
