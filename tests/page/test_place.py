"""Where the reader stopped: kept while reading, and found again when the page opens."""

import pytest
from playwright.sync_api import expect

from exercises import KEY
from pages import PAGE
from reader import PLACE
from review import TODAY, after
from test_chapters import NOWHERE, assert_in_sight
from test_files import close
from test_saved import expect_notice, faulty, key, set_fault

WIDTHS = [375, 1440]
LOGOS = [("gr", 1, "ὁ"), ("gr", 1, "Λόγος")]


def expect_place(r, *places):
    """The page comes to keep one of these places. It may wait until the scrolling is over."""
    r.page.wait_for_function(
        "([key, places]) => places.includes(localStorage.getItem(key))", arg=[PLACE, places]
    )


def top_of(r, verse):
    """Where the page is scrolled to when the verse is at the top, as its address does it."""
    return r.cell("gr", verse).evaluate("""e => {
      const now = scrollY;
      e.scrollIntoView();
      const there = scrollY;
      scrollTo(0, now);
      return there;
    }""")


def stop_at(r, verse, further=0):
    """Scrolls by hand until the verse is at the top, or a little further."""
    r.page.mouse.move(200, 500)
    r.page.mouse.wheel(0, top_of(r, verse) + further - r.scrolled())
    r.page.wait_for_function(
        "y => Math.abs(scrollY - y) < 2", arg=round(top_of(r, verse) + further)
    )


# Kept, and found again


@pytest.mark.parametrize("width", [*WIDTHS, 1920])
@pytest.mark.parametrize(("chapter", "verse"), [(6, 44), (1, 14), (21, 7)])
def test_the_page_opens_where_the_reader_stopped(reader, john, width, chapter, verse):
    r = reader(width=width).open(f"#{chapter}")
    stop_at(r, verse)
    expect_place(r, f"{chapter}:{verse}")
    r.open()
    r.expect_chapter(chapter, len(john[chapter]))
    assert_in_sight(r, verse)
    # Nothing else is done for the reader.
    r.rest()
    assert r.lit() == []
    assert r.bar_words() == []
    assert r.in_focus() is None
    assert r.shown_verses() == []
    expect(r.page.get_by_role("dialog")).to_have_count(0)
    assert r.page.url == PAGE.as_uri()


def test_opening_at_a_place_adds_nothing_to_the_history(reader):
    r = reader()
    length = "history.length"
    bare = r.open().page.evaluate(length)
    # Opened in a new tab, which has no history yet.
    r.seed({PLACE: "6:44"})
    other = r.tab()
    other.open()
    other.expect_chapter(6)
    assert other.page.evaluate(length) == bare
    other.page.go_back()
    assert other.page.url == "about:blank"


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("verse", [1, 2, 3, 35, 71])
def test_the_place_does_not_move_with_every_opening(reader, width, verse):
    # Kept as another verse than the one it was opened at, it would creep a verse a day.
    r = reader(width=width).open(f"#6:{verse}")
    if verse == 71:
        # The last verses cannot come to the top, so it is one before them that is kept.
        stop_at(r, 20)
        r.page.evaluate("scrollTo(0, document.documentElement.scrollHeight)")
        expect_place(r, *(f"6:{v}" for v in range(60, 72)))
        kept = r.note(PLACE)
    else:
        kept = f"6:{verse}"
    r.seed({PLACE: kept}).open()
    r.expect_chapter(6)
    opened = r.scrolled()
    # Elsewhere and back to the very same point.
    r.page.evaluate("scrollTo(0, 9000)")
    r.page.wait_for_function(
        "([key, kept]) => localStorage.getItem(key) !== kept", arg=[PLACE, kept]
    )
    r.page.evaluate("y => scrollTo(0, y)", opened)
    expect_place(r, kept)


@pytest.mark.parametrize("width", WIDTHS)
def test_in_the_middle_of_a_verse_it_is_that_verse_or_the_next(reader, width):
    r = reader(width=width).open("#6")
    for verse in (10, 40):
        half = (top_of(r, verse + 1) - top_of(r, verse)) / 2
        stop_at(r, verse, further=half)
        expect_place(r, f"6:{verse}", f"6:{verse + 1}")


def test_a_place_kept_on_a_wide_screen_is_found_on_a_narrow_one(reader):
    r = reader().open("#6")
    stop_at(r, 44)
    expect_place(r, "6:44")
    r.page.set_viewport_size({"width": 375, "height": 800})
    r.open()
    r.expect_chapter(6)
    assert_in_sight(r, 44)


def test_the_top_of_a_chapter_is_its_first_verse(reader):
    # Without any scrolling: the page is at its top before and after.
    r = reader().open("#6")
    r.button("Next chapter").click()
    r.expect_chapter(7)
    expect_place(r, "7:1")
    r.chapter_select.select_option(label="12")
    r.expect_chapter(12)
    expect_place(r, "12:1")
    r.open()
    r.expect_chapter(12)
    assert r.scrolled() < 400
    expect(r.cell("gr", 1)).to_be_in_viewport()


def test_reading_back_up_is_followed_too(reader):
    r = reader().open("#6:44")
    stop_at(r, 20)
    expect_place(r, "6:20")
    r.page.evaluate("scrollTo(0, 0)")
    expect_place(r, "6:1")


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("chapter", [1, 6])
def test_a_place_at_the_first_verse_opens_at_the_very_top(reader, width, chapter):
    # The first verse begins below the header, and a page that hides its header at every opening
    # would look as if it had been scrolled.
    r = reader(width=width).seed({PLACE: f"{chapter}:1"}).open()
    r.expect_chapter(chapter)
    r.frames()
    assert r.scrolled() == 0


# When there is another place, or none


@pytest.mark.parametrize(
    ("address", "chapter", "verse"), [("#3:16", 3, 16), ("#3", 3, None), ("#1", 1, None)]
)
def test_a_place_in_the_address_wins(reader, address, chapter, verse):
    r = reader().seed({PLACE: "6:44"}).open(address)
    r.expect_chapter(chapter)
    if verse:
        assert_in_sight(r, verse)
    else:
        assert r.scrolled() == 0
    assert r.lit() == []


@pytest.mark.parametrize("address", NOWHERE)
def test_an_address_of_no_chapter_is_no_place(reader, address):
    r = reader().seed({PLACE: "6:44"}).open(address)
    r.expect_chapter(6)
    if address != "#":
        # With nothing after it, the browser itself goes to the top of the page once it has loaded.
        assert_in_sight(r, 44)
    assert r.lit() == []
    # Also later, when another place has been kept: it leads to where the page opened.
    r.go("#3:16")
    r.expect_chapter(3)
    expect_place(r, "3:16")
    r.go(address)
    r.expect_chapter(6)


UNSOUND = ["", "x", "6", "6:", ":44", "0:1", "22:1", "6:0", "6:72", "1:52", "99:99", "6:44x"]
UNSOUND += [" 6:44", "6:44 ", "6:44:1", "-6:44", "6:-1", "6.0:44", "6:4.5", "6e0:44", "6,44"]
UNSOUND += ["٦:٤٤", "null", "NaN:NaN", "__proto__:1", '"6:44"', "[6,44]", "#6:44", "6:44\n"]
UNSOUND += ["6:" + "9" * 400, "<img src=x onerror=boom()>:1"]


@pytest.mark.parametrize("unsound", UNSOUND)
def test_a_place_that_is_none_opens_the_first_chapter(reader, unsound):
    r = reader().seed({PLACE: unsound}).open()
    r.expect_chapter(1, 51)
    assert r.scrolled() == 0
    assert r.lit() == LOGOS


@pytest.mark.parametrize("fault", ["getItem", "setItem", "both"])
def test_a_place_that_cannot_be_read_or_kept_disturbs_nobody(reader, fault):
    r = reader(script=faulty(fault)).seed({PLACE: "6:44"}).open()
    r.expect_chapter(6 if fault == "setItem" else 1)
    r.go("#7")
    r.expect_chapter(7)
    stop_at(r, 20)
    r.frames()
    # It is not the reader's work.
    expect_notice(r)
    set_fault(r, None)
    stop_at(r, 30)
    expect_place(r, "7:30")


# The start of the Gospel


@pytest.mark.parametrize("place", ["1:1", "1:20", "6:44"])
def test_the_word_lit_at_the_start_is_for_a_page_without_a_place(reader, place):
    r = reader().seed({PLACE: place}).open()
    assert r.lit() == []
    expect(r.bar).to_contain_text("Choose a word")
    r.go("#2")
    r.expect_chapter(2)
    r.go("#1")
    r.expect_chapter(1)
    assert r.lit() == []


def test_a_page_that_was_only_opened_keeps_no_place(reader):
    r = reader()
    for _ in range(3):
        r.open()
        r.frames()
        r.expect_chapter(1)
        assert r.lit() == LOGOS
        assert r.notes(PLACE) == []


# When it is written


def test_a_scroll_is_written_when_it_stops_and_not_all_the_way(reader):
    r = reader().open("#6")
    steps = 40
    r.page.mouse.move(700, 500)
    for _ in range(steps):
        # Further than most verses are high, so there is another one at the top each time.
        r.page.mouse.wheel(0, 150)
        r.frames()
    r.page.wait_for_function("scrollY > 3000")
    r.page.wait_for_function("key => localStorage.getItem(key)", arg=PLACE)
    assert 1 <= len(r.notes(PLACE)) <= steps / 4


def stop_the_clock(r):
    """From now on the timers of the page go only when the test lets time pass."""
    r.page.clock.install(time=TODAY.isoformat())
    r.page.clock.pause_at(TODAY.isoformat() + "T12:00:00")


def scroll_to(r, y):
    """Scrolls and waits until the page has heard of it: its own listener was there first."""
    r.page.evaluate(
        """y => new Promise(heard => {
          addEventListener('scroll', heard, {once: true});
          scrollTo(0, y);
        })""",
        y,
    )


@pytest.mark.parametrize(
    ("kept", "address"),
    [(None, ""), (None, "#6:44"), (None, "#6"), ("6:44", ""), ("6:1", ""), ("6:44", "#3:16")],
)
def test_opening_writes_nothing_however_long_the_page_stays_open(reader, kept, address):
    r = reader()
    r.seed({PLACE: kept} if kept else {})
    stop_the_clock(r)
    r.open(address)
    r.page.clock.run_for(60_000)
    assert r.notes(PLACE) == []
    assert r.note(PLACE) == kept
    assert r.writes() == []


def test_the_place_is_written_once_a_moment_after_the_last_scroll(reader):
    r = reader()
    stop_the_clock(r)
    r.open("#6")
    places = {v: top_of(r, v) for v in (20, 30, 40, 50)}
    step, waited = 20, 0
    scroll_to(r, places[20])
    while not r.notes(PLACE):
        assert waited < 1000, "a page closed a second after the scroll would lose it"
        r.page.clock.run_for(step)
        waited += step
    assert waited > step, "it is written at once, so all the way of a scroll"
    assert r.notes(PLACE) == ["6:20"]
    # Every scroll within that time begins it anew.
    for verse in (30, 40, 50):
        scroll_to(r, places[verse])
        r.page.clock.run_for(waited - step)
        assert r.notes(PLACE) == ["6:20"]
    r.page.clock.run_for(step)
    assert r.notes(PLACE) == ["6:20", "6:50"]
    r.page.clock.run_for(60_000)
    assert r.notes(PLACE) == ["6:20", "6:50"]


def test_only_the_place_is_written_while_reading(reader):
    work = {key(6): {"open": [0], "mine": ["Potem"]}, KEY: {"items": {"w:φῶς": [0, after(0)]}}}
    r = reader().seed(work).open("#6")
    before = r.storage()
    stop_at(r, 44)
    expect_place(r, "6:44")
    assert r.writes() == []
    assert r.storage() == before


# Back and forward


def test_back_leads_to_where_the_page_was_opened(reader):
    r = reader().seed({PLACE: "6:44"}).open()
    r.expect_chapter(6)
    r.button("Next chapter").click()
    r.expect_chapter(7)
    stop_at(r, 30)
    expect_place(r, "7:30")
    r.go("#3:16")
    r.expect_chapter(3)
    r.page.go_back()
    r.expect_chapter(7)
    # This address has no place, and it stands for the one where the page opened. It is not the
    # place kept last, or Back would stay in chapter 7.
    r.page.go_back()
    r.expect_chapter(6)
    r.page.go_forward()
    r.expect_chapter(7)


def test_back_to_a_page_opened_without_a_place_is_back_to_the_first_chapter(reader):
    r = reader().open()
    r.go("#6:44")
    r.expect_chapter(6)
    stop_at(r, 50)
    expect_place(r, "6:50")
    r.page.go_back()
    r.expect_chapter(1)


def test_a_page_loaded_again_is_where_it_was(reader):
    r = reader().seed({PLACE: "6:44"}).open()
    stop_at(r, 60)
    expect_place(r, "6:60")
    r.page.reload()
    r.expect_chapter(6)
    r.frames()
    assert_in_sight(r, 60)


# Two tabs


def test_the_tab_that_was_read_last_tells_the_place(reader):
    first = reader().open("#6")
    stop_at(first, 44)
    expect_place(first, "6:44")
    second = first.tab().open("#10")
    stop_at(second, 11)
    expect_place(second, "10:11")
    # The first tab stays where it is.
    first.expect_chapter(6)
    assert_in_sight(first, 44)
    third = first.tab().open()
    third.expect_chapter(10)
    assert_in_sight(third, 11)
    stop_at(first, 50)
    expect_place(first, "6:50")
    fourth = first.tab().open()
    fourth.expect_chapter(6)
    assert_in_sight(fourth, 50)
    second.expect_chapter(10)


# Beside the work


def test_the_place_is_not_in_a_file_and_no_file_moves_the_reader(reader):
    r = reader().seed({key(6): {"open": [], "mine": ["Potem"]}, PLACE: "6:44"}).open()
    _, text = r.my_work().save_file()
    assert "6:44" not in text and "place" not in text
    before = r.scrolled()
    r.choose_file(text)
    r.expect_dialog("Save your current work first?")
    r.in_dialog("Open without saving").click()
    r.expect_dialog("Opened")
    close(r)
    r.expect_chapter(6)
    assert r.scrolled() == before
