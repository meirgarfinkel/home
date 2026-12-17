# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading a search: who, when, and what it looks like (the search design, "How words are read")."""

import datetime as dt

import pytest

from homepix_server.search.words import Which, read

NAMES = ["Meir Garfinkel", "Rachel Porter", "Meir Cohen", "Ann Lee", "May Stone"]
TODAY = dt.date(2026, 12, 4)
DAY = [("2026-05-04 00:00:00", "2026-05-05 00:00:00")]
MONTH = [("2026-05-01 00:00:00", "2026-06-01 00:00:00")]
YEAR = [("2026-01-01 00:00:00", "2027-01-01 00:00:00")]


def test_full_names_any_case_and_the_rest_is_the_description():
    r = read("meir garfinkel and rachel porter on a boat in 2026", NAMES, TODAY)
    assert r.people == ["Meir Garfinkel", "Rachel Porter"]
    assert r.words == "boat"
    assert r.dates.text == "2026" and r.dates.ranges == YEAR
    assert r.parts == ["Meir Garfinkel", "Rachel Porter", "2026", '"boat"']


def test_a_first_name_alone_when_only_one_has_it():
    assert read("rachel", NAMES, TODAY).people == ["Rachel Porter"]


def test_a_shared_first_name_asks_which():
    r = read("meir", NAMES, TODAY)
    assert r.people == []
    assert r.which == [Which("meir", ["Meir Cohen", "Meir Garfinkel"])]


def test_the_start_of_a_longer_name_is_that_person():
    names = [*NAMES, "Ann Marie Lee", "Sam Porter"]
    r = read("ann marie at the beach", names, TODAY)
    assert (r.people, r.words) == (["Ann Marie Lee"], "beach")
    assert read("ann marie lee", names, TODAY).people == ["Ann Marie Lee"]
    assert read("ann lee", names, TODAY).people == ["Ann Lee"]  # a whole name before another's start


def test_one_letter_off_is_forgiven_in_names_of_five_letters_or_more():
    assert read("rachell porter", NAMES, TODAY).people == ["Rachel Porter"]
    r = read("an lee", NAMES, TODAY)
    assert r.people == []  # ("an" is too short to be forgiven as "ann")


@pytest.mark.parametrize("text", ["ann lee & rachel", "ann lee, rachel", "ann lee with rachel", "ann lee rachel"])
def test_joiners_between_names(text):
    r = read(text, NAMES, TODAY)
    assert r.people == ["Ann Lee", "Rachel Porter"] and r.words == ""


@pytest.mark.parametrize(
    "text, ranges",
    [
        ("may 4, 2026", DAY),
        ("May 4 2026", DAY),
        ("4 May 2026", DAY),
        ("2026-05-04", DAY),
        ("5/4/2026", DAY),
        ("may 2026", MONTH),
        ("5/2026", MONTH),
        ("2026-05", MONTH),
        ("in 2026", YEAR),
        ("2026", YEAR),
        ("2023 to 2025", [("2023-01-01 00:00:00", "2026-01-01 00:00:00")]),
        ("2023-2025", [("2023-01-01 00:00:00", "2026-01-01 00:00:00")]),
        ("between 2020 and 2022", [("2020-01-01 00:00:00", "2023-01-01 00:00:00")]),
        ("may to july 2026", [("2026-05-01 00:00:00", "2026-08-01 00:00:00")]),
        ("dec 31, 2025", [("2025-12-31 00:00:00", "2026-01-01 00:00:00")]),
        ("december 2025", [("2025-12-01 00:00:00", "2026-01-01 00:00:00")]),
    ],
)
def test_dates(text, ranges):
    r = read(text, NAMES, TODAY)
    assert r.dates.ranges == ranges and r.words == "" and r.people == []


def test_the_date_is_shown_tidied():
    assert read("may 4, 2026", NAMES, TODAY).dates.text == "May 4, 2026"
    assert read("5/2026", NAMES, TODAY).dates.text == "May 2026"
    assert read("2023-2025", NAMES, TODAY).dates.text == "2023 to 2025"


def test_a_day_without_a_year_is_every_years():
    r = read("may 4", NAMES, TODAY)
    assert r.dates.ranges == [] and r.dates.yearly == [("05-04", "05-05")] and r.dates.text == "May 4"


def test_a_month_without_a_year_is_every_years():
    r = read("july", NAMES, TODAY)
    assert r.dates.yearly == [("07-01", "08-01")] and r.dates.text == "July"


def test_december_without_a_year_ends_at_the_years_end():
    assert read("december", NAMES, TODAY).dates.yearly == [("12-01", "12-32")]


def test_may_followed_by_a_year_is_a_date_even_with_a_may_among_the_names():
    r = read("may 2026", NAMES, TODAY)
    assert r.people == [] and r.dates.ranges == MONTH


def test_a_name_that_is_a_month_alone_is_the_person():
    r = read("may stone", NAMES, TODAY)
    assert r.people == ["May Stone"] and r.dates is None


def test_a_bad_date_is_left_as_words():
    r = read("2/30/2026", NAMES, TODAY)
    assert r.dates is None and r.words == "2/30/2026"


def test_only_filler_leaves_no_description():
    r = read("photos of ann lee", NAMES, TODAY)
    assert r.words == "" and r.people == ["Ann Lee"] and r.parts == ["Ann Lee"]


def test_a_description_keeps_its_own_words_in_order():
    r = read("kids at the beach with ann lee in may 2026", NAMES, TODAY)
    assert r.people == ["Ann Lee"] and r.words == "kids beach" and r.dates.ranges == MONTH


def test_sql_for_a_yearly_date():
    assert read("may 4", NAMES, TODAY).dates.sql() == (
        "(substr(taken, 6, 5) >= ? AND substr(taken, 6, 5) < ?)",
        ["05-04", "05-05"],
    )


def test_sql_for_a_range():
    assert read("2026", NAMES, TODAY).dates.sql() == ("(taken >= ? AND taken < ?)", [YEAR[0][0], YEAR[0][1]])


def test_nothing_typed_reads_as_nothing():
    r = read("   ", NAMES, TODAY)
    assert r.people == [] and r.dates is None and r.words == "" and r.parts == []


def test_a_one_word_name_typed_whole_is_that_person():
    assert read("meir", ["Meir", "Meir Cohen"], TODAY).people == ["Meir"]


def test_ordinary_words_one_letter_from_a_first_name_stay_words():
    names = ["Mandy Stone", "Sandy Lee"]
    r = read("candy", names, TODAY)
    assert r.people == [] and r.which == [] and r.words == "candy"
    assert read("sand at the beach", names, TODAY).words == "sand beach"
