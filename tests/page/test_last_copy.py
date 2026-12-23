"""The day of the last copy in a file, and the reminder at the end of a review. The work is kept in
one browser only, so a reader who never saves it can lose all of it with that browser."""

import json
import re
from datetime import date, timedelta
from pathlib import Path

import pytest
from hypothesis import event, given, settings
from hypothesis import strategies as st
from playwright.sync_api import expect

from exercises import ENTRY, KEY, PAIRS, SEE, seeded
from reader import PLACE, SAVED, Reader
from review import REVIEW, TODAY, ZONE, Review, after
from test_files import FAILED, HERE, OTHER, SHARE, cannot_store, close, refused, unreadable
from test_review_files import DENIED, MINE, MISSING, answer, expect_said, items
from test_review_record import play_blind, slip_in_pairs
from test_save_window import CHOSEN, STAGES, change_plan, files, held_at, let_go, window
from test_saved import faulty, set_fault

WORD = {"w:φῶς": [0, after(0)]}
REMINDER = "Your work is kept only in this browser. Last saved to a file: "
SAVE = "Save to file"
NOTHING_READ = (
    "Nothing that this browser may have kept earlier could be read. "
    "The file holds only the translation written since this page was opened, and no reviews."
)


def said(day):
    return f"{day.day} {day:%B %Y}"


def share(outcome=""):
    return SHARE.replace("ACCEPTS", "true").replace("OUTCOME", outcome) + seeded(1)


# The day


@pytest.mark.parametrize(
    ("zone", "day", "hour"),
    [
        # Elsewhere in the world it is another day already, or still.
        ("Europe/Warsaw", date(2026, 12, 2), 0),
        ("Pacific/Auckland", date(2027, 1, 1), 1),
        ("America/Los_Angeles", date(2026, 12, 31), 23),
        ("Asia/Kolkata", date(2028, 2, 29), 3),
    ],
)
def test_my_work_says_when_it_was_last_saved(review, zone, day, hour):
    check = review(MINE, day=day, hour=hour, zone=zone)
    r = check.r
    r.my_work()
    expect_said(r, "Last saved to a file: never.")
    r.save_file()
    expect_said(r, f"Last saved to a file: {said(day)}.")
    assert r.note(SAVED) == day.isoformat()
    close(r)
    # Said also after months, and not counted from another day.
    check.set_time(day + timedelta(100))
    r.open("#6")
    r.my_work()
    expect_said(r, f"Last saved to a file: {said(day)}.")


@pytest.mark.parametrize("saved", [None, after(-3)])
def test_without_work_nothing_is_said_of_a_copy(review, saved):
    r = review(beside={SAVED: saved} if saved else None).r.my_work()
    expect(r.dialog).not_to_contain_text("Last saved")


JUNK = ["", "never", "2026-02-30", "2026-12-2", "20261202", "null", '"2026-12-02"', "NaN"]
JUNK += ["2026-12-02T10:00:00Z", "<img src=x onerror=boom()>"]


@pytest.mark.parametrize("junk", JUNK)
def test_a_day_that_is_none_means_never(review, junk):
    check = review(WORD, beside={SAVED: junk})
    check.r.my_work()
    expect_said(check.r, "Last saved to a file: never.")
    close(check.r)
    check.start().play()
    expect(check.dialog).to_contain_text(REMINDER + "never.")


@pytest.mark.fuzz
def test_no_value_of_the_notes_or_the_record_disturbs_the_opening(browser, lesson, john):
    """Damage in the two notes and in the record of the reviews, all at once: the page opens, says
    what is sound in them, and writes nothing."""
    number = st.integers(-1, 23) | st.sampled_from([44, 71, 72, 99, "06", "", "6.0", "٦", " 6"])
    places = st.tuples(st.integers(1, 21), st.integers(1, 30)).map(lambda p: f"{p[0]}:{p[1]}")
    places |= st.tuples(number, number).map(lambda p: f"{p[0]}:{p[1]}")
    days = st.integers(-400, 30).map(after)
    junk = st.sampled_from([*JUNK, "{", "[]", "{}", "undefined", "__proto__", "\0", "9" * 400])
    junk |= st.text(st.characters(exclude_categories=["Cs"]), max_size=8)
    values = st.recursive(
        st.none() | st.booleans() | st.integers(-1, 9) | days | st.just("w:φῶς"),
        lambda inner: (
            st.lists(inner, max_size=3)
            | st.dictionaries(st.sampled_from(["items", "today", "w:φῶς", "__proto__"]), inner)
        ),
        max_leaves=8,
    )
    reviews = st.dictionaries(
        st.sampled_from([*lesson.some(3, 2, 1), "x", "f:3:16", "w:", "s:0:0:0"]),
        st.tuples(st.integers(0, 3), days).map(list) | values,
    ).map(lambda all_of_it: json.dumps({"items": all_of_it, "today": [after(0), 1]}))
    r = Reader(browser, script=seeded(1), zone=ZONE)
    check = Review(r, lesson).set_time()

    @settings(max_examples=30, deadline=None)
    @given(
        place=st.none() | places | places | junk,
        saved=st.none() | days | days | junk,
        record=st.none() | reviews | reviews | values.map(json.dumps) | junk,
    )
    def opens(place, saved, record):
        r.errors.clear()
        notes = {PLACE: place, SAVED: saved, KEY: record}
        notes = {k: text for k, text in notes.items() if text is not None}
        r.seed(HERE | notes).open()
        found = re.fullmatch(r"([1-9]\d?):([1-9]\d?)", place or "", re.ASCII)
        chapter, verse = map(int, found.groups()) if found else (0, 0)
        sound = chapter in john and verse <= len(john[chapter])
        event(f"a place: {sound}")
        r.expect_chapter(chapter if sound else 1)
        assert check.disc() == lesson.disc(record, TODAY)
        assert r.writes() == r.notes(PLACE) == r.notes(SAVED) == []
        assert {k: r.note(k) for k in notes} == notes
        # The button is at the top of the page, so on the way to it the place does change.
        r.my_work()
        told = "never"
        if re.fullmatch(r"\d{4}-\d\d-\d\d", saved or "", re.ASCII):
            try:
                told = said(date.fromisoformat(saved))
            except ValueError:
                pass
        event(f"a day: {told != 'never'}")
        expect_said(r, f"Last saved to a file: {told}.")
        assert r.writes() == []
        assert r.errors == []

    try:
        opens()
    finally:
        r.context.close()


@pytest.mark.parametrize("stage", STAGES)
def test_a_copy_in_a_chosen_place_counts_when_it_is_there(review, stage):
    r = review(MINE, script=window(wait=stage) + seeded(1)).r
    r.my_work().in_dialog(SAVE).click()
    held_at(r, stage)
    assert r.note(SAVED) is None
    let_go(r)
    r.expect_dialog("My work", f"Saved: {CHOSEN}.")
    expect_said(r, f"Last saved to a file: {said(TODAY)}.")
    assert r.note(SAVED) == after(0)


def test_a_window_closed_without_saving_is_no_copy(review):
    script = window(fails="window", error="AbortError") + seeded(1)
    r = review(MINE, script=script, beside=HERE | {SAVED: after(-30)}).r
    r.my_work().in_dialog(SAVE).click()
    r.page.wait_for_function("asked.length === 1")
    r.frames()
    assert r.note(SAVED) == after(-30)
    r.choose_file(OTHER)
    answer(r, "Save and open")
    r.page.wait_for_function("asked.length === 2")
    r.frames()
    assert r.note(SAVED) == after(-30)
    # When the window fails, there is a download instead, and that is a copy.
    change_plan(r, error="SecurityError")
    r.save_file("Save and open")
    r.expect_dialog("Is the file saved?")
    assert r.note(SAVED) == after(0)


@pytest.mark.parametrize(
    ("outcome", "copied"),
    [("", True), ("AbortError", False), ("NotAllowedError", False)],
    ids=["shared", "closed", "failed"],
)
def test_sharing_is_a_copy_only_when_it_succeeds(review, outcome, copied):
    error = f"throw new DOMException('no', '{outcome}');" if outcome else ""
    r = review(MINE, script=share(error)).r
    r.my_work().in_dialog("Share").click()
    r.page.wait_for_function("shared.length")
    r.frames()
    expect(r.page.get_by_text(FAILED)).to_have_count(int(outcome == "NotAllowedError"))
    assert r.note(SAVED) == (after(0) if copied else None)
    close(r)
    r.my_work()
    expect_said(r, f"Last saved to a file: {said(TODAY) if copied else 'never'}.")


def test_an_opened_file_is_a_copy_and_a_refused_one_is_not(review):
    r = review(MINE, beside=HERE, script=faulty() + seeded(1)).r
    r.my_work().choose_file("{")
    refused(r)
    r.choose_file(OTHER, "Choose another file")
    r.expect_dialog("Save your current work first?")
    r.in_dialog("Cancel").click()
    assert r.note(SAVED) is None
    r.my_work().choose_file(OTHER)
    r.expect_dialog("Save your current work first?")
    # Only the chapters cannot be stored, so the note of the day could be.
    r.page.evaluate("""() => {
      const real = Storage.prototype.setItem;
      Storage.prototype.setItem = function (key, text) {
        if (window.full && key.startsWith('tripla-john-')) {
          throw new DOMException('full', 'QuotaExceededError');
        }
        return real.call(this, key, text);
      };
      window.full = true;
    }""")
    r.in_dialog("Open without saving").click()
    cannot_store(r)
    assert r.note(SAVED) is None
    close(r)
    r.page.evaluate("window.full = false")
    r.my_work().choose_file(OTHER)
    answer(r)
    r.expect_dialog("Opened")
    close(r)
    assert r.note(SAVED) == after(0)
    r.my_work()
    expect_said(r, f"Last saved to a file: {said(TODAY)}.")


def test_a_day_that_cannot_be_stored_does_not_stop_the_saving(review):
    r = review(MINE, script=faulty() + window() + seeded(1)).r
    set_fault(r, "setItem")
    r.my_work().in_dialog(SAVE).click()
    r.expect_dialog("My work", f"Saved: {CHOSEN}.")
    assert len(files(r)) == 1


# The reminder


@pytest.mark.parametrize(
    ("ago", "reminded"),
    [(None, True), (0, False), (1, False), (13, False), (14, True), (400, True)],
)
def test_the_reminder_comes_after_two_weeks_without_a_copy(review, ago, reminded):
    beside = {} if ago is None else {SAVED: after(-ago)}
    check = review(WORD, beside=beside).start()
    log = check.play()
    last = "never" if ago is None else said(TODAY - timedelta(ago))
    assert (f"{REMINDER}{last}." in log["end"]["text"]) == reminded
    assert ("Last saved to a file" in log["end"]["text"]) == reminded
    assert (SAVE in log["end"]["buttons"]) == reminded


def test_the_two_weeks_are_days_of_the_calendar(review):
    # Saved a minute before midnight, 13 days and two minutes ago; and the clocks go forward in
    # between, so that these days are an hour short.
    for days, reminded in ((13, False), (14, True)):
        check = review(WORD, day=date(2027, 3, 20), hour=12)
        r = check.r
        check.set_time(date(2027, 3, 20), 23, 59)
        r.my_work().save_file()
        close(r)
        check.set_time(date(2027, 3, 20) + timedelta(days), 0, 1)
        log = check.start().play()
        assert (f"{REMINDER}20 March 2027." in log["end"]["text"]) == reminded


@pytest.mark.parametrize("ahead", [1, 13, 14, 4000])
def test_a_copy_of_a_day_to_come_does_not_silence_the_reminder(review, ahead):
    # A clock was wrong, then or now, so nobody knows how old the copy is. Taken for a new one, it
    # would keep the reminder away until that day.
    check = review(WORD, beside={SAVED: after(ahead)}).start()
    end = check.play()["end"]
    assert f"{REMINDER}{said(TODAY + timedelta(ahead))}." in end["text"]
    # A copy made now ends it.
    with check.page.expect_download():
        check.button(SAVE).click()
    expect(check.dialog).not_to_contain_text("Last saved")
    assert check.r.note(SAVED) == after(0)


def test_the_button_leaves_reviews_out_of_reach_out_of_the_file(review):
    check = at_the_end(review, script=DENIED.replace("NOW", "false") + window() + seeded(1))
    check.page.evaluate("window.denied = true")
    check.button(SAVE).click()
    expect(check.dialog).to_contain_text(f"Saved: {CHOSEN}.")
    [(_, text)] = files(check.r)
    assert "review" not in json.loads(text)
    assert list(json.loads(text)["chapters"]) == ["1", "6", "10"]


def missing_said(check, told):
    """What the end says after the outcome of a saving, up to the next button."""
    text = " ".join(check.dialog.inner_text().split())
    assert text.count(told) == 1
    found = re.findall(r"[^.]* could not be read and (?:is|are) not in the file\.", text)
    assert all(text.index(told) < text.index(sentence) for sentence in found)
    return [sentence.strip() for sentence in found]


@pytest.mark.parametrize("way", ["window", "download"])
@pytest.mark.parametrize(
    ("chapters", "reviews", "said"),
    [
        ([], True, [MISSING]),
        ([10], False, ["John 10 could not be read and is not in the file."]),
        (
            [10, 1],
            True,
            ["John 1, 10 could not be read and are not in the file.", MISSING],
        ),
        ([], False, []),
    ],
)
def test_the_button_says_what_is_not_in_the_file(review, way, chapters, reviews, said):
    # The reminder promises a copy of the work, so a copy with a hole in it must not pass for one.
    script = unreadable(*chapters) + "{" + DENIED.replace("NOW", "false") + "}" + seeded(1)
    if way == "window":
        script = window(wait="write") + script
    check = at_the_end(review, script=script)
    check.page.evaluate("denied => { window.denied = denied }", reviews)
    if way == "window":
        check.button(SAVE).click()
        held_at(check.r, "write")
        # The file is made by now, and what can be read since is not in it.
        check.page.evaluate("window.denied = false; window.unreadable = []")
        let_go(check.r)
        told = f"Saved: {CHOSEN}."
        expect(check.dialog).to_contain_text(told)
        [(_, text)] = files(check.r)
    else:
        with check.page.expect_download() as download:
            check.button(SAVE).click()
        text = Path(download.value.path()).read_text(encoding="utf-8")
        told = f"Saving {download.value.suggested_filename}. Look for it in your downloads."
        expect(check.dialog).to_contain_text(told)
    file = json.loads(text)
    assert ("review" in file) != reviews
    assert [n for n in (1, 6, 10) if str(n) not in file["chapters"]] == sorted(chapters)
    assert missing_said(check, told) == said


def test_the_button_without_any_storage_says_that_nothing_could_be_read(review, lesson):
    # A mistake kept in the page alone comes back on the next day, if the page is still open.
    check = review(script=faulty("both") + seeded(1)).open(PAIRS)
    slipped = slip_in_pairs(check, lesson)
    check.page.keyboard.press("Escape")
    check.r.field(1).fill("Potem")
    check.set_time(TODAY + timedelta(1)).look_again()
    check.start()
    play_blind(check, [slipped])
    with check.page.expect_download():
        check.button(SAVE).click()
    expect(check.dialog).to_contain_text("Look for it in your downloads.")
    expect(check.dialog).to_contain_text(NOTHING_READ)
    expect(check.dialog).not_to_contain_text("not in the file")


def test_the_reminder_is_nowhere_but_at_the_end_of_a_review(review, lesson):
    check = review({**WORD, "w:ζωή": [0, after(0)]}, beside=HERE)
    check.open()
    expect(check.dialog).not_to_contain_text("Last saved")
    check.match(lesson.words.values(), 1)
    expect(check.heading(PAIRS)).to_be_visible()
    expect(check.dialog).not_to_contain_text("Last saved")
    check.r.open("#6")
    check.start()
    log = check.play()
    for it in log["askings"]:
        assert "Last saved" not in it["end"]["text"]
        assert SAVE not in it["end"]["buttons"]
    assert log["end"]["text"].count("Last saved to a file") == 1
    check.button("Done for today").click()
    expect(check.heading(ENTRY)).to_be_visible()
    expect(check.dialog).not_to_contain_text("Last saved")


def test_nothing_is_asked_for_when_there_is_nothing_to_save(review):
    # The last item is known by now, and there is no translation.
    known = {"w:φῶς": [3, after(0)]}
    log = review(known).start().play()
    assert "no more reviews" in log["end"]["text"]
    assert "Last saved" not in log["end"]["text"]
    # With one it is the translation that has no copy.
    log = review(known, beside=HERE).start().play()
    assert f"{REMINDER}never." in log["end"]["text"]


def at_the_end(review, **options):
    check = review(MINE, beside=HERE, **options).start()
    check.play()
    expect(check.dialog).to_contain_text(REMINDER + "never.")
    return check


def test_the_button_saves_and_the_reminder_goes(review):
    check = at_the_end(review, script=window() + seeded(1))
    check.button(SAVE).click()
    expect(check.dialog.get_by_text(f"Saved: {CHOSEN}.")).to_be_visible()
    expect(check.dialog.locator("img")).to_have_count(0)
    expect(check.dialog).not_to_contain_text("Last saved")
    expect(check.button(SAVE)).to_have_count(0)
    # The result stays, and the keyboard does not start again from the top.
    expect(check.heading(REVIEW)).to_be_visible()
    expect(check.heading("2 of 2 right the first time")).to_be_visible()
    assert check.dialog.evaluate("d => d.contains(document.activeElement)")
    [(_, text)] = files(check.r)
    file = json.loads(text)
    # What the review has just changed is in it.
    assert file["review"]["items"] == items(check.r) != MINE
    assert list(file["chapters"]) == ["1", "6", "10"]
    assert check.r.note(SAVED) == after(0)
    check.button("Done for today").click()
    expect(check.heading(ENTRY)).to_be_visible()


def test_the_button_downloads_where_there_is_no_window(review):
    check = at_the_end(review)
    with check.page.expect_download() as download:
        check.button(SAVE).click()
    name = download.value.suggested_filename
    assert name == f"tripla-john-{after(0)}.txt"
    told = f"Saving {name}. Look for it in your downloads."
    expect(check.dialog.get_by_role("status").filter(has_text=told)).to_be_visible()
    expect(check.dialog).not_to_contain_text("Last saved")
    expect(check.button(SAVE)).to_have_count(0)
    assert check.r.note(SAVED) == after(0)


def test_a_window_closed_without_saving_leaves_the_reminder(review):
    check = at_the_end(review, script=window(fails="window", error="AbortError") + seeded(1))
    before = check.dialog.inner_text()
    check.button(SAVE).click()
    check.page.wait_for_function("asked.length === 1")
    check.r.frames()
    assert check.dialog.inner_text() == before
    assert check.r.note(SAVED) is None
    # And it can be opened again.
    change_plan(check.r, fails=None)
    check.button(SAVE).click()
    expect(check.dialog).to_contain_text(f"Saved: {CHOSEN}.")


@pytest.mark.parametrize("stage", ["window", "close"])
def test_a_second_click_on_the_button_saves_nothing_twice(review, stage):
    check = at_the_end(review, script=window(wait=stage) + seeded(1))
    check.button(SAVE).evaluate("button => { button.click(); button.click() }")
    held_at(check.r, stage)
    change_plan(check.r, wait=None)
    let_go(check.r)
    expect(check.dialog).to_contain_text(f"Saved: {CHOSEN}.")
    check.r.frames()
    assert len(check.page.evaluate("asked")) == len(files(check.r)) == 1


@pytest.mark.parametrize("way", ["Escape", "Done for today", "elsewhere"])
def test_a_reader_who_left_while_it_was_being_saved_is_not_disturbed(review, way):
    check = at_the_end(review, script=window(wait="close") + seeded(1))
    check.button(SAVE).click()
    held_at(check.r, "close")
    if way == "Escape":
        check.page.keyboard.press("Escape")
        check.expect_closed()
    else:
        check.button("Done for today").click()
        expect(check.heading(ENTRY)).to_be_visible()
    if way == "elsewhere":
        check.choice(PAIRS).click()
        expect(check.heading(PAIRS)).to_be_visible()
    seen = check.dialog.inner_text() if check.dialog.count() else None
    let_go(check.r)
    check.page.wait_for_function("files.length === 1")
    check.r.frames()
    assert (check.dialog.inner_text() if check.dialog.count() else None) == seen
    # It is a copy all the same.
    check.page.wait_for_function("key => localStorage.getItem(key)", arg=SAVED)


def test_after_a_copy_the_next_portion_ends_without_a_reminder(review, lesson):
    check = review({i: [0, after(0)] for i in lesson.some(14)}).start()
    assert f"{REMINDER}never." in check.play()["end"]["text"]
    with check.page.expect_download():
        check.button(SAVE).click()
    expect(check.dialog).not_to_contain_text("Last saved")
    check.button("Go on with 4 more").click()
    expect(check.dialog).to_contain_text("1 of 4")
    end = check.play()["end"]
    assert "Last saved" not in end["text"]


@pytest.mark.parametrize("width", [375, 1440, 1920])
def test_the_reminder_fits_in_the_window(review, width):
    check = at_the_end(review, width=width, height=700)
    faults = "() => {" + SEE + "return faults(); }"
    assert check.page.evaluate(faults) == []
    with check.page.expect_download():
        check.button(SAVE).click()
    expect(check.dialog).to_contain_text("Look for it in your downloads.")
    assert check.page.evaluate(faults) == []
