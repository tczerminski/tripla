"""The bar at the bottom: the words it describes stand in columns, and nothing in it collides."""

import pytest
from playwright.sync_api import expect

from reader import OUTSIDE, plain
from test_saved import expect_notice, faulty, set_fault

# Every text in the bar in the order of the document, as [text, its lines], and every button as
# [name, its box], a line or a box being [left, top, right, bottom].
PIECES = """bar => {
  const lines = rects => [...rects].map(r => [r.left, r.top, r.right, r.bottom]);
  const texts = [], walk = document.createTreeWalker(bar, NodeFilter.SHOW_TEXT);
  for (let node; node = walk.nextNode();) {
    if (!node.data.trim() || node.parentElement.closest('button')) continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    const shown = lines(range.getClientRects());
    if (shown.length) texts.push([node.data.trim(), shown]);
  }
  const buttons = [...bar.querySelectorAll('button')].map(b => [b.textContent, b]);
  return {
    texts,
    buttons: buttons.map(([name, b]) => [name, lines(b.getClientRects())]).filter(b => b[1].length),
  };
}"""


def around(lines):
    """The box around the lines of a text."""
    left, top, right, bottom = zip(*lines, strict=True)
    return min(left), min(top), max(right), max(bottom)


def parts(john, chapter, verse, key, text):
    """The Greek words behind a word of a translation that has several, and where it is among
    those with any."""
    data = john[chapter][verse - 1]
    linked = [s for s in data[key]["words"] if s["greek"]]
    [n] = [i for i, s in enumerate(linked) if s["text"] == text and len(s["greek"]) > 1]
    return [data["greek"][i - 1] for i in linked[n]["greek"]], n


def show_meanings(r, on):
    if r.button("Show meaning").count() == on:
        r.button("Show meaning" if on else "Hide meaning").click()


def word_of(r, john, chapter, verse, key, text):
    """Opens the verse in this translation; returns the word there and its Greek words."""
    r.go(f"#{chapter}")
    r.expect_chapter(chapter)
    r.button({"pl": "Polish", "en": "English"}[key]).click()
    if verse not in r.shown_verses():
        r.button(f"Show verse {verse}").click()
    greek, n = parts(john, chapter, verse, key, text)
    return r.cell(key, verse).locator(".w").nth(n), greek


def described(r, greek, meanings):
    """For each Greek word in the bar: the box of the word, and the boxes of its dictionary form,
    its parsing and, when it is on, its meaning."""
    kinds = ["lemma", "form"] + ["meaning"] * meanings
    expected = [text for w in greek for text in (plain(w["text"]), *(w[kind] for kind in kinds))]
    texts = r.bar.evaluate(PIECES)["texts"]
    assert [text for text, _ in texts] == expected
    boxes = [around(lines) for _, lines in texts]
    size = 1 + len(kinds)
    return [(boxes[i], boxes[i + 1 : i + size]) for i in range(0, len(boxes), size)]


# Two, three, four and six Greek words; two with a short word above a long one.
SEVERAL = [
    (1, 1, "pl", "Słowo"),
    (6, 26, "pl", "chleb"),
    (6, 66, "pl", "zawróciło"),
    (4, 14, "en", "will never thirst."),
]


def assert_in_columns(entries, across):
    rows = [entries[i : i + across] for i in range(0, len(entries), across)]
    for column in range(across):
        inside = [row[column] for row in rows if column < len(row)]
        words = [word[0] for word, _ in inside]
        descriptions = [box[0] for _, boxes in inside for box in boxes]
        for starts in filter(None, (words, descriptions)):
            assert max(starts) - min(starts) < 1
    for row in rows:
        for word, boxes in row:
            assert word[0] < boxes[0][0]
            # One under the other: dictionary form, parsing, meaning.
            assert all(a[3] <= b[1] + 2 for a, b in zip(boxes, boxes[1:], strict=False))
        for (_, left), (word, _) in zip(row, row[1:], strict=False):
            assert max(box[0] for box in left) < word[0]
        # Side by side, so one begins before the other ends.
        assert max(boxes[0][1] for _, boxes in row) < min(boxes[-1][3] for _, boxes in row)
    for above, below in zip(rows, rows[1:], strict=False):
        end = max(box[3] for word, boxes in above for box in (word, *boxes))
        assert end <= min(box[1] for word, boxes in below for box in (word, *boxes)) + 2


@pytest.mark.parametrize(
    ("width", "across"),
    [(375, 1), (680, 1), (681, 2), (800, 2), (1120, 2), (1121, 3), (1440, 3), (1920, 3)],
)
def test_several_words_stand_in_columns_with_their_descriptions(reader, john, width, across):
    r = reader(width=width, height=900).open()
    for place in SEVERAL:
        word, greek = word_of(r, john, *place)
        for meanings in (False, True):
            show_meanings(r, meanings)
            word.hover()
            assert_in_columns(described(r, greek, meanings), across)
            # The same when the word is chosen and the mouse has gone.
            word.click()
            r.rest()
            assert_in_columns(described(r, greek, meanings), across)
            word.click()


@pytest.mark.parametrize("width", [375, 1440, 1920, 2560])
def test_a_word_and_its_description_stay_close(reader, john, width):
    r = reader(width=width, height=900).open()
    for place in SEVERAL[:2]:
        word, greek = word_of(r, john, *place)
        for meanings in (False, True):
            show_meanings(r, meanings)
            word.hover()
            entries = described(r, greek, meanings)
            if width == 375:
                # One column, and its longest word sets the distance.
                gaps = [min(boxes[0][0] - word[2] for word, boxes in entries)]
            else:
                gaps = [boxes[0][0] - word[2] for word, boxes in entries]
                for (_, boxes), (after, _) in zip(entries, entries[1:], strict=False):
                    # The next word stands apart, but not at the far end of a wide screen.
                    assert 14 < after[0] - max(box[2] for box in boxes) <= 60
            assert all(abs(gap - 14) <= 1 for gap in gaps), gaps


@pytest.mark.parametrize("width", [375, 680])
def test_on_a_phone_the_buttons_stand_under_the_words(reader, john, width):
    r = reader(width=width, height=900).open("#6")
    r.field(26).fill("własny tekst")
    for place in [(6, 26, "pl", "chleb"), (6, 66, "pl", "zawróciło")]:
        word, _ = word_of(r, john, *place)
        for meanings in (False, True):
            show_meanings(r, meanings)
            word.click()
            r.rest()
            pieces = r.bar.evaluate(PIECES)
            names = [name for name, _ in pieces["buttons"]]
            # The same button for the verse with a text of one's own and for the one without.
            assert names == ["Hide meaning" if meanings else "Show meaning"]
            end = max(around(lines)[3] for _, lines in pieces["texts"])
            assert all(around(box)[1] >= end - 1 for _, box in pieces["buttons"])
            word.click()


def place_of_the_button(r, name="Show meaning"):
    """How far the middle of the button is from the middle of the page, how far its right edge is
    from the edge of the page, and the space above and below it in the bar."""
    r.frames()
    bar, button = r.box(r.bar), r.box(r.button(name))
    page = r.page.evaluate("document.documentElement.clientWidth")
    above = button["y"] - bar["y"]
    return (
        button["x"] + button["width"] / 2 - page / 2,
        page - button["x"] - button["width"],
        above,
        bar["height"] - above - button["height"],
    )


def assert_centred_under_the_words(r, name="Show meaning"):
    off, *_ = place_of_the_button(r, name)
    assert abs(off) <= 1
    texts = [around(lines) for _, lines in r.bar.evaluate(PIECES)["texts"]]
    assert r.box(r.button(name))["y"] >= max(box[3] for box in texts) - 1


def assert_beside_the_text(r, width):
    """At the right margin, which is that of the columns; on a phone at the bottom of the bar,
    and on a wider page in the middle of its height."""
    _, right, above, below = place_of_the_button(r)
    assert abs(right - min(max(16, width * 0.026), 40)) < 1
    assert abs(below - (10 if width <= 680 else above)) < 1


@pytest.mark.parametrize("width", [320, 375, 680, 800, 900])
def test_the_button_under_the_words_is_in_the_middle_of_the_page(reader, john, width):
    r = reader(width=width, height=900, script=faulty()).open("#6")
    r.choose(1, 1)
    assert len(r.bar_words()) == 1
    for name in ("Show meaning", "Hide meaning"):
        assert_centred_under_the_words(r, name)
        r.button(name).click()
    for place in SEVERAL[1:]:
        word, greek = word_of(r, john, *place)
        assert len(greek) > 1
        word.click()
        r.rest()
        for name in ("Show meaning", "Hide meaning"):
            assert_centred_under_the_words(r, name)
            r.button(name).click()
        word.click()
    # Also under the notice about unsaved work.
    r.greek(verse := SEVERAL[-1][1], 1).click()
    set_fault(r, "setItem")
    r.field(verse).fill("niezapisane")
    expect_notice(r, SEVERAL[-1][0])
    r.rest()
    assert_centred_under_the_words(r)


@pytest.mark.parametrize("width", [320, 375, 680, 800, 900, 901, 1440, 1920])
def test_the_button_beside_the_text_stays_at_the_right(reader, john, width):
    r = reader(width=width, height=900).open("#6")
    assert_beside_the_text(r, width)
    r.hints_button(1).click()
    r.hint(1).click()
    r.rest()
    if 680 < width <= 900:
        # Here the words of a hint take the whole width, and the button is under them.
        assert_centred_under_the_words(r)
    else:
        assert_beside_the_text(r, width)
    if width > 900:
        r.choose(1, 1)
        assert_beside_the_text(r, width)
        word, _ = word_of(r, john, *SEVERAL[1])
        word.click()
        r.rest()
        assert_beside_the_text(r, width)


# Long words beside long descriptions, a word with nothing to describe it in the translation, and
# the longest word that has a neighbour, μεθερμηνευόμενον.
CROWDED = [
    (1, 4, "pl", "ludzi."),
    (1, 38, "pl", "się tłumaczy:"),
    (4, 9, "pl", "Samarytankę,"),
    (4, 14, "en", "will never thirst."),
]


def assert_nothing_collides(r, place):
    pieces = r.bar.evaluate(PIECES)
    bar = r.box(r.bar)
    boxes = [(name, line) for name, lines in pieces["texts"] + pieces["buttons"] for line in lines]
    for i, (name, a) in enumerate(boxes):
        assert bar["x"] - 1 < a[0] and a[2] < bar["x"] + bar["width"] + 1, (place, name)
        for other, b in boxes[i + 1 :]:
            across, down = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
            # The lines of large letters are higher than the letters and may touch.
            assert across <= 1 or down <= 2, (place, name, other)
    assert r.bar.evaluate("bar => bar.scrollWidth <= bar.clientWidth"), place
    assert r.page.evaluate("document.documentElement.scrollWidth <= innerWidth"), place
    assert r.page.evaluate(OUTSIDE) == [], place


@pytest.mark.parametrize("width", [320, 375, 680, 681, 800, 1120, 1121, 1440, 1920, 2560])
def test_nothing_in_the_bar_overlaps_or_reaches_out_of_it(reader, john, width):
    r = reader(width=width, height=900).open()
    assert_nothing_collides(r, "the start")
    for place in CROWDED:
        word, _ = word_of(r, john, *place)
        for meanings in (False, True):
            show_meanings(r, meanings)
            word.click()
            r.rest()
            assert_nothing_collides(r, place)
            word.click()
    # A word without a counterpart, which the bar says in a line of its own.
    r.go("#6")
    r.expect_chapter(6)
    r.button("Polish").click()
    verse, n = next(
        (v["verse"], w["n"])
        for v in john[6]
        for w in v["greek"]
        if not any(w["n"] in s["greek"] for s in v["pl"]["words"])
    )
    r.button(f"Show verse {verse}").click()
    r.choose(verse, n)
    expect(r.bar).to_contain_text("No counterpart in UBG")
    assert_nothing_collides(r, (6, verse, n))


@pytest.mark.parametrize("width", [375, 680])
def test_on_a_phone_the_words_of_a_hint_still_follow_one_another(reader, john, width):
    # A hint can name many words. In columns they would fill half of the screen.
    # The three shortest, so that two of them fit on one line of a phone.
    chapter, verse, n, hint = min(
        (
            (c, v["verse"], n, h)
            for c, verses in john.items()
            for v in verses
            for n, h in enumerate(v["hints"], 1)
            if len(h["words"]) == 3
        ),
        key=lambda found: sum(
            len(john[found[0]][found[1] - 1]["greek"][i - 1]["lemma"]) for i in found[3]["words"]
        ),
    )
    greek = [john[chapter][verse - 1]["greek"][i - 1] for i in hint["words"]]
    r = reader(width=width, height=900).open(f"#{chapter}")
    r.hints_button(verse).click()
    r.hint(verse, n).click()
    r.rest()
    pieces = r.bar.evaluate(PIECES)
    # Without the parsing.
    assert [t for t, _ in pieces["texts"]] == [
        text for w in greek for text in (plain(w["text"]), w["lemma"])
    ]
    boxes = [around(lines) for _, lines in pieces["texts"]]
    words, lemmas = boxes[::2], boxes[1::2]
    for word, lemma in zip(words, lemmas, strict=True):
        assert abs(lemma[0] - word[2] - 6) <= 1
        assert min(word[3], lemma[3]) > max(word[1], lemma[1])
    # The second word is on the line of the first.
    assert abs(words[1][0] - lemmas[0][2] - 18) <= 1
    assert abs(words[1][1] - words[0][1]) < 1
    # And the button beside them.
    [(_, [button])] = pieces["buttons"]
    assert button[0] > max(box[2] for box in boxes)
    assert button[1] < boxes[-1][3]
