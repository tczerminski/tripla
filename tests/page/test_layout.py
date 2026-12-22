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
