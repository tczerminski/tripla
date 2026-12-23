"""The number of today's review in the header: a small red disc that moves nothing."""

import re
from datetime import timedelta

import pytest
from playwright.sync_api import expect

from exercises import ENTRY
from reader import OUTSIDE
from review import TODAY, after, number_on_disc
from test_layout import BUTTONS, middle

WIDTHS = [375, 768, 1040, 1341, 1366, 1439, 1440, 1920, 2560]


def boxes(r):
    names = [re.compile(f"^{ENTRY}") if name == ENTRY else name for name in BUTTONS]
    buttons = r.page.locator("header .do, header").first
    found = [buttons.get_by_role("button", name=n, exact=isinstance(n, str)) for n in names]
    return [r.box(b) for b in found], r.box(r.page.get_by_role("heading", level=1))


@pytest.mark.parametrize("number", [1, 10])
@pytest.mark.parametrize("width", WIDTHS)
def test_the_disc_leaves_the_header_as_it_is(review, lesson, width, number):
    items = lesson.some(number)
    check = review(address="#6", width=width, height=800)
    r = check.r
    plain, title = boxes(r)
    height = r.box(r.page.locator("header"))["height"]
    assert number_on_disc(check) is None
    check.write({i: [0, after(0)] for i in items})
    assert number_on_disc(check) == str(number)
    now, same = boxes(r)
    assert same == title
    assert r.box(r.page.locator("header"))["height"] == height
    # The buttons stand in the same rows, side by side, and the header ends where it ended.
    assert [round(middle(b)[1]) for b in now] == [round(middle(b)[1]) for b in plain]
    for a, b in zip(now, now[1:], strict=False):
        assert a["x"] + a["width"] <= b["x"] or a["y"] + a["height"] <= b["y"]
    if abs(middle(now[0])[1] - middle(title)[1]) < 1:
        assert abs(now[-1]["x"] + now[-1]["width"] - plain[-1]["x"] - plain[-1]["width"]) < 1
        arrow = r.box(r.button("Next chapter"))
        assert arrow["x"] + arrow["width"] <= now[0]["x"]
    assert r.page.evaluate(OUTSIDE) == []
    assert r.page.evaluate("document.documentElement.scrollWidth") <= width


@pytest.mark.parametrize("width", [375, 1440])
@pytest.mark.parametrize("number", [1, 10])
def test_the_disc_is_a_small_circle_beside_the_name(review, lesson, width, number):
    check = review({i: [0, after(0)] for i in lesson.some(number)}, width=width, height=800)
    entry = check.page.locator("header").get_by_role("button", name=re.compile(f"^{ENTRY}"))
    disc = check.r.box(entry.get_by_text(str(number), exact=True))
    button = check.r.box(entry)
    assert 16 <= disc["height"] <= 26 and disc["height"] <= disc["width"] + 1 <= 32
    assert (
        button["x"] < disc["x"] and disc["x"] + disc["width"] <= button["x"] + button["width"] + 1
    )
    assert button["height"] >= 44


def test_a_screen_reader_hears_what_the_number_is(review, lesson):
    check = review({i: [0, after(0)] for i in lesson.some(4)})
    name = re.compile(rf"^{ENTRY}\s+\(4 to review today\)$")
    entry = check.page.get_by_role("button", name=name)
    expect(entry).to_have_count(1)
    # And nobody sees the words: they take no room in the line.
    words = entry.get_by_text("to review today").last.bounding_box()
    assert words is None or words["width"] <= 1
    entry.click()
    expect(check.heading(ENTRY)).to_be_visible()
    check.page.keyboard.press("Escape")
    expect(entry).to_be_focused()


@pytest.mark.parametrize("width", [375, 1440])
@pytest.mark.parametrize("change", ["the same number", "another number"])
def test_a_press_on_the_disc_opens_the_dialog_though_the_number_is_drawn_anew(
    review, lesson, width, change
):
    # A press into a window without the focus brings the focus first, and with it the number of
    # now. A click is one only when its two ends meet in an element that is still there.
    items = {i: [1, after(k)] for k, i in enumerate(lesson.some(2))}
    check = review(items, width=width, height=800)
    disc = check.r.box(check.entry.get_by_text("1", exact=True))
    check.page.mouse.move(*middle(disc))
    check.page.mouse.down()
    if change == "another number":
        check.set_time(TODAY + timedelta(1))
    check.look_again()
    check.page.mouse.up()
    expect(check.heading(ENTRY)).to_be_visible()
    assert number_on_disc(check) == ("1" if change == "the same number" else "2")
