"""Dates and times: ISO 8601 / RFC 3339 dates, times and timestamps."""

from __future__ import annotations

from regex_recipes.charclass import AsciiDigit, CharSet, Range
from regex_recipes.core import Component, NamedGroup, OneOf, Optional, Str
from regex_recipes.numeric import NumberRange
from regex_recipes.recipes._recipe import Recipe, register

__all__ = ["iso_date", "time_24h", "time_12h", "iso_datetime", "rfc3339", "us_date"]

CATEGORY = "date & time"

_year = AsciiDigit().times(4).labeled("a 4-digit year")
_month = NumberRange(1, 12, width=2).labeled("a month 01-12")
_day = NumberRange(1, 31, width=2).labeled("a day 01-31")
_hour = NumberRange(0, 23, width=2).labeled("an hour 00-23")
_minute = NumberRange(0, 59, width=2).labeled("minutes 00-59")
_second = NumberRange(0, 59, width=2).labeled("seconds 00-59")
_leap_second = NumberRange(0, 60, width=2).labeled("seconds 00-60 (60 = leap second)")
_fraction = AsciiDigit().one_or_more().labeled("fractional seconds")


def _date() -> Component:
    return (
        NamedGroup("year", _year)
        + "-"
        + NamedGroup("month", _month)
        + "-"
        + NamedGroup("day", _day)
    )


iso_date = register(
    Recipe(
        "iso_date",
        _date(),
        title="ISO 8601 date",
        description="A calendar date as YYYY-MM-DD. Groups: year, month, day.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["2024-01-31", "1999-12-01", "2024-02-29", "0001-01-01"],
        counterexamples=[
            "2024-13-01",
            "2024-00-10",
            "2024-01-32",
            "2024-1-5",
            "24-01-01",
            "2024/01/01",
        ],
        references=["https://www.rfc-editor.org/rfc/rfc3339#section-5.6"],
        notes=[
            "Checks ranges, not the calendar: 2023-02-31 matches. Use datetime.date.fromisoformat "
            "after matching if impossible dates matter.",
        ],
    )
)

time_24h = register(
    Recipe(
        "time_24h",
        NamedGroup("hour", _hour),
        ":",
        NamedGroup("minute", _minute),
        Optional(":" + NamedGroup("second", _second)),
        title="24-hour time",
        description="A time as HH:MM or HH:MM:SS on a 24-hour clock. Groups: hour, minute, second.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["00:00", "09:30", "23:59", "12:34:56"],
        counterexamples=["24:00", "9:30", "12:60", "12:30:60", "1230", "12:3"],
    )
)

_hour12 = OneOf(Str("1") + CharSet("012"), Optional("0") + Range("1", "9")).labeled(
    "an hour 1-12 (optionally zero-padded)"
)

time_12h = register(
    Recipe(
        "time_12h",
        NamedGroup("hour", _hour12),
        ":",
        NamedGroup("minute", _minute),
        Optional(":" + NamedGroup("second", _second)),
        Optional(" "),
        NamedGroup("period", CharSet("AaPp") + CharSet("Mm")),
        title="12-hour time",
        description="A time on a 12-hour clock with AM/PM. Groups: hour, minute, second, period.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["9:30 AM", "09:30 am", "12:00PM", "11:59:59 pm", "1:05 PM"],
        counterexamples=["13:00 PM", "0:30 AM", "9:60 AM", "9:30", "9:30 XM", "10:5 AM"],
    )
)


def _datetime(*, strict: bool) -> Component:
    seconds = (
        ":" + NamedGroup("second", _leap_second) + Optional("." + NamedGroup("fraction", _fraction))
    )
    offset = NamedGroup("offset", OneOf("Z", "z", CharSet("+-") + _hour + ":" + _minute))
    return (
        _date()
        + CharSet("Tt ")
        + NamedGroup("hour", _hour)
        + ":"
        + NamedGroup("minute", _minute)
        + (seconds if strict else Optional(seconds))
        + (offset if strict else Optional(offset))
    )


iso_datetime = register(
    Recipe(
        "iso_datetime",
        _datetime(strict=False),
        title="ISO 8601 date-time",
        description=(
            "A date and time such as 2024-01-31T09:30:00Z. Seconds, fractional seconds and the "
            "UTC offset are optional. Groups: year, month, day, hour, minute, second, fraction, "
            "offset."
        ),
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=[
            "2024-01-31T09:30",
            "2024-01-31T09:30:15",
            "2024-01-31T09:30:15.123456",
            "2024-01-31T09:30:15Z",
            "2024-01-31 09:30:15+05:30",
            "2024-01-31t09:30:15.5-08:00",
        ],
        counterexamples=[
            "2024-01-31",
            "2024-01-31T25:00",
            "2024-01-31T09:30:15+5:30",
            "2024-01-31T09:30:15.",
            "2024-01-31X09:30",
        ],
        references=["https://www.rfc-editor.org/rfc/rfc3339#section-5.6"],
    )
)

rfc3339 = register(
    Recipe(
        "rfc3339",
        _datetime(strict=True),
        title="RFC 3339 timestamp",
        description=(
            "A strict RFC 3339 timestamp: seconds and UTC offset required (the JSON Schema "
            "'date-time' format). Same groups as iso_datetime."
        ),
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=[
            "1985-04-12T23:20:50.52Z",
            "1996-12-19T16:39:57-08:00",
            "1990-12-31T23:59:60Z",
            "2024-01-31 09:30:15+05:30",
        ],
        counterexamples=["2024-01-31T09:30Z", "2024-01-31T09:30:15", "1985-04-12T23:20:50.52"],
        references=[
            "https://www.rfc-editor.org/rfc/rfc3339#section-5.6",
            "https://json-schema.org/understanding-json-schema/reference/string#dates-and-times",
        ],
    )
)

_us_month = OneOf(Str("1") + CharSet("012"), Optional("0") + Range("1", "9")).labeled(
    "a month 1-12 (optionally zero-padded)"
)
_us_day = OneOf(
    Str("3") + CharSet("01"),
    CharSet("12") + AsciiDigit(),
    Optional("0") + Range("1", "9"),
).labeled("a day 1-31 (optionally zero-padded)")

us_date = register(
    Recipe(
        "us_date",
        NamedGroup("month", _us_month),
        "/",
        NamedGroup("day", _us_day),
        "/",
        NamedGroup("year", _year),
        title="US date",
        description="A US-style date MM/DD/YYYY (leading zeros optional). Groups: month, day, year.",
        category=CATEGORY,
        boundary=AsciiDigit(),  # only refuse matches glued to digits
        examples=["12/25/2024", "1/5/2024", "01/05/2024", "2/29/2024"],
        counterexamples=["13/01/2024", "12/32/2024", "2024/12/25", "12-25-2024", "12/25/24"],
        notes=["Checks ranges, not the calendar: 2/31/2024 matches."],
    )
)
