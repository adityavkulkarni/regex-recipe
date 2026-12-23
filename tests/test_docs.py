"""Keep the documentation honest: README examples and RECIPES.md are tested."""

from __future__ import annotations

import doctest
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from regex_recipes import recipes
from regex_recipes.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_readme_python_examples():
    """Every >>> example in the README must produce exactly the output shown."""
    result = doctest.testfile(
        str(ROOT / "README.md"),
        module_relative=False,
        # NORMALIZE_WHITESPACE lets an example omit a blank line inside printed output,
        # which doctest would otherwise make the README show as <BLANKLINE>.
        optionflags=doctest.ELLIPSIS | doctest.NORMALIZE_WHITESPACE,
        raise_on_error=False,
    )
    assert result.attempted > 20
    assert result.failed == 0


def _console_examples(text: str):
    """(command, expected_output_lines) for console blocks that show output."""
    for block in re.findall(r"```console\n(.*?)```", text, flags=re.S):
        lines = block.splitlines()
        i = 0
        while i < len(lines):
            line = lines[i]
            if line.startswith("$ regex-recipes "):
                command = line[2:].split("  #")[0].strip()
                output = []
                i += 1
                while i < len(lines) and not lines[i].startswith("$ "):
                    output.append(lines[i])
                    i += 1
                if output:
                    yield command, output
            else:
                i += 1


EXAMPLES = list(_console_examples((ROOT / "README.md").read_text(encoding="utf-8")))


def test_readme_has_console_examples():
    assert len(EXAMPLES) >= 3


@pytest.mark.parametrize(("command", "expected"), EXAMPLES, ids=[c for c, _ in EXAMPLES])
def test_readme_cli_examples(command, expected, capsys):
    argv = shlex.split(command)[1:]
    main(argv)
    assert capsys.readouterr().out.splitlines() == expected


def test_recipes_md_is_up_to_date():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "gen_recipes_md.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_tour_example_runs():
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.run(
        [sys.executable, str(ROOT / "examples" / "tour.py")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )
    assert proc.returncode == 0, proc.stderr


def test_readme_recipe_count_is_current():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"**{len(recipes.names())} ready-made recipes**" in readme


def test_docs_link_to_github_not_relative_paths():
    """README.md is also the PyPI page, where relative links such as RECIPES.md break."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    links = re.findall(r"\]\(([^)]+)\)", readme)
    relative = [link for link in links if not link.startswith(("https://", "http://"))]
    assert not relative, relative


def _package_modules():
    import pkgutil

    import regex_recipes

    names = ["regex_recipes"]
    for info in pkgutil.walk_packages(regex_recipes.__path__, prefix="regex_recipes."):
        if not info.name.endswith("__main__"):
            names.append(info.name)
    return names


@pytest.mark.parametrize("name", _package_modules())
def test_docstring_examples(name):
    import importlib

    result = doctest.testmod(importlib.import_module(name), optionflags=doctest.ELLIPSIS)
    assert result.failed == 0
