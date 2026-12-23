Python 3.11.0 on Windows AMD64

### Wrapper overhead (search a short string)

| case | time | relative |
|---|---:|---:|
| compiled re.Pattern.search | 71 ns | 1.00x |
| re.search(pattern_str, text) | 184 ns | 2.61x |
| Regex.search(text) | 108 ns | 1.54x |
| Regex.test(text) | 111 ns | 1.57x |

### Validation: recipe vs standard-library parser

| format | stdlib parser | stdlib | recipe.is_valid | compiled fullmatch | faster by |
|---|---|---:|---:|---:|---:|
| IPv4 | ipaddress.IPv4Address | 1.2 us | 217 ns | 160 ns | 5.3x |
| IPv6 | ipaddress.IPv6Address | 1.6 us | 1.2 us | 1.6 us | 1.3x |
| UUID | uuid.UUID | 700 ns | 244 ns | 151 ns | 2.9x |
| ISO date | datetime.date.fromisoformat | 199 ns | 259 ns | 161 ns | 0.8x |
| JSON number | json.loads | 1.2 us | 192 ns | 182 ns | 6.5x |

### Find 5,000 keywords in 141,000 characters (1016 hits)

| case | time | relative |
|---|---:|---:|
| naive '|'.join(words) | 819.1 ms | 1.00x |
| OneOf(words, optimize=False) | 267.3 ms | 0.33x |
| OneOf(words)  [prefix trie] | 3.6 ms | 1/227 |

Pattern size: naive 39,726 chars, trie 34,869 chars; compile time: naive 72.1 ms, trie 38.4 ms

### Catastrophic backtracking: 25-character hostile input

| case | time | relative |
|---|---:|---:|
| recipes.email.is_valid | 390 ns | 1.00x |
| nested-quantifier email regex | 752.8 ms | 1930311.38x |
