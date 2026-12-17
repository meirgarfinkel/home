# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading a search (the search design, "How words are read"): who is in the photo (people's names), when it was
taken (a day, a month, a year or a span, by the taken date the timeline shows), and what it looks like (the
rest, for the search model). Plain rules, no model: instant, offline and predictable.

A date comes first wherever it has numbers in it ("May 2026" is a date even with a May among the people); a
month name alone is a date only when no person's name takes it ("May Stone")."""

import calendar
import datetime as dt
import re
from dataclasses import dataclass, field

FILLER = {
    "a", "an", "the", "on", "in", "at", "of", "with", "and", "&", ",", "from", "during", "to", "between",
    "photo", "photos", "picture", "pictures", "pic", "pics",
}  # fmt: skip

_MONTHS = {
    name.lower(): i
    for i in range(1, 13)
    for name in {calendar.month_name[i], calendar.month_abbr[i], "sept" if i == 9 else calendar.month_abbr[i]}
}
_MON = r"(january|february|march|april|may|june|july|august|september|october|november|december|" \
       r"jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)"  # fmt: skip
_Y = r"((?:19|20)\d\d)"
_EDGE_L, _EDGE_R = r"(?<![\w/-])", r"(?![\w/-])"


@dataclass(frozen=True)
class Which:
    """A first name more than one person has."""

    word: str
    names: list[str]


@dataclass(frozen=True)
class DateFilter:
    text: str  # as shown: "May 4, 2026", "2023 to 2025", "July"
    ranges: list[tuple[str, str]] = field(default_factory=list)  # half-open bounds on items.taken
    yearly: list[tuple[str, str]] = field(default_factory=list)  # half-open 'MM-DD' bounds, any year

    def sql(self) -> tuple[str, list]:
        """A condition on items.taken, with its arguments."""
        parts, args = [], []
        for lo, hi in self.ranges:
            parts.append("(taken >= ? AND taken < ?)")
            args += [lo, hi]
        for lo, hi in self.yearly:
            parts.append("(substr(taken, 6, 5) >= ? AND substr(taken, 6, 5) < ?)")
            args += [lo, hi]
        return (parts[0] if len(parts) == 1 else "(" + " OR ".join(parts) + ")"), args


@dataclass(frozen=True)
class Reading:
    people: list[str]
    which: list[Which]
    dates: DateFilter | None
    words: str  # the description ("" for none)
    parts: list[str]  # how it was read, for the line above the results


def read(text: str, names: list[str], today: dt.date) -> Reading:
    low = " " + text.lower().strip() + " "
    dates, low = _numeric_date(low)
    people, which, rest = _people(_tokens(low), names)
    if dates is None:
        dates, rest = _month_alone(rest)
    words = " ".join(w for w in rest if w not in FILLER and w != "|")
    parts = [*people, *([dates.text] if dates else []), *([f'"{words}"'] if words else [])]
    return Reading(people, which, dates, words, parts)


# --- dates -------------------------------------------------------------------------------------------------


def _ts(d: dt.date) -> str:
    return d.strftime("%Y-%m-%d 00:00:00")


def _next_month(y: int, m: int) -> dt.date:
    return dt.date(y + (m == 12), m % 12 + 1, 1)


def _day(y: int, m: int, d: int) -> DateFilter:
    day = dt.date(y, m, d)  # (ValueError for a day that doesn't exist)
    return DateFilter(f"{calendar.month_name[m]} {d}, {y}", [(_ts(day), _ts(day + dt.timedelta(days=1)))])


def _month(y: int, m: int) -> DateFilter:
    if not 1 <= m <= 12:
        raise ValueError(m)
    return DateFilter(f"{calendar.month_name[m]} {y}", [(_ts(dt.date(y, m, 1)), _ts(_next_month(y, m)))])


def _years(a: int, b: int) -> DateFilter:
    if b < a:
        raise ValueError((a, b))
    text = str(a) if a == b else f"{a} to {b}"
    return DateFilter(text, [(_ts(dt.date(a, 1, 1)), _ts(dt.date(b + 1, 1, 1)))])


def _months(m1: int, m2: int, y: int) -> DateFilter:
    if m2 < m1:
        raise ValueError((m1, m2))
    text = f"{calendar.month_name[m1]} to {calendar.month_name[m2]} {y}"
    return DateFilter(text, [(_ts(dt.date(y, m1, 1)), _ts(_next_month(y, m2)))])


def _yearly_day(m: int, d: int) -> DateFilter:
    day = dt.date(2000, m, d)  # (a leap year, so February 29 is a day)
    end = day + dt.timedelta(days=1)
    hi = "12-32" if end.year > 2000 else end.strftime("%m-%d")
    return DateFilter(f"{calendar.month_name[m]} {d}", yearly=[(day.strftime("%m-%d"), hi)])


def _yearly_month(m: int) -> DateFilter:
    hi = "12-32" if m == 12 else f"{m + 1:02d}-01"
    return DateFilter(calendar.month_name[m], yearly=[(f"{m:02d}-01", hi)])


def _mon(s: str) -> int:
    return _MONTHS[s]


# most precise first; each makes a DateFilter from its match's groups
_PATTERNS = [
    (rf"between\s+{_Y}\s+and\s+{_Y}", lambda g: _years(int(g[0]), int(g[1]))),
    (rf"{_Y}\s*(?:to|-|–)\s*{_Y}", lambda g: _years(int(g[0]), int(g[1]))),
    (rf"{_MON}\s+(?:to|-|–)\s+{_MON},?\s+{_Y}", lambda g: _months(_mon(g[0]), _mon(g[1]), int(g[2]))),
    (rf"{_Y}-(\d\d)-(\d\d)", lambda g: _day(int(g[0]), int(g[1]), int(g[2]))),
    (rf"(\d{{1,2}})/(\d{{1,2}})/{_Y}", lambda g: _day(int(g[2]), int(g[0]), int(g[1]))),
    (rf"{_MON}\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+{_Y}", lambda g: _day(int(g[2]), _mon(g[0]), int(g[1]))),
    (rf"(\d{{1,2}})(?:st|nd|rd|th)?\s+{_MON},?\s+{_Y}", lambda g: _day(int(g[2]), _mon(g[1]), int(g[0]))),
    (rf"{_MON},?\s+{_Y}", lambda g: _month(int(g[1]), _mon(g[0]))),
    (rf"(\d{{1,2}})/{_Y}", lambda g: _month(int(g[1]), int(g[0]))),
    (rf"{_Y}-(\d\d)", lambda g: _month(int(g[0]), int(g[1]))),
    (rf"{_MON}\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?", lambda g: _yearly_day(_mon(g[0]), int(g[1]))),
    (rf"(\d{{1,2}})(?:st|nd|rd|th)?\s+{_MON}", lambda g: _yearly_day(_mon(g[1]), int(g[0]))),
    (_Y, lambda g: _years(int(g[0]), int(g[0]))),
]
_COMPILED = [(re.compile(_EDGE_L + p + _EDGE_R), make) for p, make in _PATTERNS]


def _numeric_date(low: str) -> tuple[DateFilter | None, str]:
    """The first date with a number in it, and the text without it (a "|" where it was)."""
    for pattern, make in _COMPILED:
        for m in pattern.finditer(low):
            try:
                found = make(m.groups())
            except ValueError:
                continue  # not a real date (February 30): left as words
            return found, low[: m.start()] + " | " + low[m.end() :]
    return None, low


def _month_alone(rest: list[str]) -> tuple[DateFilter | None, list[str]]:
    for i, w in enumerate(rest):
        if w in _MONTHS:
            return _yearly_month(_MONTHS[w]), rest[:i] + ["|"] + rest[i + 1 :]
    return None, rest


# --- people ------------------------------------------------------------------------------------------------


def _tokens(low: str) -> list[str]:
    return re.findall(r"[^\s,&]+|,|&", low)


def _one_off(a: str, b: str) -> bool:
    """At most one letter wrong, missing or extra."""
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b, strict=True)) <= 1
    short, long = sorted((a, b), key=len)
    return any(long[:i] + long[i + 1 :] == short for i in range(len(long)))


def _word_is(typed: str, name_word: str) -> bool:
    return typed == name_word or (len(name_word) >= 5 and _one_off(typed, name_word))


def _people(tokens: list[str], names: list[str]) -> tuple[list[str], list[Which], list[str]]:
    split = sorted(((n, n.lower().split()) for n in names), key=lambda x: -len(x[1]))
    people, which, rest = [], [], []
    i = 0
    while i < len(tokens):
        # a full name, longest first
        hit = next(
            (
                (n, len(ws))
                for n, ws in split
                if len(ws) > 1
                and tokens[i : i + len(ws)] != []
                and len(tokens[i : i + len(ws)]) == len(ws)
                and all(_word_is(t, w) for t, w in zip(tokens[i : i + len(ws)], ws, strict=True))
            ),
            None,
        )
        if hit is None:
            # the start of a longer name ("ann marie" for Ann Marie Lee), longest first, when only one name starts so
            for k in range(max((len(ws) for _, ws in split), default=0) - 1, 1, -1):
                typed = tokens[i : i + k]
                starts = {n for n, ws in split if len(ws) > k and len(typed) == k and all(map(_word_is, typed, ws))}
                if len(starts) == 1:
                    hit = (starts.pop(), k)
                    break
        if hit is None and tokens[i] not in FILLER and tokens[i] != "|":
            # a one-word name typed whole, else a first name alone: exactly (one letter off would turn ordinary
            # words into people: "sand" into Sandy)
            whole = [n for n, ws in split if ws == [tokens[i]]]
            alike = whole[:1] or sorted({n for n, ws in split if tokens[i] == ws[0]})
            if len(alike) == 1:
                hit = (alike[0], 1)
            elif len(alike) > 1:
                which.append(Which(tokens[i], alike))
                i += 1
                continue
        if hit:
            if hit[0] not in people:
                people.append(hit[0])
            i += hit[1]
        else:
            rest.append(tokens[i])
            i += 1
    return people, which, rest
