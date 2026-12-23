"""Copy-paste code snippets for using a pattern in other languages."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Callable, Dict, List

from regex_recipes.flavors import Flavor

if TYPE_CHECKING:
    from regex_recipes.core import Regex

__all__ = ["code_snippet"]


def _python_literal(pattern: str) -> str:
    """The most readable valid Python string literal for ``pattern``."""
    trailing = len(pattern) - len(pattern.rstrip("\\"))
    if trailing % 2 == 0 and "\n" not in pattern and "\r" not in pattern:
        if '"' not in pattern:
            return f'r"{pattern}"'
        if "'" not in pattern:
            return f"r'{pattern}'"
    return repr(pattern)


def _c_style_literal(pattern: str) -> str:
    """A double-quoted string literal with C-style escapes (Java, C#, Go, Rust)."""
    return '"' + pattern.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _python(rx: Regex, flavor: Flavor) -> str:
    names = [
        name
        for bit, name in (
            (re.IGNORECASE, "re.IGNORECASE"),
            (re.MULTILINE, "re.MULTILINE"),
            (re.DOTALL, "re.DOTALL"),
            (re.ASCII, "re.ASCII"),
            (re.VERBOSE, "re.VERBOSE"),
        )
        if rx.flags & bit
    ]
    args = _python_literal(rx.build())
    if names:
        args += ", " + " | ".join(names)
    return f"import re\n\npattern = re.compile({args})"


def _javascript(rx: Regex, flavor: Flavor) -> str:
    return f"const pattern = {rx.to(flavor)};"


def _pcre(rx: Regex, flavor: Flavor) -> str:
    from regex_recipes.core import _Ctx, _escape_slashes

    body = _escape_slashes(rx._emit_root(_Ctx(flavor)))
    letters = flavor.flag_string(rx.flags)
    literal = "'/" + body.replace("\\", "\\\\").replace("'", "\\'") + "/" + letters + "'"
    return f"<?php\n$pattern = {literal};\npreg_match($pattern, $subject, $matches);"


def _java(rx: Regex, flavor: Flavor) -> str:
    return (
        "import java.util.regex.Pattern;\n\n"
        f"Pattern pattern = Pattern.compile({_c_style_literal(rx.to(flavor))});"
    )


def _dotnet(rx: Regex, flavor: Flavor) -> str:
    verbatim = '@"' + rx.to(flavor).replace('"', '""') + '"'
    return f"using System.Text.RegularExpressions;\n\nvar pattern = new Regex({verbatim});"


def _go(rx: Regex, flavor: Flavor) -> str:
    text = rx.to(flavor)
    literal = f"`{text}`" if "`" not in text else _c_style_literal(text)
    return f'import "regexp"\n\nvar pattern = regexp.MustCompile({literal})'


def _rust(rx: Regex, flavor: Flavor) -> str:
    text = rx.to(flavor)
    hashes = ""
    while f'"{hashes}' in text:
        hashes += "#"
    literal = f'r{hashes}"{text}"{hashes}'
    return f"use regex::Regex;\n\nlet pattern = Regex::new({literal}).unwrap();"


_SNIPPETS: Dict[str, Callable[[Regex, Flavor], str]] = {
    "python": _python,
    "javascript": _javascript,
    "pcre": _pcre,
    "java": _java,
    "dotnet": _dotnet,
    "go": _go,
    "rust": _rust,
}


def code_snippet(rx: Regex, flavor: Flavor) -> str:
    """Return a code snippet that compiles ``rx`` in ``flavor``'s host language."""
    return _SNIPPETS[flavor.key](rx, flavor)


def supported_flavors(rx: Regex) -> List[str]:
    """Names of the flavors that can express ``rx``."""
    from regex_recipes.flavors import FLAVORS, UnsupportedFeatureError

    keys: List[str] = []
    for key, flavor in FLAVORS.items():
        try:
            rx.to(flavor)
        except UnsupportedFeatureError:
            continue
        keys.append(key)
    return keys
