# Contributing

Thanks for helping. The most useful contributions are:

- **New recipes.** These are patterns many people need and get wrong.
- **Counterexamples** that existing recipes wrongly accept.
- **Bug reports**, especially when an exported pattern behaves differently in another language.

You don't need to write code to help. A [recipe request](https://github.com/adityavkulkarni/regex-recipes/issues/new?template=recipe_request.yml) with good examples is often all that's needed.

## Set up

```console
git clone https://github.com/adityavkulkarni/regex-recipes.git
cd regex-recipes
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

The library has no runtime dependencies and supports Python 3.9 and newer. Please keep both of those true.

## Add a recipe

Recipes live in `regex_recipes/recipes/`, one module per category. A recipe is a pattern plus what a reader needs to trust it:

```python
hex_color = register(
    Recipe(
        "hex_color",
        "#",
        OneOf(_hex.times(8), _hex.times(6), _hex.times(4), _hex.times(3)),
        title="Hex color",
        description="A CSS hex color: #rgb, #rgba, #rrggbb or #rrggbbaa.",
        category=CATEGORY,
        examples=["#fff", "#FF5733", "#ffff", "#11223344", "#a1B2c3"],
        counterexamples=["#ff", "#fffff", "fff", "#ggg", "#1234567", "#"],
        references=["https://www.w3.org/TR/css-color-4/#hex-notation"],
    )
)
```

Then:

1. **Export it** from `regex_recipes/recipes/__init__.py`.
2. **Regenerate the catalog** with `python scripts/gen_recipes_md.py`. This rewrites RECIPES.md and the recipe list in README.md.
3. **Run the tests** with `pytest`. Every recipe is checked automatically:
   - all its examples match, and none of its counterexamples do;
   - each example is found whole inside surrounding text (except for `password`, where any character is allowed);
   - it exports to every flavor, or raises a clear error for flavors that can't express it;
   - its explanation renders;
   - it finishes quickly on long, hostile input.

What makes a good recipe:

- **Cite the definition.** Use an RFC, standard or official spec in `references` when one exists. Say in `notes` where the recipe deliberately differs from it.
- **Prefer near-miss counterexamples.** An out-of-range number, a missing part, or a wrong separator teaches more than random junk.
- **Use portable building blocks.** Prefer `AsciiDigit()` (`[0-9]`) to `Digit()` (`\d`). `\d` matches non-ASCII digits in Python and .NET but not in JavaScript.
- **Avoid lookarounds** unless the recipe needs them. Go and Rust don't support them.
- **Avoid nested quantifiers** such as `(a+)+`. They can backtrack catastrophically.
- **Compare against an authority.** If Python can already parse the format (`ipaddress`, `uuid`, `json`, `datetime`), add a Hypothesis test in `tests/test_recipes.py` that compares the recipe with it.
- **Choose search boundaries.** Recipes made of digits, such as dates or version numbers, should pass `boundary=AsciiDigit()`. Then `v1.2.3` and `2024-01-01T10:30` are still found when searching.

## Check exports in other engines

`tests/test_engines.py` runs every exported pattern in the real JavaScript, Go, Java, PHP (PCRE) and .NET engines and compares the results with Python. It uses whichever of `node`, `go`, `java`, `php` and `dotnet` are installed. CI runs all of them, so you don't need every runtime locally. The JavaScript checks need Node.js 23 or newer.

## Before you open a pull request

```console
ruff format regex_recipes tests benchmarks scripts examples
ruff check regex_recipes tests benchmarks scripts examples
mypy
pytest
```

The examples in the README and in docstrings run as tests too. If you change behavior they show, update them. README.md is also the project's PyPI page, so link to files with full GitHub URLs rather than relative paths.

## Releasing (maintainers)

1. Update `__version__` in `regex_recipes/__init__.py` and add a section to `CHANGELOG.md`.
2. Publish a GitHub release tagged `vX.Y.Z`. The release workflow tests, builds and uploads to PyPI through trusted publishing.
