"""Ready-made, tested patterns for common formats.

>>> from regex_recipes import recipes
>>> recipes.email.is_valid("ada@example.com")
True
>>> recipes.ipv4.extract("from 10.0.0.1 to 10.0.0.2")
['10.0.0.1', '10.0.0.2']
>>> recipes.semver.fullmatch("1.4.2-rc.1").group("prerelease")
'rc.1'

Browse with :func:`names`, :func:`catalog`, :func:`categories` and :func:`search`, or
look one up by name with :func:`get`. Every recipe is a :class:`~regex_recipes.Regex`,
so it can be composed into bigger patterns, explained and exported to other flavors.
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
from regex_recipes.recipes.dates import (
    iso_date,
    iso_datetime,
    rfc3339,
    time_12h,
    time_24h,
    us_date,
)
from regex_recipes.recipes.developer import (
    base64,
    git_sha,
    hex_color,
    identifier,
    jwt,
    md5,
    semver,
    sha1,
    sha256,
    sha512,
    uuid,
)
from regex_recipes.recipes.internet import (
    domain,
    email,
    ipv4,
    ipv4_cidr,
    ipv6,
    ipv6_cidr,
    mac_address,
    port,
    slug,
    url,
)
from regex_recipes.recipes.numbers import (
    binary_number,
    decimal_number,
    float_number,
    hex_number,
    integer,
    json_number,
    number_with_commas,
    percentage,
    usd_amount,
)
from regex_recipes.recipes.personal import (
    ca_postal_code,
    credit_card,
    iban,
    india_pin_code,
    phone_e164,
    uk_postcode,
    us_phone,
    us_ssn,
    us_zip,
)
from regex_recipes.recipes.text import (
    double_quoted_string,
    hashtag,
    lat_long,
    latitude,
    longitude,
    password,
    single_quoted_string,
)

__all__ = [
    "Recipe",
    "catalog",
    "categories",
    "get",
    "names",
    "register",
    "search",
    # internet
    "email",
    "domain",
    "url",
    "ipv4",
    "ipv6",
    "ipv4_cidr",
    "ipv6_cidr",
    "mac_address",
    "port",
    "slug",
    # developer
    "uuid",
    "semver",
    "jwt",
    "base64",
    "hex_color",
    "identifier",
    "md5",
    "sha1",
    "sha256",
    "sha512",
    "git_sha",
    # date & time
    "iso_date",
    "time_24h",
    "time_12h",
    "iso_datetime",
    "rfc3339",
    "us_date",
    # numbers
    "integer",
    "decimal_number",
    "float_number",
    "json_number",
    "number_with_commas",
    "percentage",
    "hex_number",
    "binary_number",
    "usd_amount",
    # personal & finance
    "phone_e164",
    "us_phone",
    "us_zip",
    "uk_postcode",
    "ca_postal_code",
    "india_pin_code",
    "us_ssn",
    "credit_card",
    "iban",
    # text, geo, security
    "double_quoted_string",
    "single_quoted_string",
    "hashtag",
    "latitude",
    "longitude",
    "lat_long",
    "password",
]
