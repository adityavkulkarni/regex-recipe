"""The :class:`Recipe` type and the recipe registry."""

from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from regex_recipes.core import ComponentLike, Regex

__all__ = ["Recipe", "register", "get", "names", "catalog", "categories", "search"]


class Recipe(Regex):
    """A named, documented, tested pattern for a common format.

    A recipe is a :class:`Regex`: use it to match directly, or compose it into larger
    patterns. Its ``examples`` and ``counterexamples`` are checked by the test suite.

    Recipes created by a factory accept parameters::

        recipes.password(min_length=12, symbols=True)
    """

    def __init__(
        self,
        name: str,
        *components: ComponentLike,
        title: str,
        description: str,
        category: str,
        examples: Sequence[str] = (),
        counterexamples: Sequence[str] = (),
        references: Sequence[str] = (),
        notes: Sequence[str] = (),
        flags: int = 0,
        factory: Optional[Callable[..., Recipe]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(*components, flags=flags)
        self.name = name
        self.title = title
        self.description = description
        self.category = category
        self.examples: Tuple[str, ...] = tuple(examples)
        self.counterexamples: Tuple[str, ...] = tuple(counterexamples)
        self.references: Tuple[str, ...] = tuple(references)
        self.notes: Tuple[str, ...] = tuple(notes)
        self._factory = factory
        self.params: Dict[str, Any] = dict(params or {})

    def __call__(self, **params: Any) -> Recipe:
        """Build a variant of a parameterised recipe (see :attr:`params`)."""
        if self._factory is None:
            raise TypeError(f"Recipe {self.name!r} does not take parameters")
        return self._factory(**params)

    @property
    def is_configurable(self) -> bool:
        """Whether the recipe can be called with parameters."""
        return self._factory is not None

    def is_valid(self, text: str) -> bool:
        """``True`` if the whole of ``text`` matches this recipe."""
        p = self._p0
        if p is None:
            p = self.compile()
        return p.fullmatch(text) is not None

    def supported_flavors(self) -> List[str]:
        """Flavors this recipe can be exported to."""
        from regex_recipes.export import supported_flavors

        return supported_flavors(self)

    @property
    def group_names(self) -> List[str]:
        """Names of the capturing groups, in order."""
        return list(self.compile().groupindex)

    def _describe(self) -> str:
        return f"{self.title} (recipe {self.name!r})"

    def _explain(self, out: List[str], depth: int, root: bool = False) -> None:
        if root:
            out.append("  " * depth + f"{self.title}: {self.description}")
            super()._explain(out, depth, root=True)
        else:
            out.append("  " * depth + "- " + self._describe())

    def __repr__(self) -> str:
        return f"<Recipe {self.name}: {self.build()!r}>"


_REGISTRY: Dict[str, Recipe] = {}


def register(recipe: Recipe) -> Recipe:
    """Add ``recipe`` to the catalog (names must be unique)."""
    if recipe.name in _REGISTRY:
        raise ValueError(f"A recipe named {recipe.name!r} already exists")
    _REGISTRY[recipe.name] = recipe
    return recipe


def get(name: str) -> Recipe:
    """Look up a recipe by name (case-insensitive; ``-`` and ``_`` are equivalent)."""
    key = re.sub(r"[\s-]+", "_", name.strip().lower())
    try:
        return _REGISTRY[key]
    except KeyError:
        close = [n for n in _REGISTRY if key in n or n in key]
        hint = f" Did you mean: {', '.join(close)}?" if close else ""
        raise KeyError(f"No recipe named {name!r}.{hint}") from None


def names() -> List[str]:
    """All recipe names, sorted."""
    return sorted(_REGISTRY)


def catalog() -> List[Recipe]:
    """All recipes, sorted by category then name."""
    return sorted(_REGISTRY.values(), key=lambda r: (r.category, r.name))


def categories() -> List[str]:
    """All recipe categories, sorted."""
    return sorted({r.category for r in _REGISTRY.values()})


def search(query: str) -> List[Recipe]:
    """Recipes whose name, title, description or category mentions ``query``."""
    q = query.lower()
    return [
        r
        for r in catalog()
        if q in r.name or q in r.title.lower() or q in r.description.lower() or q in r.category
    ]
