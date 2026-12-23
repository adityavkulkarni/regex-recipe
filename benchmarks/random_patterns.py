"""Randomly generated patterns: regex-recipes vs `re` on real text.

The recipes are hand-tuned, so on their own they are a biased sample. This benchmark draws
random patterns from the builder's vocabulary: words and word fragments taken from the
corpus at three frequency levels, character classes, quantifiers (some lazy), alternations
(short and long), groups, word boundaries, standalone matching, and occasional
case-insensitivity. Each pattern runs three ways on the same text:

* ``re``: ``re.compile(rx.pattern, rx.flags)``, the baseline;
* ``regex-recipes``: the builder object itself;
* ``regex-recipes (raw)``: ``Regex(Raw(rx.pattern))``, the same pattern string with no
  structure for the library to analyse.

Two models, as in rebar: *grep* counts the lines that contain a match, *count* counts the
matches in the whole text. Every variant must return the same count before it is timed,
so each run is also a differential test of the library's fast paths.

The corpus is rebar's English subtitles sample (opensubtitles/en-sampled.txt, 899 KB),
downloaded and cached by rebar.py.

Run:  python benchmarks/random_patterns.py               200 patterns (about 15 minutes)
      python benchmarks/random_patterns.py --n 40 --seed 2
"""

from __future__ import annotations

import argparse
import json
import random
import re
import string
import time
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List

import harness
from harness import fmt_ratio, geomean, measure, percentile, speedup
from rebar import fetch

from regex_recipes import (
    AnyChar,
    CharSet,
    Digit,
    Either,
    Letter,
    Lowercase,
    OneOf,
    Range,
    Raw,
    Regex,
    Str,
    Uppercase,
    Whitespace,
    WordBoundary,
    WordChar,
)
from regex_recipes.core import Component, _leading_text

CORPUS = "haystacks/opensubtitles/en-sampled.txt"
VARIANTS = ("re", "regex-recipes", "regex-recipes (raw)")


class PatternGenerator:
    """Seeded random patterns built from the regex-recipes components."""

    def __init__(self, rng: random.Random, text: str) -> None:
        self.rng = rng
        ranked = [w for w, _ in Counter(re.findall(r"[A-Za-z]{2,}", text)).most_common()]
        self.buckets = [ranked[:100], ranked[100:2000], ranked[2000:]]

    def word(self) -> str:
        bucket = self.rng.choices(self.buckets, weights=[3, 4, 3])[0]
        return self.rng.choice(bucket)

    def literal(self) -> Component:
        r = self.rng.random()
        word = self.word()
        if r < 0.5 or len(word) <= 3:
            return Str(word)
        if r < 0.85:
            k = self.rng.randint(2, min(5, len(word)))
            i = self.rng.randint(0, len(word) - k)
            return Str(word[i : i + k])
        return Str(self.rng.choice([", ", ". ", "! ", "? ", "'s", " - ", "...", ": "]))

    def letter_set(self) -> Component:
        return CharSet("".join(self.rng.sample(string.ascii_lowercase, self.rng.randint(2, 6))))

    def char_class(self, unbounded: bool) -> Component:
        options: List[Callable[[], Component]] = [
            Letter,
            Digit,
            WordChar,
            Whitespace,
            Lowercase,
            Uppercase,
            self.letter_set,
            lambda: ~CharSet(" .,!?"),
            lambda: Range("a", "m"),
        ]
        if not unbounded:
            options.append(AnyChar)  # never under an unbounded repeat: '.*.*x' is cubic per line
        return self.rng.choice(options)()

    def repeated(self) -> Component:
        r, lazy = self.rng.random(), self.rng.random() < 0.2
        if r < 0.45:
            atom = self.char_class(unbounded=True)
            if r < 0.20:
                return atom.one_or_more(lazy=lazy)
            if r < 0.35:
                return atom.zero_or_more(lazy=lazy)
            return atom.at_least(self.rng.randint(1, 4), lazy=lazy)
        atom = self.char_class(unbounded=False)
        if r < 0.65:
            return atom.optional()
        if r < 0.85:
            low = self.rng.randint(0, 3)
            return atom.between(low, low + self.rng.randint(1, 8), lazy=lazy)
        return atom.times(self.rng.randint(2, 5))

    def part(self, depth: int) -> Component:
        r = self.rng.random()
        if r < 0.35:
            return self.literal()
        if r < 0.65:
            return self.repeated()
        if r < 0.72:
            return self.char_class(unbounded=False)
        if r < 0.85:
            size = self.rng.choice([2, 3, 4, 6, 10, 20])
            return OneOf(*dict.fromkeys(self.word() for _ in range(size)))
        if depth == 0 and r < 0.92:
            return Either(self.sequence(depth + 1), self.sequence(depth + 1))
        if depth == 0:
            return self.sequence(depth + 1).capture()
        return self.literal()

    def sequence(self, depth: int = 0) -> Regex:
        return Regex(*(self.part(depth) for _ in range(self.rng.randint(1, 3 if depth else 4))))

    def pattern(self) -> Regex:
        rx = self.sequence()
        r = self.rng.random()
        if r < 0.15:
            rx = Regex(WordBoundary(), rx, WordBoundary())
        elif r < 0.25:
            rx = Regex(rx.standalone())
        return rx.ignore_case() if self.rng.random() < 0.1 else rx


def category(rx: Regex) -> str:
    if rx.flags & re.IGNORECASE:
        return "ignore case"
    if _leading_text(rx):
        return "starts with literal text"
    if rx._needle(rx.flags):
        return "required literal inside"
    return "no required literal"


def _lines(text: str) -> List[str]:
    return [line.rstrip("\r") for line in text.split("\n") if line]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--n", type=int, default=200, help="number of patterns")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--json", type=Path, help="also write per-pattern results here")
    args = parser.parse_args()
    harness.utf8_output()

    text = fetch(CORPUS).decode("utf-8")
    lines = _lines(text)
    probe_text = text[:40_000]
    probe_lines = _lines(probe_text)
    gen = PatternGenerator(random.Random(args.seed), text)

    print("# Random patterns: `re` vs regex-recipes\n")
    env = harness.print_environment()
    print(
        f"\nCorpus: rebar `{CORPUS}` ({len(text):,} characters, {len(lines):,} lines). "
        f"{args.n} patterns, seed {args.seed}. Ratio = `re` time / variant time "
        "(above 1 means faster than `re`).\n"
    )

    results: List[Dict[str, Any]] = []
    skipped = Counter()
    attempts = 0
    while len(results) < args.n and attempts < args.n * 20:
        attempts += 1
        rx = gen.pattern()
        compiled = re.compile(rx.pattern, rx.flags)
        if any(m.start() == m.end() for m in compiled.finditer(probe_text)):
            skipped["can match the empty string"] += 1
            continue
        started = time.perf_counter()
        sum(1 for _ in compiled.finditer(probe_text))
        sum(1 for line in probe_lines if compiled.search(line))
        if time.perf_counter() - started > 0.05:
            skipped["slow on a 40 KB probe (super-linear backtracking)"] += 1
            continue

        raw = Regex(Raw(rx.pattern), flags=rx.flags)
        objects = {"re": compiled, "regex-recipes": rx, "regex-recipes (raw)": raw}
        rx.compile()
        raw.compile()
        row: Dict[str, Any] = {"pattern": rx.pattern, "flags": rx.flags, "category": category(rx)}
        for model in ("grep", "count"):
            if model == "grep":
                fns = {
                    k: (lambda o=o: sum(1 for line in lines if o.search(line)))
                    for k, o in objects.items()
                }
            else:
                fns = {
                    k: (lambda o=o: sum(1 for _ in o.finditer(text))) for k, o in objects.items()
                }
            timings = measure(fns, rounds=7, min_rounds=5, target=0.05, budget=4.0)
            row[model] = {
                "matches": fns["re"](),
                "seconds": {k: t.median for k, t in timings.items()},
                "rr": vars(speedup(timings["re"], timings["regex-recipes"])),
                "raw": vars(speedup(timings["re"], timings["regex-recipes (raw)"])),
            }
        results.append(row)
        if len(results) % 20 == 0:
            print(f"<!-- {len(results)} patterns measured -->", flush=True)

    for model in ("grep", "count"):
        print(f"\n## {model}: {'lines with a match' if model == 'grep' else 'all matches'}\n")
        print(
            "| variant | geometric mean | median | p10 | p90 | best | worst | faster | same "
            "| slower |"
        )
        print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for key, label in (("rr", "regex-recipes"), ("raw", "regex-recipes (raw)")):
            ratios = [r[model][key]["ratio"] for r in results]
            verdicts = Counter(
                "faster"
                if r[model][key]["low"] > 1
                else "slower"
                if r[model][key]["high"] < 1
                else "same"
                for r in results
            )
            n = len(results)
            print(
                f"| {label} | {fmt_ratio(geomean(ratios))} "
                f"| {fmt_ratio(percentile(ratios, 0.5))} "
                f"| {fmt_ratio(percentile(ratios, 0.1))} | {fmt_ratio(percentile(ratios, 0.9))} "
                f"| {fmt_ratio(max(ratios))} | {fmt_ratio(min(ratios))} "
                f"| {verdicts['faster'] / n:.0%} | {verdicts['same'] / n:.0%} "
                f"| {verdicts['slower'] / n:.0%} |"
            )
        print("\nBy kind of pattern (regex-recipes vs `re`):\n")
        print("| kind | patterns | geometric mean | worst |")
        print("|---|---:|---:|---:|")
        for kind in sorted({r["category"] for r in results}):
            ratios = [r[model]["rr"]["ratio"] for r in results if r["category"] == kind]
            print(
                f"| {kind} | {len(ratios)} | {fmt_ratio(geomean(ratios))} "
                f"| {fmt_ratio(min(ratios))} |"
            )
        ranked = sorted(results, key=lambda r: r[model]["rr"]["ratio"])
        for title, rows in (("Biggest wins", ranked[::-1][:5]), ("Worst cases", ranked[:5])):
            print(f"\n{title}:\n")
            for r in rows:
                shown = r["pattern"] if len(r["pattern"]) <= 70 else r["pattern"][:67] + "..."
                print(
                    f"- {fmt_ratio(r[model]['rr']['ratio'])} `{shown}`"
                    f"{' (ignore case)' if r['flags'] & re.IGNORECASE else ''}, "
                    f"{r[model]['matches']:,} matches"
                )

    print(
        f"\nPatterns generated: {attempts}; measured: {len(results)}; rejected: "
        + (", ".join(f"{n} {why}" for why, n in skipped.items()) or "none")
        + "."
    )
    if args.json:
        args.json.write_text(
            json.dumps({"env": env, "seed": args.seed, "results": results}, indent=1)
        )


if __name__ == "__main__":
    main()
