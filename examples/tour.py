"""A five-minute tour of regex-recipes. Run it: python examples/tour.py

Each step prints what it does and checks its own result.
"""

from regex_recipes import (
    Digit,
    Letter,
    NamedGroup,
    NumberRange,
    OneOf,
    Optional,
    Regex,
    WordChar,
    recipes,
)


def step(title: str) -> None:
    print(f"\n== {title} ==")


step("1. Validate with a ready-made recipe")
for text in ["192.168.0.1", "300.1.1.1"]:
    print(f"{text:<12} valid IPv4? {recipes.ipv4.is_valid(text)}")
assert recipes.email.is_valid("ada@example.com")

step("2. Pull values out of text")
log = "2024-05-01T10:15:00Z login from 10.0.0.7 (retry from 999.1.1.1), see https://status.example.com."
print("IPs: ", recipes.ipv4.extract(log))
print("URLs:", recipes.url.extract(log))
print("Date:", recipes.iso_date.extract(log))
assert recipes.ipv4.extract(log) == ["10.0.0.7"]  # nothing taken from inside 999.1.1.1
assert recipes.url.extract(log) == ["https://status.example.com"]  # no trailing "."

step("3. Use named groups")
m = recipes.semver.fullmatch("2.1.0-beta.3+build.42")
assert m is not None
print(m.groupdict())

step("4. Build your own pattern from readable parts")
price = Regex(
    "$",  # plain strings are matched literally
    NamedGroup("dollars", Digit().one_or_more()),
    Optional(".", NamedGroup("cents", Digit().times(2))),
)
print("pattern:", price.pattern)
found = price.search("Total: $42.50")
assert found is not None and found.group("cents") == "50"
print(price.explain())

step("5. Export it to other languages")
for flavor in ["javascript", "java", "go"]:
    print(f"{flavor:<11} {price.to(flavor)}")
print(recipes.uuid.to_code("rust"))

step("6. Generate the hard parts")
hour = NumberRange(0, 23, width=2)  # 00-23
print("00-23 ->", Regex(hour).pattern)
assert Regex(hour).fullmatch("07") and not Regex(hour).fullmatch("24")
keywords = OneOf("select", "insert", "update", "delete", "set", "seek", "sell", "send")
print("keywords ->", Regex(keywords).pattern)

step("7. Combine recipes")
period = Regex(recipes.iso_date.prefix_names("start_"), "/", recipes.iso_date.prefix_names("end_"))
m = period.fullmatch("2024-01-01/2024-12-31")
assert m is not None
print("start year:", m.group("start_year"), "| end month:", m.group("end_month"))

step("8. Configure a recipe")
strong = recipes.password(min_length=12, symbol=True)
for pw in ["Correct-Horse-9", "password123"]:
    print(f"{pw:<16} strong? {strong.is_valid(pw)}")

step("9. Find recipes")
print([r.name for r in recipes.search("hash")])
handle = Regex("@", (Letter() | "_") + WordChar().between(0, 14))
print("handles:", handle.findall("thanks @ada_l and @grace!"))

print("\nDone. Browse every recipe with: regex-recipes list")
