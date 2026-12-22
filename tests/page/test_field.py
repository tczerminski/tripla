"""The field for the reader's own translation: a plain text field and nothing over it."""

import pytest
from playwright.sync_api import expect

from test_saved import LINKS, key

TEXT = "Potem odszedł Jezus"
# As an older page wrote it: its words are linked to the first three Greek words.
LINKED = {key(6): {"open": [0], "mine": [TEXT], "links": [["1", "2", "3"]]}}
# Where a letter of the first line of a field stands on the screen.
PLACE = """(field, before) => {
  const {left, top} = field.getBoundingClientRect(), style = getComputedStyle(field);
  const pen = document.createElement('canvas').getContext('2d');
  pen.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  return [left + parseFloat(style.paddingLeft) + pen.measureText(before).width,
    top + parseFloat(style.paddingTop) + parseFloat(style.lineHeight) / 2];
}"""
CARET = "field => [document.activeElement === field, field.selectionStart, field.selectionEnd]"
LOOK = """e => { const s = getComputedStyle(e);
  return [s.fontFamily, s.fontSize, s.fontWeight, s.fontStyle, s.lineHeight, s.color] }"""


def test_the_bar_has_one_button_in_every_state(reader):
    r = reader().seed(LINKED).open("#6")

    def one(name="Show meaning"):
        # Also none that is only hidden.
        assert r.bar.locator("button").all_text_contents() == [name]

    one()
    r.choose(1, 1)
    one()
    r.field(1).focus()
    one()
    r.field(2).fill("nowy wers")
    r.choose(2, 1)
    one()
    r.greek(3, 1).hover()
    one()
    r.hints_button(1).click()
    r.hint(1).click()
    one()
    r.button("Show meaning").click()
    one("Hide meaning")
    r.go("#1")
    r.expect_chapter(1)
    one("Hide meaning")
    expect(r.page.get_by_role("button", name="Link")).to_have_count(0)


@pytest.mark.parametrize("chosen", ["nothing", "a word", "a hint"])
def test_an_own_word_lights_nothing_and_a_click_puts_the_caret_there(reader, chosen):
    r = reader().seed(LINKED).open("#6")
    if chosen == "a word":
        r.choose(1, 4)
    elif chosen == "a hint":
        r.hints_button(1).click()
        r.hint(1).click()
        r.rest()
    lit, words, before = r.lit(), r.bar_words(), r.storage()
    assert bool(lit) == (chosen != "nothing")
    field = r.field(1)
    for at in (2, len("Potem od"), len("Potem odszedł Je")):
        x, y = field.evaluate(PLACE, TEXT[:at])
        r.page.mouse.move(x, y)
        r.frames()
        assert (r.lit(), r.bar_words()) == (lit, words), at
        r.page.mouse.click(x, y)
        r.frames()
        assert (r.lit(), r.bar_words()) == (lit, words), at
        assert field.evaluate(CARET) == [True, at, at]
    assert r.storage() == before
    r.page.keyboard.type("X")
    assert r.fields()[0] == "Potem odszedł JeXzus"
    r.rest()
    assert (r.lit(), r.bar_words()) == (lit, words)


def test_a_linked_greek_word_lights_no_own_word(reader):
    r = reader().seed(LINKED).open("#6")
    for n in (1, 2, 3):
        r.greek(1, n).hover()
        assert {column for column, _, _ in r.lit()} <= {"gr", "pl"}
        assert len(r.lit("gr")) == 1


@pytest.mark.parametrize("links", [LINKS["sound"], LINKS["none"]], ids=["links", "no links"])
def test_the_own_text_is_on_the_page_once(reader, links):
    r = reader().seed({key(6): {"open": [], "mine": [TEXT], "links": links}}).open("#6")
    r.field(2).fill("drugi wers")
    for verse, text in ((1, TEXT), (2, "drugi wers")):
        beside = r.cell("my", verse).evaluate("""cell => {
          const copy = cell.cloneNode(true);
          copy.querySelector('textarea').remove();
          return copy.textContent;
        }""")
        assert text not in beside


@pytest.mark.parametrize("width", [375, 1440, 1920])
def test_the_field_looks_like_the_translation_and_grows_with_its_text(reader, width):
    r = reader(width=width, height=900).open("#6")
    r.button("Show verse 1").click()
    field = r.field(1)
    assert field.evaluate(LOOK) == r.cell("pl", 1).locator(".t").evaluate(LOOK)
    line = field.evaluate("field => parseFloat(getComputedStyle(field).lineHeight)")
    empty = r.box(field)["height"]
    assert abs(empty - 2 * line) <= 2

    def all_of_it_is_shown():
        assert field.evaluate("field => field.scrollHeight - field.clientHeight") == 0

    long = "długi wiersz, który się nie mieści w jednej linii " * 12
    field.fill(long)
    all_of_it_is_shown()
    full = r.box(field)["height"]
    assert full > empty + 3 * line
    # The hints stand under the field, not over it.
    assert r.box(r.hints_button(1))["y"] >= r.box(field)["y"] + full - 1
    r.open("#6")
    all_of_it_is_shown()
    assert abs(r.box(field)["height"] - full) < 1
    r.tab().open("#6").field(1).fill(long + long)
    expect(field).to_have_value(long + long)
    all_of_it_is_shown()
    assert r.box(field)["height"] > full + 3 * line
    r.page.set_viewport_size({"width": width - 50, "height": 900})
    r.frames()
    all_of_it_is_shown()
    field.fill("krótki")
    all_of_it_is_shown()
    assert r.box(field)["height"] < full


@pytest.mark.parametrize("how", ["typed", "from another tab"])
def test_the_thread_stays_on_its_words_when_a_field_above_grows(reader, how):
    r = reader().open("#6")
    r.button("Show verse 3").click()
    r.choose(3, 2)

    def ends():
        """The ends of the thread, and the middle of the lower edge of the words it joins."""
        return r.page.evaluate("""() => {
          const thread = document.querySelector('#net path');
          const net = thread.ownerSVGElement.getBoundingClientRect();
          return [0, thread.getTotalLength()].flatMap(at => {
            const {x, y} = thread.getPointAtLength(at);
            return [x + net.x, y + net.y];
          }).concat(['.gr', '.pl'].flatMap(column => {
            const box = document.querySelector(`${column} .w.on`).getBoundingClientRect();
            return [(box.left + box.right) / 2, box.bottom];
          }));
        }""")

    def assert_joined():
        found = ends()
        assert all(abs(a - b) < 1 for a, b in zip(found[:4], found[4:], strict=True)), found
        return found

    before = assert_joined()
    long = "długi wiersz " * 60
    if how == "typed":
        r.field(1).fill(long)
    else:
        r.tab().open("#6").field(1).fill(long)
        expect(r.field(1)).to_have_value(long)
    r.frames()
    # The verse has moved, and the thread with it.
    assert assert_joined()[1] > before[1] + 100


def test_a_long_text_is_shown_whole_after_a_change_of_chapter(reader):
    r = reader().open("#7")
    r.field(1).fill("długi wiersz " * 60)
    height = r.box(r.field(1))["height"]
    assert height > r.box(r.field(2))["height"]
    for chapter in (6, 7):
        r.go(f"#{chapter}")
        r.expect_chapter(chapter)
    r.frames()
    assert abs(r.box(r.field(1))["height"] - height) < 1


def test_the_thread_joins_the_last_greek_word_and_the_first_of_the_translation(reader):
    r = reader().open("#6")
    r.button("Show verse 12").click()
    r.cell("pl", 12).get_by_text("nic", exact=True).click()
    r.rest()
    start, end = r.page.evaluate("""() => {
      const thread = document.querySelector('#net path');
      const net = thread.ownerSVGElement.getBoundingClientRect();
      return [0, thread.getTotalLength()].map(at => thread.getPointAtLength(at).x + net.x);
    }""")
    for column, words, place, x in (("gr", ["μή", "τι"], -1, start), ("pl", ["nic", "nie"], 0, end)):
        lit = r.cell(column, 12).locator(".w.on")
        assert lit.all_text_contents() == words
        box = r.box(lit.all()[place])
        assert abs(box["x"] + box["width"] / 2 - x) < 1, column
