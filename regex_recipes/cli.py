"""Command-line interface: ``regex-recipes`` (or ``python -m regex_recipes``).

Examples::

    regex-recipes list
    regex-recipes show email --flavor js
    regex-recipes show semver --code --flavor go
    regex-recipes test ipv4 192.168.0.1 300.1.1.1
    regex-recipes grep ipv4 access.log -o
    cat app.log | regex-recipes grep email -c
    regex-recipes range 0 255 --flavor java
    regex-recipes words apple banana cherry --flavor js
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import textwrap
from typing import IO, Iterable, List, Optional, Sequence, Tuple

from regex_recipes import __version__
from regex_recipes.core import OneOf, Regex
from regex_recipes.flavors import FLAVORS, UnsupportedFeatureError, get_flavor
from regex_recipes.numeric import NumberRange
from regex_recipes.recipes import Recipe, catalog, categories, get, search

__all__ = ["main"]


def _print(text: str = "", file: Optional[IO[str]] = None) -> None:
    print(text, file=file or sys.stdout)


def _recipe_or_exit(name: str) -> Recipe:
    try:
        return get(name)
    except KeyError as exc:
        raise SystemExit(f"error: {exc.args[0]}  (see: regex-recipes list)") from None


def _render(rx: Regex, flavor: str, code: bool) -> str:
    try:
        return rx.to_code(flavor) if code else rx.to(flavor)
    except UnsupportedFeatureError as exc:
        raise SystemExit(f"error: {exc}") from None


# --------------------------------------------------------------------------------------
# Subcommands
# --------------------------------------------------------------------------------------


def cmd_list(args: argparse.Namespace) -> int:
    items = search(args.search) if args.search else catalog()
    if args.category:
        wanted = args.category.lower()
        items = [r for r in items if r.category.lower().startswith(wanted)]
    if args.json:
        _print(
            json.dumps(
                [{"name": r.name, "title": r.title, "category": r.category} for r in items],
                indent=2,
            )
        )
        return 0
    if not items:
        _print("No recipes found. Categories: " + ", ".join(categories()))
        return 1
    current = None
    width = max(len(r.name) for r in items)
    for r in items:
        if r.category != current:
            current = r.category
            _print(("\n" if r is not items[0] else "") + current.upper())
        _print(f"  {r.name.ljust(width)}  {r.title}")
    _print(f"\n{len(items)} recipes. Details: regex-recipes show NAME")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    recipe = _recipe_or_exit(args.name)
    if args.json:
        data = {
            "name": recipe.name,
            "title": recipe.title,
            "category": recipe.category,
            "description": recipe.description,
            "pattern": recipe.to(args.flavor) if args.flavor else recipe.pattern,
            "flavor": get_flavor(args.flavor or "python").key,
            "groups": recipe.group_names,
            "flavors": recipe.supported_flavors(),
            "examples": list(recipe.examples),
            "counterexamples": list(recipe.counterexamples),
            "references": list(recipe.references),
            "notes": list(recipe.notes),
        }
        _print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0
    if args.flavor and not (args.code or args.explain):
        _print(_render(recipe, args.flavor, code=False))  # bare pattern: easy to pipe
        return 0
    flavor = args.flavor or "python"
    _print(f"{recipe.title}  [{recipe.name}, {recipe.category}]")
    _print(textwrap.fill(recipe.description, 88))
    _print()
    if args.code:
        _print(_render(recipe, flavor, code=True))
    else:
        _print(f"{get_flavor(flavor).name}:")
        _print("  " + _render(recipe, flavor, code=False))
    if args.explain:
        _print("\nExplained:")
        _print(textwrap.indent("\n".join(recipe.explain().splitlines()[1:]), "  "))
    if recipe.group_names:
        _print("\nGroups: " + ", ".join(recipe.group_names))
    _print("\nMatches:       " + ", ".join(recipe.examples[:5]))
    _print("Doesn't match: " + ", ".join(repr(x) for x in recipe.counterexamples[:5]))
    _print("Works in: " + ", ".join(recipe.supported_flavors()))
    for note in recipe.notes:
        _print(textwrap.fill(note, 88, initial_indent="Note: ", subsequent_indent="      "))
    for ref in recipe.references:
        _print(f"See: {ref}")
    return 0


def cmd_test(args: argparse.Namespace) -> int:
    recipe = _recipe_or_exit(args.name)
    texts: List[str] = list(args.text) or [line.rstrip("\r\n") for line in sys.stdin]
    flags = re.IGNORECASE if args.ignore_case else 0
    fullmatch = recipe.compile(flags).fullmatch
    check = (lambda text: recipe.search(text, flags)) if args.search else fullmatch
    failures = 0
    for text in texts:
        ok = check(text) is not None
        failures += not ok
        _print(f"{'match   ' if ok else 'no match'}  {text}")
    return 1 if failures else 0


def _iter_inputs(paths: Sequence[str]) -> Iterable[Tuple[str, IO[str]]]:
    if not paths:
        yield "(stdin)", sys.stdin
        return
    for path in paths:
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                yield path, handle
        except OSError as exc:
            _print(f"regex-recipes: {path}: {exc.strerror}", file=sys.stderr)


def cmd_grep(args: argparse.Namespace) -> int:
    recipe = _recipe_or_exit(args.name)
    flags = re.IGNORECASE if args.ignore_case else 0
    show_names = args.with_filename or len(args.files) > 1
    total = 0
    for name, handle in _iter_inputs(args.files):
        count = 0
        for number, line in enumerate(handle, 1):
            line = line.rstrip("\r\n")
            prefix = (f"{name}:" if show_names else "") + (f"{number}:" if args.line_number else "")
            if args.only_matching:
                for match in recipe.finditer(line, flags):
                    count += 1
                    if not args.count:
                        _print(prefix + match.group(0))
            elif recipe.search(line, flags):
                count += 1
                if not args.count:
                    _print(prefix + line)
        if args.count:
            _print((f"{name}:" if show_names else "") + str(count))
        total += count
    return 0 if total else 1


def cmd_range(args: argparse.Namespace) -> int:
    try:
        rx = Regex(NumberRange(args.lo, args.hi, width=args.width))
    except (ValueError, TypeError) as exc:
        raise SystemExit(f"error: {exc}") from None
    _print(_render(rx, args.flavor, code=args.code))
    return 0


def cmd_words(args: argparse.Namespace) -> int:
    words: List[str] = list(args.words)
    if args.file:
        with open(args.file, encoding="utf-8") as handle:
            words.extend(line.strip() for line in handle if line.strip())
    if not words:
        raise SystemExit("error: give some words, or --file with one word per line")
    rx = Regex(OneOf(words, optimize=not args.no_trie))
    if args.whole_words:
        from regex_recipes.core import WordBoundary

        rx = Regex(WordBoundary(), rx, WordBoundary())
    if args.ignore_case:
        rx = rx.ignore_case()
    _print(_render(rx, args.flavor, code=args.code))
    return 0


def cmd_flavors(args: argparse.Namespace) -> int:
    for flavor in FLAVORS.values():
        aliases = ", ".join(flavor.aliases)
        _print(f"{flavor.key:<11} {flavor.name}" + (f"  (also: {aliases})" if aliases else ""))
        for note in flavor.notes:
            _print(f"{'':<12}- {note}")
    return 0


# --------------------------------------------------------------------------------------
# Parser
# --------------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="regex-recipes",
        description=(
            "Tested, ready-made regular expressions: browse them, test text against them,\n"
            "grep files with them, and export them to JavaScript, Go, Java, .NET, PCRE,\n"
            "Rust or Python."
        ),
        epilog=(
            "examples:\n"
            "  regex-recipes list date\n"
            "  regex-recipes show email --flavor js\n"
            "  regex-recipes test ipv4 192.168.0.1 300.1.1.1\n"
            "  regex-recipes grep ipv4 access.log --only-matching\n"
            "  regex-recipes range 0 255 --flavor java\n"
            "\n"
            "Run 'regex-recipes COMMAND --help' for a command's options."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"regex-recipes {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    flavor_help = "regex flavor: " + ", ".join(FLAVORS) + " (or aliases such as js, c#, php)"

    p = sub.add_parser("list", help="list recipes")
    p.add_argument("search", nargs="?", help="only recipes mentioning this word")
    p.add_argument("-c", "--category", help="only this category")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", help="show a recipe's pattern, explanation and examples")
    p.add_argument("name")
    p.add_argument("-f", "--flavor", help=flavor_help)
    p.add_argument("--code", action="store_true", help="print a copy-paste code snippet")
    p.add_argument("-e", "--explain", action="store_true", help="explain in plain English")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("test", help="check whole strings against a recipe (exit 1 if any fail)")
    p.add_argument("name")
    p.add_argument("text", nargs="*", help="strings to test (default: one per line on stdin)")
    p.add_argument(
        "-s", "--search", action="store_true", help="match anywhere, not the whole string"
    )
    p.add_argument("-i", "--ignore-case", action="store_true")
    p.set_defaults(func=cmd_test)

    p = sub.add_parser("grep", help="print lines (or matches) containing a recipe")
    p.add_argument("name")
    p.add_argument("files", nargs="*", help="files to search (default: stdin)")
    p.add_argument("-o", "--only-matching", action="store_true", help="print each match")
    p.add_argument(
        "-c", "--count", action="store_true", help="print how many lines match (with -o: matches)"
    )
    p.add_argument("-n", "--line-number", action="store_true")
    p.add_argument("-H", "--with-filename", action="store_true")
    p.add_argument("-i", "--ignore-case", action="store_true")
    p.set_defaults(func=cmd_grep)

    p = sub.add_parser("range", help="generate a regex for the integers LO..HI")
    p.add_argument("lo", type=int)
    p.add_argument("hi", type=int)
    p.add_argument("-w", "--width", type=int, help="zero-pad to this many digits")
    p.add_argument("-f", "--flavor", default="python", help=flavor_help)
    p.add_argument("--code", action="store_true", help="print a copy-paste code snippet")
    p.set_defaults(func=cmd_range)

    p = sub.add_parser("words", help="generate an optimized regex matching any of the words")
    p.add_argument("words", nargs="*")
    p.add_argument("--file", help="read words from a file, one per line")
    p.add_argument("-b", "--whole-words", action="store_true", help="add word boundaries")
    p.add_argument("-i", "--ignore-case", action="store_true")
    p.add_argument("--no-trie", action="store_true", help="plain alternation instead of a trie")
    p.add_argument("-f", "--flavor", default="python", help=flavor_help)
    p.add_argument("--code", action="store_true", help="print a copy-paste code snippet")
    p.set_defaults(func=cmd_words)

    p = sub.add_parser("flavors", help="list supported regex flavors")
    p.set_defaults(func=cmd_flavors)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Entry point for the ``regex-recipes`` command."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(errors="backslashreplace")
    parser = build_parser()
    args, extras = parser.parse_known_args(argv)
    # argparse cannot interleave options with a trailing list of positionals, so
    # `test ipv4 --search "some text"` leaves "some text" over; attach it where it belongs.
    target = {"test": "text", "grep": "files", "words": "words"}.get(args.command or "")
    if extras:
        if target is None or any(e.startswith("-") and e != "-" for e in extras):
            parser.error("unrecognized arguments: " + " ".join(extras))
        getattr(args, target).extend(extras)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    try:
        code: int = args.func(args)
    except ValueError as exc:
        raise SystemExit(f"error: {exc}") from None
    except BrokenPipeError:  # e.g. piping into `head`
        return 0
    return code


if __name__ == "__main__":
    sys.exit(main())
