"""The recipes against `re` and the standard library.

Every comparison returns identical results before it is timed: a recipe is compared with
`re` running the pattern that gives the same answers (for searches, the recipe's
standalone form), and with the standard-library parser on inputs where both agree. The
pattern most people would write by hand is shown alongside, with how many results it
gets wrong, but it is not the baseline.

Corpora: a synthetic web-server log, the Linux HOWTO collection from rebar's lh3lh3
benchmark (first 200,000 lines), and mariomka's regex-benchmark input (6.8 MB). The rebar
files are downloaded and cached by rebar.py.

Run:  python benchmarks/recipes.py
      python benchmarks/recipes.py --quick
"""

from __future__ import annotations

import argparse
import datetime as dt
import ipaddress
import json
import random
import re
import string
import uuid
from typing import Any, Callable, Dict, List, Tuple

import harness
from harness import Timing, fmt_time, measure, speedup
from rebar import fetch

from regex_recipes import Digit, OneOf, Regex, WordBoundary, recipes

SETTINGS: Dict[str, Any] = {"rounds": 11, "budget": 20.0}


def timed(variants: Dict[str, Callable[[], Any]], **kwargs: Any) -> Dict[str, Timing]:
    return measure(variants, **{**SETTINGS, **kwargs})


def accepts(parser: Callable[[str], object], text: str) -> bool:
    try:
        parser(text)
    except ValueError:
        return False
    return True


# ---- validation -------------------------------------------------------------------------


def validation_inputs(rng: random.Random) -> List[Tuple[Any, ...]]:
    ipv4 = [".".join(str(rng.randint(0, 255)) for _ in range(4)) for _ in range(150)]
    ipv4 += [f"{rng.randint(256, 999)}.1.2.3" for _ in range(20)]
    ipv4 += ["1.2.3", "1.2.3.4.5", "a.b.c.d", "", "1..2.3"] * 6
    ipv6 = [
        str(ipaddress.IPv6Address(rng.getrandbits(128) >> rng.choice([0, 64, 96])))
        for _ in range(150)
    ]
    ipv6 += ["2001:db8:::1", "12345::", "1:2:3:4:5:6:7:8:9", "g::1", ":::"] * 10
    uuids = [str(uuid.UUID(int=rng.getrandbits(128))) for _ in range(150)]
    uuids += [u[:-1] + "g" for u in uuids[:25]] + [u.replace("-", "", 1) for u in uuids[25:50]]
    dates = [
        (dt.date(1900, 1, 1) + dt.timedelta(days=rng.randrange(73_000))).isoformat()
        for _ in range(150)
    ]
    dates += ["2024-13-01", "2024-00-10", "2024-01-32", "2024-1-01", "24-01-01", "nope"] * 8
    numbers = [
        json.dumps(
            rng.choice(
                [
                    rng.randint(-(10**9), 10**9),
                    rng.uniform(-1e6, 1e6),
                    rng.uniform(-1, 1) * 10.0 ** rng.randint(-20, 20),
                ]
            )
        )
        for _ in range(150)
    ]
    numbers += ["01", "1.", ".5", "+1", "1e", "--1", "0x10", "1_000"] * 6
    return [
        ("IPv4", recipes.ipv4, ipaddress.IPv4Address, "ipaddress.IPv4Address", ipv4),
        ("IPv6", recipes.ipv6, ipaddress.IPv6Address, "ipaddress.IPv6Address", ipv6),
        ("UUID", recipes.uuid, uuid.UUID, "uuid.UUID", uuids),
        ("ISO date", recipes.iso_date, dt.date.fromisoformat, "date.fromisoformat", dates),
        ("JSON number", recipes.json_number, json.loads, "json.loads", numbers),
    ]


def bench_validation() -> None:
    print("\n## Validate strings: recipe vs standard-library parser\n")
    print(
        "Inputs: about 200 per format, a mix of valid and invalid, generated with a fixed "
        "seed. Only inputs where the parser and the recipe agree are timed; the others are "
        "listed below the table. Time per input.\n"
    )
    print(
        "| format | stdlib parser | stdlib | `recipe.is_valid` | compiled `fullmatch` "
        "| recipe vs stdlib |"
    )
    print("|---|---|---:|---:|---:|---|")
    left_out: List[str] = []
    for name, recipe, parser, parser_name, generated in validation_inputs(random.Random(7)):
        inputs = [s for s in generated if accepts(parser, s) == recipe.is_valid(s)]
        others = [s for s in generated if s not in inputs]
        if others:
            verdict = "accepts" if accepts(parser, others[0]) else "rejects"
            left_out.append(
                f"{len(others)} {name} inputs such as `{others[0]}`, which `{parser_name}` "
                f"{verdict} and the recipe does not"
            )
        full = recipe.compile().fullmatch
        is_valid = recipe.is_valid
        t = timed(
            {
                "stdlib": lambda p=parser, xs=inputs: [accepts(p, s) for s in xs],
                "recipe": lambda f=is_valid, xs=inputs: [f(s) for s in xs],
                "fullmatch": lambda f=full, xs=inputs: [f(s) is not None for s in xs],
            }
        )
        n = len(inputs)
        print(
            f"| {name} | `{parser_name}` | {fmt_time(t['stdlib'].median / n)} "
            f"| {fmt_time(t['recipe'].median / n)} | {fmt_time(t['fullmatch'].median / n)} "
            f"| {speedup(t['stdlib'], t['recipe'])} |",
            flush=True,
        )
    if left_out:
        print("\nLeft out: " + "; ".join(left_out) + ".")


# ---- searching line by line -------------------------------------------------------------


def synthetic_log(n: int = 50_000) -> List[str]:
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
    return [
        " ".join(rng.choice(words) for _ in range(12))
        + (" contact bob@example.com at 10:30" if i % 50 == 0 else "")
        for i in range(n)
    ]


def howto_lines(limit: int = 200_000) -> List[str]:
    text = fetch("haystacks/imported/lh3lh3-reb-howto.txt").decode("latin-1")
    return text.split("\n", limit)[:limit]


def bench_lines() -> None:
    print("\n## Search each line: `recipe.search` vs `re` with the same results\n")
    print(
        "Baseline: `re.compile(recipe.standalone().pattern).search`, which finds exactly the "
        "lines `recipe.search` finds. The last column shows the bare `recipe.pattern` through "
        "`re`, which also matches fragments of longer words and numbers.\n"
    )
    print(
        "| corpus | recipe | lines matched | `re`, same results | `recipe.search` "
        "| ratio (95% CI) | bare pattern: time, lines |"
    )
    print("|---|---|---:|---:|---:|---|---|")
    corpora = [
        ("synthetic log, 50k lines", synthetic_log()),
        ("Linux HOWTOs, 200k lines", howto_lines()),
    ]
    for corpus, lines in corpora:
        for name in ("email", "url", "ipv4", "uuid", "iso_date", "time_24h", "semver"):
            recipe = recipes.get(name)
            same = recipe.standalone().compile().search
            bare = re.compile(recipe.pattern, recipe.flags).search
            search = recipe.search
            t = timed(
                {
                    "re": lambda s=same, xs=lines: sum(1 for x in xs if s(x)),
                    "recipe": lambda s=search, xs=lines: sum(1 for x in xs if s(x)),
                }
            )
            matched = sum(1 for x in lines if search(x))
            tb = timed({"bare": lambda s=bare, xs=lines: sum(1 for x in xs if s(x))})
            bare_matched = sum(1 for x in lines if bare(x))
            print(
                f"| {corpus} | {name} | {matched:,} | {fmt_time(t['re'].median)} "
                f"| {fmt_time(t['recipe'].median)} | {speedup(t['re'], t['recipe'])} "
                f"| {fmt_time(tb['bare'].median)}, {bare_matched:,} |",
                flush=True,
            )


# ---- extracting from a large text -------------------------------------------------------

MARIOMKA = {
    "email": r"[\w\.+-]+@[\w\.-]+\.[\w\.-]+",
    "url": r"[\w]+://[^/\s?#]+[^\s?#]+(?:\?[^\s#]*)?(?:#[^\s]*)?",
    "ipv4": r"(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9])\.){3}"
    r"(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9])",
}


def bench_extract() -> None:
    text = fetch("haystacks/imported/mariomka.txt").decode("latin-1")
    print("\n## Extract every match from a 6.8 MB text (mariomka's benchmark input)\n")
    print(
        "Baseline: `re` running the recipe's standalone pattern (same matches). The last "
        "column is mariomka's own pattern, which matches different things.\n"
    )
    print(
        "| recipe | matches | `re`, same results | `recipe.finditer` | ratio (95% CI) "
        "| mariomka pattern: time, matches |"
    )
    print("|---|---:|---:|---:|---|---|")
    for name, pattern in MARIOMKA.items():
        recipe = recipes.get(name)
        same = recipe.standalone().compile().finditer
        theirs = re.compile(pattern, re.ASCII).finditer  # as rebar runs it: published counts
        t = timed(
            {
                "re": lambda f=same: sum(1 for _ in f(text)),
                "recipe": lambda f=recipe.finditer: sum(1 for _ in f(text)),
            }
        )
        tm = timed({"mariomka": lambda f=theirs: sum(1 for _ in f(text))})
        print(
            f"| {name} | {sum(1 for _ in same(text)):,} | {fmt_time(t['re'].median)} "
            f"| {fmt_time(t['recipe'].median)} | {speedup(t['re'], t['recipe'])} "
            f"| {fmt_time(tm['mariomka'].median)}, {sum(1 for _ in theirs(text)):,} |",
            flush=True,
        )


# ---- long keyword lists -----------------------------------------------------------------


def bench_keywords() -> None:
    rng = random.Random(7)
    words = sorted(
        {"".join(rng.choices(string.ascii_lowercase, k=rng.randint(4, 10))) for _ in range(5000)}
    )
    filler = [
        "".join(rng.choices(string.ascii_lowercase, k=rng.randint(3, 9))) for _ in range(20000)
    ]
    text = " ".join(rng.choice(words) if rng.random() < 0.05 else w for w in filler)
    naive = re.compile(r"\b(?:" + "|".join(map(re.escape, words)) + r")\b")
    plain = Regex(WordBoundary(), OneOf(words, optimize=False), WordBoundary()).compile()
    trie = Regex(WordBoundary(), OneOf(words), WordBoundary()).compile()
    t = timed(
        {
            "naive": lambda: naive.findall(text),
            "plain": lambda: plain.findall(text),
            "trie": lambda: trie.findall(text),
        }
    )
    print(f"\n## Find any of {len(words):,} keywords in {len(text):,} characters\n")
    print('| pattern | time | vs `"|".join(words)` |')
    print("|---|---:|---|")
    print(f'| `re`: `"|".join(words)` | {fmt_time(t["naive"].median)} | |')
    print(
        f"| `OneOf(words, optimize=False)` | {fmt_time(t['plain'].median)} "
        f"| {speedup(t['naive'], t['plain'])} |"
    )
    print(
        f"| `OneOf(words)`, prefix trie | {fmt_time(t['trie'].median)} "
        f"| {speedup(t['naive'], t['trie'])} |",
        flush=True,
    )


# ---- per-call overhead and hostile input ------------------------------------------------


def bench_overhead() -> None:
    rx = Regex(Digit().times(3), "-", Digit().times(4))
    compiled = rx.compile()
    text = "call 555-1234 now"
    t = timed(
        {
            "compiled": lambda: compiled.search(text),
            "re.search": lambda: re.search(compiled.pattern, text),
            "Regex.search": lambda: rx.search(text),
        },
        target=0.2,
    )
    print("\n## Cost of one call on a short string\n")
    print("| call | time per call | vs compiled pattern |")
    print("|---|---:|---|")
    for key, label in (
        ("compiled", "`compiled.search(text)`"),
        ("re.search", "`re.search(pattern, text)`"),
        ("Regex.search", "`Regex.search(text)`"),
    ):
        print(f"| {label} | {fmt_time(t[key].median)} | {speedup(t['compiled'], t[key])} |")


def bench_redos() -> None:
    popular = re.compile(r"^([a-zA-Z0-9_\-\.]+)+@([a-zA-Z0-9_\-\.]+)\.([a-zA-Z]{2,5})$")
    hostile = "a" * 24 + "!"
    t_recipe = timed({"recipe": lambda: recipes.email.is_valid(hostile)})["recipe"]
    t_popular = measure(
        {"popular": lambda: popular.match(hostile)}, rounds=3, min_rounds=3, budget=1.0
    )["popular"]
    print(f"\n## Hostile input: {len(hostile)} characters that almost look like an email\n")
    print("| pattern | time |")
    print("|---|---:|")
    print(f"| `recipes.email.is_valid` | {fmt_time(t_recipe.median)} |")
    print(
        f"| a popular hand-written email regex with nested quantifiers "
        f"| {fmt_time(t_popular.median)} |"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--quick", action="store_true", help="fewer rounds (rough numbers)")
    args = parser.parse_args()
    harness.utf8_output()
    if args.quick:
        SETTINGS.update(rounds=5, budget=4.0)
    print("# Recipes: regex-recipes vs `re` and the standard library\n")
    harness.print_environment()
    print(
        "\nTimes are medians of interleaved rounds; ratios are baseline time / regex-recipes "
        "time (above 1 means regex-recipes is faster), with 95% bootstrap confidence "
        "intervals."
    )
    bench_validation()
    bench_lines()
    bench_extract()
    bench_keywords()
    bench_overhead()
    bench_redos()


if __name__ == "__main__":
    main()
