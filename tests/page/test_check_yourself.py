"""The dialog "Check yourself": the way in and out, and what it must leave alone."""

import json
import re

import pytest
from playwright.sync_api import expect

from backbone_player import BACKBONE
from exercises import APART, ENTRY, KEY, PAIRS, SEE, Check, seeded
from grammar import forms_to_ask, letters, next_round, words_to_match
from pages import build_page
from test_layout import copy_of_the_page
from test_saved import expect_notice, faulty, set_fault

EXERCISES = [None, PAIRS, APART]
ALL = [*EXERCISES, BACKBONE]


def check_at(reader, address="#6", **options):
    return Check(reader(**{"script": seeded(1), **options}).open(address))


def test_every_chapter_offers_two_exercises(reader):
    check = check_at(reader)
    for chapter in range(1, 22):
        check.r.go(f"#{chapter}")
        check.open()
        expect(check.dialog).to_contain_text(re.compile(rf"John {chapter}(?!\d)"))
        for name in (PAIRS, APART):
            expect(check.choice(name)).to_be_visible()
        check.button("Back to the text").click()
        check.expect_closed()


@pytest.mark.parametrize("width", [375, 768, 1121, 1440, 1920, 2560])
def test_the_dialog_fills_the_window_and_nothing_leaves_it(reader, john, width):
    check = check_at(reader, width=width, height=800)
    for exercise in EXERCISES:
        check.open(exercise)
        box = check.r.box(check.dialog)
        assert (box["x"], box["y"]) == (0, 0)
        assert (box["width"], box["height"]) == (width, 800)
        assert check.page.evaluate("() => {" + SEE + "return faults(); }") == []
        check.page.keyboard.press("Escape")
        check.expect_closed()
    words = words_to_match(john[6])
    [pairs] = check.match(words, 1, misses=[w.lemma for w in next_round(words)])
    assert pairs["faults"] == []
    [apart] = check.take_apart(1, layout=True)
    assert apart["faults"] == [fault for w in apart["words"] for fault in w["faults"]] == []


@pytest.mark.parametrize("exercise", ALL)
def test_the_dialog_has_the_name_of_its_heading(reader, exercise):
    check = check_at(reader).open(exercise)
    expect(check.dialog).to_have_accessible_name(exercise or ENTRY)


@pytest.mark.parametrize("exercise", ALL)
def test_the_page_behind_cannot_be_reached(reader, exercise):
    check = check_at(reader).open(exercise)
    inside = """() => {
      const e = document.activeElement;
      return e === document.body || !!e.closest('dialog, [role=dialog]');
    }"""
    for key in ["Tab"] * 20 + ["Shift+Tab"] * 5:
        check.page.keyboard.press(key)
        assert check.page.evaluate(inside)


@pytest.mark.parametrize("exercise", ALL)
def test_closing_gives_the_focus_back_to_the_button(reader, exercise):
    check = check_at(reader).open(exercise)
    check.page.keyboard.press("Escape")
    check.expect_closed()
    expect(check.entry).to_be_focused()
    check.open(exercise)
    if exercise:
        check.button("All exercises").click()
    check.button("Back to the text").click()
    check.expect_closed()
    expect(check.entry).to_be_focused()


@pytest.mark.parametrize("exercise", [PAIRS, APART])
def test_all_exercises_leads_back_to_the_choices(reader, exercise):
    check = check_at(reader).open(exercise)
    check.button("All exercises").click()
    expect(check.heading(ENTRY)).to_be_visible()
    assert check.r.in_focus()
    other = APART if exercise == PAIRS else PAIRS
    check.choice(other).click()
    expect(check.heading(other)).to_be_visible()


@pytest.mark.parametrize("exercise", ALL)
def test_a_change_of_chapter_closes_the_dialog(reader, john, exercise):
    check = check_at(reader)
    check.r.go("#17")
    check.r.expect_chapter(17)
    check.open(exercise)
    check.page.go_back()
    check.r.expect_chapter(6)
    check.expect_closed()
    # And the next exercise is about the chapter that is open now.
    words = words_to_match(john[6])
    check.open(PAIRS)
    assert set(check.cards()[0]) == {w.lemma for w in next_round(words)}
    check.page.go_forward()
    check.r.expect_chapter(17)
    check.expect_closed()


# Links to a verse


def result_with_a_link(check, john, exercise):
    """Plays a round with mistakes and returns a verse that its result leads to."""
    if exercise == PAIRS:
        words = words_to_match(john[6])
        [end] = check.match(words, 1, misses=[w.lemma for w in next_round(words)])
    else:
        [end] = check.take_apart(1)
    names = [name for row in end["rows"] for name in row["verses"]]
    # Far down the page, so that being there cannot be a coincidence.
    return max(names, key=lambda name: int(name.split(":")[1]))


@pytest.mark.parametrize("exercise", [PAIRS, APART])
@pytest.mark.parametrize("there", [False, True])
def test_a_link_leads_to_its_verse_also_twice(reader, john, exercise, there):
    check = check_at(reader)
    name = result_with_a_link(check, john, exercise)
    verse = int(name.split(":")[1])
    assert verse > 5
    if there:
        # The address already names the verse, but the reader has scrolled away from it.
        check.page.keyboard.press("Escape")
        check.r.go(f"#6:{verse}")
        check.page.evaluate("scrollTo(0, 0)")
        # The same shuffle as before, from the start.
        check.page.evaluate(seeded(1))
        name = result_with_a_link(check, john, exercise)
        verse = int(name.split(":")[1])
        check.page.evaluate(f"history.replaceState(null, '', '#6:{verse}'); scrollTo(0, 0)")
    check.link(name).first.click()
    check.expect_closed()
    check.r.frames()
    assert check.page.evaluate("location.hash") == f"#6:{verse}"
    top = check.r.box(check.r.cell("gr", verse))["y"]
    assert 0 <= top <= 100
    # Whoever goes on by keyboard goes on from there, and only a choice lights a word.
    expect(check.r.greek(verse, 1)).to_be_focused()
    assert check.r.lit() == []
    before = check.r.scrolled()
    check.page.keyboard.press("Tab")
    expect(check.r.greek(verse, 2)).to_be_focused()
    assert check.r.scrolled() == before


@pytest.mark.parametrize("chosen", [False, True])
def test_enter_on_a_link_lights_nothing_new(reader, john, chosen):
    """The focus that comes from the keyboard would light the word, as it does with Tab."""
    check = check_at(reader, "#8")
    if chosen:
        check.r.choose(1, 2)
        check.r.rest()
    before = check.r.lit(), check.r.bar.inner_html()
    assert bool(before[0]) == chosen
    check.match(words_to_match(john[8]), 1, misses=["οἶδα"])
    check.link("John 8:37").focus()
    check.page.keyboard.press("Enter")
    check.expect_closed()
    expect(check.r.greek(37, 1)).to_be_focused()
    check.r.frames()
    assert (check.r.lit(), check.r.bar.inner_html()) == before


@pytest.mark.parametrize("exercise", [PAIRS, APART])
def test_the_result_leads_back_to_the_text(reader, john, exercise):
    check = check_at(reader)
    result_with_a_link(check, john, exercise)
    check.button("Back to the text").click()
    check.expect_closed()
    expect(check.entry).to_be_focused()


# What the exercises leave alone


def test_the_exercises_store_only_what_went_wrong_and_change_nothing(reader, john):
    mine = [""] * 71
    mine[1] = "za Nim szedł tłum"
    records = {
        "tripla-john-6": {"open": [0, 2], "mine": mine},
        "tripla-john-3": {"open": [], "mine": ["Był człowiek"]},
        "tripla-lang": "en",
        "prolog-jana-v1": "old",
    }
    check = Check(reader(script=seeded(1)).seed(records).open("#6"))
    r = check.r
    r.hints_button(1).click()
    r.button("Show meaning").click()
    r.choose(2, 3)
    stored, page = r.storage(), "document.getElementById('page').innerHTML"
    before = r.page.evaluate(page), r.bar.inner_html(), r.fields(), r.shown_verses(), r.lit()
    written = r.writes()

    check.match(words_to_match(john[6]), 2, misses=["ἔρχομαι"])
    check.button("Next round").click()
    r.page.keyboard.press("Escape")
    check.take_apart(2)
    check.button("More words").click()
    check.button("All exercises").click()
    check.button("Back to the text").click()

    assert written == [] and {write[1] for write in r.writes()} == {KEY}
    assert {k: v for k, v in r.storage().items() if k != KEY} == stored
    after = r.page.evaluate(page), r.bar.inner_html(), r.fields(), r.shown_verses(), r.lit()
    assert after == before
    assert r.page.evaluate("Object.keys(sessionStorage).length") == 0
    r.my_work().expect_dialog("My work", "2 chapters, 2 verses")


@pytest.mark.parametrize("exercise", ALL)
def test_what_another_tab_saves_meanwhile_is_there_afterwards(reader, exercise):
    check = check_at(reader)
    other = check.r.tab().open("#6")
    check.open(exercise)
    before = check.dialog.inner_html()
    other.field(2).fill("z drugiej karty")
    # The page behind takes it over at once, and the exercise goes on.
    expect(check.r.field(2)).to_have_value("z drugiej karty")
    assert check.dialog.inner_html() == before
    assert check.r.in_focus()
    check.page.keyboard.press("Escape")
    check.expect_closed()
    check.r.field(3).fill("z pierwszej")
    assert check.r.tab().open("#6").fields()[1:3] == ["z drugiej karty", "z pierwszej"]


def test_the_exercises_work_while_the_storage_fails_and_lose_nothing(reader, john):
    check = check_at(reader, script=faulty() + seeded(1))
    r = check.r
    set_fault(r, "both")
    r.field(2).fill("jeszcze nie zapisany")
    expect_notice(r, 6)
    [pairs] = check.match(words_to_match(john[6]), 1)
    [apart] = check.take_apart(1)
    assert pairs["faults"] == apart["faults"] == []
    check.button("Back to the text").click()
    check.expect_closed()
    expect_notice(r, 6)
    assert r.fields()[1] == "jeszcze nie zapisany"
    set_fault(r, None)
    r.field(3).fill("znów działa")
    expect_notice(r)
    assert r.tab().open("#6").fields()[1:3] == ["jeszcze nie zapisany", "znów działa"]


def test_markup_in_the_data_is_shown_and_not_obeyed(reader, tmp_path):
    path = copy_of_the_page(tmp_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    for w in (w for verse in data["verses"] for w in verse["greek"]):
        if w["lemma"] == "εἰμί":
            w.update(text=w["text"].strip(",.") + "<i>", lemma="εἰμί<i>", meaning="to be <i>&lt;")
            w["form"] += " <i>&lt;"
    path.write_text(json.dumps(data), encoding="utf-8")
    build_page(tmp_path)
    r = reader(script=seeded(1)).open("#2", page=tmp_path / "index.html")
    check = Check(r)
    words = words_to_match(data["verses"])
    [pairs] = check.match(words, 1, misses=["εἰμί<i>"])
    assert "εἰμί<i>" in pairs["greek"]
    assert "εἰμί<i>to be <i>&lt;" in pairs["rows"][0]["text"].replace(" to be", "to be")
    rounds = check.take_apart(-(-len(forms_to_ask(data["verses"])) // 5))
    ends = [w for r in rounds for w in r["words"] if "<i>" in w["marked"][0]]
    assert ends
    rows = [row["text"] for r in rounds for row in r["rows"] if "<i>" in row["text"]]
    assert rows
    assert all(re.search(r"(singular|plural|present) <i>&lt;", row) for row in rows)
    for w in ends:
        assert "<i>" in w["large"][0]
        assert "εἰμί<i>" in w["end"] and "to be <i>&lt;" in w["end"]
        assert re.search("(singular|plural|infinitive, present) <i>&lt;", w["end"])


def test_no_name_is_ever_asked(john):
    """The words of the exercises come from grammar.py; here is what it must leave out."""
    for verses in john.values():
        asked = {w.lemma for w in words_to_match(verses)}
        words = [w for v in verses for w in v["greek"]]
        names = {w["lemma"] for w in words if w["lemma"][0].isupper()}
        assert not asked & names
        others = {letters(w["text"]) for w in words if w["lemma"] in ("ὁ", "καί", "εἷς", "οὐδείς")}
        assert not others & set(forms_to_ask(verses))
