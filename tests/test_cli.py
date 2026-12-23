"""Tests for the regex-recipes command-line interface."""

from __future__ import annotations

import io
import json
import re
import subprocess
import sys

import pytest

from regex_recipes.cli import main


def run(capsys, *argv, stdin=None, monkeypatch=None):
    if stdin is not None:
        monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))
    code = main(list(argv))
    out, err = capsys.readouterr()
    return code, out, err


def test_no_args_prints_help(capsys):
    code, out, _ = run(capsys)
    assert code == 0 and "COMMAND" in out


def test_list(capsys):
    code, out, _ = run(capsys, "list")
    assert code == 0 and "email" in out and "INTERNET" in out


def test_list_filters_and_json(capsys):
    code, out, _ = run(capsys, "list", "--category", "date", "--json")
    names = {item["name"] for item in json.loads(out)}
    assert code == 0 and "iso_date" in names and "email" not in names
    code, out, _ = run(capsys, "list", "zzzz-nothing")
    assert code == 1


def test_show_bare_pattern_for_piping(capsys):
    code, out, _ = run(capsys, "show", "uuid", "--flavor", "js")
    assert code == 0
    assert out.strip().startswith("/[0-9a-fA-F]{8}-")


def test_show_full(capsys):
    code, out, _ = run(capsys, "show", "semver", "--explain")
    assert code == 0
    assert 'captured as "major": a number without leading zeros' in out
    assert "Works in: python, javascript" in out


def test_show_code_and_json(capsys):
    code, out, _ = run(capsys, "show", "ipv4", "--code", "--flavor", "rust")
    assert code == 0 and 'Regex::new(r"' in out
    code, out, _ = run(capsys, "show", "semver", "--json")
    data = json.loads(out)
    assert data["groups"] == ["major", "minor", "patch", "prerelease", "buildmetadata"]


def test_show_unsupported_flavor_feature(capsys):
    with pytest.raises(SystemExit, match="not supported by Go"):
        main(["show", "password", "--flavor", "go"])


def test_unknown_recipe(capsys):
    with pytest.raises(SystemExit, match="No recipe named"):
        main(["show", "nope"])


def test_test_command_exit_codes(capsys, monkeypatch):
    code, out, _ = run(capsys, "test", "ipv4", "10.0.0.1", "8.8.8.8")
    assert code == 0 and out.count("match   ") == 2
    code, out, _ = run(capsys, "test", "ipv4", "10.0.0.1", "300.0.0.1")
    assert code == 1 and "no match  300.0.0.1" in out
    code, out, _ = run(capsys, "test", "email", stdin="a@b.co\nbad\n", monkeypatch=monkeypatch)
    assert code == 1 and "match     a@b.co" in out
    code, _, _ = run(capsys, "test", "ipv4", "--search", "ip is 10.0.0.1")
    assert code == 0


def test_grep(capsys, monkeypatch, tmp_path):
    log = tmp_path / "app.log"
    log.write_text("from 10.0.0.7 ok\nnothing\nto 192.168.1.20 and 10.0.0.8\n", encoding="utf-8")
    code, out, _ = run(capsys, "grep", "ipv4", str(log), "-o", "-n")
    assert code == 0 and out.splitlines() == ["1:10.0.0.7", "3:192.168.1.20", "3:10.0.0.8"]
    code, out, _ = run(capsys, "grep", "ipv4", str(log), "-c")
    assert out.strip() == "2"
    code, out, _ = run(capsys, "grep", "email", stdin="no emails\n", monkeypatch=monkeypatch)
    assert code == 1 and out == ""


def test_range(capsys):
    code, out, _ = run(capsys, "range", "1", "12", "--width", "2")
    assert code == 0
    rx = re.compile(out.strip())
    assert rx.fullmatch("07") and not rx.fullmatch("7") and not rx.fullmatch("13")
    with pytest.raises(SystemExit, match="lo must be <= hi"):
        main(["range", "5", "1"])


def test_words(capsys, tmp_path):
    code, out, _ = run(capsys, "words", "cat", "car", "category", "-b")
    assert code == 0
    rx = re.compile(out.strip())
    assert rx.findall("a category of cats, car") == ["category", "car"]
    words = tmp_path / "w.txt"
    words.write_text("alpha\nbeta\n\n", encoding="utf-8")
    code, out, _ = run(capsys, "words", "--file", str(words), "-f", "js")
    assert out.strip() == "/(?:alpha|beta)/"
    with pytest.raises(SystemExit):
        main(["words"])


def test_flavors(capsys):
    code, out, _ = run(capsys, "flavors")
    assert code == 0 and "javascript" in out and "RE2" in out


def test_module_entry_point():
    proc = subprocess.run(
        [sys.executable, "-m", "regex_recipes", "show", "hex_color", "-f", "go"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.stdout.strip() == "#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})"
