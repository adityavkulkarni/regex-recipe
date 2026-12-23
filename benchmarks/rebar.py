"""rebar's Python benchmarks, run with `re` and with regex-recipes.

rebar (https://github.com/BurntSushi/rebar) is the standard cross-engine regex benchmark
suite. Each benchmark is a regex, a haystack, a measurement model and the result that
Python's `re` must produce. This script downloads the definitions and haystacks from a
pinned rebar commit (about 110 MB, cached in benchmarks/.cache, each file checked against
its git object ID), runs every benchmark that rebar lists for `python/re` twice, once
through `re` and once through regex-recipes as ``Regex(Raw(pattern))``, requires both
to reproduce rebar's expected count, and compares the times.

Two deliberate differences from rebar's own Python runner:

* regex-recipes works on ``str``, so both engines run on ``str``. Benchmarks without
  Unicode mode decode the haystack as Latin-1 and compile with ``re.ASCII``. That matches
  what `re` does on ``bytes`` (rebar's choice) character for byte, so rebar's expected
  counts still apply.
* The grep models split the haystack into lines once, outside the timed region, so the
  times measure matching rather than ``str.split``.

Run:  python benchmarks/rebar.py                 every benchmark (about 15 minutes)
      python benchmarks/rebar.py --filter sherlock --quick
      python benchmarks/rebar.py --list
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import harness
from harness import Timing, fmt_ratio, fmt_time, geomean, measure, speedup

from regex_recipes import Raw, Regex

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    import tomli as tomllib  # type: ignore[no-redef]

REBAR = "463d00f31887e84c38467805b9e3122c314b9521"
SOURCE = f"https://raw.githubusercontent.com/BurntSushi/rebar/{REBAR}/benchmarks/"
CACHE = Path(__file__).resolve().parent / ".cache" / f"rebar-{REBAR[:12]}"

# Every file the python/re benchmarks need: git object ID, size in bytes, path.
_MANIFEST = """
2bf535b3877aca19e8c531ef397c275ae7101018     4337 definitions/curated/01-literal.toml
718b7624ec42bc9ca44fffee4507d21c78c0dd58     6716 definitions/curated/02-literal-alternate.toml
52fa9f567ddef28f8dc21091f5f51fb041251491     8075 definitions/curated/03-date.toml
bc65e985a13b2b33ef5fa8bc71b7cf37f44cae94     4834 definitions/curated/04-ruff-noqa.toml
09f1b52d77a4cd7f7380105b445e4dd0bb2b7e8e     6609 definitions/curated/05-lexer-veryl.toml
b3d09c4ddae881906975072a9f4e9a4c0103d4c8     4838 definitions/curated/06-cloud-flare-redos.toml
e8d14f88cca2307d397fd9360172bc947d7ad521     2423 definitions/curated/07-unicode-character-data.toml
76eaa39d24ed56988699f733343d16f6edbb3c93     6104 definitions/curated/08-words.toml
7fb9478f426785854909403c7652eed628828faa     4130 definitions/curated/09-aws-keys.toml
25272979a8fface95f5eadd210acd81b6cf3b8aa     5156 definitions/curated/10-bounded-repeat.toml
3acb16318f0f9b767043b31bc3d22ebc321f8e8e     2926 definitions/curated/11-unstructured-to-json.toml
35c0cde03c933946d026c7603b643f4916fdb911     9029 definitions/curated/12-dictionary.toml
dadf67565cbb79586796eea316922397c1f818e7     6893 definitions/curated/14-quadratic.toml
1543f5462822bd0606e9354a17d1a70b53351c91    10510 definitions/imported/leipzig.toml
6f4cb8b282a9abd03e59f2f29bd05c86e73a870c     2639 definitions/imported/lh3lh3-reb.toml
3f513e4d434fb1c069f28eb6f724be0f40cc8c02     2900 definitions/imported/mariomka.toml
e22dffd8ebedd77943937af6fa1a424df71d97a8     1266 definitions/imported/regex-redux.toml
448b15d1ad0fd50355ad461f51fb03e0190bafed    17462 definitions/imported/rsc.toml
ff8d8822678883ecb166139044f062df4cf667ef    13988 definitions/imported/sherlock.toml
37f33634a391fe0ee99eba3954dffc42a041c83f    10001 haystacks/cloud-flare-redos.txt
c1887db111486ea9aa080571e9d56fa4eb5a9b83 16013977 haystacks/imported/leipzig-3200.txt
63d155a7544bfd35f905638ebf1bc208db5dd793 39422105 haystacks/imported/lh3lh3-reb-howto.txt
595dd6f0e49b848980a14a2e36890ab27b7b02d3  6839410 haystacks/imported/mariomka.txt
46e42cfc0543986b62d3e60f34851eee1f37cad1  1016745 haystacks/imported/regex-redux-100000.fasta
008588cd9ca153224918e13408464d4db93db076     1024 haystacks/imported/rsc/1K.txt
46ec16218a3cbdafae56ff465028c919dd3986c4  1048576 haystacks/imported/rsc/1MB.txt
6a7cc11bfb8d0ba61a24ef8c193f50d356e19dbd       32 haystacks/imported/rsc/32.txt
ce339305098e875c8a902f6269fdb55a6734d949    32768 haystacks/imported/rsc/32K.txt
f6c8d00d1d83780a5618111c477c8691d68669fa      390 haystacks/imported/rsc/anchored-literal-long.txt
6c328a53d05b0cfe7b5f4a3066eb5a97aa071b37   100002 haystacks/imported/rsc/long-needle1.txt
7507a0f1cdc817a4207a48f4e809eb41c308e2f8   100002 haystacks/imported/rsc/long-needle2.txt
4ae25a1fe64d114e819a2fd6df8a485c9107e6fb    61436 haystacks/opensubtitles/en-medium.txt
d8452eb8a6e4268ac056229701e88525199d467a   899232 haystacks/opensubtitles/en-sampled.txt
e3753e7e0b87916ad7bf28582d2ed44c6ee5b0e6  1570556 haystacks/opensubtitles/ru-sampled.txt
8368dfcf9423fe0eaf90947fb601b5dcbb3e077d   813478 haystacks/opensubtitles/zh-sampled.txt
29b584bb5addb18a7c0eeb252c394dd9e59ea755  7384531 haystacks/rust-src-tools-3b0d4813.txt
c4c3130503be874ea869ec4b2478071c15072a07   594933 haystacks/sherlock.txt
ea963a7162ce6e913a9f5a98e940b52181ac68dd  1913704 haystacks/wild/UnicodeData-15.0.0.txt
2b04dea8aedb4bf39a0079f75cc90cb9301984eb 32514526 haystacks/wild/cpython-226484e4.py
d37e3769388ae1eddeb7946bfa343de8b7592169   150600 haystacks/wild/parol-veryl.vl
914be4252ed94a7e04775ad104886f42862265c4    23952 haystacks/wild/unstructured-to-json.log
9c6c35f2c0a54fdd79520332d8179368456b07da    44845 regexes/dictionary/english/length-15.txt
ad02f8a0dc09159fdd40b5889f683a398aa4031d     6349 regexes/wild/date.txt
ac7956df196f322f8b87e9cbd5ba89c5c6d50a16     1158 regexes/wild/parol-veryl.txt
9e9ff810af74685645e6283ccf27592b22e85538      131 regexes/wild/ucd-parse.txt
dbf92d0ac6676b31e5901654ce2bc3fa31aafe38       88 regexes/wild/unstructured-to-json.txt
"""
FILES: Dict[str, Tuple[str, int]] = {
    path: (object_id, int(size))
    for object_id, size, path in (line.split() for line in _MANIFEST.strip().splitlines())
}

ENGINES = ("re", "regex-recipes")


def _git_object_id(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


_FETCHED: Dict[str, bytes] = {}


def fetch(path: str) -> bytes:
    """A rebar file from the cache, downloading and verifying it the first time."""
    if path in _FETCHED:
        return _FETCHED[path]
    _FETCHED[path] = data = _fetch(path)
    return data


def _fetch(path: str) -> bytes:
    object_id, _ = FILES[path]
    local = CACHE / path
    if local.exists():
        data = local.read_bytes()
        if _git_object_id(data) == object_id:
            return data
    request = urllib.request.Request(SOURCE + path, headers={"User-Agent": "regex-recipes-bench"})
    with urllib.request.urlopen(request, timeout=300) as response:
        data = response.read()
    if _git_object_id(data) != object_id:
        raise RuntimeError(f"{path}: download does not match rebar commit {REBAR[:12]}")
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_bytes(data)
    return data


@dataclass
class Bench:
    name: str
    model: str
    patterns: List[str]
    case_insensitive: bool
    unicode: bool
    haystack_spec: Any
    count: int

    @property
    def haystack(self) -> bytes:
        return _haystack(self.haystack_spec)


def _haystack(spec: Any) -> bytes:
    if isinstance(spec, str):
        return spec.encode("utf-8")
    if "contents" in spec:
        data = spec["contents"].encode("utf-8")
    else:
        data = fetch("haystacks/" + spec["path"])
    if spec.get("utf8-lossy"):
        data = data.decode("utf-8", "replace").encode("utf-8")
    if spec.get("trim"):
        data = data.strip()
    if "line-start" in spec or "line-end" in spec:
        parts = data.split(b"\n")
        lines = [p + b"\n" for p in parts[:-1]] + ([parts[-1]] if parts[-1] else [])
        data = b"".join(lines[spec.get("line-start", 0) : spec.get("line-end", len(lines))])
    data = data * spec.get("repeat", 1)
    return spec.get("prepend", "").encode("utf-8") + data + spec.get("append", "").encode("utf-8")


def _patterns(spec: Any) -> List[str]:
    if isinstance(spec, str):
        return [spec]
    if isinstance(spec, list):
        return list(spec)
    literal = spec.get("literal", False)
    if "path" in spec:
        text = fetch("regexes/" + spec["path"]).decode("utf-8").strip()
        mode = spec.get("per-line")
        if mode is None:
            patterns = [re.escape(text) if literal else text]
        else:
            lines = [line.strip() for line in text.split("\n") if line.strip()]
            if literal:
                lines = [re.escape(line) for line in lines]
            patterns = ["|".join(lines)] if mode == "alternate" else lines
    else:
        raw = spec.get("patterns", [])
        patterns = [raw] if isinstance(raw, str) else list(raw)
        if literal:
            patterns = [re.escape(p) for p in patterns]
    return [spec.get("prepend", "") + p + spec.get("append", "") for p in patterns]


def _python_count(count: Any) -> Optional[int]:
    if isinstance(count, int):
        return count
    for entry in count:
        if re.fullmatch(entry["engine"], "python/re"):
            return int(entry["count"])
    return None


def load(name_filter: str = "") -> List[Bench]:
    benches = []
    for path in sorted(p for p in FILES if p.startswith("definitions/")):
        group = path[len("definitions/") : -len(".toml")]
        for b in tomllib.loads(fetch(path).decode("utf-8")).get("bench", []):
            name = f"{group}/{b['name']}"
            if "python/re" not in b.get("engines", []) or not re.search(name_filter, name):
                continue
            count = _python_count(b["count"])
            patterns = _patterns(b["regex"])
            if count is None or (len(patterns) != 1 and b["model"] != "regex-redux"):
                continue
            benches.append(
                Bench(
                    name=name,
                    model=b["model"],
                    patterns=patterns,
                    case_insensitive=b.get("case-insensitive", False),
                    unicode=b.get("unicode", False),
                    haystack_spec=b["haystack"],
                    count=count,
                )
            )
    return benches


# ---- the models, as in rebar's engines/python/main.py ---------------------------------

REDUX_VARIANTS = [
    r"agggtaaa|tttaccct",
    r"[cgt]gggtaaa|tttaccc[acg]",
    r"a[act]ggtaaa|tttacc[agt]t",
    r"ag[act]gtaaa|tttac[agt]ct",
    r"agg[act]taaa|ttta[agt]cct",
    r"aggg[acg]aaa|ttt[cgt]ccct",
    r"agggt[cgt]aa|tt[acg]accct",
    r"agggta[cgt]a|t[acg]taccct",
    r"agggtaa[cgt]|[acg]ttaccct",
]
REDUX_SUBSTS = [
    (r"tHa[Nt]", "<4>"),
    (r"aND|caN|Ha[DS]|WaS", "<3>"),
    (r"a[NSt]|BY", "<2>"),
    (r"<[^>]*>", "|"),
    (r"\|[^|][^|]*\|", "-"),
]
REDUX_EXPECTED = """agggtaaa|tttaccct 6
[cgt]gggtaaa|tttaccc[acg] 26
a[act]ggtaaa|tttacc[agt]t 86
ag[act]gtaaa|tttac[agt]ct 58
agg[act]taaa|ttta[agt]cct 113
aggg[acg]aaa|ttt[cgt]ccct 31
agggt[cgt]aa|tt[acg]accct 31
agggta[cgt]a|t[acg]taccct 32
agggtaa[cgt]|[acg]ttaccct 43

1016745
1000000
547899
"""


def _lines(hay: str) -> List[str]:
    lines = hay.split("\n")
    if lines and not lines[-1]:
        lines.pop()
    return [line[:-1] if line.endswith("\r") else line for line in lines]


def _captures(matches: Any) -> int:
    return sum(1 + sum(1 for g in m.groups() if g is not None) for m in matches)


def variants(b: Bench) -> Tuple[Dict[str, Callable[[], Any]], Any, Optional[Callable[[], None]]]:
    """(engine -> timed function, expected result, per-call setup) for one benchmark."""
    flags = (re.IGNORECASE if b.case_insensitive else 0) | (0 if b.unicode else re.ASCII)
    raw_hay = b.haystack
    hay = raw_hay.decode("utf-8" if b.unicode else "latin-1")
    del raw_hay

    def as_str(pattern: str) -> str:
        return pattern if b.unicode else pattern.encode("utf-8").decode("latin-1")

    builders: Dict[str, Callable[[str], Any]] = {
        "re": lambda p: re.compile(as_str(p), flags),
        "regex-recipes": lambda p: Regex(Raw(as_str(p)), flags=flags),
    }

    if b.model == "regex-redux":

        def redux(build: Callable[[str], Any]) -> Callable[[], Any]:
            def run() -> Tuple[str, int]:
                seq = build(r">[^\n]*\n|\n").sub("", hay)
                out = [f"{v} {sum(1 for _ in build(v).finditer(seq))}" for v in REDUX_VARIANTS]
                clen = len(seq)
                for pattern, replacement in REDUX_SUBSTS:
                    seq = build(pattern).sub(replacement, seq)
                return "\n".join(out) + f"\n\n{len(hay)}\n{clen}\n{len(seq)}\n", len(seq)

            return run

        fns = {engine: redux(build) for engine, build in builders.items()}
        return fns, (REDUX_EXPECTED, b.count), re.purge

    pattern = b.patterns[0]
    if b.model == "compile":
        for engine, build in builders.items():
            got = sum(1 for _ in build(pattern).finditer(hay))
            if got != b.count:
                raise harness.ResultMismatch(
                    f"{engine} found {got} matches, rebar expects {b.count}"
                )
        compilers = {
            "re": lambda: re.compile(as_str(pattern), flags),
            "regex-recipes": lambda: Regex(Raw(as_str(pattern)), flags=flags).compile(),
        }
        return {e: (lambda c=c: c() and None) for e, c in compilers.items()}, None, re.purge

    objects = {engine: build(pattern) for engine, build in builders.items()}
    objects["regex-recipes"].compile()  # compiled once, outside the timing, like re.compile
    lines = _lines(hay) if b.model.startswith("grep") else []
    span = (lambda m: len(m.group(0).encode("utf-8"))) if b.unicode else (lambda m: len(m.group(0)))
    makers: Dict[str, Callable[[Any], Callable[[], int]]] = {
        "count": lambda o: lambda: sum(1 for _ in o.finditer(hay)),
        "count-spans": lambda o: lambda: sum(span(m) for m in o.finditer(hay)),
        "count-captures": lambda o: lambda: _captures(o.finditer(hay)),
        "grep": lambda o: lambda: sum(1 for line in lines if o.search(line)),
        "grep-captures": lambda o: lambda: sum(_captures(o.finditer(line)) for line in lines),
    }
    return {e: makers[b.model](o) for e, o in objects.items()}, b.count, None


# ---- running and reporting --------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--filter", default="", help="regex on benchmark names, e.g. 'sherlock'")
    parser.add_argument("--list", action="store_true", help="list the benchmarks and exit")
    parser.add_argument("--quick", action="store_true", help="fewer rounds (rough numbers)")
    parser.add_argument(
        "--max-call",
        type=float,
        default=60.0,
        help="skip timing a benchmark whose single run takes longer (seconds)",
    )
    parser.add_argument("--json", type=Path, help="also write raw samples to this file")
    args = parser.parse_args()
    harness.utf8_output()

    print(f"Loading rebar {REBAR[:12]} (first run downloads about 110 MB)...", file=sys.stderr)
    benches = load(args.filter)
    if args.list:
        for b in benches:
            print(f"{b.name:<60} {b.model:<15} {len(b.haystack):>12,} bytes")
        return

    rounds, budget = (5, 6.0) if args.quick else (11, 30.0)
    print(f"# rebar {REBAR[:12]}: `re` vs regex-recipes\n")
    env = harness.print_environment()
    print(
        f"\n{len(benches)} benchmarks. Times are the median of interleaved rounds; "
        "the ratio is `re` time / regex-recipes time (above 1 means regex-recipes is "
        "faster), with a 95% bootstrap confidence interval.\n"
    )
    print("| benchmark | model | haystack | `re` | regex-recipes | ratio (95% CI) |")
    print("|---|---|---:|---:|---:|---|")

    results: List[Dict[str, Any]] = []
    for b in benches:
        started = time.perf_counter()
        try:
            fns, expected, setup = variants(b)
            if setup is not None:
                setup()
            first = time.perf_counter()
            fns["re"]()
            single = time.perf_counter() - first
            size = len(b.haystack)
            if single > args.max_call:
                print(
                    f"| {b.name} | {b.model} | {size:,} | {fmt_time(single)} | "
                    "| skipped: one run is too slow to time repeatedly |",
                    flush=True,
                )
                results.append({"name": b.name, "model": b.model, "skipped": single})
                continue
            timings: Dict[str, Timing] = measure(
                fns,
                expected=expected,
                rounds=rounds,
                min_rounds=3 if single > 2 else 5,
                budget=budget,
                setup=setup,
            )
        except harness.ResultMismatch as exc:
            print(f"| {b.name} | {b.model} | | | | WRONG RESULT: {exc} |", flush=True)
            results.append({"name": b.name, "model": b.model, "error": str(exc)})
            continue
        s = speedup(timings["re"], timings["regex-recipes"])
        print(
            f"| {b.name} | {b.model} | {size:,} | {fmt_time(timings['re'].median)} | "
            f"{fmt_time(timings['regex-recipes'].median)} | {s} |",
            flush=True,
        )
        results.append(
            {
                "name": b.name,
                "model": b.model,
                "haystack_bytes": size,
                "samples": {e: t.samples for e, t in timings.items()},
                "ratio": s.ratio,
                "ci": [s.low, s.high],
                "seconds": time.perf_counter() - started,
            }
        )

    timed = [r for r in results if "ratio" in r]
    print(f"\n## Summary ({len(timed)} benchmarks timed)\n")
    print("| model | benchmarks | geometric mean ratio | faster | same | slower |")
    print("|---|---:|---:|---:|---:|---:|")
    for model in sorted({r["model"] for r in timed}) + ["all"]:
        rows = [r for r in timed if model in ("all", r["model"])]
        verdicts = [
            ("faster" if r["ci"][0] > 1 else "slower" if r["ci"][1] < 1 else "same") for r in rows
        ]
        mean = fmt_ratio(geomean([r["ratio"] for r in rows]))
        print(
            f"| {model} | {len(rows)} | {mean} | {verdicts.count('faster')} | "
            f"{verdicts.count('same')} | {verdicts.count('slower')} |"
        )
    if args.json:
        args.json.write_text(json.dumps({"env": env, "rebar": REBAR, "results": results}, indent=1))


if __name__ == "__main__":
    main()
