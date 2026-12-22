"""The whole Gospel in one page: what each chapter shows, and how to get to it."""

import re

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st
from playwright.sync_api import expect

from pages import PAGE
from reader import Reader, plain

WIDTHS = [375, 1440, 1920]
CHAPTERS = range(1, 22)


def text(translation):
    return " ".join(s["text"] for s in translation["words"])


# What a chapter shows


@pytest.mark.parametrize("number", CHAPTERS)
def test_a_chapter_shows_its_verses_translations_and_hints(reader, john, number):
    verses = john[number]
    r = reader().open(f"#{number}")
    r.expect_chapter(number, len(verses))
    greek = [f"{v['verse']}{' '.join(w['text'] for w in v['greek'])}" for v in verses]
    assert r.texts("gr") == greek
    # Nothing helps before the reader's own attempt, and nobody else's attempt is shown.
    assert r.shown_verses() == []
    assert r.texts("pl") == []
    assert r.fields() == [""] * len(verses)
    expect(r.page.locator(".hint")).to_have_count(0)

    r.button("Show translation").click()
    assert r.texts("pl") == [f"{v['verse']}{text(v['pl'])}" for v in verses]
    r.button("English").click()
    assert r.texts("en") == [
        f"{v['verse']}{text(v['en'])}" if v["en"] else f"{v['verse']}BSB has no verse {v['verse']}."
        for v in verses
    ]
    names = [
        {0: None, 1: "Show hint"}.get(n, f"Show {n} hints")
        for n in (len(v["hints"]) for v in verses)
    ]
    for verse, name in enumerate(names, 1):
        expect(r.hints_button(verse)).to_have_count(1 if name else 0)
    assert r.page.get_by_role("button", name=re.compile(r"^Show (hint|\d+ hints)$")).evaluate_all(
        "all => all.map(button => { const name = button.textContent; button.click(); return name })"
    ) == [name for name in names if name]
    kinds = {"notice": "Notice", "watch-out": "Watch out"}
    for v in verses:
        shown = r.cell("my", v["verse"]).locator(".hint").all_text_contents()
        assert shown == [kinds[h["kind"]] + h["text"] for h in v["hints"]], v["verse"]


@pytest.mark.parametrize("key", ["pl", "en"])
@pytest.mark.parametrize(("chapter", "verse"), [(1, 1), (6, 44), (11, 35), (21, 25)])
def test_pointing_at_a_word_lights_its_counterparts_and_describes_it(
    reader, john, chapter, verse, key
):
    data = john[chapter][verse - 1]
    r = reader().open(f"#{chapter}")
    r.button({"pl": "Polish", "en": "English"}[key]).click()
    r.button("Show translation").click()
    r.button("Show meaning").click()
    for word in data["greek"]:
        r.greek(verse, word["n"]).hover()
        assert ("gr", verse, plain(word["text"])) in r.lit()
        parts = [s["text"] for s in data[key]["words"] if word["n"] in s["greek"]]
        assert r.lit(key) == [(verse, plain(part)) for part in parts]
        assert r.bar_words() == [plain(word["text"])]
        for shown in (word["lemma"], word["form"], word["meaning"]):
            expect(r.bar.get_by_text(shown, exact=True).first).to_be_visible()


def test_the_verse_missing_from_the_bsb_is_said_to_be_missing(reader):
    r = reader().open("#5")
    expect(r.cell("pl", 4).get_by_role("button", name="Show verse 4")).to_be_visible()
    r.button("English").click()
    expect(r.cell("en", 4)).to_have_text("4BSB has no verse 4.")
    expect(r.cell("en", 4).get_by_role("button")).to_have_count(0)
    expect(r.cell("en", 3).get_by_role("button", name="Show verse 3")).to_be_visible()
    r.choose(4, 1)
    expect(r.bar.locator("strong")).to_have_count(1)


def test_the_word_lit_at_the_start_is_only_in_chapter_1(reader):
    r = reader().open()
    logos = [("gr", 1, "ὁ"), ("gr", 1, "Λόγος")]
    assert r.lit() == logos
    assert r.bar_words() == ["ὁ", "Λόγος"]
    for number in (2, 6, 21):
        r.go(f"#{number}")
        r.expect_chapter(number)
        assert r.lit() == []
        expect(r.bar).to_contain_text("Choose a word")
    r.go("#1")
    r.expect_chapter(1)
    assert r.lit() == logos


def test_meanings_are_hidden_on_every_load_and_stay_as_set_between_chapters(reader):
    r = reader().open("#6")
    r.choose(35, 1)
    meaning = r.bar.locator("b")
    expect(meaning).to_have_count(0)
    r.button("Show meaning").click()
    expect(meaning).to_have_count(1)
    r.button("Next chapter").click()
    r.expect_chapter(7)
    r.choose(1, 1)
    expect(meaning).to_have_count(1)
    r.page.reload()
    r.choose(1, 1)
    expect(meaning).to_have_count(0)
    expect(r.button("Show meaning")).to_be_visible()


def test_the_bar_shows_a_word_without_its_punctuation(reader, john):
    r = reader().open()
    # For each mark the first word of the Gospel that has it. An apostrophe belongs to its word.
    for mark in ",.·;()—’":
        chapter, verse, word = next(
            (n, v["verse"], w)
            for n, verses in john.items()
            for v in verses
            for w in v["greek"]
            if mark in w["text"]
        )
        r.go(f"#{chapter}")
        r.expect_chapter(chapter)
        r.greek(verse, word["n"]).hover()
        [shown] = r.bar.locator("strong").all_text_contents()
        letters = "".join(c for c in word["text"] if c.isalpha() or c == "’")
        assert shown == letters, (chapter, verse, word["text"])


def test_a_word_without_a_counterpart_is_said_to_have_none(reader, john):
    verse, word = next(
        (v["verse"], w["n"])
        for v in john[6]
        for w in v["greek"]
        if not any(w["n"] in s["greek"] for s in v["pl"]["words"])
    )
    r = reader().open("#6")
    r.choose(verse, word)
    # Said only of a translation the reader can see.
    expect(r.bar).not_to_contain_text("No counterpart")
    r.button(f"Show verse {verse}").click()
    expect(r.bar).to_contain_text("No counterpart in UBG")


def test_a_verse_missing_from_the_bsb_is_not_said_to_lack_a_word(reader):
    r = reader().open("#5")
    # Opened in Polish, where the verse exists, and still open in English.
    r.button("Show translation").click()
    r.button("English").click()
    r.choose(4, 1)
    expect(r.bar.locator("strong")).to_have_count(1)
    expect(r.bar).not_to_contain_text("No counterpart")


def test_the_translation_is_open_when_every_verse_that_exists_is(reader):
    # One by one, by the eyes. BSB has no 5:4, so there is no eye to open it with.
    # A click draws the eyes anew, so each is looked up on its own. Never more clicks than
    # verses: on a page whose eyes do not open, the test has to fail and not to hang.
    open_all = """() => {
      for (let i = 0; i < 47; i++) document.querySelector('.eye[aria-label^=Show]')?.click();
    }"""
    r = reader().open("#5")
    r.button("English").click()
    r.page.evaluate(open_all)
    assert len(r.shown_verses()) == 46
    r.button("Hide translation").click()
    assert r.shown_verses() == []
    expect(r.button("Show translation")).to_be_visible()
    # UBG has the verse, so there it counts.
    r.button("Polish").click()
    r.page.evaluate(open_all)
    r.button("Hide verse 4").click()
    expect(r.button("Show translation")).to_be_visible()


def test_the_first_click_on_the_word_lit_at_the_start_chooses_it(reader):
    r = reader().open()
    r.button("Show verse 1").click()
    word = r.cell("pl", 1).locator(".w", has_text="Słowo").first
    word.click()
    r.rest()
    assert r.lit("pl") == [(1, "Słowo")]
    word.click()
    r.rest()
    assert r.lit() == []


def test_a_word_pointed_at_in_one_chapter_is_not_lit_in_another(reader):
    r = reader()
    # Chapter 2 has no verse 70; chapter 7 has a verse 1.
    for verse, chapter in [(70, 2), (1, 7)]:
        r.open("#6")
        r.greek(verse, 1).hover()
        r.go(f"#{chapter}")
        r.expect_chapter(chapter)
        r.rest()
        r.button("English").click()
        r.rest()
        assert r.lit() == []


def test_linking_ends_with_the_chapter(reader):
    record = {"open": [], "mine": ["jedno słowo"], "links": []}
    r = reader().seed({f"tripla-john-{n}": record for n in (6, 7)}).open("#6")
    r.choose(1, 1)
    r.button("Link").click()
    expect(r.button("Done")).to_be_visible()
    r.go("#7")
    r.expect_chapter(7)
    expect(r.button("Done")).not_to_be_visible()
    r.choose(1, 1)
    expect(r.button("Link")).to_be_visible()
    # And the field can be typed in again.
    r.field(1).fill("dwa słowa")
    assert r.record(7)["links"][0] == ["", ""]


def test_an_eye_keeps_the_focus_and_its_blurred_verse_is_no_second_stop(reader):
    r = reader().open("#6")
    r.field(1).focus()
    r.page.keyboard.press("Shift+Tab")
    assert r.in_focus() == "Show verse 1"
    r.page.keyboard.press("Enter")
    assert r.in_focus() == "Hide verse 1"
    r.page.keyboard.press("Enter")
    assert r.in_focus() == "Show verse 1"
    r.page.keyboard.press("Shift+Tab")
    expect(r.cell("gr", 1).locator(".w").last).to_be_focused()


COPIED = """window.copied = [];
Object.defineProperty(navigator, 'clipboard', {
  value: {writeText: async text => { window.copied.push(text) }},
});"""


def test_the_copy_holds_the_current_chapter_with_full_verse_numbers(reader):
    r = reader(script=COPIED)
    r.seed({"tripla-john-1": {"open": [], "mine": ["Na początku"], "links": []}}).open("#6")
    r.field(1).fill("Potem")
    r.field(44).fill("Nikt nie może przyjść")
    r.button("Copy my translation").click()
    expect(r.button("Copied")).to_be_visible()
    [copied] = r.page.evaluate("copied")
    lines = copied.split("\n")
    assert [line for line in lines if not re.fullmatch(r"6:\d+ ?", line)] == [
        "6:1 Potem",
        "6:44 Nikt nie może przyjść",
    ]


def test_a_copy_that_fails_is_said_to_have_failed(reader):
    r = reader(script=COPIED.replace("window.copied.push(text)", "throw new Error('denied')"))
    r.open("#6")
    r.button("Copy my translation").click()
    expect(r.button("Could not copy")).to_be_visible()


# Getting to a chapter


def test_the_first_and_the_last_chapter_have_one_arrow(reader):
    r = reader().open()
    expect(r.page.get_by_role("heading", level=1)).to_contain_text("John")
    r.expect_chapter(1, 51)
    before, after = r.button("Previous chapter"), r.button("Next chapter")
    expect(before).not_to_be_visible()
    expect(after).to_be_visible()
    r.go("#2")
    expect(before).to_be_visible()
    expect(after).to_be_visible()
    r.go("#21")
    expect(before).to_be_visible()
    expect(after).not_to_be_visible()
    expect(r.page.get_by_role("button", name=re.compile(r"^John \d+ ›$"))).to_have_count(0)


def test_every_way_to_a_chapter_is_kept_by_back_and_forward(reader, john):
    r = reader().open()
    options = r.chapter_select.locator("option")
    assert options.all_text_contents() == [str(n) for n in CHAPTERS]
    r.chapter_select.select_option(label="6")
    r.expect_chapter(6, len(john[6]))
    assert r.page.url == PAGE.as_uri() + "#6"
    r.button("John 7 ›").click()
    r.expect_chapter(7, len(john[7]))
    # The button is at the end of a chapter, and the next one is read from its beginning.
    assert r.scrolled() == 0
    r.button("Previous chapter").click()
    r.expect_chapter(6)
    r.button("Next chapter").click()
    r.expect_chapter(7)
    for number in (6, 7, 6, 1):
        r.page.go_back()
        r.expect_chapter(number)
    for number in (6, 7, 6, 7):
        r.page.go_forward()
        r.expect_chapter(number, len(john[number]))


@pytest.mark.parametrize(
    ("start", "way", "end"),
    [
        (6, "Next chapter", 7),
        (6, "Previous chapter", 5),
        # These two arrows are gone in the chapter they lead to.
        (20, "Next chapter", 21),
        (2, "Previous chapter", 1),
        (6, "John 7 ›", 7),
        (20, "John 21 ›", 21),
        (6, "select", 7),
    ],
)
def test_the_focus_is_not_lost_with_the_chapter(reader, start, way, end):
    # On nothing, the keyboard would start again from the top, and a screen reader fall silent.
    r = reader().open(f"#{start}")
    if way == "select":
        r.chapter_select.focus()
        r.chapter_select.select_option(label=str(end))
    else:
        r.button(way).press("Enter")
    r.expect_chapter(end)
    r.frames()
    assert r.in_focus() is not None
    expect(r.page.locator(":focus")).to_be_visible()
    assert r.scrolled() == 0


def test_a_chapter_opens_at_its_beginning(reader):
    r = reader().open("#6")
    r.page.mouse.wheel(0, 3000)
    r.page.wait_for_function("scrollY > 1000")
    r.go("#7")
    r.expect_chapter(7)
    assert r.scrolled() == 0


def assert_in_sight(r, verse):
    """The beginning of the verse is on the screen and nothing lies over it."""
    number = r.cell("gr", verse).locator(".no")
    assert number.evaluate("""number => {
      const {left, right, top, bottom} = number.getBoundingClientRect();
      const cell = number.closest('.k');
      const at = (x, y) => cell.contains(document.elementFromPoint(x, y));
      return at((left + right) / 2, top + 1) && at((left + right) / 2, bottom - 1)
        && top < innerHeight / 2;
    }"""), f"verse {verse} is not at the top of the screen"


@pytest.mark.parametrize("width", WIDTHS)
def test_the_address_of_a_verse_scrolls_to_it(reader, width):
    r = reader(width=width).open("#6:44")
    r.expect_chapter(6)
    assert_in_sight(r, 44)
    r.go("#3:16")
    r.expect_chapter(3)
    assert_in_sight(r, 16)
    # Also within the chapter that is open.
    r.go("#3:30")
    r.expect_chapter(3)
    assert_in_sight(r, 30)


@pytest.mark.parametrize(
    "address",
    ["#", "#abc", "#0", "#22", "#-3", "#6.5", "#1e9", "#NaN", "#6abc", "#6/44", "#:5", "#%"]
    + ["#0:1", "#22:1", "#__proto__", "#constructor", "#<b>6</b>"],
)
def test_an_address_of_no_chapter_opens_the_first(reader, address):
    r = reader().open(address)
    r.expect_chapter(1, 51)
    r.go("#6")
    r.expect_chapter(6, 71)
    r.go(address)
    r.expect_chapter(1, 51)


@pytest.mark.parametrize("verse", ["0", "72", "99", "2.5", "-1", "9" * 400])
def test_an_unknown_verse_opens_the_top_of_its_chapter(reader, verse):
    r = reader().open(f"#6:{verse}")
    r.expect_chapter(6, 71)
    assert r.scrolled() == 0


HOSTILE = ["6", "21", "22", "0", "44", ":", "-", ".", "e", "0x", " ", "%", "%zz", "%3A", "#", "/"]
HOSTILE += ["NaN", "Infinity", "null", "__proto__", "٦", "６", "\\", '"]', "'", "<img src=x>", "\0"]


@pytest.mark.fuzz
def test_any_address_opens_a_whole_chapter(browser, john):
    r = Reader(browser).open()

    @settings(max_examples=150, deadline=None)
    @given(st.lists(st.sampled_from(HOSTILE) | st.text(max_size=3), max_size=5).map("".join))
    @example("6:44")
    @example("6:0")
    @example("6.5")
    @example('6:"]')
    def check(address):
        r.errors.clear()
        r.go("#2")
        r.go("#" + address)
        known = re.fullmatch(r"([1-9][0-9]?)(:[0-9]+)?", address)
        if known and int(known[1]) <= 21:
            expected = int(known[1])
        elif not re.search("[0-9]", address):
            expected = 1
        else:
            # How far a crooked number such as "06" is understood is left open.
            expected = int(r.chapter_select.locator("option:checked").text_content())
        r.expect_chapter(expected, len(john[expected]))
        assert r.errors == []

    try:
        check()
    finally:
        r.context.close()


# The file itself


def test_the_page_asks_for_nothing_but_itself_and_the_fonts(reader):
    r = reader().open()
    for number in (2, 21, 5):
        r.go(f"#{number}")
        r.expect_chapter(number)
    asked = {url.split("#")[0] for url in r.requests if not url.startswith("about:")}
    assert PAGE.as_uri() in asked
    rest = asked - {PAGE.as_uri()}
    assert [url for url in rest if not url.startswith("https://fonts.googleapis.com/")] == []


def test_the_page_describes_the_whole_gospel_and_keeps_its_licence_notices(reader):
    r = reader().open()
    descriptions = r.page.locator("meta[content]").evaluate_all("all => all.map(m => m.content)")
    assert [text for text in descriptions if "1:1-18" in text] == []
    footer = r.page.get_by_role("contentinfo")
    for notice in [
        "Nestle 1904",
        "© 2018 Fundacja Wrota Nadziei",
        "CC BY-ND 4.0",
        "text unchanged",
        "Berean Standard Bible",
        "Biblica/Clear Bible",
        "CC BY 4.0",
        # CC BY asks to state what was changed.
        "adjacent words merged, links corrected",
        "Credit: MACULA Greek Linguistic Datasets, available at",
        "Check with a teacher",
        "The Polish word links, corrections to the English ones, meanings and hints were "
        "prepared by Claude, an AI model.",
    ]:
        expect(footer).to_contain_text(notice)
    links = footer.get_by_role("link").evaluate_all("all => all.map(link => link.href)")
    assert {
        "https://wrotanadziei.org/",
        "https://creativecommons.org/licenses/by-nd/4.0/deed.en",
        "https://github.com/Clear-Bible/Alignments",
        "https://creativecommons.org/licenses/by/4.0/deed.en",
        "https://github.com/Clear-Bible/macula-greek/",
    } <= set(links)
