"""The reader's own translation in the browser's storage. It must never be lost."""

import json

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st
from playwright.sync_api import expect

from pages import FIRST_PAGE
from reader import Reader

FIRST = "prolog-jana-v1"
LANGUAGE = "prolog-jana-v1-lang"


def pressed(r):
    """The language whose button is pressed."""
    return [
        name
        for name in ("Polish", "English")
        if r.button(name).get_attribute("aria-pressed") == "true"
    ]


# A record of the first page, which held 1:1-18. It is written by that page itself, driven as
# a reader drives it, so that no belief about its format can slip into these tests.

OLD_TEXTS = {
    1: "Na początku było Słowo, a Słowo było u Boga",
    2: "To było na początku u Boga",
    14: "Słowo stało się ciałem — „i zamieszkało” wśród nas\ni widzieliśmy",
    18: "Boga nikt nigdy nie widział",
}
# Verse to {Greek word: own words linked with it}.
OLD_LINKS = {
    1: {1: ["Na"], 2: ["początku"], 5: ["Słowo", "Słowo"]},
    18: {1: ["Boga"], 2: ["nikt"]},
}


@pytest.fixture
def old(reader):
    """A browser in which the first page was used and left."""
    r = reader().open(page=FIRST_PAGE)
    for verse, text in OLD_TEXTS.items():
        r.field(verse).fill(text)
    r.link(1, 1, 1)
    r.link(1, 2, 2)
    r.link(1, 5, 4, 6)
    r.link(18, 1, 1)
    r.link(18, 2, 2)
    for verse in (1, 14, 18):
        r.button(f"Show verse {verse}").click()
    r.button("English").click()
    r.button("Show meaning").click()
    assert set(r.record(1)) == {"lang", "open", "mine", "links", "mean"}
    assert_old_state(r, 18)
    return r


def assert_old_state(r, verses):
    """All that was typed, linked, opened and chosen on the first page, and no more."""
    assert r.fields() == [OLD_TEXTS.get(v, "") for v in range(1, verses + 1)]
    for verse, words in [(1, 17), (2, 7), (14, 23), (18, 13)]:
        assert r.linked(verse, words) == OLD_LINKS.get(verse, {}), verse
    assert r.shown_verses() == [1, 14, 18]
    assert pressed(r) == ["English"]


def test_a_record_of_the_first_page_opens_whole(old):
    before = old.storage()
    assert list(before) == [FIRST]
    old.open()
    old.expect_chapter(1, 51)
    assert_old_state(old, 51)
    # Meanings were on when the first page was left, and are hidden on every load.
    expect(old.button("Show meaning")).to_be_visible()
    assert old.storage() == before
    assert old.writes() == []


def test_an_edit_adds_to_a_record_of_the_first_page(old):
    old.open()
    old.field(30).fill("Po mnie przychodzi mąż")
    old.link(30, 1, 1)
    old.button("Show verse 30").click()
    old.open()
    assert old.fields() == [
        {**OLD_TEXTS, 30: "Po mnie przychodzi mąż"}.get(v, "") for v in range(1, 52)
    ]
    assert old.linked(1, 17) == OLD_LINKS[1]
    assert old.linked(18, 13) == OLD_LINKS[18]
    assert len(old.linked(30, 12)) == 1
    assert old.shown_verses() == [1, 14, 18, 30]
    # Nobody has chosen a language since, so the choice made on the first page still holds.
    assert pressed(old) == ["English"]
    assert {FIRST} <= set(old.storage()) <= {FIRST, LANGUAGE}


def test_an_edited_record_still_opens_on_the_first_page(old):
    # The format is the same in both directions, so an older copy of the page loses nothing.
    old.open()
    old.field(2).fill(OLD_TEXTS[2] + " i")
    old.field(30).fill("Po mnie")
    record = old.record(1)
    assert {"open", "mine", "links"} <= set(record)
    old.open(page=FIRST_PAGE)
    assert old.fields() == [
        {**OLD_TEXTS, 2: OLD_TEXTS[2] + " i"}.get(v, "") for v in range(1, 19)
    ]
    assert old.linked(1, 17) == OLD_LINKS[1]
    assert old.linked(18, 13) == OLD_LINKS[18]


def test_work_in_other_chapters_leaves_a_record_of_the_first_page_alone(old):
    before = old.storage()[FIRST]
    old.open("#2")
    old.field(1).fill("Trzeciego dnia")
    old.link(1, 1, 1)
    old.button("Show translation").click()
    old.button("Polish").click()
    old.go("#1")
    old.expect_chapter(1)
    assert old.storage()[FIRST] == before
    assert old.fields()[:2] == [OLD_TEXTS[1], OLD_TEXTS[2]]


# One record for each chapter


def test_opening_reading_and_changing_the_chapter_write_nothing(reader):
    record = {"open": [0], "mine": ["Potem"], "links": [["1"]]}
    r = reader().seed({f"{FIRST}-6": record})
    before = r.storage()
    r.open("#6")
    r.greek(1, 1).hover()
    r.choose(1, 2)
    r.hints_button(1).click()
    r.hint(1).click()
    r.field(1).focus()
    r.button("Next chapter").click()
    r.expect_chapter(7)
    r.go("#1")
    r.expect_chapter(1)
    r.go("#6:44")
    r.expect_chapter(6)
    assert r.writes() == []
    assert r.storage() == before


@pytest.mark.parametrize("chapter", [1, 2, 11, 21])
def test_an_edit_writes_only_the_record_of_its_chapter(reader, chapter):
    numbers = (1, 2, 11, 21)
    keys = {n: FIRST if n == 1 else f"{FIRST}-{n}" for n in numbers}
    records = {
        keys[n]: {"open": [n], "mine": [f"rozdział {n}"], "links": [["1", ""]]} for n in numbers
    }
    r = reader().seed(records)
    before = r.storage()
    r.open(f"#{chapter}")
    r.expect_chapter(chapter)
    assert r.fields()[:2] == [f"rozdział {chapter}", ""]
    assert r.shown_verses() == [chapter + 1]
    r.field(2).fill("nowy wers")
    r.link(2, 1, 2)
    r.button("Show verse 1").click()
    after = r.storage()
    others = set(before) - {keys[chapter]}
    assert {key: after[key] for key in others} == {key: before[key] for key in others}
    assert set(after) - set(before) <= {LANGUAGE}
    record = r.record(chapter)
    assert record["mine"][:3] == [f"rozdział {chapter}", "nowy wers", ""]
    assert record["links"][0][0] == "1"
    assert record["links"][1] == ["", "1"]
    assert sorted(record["open"]) == [0, chapter]
    r.open(f"#{chapter}")
    assert r.fields()[:3] == [f"rozdział {chapter}", "nowy wers", ""]
    assert r.linked(2, 2) == {1: ["wers"]}
    assert r.shown_verses() == [1, chapter + 1]


def test_what_is_typed_in_turn_in_two_chapters_stays_apart(reader):
    r = reader().open("#6")
    r.field(1).press_sequentially("szósty")
    r.button("Next chapter").click()
    r.expect_chapter(7)
    assert set(r.fields()) == {""}
    r.field(1).press_sequentially("siódmy")
    r.page.go_back()
    r.expect_chapter(6)
    assert r.fields()[0] == "szósty"
    r.field(2).press_sequentially("dalej")
    r.page.go_forward()
    r.expect_chapter(7)
    assert r.fields()[:2] == ["siódmy", ""]
    r.page.reload()
    assert r.fields()[:2] == ["siódmy", ""]
    r.go("#6")
    r.expect_chapter(6)
    assert r.fields()[:3] == ["szósty", "dalej", ""]


def test_links_follow_their_words_through_an_edit(reader):
    r = reader().open("#6")
    r.field(1).fill("Potem odszedł")
    r.link(1, 1, 1)
    r.link(1, 3, 2)
    r.field(1).press("Home")
    r.page.keyboard.type("A ")
    r.open("#6")
    assert r.fields()[0] == "A Potem odszedł"
    assert r.linked(1, 4) == {1: ["Potem"], 3: ["odszedł"]}


def test_an_own_translation_is_shown_as_it_was_typed(reader):
    text = "<img src=x onerror=boom()> &amp; </textarea></script><b>słowo</b>"
    r = reader().open("#6")
    r.field(1).fill(text)
    r.open("#6")
    assert r.fields()[0] == text
    expect(r.page.locator("main img")).to_have_count(0)
    assert text in r.cell("my", 1).text_content()


# The language


def test_the_language_is_polish_until_one_is_chosen_and_then_holds_everywhere(reader):
    r = reader().open("#6")
    assert pressed(r) == ["Polish"]
    r.button("English").click()
    assert pressed(r) == ["English"]
    assert "en" in r.storage()[LANGUAGE]
    r.go("#7")
    r.expect_chapter(7)
    assert pressed(r) == ["English"]
    r.open("#1")
    assert pressed(r) == ["English"]
    assert FIRST not in r.storage()


def test_a_later_choice_of_language_counts_more_than_the_old_record(reader):
    record = {"lang": "en", "open": [], "mine": ["Na początku"], "links": [], "mean": True}
    r = reader().seed({FIRST: record}).open("#3")
    assert pressed(r) == ["English"]
    r.button("Polish").click()
    r.open("#1")
    assert pressed(r) == ["Polish"]
    assert r.fields()[0] == "Na początku"


# Records nobody would write, and a storage that does not work

MALFORMED = ["", "{", "null", "[]", "5", '"text"', "true", "undefined", "[null]", "{}"]
MALFORMED += [
    json.dumps(record)
    for record in [
        {"open": None, "mine": None, "links": None, "lang": None},
        {"open": 5, "mine": 5, "links": 5, "lang": 5},
        {"open": {}, "mine": {}, "links": {}, "lang": {}},
        {"open": "all", "mine": "text", "links": "text", "lang": "de"},
        {"open": [None, "x", -1, 99, 1.5], "mine": [None, 5, {}, []], "links": [None, 5, {}, "x"]},
        {"links": [[None, 5, {}, [], "x", "99", "0", ",", "1,,2"]], "mine": ["a b c d e f g h i"]},
        {"lang": "__proto__"},
        {"lang": "constructor"},
    ]
]


@pytest.mark.parametrize("chapter", [1, 6])
@pytest.mark.parametrize("record", MALFORMED)
def test_a_malformed_record_does_not_stop_the_page(reader, john, chapter, record):
    keys = [FIRST, f"{FIRST}-6", LANGUAGE]
    r = reader().seed(dict.fromkeys(keys, record))
    before = r.storage()
    r.open(f"#{chapter}")
    r.expect_chapter(chapter, len(john[chapter]))
    assert pressed(r) == ["Polish"]
    assert r.storage() == before
    # And the page still works: a verse can be opened, a word chosen, a translation kept.
    r.field(3).fill("nowy wers")
    r.link(3, 1, 1)
    if 3 not in r.shown_verses():
        r.button("Show verse 3").click()
    r.open(f"#{chapter}")
    assert r.fields()[2] == "nowy wers"
    assert r.linked(3, 2) == {1: ["nowy"]}
    assert 3 in r.shown_verses()


def test_a_translation_survives_damage_to_the_rest_of_its_record(reader):
    record = {"open": 5, "mine": ["pierwszy", None, "trzeci"], "links": "x", "lang": 7}
    r = reader().seed({FIRST: record}).open()
    assert r.fields()[:4] == ["pierwszy", "", "trzeci", ""]
    r.field(2).fill("drugi")
    r.open()
    assert r.fields()[:4] == ["pierwszy", "drugi", "trzeci", ""]


BLOCKED = {
    "no storage": """Object.defineProperty(window, 'localStorage', {
      get() { throw new DOMException('denied', 'SecurityError') },
    });""",
    "no reading": """Storage.prototype.getItem = () => {
      throw new DOMException('denied', 'SecurityError');
    };""",
    "full": """Storage.prototype.setItem = () => {
      throw new DOMException('full', 'QuotaExceededError');
    };""",
}


@pytest.mark.parametrize("reason", BLOCKED)
def test_a_blocked_storage_does_not_stop_the_page(reader, reason):
    r = reader(script=BLOCKED[reason]).open()
    r.expect_chapter(1, 51)
    r.field(1).fill("Na początku")
    assert r.fields()[0] == "Na początku"
    r.button("Show verse 1").click()
    r.button("English").click()
    assert r.shown_verses() == [1]
    assert pressed(r) == ["English"]
    r.button("Next chapter").click()
    r.expect_chapter(2, 25)


def work_in_a_chapter(r):
    r.field(2).fill("nowy wers")
    r.link(2, 1, 2)
    r.button("Show verse 2").click()


def assert_the_work_is_there(r):
    assert r.fields()[1] == "nowy wers"
    assert r.linked(2, 2) == {1: ["wers"]}
    assert 2 in r.shown_verses()


@pytest.mark.parametrize("reason", BLOCKED)
def test_work_that_cannot_be_saved_survives_a_change_of_chapter(reader, reason):
    r = reader(script=BLOCKED[reason]).open()
    work_in_a_chapter(r)
    r.go("#6")
    r.expect_chapter(6, 71)
    # What is held for one chapter must not turn up in another.
    assert set(r.fields()) == {""}
    assert r.shown_verses() == []
    work_in_a_chapter(r)
    r.field(3).fill("tylko szósty")
    r.go("#1")
    r.expect_chapter(1, 51)
    assert_the_work_is_there(r)
    assert r.fields()[2] == ""
    r.page.go_back()
    r.expect_chapter(6, 71)
    assert_the_work_is_there(r)
    assert r.fields()[2] == "tylko szósty"


@pytest.mark.parametrize("chapter", [1, 6])
@pytest.mark.parametrize("reason", BLOCKED)
def test_an_older_record_does_not_replace_work_that_could_not_be_saved(reader, chapter, reason):
    # The storage fails after the page was opened, so it still holds the text from before.
    key = FIRST if chapter == 1 else f"{FIRST}-{chapter}"
    record = {"open": [0], "mine": ["dawny", "dawny wers"], "links": [["1"], ["3", "4"]]}
    r = reader().seed({key: record}).open(f"#{chapter}")
    assert r.fields()[:2] == ["dawny", "dawny wers"]
    r.page.evaluate(f"() => {{ {BLOCKED[reason]} }}")
    r.field(2).fill("")
    work_in_a_chapter(r)
    r.go("#7")
    r.expect_chapter(7)
    r.go(f"#{chapter}")
    r.expect_chapter(chapter)
    assert_the_work_is_there(r)
    assert r.fields()[0] == "dawny"
    assert r.linked(1, 1) == {1: ["dawny"]}
    assert r.shown_verses() == [1, 2]


JUNK = st.sampled_from(
    [None, True, 0, 5, -1, 1e308, 0.5, "", "4,5", "x", "99", "pl", "en", "de", "__proto__", [], {}]
)
TEXT = st.sampled_from(["Na początku", "<b>x</b>", "a\nb", "’", "e\u0301", "𝔸 b", "\ud83d"])
TEXT |= st.text(max_size=6)
VALUE = st.recursive(
    JUNK | TEXT,
    lambda inner: st.lists(inner, max_size=4)
    | st.dictionaries(st.sampled_from(["0", "1", "length", "map"]), inner, max_size=2),
    max_leaves=8,
)
RECORDS = st.fixed_dictionaries(
    {},
    optional={
        "open": st.lists(st.integers(0, 24), max_size=4) | VALUE,
        "mine": st.lists(TEXT | JUNK, max_size=30) | VALUE,
        "links": st.lists(st.lists(st.sampled_from(["", "1", "2,3"]) | JUNK, max_size=4)) | VALUE,
        "lang": st.sampled_from(["pl", "en"]) | VALUE,
        "mean": JUNK,
    },
)
STORED = RECORDS.map(json.dumps) | VALUE.map(json.dumps) | st.text(max_size=8)


def expected_fields(stored, verses):
    """Every text the record holds for a verse; None where it holds something else."""
    try:
        record = json.loads(stored)
    except ValueError:
        return [None] * verses
    mine = record.get("mine") if isinstance(record, dict) else None
    texts = mine[:verses] if isinstance(mine, list) else []
    texts = [text if isinstance(text, str) else None for text in texts]
    return texts + [None] * (verses - len(texts))


def as_in_a_field(text):
    # A text field turns every line break into a line feed. Half of a character outside the
    # basic plane, which a record may hold, reaches the test as a replacement mark.
    text = text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


@pytest.mark.fuzz
def test_no_text_of_any_record_is_lost(browser):
    r = Reader(browser)

    @settings(max_examples=80, deadline=None)
    @given(stored=STORED, chapter=st.sampled_from([2, 21]))
    @example(stored='{"open":{},"mine":["a"],"links":[null,7]}', chapter=2)
    def check(stored, chapter):
        r.errors.clear()
        key = f"{FIRST}-{chapter}"
        r.seed({key: stored, LANGUAGE: stored, FIRST: stored})
        before = r.storage()
        r.open(f"#{chapter}")
        r.expect_chapter(chapter, 25)
        assert len(pressed(r)) == 1
        assert r.storage() == before
        assert r.writes() == []
        texts = expected_fields(stored, 25)
        for shown, text in zip(r.fields(), texts, strict=True):
            assert text is None or shown == as_in_a_field(text)
        # Typing in one verse saves the whole record, so it is the moment to lose the others.
        r.field(25).fill("nowy")
        r.open(f"#{chapter}")
        shown = r.fields()
        assert shown[24] == "nowy"
        for now, text in zip(shown[:24], texts[:24], strict=True):
            assert text is None or now == as_in_a_field(text)
        assert r.storage()[FIRST] == before[FIRST]
        assert r.errors == []

    try:
        check()
    finally:
        r.context.close()
