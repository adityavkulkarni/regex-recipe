"""Ready-made, tested patterns for common formats.

>>> from regex_recipes import recipes
>>> recipes.email.is_valid("ada@example.com")
True
>>> recipes.get("ipv4").extract("from 10.0.0.1 to 10.0.0.2")
['10.0.0.1', '10.0.0.2']
"""

from regex_recipes.recipes._recipe import (
    Recipe,
    catalog,
    categories,
    get,
    names,
    register,
    search,
)

__all__ = ["Recipe", "catalog", "categories", "get", "names", "register", "search"]
