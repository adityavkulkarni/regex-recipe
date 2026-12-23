# Benchmarks

Three suites share one measurement method ([`harness.py`](harness.py)). Each compares
regex-recipes with Python's `re` (and, for validation, with the standard-library parsers),
and checks that both return the same results before timing anything. A fourth script
checks the search engine's cost model on your machine.

| Script | Measures | Data | Run time |
|---|---|---|---|
| [`rebar.py`](rebar.py) | All 145 benchmarks that [rebar](https://github.com/BurntSushi/rebar), the standard cross-engine regex benchmark suite, defines for Python's `re`. Each runs through `re` and through regex-recipes as `Regex(Raw(pattern))`, and both must reproduce rebar's expected count. | rebar's corpora: English, Russian and Chinese subtitles, Sherlock Holmes, Mark Twain, the Linux HOWTOs, CPython and Rust source code, Unicode data, logs, DNA. About 110 MB, downloaded once and checked against rebar's git object IDs. | about an hour |
| [`random_patterns.py`](random_patterns.py) | 200 random patterns built with regex-recipes, each run three ways: `re`, the builder object, and the same pattern string through `Raw`. | rebar's English subtitles sample (899 KB). | about 15 minutes |
| [`recipes.py`](recipes.py) | The recipes against `re` running a pattern with the same results, and against the standard-library parsers. | A synthetic log, the Linux HOWTOs, mariomka's regex-benchmark input. | about 10 minutes |
| [`calibrate.py`](calibrate.py) | What `re` spends per character to find matches by itself, what `str.find` spends, and what the engine spends per candidate, next to the estimates the engine uses to choose between them. | The Sherlock Holmes text from rebar. | under a minute |

```console
pip install -e .
python benchmarks/rebar.py --json rebar.json > rebar.md
python benchmarks/random_patterns.py --json random.json > random.md
python benchmarks/recipes.py > recipes.md
python benchmarks/calibrate.py
```

`--quick` gives rough numbers in a fraction of the time. `rebar.py --filter sherlock` runs a
subset, and `rebar.py --list` lists the benchmarks. The rebar files are cached in
`benchmarks/.cache`.

## Method

- **Correctness first.** Every variant of a case must return the same value before it is
  timed, and rebar cases must also reproduce rebar's expected count. A disagreement is
  reported as a wrong result, never as a time.
- **Calibrated loops.** Each variant runs in a loop long enough to take at least 0.1 s
  (0.05 s in the random suite), so timer resolution and loop overhead don't distort fast
  calls.
- **Interleaved rounds.** Variants alternate within each round, in reversed order on
  alternate rounds, so drift from heat, boost clocks or background work affects all of
  them alike. Full runs use up to 11 rounds per case, and at least 5 (at least 3 when a
  single run takes over 2 seconds).
- **Medians and confidence intervals.** A variant's time is its median over rounds. A
  ratio is the baseline median divided by the regex-recipes median, so above 1 means
  regex-recipes is faster. The 95% confidence interval comes from a paired bootstrap over
  rounds. A case counts as faster or slower only when its whole interval is above or below
  1; otherwise it counts as the same.
- **Summaries use the geometric mean** of the ratios, the right average for ratios.
- **Garbage collection is off while timing**, as in `timeit`.
- **Every report records the machine:** Python version, operating system, CPU and the
  regex-recipes version and commit.

## How rebar.py differs from rebar's own Python runner

- **Text, not bytes.** regex-recipes works on `str`, so both engines run on `str`.
  Benchmarks without Unicode mode decode the haystack as Latin-1 and compile with
  `re.ASCII`, which matches what `re` does on `bytes` character for byte. That's why
  rebar's expected counts still apply. Absolute times are therefore not comparable with
  rebar's published Python numbers; the ratios between the two engines are what this
  suite measures.
- **Lines are split outside the timing.** The grep models split the haystack into lines
  once, so they time matching, not `str.split`.

## Reading the results

- **Ratios travel between machines; absolute times don't.** Expect absolute times to differ
  by tens of percent on other hardware.
- **Confidence intervals show the noise in each run.** On a busy laptop they can be wide
  for microsecond-scale cases.
- **The rebar suite measures hand-written patterns.** Each runs as `Regex(Raw(pattern))`,
  which reads the same parse tree `re` compiles, so the engine's shortcuts apply to them as
  they do to patterns built from components. Where `re` already scans fast by itself, the
  engine leaves the work to it, and what remains is the cost of a Python method call: about
  0.03 to 0.1 µs, which shows on inputs of a few dozen characters.
- **The random suite measures patterns built with regex-recipes**, three ways: through
  `re`, through the builder object and through `Raw`. The last two should take the same
  time.

Results for each run are in [`results/`](results).
