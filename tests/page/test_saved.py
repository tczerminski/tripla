"""The reader's own translation in the browser's storage. It must never be lost."""

import json
import re

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st
from playwright.sync_api import expect

from reader import OUTSIDE, Reader

LANGUAGE = "tripla-lang"


def key(chapter):
    return f"tripla-john-{chapter}"


def pressed(r):
    """The language whose button is pressed."""
    return [
        name
        for name in ("Polish", "English")
        if r.button(name).get_attribute("aria-pressed") == "true"
    ]


def test_all_work_is_there_when_the_page_opens_again(reader):
    texts = {
        1: "Na początku było Słowo, a Słowo było u Boga",
        14: "Słowo stało się ciałem — „i zamieszkało” wśród nas\ni widzieliśmy",
        51: "Zobaczycie niebo otwarte",
    }
    r = reader().open()
    for verse, text in texts.items():
        r.field(verse).fill(text)
    for verse in (1, 14):
        r.button(f"Show verse {verse}").click()
    r.button("English").click()
    r.button("Show meaning").click()
    before = r.storage()
    assert set(before) == {key(1), LANGUAGE}
    r.open()
    r.expect_chapter(1, 51)
    assert r.fields() == [texts.get(v, "") for v in range(1, 52)]
    assert r.shown_verses() == [1, 14]
    assert pressed(r) == ["English"]
    # They would answer before the reader's own attempt, so they are hidden on every load.
    expect(r.button("Show meaning")).to_be_visible()
    assert r.storage() == before
    assert r.writes() == []


def test_a_record_of_the_page_of_1_1_18_is_neither_used_nor_changed(reader):
    # Any old copy of that page shares the storage: a browser keeps one for all pages on disk.
    first = "prolog-jana-v1"
    record = {"lang": "en", "open": [0], "mine": ["dawny"], "links": [["1"]], "mean": True}
    r = reader().seed({first: record}).open()
    before = r.storage()[first]
    assert set(r.fields()) == {""}
    assert r.shown_verses() == []
    assert pressed(r) == ["Polish"]
    r.field(1).fill("nowy")
    r.button("Show translation").click()
    r.button("English").click()
    r.open()
    assert r.fields()[0] == "nowy"
    assert r.storage()[first] == before
    assert set(r.storage()) == {first, key(1), LANGUAGE}


# One record for each chapter


def test_opening_reading_and_changing_the_chapter_write_nothing(reader):
    # Not even to drop the links that an older page has left in the record.
    record = {"open": [0], "mine": ["Potem"], "links": [["1"]]}
    r = reader().seed({key(6): record})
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
    # As an older page wrote them, with links: the other records keep even those.
    numbers = (1, 2, 11, 21)
    records = {
        key(n): {"open": [n], "mine": [f"rozdział {n}"], "links": [["1", ""]]} for n in numbers
    }
    r = reader().seed(records)
    before = r.storage()
    r.open(f"#{chapter}")
    r.expect_chapter(chapter)
    assert r.fields()[:2] == [f"rozdział {chapter}", ""]
    assert r.shown_verses() == [chapter + 1]
    r.field(2).fill("nowy wers")
    r.button("Show verse 1").click()
    after = r.storage()
    others = set(before) - {key(chapter)}
    assert {k: after[k] for k in others} == {k: before[k] for k in others}
    assert set(after) - set(before) <= {LANGUAGE}
    record = r.record(chapter)
    assert record["mine"][:3] == [f"rozdział {chapter}", "nowy wers", ""]
    assert set(record) == {"open", "mine"}
    assert sorted(record["open"]) == [0, chapter]
    r.open(f"#{chapter}")
    assert r.fields()[:3] == [f"rozdział {chapter}", "nowy wers", ""]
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


def test_an_own_translation_is_shown_as_it_was_typed(reader):
    text = "<img src=x onerror=boom()> &amp; </textarea></script><b>słowo</b>"
    r = reader().open("#6")
    r.field(1).fill(text)
    r.open("#6")
    assert r.fields()[0] == text
    expect(r.page.locator("main img")).to_have_count(0)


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
    assert key(1) not in r.storage()


def test_the_language_can_be_changed_back(reader):
    r = reader().open("#3")
    r.button("English").click()
    r.button("Polish").click()
    r.open("#1")
    assert pressed(r) == ["Polish"]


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
    r = reader().seed(dict.fromkeys([key(chapter), LANGUAGE], record))
    before = r.storage()
    r.open(f"#{chapter}")
    r.expect_chapter(chapter, len(john[chapter]))
    assert pressed(r) == ["Polish"]
    assert r.storage() == before
    # And the page still works: a verse can be opened, a word chosen, a translation kept.
    r.field(3).fill("nowy wers")
    if 3 not in r.shown_verses():
        r.button("Show verse 3").click()
    r.open(f"#{chapter}")
    assert r.fields()[2] == "nowy wers"
    assert 3 in r.shown_verses()


def test_a_translation_survives_damage_to_the_rest_of_its_record(reader):
    record = {"open": 5, "mine": ["pierwszy", None, "trzeci"], "links": "x", "lang": 7}
    r = reader().seed({key(1): record}).open()
    assert r.fields()[:4] == ["pierwszy", "", "trzeci", ""]
    r.field(2).fill("drugi")
    r.open()
    assert r.fields()[:4] == ["pierwszy", "drugi", "trzeci", ""]


# Links to the Greek words, which an older page made and this one ignores. They say nothing of
# the text beside them, whatever they hold.
LINKS = {
    "sound": [["1", "", "2,3"], [], ["1"]],
    "for one verse": [["1"]],
    "for more verses than there are": [["1"]] * 99,
    "for more words than there are": [["1"] * 500] * 3,
    "to words that do not exist": [["0", "999", "-1", "1.5"], ["x"], [",", "1,,2"]],
    "of another kind": [None, 5, {}, "1", [None, 5, {}, ["1"], True]],
    "none": [],
    "null": None,
    "a number": 5,
    "a text": "links",
    "an object": {"0": ["1"], "length": 3, "map": "x"},
    "hostile": [["<img src=x onerror=boom()>", "</script>", "__proto__"], {"__proto__": ["1"]}],
}


@pytest.mark.parametrize("change", ["a text", "an eye", "all eyes"])
@pytest.mark.parametrize("links", LINKS.values(), ids=LINKS)
def test_a_record_with_links_keeps_all_its_text(reader, links, change):
    texts = ["Potem odszedł Jezus", "", "trzeci\n<b>wers</b>"] + [""] * 67 + ["ostatni"]
    old = {"open": [1], "mine": texts, "links": links}
    r = reader().seed({key(n): old for n in (6, 7)})
    before = r.storage()
    r.open("#6")
    assert r.fields() == texts
    assert r.shown_verses() == [2]
    assert r.writes() == []
    # The next save of this chapter drops the links, and nothing else.
    shown = [1]
    if change == "a text":
        r.field(5).fill("nowy")
        texts = [*texts[:4], "nowy", *texts[5:]]
    elif change == "an eye":
        r.button("Show verse 5").click()
        shown = [1, 4]
    else:
        r.button("Show translation").click()
        shown = list(range(71))
    assert r.record(6) == {"open": shown, "mine": texts}
    assert r.storage()[key(7)] == before[key(7)]
    r.open("#6")
    assert r.fields() == texts
    assert r.shown_verses() == [v + 1 for v in shown]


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
    r.button("Show verse 2").click()


def assert_the_work_is_there(r):
    assert r.fields()[1] == "nowy wers"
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
    record = {"open": [0], "mine": ["dawny", "dawny wers"], "links": [["1"], ["3", "4"]]}
    r = reader().seed({key(chapter): record}).open(f"#{chapter}")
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
    assert r.shown_verses() == [1, 2]


# A storage that fails for a while

# Stands before the storage and fails as window.fault says: "getItem", "setItem", "both", or
# null for not at all. A page opens with the first fault; the empty page for seeding has none.
# With window.failing = [method, n] only the n-th call of that method fails, and with
# [method, n, true] every call from the n-th on.
FAULTY = """window.fault = location.href.endsWith('empty.html') ? null : FAULT;
window.calls = {getItem: 0, setItem: 0};
window.failing = location.href.endsWith('empty.html') ? [] : NTH;
for (const name of ['getItem', 'setItem']) {
  const real = Storage.prototype[name];
  Storage.prototype[name] = function (...args) {
    const now = ++window.calls[name];
    if ([name, 'both'].includes(window.fault)
        || (window.failing[0] === name
          && (window.failing[1] === now || (window.failing[2] && window.failing[1] < now)))) {
      throw new DOMException('out of order', 'QuotaExceededError');
    }
    return real.apply(this, args);
  };
}"""


def faulty(fault=None, nth=()):
    return FAULTY.replace("FAULT", json.dumps(fault)).replace("NTH", json.dumps(nth))


def set_fault(r, fault):
    r.page.evaluate("fault => { window.fault = fault }", fault)


def expect_notice(r, *chapters):
    """The notice names exactly these chapters; without any there is no notice."""
    notice = r.bar.get_by_text("Not saved")
    if chapters:
        names = ", ".join(map(str, chapters))
        expect(notice).to_have_text(
            f"Not saved: John {names}. This browser cannot store your work. "
            "Save it to a file before you close the page."
        )
        expect(notice).to_be_visible()
    else:
        expect(notice).not_to_be_visible()


def saved(r, chapter):
    """The chapter as it opens in a new tab, whose storage works."""
    return r.tab().open(f"#{chapter}")


# As an older page wrote it, with links.
PRECIOUS = {"open": [1], "mine": ["cenny tekst", "drugi"], "links": [["1", "2"], []]}


@pytest.mark.parametrize("fault", ["getItem", "both"])
@pytest.mark.parametrize("chapter", [1, 6])
def test_a_record_out_of_reach_at_the_opening_is_not_overwritten_later(reader, chapter, fault):
    r = reader(script=faulty(fault)).seed({key(chapter): PRECIOUS}).open(f"#{chapter}")
    r.expect_chapter(chapter)
    r.field(3).fill("wpisany w czasie awarii")
    set_fault(r, None)
    r.field(4).fill("wpisany po niej")
    after = saved(r, chapter)
    texts = ["cenny tekst", "drugi", "wpisany w czasie awarii", "wpisany po niej", ""]
    assert after.fields()[:5] == texts
    assert 2 in after.shown_verses()


def test_what_was_typed_counts_more_than_a_record_out_of_reach(reader):
    r = reader(script=faulty("getItem")).seed({key(6): PRECIOUS}).open("#6")
    r.field(2).fill("lepszy drugi")
    set_fault(r, None)
    r.field(3).fill("trzeci")
    assert saved(r, 6).fields()[:4] == ["cenny tekst", "lepszy drugi", "trzeci", ""]


def test_opening_a_verse_does_not_empty_a_record_that_was_out_of_reach(reader):
    r = reader(script=faulty("getItem")).seed({key(6): PRECIOUS}).open("#6")
    set_fault(r, None)
    r.button("Show verse 3").click()
    after = saved(r, 6)
    assert after.fields()[:3] == ["cenny tekst", "drugi", ""]
    assert 3 in after.shown_verses()


def test_opening_all_verses_does_not_empty_a_record_that_is_out_of_reach(reader):
    r = reader(script=faulty("getItem")).seed({key(6): PRECIOUS}).open("#6")
    r.button("Show translation").click()
    set_fault(r, None)
    r.field(3).fill("trzeci")
    after = saved(r, 6)
    assert after.fields()[:4] == ["cenny tekst", "drugi", "trzeci", ""]
    assert len(after.shown_verses()) == 71


def test_a_record_within_reach_again_is_taken_over_by_a_change_of_language(reader):
    # The click saves what waited, and so meets the record while the column is being changed.
    r = reader(script=faulty("getItem")).seed({key(6): PRECIOUS}).open("#6")
    r.button("Show translation").click()
    expect_notice(r, 6)
    set_fault(r, None)
    r.button("English").click()
    assert pressed(r) == ["English"]
    assert r.fields()[:3] == ["cenny tekst", "drugi", ""]
    assert len(r.texts("en")) == 71
    expect_notice(r)
    # A script error, which the fixture looks for, could also have stopped the saving.
    after = saved(r, 6)
    assert after.fields()[:3] == ["cenny tekst", "drugi", ""]
    assert len(after.shown_verses()) == 71
    assert pressed(after) == ["English"]


@pytest.mark.parametrize("fault", ["setItem", "getItem", "both"])
def test_unsaved_chapters_are_saved_with_the_next_save_that_works(reader, fault):
    r = reader(script=faulty()).open("#6")
    set_fault(r, fault)
    # Named in the order of the Gospel, neither as they were typed in nor as text ("10" < "6").
    for chapter, unsaved in [(6, [6]), (10, [6, 10]), (1, [1, 6, 10])]:
        r.go(f"#{chapter}")
        r.expect_chapter(chapter)
        r.field(2).fill(f"wers {chapter}")
        expect_notice(r, *unsaved)
    set_fault(r, None)
    r.go("#8")
    r.expect_chapter(8)
    expect_notice(r, 1, 6, 10)
    r.field(1).fill("działa")
    expect_notice(r)
    for chapter in (6, 10, 1):
        assert saved(r, chapter).fields()[1] == f"wers {chapter}"


def test_the_notice_drops_a_chapter_that_has_been_saved(reader):
    # A storage that is nearly full still takes a short chapter when it refuses a long one.
    refuse = """const real = Storage.prototype.setItem;
    window.refused = ['tripla-john-6', 'tripla-john-7'];
    Storage.prototype.setItem = function (key, text) {
      if (window.refused.includes(key)) throw new DOMException('full', 'QuotaExceededError');
      return real.call(this, key, text);
    };"""
    r = reader(script=refuse).open("#6")
    r.field(1).fill("szósty")
    r.go("#7")
    r.expect_chapter(7)
    r.field(1).fill("siódmy")
    expect_notice(r, 6, 7)
    r.page.evaluate("window.refused = ['tripla-john-7']")
    r.field(1).fill("siódmy, dalej")
    expect_notice(r, 7)
    assert saved(r, 6).fields()[0] == "szósty"


def type_unsaved(r, verse):
    """Types one letter in the field in use, the first that cannot be saved."""
    set_fault(r, "setItem")
    r.page.keyboard.type("a")
    expect_notice(r, 6)
    r.frames()
    assert r.in_focus() == f"My translation, verse {verse}"


@pytest.mark.parametrize("width", [375, 1440])
def test_the_notice_does_not_cover_the_field_in_use(reader, width):
    r = reader(width=width, height=700, script=faulty()).open("#6")
    r.field(10).focus()
    r.put_just_above_the_bar(r.field(10))
    height = r.box(r.bar)["height"]
    type_unsaved(r, 10)
    # Without a higher bar there would be nothing to get out of the way of.
    assert r.box(r.bar)["height"] > height + 10
    field = r.box(r.field(10))
    assert field["y"] >= 0
    # The height of the bar is a fraction of a pixel, and a page scrolls by whole ones.
    assert field["y"] + field["height"] < r.box(r.bar)["y"] + 1


@pytest.mark.parametrize("width", [375, 1440])
def test_the_notice_does_not_move_a_text_it_does_not_cover(reader, width):
    r = reader(width=width, height=700, script=faulty()).open("#6")
    r.field(10).focus()
    r.put_just_above_the_bar(r.field(10))
    r.page.evaluate("scrollBy(0, 200)")
    r.frames()
    before = r.scrolled()
    type_unsaved(r, 10)
    assert r.scrolled() == before


@pytest.mark.parametrize("width", [375, 1440, 1920])
def test_the_reader_is_told_while_work_is_unsaved(reader, width):
    r = reader(width=width, height=800, script=faulty()).open("#6")
    expect_notice(r)
    height = r.box(r.bar)["height"]
    r.field(1).fill("zapisane")
    expect_notice(r)
    assert r.box(r.bar)["height"] == height
    set_fault(r, "setItem")
    r.field(1).fill("niezapisane")
    expect_notice(r, 6)
    assert r.page.evaluate(OUTSIDE) == []
    # With a word described and with a hint, and in a chapter where nothing is unsaved.
    r.choose(1, 1)
    expect_notice(r, 6)
    r.go("#2")
    r.expect_chapter(2)
    r.hints_button(1).click()
    r.hint(1).click()
    expect_notice(r, 6)
    assert r.page.evaluate(OUTSIDE) == []
    set_fault(r, None)
    r.go("#6")
    r.expect_chapter(6)
    assert r.fields()[0] == "niezapisane"
    r.field(1).fill("znów zapisane")
    expect_notice(r)


def test_the_notice_is_announced_only_when_it_says_something_new(reader):
    r = reader(script=faulty()).open("#6")
    set_fault(r, "setItem")
    r.field(1).fill("a")
    expect_notice(r, 6)
    # A screen reader reads a live region out whenever something in it changes.
    assert r.bar.get_by_text("Not saved").evaluate("""notice => {
      const region = notice.closest('[role=status], [role=alert], [aria-live=polite], '
        + '[aria-live=assertive]');
      window.changes = 0;
      if (region) new MutationObserver(all => { window.changes += all.length })
        .observe(region, {childList: true, characterData: true, subtree: true});
      return !!region;
    }""")
    r.field(1).fill("ab")
    r.field(2).fill("c")
    r.greek(1, 1).hover()
    r.choose(1, 2)
    r.go("#7")
    r.expect_chapter(7)
    assert r.page.evaluate("changes") == 0
    r.field(1).fill("d")
    expect_notice(r, 6, 7)
    assert r.page.evaluate("changes") > 0
    r.page.evaluate("window.changes = 0")
    r.field(1).fill("de")
    r.go("#6")
    r.expect_chapter(6)
    r.field(1).fill("abc")
    expect_notice(r, 6, 7)
    assert r.page.evaluate("changes") == 0


@pytest.mark.parametrize("method", ["getItem", "setItem"])
def test_no_single_fault_of_the_storage_loses_work_in_silence(reader, method):
    # The same session over and over, with the first, the second... call failing, until the
    # session ends before the failure comes.
    old = {n: f"dawny {n}" for n in (1, 6, 7)}
    records = {key(n): {"open": [], "mine": [text]} for n, text in old.items()}
    for nth in range(1, 100):
        r = reader(script=faulty(nth=(method, nth))).seed(records).open("#6")
        r.field(2).fill("a6")
        r.button("Show verse 1").click()
        r.go("#7")
        r.field(2).fill("a7")
        r.go("#1")
        r.field(2).fill("a1")
        r.go("#6")
        r.expect_chapter(6)
        r.field(3).fill("b6")
        notice = r.bar.get_by_text("Not saved: John")
        told = re.findall(r"\d+", notice.text_content()) if notice.is_visible() else []
        for n, typed in {6: ["a6", "b6"], 7: ["a7", ""], 1: ["a1", ""]}.items():
            fields = saved(r, n).fields()
            assert fields[0] == old[n], (nth, n)
            assert str(n) in told or fields[1:3] == typed, (nth, n)
        calls = r.page.evaluate("method => calls[method]", method)
        r.context.close()
        if calls < nth:
            break
    assert 3 < nth < 99


# Two tabs


def test_a_newer_text_of_another_tab_is_shown_and_kept(reader):
    r = reader(script=faulty()).open("#6")
    r.field(1).fill("pierwsza karta")
    # A chapter that was once held in memory, and has been saved since.
    set_fault(r, "setItem")
    r.field(1).fill("pierwsza karta, dalej")
    set_fault(r, None)
    r.field(1).fill("pierwsza karta, koniec")
    r.go("#7")
    r.expect_chapter(7)
    other = saved(r, 6)
    assert other.fields()[0] == "pierwsza karta, koniec"
    other.field(1).fill("druga karta")
    r.go("#6")
    r.expect_chapter(6)
    assert r.fields()[0] == "druga karta"
    r.field(2).fill("znów pierwsza")
    assert saved(r, 6).fields()[:2] == ["druga karta", "znów pierwsza"]


@pytest.mark.parametrize("chapter", [1, 6])
def test_a_tab_takes_over_what_another_tab_saves_in_its_chapter(reader, chapter):
    r = reader().open(f"#{chapter}")
    other = r.tab().open(f"#{chapter}")
    other.field(1).fill("druga karta")
    other.button("Show verse 3").click()
    expect(r.field(1)).to_have_value("druga karta")
    expect(r.button("Hide verse 3")).to_be_visible()
    # One click, without typing, saves the whole chapter.
    r.button("Show verse 2").click()
    after = saved(r, chapter)
    assert after.fields()[0] == "druga karta"
    assert after.shown_verses() == [2, 3]


def test_taking_over_leaves_the_reader_in_the_field(reader):
    # Otherwise what is typed next in this tab would go nowhere.
    r = reader().open("#6")
    r.field(2).press_sequentially("moje ")
    other = r.tab().open("#6")
    other.field(1).fill("druga karta")
    expect(r.field(1)).to_have_value("druga karta")
    r.page.keyboard.type("słowa")
    assert r.fields()[:2] == ["druga karta", "moje słowa"]
    assert saved(r, 6).fields()[:2] == ["druga karta", "moje słowa"]


def test_typing_on_in_a_text_taken_over_keeps_that_text(reader):
    # What the field held when it got the focus is no longer the text in it.
    r = reader().open("#6")
    r.field(1).focus()
    other = r.tab().open("#6")
    other.field(1).fill("druga")
    other.field(1).fill("druga karta")
    expect(r.field(1)).to_have_value("druga karta")
    r.page.keyboard.press("End")
    r.page.keyboard.type(" dalej")
    assert saved(r, 6).fields()[0] == "druga karta dalej"


@pytest.mark.parametrize("links", LINKS.values(), ids=LINKS)
def test_text_that_an_older_page_saves_in_another_tab_is_taken_over(reader, links):
    # That tab was opened before the page was changed, and still writes links.
    r = reader().open("#7")
    r.go("#6")
    r.expect_chapter(6)
    r.field(2).fill("z tej karty")
    older = r.tab().open("#1")
    # The open chapter last: when it is heard of, the other one is there too.
    for chapter in (7, 6):
        record = {"open": [2], "mine": ["ze starej karty", "z tej karty"], "links": links}
        older.page.evaluate(
            "([key, text]) => localStorage.setItem(key, text)", [key(chapter), json.dumps(record)]
        )
    expect(r.field(1)).to_have_value("ze starej karty")
    expect(r.button("Hide verse 3")).to_be_visible()
    for chapter in (6, 7):
        r.go(f"#{chapter}")
        r.expect_chapter(chapter)
        r.field(4).fill("dalej")
        texts = ["ze starej karty", "z tej karty", "", "dalej"]
        assert r.fields()[:5] == [*texts, ""]
        record = r.record(chapter)
        assert set(record) == {"open", "mine"}
        assert record["open"] == [2]
        assert record["mine"][:4] == texts


def test_the_button_for_all_verses_follows_another_tab(reader):
    r = reader().open("#6")
    other = r.tab().open("#6")
    other.button("Show translation").click()
    expect(r.button("Hide translation")).to_be_visible()
    other.button("Hide verse 3").click()
    expect(r.button("Show translation")).to_be_visible()


def test_taking_over_leaves_the_word_pointed_at_lit(reader):
    r = reader().open("#6")
    r.greek(1, 1).hover()
    lit, words = r.lit(), r.bar_words()
    assert len(lit) == len(words) == 1
    r.tab().open("#6").field(2).fill("druga karta")
    expect(r.field(2)).to_have_value("druga karta")
    assert r.lit() == lit
    assert r.bar_words() == words


def test_taking_over_does_not_drop_unsaved_work(reader):
    r = reader(script=faulty()).open("#6")
    set_fault(r, "setItem")
    r.field(1).fill("niezapisane")
    r.page.evaluate("addEventListener('storage', () => { window.heard = true })")
    r.tab().open("#6").field(2).fill("druga karta")
    r.page.wait_for_function("window.heard")
    r.frames()
    assert r.fields()[0] == "niezapisane"


def test_a_tab_that_hears_nothing_of_another_keeps_what_it_saved(reader):
    # Not every browser sends the event between pages opened from disk.
    deaf = "addEventListener('storage', event => event.stopImmediatePropagation(), true);"
    r = reader(script=deaf).open("#6")
    r.field(1).fill("pierwsza karta")
    other = r.tab().open("#6")
    other.field(2).fill("druga karta")
    other.button("Show verse 3").click()
    # Otherwise this test would say nothing about a page that did not hear.
    r.frames()
    assert r.fields()[1] == ""
    r.field(4).fill("znów pierwsza")
    after = saved(r, 6)
    assert after.fields()[:5] == ["pierwsza karta", "druga karta", "", "znów pierwsza", ""]
    assert after.shown_verses() == [3]


@pytest.mark.parametrize("clear", ["localStorage.clear()", f"localStorage.removeItem('{key(6)}')"])
def test_work_on_the_screen_outlives_a_storage_that_was_cleared(reader, clear):
    r = reader().open("#6")
    r.field(1).fill("na ekranie")
    r.button("Show verse 2").click()
    r.page.evaluate("addEventListener('storage', () => { window.heard = true })")
    r.tab().open("#7").page.evaluate(clear)
    r.page.wait_for_function("window.heard")
    r.frames()
    assert key(6) not in r.storage()
    assert r.fields()[0] == "na ekranie"
    r.field(3).fill("dalej")
    after = saved(r, 6)
    assert after.fields()[:3] == ["na ekranie", "", "dalej"]
    assert after.shown_verses() == [2]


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
        r.seed({key(chapter): stored, LANGUAGE: stored})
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
        assert set(r.record(chapter)) == {"open", "mine"}
        r.open(f"#{chapter}")
        shown = r.fields()
        assert shown[24] == "nowy"
        for now, text in zip(shown[:24], texts[:24], strict=True):
            assert text is None or now == as_in_a_field(text)
        assert r.errors == []

    try:
        check()
    finally:
        r.context.close()
