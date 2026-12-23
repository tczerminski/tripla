"""The translation at the end of a sentence in "Find the backbone": a few written out
by hand, what the data does not have yet, the review, and how it looks. That every sentence of the
Gospel has its own is in test_find_the_backbone.py."""

import json

import pytest
from playwright.sync_api import expect

from backbone_player import KINDS, LOOK, chapter_file, play, sentences_of
from backbone_said import (
    Said,
    by_hand,
    expect_line,
    expect_said,
    given_away,
    painted,
    translations,
)
from exercises import KEY, Check, seeded
from pages import build_page
from reader import RED
from review import TODAY
from test_find_the_backbone import WIDTHS, at, page_with_sentences, words

GLANCE = "The sentence at a glance"
SEEN = "() => {" + LOOK + "return translation(); }"

BY_HAND = {
    ("pl", "3:29:1"): [
        "29 Kto ma oblubienicę, ten *jest* oblubieńcem, [a przyjaciel oblubieńca, który stoi i "
        "słucha go, raduje się niezmiernie z powodu głosu oblubieńca. Dlatego ta moja radość "
        "stała się pełna.]"
    ],
    ("pl", "3:29:7"): [
        "29 [Kto ma oblubienicę, ten jest oblubieńcem,] a przyjaciel oblubieńca, który stoi i "
        "słucha go, *raduje się* niezmiernie z powodu głosu oblubieńca. [Dlatego ta moja radość "
        "stała się pełna.]"
    ],
    # "ale" has no counterpart and goes with the words before it.
    ("pl", "3:18:1"): [
        "18 Kto wierzy w niego, nie *będzie potępiony,* ale [kto nie wierzy, już jest potępiony, "
        "bo nie uwierzył w imię jednorodzonego Syna Bożego.]"
    ],
    # "I" stands after a full stop and goes with what follows, and so does "Czy".
    ("pl", "4:50:10"): [
        "50 [Jezus mu powiedział: Idź, twój syn żyje.] I *uwierzył* ten człowiek słowu, które "
        "powiedział mu Jezus, i *poszedł.*"
    ],
    ("pl", "11:25:12"): [
        "25 [I powiedział do niej Jezus: Ja jestem zmartwychwstaniem i życiem.] Kto we mnie "
        "wierzy, choćby i umarł, *będzie żył.*",
        "26 A każdy, kto żyje i wierzy we mnie, nigdy nie *umrze.* [Czy wierzysz w to?]",
    ],
    ("en", "4:50:10"): [
        "50 [“Go,” said Jesus. “Your son will live.”] The man *took* Jesus at His word and "
        "*departed.*"
    ],
    # The sentence ends behind a quotation mark, and "But" goes with "others".
    ("en", "9:16:7"): [
        "16 [Because of this, some of the Pharisees said,] “This man *is* not from God, for He "
        "does not keep the Sabbath.” [But others said, “How can a sinful man perform such "
        "signs?” And there was division among them.]"
    ],
    # A figure in the text, and words without a counterpart: "So" before all others, and "but".
    ("en", "21:11:17"): [
        "11 [So Simon Peter went aboard and dragged the net ashore. It was full of large fish, "
        "153, but] even with so many, the net *was not torn.*"
    ],
}


def solve(check, sentence):
    """Answers all questions about the sentence that is asked, without a mistake."""
    for i in sentence.main:
        words(check).nth(i).click()
    for link in sentence.asked:
        kind = link.kinds[0]
        check.option(f"{kind}: {KINDS[kind]}").click()
        if len(link.kinds) > 1:
            check.button("Go on").click()
    expect(check.heading(GLANCE)).to_be_visible()


def seen(check):
    return check.page.evaluate(SEEN)


@pytest.fixture
def ask(review, lesson):
    """Opens the review of one sentence, in this language. The open chapter is another one."""

    def new(sentence, lang="pl", **options):
        items = {f"s:{sentence}": [0, TODAY.isoformat()]}
        check = review(items, beside={"tripla-lang": lang}, **options).start()
        return check, lesson.sentences[f"s:{sentence}"]

    return new


@pytest.mark.parametrize(("lang", "sentence"), BY_HAND)
def test_the_translation_written_out_by_hand(ask, lang, sentence):
    said = by_hand(lang, *BY_HAND[lang, sentence])
    # The other tests work it out in this way.
    assert translations(chapter_file(int(sentence.split(":")[0])), lang)[sentence] == said
    check, own = ask(sentence, lang)
    solve(check, own)
    expect_said(seen(check), said)


def test_the_translation_follows_the_language_of_the_middle_column(reader, tmp_path):
    page, own = page_with_sentences(tmp_path, lambda s: s and s.id == "3:29:7", 3)
    check = Check(reader(script=seeded(1)).open("#3", page=page))
    for name, lang in [("Polish", "pl"), ("English", "en"), ("Polish", "pl")]:
        check.r.button(name).click()
        [r] = play(check, own)
        said = translations(chapter_file(3), lang)["3:29:7"]
        expect_said(r["came"][0]["glance"]["translation"], said)
        check.button("Back to the text").click()


def test_a_verse_that_the_translation_does_not_have_is_left_out(ask):
    check, own = ask("5:4:1", "en")
    solve(check, own)
    assert seen(check)["pieces"] == []
    assert seen(check)["boxes"] == 0
    check, own = ask("5:4:1", "pl")
    solve(check, own)
    expect_said(seen(check), translations(chapter_file(5), "pl")["5:4:1"])


def test_what_the_data_does_not_have_yet(reader, tmp_path):
    """2:9:1 goes on over two verses and 2:14:1 over three."""
    page, _ = page_with_sentences(tmp_path, lambda s: s and s.id in ("2:9:1", "2:14:1"))
    path = tmp_path / "data" / "john" / "02.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    verses = data["verses"]
    # One verse of a sentence is missing, one has no counterparts at all, one has two parts without
    # any before the first that has one, and one has markup.
    verses[8]["pl"] = None
    for part in verses[14]["pl"]["words"]:
        part["greek"] = []
    for part in verses[15]["pl"]["words"][:2]:
        part["greek"] = []
    for part in verses[13]["pl"]["words"]:
        part["text"] += "&lt;<i>"
    path.write_text(json.dumps(data), encoding="utf-8")
    build_page(tmp_path)
    said = translations(data, "pl")
    assert [n for n, _, _ in said["2:9:1"].verses] == [10]
    assert [n for n, _, _ in said["2:14:1"].verses] == [14, 15, 16]
    assert set(said["2:14:1"].verses[1][2]) == {".", " "}
    check = Check(reader(script=seeded(1)).open("#2", page=page))
    [r] = play(check, {i: s for i, s in sentences_of(2).items() if i in said})
    assert {it["id"] for it in r["came"]} == set(said)
    for it in r["came"]:
        expect_said(it["glance"]["translation"], said[it["id"]])


def page_with_verse(root, sentence, parts):
    """The page with one sentence of 3:29, and the verse in the UBG made of these parts: each a
    text and the numbers of its Greek words. Returns also the data of the chapter."""
    page, own = page_with_sentences(root, lambda s: s and s.id == sentence, 3)
    path = root / "data" / "john" / "03.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["verses"][28]["pl"]["words"] = [{"text": text, "greek": greek} for text, greek in parts]
    path.write_text(json.dumps(data), encoding="utf-8")
    build_page(root)
    return page, own, data


# 3:29:7 holds the words 7 to 23, and its main verb is 18; the word 1 is of the sentence before.
# Each part with its paint. "I" has no counterpart.
OTHER, OWN = [1], [7]
EDGES = [
    # After the end of a sentence it goes with what follows, also behind closing marks.
    *(
        part
        for end in (".", "?", "!", ":", ";", ".”", "?’", ".’”", "!»", ".)", ":]", ".”)")
        for part in [("Obcy" + end, OTHER, "d"), ("I", [], "."), ("swój", OWN, ".")]
    ),
    # After anything else it stays with what is before.
    *(
        part
        for mark in ("", ",", ",”", "”", ")", " –", "…")
        for part in [("obcy" + mark, OTHER, "d"), ("I", [], "d"), ("swój", OWN, ".")]
    ),
    # A mark inside a part ends nothing.
    *[("Obcy. Inny", OTHER, "d"), ("i", [], "d"), ("swój.", OWN, ".")],
    # The other way round, and two in a row: the second goes where the first one goes.
    *[("I", [], "d"), ("oto", [], "d"), ("obcy.", OTHER, "d")],
    *[("I", [], "."), ("oto", [], "."), ("swój,", OWN, ".")],
    *[("a", [], "."), ("oto", [], "."), ("obcy,", OTHER, "d")],
    # The first of two ends a sentence itself.
    *[("tak.", [], "d"), ("Oto", [], "."), ("raduje się.”", [18], "r")],
    # Nothing with a counterpart follows: with what is before, across the ends too.
    *[("Amen.", [], "."), ("Tak", [], "."), ("jest.", [], ".")],
]


def test_where_a_part_without_a_counterpart_goes(reader, tmp_path):
    page, own, data = page_with_verse(tmp_path, "3:29:7", [part[:2] for part in EDGES])
    said = Said("pl", [(29, *painted([(text, letter) for text, _, letter in EDGES]))])
    assert translations(data, "pl")["3:29:7"] == said
    check = Check(reader(script=seeded(1)).open("#3", page=page))
    [r] = play(check, own)
    expect_said(r["came"][0]["glance"]["translation"], said)


def test_markup_is_shown_as_it_is_also_where_it_is_dimmed(reader, tmp_path):
    mark = "<i>&lt;<img src=x onerror=boom()>"
    parts = [(f"obcy{mark}", OTHER), (f"swój{mark}", OWN), (f"raduje{mark}", [18])]
    # The page writes "words=numbers", so a text with "=" is refused before it comes there.
    parts = [(text.replace("=", " "), greek) for text, greek in parts]
    page, own, data = page_with_verse(tmp_path, "3:29:7", parts)
    said = translations(data, "pl")["3:29:7"]
    assert set(said.verses[0][2]) == {"d", ".", "r", " "}
    check = Check(reader(script=seeded(1)).open("#3", page=page))
    [r] = play(check, own)
    expect_said(r["came"][0]["glance"]["translation"], said)


# Not before the end


@pytest.mark.parametrize("lang", ["pl", "en"])
@pytest.mark.parametrize("way", ["the exercise", "the review"])
def test_the_translation_comes_only_after_the_last_answer(reader, ask, way, lang):
    if way == "the review":
        check, _ = ask("3:19:1", lang)
    else:
        r = reader(script=seeded(1)).seed({"tripla-lang": lang})
        check = Check(r.open("#3"))
        play(check, sentences_of(3), 100, stop="3:19:1")
    said = translations(chapter_file(3), lang)["3:19:1"]

    def expect_nothing():
        assert given_away(check.dialog.text_content(), said) == []

    check.question("This sentence has two main verbs. Find both.")
    expect_nothing()
    check.button("κρίσις,").click()
    expect(check.status).to_contain_text("✗ Incorrect.")
    expect_nothing()
    check.button("ἐστιν").click()
    expect(check.status).to_contain_text("✓ Correct.")
    expect_nothing()
    check.button("ἦν").click()
    check.question("What does ὅτι bring in?")
    expect_nothing()
    check.button("Time: when?").click()
    expect(check.status).to_contain_text("✗ Incorrect.")
    expect_nothing()
    check.button("Reason: why?").click()
    expect(check.dialog).to_contain_text("It is an open question")
    expect_nothing()
    check.button("Go on").click()
    expect(check.heading(GLANCE)).to_be_visible()
    expect_said(seen(check), said)


# The verse stays hidden


@pytest.mark.parametrize("lang", ["pl", "en"])
def test_the_verse_stays_hidden_in_the_text_and_nothing_is_stored(reader, tmp_path, lang):
    page, own = page_with_sentences(tmp_path, lambda s: s and s.id == "3:29:7", 3)
    records = {"tripla-john-3": {"open": [1], "mine": ["Był człowiek"]}, "tripla-lang": lang}
    check = Check(reader(script=seeded(1)).seed(records).open("#3", page=page))
    stored = check.r.storage()
    [r] = play(check, own)
    assert r["came"][0]["glance"]["translation"]["pieces"]
    assert check.r.shown_verses() == [2]
    check.button("Back to the text").click()
    check.expect_closed()
    assert check.r.shown_verses() == [2]
    assert check.r.writes() == []
    assert check.r.storage() == stored


@pytest.mark.parametrize("lang", ["pl", "en"])
@pytest.mark.parametrize("way", ["another chapter and back", "the other language and back"])
def test_the_verse_is_still_hidden_when_the_column_is_drawn_again(reader, tmp_path, way, lang):
    page, own = page_with_sentences(tmp_path, lambda s: s and s.id == "3:29:7", 3)
    check = Check(reader(script=seeded(1)).seed({"tripla-lang": lang}).open("#3", page=page))
    [r] = play(check, own)
    assert r["came"][0]["glance"]["translation"]["pieces"]
    check.button("Back to the text").click()
    if way.startswith("another chapter"):
        for chapter in (4, 3):
            check.r.go(f"#{chapter}")
            check.r.expect_chapter(chapter)
    else:
        names = ["English", "Polish"] if lang == "pl" else ["Polish", "English"]
        for name in names:
            check.r.button(name).click()
            expect(check.r.button(name)).to_have_attribute("aria-pressed", "true")
    assert check.r.shown_verses() == []


# How it looks


NUMBER = """cell => {
  const walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) if (/^\\s*\\d+\\s*$/.test(walker.currentNode.data))
    return getComputedStyle(walker.currentNode.parentElement).color;
}"""


@pytest.mark.parametrize("lang", ["pl", "en"])
def test_the_numbers_have_the_colour_of_those_in_the_column(ask, lang):
    check, own = ask("2:14:1", lang)
    solve(check, own)
    colors = {p["text"].strip(): p["color"] for p in seen(check)["pieces"]}
    column = check.r.cell(lang, 1).evaluate(NUMBER)
    assert column
    assert [colors.get(n) for n in ("14", "15", "16")] == [column] * 3


# Where the translation stands: its text, its short name, the lines above it, and its neighbours.
LAYOUT = (
    "name => {"
    + LOOK
    + r"""
  const nodes = between(textNodes(dialog())).filter(n => n.data.trim());
  const rects = n => {
    const range = document.createRange();
    range.selectNodeContents(n);
    return [...range.getClientRects()].filter(r => r.width);
  };
  const side = rs => ({left: Math.min(...rs.map(r => r.left)), top: Math.min(...rs.map(r => r.top)),
    right: Math.max(...rs.map(r => r.right)), bottom: Math.max(...rs.map(r => r.bottom))});
  const own = nodes.filter(n => n.data.trim() !== name), last = own.at(-1).parentElement;
  const rules = [];
  for (const e of between(all('*'))) {
    const r = e.getBoundingClientRect(), style = getComputedStyle(e);
    for (const [edge, y] of [['Top', r.top], ['Bottom', r.bottom]]) {
      const width = parseFloat(style[`border${edge}Width`]);
      if (width && !/, 0\)$/.test(style[`border${edge}Color`]))
        rules.push({y, width, left: r.left, right: r.right});
    }
  }
  const line = textNodes(dialog()).find(n => n.data.trim().startsWith('In red: the main verbs.'));
  const middle = [...dialog().querySelectorAll('*')]
    .find(e => /auto|scroll/.test(getComputedStyle(e).overflowY));
  return {
    text: side(own.flatMap(rects)), name: side(nodes.filter(n => !own.includes(n)).flatMap(rects)),
    tree: side([all('ul')[0].getBoundingClientRect()]), below: side(rects(line)), rules,
    fonts: [...new Set(own.map(n => getComputedStyle(n.parentElement).fontFamily))],
    align: getComputedStyle(last).textAlign,
    sideways: [middle, document.documentElement].map(e => e.scrollWidth - e.clientWidth),
    faults: allFaults(),
  };
}"""
)


@pytest.mark.parametrize(
    ("sentence", "lang"), [("3:18:1", "pl"), ("2:14:1", "pl"), ("2:9:1", "en")]
)
def test_the_translation_stands_below_the_tree_and_is_as_wide(ask, sentence, lang):
    check, own = ask(sentence, lang)
    solve(check, own)
    assert seen(check)["pieces"]
    for width in WIDTHS:
        check.page.set_viewport_size({"width": width, "height": 800})
        check.r.frames()
        at_width = check.page.evaluate(LAYOUT, {"pl": "UBG", "en": "BSB"}[lang])
        text, name, tree = (at_width[k] for k in ("text", "name", "tree"))
        assert tree["bottom"] <= text["top"] < text["bottom"] <= at_width["below"]["top"]
        # One thin line, between the tree and the text, from one edge of the tree to the other.
        [rule] = at_width["rules"]
        assert 0 < rule["width"] <= 2
        assert tree["bottom"] <= rule["y"] <= text["top"]
        assert abs(rule["left"] - tree["left"]) < 1 and abs(rule["right"] - tree["right"]) < 1
        # From the left edge, and never past the right one.
        assert abs(text["left"] - tree["left"]) < 2 and text["right"] <= tree["right"] + 1
        assert at_width["align"] in ("start", "left")
        assert [font.split(",")[0].strip('"') for font in at_width["fonts"]] == ["Cardo"]
        # The short name beside the text: not below it, and not over it.
        assert text["top"] - 1 <= name["top"] and name["bottom"] <= text["bottom"] + 1
        assert name["left"] >= text["right"] or name["right"] <= text["left"]
        assert name["right"] <= tree["right"] + 1
        assert max(at_width["sideways"]) <= 0
        assert at_width["faults"] == []


def test_the_way_on_keeps_the_focus_and_its_description(reader):
    # Nothing of the translation is read out with the button: only the last result, as before.
    check = at(reader, {3: sentences_of(3)}, 3, "3:16:1")
    solve(check, sentences_of(3)["3:16:1"])
    assert seen(check)["pieces"]
    on = check.button("Next sentence").or_(check.button("See the result"))
    expect(on).to_be_focused()
    expect(on).to_have_accessible_description("✓ Correct: purpose")
    check.page.keyboard.press("Enter")
    expect(check.heading(GLANCE)).to_have_count(0)


def test_only_the_main_verbs_are_red(ask):
    """In 16:17:9 the BSB has no word of its own for the main verb, ἐστιν."""
    check, own = ask("16:17:9", "en")
    solve(check, own)
    pieces = seen(check)["pieces"]
    assert pieces
    assert [piece["text"] for piece in pieces if piece["color"] == RED] == []
    expect_said(seen(check), translations(chapter_file(16), "en")["16:17:9"])


def test_a_mistake_changes_nothing_about_the_translation(ask):
    check, own = ask("3:18:7")
    log = check.play(plan={"s:3:18:7": "one"})
    first, again = log["askings"]
    said = translations(chapter_file(3), "pl")["3:18:7"]
    for it in (first, again):
        expect_said(it["end"]["translation"], said)
        expect_line(it["end"]["text"], said)
    assert set(json.loads(check.stored())["items"]) == {"s:3:18:7"}
    assert {write[1] for write in check.r.writes()} == {KEY}
