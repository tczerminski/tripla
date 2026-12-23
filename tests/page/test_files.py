"""The reader's work in a file: saved, opened again, shared. Opening replaces all of it, so here
is the place to lose it."""

import json
import re

import pytest
from hypothesis import event, example, given, settings
from hypothesis import strategies as st
from playwright.sync_api import expect

from pages import gospel
from reader import OUTSIDE, Reader
from test_saved import (
    BLOCKED,
    LANGUAGE,
    LINKS,
    TEXT,
    as_in_a_field,
    expect_notice,
    faulty,
    key,
    pressed,
    saved,
    set_fault,
)

VERSES = {n: [len(v["greek"]) for v in verses] for n, verses in gospel().items()}

AWKWARD = [
    "dwa\nwiersze\n\n\"cudzysłów\" i 'drugi' \\ \\n",
    "👩‍👩‍👧 𝔸 e\u0301 \u2028 \u202e \u0000 koniec",
    "Ἐν ἀρχῇ ἦν ὁ Λόγος",
    "</script><script>boom()</script><!-- <img src=x onerror=boom()> &amp; ${boom()}",
    "długi " + "x" * 20000,
]


def file_of(chapters, /, **changes):
    """What a file holds, for chapters given as {number: texts}."""
    whole = {
        "format": "tripla",
        "version": 1,
        "saved": "2026-12-20T10:00:00.000Z",
        "chapters": {str(n): {"mine": list(mine)} for n, mine in chapters.items()},
    }
    return whole | changes


def record(mine, opened=()):
    return {"open": list(opened), "mine": list(mine)}


def trimmed(texts):
    texts = list(texts)
    while texts and texts[-1] == "":
        texts.pop()
    return texts


def content(chapter):
    """The texts of a chapter without the empty ones at its end, which need not be written."""
    return trimmed(as_in_a_field(text) for text in chapter.get("mine", []))


def contents(chapters):
    """The chapters that hold anything, by number."""
    found = {int(n): content(chapter) for n, chapter in chapters.items()}
    return {n: texts for n, texts in found.items() if texts}


def records(r):
    return {
        k.removeprefix("tripla-john-"): json.loads(text)
        for k, text in r.storage().items()
        if k.startswith("tripla-john-")
    }


def assert_replaced(r, file):
    """The storage holds the work of this file and no other, and every verse is covered."""
    stored = records(r)
    assert contents(stored) == contents(file["chapters"])
    assert [n for n, chapter in stored.items() if chapter["open"]] == []


def open_file(r, file):
    """Opens a file over the work that is here, without saving that work."""
    r.my_work().choose_file(file)
    r.expect_dialog("Save your current work first?")
    r.in_dialog("Open without saving").click()
    r.expect_dialog("Opened")


def close(r):
    r.page.keyboard.press("Escape")
    expect(r.dialog).to_have_count(0)


def was_opened(r):
    """What came of an opening. Which write was refused does not tell: without the note of the day
    of the last copy, which is a write too, the work is still opened."""
    title = r.dialog.get_by_role("heading")
    expect(title).to_have_text(re.compile("^(The file could not be opened|Opened)"))
    return title.text_content().startswith("Opened")


def cannot_store(r):
    r.expect_dialog(
        "The file could not be opened", "This browser cannot store it. Nothing was changed."
    )


def assert_put_back(r, before):
    """The storage is as it was, but for empty records of chapters that had none: with those,
    another tab lets go of what it read before the opening was given up."""
    now = r.storage()
    assert {k: text for k, text in now.items() if k in before} == before
    for k in set(now) - set(before):
        assert k in map(key, VERSES), k
        assert content(json.loads(now[k])) == [], k
        assert json.loads(now[k]).get("open", []) == [], k


def refused(r):
    r.expect_dialog(
        "This file cannot be opened",
        "It is not a Tripla file, or it is damaged. Nothing was changed.",
    )


# Work in three chapters, with opened verses, and another work to put in its place. Chapter 6 is
# in both, 1 and 10 only in the first, 2 and 21 only in the second. The record of chapter 1 is one
# that an older page has written, with links.
HERE = {
    key(1): record(["Na początku było Słowo", "Ono było"], [0, 4]) | {"links": [["1", "", "4,5"]]},
    key(6): record(["Potem odszedł", "", "trzeci"], [1]),
    key(10): record(["", "dziesiąty"]),
}
OTHER = file_of(
    {
        2: ["Trzeciego dnia"],
        6: ["Po tym", "szedł tłum"],
        21: [""] * 24 + ["ostatni"],
    }
)


# My work


def test_the_dialog_says_how_much_there_is_and_gives_the_focus_back(reader):
    r = reader().open("#6")
    r.my_work()
    # The rest of the page is out of reach while the dialog is open.
    assert r.dialog.evaluate("dialog => dialog.matches('dialog:modal')")
    r.expect_dialog("My work", "kept only in this browser")
    expect(r.dialog.get_by_text("Your translation: nothing yet.", exact=True)).to_be_visible()
    assert r.dialog.get_by_role("button").all_text_contents() == ["Open from file", "Close"]
    r.in_dialog("Close").click()
    expect(r.dialog).to_have_count(0)
    expect(r.button("My work")).to_be_focused()

    r.field(1).fill("Potem")
    r.my_work().expect_dialog("My work", "1 chapter, 1 verse", "kept only in this browser")
    expect(r.dialog).not_to_contain_text("1 verses")
    close(r)
    expect(r.button("My work")).to_be_focused()
    r.field(3).fill("trzeci")
    r.go("#10")
    r.expect_chapter(10)
    r.field(2).fill("drugi")
    r.button("My work").press("Enter")
    said = "Your translation: 2 chapters, 3 verses."
    expect(r.dialog.get_by_text(said, exact=True)).to_be_visible()
    names = r.dialog.get_by_role("button").all_text_contents()
    assert [name for name in names if name != "Share"] == [
        "Save to file",
        "Open from file",
        "Close",
    ]


def test_opened_verses_and_emptied_texts_are_no_work(reader):
    r = reader().open("#6")
    r.button("Show translation").click()
    r.field(1).fill("Potem")
    r.field(1).fill("")
    r.my_work().expect_dialog("My work", "nothing yet")
    # So a file opens at once, and what was uncovered is covered again.
    r.choose_file(OTHER)
    r.expect_dialog("Opened", "3 chapters, 4 verses")
    assert_replaced(r, OTHER)
    assert r.shown_verses() == []
    assert r.fields()[:3] == ["Po tym", "szedł tłum", ""]


def test_a_text_of_spaces_is_no_work(reader):
    r = reader().open("#6")
    r.field(1).fill("  \n\u00a0")
    r.my_work().expect_dialog("My work", "nothing yet")
    assert r.dialog.get_by_role("button").all_text_contents() == ["Open from file", "Close"]
    close(r)
    r.go("#7")
    r.expect_chapter(7)
    r.field(1).fill(" ")
    r.field(2).fill("drugi")
    r.my_work().expect_dialog("My work", "1 chapter, 1 verse")
    _, text = r.save_file()
    assert list(json.loads(text)["chapters"]) == ["7"]
    close(r)
    r.field(2).fill("")
    r.my_work().choose_file(OTHER)
    r.expect_dialog("Opened")
    assert_replaced(r, OTHER)


@pytest.mark.parametrize("width", [375, 1440, 1920])
def test_every_step_fits_in_the_window(reader, width):
    share = SHARE.replace("ACCEPTS", "true").replace("OUTCOME", "")
    r = reader(width=width, height=700, script=share).seed(HERE).open("#6")

    def fits():
        assert r.page.evaluate(OUTSIDE) == []
        assert r.page.evaluate("document.documentElement.scrollWidth") <= width
        dialog = r.box(r.dialog)
        assert dialog["y"] >= 0 and dialog["y"] + dialog["height"] <= 700
        assert abs(dialog["x"] + dialog["width"] / 2 - width / 2) <= 10
        for button in r.dialog.get_by_role("button").all():
            assert r.box(button)["height"] >= 44

    r.my_work()
    fits()
    r.choose_file("not a file of ours")
    refused(r)
    fits()
    r.choose_file(OTHER, "Choose another file")
    r.expect_dialog("Save your current work first?")
    fits()
    r.save_file("Save and open")
    r.expect_dialog("Is the file saved?")
    fits()
    r.in_dialog("It is there, open the other file").click()
    r.expect_dialog("Opened")
    fits()


# The file


@pytest.mark.parametrize(
    ("zone", "now", "day"),
    [
        ("Europe/Warsaw", "2026-12-22T16:00:00.000Z", "2026-12-22"),
        # Already tomorrow there, and still yesterday.
        ("Pacific/Auckland", "2026-12-31T16:00:00.000Z", "2027-01-01"),
        ("America/Los_Angeles", "2027-01-05T03:00:00.000Z", "2027-01-04"),
    ],
)
def test_the_file_holds_every_chapter_with_text_and_nothing_else(reader, zone, now, day):
    r = reader(zone=zone).seed(
        # The last two have no text: one is only uncovered, the other was emptied and has nothing
        # but links from an older page.
        HERE | {key(3): record([], [0]), key(4): record(["", ""]) | {"links": [["1"]]}}
    )
    r.page.clock.set_fixed_time(now)
    r.open("#7")
    before = r.storage()
    r.button("English").click()
    r.my_work()
    name, text = r.save_file()
    assert name == f"tripla-john-{day}.txt"
    r.expect_dialog("My work", name)
    file = json.loads(text)
    chapters = file.pop("chapters")
    assert file == {"format": "tripla", "version": 1, "saved": now, "review": {"items": {}}}
    assert list(chapters) == ["1", "6", "10"]
    assert all(set(chapter) == {"mine"} for chapter in chapters.values())
    assert contents(chapters) == {n: content(HERE[key(n)]) for n in (1, 6, 10)}
    assert r.storage() == before | {LANGUAGE: r.storage()[LANGUAGE]}


def test_awkward_texts_come_back_in_another_browser(reader):
    r = reader().open("#6")
    for verse, text in enumerate(AWKWARD, 1):
        r.field(verse).fill(text)
    typed = r.fields()
    _, text = r.my_work().save_file()

    other = reader().open("#6")
    other.my_work().choose_file(text)
    # Nothing is here that could be lost, so nothing is asked.
    other.expect_dialog("Opened", "1 chapter, 5 verses")
    other.in_dialog("Done").click()
    expect(other.dialog).to_have_count(0)
    expect(other.button("My work")).to_be_focused()
    for _ in range(2):
        assert other.fields() == typed
        expect(other.page.locator("main img, main script")).to_have_count(0)
        other.open("#6")


@pytest.mark.parametrize("reason", BLOCKED)
def test_work_that_cannot_be_stored_is_in_the_file_and_a_file_cannot_replace_it(reader, reason):
    r = reader(script=BLOCKED[reason]).open("#6")
    r.field(1).fill("Potem odszedł")
    r.go("#10")
    r.expect_chapter(10)
    r.field(2).fill("dziesiąty")
    r.my_work().expect_dialog("My work", "2 chapters, 2 verses")
    _, text = r.save_file()
    held = {6: ["Potem odszedł"], 10: ["", "dziesiąty"]}
    assert contents(json.loads(text)["chapters"]) == held
    # Whether that file is kept, the page cannot know.
    expect_notice(r, 6, 10)

    r.choose_file(OTHER)
    r.expect_dialog("Save your current work first?")
    r.in_dialog("Open without saving").click()
    cannot_store(r)
    close(r)
    expect_notice(r, 6, 10)
    assert r.fields()[:3] == ["", "dziesiąty", ""]
    r.go("#6")
    r.expect_chapter(6)
    assert r.fields()[:3] == ["Potem odszedł", "", ""]


def test_the_file_holds_what_another_tab_has_saved(reader):
    # The first tab has read both chapters, and it does not hear of the change.
    deaf = "addEventListener('storage', event => event.stopImmediatePropagation(), true);"
    r = reader(script=deaf).seed(HERE).open("#6")
    r.go("#10")
    r.expect_chapter(10)
    saved(r, 6).field(1).fill("nowszy")
    saved(r, 10).field(1).fill("też nowszy")
    _, text = r.my_work().save_file()
    chapters = contents(json.loads(text)["chapters"])
    assert chapters[6] == ["nowszy", "", "trzeci"]
    assert chapters[10] == ["też nowszy", "dziesiąty"]


# Reading the record of a chapter named in window.unreadable fails.
UNREADABLE = """const real = Storage.prototype.getItem;
window.unreadable = CHAPTERS;
Storage.prototype.getItem = function (key) {
  if (window.unreadable.some(n => key === `tripla-john-${n}`)) {
    throw new DOMException('denied', 'SecurityError');
  }
  return real.call(this, key);
};"""


def unreadable(*chapters):
    return UNREADABLE.replace("CHAPTERS", json.dumps(chapters))


@pytest.mark.parametrize(
    ("chapters", "told"),
    [
        ((6,), "John 6 could not be read and is not in the file."),
        # In the order of the Gospel, not of the text ("10" < "6").
        ((10, 6), "John 6, 10 could not be read and are not in the file."),
    ],
)
def test_chapters_that_cannot_be_read_are_said_to_be_missing_from_the_file(reader, chapters, told):
    share = SHARE.replace("ACCEPTS", "true").replace("OUTCOME", "")
    r = reader(script=unreadable(*chapters) + share).seed(HERE).open("#1")
    before = r.storage()
    r.my_work().expect_dialog("My work", told)
    name, text = r.save_file()
    r.expect_dialog("My work", name, told)
    there = [n for n in (1, 6, 10) if n not in chapters]
    assert contents(json.loads(text)["chapters"]) == {n: content(HERE[key(n)]) for n in there}
    r.in_dialog("Share").click()
    r.page.wait_for_function("shared.length")
    r.frames()
    assert json.loads(r.page.evaluate("shared[0][2]"))["chapters"] == json.loads(text)["chapters"]
    r.expect_dialog("My work", told)
    close(r)
    # As soon as they can be read, they are in the file.
    r.page.evaluate("window.unreadable = []")
    r.my_work()
    expect(r.dialog).not_to_contain_text("could not be read")
    _, text = r.save_file()
    expect(r.dialog).not_to_contain_text("could not be read")
    assert set(json.loads(text)["chapters"]) == {"1", "6", "10"}
    assert r.storage() == before


def test_a_chapter_read_before_the_storage_failed_is_in_the_file(reader):
    r = reader(script=unreadable()).seed(HERE).open("#6")
    r.page.evaluate("window.unreadable = [6, 10]")
    r.my_work().expect_dialog("My work", "John 10 could not be read and is not in the file.")
    _, text = r.save_file()
    chapters = contents(json.loads(text)["chapters"])
    assert chapters == {n: content(HERE[key(n)]) for n in (1, 6)}


# Opening replaces everything


def test_an_opened_file_replaces_the_whole_translation(reader):
    r = reader().seed(HERE).open("#6:2")
    r.button("English").click()
    r.button("Show meaning").click()
    r.go("#1")
    r.expect_chapter(1)
    r.go("#6:2")
    r.expect_chapter(6)
    address = r.page.url
    r.my_work().choose_file(OTHER)
    r.expect_dialog("Save your current work first?", "3 chapters, 5 verses", "3 chapters, 4 verses")
    r.expect_dialog("Save your current work first?", "20 December 2026")
    assert r.dialog.get_by_role("button").all_text_contents() == [
        "Save and open",
        "Open without saving",
        "Cancel",
    ]
    r.in_dialog("Open without saving").click()
    r.expect_dialog("Opened", "3 chapters, 4 verses")
    close(r)
    expect(r.button("My work")).to_be_focused()
    assert_replaced(r, OTHER)
    # A chapter that is now empty is stored so: a missing record would be written again.
    assert {key(1), key(10)} <= set(r.storage())

    assert r.page.url == address
    assert pressed(r) == ["English"]
    expect(r.button("Hide meaning")).to_be_visible()
    r.expect_chapter(6)
    for _ in range(2):
        for chapter, texts in [
            (1, []),
            (2, ["Trzeciego dnia"]),
            (6, ["Po tym", "szedł tłum"]),
            (10, []),
            (21, [""] * 24 + ["ostatni"]),
        ]:
            r.go(f"#{chapter}")
            r.expect_chapter(chapter)
            verses = len(VERSES[chapter])
            assert r.fields() == texts + [""] * (verses - len(texts))
            assert r.shown_verses() == []
        r.go("#6")
        r.expect_chapter(6)
        assert pressed(r) == ["English"]
        r.page.reload()
    assert_replaced(r, OTHER)


def test_what_is_typed_after_opening_joins_the_opened_work(reader):
    r = reader().seed(HERE).open("#6")
    open_file(r, OTHER)
    close(r)
    r.field(1).press("End")
    r.page.keyboard.type(" dalej")
    r.go("#1")
    r.expect_chapter(1)
    r.field(5).fill("nowy")
    after = contents(records(r))
    assert after.pop(1) == ["", "", "", "", "nowy"]
    assert after.pop(6) == ["Po tym dalej", "szedł tłum"]
    assert set(after) == {2, 21}


def test_saving_first_keeps_the_old_work_in_a_file_that_brings_it_back(reader):
    r = reader().seed(HERE).open("#6")
    before = r.storage()
    r.my_work().choose_file(OTHER)
    r.expect_dialog("Save your current work first?")
    name, text = r.save_file("Save and open")
    r.expect_dialog("Is the file saved?", name)
    assert r.dialog.get_by_role("button").all_text_contents() == [
        "It is there, open the other file",
        "Cancel",
    ]
    # Until the reader has looked, nothing is replaced.
    assert r.storage() == before
    assert r.writes() == []
    assert r.fields()[0] == "Potem odszedł"
    r.in_dialog("It is there, open the other file").click()
    r.expect_dialog("Opened", "3 chapters, 4 verses")
    close(r)
    assert_replaced(r, OTHER)

    open_file(r, text)
    r.expect_dialog("Opened", "3 chapters, 5 verses")
    close(r)
    assert contents(records(r)) == {n: content(HERE[key(n)]) for n in (1, 6, 10)}
    assert r.fields()[:3] == ["Potem odszedł", "", "trzeci"]


@pytest.mark.parametrize("change", ["a new verse", "another text"])
@pytest.mark.parametrize("chapter", [6, 10])
def test_work_changed_after_it_was_saved_is_not_replaced(reader, chapter, change):
    # In another tab: here the dialog is in the way. Chapter 6 is open in this tab, 10 is not.
    r = reader().seed(HERE).open("#6")
    r.my_work().choose_file(OTHER)
    r.expect_dialog("Save your current work first?", "3 chapters, 5 verses")
    r.save_file("Save and open")
    r.expect_dialog("Is the file saved?")
    other = r.tab().open(f"#{chapter}")
    if change == "a new verse":
        other.field(5).fill("później")
        now = "3 chapters, 6 verses"
    else:
        # As many verses as before, so the numbers do not tell.
        other.field({6: 3, 10: 2}[chapter]).fill("zmieniony")
        now = "3 chapters, 5 verses"
    before = r.storage()
    r.in_dialog("It is there, open the other file").click()
    r.expect_dialog("Save your current work first?", now, "3 chapters, 4 verses")
    assert r.writes() == []
    assert r.storage() == before
    # The second copy holds the change, and nothing has changed since.
    _, text = r.save_file("Save and open")
    chapters = contents(json.loads(text)["chapters"])
    assert chapters == contents({n: c for n, c in records(r).items() if n in ("1", "6", "10")})
    assert chapters[chapter] != content(HERE[key(chapter)])
    r.in_dialog("It is there, open the other file").click()
    r.expect_dialog("Opened", "3 chapters, 4 verses")
    assert_replaced(r, OTHER)


def test_cancelling_at_any_step_changes_nothing(reader):
    r = reader(script=faulty()).seed(HERE).open("#6")
    set_fault(r, "setItem")
    r.field(2).fill("niezapisany")
    set_fault(r, None)
    before = r.storage()

    def unchanged():
        expect(r.dialog).to_have_count(0)
        expect(r.button("My work")).to_be_focused()
        assert r.writes() == []
        assert r.storage() == before
        assert r.fields()[:4] == ["Potem odszedł", "niezapisany", "trzeci", ""]
        assert r.shown_verses() == [2]
        expect_notice(r, 6)

    def nothing_chosen():
        # The window for choosing a file was closed.
        with r.page.expect_file_chooser() as chosen:
            r.in_dialog("Open from file").click()
        chosen.value.set_files([])
        r.frames()
        r.expect_dialog("My work")

    def ask():
        r.choose_file(OTHER)
        r.expect_dialog("Save your current work first?")

    def damaged():
        r.choose_file("{")
        refused(r)

    def save():
        ask()
        r.save_file("Save and open")
        r.expect_dialog("Is the file saved?")

    for step, button in [
        (nothing_chosen, "Close"),
        (damaged, "Cancel"),
        (ask, "Cancel"),
        (save, "Cancel"),
    ]:
        for way in (r.in_dialog(button).click, lambda: r.page.keyboard.press("Escape")):
            r.my_work()
            step()
            way()
            unchanged()
    # After all that the same file can still be opened.
    open_file(r, OTHER)
    close(r)
    assert_replaced(r, OTHER)
    expect_notice(r)


# All or nothing


def fail_at(r, method, nth, and_after=False):
    """The nth call of this method from now on fails, or also every call after it."""
    r.page.evaluate(
        "failing => { window.calls[failing[0]] = 0; window.failing = failing }",
        [method, nth, and_after],
    )


def test_a_write_refused_at_any_moment_leaves_everything_as_it_was(reader):
    # One of the old records is damaged, and that too stays as it is.
    old = {k: json.dumps(v) for k, v in HERE.items()} | {key(3): '{"mine":["ur'}
    r = reader(script=faulty()).seed(old).open("#6")
    # In use, so in memory too, and not only in the storage.
    r.go("#1")
    r.expect_chapter(1)
    r.go("#6")
    r.expect_chapter(6)
    before = r.storage()
    for nth in range(1, 100):
        r.my_work().choose_file(OTHER)
        r.expect_dialog("Save your current work first?")
        fail_at(r, "setItem", nth)
        r.in_dialog("Open without saving").click()
        if was_opened(r):
            break
        cannot_store(r)
        close(r)
        assert_put_back(r, before)
        assert r.fields()[:4] == ["Potem odszedł", "", "trzeci", ""], nth
        assert r.shown_verses() == [2], nth
        expect_notice(r)
    # Five chapters change, so there were at least five moments to fail at.
    assert 5 < nth < 99
    r.expect_dialog("Opened")
    assert_replaced(r, OTHER)


def test_after_a_refused_write_the_old_work_goes_on(reader):
    r = reader(script=faulty()).seed(HERE).open("#6")
    r.go("#1")
    r.expect_chapter(1)
    r.my_work().choose_file(OTHER)
    r.expect_dialog("Save your current work first?")
    fail_at(r, "setItem", 5)
    r.in_dialog("Open without saving").click()
    cannot_store(r)
    close(r)
    assert r.fields()[:3] == ["Na początku było Słowo", "Ono było", ""]
    assert r.shown_verses() == [1, 5]
    r.field(3).fill("dalej")
    r.go("#6")
    r.expect_chapter(6)
    r.field(4).fill("i dalej")
    now = contents(records(r))
    assert now == {
        1: ["Na początku było Słowo", "Ono było", "dalej"],
        6: ["Potem odszedł", "", "trzeci", "i dalej"],
        10: content(HERE[key(10)]),
    }
    r.go("#2")
    r.expect_chapter(2)
    assert set(r.fields()) == {""}


# As FAULTY does with the other two; the page removes a record only to give up an opening.
NO_REMOVAL = """window.removes = false;
const realRemove = Storage.prototype.removeItem;
Storage.prototype.removeItem = function (key) {
  if (!window.removes) throw new DOMException('out of order', 'SecurityError');
  return realRemove.call(this, key);
};"""


@pytest.mark.parametrize("removal", ["", NO_REMOVAL], ids=["removals work", "removals fail"])
def test_work_that_cannot_be_put_back_stays_in_memory_as_unsaved(reader, removal):
    # The storage refuses one write and everything after it, the old records too.
    several = ["pierwszy z pliku", "drugi z pliku", "trzeci z pliku"]
    file = file_of(dict.fromkeys((2, 6, 21), several))
    r = reader(script=faulty() + removal).seed(HERE).open("#6")
    old = {n: content(HERE[key(n)]) for n in (1, 6, 10)}
    for nth in range(1, 100):
        r.my_work().choose_file(file)
        r.expect_dialog("Save your current work first?")
        fail_at(r, "setItem", nth, and_after=True)
        r.page.evaluate("window.removes = false")
        r.in_dialog("Open without saving").click()
        if was_opened(r):
            break
        r.expect_dialog("The file could not be opened", "This browser cannot store it.")
        close(r)
        stored = contents(records(r))
        lost = {n for n in old.keys() | stored.keys() if stored.get(n) != old.get(n)}
        notice = r.bar.get_by_text("Not saved: John")
        told = re.findall(r"\d+", notice.text_content()) if notice.is_visible() else []
        assert lost <= set(map(int, told)), nth
        for chapter in (2, 1, 10, 6):
            r.go(f"#{chapter}")
            r.expect_chapter(chapter)
            assert trimmed(r.fields()) == old.get(chapter, []), (nth, chapter)
        assert r.shown_verses() == [2], nth
        # The storage works again, and the next change brings all of it back there.
        r.page.evaluate("window.failing = []; window.removes = true")
        r.field(4).fill(f"po awarii {nth}")
        expect_notice(r)
        old[6] = ["Potem odszedł", "", "trzeci", f"po awarii {nth}"]
        assert contents(records(r)) == old, nth
    assert 5 < nth < 99
    assert_replaced(r, file)


# A storage that is nearly full: chapter 7 has room for its old short record and no longer one.
NEARLY_FULL = """const real = Storage.prototype.setItem;
window.room = 200;
Storage.prototype.setItem = function (key, text) {
  if (key === 'tripla-john-7' && text.length > window.room) {
    throw new DOMException('full', 'QuotaExceededError');
  }
  return real.call(this, key, text);
};"""


def test_work_held_in_memory_outlives_a_file_that_could_not_be_opened(reader):
    # An older text of the chapter is in the storage and must not come forward either.
    seventh = {key(7): record(["dawny", "dawny wers"])}
    r = reader(script=NEARLY_FULL).seed(HERE | seventh).open("#7")
    long = "tylko w pamięci" + " i dalej" * 30
    r.field(2).fill("")
    r.field(1).fill(long)
    r.button("Show verse 3").click()
    before = r.storage()
    file = file_of({6: ["inny"], 7: ["z pliku " * 30], 8: ["ósmy"]})
    for chapter in (7, 6):
        r.go(f"#{chapter}")
        r.expect_chapter(chapter)
        r.my_work().expect_dialog("My work", "4 chapters, 6 verses")
        r.choose_file(file)
        r.expect_dialog("Save your current work first?", "4 chapters, 6 verses")
        r.in_dialog("Open without saving").click()
        cannot_store(r)
        close(r)
        assert_put_back(r, before)
        expect_notice(r, 7)
    r.go("#7")
    r.expect_chapter(7)
    assert r.fields()[:2] == [long, ""]
    assert r.shown_verses() == [3]
    r.page.evaluate("window.room = Infinity")
    r.field(2).fill("zapisany")
    expect_notice(r)
    after = saved(r, 7)
    assert after.fields()[:3] == [long, "zapisany", ""]


def test_work_held_in_memory_does_not_come_back_after_a_file_was_opened(reader):
    r = reader(script=faulty()).seed(HERE).open("#6")
    set_fault(r, "setItem")
    r.field(1).fill("tylko w pamięci")
    r.button("Show verse 1").click()
    r.go("#7")
    r.expect_chapter(7)
    r.field(1).fill("też tylko w pamięci")
    expect_notice(r, 6, 7)
    set_fault(r, None)
    open_file(r, OTHER)
    close(r)
    expect_notice(r)
    assert_replaced(r, OTHER)
    assert set(r.fields()) == {""}
    r.field(2).fill("nowy")
    r.go("#6")
    r.expect_chapter(6)
    assert r.fields()[:3] == ["Po tym", "szedł tłum", ""]
    assert r.shown_verses() == []
    r.field(3).fill("nowy")
    after = contents(records(r))
    assert after[6] == ["Po tym", "szedł tłum", "nowy"]
    assert after[7] == ["", "nowy"]


def test_old_work_that_filled_the_storage_can_be_put_back(reader):
    # The storage has room for one long text and not for two. When the file is refused, its first
    # long text already lies where the old one has to return.
    small = """const real = Storage.prototype.setItem;
    Storage.prototype.setItem = function (key, text) {
      const others = Object.keys(localStorage).filter(k => k !== key);
      const taken = others.reduce((sum, k) => sum + localStorage[k].length, 0);
      if (taken + text.length > 50000) throw new DOMException('full', 'QuotaExceededError');
      return real.call(this, key, text);
    };"""
    long = "x" * 30000
    for old, new in [(1, (2, 3)), (21, (1, 2)), (6, (5, 7))]:
        # The first long text of the file replaces a short one, so its key was there before.
        records_before = {key(old): record([long]), key(new[0]): record(["krótki"])}
        r = reader(script=small).seed(records_before).open(f"#{old}")
        before = r.storage()
        r.my_work().choose_file(file_of({n: [long] for n in new}))
        r.expect_dialog("Save your current work first?")
        r.in_dialog("Open without saving").click()
        cannot_store(r)
        assert_put_back(r, before)
        assert r.fields()[0] == long
        close(r)
        expect_notice(r)


def test_a_record_that_cannot_be_read_is_not_replaced(reader):
    # What is in it can be neither shown nor saved nor put back.
    r = reader(script=unreadable(10)).seed(HERE).open("#6")
    before = r.storage()
    r.my_work().choose_file(OTHER)
    r.expect_dialog("Save your current work first?")
    r.in_dialog("Open without saving").click()
    cannot_store(r)
    close(r)
    assert r.storage() == before
    assert r.fields()[0] == "Potem odszedł"


def test_a_record_that_cannot_be_read_is_not_taken_for_no_work(reader):
    r = reader(script=unreadable(10)).seed({key(10): HERE[key(10)]}).open("#6")
    before = r.storage()
    r.my_work().choose_file(OTHER)
    cannot_store(r)
    assert r.storage() == before


# Other tabs


def test_opening_a_file_leaves_the_unsaved_work_of_another_tab(reader):
    # Nobody else has it: it is not in the file saved here either.
    r = reader(script=faulty()).seed(HERE).open("#6")
    set_fault(r, "setItem")
    r.field(3).fill("niezapisany")
    expect_notice(r, 6)
    other = r.tab().open("#1")
    open_file(other, OTHER)
    expect(r.field(1)).to_have_value("Po tym")
    assert r.fields()[:4] == ["Po tym", "szedł tłum", "niezapisany", ""]
    set_fault(r, None)
    r.field(4).fill("dalej")
    expect_notice(r)
    after = contents(records(r))
    assert after[6] == ["Po tym", "szedł tłum", "niezapisany", "dalej"]
    assert set(after) == {2, 6, 21}


@pytest.mark.parametrize("hears", [True, False])
def test_other_tabs_show_the_opened_work_and_do_not_bring_the_old_back(reader, hears):
    deaf = "addEventListener('storage', event => event.stopImmediatePropagation(), true);"
    r = reader(script=None if hears else deaf).seed(HERE).open("#10")
    # This tab has read three chapters; 1 and 10 are not in the file.
    r.go("#1")
    r.expect_chapter(1)
    r.go("#6")
    r.expect_chapter(6)
    third = r.tab().open("#1")
    assert third.fields()[0] == "Na początku było Słowo"
    other = r.tab().open("#6")
    open_file(other, OTHER)
    if hears:
        expect(r.field(1)).to_have_value("Po tym")
        assert r.fields()[:4] == ["Po tym", "szedł tłum", "", ""]
        assert r.shown_verses() == []
    # One click saves the whole chapter.
    r.button("Show verse 5").click()
    assert r.fields()[:4] == ["Po tym", "szedł tłum", "", ""]
    for chapter in (1, 10):
        r.go(f"#{chapter}")
        r.expect_chapter(chapter)
        r.button("Show verse 3").click()
        assert set(r.fields()) == {""}
    expect(third.field(1)).to_have_value("")
    third.button("Show verse 4").click()
    assert contents(records(r)) == contents(OTHER["chapters"])
    opened = {n: chapter["open"] for n, chapter in records(r).items() if chapter["open"]}
    assert opened == {"6": [4], "1": [2, 3], "10": [2]}


# Files that are not to be trusted


def with_chapter(n, **chapter):
    return file_of({}, chapters={n: {"mine": ["a"]} | chapter})


SOUND = json.dumps(file_of({6: ["dobry"]}))
BAD = {
    "nothing": "",
    "a text": "Na początku było Słowo",
    "bytes": bytes(range(256)),
    "cut short": SOUND[:-1],
    "more after the end": SOUND + "x",
    "a script": "<script>boom()</script>",
    "code": f"boom(), {SOUND}",
    "null": "null",
    "a number": "5",
    "a list": f"[{SOUND}]",
    "only braces": "{}",
    "another format": file_of({}, format="tripla2"),
    "no version": {k: v for k, v in json.loads(SOUND).items() if k != "version"},
    "a later version": json.loads(SOUND) | {"version": 2},
    "a version in quotes": json.loads(SOUND) | {"version": "1"},
    "no chapters": {k: v for k, v in json.loads(SOUND).items() if k != "chapters"},
    "no chapters in it": file_of({}),
    "a chapter without mine": file_of({}, chapters={"6": {"links": [["1"]]}}),
    "an empty chapter": file_of({}, chapters={"6": {}}),
    "chapters null": file_of({}, chapters=None),
    "chapters in a list": file_of({}, chapters=[{"mine": ["a"]}]),
    "chapters a text": file_of({}, chapters="6"),
    **{
        f"chapter {n!r}": with_chapter(n)
        for n in ["0", "22", "-1", "06", "6.0", "6e0", " 6", "", "x", "length", "constructor"]
        + ["__proto__", "<img src=x onerror=boom()>"]
    },
    **{f"a chapter that is {c!r}": file_of({}, chapters={"6": c}) for c in (None, "a", 5, ["a"])},
    **{f"mine {m!r}": with_chapter("6", mine=m) for m in (None, "a", {"0": "a"}, [5], [["a"]])},
    "a verse too many": with_chapter("2", mine=["a"] * 26),
    "an empty verse too many": with_chapter("2", mine=[""] * 26),
    "a verse null": with_chapter("6", mine=["a", None]),
    # The last chapter and the last verse are looked at too.
    "one bad chapter among good ones": file_of({1: ["a"], 6: ["b"], 21: ["c"] * 24 + [5]}),
    "one bad chapter before good ones": file_of({1: [5], 6: ["b"], 21: ["c"]}),
    # Links are ignored, but they excuse nothing beside them.
    "a bad chapter with sound links": with_chapter("6", mine=[5], links=[["1"]]),
}


def test_a_file_with_anything_wrong_is_refused_whole(reader):
    r = reader().seed(HERE).open("#6")
    before = r.storage()
    r.my_work()
    button = "Open from file"
    for what, file in BAD.items():
        r.choose_file(file, button)
        try:
            refused(r)
        except AssertionError as error:
            raise AssertionError(f"not refused: {what}") from error
        assert r.dialog.get_by_role("button").all_text_contents() == [
            "Choose another file",
            "Cancel",
        ]
        assert r.writes() == [], what
        # Back to the first step, or the next answer could not be told from this one.
        r.in_dialog("Cancel").click()
        r.my_work()
    assert r.storage() == before
    close(r)
    assert r.fields()[:4] == ["Potem odszedł", "", "trzeci", ""]


@pytest.mark.parametrize("links", LINKS.values(), ids=LINKS)
def test_an_older_file_with_links_opens_with_all_its_text(reader, links):
    file = file_of({1: ["Na początku", "", "trzeci"], 6: [""] * 70 + ["ostatni"], 21: ["po tym"]})
    for n in ("1", "6"):
        file["chapters"][n]["links"] = links
    r = reader().seed(HERE).open("#6")
    r.my_work().choose_file(file)
    r.expect_dialog("Save your current work first?", "3 chapters, 5 verses", "3 chapters, 4 verses")
    r.in_dialog("Open without saving").click()
    r.expect_dialog("Opened", "3 chapters, 4 verses")
    close(r)
    assert_replaced(r, file)
    assert r.fields() == file["chapters"]["6"]["mine"]
    # Neither the storage nor the next file has the links.
    assert [n for n, chapter in records(r).items() if set(chapter) != {"open", "mine"}] == []
    _, text = r.my_work().save_file()
    again = json.loads(text)["chapters"]
    assert contents(again) == contents(file["chapters"])
    assert all(set(chapter) == {"mine"} for chapter in again.values())


def test_after_a_refused_file_another_can_be_chosen(reader):
    r = reader().open("#6")
    r.my_work().choose_file("{")
    refused(r)
    r.choose_file(OTHER, "Choose another file")
    r.expect_dialog("Opened", "3 chapters, 4 verses")
    assert_replaced(r, OTHER)


def test_a_file_cannot_uncover_a_verse_or_change_the_language(reader):
    file = file_of({6: ["dobry"]}, lang="en", open=[0], **{LANGUAGE: "en"})
    file["chapters"]["6"] |= {"open": [0, 1], "lang": "en"}
    r = reader().open("#6")
    r.my_work().choose_file(file)
    # What the page does not know in a file is left aside.
    r.expect_dialog("Opened", "1 chapter, 1 verse")
    close(r)
    for _ in range(2):
        assert r.shown_verses() == []
        assert pressed(r) == ["Polish"]
        r.page.reload()


def test_a_date_is_shown_only_when_the_file_has_one(reader):
    r = reader().seed(HERE).open("#6")
    missing = json.loads(SOUND)
    del missing["saved"]
    odd = [None, True, 5, "", "5", "yesterday", "2026-13-45T10:00:00.000Z", [], {}]
    for file in [missing, *(json.loads(SOUND) | {"saved": when} for when in odd)]:
        r.my_work().choose_file(file)
        r.expect_dialog("Save your current work first?", "1 chapter, 1 verse")
        said = r.dialog.text_content()
        # Neither a year nor the name of what went wrong.
        assert not re.search(r"\d{4}|Invalid|NaN|undefined|null", said), (file.get("saved"), said)
        close(r)


def test_no_text_of_a_file_is_obeyed(reader):
    hostile = "<img src=x onerror=boom()><script>boom()</script></textarea><b>x</b>"
    file = file_of({6: [hostile]}, saved=hostile)
    r = reader().seed(HERE).open("#6")
    for when in (hostile, "2026-12-20T10:00:00.000Z"):
        r.my_work().choose_file(file | {"saved": when})
        r.expect_dialog("Save your current work first?")
        r.frames()
        expect(r.dialog.locator("img, script")).to_have_count(0)
        r.in_dialog("Open without saving").click()
        r.expect_dialog("Opened")
        close(r)
    assert r.fields()[0] == hostile
    expect(r.page.locator("main img, main script, .k.my b")).to_have_count(0)


# Any file

MINE = st.lists(TEXT | st.sampled_from(["", *AWKWARD[:4]]), max_size=6).map(
    # A chapter without any letter may be left out of a file.
    lambda texts: ["a", *texts]
)
# Older files have links in every chapter. Whatever they hold, they are ignored.
OLD_LINKS = st.sampled_from([[], [["1", "", "2,3"]], [["999"], None], None, "x", {"mine": ["b"]}])
GOOD = st.dictionaries(
    st.integers(1, 21).map(str),
    st.fixed_dictionaries({"mine": MINE}, optional={"links": OLD_LINKS}),
    min_size=1,
    max_size=4,
).map(lambda chapters: file_of({}, chapters=chapters))


def places(value, path=()):
    """The path to everything inside a JSON value."""
    yield path
    inner = value.items() if isinstance(value, dict) else ()
    if isinstance(value, list):
        inner = enumerate(value)
    for k, item in inner:
        yield from places(item, (*path, k))


JUNK = st.sampled_from(
    [None, True, 0, 1, 2, -1, 0.5, "", "0", "1", "999", "4,5", "x", "tripla", [], {}, [None], [[]]]
    + [["a"] * 80, [[]] * 80, {"6": {"mine": ["a"]}}, "<img src=x onerror=boom()>"]
)
NAMES = st.sampled_from(["0", "22", "06", "__proto__", "constructor", "mine", "links", "open", "7"])


@st.composite
def damaged(draw):
    """A sound file with one place in it changed, taken away, or put under another name."""
    file = json.loads(json.dumps(draw(GOOD)))
    # Without the first, which is the whole file.
    *way, last = draw(st.sampled_from(list(places(file))[1:]))
    inside = file
    for step in way:
        inside = inside[step]
    change = draw(st.sampled_from(["value", "gone", "name"]))
    if change == "value":
        inside[last] = draw(JUNK)
    else:
        value = inside.pop(last)
        if change == "name" and isinstance(inside, dict):
            inside[draw(NAMES)] = value
    return file


def verdict(file):
    """Whether a file has to be refused or opened; None where the requirements leave it open."""
    if not isinstance(file, dict) or file.get("format") != "tripla":
        return "refused"
    if isinstance(file.get("version"), bool) or file.get("version") != 1:
        return "refused"
    chapters, doubtful = file.get("chapters"), False
    if not isinstance(chapters, dict) or not chapters:
        return "refused"
    if not set(chapters) <= set(map(str, VERSES)):
        return "refused"
    for n, chapter in chapters.items():
        if not isinstance(chapter, dict) or "mine" not in chapter:
            return "refused"
        mine = chapter["mine"]
        if not isinstance(mine, list) or len(mine) > len(VERSES[int(n)]):
            return "refused"
        if not all(isinstance(text, str) or text is None for text in mine):
            return "refused"
        # A gap could be read as "nothing here".
        doubtful |= None in mine
        doubtful |= not any(isinstance(text, str) and text.strip() for text in mine)
    return None if doubtful else "opened"


@pytest.mark.fuzz
def test_any_file_is_opened_whole_or_refused_whole_and_can_be_saved_again(browser):
    r = Reader(browser).seed(HERE).open("#6")
    r.my_work()
    close(r)

    @settings(max_examples=60, deadline=None)
    @given(GOOD | damaged() | damaged())
    @example(file_of({n: [text] * 3 for n, text in enumerate(AWKWARD, 1)}))
    @example(with_chapter("6", links=[["1", "", "2,3"]]))
    @example(with_chapter("6", links={"mine": ["b"]}))
    def check(file):
        r.errors.clear()
        before, written = r.storage(), len(r.writes())
        expected = verdict(file)
        event(str(expected))
        r.my_work().choose_file(file)
        title = r.dialog.get_by_role("heading")
        expect(title).to_have_text(
            re.compile("^(This file cannot be opened|Save your current work first|Opened)")
        )
        if title.text_content().startswith("This file"):
            assert expected != "opened"
            assert r.storage() == before
            assert len(r.writes()) == written
        else:
            assert expected != "refused"
            if r.in_dialog("Open without saving").count():
                r.in_dialog("Open without saving").click()
            r.expect_dialog("Opened")
        close(r)
        if expected == "opened":
            assert_replaced(r, file)
            _, text = r.my_work().save_file()
            again = json.loads(text)["chapters"]
            assert contents(again) == contents(file["chapters"])
            assert all(set(chapter) == {"mine"} for chapter in again.values())
            close(r)
        assert r.shown_verses() == []
        assert pressed(r) == ["Polish"]
        assert r.errors == []

    try:
        # The work at the start has verses uncovered, and a refused file leaves them so.
        open_file(r, OTHER)
        close(r)
        check()
    finally:
        r.context.close()


# Share

SHARE = """window.shared = [];
Object.defineProperty(navigator, 'canShare', {
  configurable: true,
  value: data => !!data?.files?.length && data.files.every(f => f instanceof File && ACCEPTS),
});
Object.defineProperty(navigator, 'share', {
  configurable: true,
  value: async ({files}) => {
    // The system opens its window only in answer to a click.
    const clicked = navigator.userActivation.isActive;
    for (const f of files) window.shared.push([f.name, f.type, await f.text(), clicked]);
    OUTCOME
  },
});"""
FAILED = "Sharing did not work here. Save to a file and attach it to a message."


def test_sharing_hands_over_the_same_file(reader):
    script = SHARE.replace("ACCEPTS", r"/\.txt$/.test(f.name)").replace("OUTCOME", "")
    r = reader(script=script)
    r.page.clock.set_fixed_time("2026-12-22T16:00:00Z")
    r.seed(HERE).open("#6")
    before = r.storage()
    r.my_work()
    assert r.dialog.get_by_role("button").all_text_contents() == [
        "Save to file",
        "Share",
        "Open from file",
        "Close",
    ]
    name, text = r.save_file()
    r.in_dialog("Share").click()
    r.page.wait_for_function("shared.length")
    assert r.page.evaluate("shared") == [[name, "text/plain", text, True]]
    r.frames()
    expect(r.page.get_by_text(FAILED)).to_have_count(0)
    assert r.storage() == before


@pytest.mark.parametrize(
    "script",
    [
        SHARE.replace("ACCEPTS", "false").replace("OUTCOME", ""),
        "Object.defineProperty(navigator, 'canShare', {value: undefined});",
    ],
    ids=["the file is not accepted", "the browser cannot share"],
)
def test_sharing_is_not_offered_where_it_cannot_work(reader, script):
    r = reader(script=script).seed(HERE).open("#6")
    r.my_work()
    expect(r.in_dialog("Save to file")).to_be_visible()
    expect(r.in_dialog("Share")).to_have_count(0)


def test_there_is_nothing_to_share_without_work(reader):
    r = reader(script=SHARE.replace("ACCEPTS", "true").replace("OUTCOME", "")).open("#6")
    r.my_work()
    assert r.dialog.get_by_role("button").all_text_contents() == ["Open from file", "Close"]


@pytest.mark.parametrize(("error", "told"), [("AbortError", False), ("NotAllowedError", True)])
def test_only_a_sharing_that_failed_is_called_a_failure(reader, error, told):
    outcome = f"throw new DOMException('no', '{error}');"
    r = reader(script=SHARE.replace("ACCEPTS", "true").replace("OUTCOME", outcome))
    r.seed(HERE).open("#6").my_work()
    r.in_dialog("Share").click()
    r.page.wait_for_function("shared.length")
    r.frames()
    expect(r.page.get_by_text(FAILED)).to_have_count(1 if told else 0)
    # And the file can still be saved.
    r.expect_dialog("My work")
    _, text = r.save_file()
    assert contents(json.loads(text)["chapters"]) == {n: content(HERE[key(n)]) for n in (1, 6, 10)}
