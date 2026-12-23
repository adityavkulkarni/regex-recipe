"""The :class:`Recipe` type and the recipe registry."""

from __future__ import annotations

import re
from typing import (
    Any,
    Callable,
    Dict,
    Iterator,
    List,
    Match,
    Optional,
    Pattern,
    Sequence,
    Tuple,
    Union,
)

from regex_recipes import _scan
from regex_recipes.core import (
    Component,
    ComponentLike,
    Regex,
    Standalone,
    coerce,
    standalone_matches,
)

#: How a recipe searches text: (needle, body + end check, start check or None).
_Plan = Tuple[Optional[str], _scan.Plan, Optional[Pattern[str]]]

__all__ = ["Recipe", "register", "get", "names", "catalog", "categories", "search"]


class Recipe(Regex):
    """A named, documented, tested pattern for a common format.

    A recipe is a :class:`Regex`: use it to match directly, or compose it into larger
    patterns. Its ``examples`` and ``counterexamples`` are checked by the test suite.

    Recipes created by a factory accept parameters::

        recipes.password(min_length=12, symbol=True)

    When searching text (:meth:`search`, :meth:`findall`, :meth:`extract`, :meth:`sub`
    and friends) a recipe only finds standalone matches: ``recipes.ipv4`` finds nothing
    in ``"300.1.1.1"`` rather than ``"0.1.1.1"``. :meth:`standalone` returns that
    search pattern; :attr:`pattern`, :meth:`to` and :meth:`compile` give the bare one.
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
        boundary: Optional[ComponentLike] = None,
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
        #: Characters a match may not be glued to when searching (default: word chars).
        self.boundary: Optional[Component] = coerce(boundary) if boundary is not None else None
        self._plan0: Optional[_Plan] = None  # search plan for the default flags

    def _after_copy(self) -> None:
        super()._after_copy()
        self.__dict__.pop("_standalone_cache", None)
        self.__dict__.pop("_plan_cache", None)
        self._plan0 = None

    # -- searching text: standalone matches only --------------------------------------

    def standalone(self, boundary: Optional[ComponentLike] = None) -> Regex:  # type: ignore[override]
        """The pattern used to search text: matches glued to a longer word or number are
        skipped. Export it with ``.to(flavor)`` (needs lookbehind: not Go or Rust)."""
        if boundary is not None:
            return Regex(Standalone(Regex(*self._parts), boundary=boundary), flags=self.flags)
        rx: Optional[Regex] = self.__dict__.get("_standalone_cache")
        if rx is None:
            rx = Regex(Standalone(Regex(*self._parts), boundary=self.boundary), flags=self.flags)
            self.__dict__["_standalone_cache"] = rx
        return rx

    def _plan(self, flags: int) -> _Plan:
        """``(needle, body, start check)`` for searching text, cached per flag set."""
        cache: Dict[int, _Plan] = self.__dict__.setdefault("_plan_cache", {})
        plan = cache.get(flags)
        if plan is None:
            guard = Standalone(Regex(*self._parts), boundary=self.boundary)
            body, start = guard._python_finder(self.flags | flags)
            plan = cache[flags] = (self._needle(flags), _scan.Plan(body), start)
        if not flags:
            self._plan0 = plan
        return plan

    def match(self, string: str, flags: int = 0) -> Optional[Match[str]]:
        """A standalone match at the start of ``string``."""
        plan = self._plan0
        if plan is None or flags:
            plan = self._plan(flags)
        needle, body, _ = plan  # the needle only on short strings: match() may stop early
        if needle is not None and len(string) <= _scan.SHORT and needle not in string:
            return None
        return body.pattern.match(string)  # nothing precedes position 0: no start check

    def search(self, string: str, flags: int = 0) -> Optional[Match[str]]:
        """The first standalone match in ``string``."""
        plan = self._plan0
        if plan is None or flags:
            plan = self._plan(flags)
        needle, body, start = plan
        if needle is not None and needle not in string:
            return None
        m = body.search_from(string)
        if start is None:
            return m
        while m is not None and m.start() and start.match(string, m.start()) is None:
            m = body.search_from(string, m.start() + 1)
        return m

    def test(self, string: str, flags: int = 0) -> bool:
        """``True`` if ``string`` contains a standalone match."""
        return self.search(string, flags) is not None

    def finditer(self, string: str, flags: int = 0) -> Iterator[Match[str]]:
        """Iterate over standalone matches."""
        plan = self._plan0 if self._plan0 is not None and not flags else self._plan(flags)
        needle, body, start = plan
        if needle is not None and needle not in string:
            return iter(())
        return standalone_matches(body, start, string)

    def findall(self, string: str, flags: int = 0) -> List[Any]:
        """Like :func:`re.findall`, standalone matches only."""
        plan = self._plan0 if self._plan0 is not None and not flags else self._plan(flags)
        needle, body, start = plan
        if needle is not None and needle not in string:
            return []
        found = standalone_matches(body, start, string)
        if body.pattern.groups == 0:
            return [m.group(0) for m in found]
        if body.pattern.groups == 1:
            return [m.groups("")[0] for m in found]
        return [m.groups("") for m in found]

    def extract(self, string: str, flags: int = 0) -> List[str]:
        """Every standalone match in ``string``, as strings."""
        plan = self._plan0 if self._plan0 is not None and not flags else self._plan(flags)
        needle, body, start = plan
        if needle is not None and needle not in string:
            return []
        return [m.group(0) for m in standalone_matches(body, start, string)]

    def subn(
        self,
        repl: Union[str, Callable[[Match[str]], str]],
        string: str,
        count: int = 0,
        flags: int = 0,
    ) -> Tuple[str, int]:
        """Replace standalone matches; return ``(new_string, count)``."""
        if callable(repl):
            expand = repl
        elif "\\" in repl:
            template = repl
            expand = lambda m: m.expand(template)  # noqa: E731
        else:
            literal = repl
            expand = lambda m: literal  # noqa: E731
        out: List[str] = []
        last = n = 0
        for m in self.finditer(string, flags):
            out.append(string[last : m.start()])
            out.append(expand(m))
            last = m.end()
            n += 1
            if n == count:
                break
        out.append(string[last:])
        return "".join(out), n

    def sub(
        self,
        repl: Union[str, Callable[[Match[str]], str]],
        string: str,
        count: int = 0,
        flags: int = 0,
    ) -> str:
        """Replace standalone matches with ``repl`` (a template like ``r"<\\1>"`` or a
        function of the match)."""
        return self.subn(repl, string, count, flags)[0]

    def split(self, string: str, maxsplit: int = 0, flags: int = 0) -> List[Any]:
        """Split ``string`` around standalone matches (groups are kept, like re.split)."""
        out: List[Any] = []
        last = n = 0
        for m in self.finditer(string, flags):
            if n == maxsplit and maxsplit:
                break
            out.append(string[last : m.start()])
            out.extend(m.groups())
            last = m.end()
            n += 1
        out.append(string[last:])
        return out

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

#: Display order of categories (most commonly needed first); others sort after, by name.
CATEGORY_ORDER = (
    "internet",
    "developer",
    "date & time",
    "numbers",
    "personal & finance",
    "text",
    "geo",
    "security",
)


def _category_key(category: str) -> Tuple[int, str]:
    try:
        return (CATEGORY_ORDER.index(category), category)
    except ValueError:
        return (len(CATEGORY_ORDER), category)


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
    """All recipes, sorted by category (most common first) then name."""
    return sorted(_REGISTRY.values(), key=lambda r: (_category_key(r.category), r.name))


def categories() -> List[str]:
    """All recipe categories, most commonly needed first."""
    return sorted({r.category for r in _REGISTRY.values()}, key=_category_key)


def search(query: str) -> List[Recipe]:
    """Recipes whose name, title, description or category mentions ``query``."""
    q = query.lower()
    return [
        r
        for r in catalog()
        if q in r.name or q in r.title.lower() or q in r.description.lower() or q in r.category
    ]
