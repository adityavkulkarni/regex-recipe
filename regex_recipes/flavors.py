"""Regex flavors (dialects) that a pattern can be exported to.

Every component knows how to render itself for each flavor below. When a
pattern uses a feature a flavor cannot express (for example lookbehind in Go),
rendering raises :class:`UnsupportedFeatureError` instead of silently producing
a pattern that means something else.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Tuple, Union

__all__ = ["Flavor", "UnsupportedFeatureError", "FLAVORS", "PYTHON", "get_flavor"]


class UnsupportedFeatureError(ValueError):
    """A pattern uses a feature that the target regex flavor does not support."""


_COMMON_FLAGS: Tuple[Tuple[int, str], ...] = (
    (re.IGNORECASE, "i"),
    (re.MULTILINE, "m"),
    (re.DOTALL, "s"),
)


@dataclass(frozen=True)
class Flavor:
    """Syntax and capabilities of one regex dialect."""

    key: str
    name: str
    aliases: Tuple[str, ...] = ()
    named_group_open: str = "(?<{name}>"
    named_backref: Union[str, None] = r"\k<{name}>"
    numbered_backrefs: bool = True
    lookahead: bool = True
    lookbehind: bool = True
    atomic_groups: bool = True
    scoped_flags: bool = True
    inline_global_flags: bool = True
    start_of_string: str = r"\A"
    end_of_string: str = r"\z"
    flag_letters: Tuple[Tuple[int, str], ...] = _COMMON_FLAGS
    group_name_rule: Union[str, None] = r"[A-Za-z_][A-Za-z0-9_]*"
    group_name_hint: str = "Use ASCII letters, digits and underscores, not starting with a digit."
    notes: Tuple[str, ...] = ()

    def check_group_name(self, name: str) -> None:
        """Raise :class:`UnsupportedFeatureError` if ``name`` is not a legal group name."""
        if self.group_name_rule is not None and not re.fullmatch(self.group_name_rule, name):
            raise self.unsupported(f"The group name {name!r}", self.group_name_hint)

    def flag_string(self, flags: int) -> str:
        """Return the flag letters (e.g. ``"im"``) this flavor uses for ``flags``."""
        return "".join(letter for bit, letter in self.flag_letters if flags & bit)

    def unsupported(self, feature: str, hint: str = "") -> UnsupportedFeatureError:
        """Build the error raised when ``feature`` cannot be expressed in this flavor."""
        message = f"{feature} is not supported by {self.name}"
        if hint:
            message = f"{message}. {hint}"
        return UnsupportedFeatureError(message)

    def __str__(self) -> str:
        return self.name


PYTHON = Flavor(
    key="python",
    name="Python (re)",
    aliases=("py", "re"),
    named_group_open="(?P<{name}>",
    named_backref="(?P={name})",
    end_of_string=r"\Z",
    flag_letters=_COMMON_FLAGS + ((re.ASCII, "a"), (re.VERBOSE, "x")),
    group_name_rule=None,
    notes=(
        r"\d, \w and \s are Unicode-aware by default; add the ASCII flag for [0-9]-style matching.",
        "Atomic groups need Python 3.11 or newer.",
    ),
)

JAVASCRIPT = Flavor(
    key="javascript",
    name="JavaScript (ECMAScript)",
    aliases=("js", "typescript", "ts", "ecmascript", "node"),
    atomic_groups=False,
    inline_global_flags=False,
    start_of_string=r"(?<![\s\S])",
    end_of_string=r"(?![\s\S])",
    notes=(
        r"\d, \w and \b are ASCII-only in JavaScript.",
        "Scoped flags such as (?i:...) need an ES2025 engine.",
        "Exported as a /pattern/flags literal.",
    ),
)

PCRE = Flavor(
    key="pcre",
    name="PCRE (PHP, Perl, grep -P, R)",
    aliases=("pcre2", "php", "perl", "r"),
)

JAVA = Flavor(
    key="java",
    name="Java (java.util.regex)",
    aliases=("kotlin", "scala", "groovy"),
    group_name_rule=r"[A-Za-z][A-Za-z0-9]*",
    group_name_hint="Java group names allow only ASCII letters and digits (no underscores).",
    notes=(r"\d, \w and \b are ASCII-only unless UNICODE_CHARACTER_CLASS is set.",),
)

DOTNET = Flavor(
    key="dotnet",
    name=".NET (C#, F#, PowerShell)",
    aliases=("csharp", "c#", "cs", ".net", "net", "fsharp", "powershell"),
)

GO = Flavor(
    key="go",
    name="Go (regexp / RE2)",
    aliases=("golang", "re2"),
    named_group_open="(?P<{name}>",
    named_backref=None,
    numbered_backrefs=False,
    lookahead=False,
    lookbehind=False,
    atomic_groups=False,
    notes=("RE2 guarantees linear-time matching, so it has no lookarounds or backreferences.",),
)

RUST = Flavor(
    key="rust",
    name="Rust (regex crate)",
    aliases=("rs",),
    named_group_open="(?P<{name}>",
    named_backref=None,
    numbered_backrefs=False,
    lookahead=False,
    lookbehind=False,
    atomic_groups=False,
    notes=(
        "The regex crate guarantees linear-time matching, so it has no lookarounds or "
        "backreferences.",
    ),
)

#: All built-in flavors, keyed by their canonical name.
FLAVORS: Dict[str, Flavor] = {f.key: f for f in (PYTHON, JAVASCRIPT, PCRE, JAVA, DOTNET, GO, RUST)}

_LOOKUP: Dict[str, Flavor] = {}
for _flavor in FLAVORS.values():
    _LOOKUP[_flavor.key] = _flavor
    for _alias in _flavor.aliases:
        _LOOKUP[_alias] = _flavor


def get_flavor(flavor: Union[str, Flavor]) -> Flavor:
    """Resolve a flavor name or alias (case-insensitive), e.g. ``"js"`` or ``"C#"``."""
    if isinstance(flavor, Flavor):
        return flavor
    try:
        return _LOOKUP[flavor.strip().lower()]
    except KeyError:
        known = ", ".join(sorted(FLAVORS))
        raise ValueError(f"Unknown regex flavor {flavor!r}. Known flavors: {known}") from None
