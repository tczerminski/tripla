"""Hints: closed until asked for, and they light Greek words only."""

import re

import pytest
from playwright.sync_api import expect

from reader import plain

RECORD = "tripla-john-6"


def hint_words(verse, n):
    """The Greek words a hint names, as they are lit."""
    return [plain(verse["greek"][i - 1]["text"]) for i in verse["hints"][n - 1]["words"]]


@pytest.fixture
def verse(john):
    """John 6:44, with hints and with every word translated."""
    verse = john[6][43]
    assert len(verse["hints"]) >= 1
    return verse


@pytest.fixture
def linked(reader, verse):
    """Opens John 6 with 6:44 open and with an own word linked to every Greek word of it, so
    that a hint has translations to light by mistake."""

    def new(**options):
        words = [f"słowo{w['n']}" for w in verse["greek"]]
        links = [str(w["n"]) for w in verse["greek"]]
        record = {
            "open": [43],
            "mine": [""] * 43 + [" ".join(words)] + [""] * 27,
            "links": [[] for _ in range(43)] + [links] + [[] for _ in range(27)],
        }
        r = reader(**options).seed({RECORD: record}).open("#6:44")
        r.hints_button(44).click()
        return r

    return new


def assert_only_its_greek(r, verse, n=1):
    assert r.lit() == [("gr", verse["verse"], word) for word in hint_words(verse, n)]


def test_a_greek_word_lights_both_translations_unlike_a_hint(linked, verse):
    # Without this the tests below could pass on a page with nothing to light.
    r = linked()
    number = verse["hints"][0]["words"][0]
    r.greek(44, number).hover()
    assert r.lit("my") == [(44, f"słowo{number}")]
    assert r.lit("pl") != []


def test_hints_open_verse_by_verse(reader, john):
    r = reader().open("#6")
    counts = {v["verse"]: len(v["hints"]) for v in john[6]}
    one = next(verse for verse, n in counts.items() if n == 1)
    two = next(verse for verse, n in counts.items() if n == 2)
    none = next(verse for verse, n in counts.items() if n == 0)
    expect(r.hints_button(none)).to_have_count(0)
    hints = r.page.locator(".hint")
    for verse, count, name in [(one, 1, "hint"), (two, 2, "2 hints")]:
        button = r.hints_button(verse)
        expect(button).to_have_text(f"Show {name}")
        expect(button).to_have_attribute("aria-expanded", "false")
        button.click()
        expect(button).to_have_text(f"Hide {name}")
        expect(button).to_have_attribute("aria-expanded", "true")
        expect(r.cell("my", verse).locator(".hint")).to_have_count(count)
        expect(hints).to_have_count(count)
        button.click()
        expect(button).to_have_text(f"Show {name}")
        expect(hints).to_have_count(0)


@pytest.mark.parametrize("leave", ["chapter", "reload"])
def test_open_hints_are_closed_when_the_page_comes_back(reader, leave):
    r = reader().open("#6")
    r.hints_button(1).click()
    expect(r.hint(1)).to_be_visible()
    if leave == "reload":
        r.page.reload()
    else:
        r.go("#7")
        r.expect_chapter(7)
        expect(r.page.locator(".hint")).to_have_count(0)
        r.go("#6")
    r.expect_chapter(6)
    expect(r.page.locator(".hint")).to_have_count(0)


def test_pointing_at_a_hint_lights_its_greek_words_only(linked, verse):
    r = linked()
    for n in range(1, len(verse["hints"]) + 1):
        r.hint(44, n).hover()
        assert_only_its_greek(r, verse, n)
        assert r.bar_words() == hint_words(verse, n)
    r.rest()
    assert r.lit() == []


def test_a_chosen_hint_stays_lit_until_it_is_chosen_again(linked, verse):
    r = linked()
    r.hint(44).click()
    r.rest()
    assert_only_its_greek(r, verse)
    r.hint(44).click()
    r.rest()
    assert r.lit() == []


@pytest.mark.parametrize("key", ["Enter", "Space"])
def test_a_hint_works_from_the_keyboard(linked, verse, key):
    r = linked()
    button = r.hints_button(44)
    button.press("Enter")
    expect(r.hint(44)).to_have_count(0)
    button.press(key)
    expect(button).to_be_focused()
    r.rest()
    r.page.keyboard.press("Tab")
    expect(r.hint(44)).to_be_focused()
    assert_only_its_greek(r, verse)
    before = r.scrolled()
    r.page.keyboard.press(key)
    # A space scrolls a page that does not use it.
    r.frames()
    assert r.scrolled() == before
    r.field(1).focus()
    assert_only_its_greek(r, verse)
    r.hint(44).press(key)
    r.field(1).focus()
    assert r.lit() == []


def test_a_hint_works_by_touch(linked, verse):
    r = linked(width=375, height=720, touch=True)
    r.hint(44).tap()
    assert_only_its_greek(r, verse)
    r.hint(44).tap()
    assert r.lit() == []


def test_closing_the_hints_puts_out_the_chosen_one(linked):
    r = linked()
    r.hint(44).click()
    r.hints_button(44).click()
    r.rest()
    assert r.lit() == []
    expect(r.bar).to_contain_text("Choose a word")


def test_link_is_not_offered_while_a_hint_is_chosen(linked):
    r = linked()
    link = r.button("Link")
    r.choose(44, 1)
    expect(link).to_be_visible()
    r.hint(44).click()
    r.rest()
    expect(link).not_to_be_visible()
    r.choose(44, 1)
    # Choosing a hint also ends linking, or the next click on an own word would link it.
    link.click()
    r.hint(44).click()
    r.rest()
    expect(link).not_to_be_visible()
    expect(r.button("Done")).not_to_be_visible()
    before = r.storage()
    r.own_word(44, 1).click(force=True)
    assert r.storage() == before


@pytest.mark.parametrize(("width", "form_shown"), [(375, False), (1440, True), (1920, True)])
def test_the_bar_is_brief_for_a_hint_on_a_phone(linked, verse, width, form_shown):
    r = linked(width=width, height=800)
    word = verse["greek"][verse["hints"][0]["words"][0] - 1]
    r.hint(44).click()
    r.rest()
    assert r.bar_words() == hint_words(verse, 1)
    expect(r.bar.get_by_text(word["lemma"], exact=True).first).to_be_visible()
    form = r.bar.get_by_text(word["form"], exact=True).first
    expect(form).to_be_visible(visible=form_shown)
    # A single Greek word is described in full at every width.
    r.choose(44, word["n"])
    expect(form).to_be_visible()


def test_the_bar_shows_the_meanings_of_a_hint_on_a_phone_when_they_are_on(linked, verse):
    r = linked(width=375, height=800)
    words = [verse["greek"][n - 1] for n in verse["hints"][0]["words"]]
    r.hint(44).click()
    r.rest()
    meanings = r.bar.locator("b")
    expect(meanings).to_have_count(0)
    r.button("Show meaning").click()
    assert meanings.all_text_contents() == [word["meaning"] for word in words]
    for n, word in enumerate(words):
        expect(meanings.nth(n)).to_be_visible()
        # The form stays out, as it does without the meanings.
        expect(r.bar.get_by_text(word["form"], exact=True).first).not_to_be_visible()
    r.button("Hide meaning").click()
    expect(meanings).to_have_count(0)


# The bar at the bottom grows with the number of words it lists. Below are the verses whose
# hints name the most, each with the hint that does.


def longest(john, chapter, verse):
    hints = john[chapter][verse - 1]["hints"]
    return max(range(1, len(hints) + 1), key=lambda n: len(hints[n - 1]["words"]))


MANY_WORDS = [(2, 15), (12, 27), (15, 20)]


@pytest.mark.parametrize(("chapter", "verse"), MANY_WORDS)
def test_the_bar_does_not_cover_a_hint_chosen_on_a_phone(reader, john, chapter, verse):
    n = longest(john, chapter, verse)
    r = reader(width=375, height=720, touch=True).open(f"#{chapter}:{verse}")
    r.hints_button(verse).tap()
    hint = r.hint(verse, n)
    box = r.put_just_above_the_bar(hint)
    r.page.touchscreen.tap(box["x"] + box["width"] / 2, box["y"] + box["height"] - 12)
    r.frames()
    words = hint_words(john[chapter][verse - 1], n)
    assert r.lit("gr") == [(verse, word) for word in words]
    assert r.bar_words() == words
    hidden = hint.evaluate("""hint => {
      const {left, top, bottom} = hint.getBoundingClientRect();
      return [['top', top + 3], ['bottom', bottom - 3]]
        .filter(([, y]) => !hint.contains(document.elementFromPoint(left + 20, y)))
        .map(([end]) => end);
    }""")
    assert hidden == []


@pytest.mark.parametrize("width", [700, 1440])
@pytest.mark.parametrize(("chapter", "verse"), MANY_WORDS)
def test_a_hint_stays_lit_under_a_still_mouse(reader, john, width, chapter, verse):
    n = longest(john, chapter, verse)
    r = reader(width=width, height=800).open(f"#{chapter}:{verse}")
    r.hints_button(verse).click()
    r.rest()
    box = r.put_just_above_the_bar(r.hint(verse, n))
    x, y = box["x"] + 30, box["y"] + box["height"] - 6
    words = [(verse, word) for word in hint_words(john[chapter][verse - 1], n)]
    seen = []
    # A browser reports a mouse that has not moved again whenever the page under it changes.
    # A highlight put out by that report comes back with the next one, so every frame counts.
    for _ in range(3):
        r.page.mouse.move(x, y)
        seen += r.lit_by_frame("gr")
    assert [i for i, lit in enumerate(seen) if lit != words] == []
    # The hint is lit because it is pointed at, not for good.
    r.rest()
    assert r.lit() == []


@pytest.mark.parametrize("width", [700, 1440])
@pytest.mark.parametrize("target", ["word", "hint"])
def test_link_acts_on_the_word_the_bar_shows(reader, john, width, target):
    # A word is chosen, and on the way to the button the mouse meets another word or a hint.
    chapter, verse = 2, 15
    data = john[chapter][verse - 1]
    record = {"open": [], "mine": [""] * 14 + ["słowo"] + [""] * 10, "links": [[]] * 25}
    r = reader(width=width, height=800)
    r.seed({f"tripla-john-{chapter}": record}).open(f"#{chapter}:{verse}")
    r.hints_button(verse).click()
    r.choose(verse, 1)
    other = r.greek(verse, 9) if target == "word" else r.hint(verse, longest(john, chapter, verse))
    box = r.put_just_above_the_bar(other)
    for _ in range(3):
        r.page.mouse.move(box["x"] + 8, box["y"] + box["height"] - 6)
        r.frames()
    button = r.box(r.button("Link"))
    r.page.mouse.move(button["x"] + button["width"] / 2, button["y"] + button["height"] / 2)
    r.frames()
    # The bar may have changed its height under the mouse; the reader follows the button.
    r.button("Link").hover()
    shown = r.bar_words()
    r.button("Link").click()
    assert r.bar_words() == shown
    r.own_word(verse, 1).click()
    linked = r.record(chapter)["links"][verse - 1][0].split(",")
    assert [plain(data["greek"][int(n) - 1]["text"]) for n in linked] == shown


def test_the_name_of_a_hint_says_what_it_asks_for(reader, john):
    r = reader().open("#6")
    data = next(v for v in john[6] if {h["kind"] for h in v["hints"]} == {"notice", "watch-out"})
    r.hints_button(data["verse"]).click()
    for n, hint in enumerate(data["hints"], 1):
        name = {"notice": "Notice", "watch-out": "Watch out"}[hint["kind"]]
        button = r.cell("my", data["verse"]).get_by_role(
            "button", name=re.compile(rf"^{name}\s*{re.escape(hint['text'])}$")
        )
        expect(button).to_have_count(1)
        expect(r.hint(data["verse"], n)).to_contain_text(hint["text"])


def test_a_chosen_hint_is_pressed_for_a_screen_reader_and_the_others_are_not(reader, john):
    # Both hints of 1:25 name the same words, so the words do not tell which one is chosen.
    first, second = john[1][24]["hints"][:2]
    assert first["words"] == second["words"]
    r = reader().open("#1")
    r.hints_button(25).click()
    states = r.cell("my", 25).locator(".hint")

    def pressed():
        return states.evaluate_all("all => all.map(hint => hint.ariaPressed)")

    assert pressed() == ["false", "false"]
    # Pointing lights a hint, and does not choose it.
    r.hint(25, 1).hover()
    assert pressed() == ["false", "false"]
    r.hint(25, 2).click()
    r.rest()
    assert pressed() == ["false", "true"]
    r.hint(25, 1).hover()
    assert pressed() == ["false", "true"]
    r.hint(25, 1).click()
    r.rest()
    assert pressed() == ["true", "false"]
    r.hint(25, 1).click()
    r.rest()
    assert pressed() == ["false", "false"]


def test_closing_hints_leaves_a_hint_of_another_verse_chosen(linked, verse):
    r = linked()
    r.hints_button(43).click()
    r.hint(44).click()
    r.hints_button(43).click()
    r.rest()
    assert_only_its_greek(r, verse)


def test_a_verse_of_the_open_chapter_leaves_its_hints_open(linked):
    r = linked()
    r.go("#6:50")
    r.expect_chapter(6)
    expect(r.hint(44)).to_have_count(1)


def test_a_hint_that_was_only_pointed_at_is_not_chosen_by_the_language(linked):
    r = linked()
    r.hint(44).hover()
    r.button("English").click()
    r.rest()
    assert r.lit() == []
    expect(r.bar).to_contain_text("Choose a word")


def test_a_hint_says_nothing_of_counterparts(linked):
    # It never lights the translation, so "no counterpart" would be untrue.
    r = linked()
    r.hint(44).click()
    expect(r.bar).not_to_contain_text("No counterpart")


# The keyboard and the bar


def test_from_the_keyboard_link_acts_on_the_chosen_word(linked, verse):
    r = linked()
    chosen, passed = (plain(verse["greek"][n - 1]["text"]) for n in (1, 3))
    r.choose(44, 1)
    r.greek(44, 1).focus()
    r.page.keyboard.press("Tab")
    r.page.keyboard.press("Tab")
    assert r.bar_words() == [passed]
    r.button("Link").focus()
    assert r.bar_words() == [chosen]
    r.page.keyboard.press("Enter")
    assert r.bar_words() == [chosen]
    r.own_word(44, 2).press("Enter")
    assert r.record(6)["links"][43][1] == "1,2"


def test_from_the_keyboard_the_bar_shows_the_chosen_word_after_a_hint(linked, verse):
    r = linked()
    chosen = plain(verse["greek"][0]["text"])
    r.choose(44, 1)
    r.hints_button(44).focus()
    r.page.keyboard.press("Tab")
    assert r.bar_words() == hint_words(verse, 1)
    r.button("Show meaning").focus()
    assert r.bar_words() == [chosen]
    assert r.lit("gr") == [(44, chosen)]
    expect(r.button("Link")).to_be_visible()
    r.hint(44).click()
    r.rest()
    r.button("Show meaning").focus()
    assert r.bar_words() == hint_words(verse, 1)
    expect(r.button("Link")).not_to_be_visible()


# The mouse and the bar


@pytest.mark.parametrize("width", [700, 1440])
def test_the_bar_keeps_its_height_only_while_the_mouse_is_over_it(reader, john, width):
    r = reader(width=width, height=800).open("#2:15")
    r.hints_button(15).click()
    r.rest()
    empty = r.box(r.bar)["height"]
    hint = r.put_just_above_the_bar(r.hint(15, longest(john, 2, 15)))
    x, y = hint["x"] + 30, hint["y"] + hint["height"] - 6

    def into_the_bar():
        r.page.mouse.move(x, y)
        r.frames()
        full = r.box(r.bar)["height"]
        assert full > empty
        r.page.mouse.move(x, 780)
        r.frames()
        # If it shrank now, "Link" would move away from the mouse that is coming for it.
        assert abs(r.box(r.bar)["height"] - full) < 1
        assert r.lit() == []

    into_the_bar()
    r.rest()
    assert abs(r.box(r.bar)["height"] - empty) < 1
    into_the_bar()
    r.page.mouse.move(x, 900)
    r.frames()
    assert abs(r.box(r.bar)["height"] - empty) < 1


def test_a_mouse_that_leaves_the_window_points_at_nothing(linked):
    r = linked()
    r.hint(44).hover()
    r.page.mouse.move(-20, 300)
    r.frames()
    assert r.lit() == []


def test_a_word_scrolled_under_a_still_mouse_is_lit(reader, john):
    r = reader().open("#6")
    first, second = (r.box(r.greek(verse, 1)) for verse in (11, 13))
    r.page.evaluate("by => scrollBy(0, by)", first["y"] - 300)
    r.frames()
    r.page.mouse.move(first["x"] + 6, 300 + first["height"] / 2)
    word = plain(john[6][10]["greek"][0]["text"])
    assert r.lit("gr") == [(11, word)]
    # In steps, as a wheel or a finger on a touchpad scrolls.
    for _ in range(4):
        r.page.evaluate("by => scrollBy(0, by)", (second["y"] - first["y"]) / 4)
        r.frames()
    expected = plain(john[6][12]["greek"][0]["text"])
    r.page.wait_for_function(
        "word => document.querySelector('#info strong')?.textContent === word", arg=expected
    )
    assert r.lit("gr") == [(13, expected)]
