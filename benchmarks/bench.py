"""Benchmarks for regex-recipes (standard library only).

Run:  python benchmarks/bench.py            (full run)
      python benchmarks/bench.py --quick    (fewer repetitions)

Each line reports the best of several timeit repeats, in nanoseconds per call (or
milliseconds per run for the bulk tests), so results are comparable across machines
only as ratios.
"""

from __future__ import annotations

import argparse
import datetime as dt
import ipaddress
import json
import platform
import random
import re
import string
import sys
import timeit
import uuid
from pathlib import Path
from typing import Callable, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from regex_recipes import OneOf, Regex, WordBoundary, recipes  # noqa: E402

Row = Tuple[str, float]


def measure(fn: Callable[[], object], number: int, repeat: int) -> float:
    """Best time per call in seconds."""
    return min(timeit.repeat(fn, number=number, repeat=repeat)) / number


def human(seconds: float) -> str:
    """Format a duration with a readable unit."""
    for unit, scale in (("s", 1.0), ("ms", 1e-3), ("us", 1e-6)):
        if seconds >= scale:
            return f"{seconds / scale:,.1f} {unit}"
    return f"{seconds / 1e-9:,.0f} ns"


def report(title: str, rows: List[Row]) -> None:
    print(f"\n### {title}\n")
    print("| case | time | relative |")
    print("|---|---:|---:|")
    base = rows[0][1]
    for name, seconds in rows:
        ratio = seconds / base
        rel = f"{ratio:.2f}x" if ratio >= 0.01 else f"1/{base / seconds:,.0f}"
        print(f"| {name} | {human(seconds)} | {rel} |")


def accepts(parser: Callable[[str], object], text: str) -> bool:
    try:
        parser(text)
    except ValueError:
        return False
    return True


def bench_overhead(n: int, r: int) -> None:
    rx = Regex(r"\d{3}-\d{4}")
    compiled = rx.compile()
    pattern = compiled.pattern
    text = "call 555-1234 now"
    rows = [
        ("compiled re.Pattern.search", measure(lambda: compiled.search(text), n, r)),
        ("re.search(pattern_str, text)", measure(lambda: re.search(pattern, text), n, r)),
        ("Regex.search(text)", measure(lambda: rx.search(text), n, r)),
        ("Regex.test(text)", measure(lambda: rx.test(text), n, r)),
    ]
    report("Wrapper overhead (search a short string)", rows)


def bench_validation(n: int, r: int) -> None:
    cases = [
        (
            "IPv4",
            ["192.168.0.1", "10.0.0.255", "256.1.1.1", "1.2.3", "8.8.8.8"],
            recipes.ipv4,
            lambda s: accepts(ipaddress.IPv4Address, s),
            "ipaddress.IPv4Address",
        ),
        (
            "IPv6",
            ["2001:db8::8a2e:370:7334", "::1", "fe80::", "2001:db8:::1", "::ffff:192.0.2.1"],
            recipes.ipv6,
            lambda s: accepts(ipaddress.IPv6Address, s),
            "ipaddress.IPv6Address",
        ),
        (
            "UUID",
            [str(uuid.uuid4()) for _ in range(4)] + ["not-a-uuid"],
            recipes.uuid,
            lambda s: accepts(uuid.UUID, s),
            "uuid.UUID",
        ),
        (
            "ISO date",
            ["2024-01-31", "1999-12-01", "2024-13-01", "2024-02-29", "nope"],
            recipes.iso_date,
            lambda s: accepts(dt.date.fromisoformat, s),
            "datetime.date.fromisoformat",
        ),
        (
            "JSON number",
            ["0", "-1.5e10", "3.14", "01", "abc"],
            recipes.json_number,
            lambda s: accepts(json.loads, s),
            "json.loads",
        ),
    ]
    print("\n### Validation: recipe vs standard-library parser\n")
    print("| format | stdlib parser | stdlib | recipe.is_valid | compiled fullmatch | faster by |")
    print("|---|---|---:|---:|---:|---:|")
    for name, inputs, recipe, stdlib, stdlib_name in cases:
        fullmatch = recipe.compile().fullmatch

        def per_item(check: Callable[[str], object], items: List[str] = inputs) -> float:
            return measure(lambda: [check(s) for s in items], n // 5, r) / len(items)

        t_std = per_item(stdlib)
        t_rec = per_item(recipe.is_valid)
        t_raw = per_item(fullmatch)
        print(
            f"| {name} | {stdlib_name} | {human(t_std)} | {human(t_rec)} | "
            f"{human(t_raw)} | {t_std / t_rec:.1f}x |"
        )


def bench_keywords(r: int) -> None:
    rng = random.Random(7)
    words = sorted(
        {"".join(rng.choices(string.ascii_lowercase, k=rng.randint(4, 10))) for _ in range(5000)}
    )
    filler = [
        "".join(rng.choices(string.ascii_lowercase, k=rng.randint(3, 9))) for _ in range(20000)
    ]
    text = " ".join(rng.choice(words) if rng.random() < 0.05 else w for w in filler)

    naive = re.compile(r"\b(?:" + "|".join(map(re.escape, words)) + r")\b")
    longest_first = Regex(WordBoundary(), OneOf(words, optimize=False), WordBoundary()).compile()
    trie = Regex(WordBoundary(), OneOf(words), WordBoundary()).compile()

    expected = naive.findall(text)
    assert longest_first.findall(text) == expected
    assert trie.findall(text) == expected

    rows = [
        ("naive '|'.join(words)", measure(lambda: naive.findall(text), 1, r)),
        ("OneOf(words, optimize=False)", measure(lambda: longest_first.findall(text), 1, r)),
        ("OneOf(words)  [prefix trie]", measure(lambda: trie.findall(text), 1, r)),
    ]
    report(f"Find 5,000 keywords in {len(text):,} characters ({len(expected)} hits)", rows)
    compile_naive = measure(lambda: re.compile(naive.pattern + " "), 1, 1)
    compile_trie = measure(lambda: re.compile(trie.pattern + " "), 1, 1)
    print(
        f"\nPattern size: naive {len(naive.pattern):,} chars, trie {len(trie.pattern):,} chars; "
        f"compile time: naive {human(compile_naive)}, trie {human(compile_trie)}"
    )


def bench_extract(r: int) -> None:
    """Pull IPv4 addresses out of a 2 MB log: a common hand-written regex vs the recipe."""
    rng = random.Random(7)
    words = ["GET", "/api/v1/users", "HTTP/1.1", "200", "user=alice", "latency=35ms", "ok"]
    lines = []
    for i in range(20_000):
        octets = [str(rng.randint(0, 255)) for _ in range(4)]
        if i % 10 == 0:
            octets[0] = str(rng.randint(256, 999))  # invalid: one in ten addresses
        ip = ".".join(octets)
        lines.append(" ".join(rng.choice(words) for _ in range(8)) + f" from {ip} done")
    text = "\n".join(lines)
    naive = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
    found_naive = naive.findall(text)
    found_recipe = recipes.ipv4.extract(text)
    rows = [
        (
            f"`\\b(?:\\d{{1,3}}\\.){{3}}\\d{{1,3}}\\b`: {len(found_naive)} hits",
            measure(lambda: naive.findall(text), 3, r),
        ),
        (
            f"`recipes.ipv4.extract`: {len(found_recipe)} hits",
            measure(lambda: recipes.ipv4.extract(text), 3, r),
        ),
    ]
    report(f"Extract IPv4 addresses from a {len(text) / 1e6:.1f} MB log", rows)
    wrong = [ip for ip in found_naive if not recipes.ipv4.is_valid(ip)]
    print(
        f"\nThe hand-written regex also returned {len(wrong)} invalid addresses "
        f"(e.g. {wrong[0]!r}); the recipe returned only valid ones, and no fragments of "
        "the invalid ones."
    )
    assert all(recipes.ipv4.is_valid(ip) for ip in found_recipe)


def bench_lines(r: int) -> None:
    """Check each line of a log: the recipe vs the same pattern compiled with re."""
    rng = random.Random(3)
    words = [
        "GET",
        "/api/v1/users",
        "HTTP/1.1",
        "200",
        "user=alice",
        "ok",
        "10.0.0.7",
        "2024-05-01",
    ]
    lines = [
        " ".join(rng.choice(words) for _ in range(12))
        + (" contact bob@example.com at 10:30" if i % 50 == 0 else "")
        for i in range(50_000)
    ]
    print(f"\n### Check each of {len(lines):,} log lines (2% contain an email and a time)\n")
    print("| recipe | `re.compile(recipe.pattern).search` | `recipe.search` | faster by |")
    print("|---|---:|---:|---:|")
    for name in ("email", "time_24h", "uuid", "iso_date", "ipv4", "url"):
        recipe = recipes.get(name)
        plain = re.compile(recipe.pattern)
        a = measure(lambda p=plain.search: [line for line in lines if p(line)], 1, r)
        b = measure(lambda p=recipe.search: [line for line in lines if p(line)], 1, r)
        print(f"| {name} | {human(a)} | {human(b)} | {a / b:.1f}x |")


def bench_redos(r: int) -> None:
    """A popular hand-written email regex vs the recipe on a hostile input."""
    popular = re.compile(r"^([a-zA-Z0-9_\-\.]+)+@([a-zA-Z0-9_\-\.]+)\.([a-zA-Z]{2,5})$")
    hostile = "a" * 24 + "!"
    rows = [
        ("recipes.email.is_valid", measure(lambda: recipes.email.is_valid(hostile), 10, r)),
        ("nested-quantifier email regex", measure(lambda: popular.match(hostile), 1, 1)),
    ]
    report(f"Catastrophic backtracking: {len(hostile)}-character hostile input", rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    n, r = (20_000, 3) if args.quick else (200_000, 5)
    print(f"Python {platform.python_version()} on {platform.system()} {platform.machine()}")
    bench_overhead(n, r)
    bench_validation(n, r)
    bench_keywords(r)
    bench_extract(r)
    bench_lines(r)
    bench_redos(r)


if __name__ == "__main__":
    main()
