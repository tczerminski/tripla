"""The layout at the widths of a phone, a laptop and a wide screen."""

import json
import shutil

import pytest
from playwright.sync_api import expect

from pages import JOHN, PAGE, ROOT, build_page
from reader import OUTSIDE

WIDTHS = [375, 1440, 1920]


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("chapter", [1, 6, 19])
def test_nothing_reaches_past_the_edge_of_the_window(reader, john, width, chapter):
    r = reader(width=width, height=800).open(f"#{chapter}")
    assert r.page.evaluate(OUTSIDE) == []
    r.button("Show translation").click()
    r.button("Show meaning").click()
    r.field(1).fill("Konstantynopolitańczykowianeczka " * 4 + "x" * 200)
    # Every hint is opened, and the one with the most words is chosen for the bar.
    r.page.locator("[aria-expanded=false]").evaluate_all("all => all.forEach(b => b.click())")
    verse, n = max(
        ((v["verse"], n) for v in john[chapter] for n in range(1, len(v["hints"]) + 1)),
        key=lambda place: len(john[chapter][place[0] - 1]["hints"][place[1] - 1]["words"]),
    )
    r.hint(verse, n).click()
    assert r.page.evaluate(OUTSIDE) == []
    assert r.page.evaluate("document.documentElement.scrollWidth") <= width
    r.greek(1, 1).click()
    assert r.page.evaluate(OUTSIDE) == []


@pytest.mark.parametrize("width", WIDTHS)
def test_a_verse_is_in_three_columns_or_on_a_phone_in_three_rows(reader, width):
    r = reader(width=width, height=800).open("#6")
    greek, polish, own = (r.box(r.cell(column, 2)) for column in ("gr", "pl", "my"))
    if width == 375:
        assert greek["y"] < polish["y"] < own["y"]
        assert greek["x"] == polish["x"] == own["x"]
    else:
        assert greek["x"] < polish["x"] < own["x"]
        assert greek["y"] == polish["y"] == own["y"]
        # The page uses the whole window, also a wide one.
        assert greek["x"] <= 1 and own["x"] + own["width"] >= width - 20


# The header: the title between its arrows, and four buttons. Up to 1040 px it has two rows and
# from 1440 px one; between them the buttons may stand on either side of that limit, but never
# in two rows beside the title. The fonts here are the wider ones that the page falls back to.

HEADER = [375, 768, 800, 1040, 1121, 1280, 1341, 1366, 1400, 1439, 1440, 1920, 2560]
BUTTONS = ("Show translation", "Check yourself", "My work", "Copy my translation")
ARROWS = {1: ["Next chapter"], 6: ["Previous chapter", "Next chapter"], 21: ["Previous chapter"]}


def middle(box):
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


@pytest.mark.parametrize("width", HEADER)
def test_the_title_stands_between_its_arrows_in_the_middle_of_the_page(reader, width):
    r = reader(width=width, height=800)
    titles = []
    for chapter, arrows in ARROWS.items():
        r.open(f"#{chapter}")
        r.expect_chapter(chapter)
        title = r.box(r.page.get_by_role("heading", level=1))
        titles.append(title)
        x, y = middle(title)
        assert abs(x - r.page.evaluate("document.documentElement.clientWidth") / 2) < 1
        for name in ("Previous chapter", "Next chapter"):
            if name not in arrows:
                expect(r.button(name)).to_have_count(0)
                continue
            arrow = r.box(r.button(name))
            assert abs(middle(arrow)[1] - y) < 1
            # Beside the title, and not at the edge of the window.
            if name == "Previous chapter":
                gap = title["x"] - (arrow["x"] + arrow["width"])
            else:
                gap = arrow["x"] - (title["x"] + title["width"])
            assert 0 <= gap <= 12
    # Where an arrow is missing, its place stays empty.
    for side in ("x", "y", "width"):
        assert max(t[side] for t in titles) - min(t[side] for t in titles) < 1


@pytest.mark.parametrize("width", HEADER)
@pytest.mark.parametrize("chapter", ARROWS)
def test_the_buttons_are_at_the_right_or_in_a_row_under_the_title(reader, width, chapter):
    r = reader(width=width, height=800).open(f"#{chapter}")
    title = r.box(r.page.get_by_role("heading", level=1))
    boxes = [r.box(r.button(name)) for name in BUTTONS if r.button(name).count()]
    assert len(boxes) == len(BUTTONS)
    show, copy = boxes[0], boxes[-1]
    right = copy["x"] + copy["width"]
    window = r.page.evaluate("document.documentElement.clientWidth")
    # Side by side, or on a narrow phone in more rows, each in the middle.
    rows = {round(middle(box)[1]): [] for box in boxes}
    for box in boxes:
        rows[round(middle(box)[1])].append(box)
    assert len(rows) == 1 or width == 375
    for row in rows.values():
        assert all(a["x"] + a["width"] <= b["x"] for a, b in zip(row, row[1:], strict=False))
    under = show["y"] >= title["y"] + title["height"] - 1
    if width <= 1040 or (width < 1440 and under):
        assert under
        for row in rows.values():
            ends = row[0]["x"], row[-1]["x"] + row[-1]["width"]
            assert abs(sum(ends) / 2 - window / 2) < 1
    else:
        assert abs(middle(show)[1] - middle(title)[1]) < 1
        # The header ends with the margin that the columns have, at most 44 px.
        assert 0 <= window - right <= 44
        if chapter != 21:
            arrow = r.box(r.button("Next chapter"))
            assert arrow["x"] + arrow["width"] <= show["x"]
    assert r.page.evaluate(OUTSIDE) == []
    assert r.page.evaluate("document.documentElement.scrollWidth") <= width


def test_on_a_small_laptop_the_header_is_one_row_with_narrower_letters(reader):
    """The page's own fonts, which the tests do not load, are narrower than those here."""
    r = reader(width=1366, height=800).open("#6")
    r.page.add_style_tag(content="header button { letter-spacing: -.06em; }")
    r.frames()
    title = r.box(r.page.get_by_role("heading", level=1))
    for name in BUTTONS:
        assert abs(middle(r.box(r.button(name)))[1] - middle(title)[1]) < 1


@pytest.mark.parametrize("width", [375, 800, 1440, 1920])
@pytest.mark.parametrize("chapter", ARROWS)
def test_tab_goes_through_the_header_as_it_is_seen(reader, width, chapter):
    r = reader(width=width, height=800).open(f"#{chapter}")
    names = ["Previous chapter", "Chapter", "Next chapter"]
    names = [name for name in names if name == "Chapter" or name in ARROWS[chapter]]
    names += BUTTONS
    reached = []
    for _ in names:
        r.page.keyboard.press("Tab")
        reached.append(r.in_focus())
    assert reached == names


# Texts of the data that look like code

MARKUP = "<b>x<b> &amp; \"q\" 'q' `${1}` \\n <!--<script> </script><img src=y onerror=boom()>"
# A translation cannot hold a slash or an equals sign: they separate its words.
WORD = "<b>x<b>&amp;<!--<script>"


def copy_of_the_page(root):
    """Puts the page and its chapters into this folder and returns the file of chapter 2."""
    (root / JOHN).mkdir(parents=True)
    for n in range(1, 22):
        shutil.copy(ROOT / JOHN / f"{n:02}.json", root / JOHN)
    shutil.copy(PAGE, root)
    return root / JOHN / "02.json"


# Each alone: "<!--<script>" and "</script>" in one text could cancel each other out.
@pytest.mark.parametrize("text", ["</script>", "<!--", "<!--<script>", "<script>", "]]>", "&lt;"])
def test_one_hostile_text_does_not_stop_the_page(reader, tmp_path, text):
    path = copy_of_the_page(tmp_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["verses"][0]["hints"][0]["text"] = text
    path.write_text(json.dumps(data), encoding="utf-8")
    build_page(tmp_path)
    r = reader().open("#2", page=tmp_path / "index.html")
    r.expect_chapter(2, 25)
    r.hints_button(1).click()
    assert r.hint(1).text_content() in ("Notice" + text, "Watch out" + text)


def test_markup_in_the_data_is_shown_and_not_obeyed(reader, tmp_path):
    path = copy_of_the_page(tmp_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    verse = data["verses"][0]
    word = verse["greek"][0]
    word["text"] = word["lemma"] = word["form"] = word["meaning"] = MARKUP
    for key in ("pl", "en"):
        verse[key]["words"][0] = {"text": WORD, "greek": [1]}
        verse[key]["words"][1] = {"text": WORD, "greek": []}
    verse["hints"][0]["text"] = MARKUP
    verse["hints"][0]["words"] = [1]
    path.write_text(json.dumps(data), encoding="utf-8")
    build_page(tmp_path)

    r = reader().open("#2", page=tmp_path / "index.html")
    r.expect_chapter(2, 25)
    assert r.texts("gr")[0].startswith(f"1{MARKUP} ")
    r.button("Show translation").click()
    assert r.texts("pl")[0].startswith(f"1{WORD} {WORD} ")
    r.button("English").click()
    assert r.texts("en")[0].startswith(f"1{WORD} {WORD} ")
    r.hints_button(1).click()
    assert r.hint(1).text_content().endswith(MARKUP)
    r.button("Show meaning").click()
    r.hint(1).click()
    r.rest()
    assert r.bar.text_content().count(MARKUP) == 4
    r.choose(1, 1)
    assert r.bar.text_content().count(MARKUP) == 4
    expect(r.page.locator("main b b, main img, aside img")).to_have_count(0)
