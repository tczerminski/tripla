"""The daily review in a file: saved with the translation, opened with it, and replaced or kept
together with it. How a file is chosen, saved and refused at all is in test_files.py."""

import json
import random
import re
from datetime import date, timedelta

import pytest
from hypothesis import event, example, given, settings
from hypothesis import strategies as st
from playwright.sync_api import expect

from backbone_player import BACKBONE
from exercises import ENTRY, KEY, PAIRS, seeded
from pages import page_of
from reader import SAVED, Reader
from review import TODAY, ZONE, Review, after, held, tally
from test_files import (
    HERE,
    OTHER,
    SHARE,
    assert_put_back,
    assert_replaced,
    cannot_store,
    close,
    content,
    contents,
    fail_at,
    file_of,
    key,
    records,
    refused,
    was_opened,
)
from test_review_record import FORM, slip_in_backbone, slip_in_pairs
from test_save_window import held_at, let_go, window
from test_saved import faulty, set_fault

QUESTION = "Save your current work first?"
# The page before it had a daily review.
BEFORE_REVIEWS = "c76070a"
# Two sets of reviews to put in place of one another. One item is in both.
MINE = {"w:φῶς": [0, after(0)], FORM: [2, after(5)], "s:3:16:1": [3, after(-40)]}
THEIRS = {"w:φῶς": [3, after(20)], "w:ζωή": [1, after(-1)]}
MISSING = "Your reviews could not be read and are not in the file."
UNREAD = (
    "Your reviews in this browser could not be read, so a file cannot replace them. "
    "Nothing was changed."
)
MINE_SAID, THEIRS_SAID = "1 word, 1 form and 1 sentence", "2 words"


def with_reviews(items, chapters=None):
    """A file with these reviews and these chapters."""
    return file_of(chapters or {}, review={"items": items})


BOTH = OTHER | {"review": {"items": THEIRS}}


def items(r):
    """The items in the record, or None without a record."""
    stored = r.storage().get(KEY)
    return None if stored is None else held(stored)["items"]


def answer(r, button="Open without saving"):
    r.expect_dialog(QUESTION)
    r.in_dialog(button).click()


def expect_said(r, *sentences):
    for sentence in sentences:
        expect(r.dialog.get_by_text(sentence, exact=True)).to_be_visible()


def names(r):
    return r.dialog.get_by_role("button").all_text_contents()


def change_elsewhere(r, new):
    """Another tab writes other items into the record."""
    other = r.tab().open("#1")
    other.page.evaluate(
        "([k, v]) => localStorage.setItem(k, v)",
        [KEY, json.dumps({"items": new, "today": [after(0), 1]})],
    )
    other.page.close()


# What a file holds


@pytest.mark.parametrize("chapters", [HERE, {}], ids=["with a translation", "without"])
def test_the_file_holds_the_reviews_and_not_the_count_of_the_day(review, chapters):
    r = review(MINE, [after(0), 4], beside=chapters).r
    before = r.storage()
    r.my_work()
    _, text = r.save_file()
    file = json.loads(text)
    assert set(file) == {"format", "version", "saved", "chapters", "review"}
    assert (file["version"], file["review"]) == (1, {"items": MINE})
    assert contents(file["chapters"]) == {
        n: content(HERE[key(n)]) for n in (1, 6, 10) if key(n) in chapters
    }
    assert r.storage() == before


def test_a_file_with_nothing_but_reviews_brings_them_to_another_browser(review, lesson):
    _, text = review(MINE).r.my_work().save_file()
    other = review()
    assert other.disc() == ENTRY
    other.r.my_work().choose_file(text)
    # Nothing is here that could be lost, so nothing is asked.
    other.r.expect_dialog("Opened")
    close(other.r)
    assert items(other.r) == MINE
    assert other.disc() == f"{ENTRY} (2 to review today)"
    other.start()
    before = other.stored()
    other.expect_followed(before, other.play())


# Damage that a record can have, and what is none though the page does not know it.
DAMAGE = {
    "φῶς": [0, after(0)],
    "": [0, after(0)],
    "x:3:16:1": [0, after(0)],
    "f:3:16": [0, after(0)],
    "w:ζωή": [4, after(0)],
    "s:3:16:1": [1, "2026-02-30"],
    "f:3:16:4": None,
}
STRANGE = {"w:λόγχος": [0, after(0)], "f:22:1:1": [1, after(2)], "s:1:16:1": [3, after(9)]}


def test_damage_in_a_record_does_not_make_a_file_that_cannot_be_opened(review):
    # The file is refused whole for one bad item, so a copy with one would be no copy.
    r = review({**DAMAGE, "w:φῶς": MINE["w:φῶς"], **STRANGE}, beside=HERE).r
    _, text = r.my_work().save_file()
    sound = {"w:φῶς": MINE["w:φῶς"], **STRANGE}
    assert json.loads(text)["review"] == {"items": sound}
    r.choose_file(text)
    answer(r)
    r.expect_dialog("Opened", "3 chapters, 5 verses")
    assert items(r) == sound


def test_an_answer_that_could_not_be_stored_is_in_the_file(review, lesson):
    check = review(MINE, script=faulty() + seeded(1)).open(PAIRS)
    set_fault(check.r, "setItem")
    slipped = slip_in_pairs(check, lesson)
    check.page.keyboard.press("Escape")
    _, text = check.r.my_work().save_file()
    assert json.loads(text)["review"]["items"] == MINE | {slipped: [0, after(1)]}


def test_what_is_shared_holds_the_reviews(review):
    share = SHARE.replace("ACCEPTS", "true").replace("OUTCOME", "")
    r = review(MINE, script=share + seeded(1)).r
    r.my_work().in_dialog("Share").click()
    r.page.wait_for_function("shared.length")
    assert json.loads(r.page.evaluate("shared[0][2]"))["review"] == {"items": MINE}


# What "My work" says


@pytest.mark.parametrize(
    ("counts", "said"),
    [
        ((12, 5, 3), "12 words, 5 forms and 3 sentences"),
        ((1, 0, 0), "1 word"),
        ((0, 2, 1), "2 forms and 1 sentence"),
    ],
)
def test_my_work_counts_the_reviews(review, lesson, counts, said):
    kept = {i: [k % 4, after(k % 3)] for k, i in enumerate(lesson.some(*counts))}
    r = review(kept).r.my_work()
    expect_said(r, "Your translation: nothing yet.", f"Your reviews: {said}.")
    assert [name for name in names(r) if name != "Share"] == [
        "Save to file",
        "Open from file",
        "Close",
    ]


def test_my_work_without_reviews_and_without_anything(review):
    r = review(beside=HERE).r.my_work()
    expect_said(r, "Your translation: 3 chapters, 5 verses.", "Your reviews: nothing yet.")
    for nothing in (None, {}):
        r = review(nothing).r.my_work()
        expect_said(r, "Your translation: nothing yet.", "Your reviews: nothing yet.")
        assert names(r) == ["Open from file", "Close"]


# Opening


def test_a_file_with_reviews_replaces_both(review, lesson):
    check = review(MINE, beside=HERE)
    r = check.r
    other = Review(r.tab().open("#1"), lesson)
    other.day = check.day
    r.my_work().choose_file(BOTH)
    r.expect_dialog(
        QUESTION, "3 chapters, 5 verses", MINE_SAID, "3 chapters, 4 verses", THEIRS_SAID
    )
    answer(r)
    r.expect_dialog("Opened", "3 chapters, 4 verses")
    close(r)
    assert_replaced(r, BOTH)
    assert items(r) == THEIRS
    # The headers follow at once, here and in the other tab.
    for one in (check, other):
        one.expect_disc(check.stored())
    r.open("#6")
    assert check.disc() == f"{ENTRY} (1 to review today)"


@pytest.mark.parametrize("count", [0, 4, 9, 10, 12])
def test_opening_a_file_keeps_the_count_of_the_day(review, lesson, count):
    # What was reviewed today stays reviewed, else a file would be a way to twenty items a day.
    check = review(MINE, [after(0), count])
    due = {i: [1, after(0)] for i in lesson.some(8, 4, 3)}
    check.r.my_work().choose_file(with_reviews(due))
    answer(check.r)
    check.r.expect_dialog("Opened")
    assert check.content() == (due, count)
    left = f"{ENTRY} ({10 - count} to review today)" if count < 10 else ENTRY
    assert check.disc() == left
    close(check.r)
    check.open()
    check.expect_told()
    check.r.open("#6")
    assert check.disc() == left


def test_opening_a_file_does_not_bring_a_count_of_yesterday_back(review):
    check = review(MINE, [after(-1), 10])
    check.r.my_work().choose_file(with_reviews(THEIRS))
    answer(check.r)
    check.r.expect_dialog("Opened")
    assert check.content() == (THEIRS, 0)
    assert check.disc() == f"{ENTRY} (1 to review today)"


@pytest.mark.parametrize("file", [OTHER, file_of({6: ["dobry"]})], ids=["three", "one"])
def test_a_file_of_an_older_page_leaves_the_reviews(review, file):
    # An odd layout: the record is left alone and not written anew.
    record = json.dumps({"today": [after(0), 2], "items": MINE}, indent=3)
    r = review(beside=HERE | {KEY: record}).r
    r.my_work().choose_file(file)
    answer(r)
    r.expect_dialog("Opened")
    assert_replaced(r, file)
    assert r.storage()[KEY] == record


@pytest.mark.parametrize(
    ("translation", "reviews", "file", "asked"),
    [
        (HERE, None, with_reviews(THEIRS), True),
        (HERE, None, with_reviews({}, {6: ["dobry"]}), True),
        ({}, MINE, with_reviews({}, {6: ["dobry"]}), True),
        ({}, MINE, with_reviews(THEIRS), True),
        # It would not replace the reviews, and there is nothing else.
        ({}, MINE, OTHER, False),
        ({}, {}, BOTH, False),
        ({}, None, with_reviews(THEIRS), False),
    ],
)
def test_the_reader_is_asked_about_work_that_the_file_would_replace(
    review, translation, reviews, file, asked
):
    r = review(reviews, beside=translation).r
    before = r.storage()
    r.my_work().choose_file(file)
    if asked:
        both = [
            "3 chapters, 5 verses" if translation else "nothing yet",
            MINE_SAID if reviews else "nothing yet",
        ]
        r.expect_dialog(QUESTION, *both)
        assert r.storage() == before
        answer(r)
    r.expect_dialog("Opened")
    assert_replaced(r, file)
    kept = file["review"]["items"] if "review" in file else reviews
    assert (items(r) or {}) == (kept or {})


def test_both_amounts_stand_on_both_sides_of_the_question(review):
    r = review(MINE).r
    r.my_work().choose_file(with_reviews({}, {6: ["dobry"]}))
    r.expect_dialog(QUESTION)
    here, there = [" ".join(e.inner_text().split()) for e in r.dialog.locator("dd").all()]
    assert "nothing yet" in here and MINE_SAID in here
    assert "1 chapter, 1 verse" in there and "nothing yet" in there


def test_saving_first_keeps_the_reviews_in_a_file_that_brings_them_back(review):
    r = review(MINE, script=window() + seeded(1), beside=HERE).r
    r.my_work().choose_file(BOTH)
    answer(r, "Save and open")
    r.expect_dialog("Opened")
    assert items(r) == THEIRS
    close(r)
    r.my_work().choose_file(r.page.evaluate("files[0][1]"))
    answer(r)
    r.expect_dialog("Opened", "3 chapters, 5 verses")
    assert items(r) == MINE
    assert contents(records(r)) == {n: content(HERE[key(n)]) for n in (1, 6, 10)}


def test_days_long_past_and_far_ahead_are_opened(review, lesson):
    # Both can be the work of a clock that was wrong. They are due now, and the next right answer
    # gives them a day that can come.
    odd = {"w:φῶς": [0, "0001-01-01"], FORM: [3, "9999-12-31"], "s:3:16:1": [1, "1970-02-28"]}
    check = review()
    check.r.my_work().choose_file(with_reviews(odd))
    check.r.expect_dialog("Opened")
    close(check.r)
    assert items(check.r) == odd
    assert check.disc() == f"{ENTRY} (3 to review today)"
    check.start()
    before = check.stored()
    check.expect_followed(before, check.play())
    assert items(check.r) == {"w:φῶς": [1, after(3)], "s:3:16:1": [2, after(7)]}


# All or nothing


# A layout that no page writes, with damage in it: read and written anew, it would be another text.
ODD_RECORD = json.dumps({"today": [after(0), 3], "items": MINE | DAMAGE, "more": 1}, indent=1)


def test_a_write_refused_at_any_moment_puts_both_back(review):
    before = {k: json.dumps(v) for k, v in HERE.items()} | {KEY: ODD_RECORD}
    check = review(beside=before, script=faulty() + seeded(1))
    r, disc = check.r, check.disc()
    for nth in range(1, 100):
        r.my_work().choose_file(BOTH)
        r.expect_dialog(QUESTION)
        fail_at(r, "setItem", nth)
        r.in_dialog("Open without saving").click()
        if was_opened(r):
            break
        cannot_store(r)
        close(r)
        assert_put_back(r, before)
        assert check.disc() == disc, nth
        assert r.fields()[:3] == ["Potem odszedł", "", "trzeci"], nth
    # Five chapters change, and the reviews.
    assert 6 < nth < 99
    assert_replaced(r, BOTH)
    assert items(r) == THEIRS


def test_reviews_that_were_not_there_are_not_there_after_a_refused_write(review):
    check = review(beside=HERE, script=faulty() + seeded(1))
    r = check.r
    for nth in range(1, 100):
        r.my_work().choose_file(BOTH)
        r.expect_dialog(QUESTION)
        fail_at(r, "setItem", nth)
        r.in_dialog("Open without saving").click()
        if was_opened(r):
            break
        close(r)
        # An empty record says the same as none.
        assert not items(r), nth
        assert check.disc() == ENTRY, nth
    assert 6 < nth < 99
    assert items(r) == THEIRS


def test_reviews_that_cannot_be_put_back_are_not_lost(review, lesson):
    # The storage refuses one write and everything after it, the old records too.
    kept = dict(MINE)
    check = review(kept, beside=HERE, script=faulty() + seeded(1))
    r = check.r
    for nth in range(1, 100):
        r.my_work().choose_file(BOTH)
        r.expect_dialog(QUESTION)
        fail_at(r, "setItem", nth, and_after=True)
        r.in_dialog("Open without saving").click()
        if was_opened(r):
            break
        close(r)
        assert check.disc() == f"{ENTRY} (2 to review today)", nth
        # The storage works again, and the next answer brings all of it back there.
        r.page.evaluate("window.failing = []")
        check.open(PAIRS)
        kept[slip_in_pairs(check, lesson)] = [0, after(1)]
        check.page.keyboard.press("Escape")
        assert items(r) == kept, nth
        r.field(4).fill(f"po awarii {nth}")
        assert contents(records(r))[1] == content(HERE[key(1)]), nth
    assert 6 < nth < 99
    assert items(r) == THEIRS


def test_an_answer_held_in_memory_does_not_come_back_after_a_file_was_opened(review, lesson):
    check = review(MINE, script=faulty() + seeded(1)).open(PAIRS)
    set_fault(check.r, "setItem")
    held_back = slip_in_pairs(check, lesson)
    check.page.keyboard.press("Escape")
    set_fault(check.r, None)
    check.r.my_work().choose_file(with_reviews(THEIRS))
    answer(check.r)
    check.r.expect_dialog("Opened")
    close(check.r)
    assert held_back not in THEIRS
    check.look_again()
    check.open(BACKBONE)
    new = slip_in_backbone(check, lesson)
    assert items(check.r) == THEIRS | {new: [0, after(1)]}


@pytest.mark.parametrize("since", ["the choice of the file", "the answer"])
def test_a_read_refused_at_any_moment_opens_all_of_a_file_or_nothing(review, since):
    """The first, the second... read from this moment on fails."""
    here = {k: json.dumps(v) for k, v in HERE.items()} | {KEY: ODD_RECORD}
    r = review(beside=here, script=faulty() + seeded(1)).r
    title, ends = r.dialog.get_by_role("heading"), set()
    file = {"name": "work.txt", "mimeType": "text/plain", "buffer": json.dumps(BOTH).encode()}

    def press(button):
        # Over a hundred rounds: a click of the mouse would wait for some frames each time.
        button.evaluate("b => b.click()")

    for nth in range(1, 200):
        press(r.button("My work"))
        r.expect_dialog("My work")
        if since == "the choice of the file":
            fail_at(r, "getItem", nth)
        r.page.locator("input[type=file]").set_input_files(file)
        if since == "the answer":
            r.expect_dialog(QUESTION)
            fail_at(r, "getItem", nth)
            press(r.in_dialog("Open without saving"))
        expect(title).to_have_text(re.compile("^(Save your|Opened|The file could not)"))
        calls = r.page.evaluate("calls.getItem")
        r.page.evaluate("window.failing = []")
        end = title.text_content()
        ends.add(end)
        if end == "Opened":
            assert_replaced(r, BOTH)
            assert items(r) == THEIRS, nth
            r.seed(here).open("#6")
        else:
            assert end == QUESTION or "Nothing was changed." in r.dialog.inner_text(), nth
            close(r)
            assert_put_back(r, here)
            assert r.fields()[:3] == ["Potem odszedł", "", "trzeci"], nth
        if calls < nth:
            break
    # Every chapter is read, and the reviews.
    assert 22 < nth < 199
    whole = QUESTION if since == "the choice of the file" else "Opened"
    assert {"The file could not be opened", whole} <= ends


# Only the reviews that the reader was asked about


CHANGES = {
    "one more": (MINE | {"w:ζωή": [0, after(1)]}, "2 words, 1 form and 1 sentence"),
    # As many as before, so the numbers do not tell.
    "a later day": (MINE | {"w:φῶς": [1, after(3)]}, MINE_SAID),
    "one known by now": ({k: x for k, x in MINE.items() if k != "s:3:16:1"}, "1 word and 1 form"),
}


@pytest.mark.parametrize("change", CHANGES)
@pytest.mark.parametrize("button", ["Open without saving", "It is there, open the other file"])
def test_a_review_answered_in_another_tab_brings_the_question_back(review, change, button):
    new, said = CHANGES[change]
    r = review(MINE, beside=HERE).r
    r.my_work().choose_file(BOTH)
    r.expect_dialog(QUESTION, MINE_SAID)
    if button.startswith("It is there"):
        r.save_file("Save and open")
        r.expect_dialog("Is the file saved?")
    change_elsewhere(r, new)
    before = r.storage()
    r.in_dialog(button).click()
    r.expect_dialog(QUESTION, "3 chapters, 5 verses", said)
    assert r.writes() == []
    assert r.storage() == before
    # Now the reader has been asked about it.
    answer(r)
    r.expect_dialog("Opened")
    assert_replaced(r, BOTH)
    assert items(r) == THEIRS


def test_reviews_that_came_after_nothing_was_there_are_asked_about(review):
    r = review(beside=HERE).r
    r.my_work().choose_file(BOTH)
    r.expect_dialog(QUESTION)
    change_elsewhere(r, MINE)
    before = r.storage()
    r.in_dialog("Open without saving").click()
    r.expect_dialog(QUESTION, MINE_SAID)
    assert r.storage() == before


# Reading the record of the reviews fails as long as window.denied is true.
DENIED = f"""window.denied = NOW;
const realRead = Storage.prototype.getItem;
Storage.prototype.getItem = function (key) {{
  if (window.denied && key === '{KEY}') throw new DOMException('denied', 'SecurityError');
  return realRead.call(this, key);
}};"""


def expect_reviews_unread(r):
    """The end of an opening: the reader is told why, and nothing more is offered."""
    r.expect_dialog("The file could not be opened")
    expect_said(r, UNREAD)
    assert names(r) == ["Close"]


@pytest.mark.parametrize("translation", [HERE, {}], ids=["with a translation", "without"])
@pytest.mark.parametrize("file", [BOTH, with_reviews({}, {6: ["dobry"]})], ids=["two", "none"])
def test_a_file_with_reviews_is_not_offered_when_those_here_cannot_be_read(
    review, translation, file
):
    # Every answer to the question would fail, so there is no question.
    r = review(MINE, beside=translation, script=DENIED.replace("NOW", "true") + seeded(1)).r
    before = r.storage()
    r.my_work().choose_file(file)
    expect_reviews_unread(r)
    r.in_dialog("Close").click()
    expect(r.dialog).to_have_count(0)
    assert r.writes() == []
    assert r.storage() == before
    # As soon as they can be read, the same file is asked about.
    r.page.evaluate("window.denied = false")
    r.my_work().choose_file(file)
    r.expect_dialog(QUESTION, MINE_SAID)


def test_a_file_without_reviews_opens_though_those_here_cannot_be_read(review):
    r = review(MINE, beside=HERE, script=DENIED.replace("NOW", "true") + seeded(1)).r
    record = r.storage()[KEY]
    r.my_work().choose_file(OTHER)
    answer(r)
    r.expect_dialog("Opened", "3 chapters, 4 verses")
    assert_replaced(r, OTHER)
    assert r.storage()[KEY] == record


@pytest.mark.parametrize(
    ("since", "button"),
    [
        ("the question", "Open without saving"),
        ("the question", "Save and open"),
        ("the copy", "It is there, open the other file"),
        ("the saving", None),
    ],
)
def test_reviews_out_of_reach_are_not_replaced(review, since, button):
    script = DENIED.replace("NOW", "false") + seeded(1)
    if since == "the saving":
        script = window(wait="write") + script
    r = review(MINE, beside=HERE, script=script).r
    before = r.storage()
    r.my_work().choose_file(BOTH)
    r.expect_dialog(QUESTION)
    if since == "the copy":
        r.save_file("Save and open")
        r.expect_dialog("Is the file saved?")
    if since == "the saving":
        r.in_dialog("Save and open").click()
        held_at(r, "write")
    r.page.evaluate("window.denied = true")
    if since == "the saving":
        let_go(r)
    else:
        r.in_dialog(button).click()
    expect_reviews_unread(r)
    assert r.writes() == []
    assert r.storage() == before
    assert r.fields()[:3] == ["Potem odszedł", "", "trzeci"]


# The first is kept from the page all the time, the second only after the page has read it.
@pytest.mark.parametrize("read", [False, True], ids=["never read", "read before"])
def test_reviews_out_of_reach_are_said_to_be_missing_from_the_file(review, read):
    # Written as empty they would say "no reviews", and opening the file would wipe those there.
    share = SHARE.replace("ACCEPTS", "true").replace("OUTCOME", "")
    script = DENIED.replace("NOW", "false" if read else "true") + share + seeded(1)
    r = review(MINE, beside=HERE, script=script).r
    before = r.storage()
    r.page.evaluate("window.denied = true")
    r.my_work()
    expect_said(r, MISSING)
    expect(r.dialog).not_to_contain_text("Your reviews: nothing yet")
    _, text = r.save_file()
    expect_said(r, MISSING)
    r.in_dialog("Share").click()
    r.page.wait_for_function("shared.length")
    for made in (text, r.page.evaluate("shared[0][2]")):
        file = json.loads(made)
        assert "review" not in file
        assert list(file["chapters"]) == ["1", "6", "10"]
    close(r)
    # As soon as they can be read, they are in the file.
    r.page.evaluate("window.denied = false")
    r.my_work()
    expect(r.dialog).not_to_contain_text("could not be read")
    expect_said(r, f"Your reviews: {MINE_SAID}.")
    _, whole = r.save_file()
    assert json.loads(whole)["review"] == {"items": MINE}
    assert r.storage() == before
    # Where there are other reviews, the first file leaves them, and there is nothing to ask.
    other = review(THEIRS).r
    record = other.storage()[KEY]
    other.my_work().choose_file(text)
    other.expect_dialog("Opened", "3 chapters, 5 verses")
    assert other.storage()[KEY] == record


# Weeks in two browsers


@pytest.mark.parametrize("seed", range(2))
def test_weeks_of_reviews_go_on_in_another_browser_and_back(review, lesson, seed):
    """Random mistakes on random days. The file is carried to a second browser and later back to
    the first, whose old reviews it replaces. The record is judged after every answer."""
    chance = random.Random(seed)
    kept = {i: [k % 4, after(0)] for k, i in enumerate(lesson.some(6, 5, 4))}
    check, other = review(kept, beside=HERE), review()
    day, seen = TODAY, {"wrong": 0, "known": 0, "steps": set()}
    for part in range(3):
        for _ in range(5):
            day += timedelta(chance.choice([1, 2, 3, 8]))
            check.set_time(day).look_again()
            before = check.stored()
            assert check.disc() == lesson.disc(before, day)
            if lesson.portion(before, day):
                check.start()
                plan = {i: "first" for i in kept if chance.random() < 0.3}
                log = check.play(plan=plan)
                stored = check.expect_followed(before, log)
                seen["wrong"] += sum(1 for it in log["askings"] if it["wrong"])
                seen["known"] += len(held(before)["items"]) - len(held(stored)["items"])
                seen["steps"] |= {step for step, _ in held(stored)["items"].values()}
                check.page.keyboard.press("Escape")
        if part == 2:
            break
        carried = items(check.r)
        _, text = check.r.my_work().save_file()
        close(check.r)
        check, other = other, check
        check.set_time(day).look_again()
        count = check.content()[1]
        check.r.my_work().choose_file(text)
        if part == 1:
            answer(check.r)
        check.r.expect_dialog("Opened", "3 chapters, 5 verses")
        close(check.r)
        assert check.content() == (carried, count)
        kept = carried
    # The run has been through what it is meant to try.
    assert seen["wrong"] > 3 and seen["known"] and len(seen["steps"]) > 2, seen


# An older page


def test_a_page_without_reviews_and_this_one_open_each_other_s_files(review, tmp_path):
    old = page_of(BEFORE_REVIEWS, tmp_path)
    check = review(MINE, beside=HERE)
    r = check.r
    _, new_file = r.my_work().save_file()
    # Both pages share one storage, as all pages opened from disk do.
    record = r.storage()[KEY]
    r.open("#6", page=old)
    r.my_work().choose_file(OTHER)
    answer(r)
    r.expect_dialog("Opened")
    close(r)
    _, old_file = r.my_work().save_file()
    assert "review" not in json.loads(old_file)
    r.choose_file(new_file)
    answer(r)
    # It opens the translation and passes the reviews over.
    r.expect_dialog("Opened", "3 chapters, 5 verses")
    assert contents(records(r)) == {n: content(HERE[key(n)]) for n in (1, 6, 10)}
    assert r.storage()[KEY] == record

    r.open("#6")
    r.my_work().choose_file(old_file)
    answer(r)
    r.expect_dialog("Opened", "3 chapters, 4 verses")
    assert_replaced(r, OTHER)
    assert r.storage()[KEY] == record


# Reviews that are not to be trusted


def one(item="w:φῶς", value=(0, "2026-12-01")):
    return {"items": {"w:ζωή": [1, "2026-12-02"], item: value}}


BAD_REVIEWS = {
    **{f"review {x!r}": x for x in (None, 5, "items", True, [], {}, [{"items": {}}])},
    **{f"items {x!r}": {"items": x} for x in (None, 5, "w:φῶς", [], [["w:φῶς", [0, after(0)]]])},
    **{
        f"the id {i!r}": one(i)
        for i in ["", "w", "w:", "φῶς", "W:φῶς", "x:3:16:1", "f:3", "f:3:16", "f:3:16:3:1"]
        + ["s:3:16:", "s:a:b:c", "f:3:16:x", "f:-3:16:1", "f:3.5:16:1", "s:٣:16:1", "f:3:16:1 "]
        + ["constructor", "__proto__", "<img src=x onerror=boom()>"]
    },
    **{
        f"the step {s!r}": one(value=[s, "2026-12-01"])
        for s in (-1, 4, 0.5, "0", None, True, [0], {}, 1e9)
    },
    **{
        f"the day {d!r}": one(value=[0, d])
        for d in ["2026-02-30", "2027-02-29", "2026-13-01", "2026-00-10", "2026-12-00", "2026-1-5"]
        + ["", "yesterday", "2026-12-01T00:00:00Z", " 2026-12-01", "2026-12-01\n", "٢٠٢٦-12-01"]
        + ["20261201", 20261201, None, True, ["2026-12-01"], "<img src=x onerror=boom()>"]
    },
    **{f"the value {v!r}": one(value=v) for v in (None, 0, "", "0,2026-12-01", [], {}, [0])},
    "a value with a third part": one(value=[0, "2026-12-01", 1]),
    "a value as an object": one(value={"0": 0, "1": "2026-12-01", "length": 2}),
}


def test_a_file_with_anything_wrong_in_its_reviews_is_refused_whole(review):
    r = review(MINE, beside=HERE).r
    before = r.storage()
    for what, bad in BAD_REVIEWS.items():
        for chapters in ({6: ["dobry"]}, {}):
            r.my_work().choose_file(file_of(chapters, review=bad))
            try:
                refused(r)
            except AssertionError as error:
                raise AssertionError(f"not refused: {what}") from error
            assert r.writes() == [], what
            close(r)
    assert r.storage() == before
    assert r.note(SAVED) is None


def test_a_file_with_neither_translation_nor_reviews_is_refused(review):
    r = review().r
    for file in (file_of({}), with_reviews({})):
        r.my_work().choose_file(file)
        refused(r)
        close(r)


def test_reviews_that_this_page_does_not_know_are_kept_for_one_that_does(review):
    strange = STRANGE | {
        "w:constructor": [0, after(0)],
        "w:<img src=x onerror=boom()>": [1, after(1)],
    }
    r = review().r
    r.my_work().choose_file(with_reviews(THEIRS | strange))
    r.expect_dialog("Opened")
    close(r)
    assert items(r) == THEIRS | strange
    _, text = r.my_work().save_file()
    assert json.loads(text)["review"]["items"] == THEIRS | strange
    expect(r.page.locator("dialog img")).to_have_count(0)


SOUND_IDS = st.sampled_from([*MINE, *THEIRS, *STRANGE, "w:constructor", "w:a b", "f:999:999:999"])
SOUND_DAYS = st.dates().map(date.isoformat) | st.sampled_from(
    [after(0), after(1), "2028-02-29", "0001-01-01", "9999-12-31"]
)
SOUND_ITEMS = st.dictionaries(
    SOUND_IDS, st.tuples(st.integers(0, 3), SOUND_DAYS).map(list), min_size=1, max_size=5
)
IDS = st.sampled_from(
    [
        "",
        "w",
        "w:",
        "x:1:1:1",
        "f:1:1",
        "s:1:1:1:1",
        "f:a:1:1",
        "φῶς",
        "__proto__",
        "items",
        "today",
    ]
)
VALUES = st.sampled_from(
    [
        None,
        True,
        0,
        4,
        -1,
        1.5,
        "",
        "1",
        "x",
        [],
        {},
        [0],
        [[]],
        "2026-02-30",
        "2026-1-1",
        "2027-02-29",
    ]
    + [[0, "2026-02-30"], [4, "2026-12-01"], ["0", "2026-12-01"], [0, "2026-12-01", 0]]
)


@st.composite
def files(draw):
    """A file with reviews, sound or with one place in them damaged; and which of the two."""
    chapters = draw(st.sampled_from([{}, {6: ["dobry"]}, {1: ["a"], 21: ["b"]}]))
    file = with_reviews(draw(SOUND_ITEMS), chapters)
    if draw(st.booleans()):
        return file, True
    kept = file["review"]["items"]
    where = draw(st.sampled_from(["id", "value", "step", "day", "items", "review"]))
    item = draw(st.sampled_from(sorted(kept)))
    if where == "id":
        kept[draw(IDS)] = kept.pop(item)
    elif where == "value":
        kept[item] = draw(VALUES)
    elif where in ("step", "day"):
        junk = draw(VALUES.filter(lambda v: v is True or v != 0))
        kept[item][where == "day"] = junk
    elif where == "items":
        file["review"]["items"] = draw(VALUES.filter(lambda v: v != {}))
    else:
        file["review"] = draw(VALUES)
    return file, False


@pytest.mark.fuzz
def test_any_reviews_are_opened_whole_or_refused_whole(browser, lesson):
    r = Reader(browser, zone=ZONE, script=seeded(1))
    check = Review(r, lesson).set_time()
    r.seed(HERE | {KEY: {"items": MINE, "today": [after(0), 2]}}).open("#6")

    @settings(max_examples=80, deadline=None)
    @given(files())
    @example((with_reviews({"w:φῶς": [0, "2028-02-29"]}), True))
    @example((with_reviews({"w:φῶς": [0, "2100-02-29"]}), False))
    def play(given_file):
        file, sound = given_file
        event("opened" if sound else "refused")
        r.errors.clear()
        before = r.storage()
        r.my_work().choose_file(file)
        if not sound:
            refused(r)
            assert r.storage() == before
        else:
            title = r.dialog.get_by_role("heading")
            expect(title).to_have_text(re.compile("^(Save your current work first|Opened)"))
            if title.text_content().startswith("Save"):
                r.in_dialog("Open without saving").click()
            r.expect_dialog("Opened")
            assert_replaced(r, file)
            assert items(r) == file["review"]["items"]
        close(r)
        # Header, choices and the next copy all follow the record.
        check.expect_disc(check.stored())
        known = [i for i in items(r) if i in lesson.known]
        r.my_work()
        if known:
            expect_said(r, f"Your reviews: {tally(known)}.")
        _, text = r.save_file()
        assert json.loads(text)["review"] == {"items": items(r)}
        close(r)
        assert r.errors == []

    try:
        play()
    finally:
        r.context.close()
