"""The daily review as its reader meets it: what the choices offer, the questions, the end, and
the way out. What the record keeps is in test_review_record.py."""

import json
import re

import pytest
from playwright.sync_api import expect

from backbone_player import BACKBONE
from exercises import APART, ENTRY, KEY, PAIRS, SEE, seeded
from grammar import QUESTIONS, bare, clash, next_round, shown_meaning, words_to_match
from review import (
    GAPS,
    NOTHING,
    REVIEW,
    TODAY,
    after,
    come_back,
    coming_back,
    content,
    held,
    of,
)

GO_ON = "Go on"
MEANING = "What does it mean?"
# Of another chapter than the open one, John 6.
WORD, FORM, SENTENCE = "w:φῶς", "f:3:16:3", "s:3:16:1"


def due(items, step=0, days=0):
    return {i: [step, after(-days)] for i in items}


# What the choices say


@pytest.mark.parametrize(
    ("now", "later", "done", "text", "disc"),
    [
        ((0, 0, 0), {}, 0, NOTHING, 0),
        ((4, 3, 1), {}, 0, f"{REVIEW} 4 words, 3 forms and 1 sentence that went wrong before.", 8),
        ((1, 0, 0), {}, 0, f"{REVIEW} 1 word that went wrong before.", 1),
        ((0, 1, 2), {}, 0, f"{REVIEW} 1 form and 2 sentences that went wrong before.", 3),
        (
            (8, 5, 1),
            {},
            0,
            f"{REVIEW} 6 words, 3 forms and 1 sentence that went wrong before. "
            "4 others can wait until tomorrow.",
            10,
        ),
        (
            (0, 0, 4),
            {1: (2, 0, 0)},
            0,
            f"{REVIEW} 3 sentences that went wrong before. 1 other can wait until tomorrow.",
            3,
        ),
        # What was answered today is taken off the ten.
        (
            (5, 0, 0),
            {},
            7,
            f"{REVIEW} 3 words that went wrong before. 2 others can wait until tomorrow.",
            3,
        ),
        (
            (2, 1, 1),
            {},
            10,
            "Done for today. 4 others can wait until tomorrow, or go over them now.",
            0,
        ),
        (
            (0, 1, 0),
            {},
            10,
            "Done for today. 1 other can wait until tomorrow, or go over it now.",
            0,
        ),
        (
            (9, 2, 1),
            {},
            10,
            "Done for today. 12 others can wait until tomorrow, or go over some now.",
            0,
        ),
        (
            (0, 0, 0),
            {1: (3, 1, 0), 2: (1, 0, 0)},
            4,
            "Done for today. Tomorrow: 3 words and 1 form.",
            0,
        ),
        ((0, 0, 0), {1: (3, 1, 0)}, 0, "Nothing to review today. Tomorrow: 3 words and 1 form.", 0),
        (
            (0, 0, 0),
            {5: (0, 0, 1), 7: (4, 0, 0)},
            0,
            "Nothing to review today. In 5 days: 1 sentence.",
            0,
        ),
        ((0, 0, 0), {}, 3, "Done for today.", 0),
    ],
)
def test_the_choices_and_the_header_say_what_there_is_today(
    review, lesson, now, later, done, text, disc
):
    counts = [now, *later.values()]
    pool = lesson.some(*(sum(c[k] for c in counts) for k in range(3)))
    items = {}
    for days, count in {0: now, **later}.items():
        for kind, n in zip("wfs", count, strict=True):
            for i in [i for i in of(pool, kind) if i not in items][:n]:
                items[i] = [2, after(days)]
    check = review(items, [TODAY.isoformat(), done])
    assert check.disc() == (f"{ENTRY} ({disc} to review today)" if disc else ENTRY)
    check.open()
    assert check.section() == text
    # The model beside the page, which the longer tests rely on, says the same.
    check.expect_told()


def test_today_stands_above_the_exercises(review, lesson):
    check = review(due(lesson.some(2)), address="#3").open()
    heads = check.dialog.get_by_role("heading").all_inner_texts()
    assert heads == [ENTRY, "Today", "Words from John 3", "Sentences from John 3"]
    order = [check.heading("Today"), check.choice(REVIEW), check.heading("Words from John 3")]
    tops = [check.r.box(e)["y"] for e in order]
    assert tops == sorted(tops)
    assert check.r.in_focus() == ENTRY


# (words, forms, sentences) that are due, and the count of the day: those that are taken.
PORTIONS = [
    ((20, 20, 20), 0, (4, 3, 3)),
    ((20, 0, 0), 0, (10, 0, 0)),
    ((0, 20, 0), 0, (0, 10, 0)),
    ((0, 0, 9), 0, (0, 0, 3)),
    ((2, 9, 9), 0, (2, 5, 3)),
    ((9, 1, 1), 0, (8, 1, 1)),
    ((3, 3, 3), 0, (3, 3, 3)),
    # With less room the order of taking counts: sentences, forms, words.
    ((5, 5, 5), 4, (0, 3, 3)),
    ((5, 5, 5), 2, (2, 3, 3)),
    ((5, 5, 5), 9, (0, 0, 1)),
    # The day is done, and the reader goes on.
    ((20, 20, 20), 10, (4, 3, 3)),
    ((20, 20, 20), 13, (4, 3, 3)),
]


@pytest.mark.parametrize(("there", "done", "taken"), PORTIONS)
def test_a_portion_has_room_for_every_kind_and_takes_the_oldest(review, lesson, there, done, taken):
    pool = lesson.some(*there)
    # The oldest are last in the record, and every day of the past has two of each kind.
    items = {}
    for kind in "wfs":
        own = of(pool, kind)
        items |= {i: [3, after(-(k // 2))] for k, i in enumerate(own)}
    check = review(items, [TODAY.isoformat(), done]).start()
    before = check.stored()
    log = check.play()
    check.expect_followed(before, log)
    came = {it["id"] for it in log["askings"]}
    assert tuple(len(of(came, kind)) for kind in "wfs") == taken


def test_a_portion_is_asked_in_a_new_order_each_time(review, lesson):
    check = review(due(lesson.some(10))).open()
    before = check.stored()
    first = []
    for _ in range(12):
        check.begin()
        expect(check.dialog).to_contain_text("1 of 10")
        first.append(check.dialog.locator("[lang=grc]").last.inner_text())
        check.button("All exercises").click()
    assert len(set(first)) >= 5
    # Looking at a question is not an answer.
    assert check.stored() == before


# A whole review


def every_kind_at_every_step(lesson):
    pool = lesson.some(8, 8, 8)
    return {i: [k % len(GAPS), after(-(k % 3))] for k, i in enumerate(pool)}


@pytest.mark.parametrize("mistake", [None, "first", "last", "all"])
def test_every_kind_at_every_step(review, lesson, mistake):
    """Twenty-four items in several portions: each of a kind and a step is right, or wrong."""
    items = every_kind_at_every_step(lesson)
    check = review(items).start()
    came = set()
    while True:
        before = check.stored()
        log = check.play(plan=dict.fromkeys(items, mistake))
        check.expect_followed(before, log)
        came |= {it["id"] for it in log["askings"]}
        more = check.dialog.get_by_role("button", name=re.compile(r"^Go on with \d+ more$"))
        if not more.count():
            break
        more.click()
    assert came == set(items)
    left = content(check.stored(), TODAY)[0]
    if mistake:
        assert left == {i: [0, after(1)] for i in items}
    else:
        steps = {i: step + 1 for i, (step, _) in items.items() if step < 3}
        assert left == {i: [step, after(GAPS[step])] for i, step in steps.items()}
    check.button("Done for today").click()
    check.expect_told()


@pytest.mark.parametrize("width", [375, 1341, 1440, 1920, 2560])
def test_nothing_leaves_the_window_in_a_review(review, lesson, width):
    # Among them the longest word, the longest form and the longest sentence.
    items = [max(lesson.words, key=len), *lesson.some(3, 2, 2)]
    items.append(max(lesson.forms, key=lambda i: len(lesson.forms[i]["text"])))
    items.append(max(lesson.sentences, key=lambda i: len(lesson.sentences[i].text)))
    check = review(due(items), width=width, height=800).open()
    faults = "() => {" + SEE + "return faults(); }"
    assert check.page.evaluate(faults) == []
    check.begin()
    before = check.stored()
    log = check.play(plan=dict.fromkeys(items, "last"), layout=True)
    check.expect_followed(before, log)
    views = [log["end"]]
    for it in log["askings"]:
        views += [it["first"], *it["wrong"], it["end"]]
    assert [fault for view in views for fault in view["faults"]] == []
    check.button("Done for today").click()
    assert check.page.evaluate(faults) == []


@pytest.mark.parametrize(
    ("size", "wrong"), [(size, wrong) for size in range(1, 5) for wrong in range(1, size + 1)]
)
def test_what_went_wrong_is_asked_again_after_two_others(review, lesson, size, wrong):
    items = lesson.some(size)
    # Which of them come first is left to chance, so all are played with the same ones wrong.
    check = review(due(items, step=2)).start()
    before = check.stored()
    log = check.play(
        plan=dict.fromkeys(items[:wrong], "first"), again=dict.fromkeys(items, "first")
    )
    check.expect_followed(before, log)
    assert len(log["askings"]) == size + wrong
    # A mistake in the repeat does not call for a third time, and changes nothing.
    assert content(check.stored(), TODAY)[1] == size


# A word


def test_every_word_that_can_enter_gets_four_fair_meanings(review, lesson):
    """All words several times, so in several of their verses. Portion after portion on one page."""
    chapters = {c: {w.lemma: w for w in words_to_match(v)} for c, v in lesson.john.items()}
    verses = {
        " ".join(w["text"] for w in v["greek"]): (c, v) for c, vs in lesson.john.items() for v in vs
    }
    stands = {}
    for text, (_, v) in verses.items():
        for w in v["greek"]:
            stands.setdefault(w["lemma"], set()).add(text)
    places, first, unfair = {}, 0, []
    for seed in (1, 2):
        check = review(due(lesson.words), script=seeded(seed)).start()
        left = set(lesson.words)
        while left:
            log = check.play(items=list(lesson.words))
            for it in log["askings"]:
                left.discard(it["id"])
                own = lesson.words[it["id"]]
                chapter, verse = verses[it["verse"]]
                marked = verse["greek"][it["n"]]
                assert marked["lemma"] == own.lemma and it["below"] == [own.lemma]
                assert [bare(m) for m in it["marked"]] == [bare(marked["text"])]
                assert it["options"].count(own.meaning) == 1 and len(it["options"]) == 4
                first += it["options"][0] == own.meaning
                places.setdefault(own.lemma, set()).add(it["verse"])
                # The other three are words of this chapter, and one meaning can belong to several.
                near = chapters[chapter] | {own.lemma: own}
                four = [[w for w in near.values() if w.meaning == m] for m in it["options"]]
                kinds = {m.startswith("to ") for m in it["options"]}
                shared = any(
                    all(clash(a, b) for a in one for b in other)
                    for k, one in enumerate(four)
                    for other in four[k + 1 :]
                )
                if not all(four) or len(kinds) > 1 or shared:
                    unfair.append((own.lemma, it["options"]))
            if left:
                more = check.dialog.get_by_role("button", name=re.compile("^Go on with"))
                more.evaluate("b => b.click()")
    assert unfair == []
    # The own meaning is not always at the same place, nor the word in the same verse.
    assert 0.15 < first / (2 * len(lesson.words)) < 0.35
    often = [lemma for lemma in places if len(stands[lemma]) >= 10]
    assert sum(len(places[lemma]) > 1 for lemma in often) > 0.8 * len(often)


def test_a_word_step_by_step(review, lesson):
    check = review(due([WORD])).start()
    r, own = check.r, lesson.words[WORD]
    expect(check.dialog).to_contain_text("1 of 1")
    check.question(MEANING)
    assert r.in_focus() == MEANING
    expect(check.status).to_have_text("")
    # No help before the answer.
    assert "✓" not in check.dialog.inner_text()
    offered = [
        b for b in check.dialog.get_by_role("button").all_inner_texts() if b != "All exercises"
    ]
    assert len(offered) == 4 and own.meaning in offered
    verse = check.dialog.locator("[lang=grc]").first.text_content().strip()
    [(chapter, number)] = [
        (c, v["verse"])
        for c, vs in lesson.john.items()
        for v in vs
        if " ".join(w["text"] for w in v["greek"]) == verse
    ]
    near = words_to_match(lesson.john[chapter])
    others = [m for m in offered if m != own.meaning]
    for meaning in others:
        check.button(meaning).click()
        said = re.fullmatch(
            r"✗ Incorrect\. That is (\S+)\. Try again\.", check.status.text_content().strip()
        )
        assert said and said[1] in [w.lemma for w in near if w.meaning == meaning]
        expect(check.button(meaning)).to_be_disabled()
        assert r.in_focus() in offered and r.in_focus() != meaning
    assert check.ink("✗|Incorrect") == ["rgb(156, 42, 27)"]
    check.button(own.meaning).click()
    expect(check.dialog).to_contain_text(f"✓ Correct: {own.meaning}")
    expect(check.dialog).to_contain_text(re.compile(rf"John {chapter}:{number}(?!\d)"))
    assert check.ink("✓|Correct") == ["rgb(60, 92, 28)"]
    assert r.in_focus() == GO_ON
    assert f"✓ Correct: {own.meaning}" in check.read_out()
    # Wrong at its first asking: it comes once more, and then the review ends.
    check.button(GO_ON).click()
    expect(check.dialog).to_contain_text("again")
    check.button(own.meaning).click()
    check.button(GO_ON).click()
    expect(check.heading("0 of 1 right the first time")).to_be_visible()
    expect(check.dialog.get_by_text("These come back tomorrow:")).to_be_visible()
    expect(check.dialog.get_by_role("listitem")).to_have_text([re.compile("φῶς.*light")])
    assert r.in_focus() == "Done for today"


def test_a_double_click_answers_one_question(review, lesson):
    check = review(due(lesson.some(2))).start()
    own = [lesson.words[i].meaning for i in lesson.some(2)]
    for n in (1, 2):
        expect(check.dialog).to_contain_text(f"{n} of 2")
        [meaning] = [m for m in own if check.button(m).count()]
        check.button(meaning).dblclick()
        expect(check.dialog).to_contain_text(f"✓ Correct: {meaning}")
        check.button(GO_ON).dblclick()
    expect(check.heading("2 of 2 right the first time")).to_be_visible()
    assert check.content()[1] == 2


def test_the_second_click_does_not_answer_the_next_question(review):
    """The next question about a form has its answers in the same places."""
    check = review(due([FORM])).start()
    check.option("verb").dblclick()
    check.question("Which form of the verb?")
    expect(check.status).to_have_text("")
    expect(check.dialog.locator("button:disabled")).to_have_count(0)
    assert check.content() == ({FORM: [0, after(0)]}, 0)


# A form and a sentence


def test_a_form_is_asked_as_in_take_a_word_apart(review, lesson):
    form = "f:3:16:3"
    check = review(due([form])).start()
    expect(check.dialog).to_contain_text(lesson.text(form))
    log = check.play(plan={form: "all"}, askings=1, end="answered")
    [it] = log["askings"]
    assert it["asked"] == list(lesson.answers(form)["path"])
    assert it["n"] == 2 and it["marked"] == it["below"]
    assert len(it["wrong"]) == 4 - len(lesson.answers(form)["path"]["What is it?"]["allowed"])
    assert all(wrong["said"] == "✗ Incorrect. Try again." for wrong in it["wrong"])
    assert not any(wrong["lost"] for wrong in it["wrong"])
    w = lesson.forms[form]
    assert w["form"] in it["end"]["text"]
    assert f"from {w['lemma']}: {shown_meaning(w['meaning'])}" in it["end"]["text"]
    assert "Next word" not in it["end"]["buttons"] and "See the result" not in it["end"]["buttons"]
    assert check.r.in_focus() == GO_ON


def test_another_reading_of_a_form_is_right_in_a_review_too(review, lesson):
    """A form is taken for what it can be, though not here: the last question is answered so."""

    # With four answers or fewer all of them are offered. Of more, chance leaves some out.
    def another(item):
        (question, last), *_ = reversed(lesson.answers(item)["path"].items())
        others = [a for a in last["allowed"] if a and a != last["right"]]
        return others if len(QUESTIONS[question]) <= 4 else []

    form = next(i for i in lesson.forms if another(i))
    *others, _ = [a["right"] for a in lesson.answers(form)["path"].values()]
    check = review(due([form], step=1)).start()
    for answer in (*others, another(form)[0]):
        check.option(answer).click()
    expect(check.dialog).to_contain_text("fits the form too")
    assert check.content() == ({form: [2, after(7)]}, 1)


def test_a_sentence_is_asked_as_in_find_the_backbone(review, lesson):
    check = review(due([SENTENCE])).start()
    own = lesson.sentences[SENTENCE]
    log = check.play(plan={SENTENCE: "all"})
    first, again = log["askings"]
    assert [w["said"] for w in first["wrong"]] == list(own.reasons.values())
    # Once in a review, and not twice: the repeat of the free exercise stays out of it.
    assert (first["at"], again["at"]) == ("John 3:16 · 1 of 1", "John 3:16 · again")
    for it in (first, again):
        assert "The sentence at a glance" in it["end"]["text"]
        assert it["end"]["buttons"] == ["All exercises", GO_ON, "Back to the text"]
        assert "✓ Correct" in it["end"]["heard"]
    assert log["end"]["heads"][1] == "0 of 1 right the first time"


def test_a_sentence_is_answered_before_its_open_question_is_explained(review):
    # What is said after the last right answer asks nothing, so leaving there loses nothing.
    item = "s:3:19:1"
    check = review(due([item], step=1)).start()
    before = check.stored()
    for name in ("ἐστιν", "ἦν"):
        check.button(name).click()
    check.question("What does ὅτι bring in?")
    assert check.stored() == before
    check.button("Reason: why?").click()
    expect(check.dialog).to_contain_text("It is an open question")
    answered = check.stored()
    assert check.content() == ({item: [2, after(7)]}, 1)
    assert check.disc() == ENTRY
    check.button(GO_ON).click()
    expect(check.heading("The sentence at a glance")).to_be_visible()
    check.button(GO_ON).click()
    expect(check.heading("1 of 1 right the first time")).to_be_visible()
    assert check.stored() == answered


# The end


@pytest.mark.parametrize(
    ("counts", "said"),
    [
        (
            (2, 0, 0),
            "2 words right four times in a row, the last time after three weeks. You know them",
        ),
        (
            (0, 1, 0),
            "1 form right four times in a row, the last time after three weeks. You know it",
        ),
        ((1, 0, 2), "1 word and 2 sentences right four times in a row"),
    ],
)
def test_what_is_known_leaves_the_record(review, lesson, counts, said):
    items = lesson.some(*counts)
    check = review(due(items, step=3, days=2)).start()
    before = check.stored()
    log = check.play()
    check.expect_followed(before, log)
    assert said in log["end"]["text"]
    assert ": no more reviews." in log["end"]["text"]
    assert "come back" not in log["end"]["text"]
    assert check.content() == ({}, sum(counts))
    check.button("Done for today").click()
    assert check.section() == "Done for today."


@pytest.mark.parametrize(
    ("later", "known", "wrong", "said"),
    [
        (1, 0, 0, "It comes back later, after a longer break."),
        (2, 0, 0, "They come back later: each time after a longer break."),
        (1, 0, 1, "The other one comes back later, after a longer break."),
        (2, 0, 1, "The others come back later: each time after a longer break."),
        # Those that are known do not come back, and are not counted.
        (1, 2, 0, "It comes back later, after a longer break."),
        (1, 2, 1, "The other one comes back later, after a longer break."),
        (0, 1, 1, None),
        (0, 0, 2, None),
    ],
)
def test_the_end_says_what_comes_back_later(review, lesson, later, known, wrong, said):
    items = lesson.some(later + known + wrong)
    steps = [1] * later + [3] * known + [0] * wrong
    check = review({i: [step, after(0)] for i, step in zip(items, steps, strict=True)}).start()
    before = check.stored()
    log = check.play(plan=dict.fromkeys(items[later + known :], "first"))
    check.expect_followed(before, log)
    assert coming_back(log["end"]["text"]) == ([said] if said else [])


def test_what_is_gone_by_the_end_does_not_come_back(review, lesson):
    # A file opened in another tab takes away what was right here a moment ago.
    items = lesson.some(3)
    check = review(due(items, step=1)).start()
    first = check.play(askings=1, end="answered")["askings"][0]["id"]
    left = {i: x for i, x in check.content()[0].items() if i != first}
    check.write(left, [after(0), 1])
    check.button(GO_ON).click()
    end = check.play(items=items)["end"]
    assert end["heads"][1] == "3 of 3 right the first time"
    assert coming_back(end["text"]) == come_back(2)
    assert "right four times" not in end["text"]


def test_going_on_after_the_day_is_done(review, lesson):
    items = lesson.some(14, 8, 2)
    check = review(due(items, step=1)).start()
    for size, more in ((10, 10), (10, 4), (4, None)):
        before = check.stored()
        log = check.play()
        check.expect_followed(before, log)
        assert len(log["askings"]) == size
        # Beyond the ten of a day nothing is asked for.
        assert check.disc() == ENTRY
        if more:
            check.button(f"Go on with {more} more").click()
            expect(check.dialog).to_contain_text(f"1 of {more}")
    check.button("Done for today").click()
    expect(check.heading(ENTRY)).to_be_visible()
    assert check.section() == "Done for today. In 7 days: 14 words, 8 forms and 2 sentences."


@pytest.mark.parametrize("width", [375, 1440])
def test_no_gap_stands_before_the_full_stop_after_a_button(review, lesson, width):
    check = review(due(lesson.some(4)), [after(0), 10], width=width).open()
    gap, below = check.button("go over them now").evaluate("""b => {
      const end = node => {
        const range = document.createRange();
        range.setStart(node, node.length - 1);
        range.setEnd(node, node.length);
        return range.getBoundingClientRect();
      };
      const last = end(b.lastChild), stop = document.createRange();
      stop.setStart(b.nextSibling, 0);
      stop.setEnd(b.nextSibling, 1);
      const dot = stop.getBoundingClientRect();
      return [dot.left - last.right, Math.abs(dot.bottom - last.bottom)];
    }""")
    assert abs(gap) < 0.5
    assert below < 3


def test_going_over_the_others_from_the_choices(review, lesson):
    check = review(due(lesson.some(11, 1))).start()
    check.play()
    check.button("Done for today").click()
    assert check.section() == (
        "Done for today. 2 others can wait until tomorrow, or go over them now."
    )
    check.button("go over them now").click()
    expect(check.heading(REVIEW)).to_be_visible()
    before = check.stored()
    check.expect_followed(before, check.play())


# The chapter behind the review


@pytest.mark.parametrize("item", [WORD, FORM, SENTENCE])
def test_the_open_chapter_stays_open_behind_a_review(review, lesson, john, item):
    check = review(due([item]), address="#6:20")
    r = check.r
    # Where the header is, and with it the way in; the address still names the verse.
    r.page.evaluate("scrollTo(0, 0)")
    where = "[location.href, document.title, Math.round(scrollY), history.length]"
    before = r.page.evaluate(where), r.texts("gr"), r.fields(), r.lit()

    def expect_nothing_moved():
        r.expect_chapter(6, 71)
        assert (r.page.evaluate(where), r.texts("gr"), r.fields(), r.lit()) == before

    for step in ("asked", "wrong", "answered", "end"):
        check.start()
        if step != "asked":
            plan = {item: "first"} if step == "wrong" else {}
            only = {} if step == "end" else {"askings": 1, "end": step}
            check.play(items=[item], plan=plan, **only)
        expect_nothing_moved()
        check.page.keyboard.press("Escape")
        check.expect_closed()
        expect_nothing_moved()
        expect(
            r.page.locator("header").get_by_role("button", name=re.compile(ENTRY))
        ).to_be_focused()
        check.write(due([item]))
    # What is typed now belongs to the chapter that is seen.
    r.field(3).fill("po powtórce")
    assert r.record(6)["mine"][2] == "po powtórce"
    assert "tripla-john-3" not in r.storage()
    # And so do the other exercises.
    check.open(PAIRS)
    assert set(check.cards()[0]) == {w.lemma for w in next_round(words_to_match(john[6]))}
    check.button("All exercises").click()
    expect(check.heading("Words from John 6")).to_be_visible()
    check.choice(BACKBONE).click()
    expect(check.dialog).to_contain_text(re.compile(r"John 6:\d+ · 1 of 5"))


@pytest.mark.parametrize("item", [FORM, SENTENCE])
def test_another_tab_saves_chapters_while_an_item_of_one_is_asked(review, item):
    check = review(due([item]))
    other = check.r.tab().open("#6")
    check.start()
    other.field(2).fill("z drugiej karty")
    expect(check.r.field(2)).to_have_value("z drugiej karty")
    other.go("#3")
    other.expect_chapter(3)
    other.field(1).fill("rozdział trzeci")
    # Heard after the save above, so the page has seen both.
    other.go("#6")
    other.expect_chapter(6)
    other.field(4).fill("i jeszcze")
    expect(check.r.field(4)).to_have_value("i jeszcze")
    assert check.r.fields()[0] == ""
    check.play()
    check.page.keyboard.press("Escape")
    check.r.field(5).fill("stąd")
    assert check.r.tab().open("#6").fields()[:5] == ["", "z drugiej karty", "", "i jeszcze", "stąd"]
    assert check.r.tab().open("#3").fields()[:2] == ["rozdział trzeci", ""]


@pytest.mark.parametrize("item", [FORM, SENTENCE])
@pytest.mark.parametrize("address", ["#6", "#3"])
def test_a_place_at_the_end_leads_to_its_verse_in_any_chapter(review, item, address):
    check = review(due([item]), address=address).start()
    check.play(plan={item: "first"})
    check.link("John 3:16").focus()
    check.page.keyboard.press("Enter")
    check.expect_closed()
    r = check.r
    r.expect_chapter(3, 36)
    r.frames()
    assert r.page.evaluate("location.hash") == "#3:16"
    assert 0 <= r.box(r.cell("gr", 16))["y"] <= 100
    expect(r.greek(16, 1)).to_be_focused()
    assert r.lit() == []
    check.open()
    expect(check.heading("Words from John 3")).to_be_visible()


# Leaving midway


@pytest.mark.parametrize("left", ["later", "nothing"])
@pytest.mark.parametrize("way", [REVIEW, "go over them now", "Go on with 2 more"])
def test_a_review_that_another_tab_has_just_finished(review, lesson, way, left):
    # The page does not hear of it, as when both happen at the same moment.
    deaf = "addEventListener('storage', event => event.stopImmediatePropagation(), true);"
    items = lesson.some(12 if way.startswith("Go on") else 2)
    done = 10 if way.startswith("go over") else 0
    check = review(due(items), [after(0), done], script=deaf + seeded(1)).open()
    if way.startswith("Go on"):
        check.begin()
        check.play()
    offered = check.dialog.get_by_role("button", name=re.compile(f"^{way}"))
    expect(offered).to_be_visible()
    new = {i: [1, after(3)] for i in items} if left == "later" else {}
    record = json.dumps({"items": new, "today": [after(0), 12]})
    other = check.r.tab().open("#1")
    other.page.evaluate("([k, v]) => localStorage.setItem(k, v)", [KEY, record])
    offered.click()
    expect(check.heading(ENTRY)).to_be_visible()
    expect(check.dialog).not_to_contain_text("0 of 0")
    assert check.section() == lesson.section(record, check.day)
    assert check.stored() == record
    # The header follows as soon as the page is seen again.
    check.look_again()
    assert check.disc() == ENTRY
    assert check.page.evaluate("() => {" + SEE + "return faults(); }") == []
    check.choice(PAIRS).click()
    expect(check.heading(PAIRS)).to_be_visible()


@pytest.mark.parametrize("way", ["Escape", "All exercises", "another chapter"])
@pytest.mark.parametrize("moment", ["asked", "wrong", "answered"])
def test_leaving_midway_keeps_what_was_answered(review, lesson, moment, way):
    items = lesson.some(6, 4, 3)
    check = review(due(items), address="#6")
    check.r.go("#8")
    check.r.expect_chapter(8)
    check.start()
    before = check.stored()
    wrong = dict.fromkeys(items[::2], "first")
    # Three answered, and the fourth left as the moment says.
    log = check.play(plan=wrong, askings=3)
    if moment != "asked":
        plan = dict.fromkeys(items, "last" if moment == "wrong" else None)
        more = check.play(plan=plan, askings=1, end=moment)
        log["askings"] += more["askings"]
    check.expect_followed(before, log)
    kept = check.stored()
    if way == "another chapter":
        check.page.go_back()
        check.r.expect_chapter(6)
        check.expect_closed()
    elif way == "Escape":
        check.page.keyboard.press("Escape")
        check.expect_closed()
    else:
        check.button(way).click()
        expect(check.heading(ENTRY)).to_be_visible()
        check.button("Back to the text").click()
    assert check.stored() == kept
    assert check.disc() == lesson.disc(kept, TODAY)
    # Also after the page was closed: the rest of today, and no repeat of what went wrong.
    check.r.open("#6")
    check.start()
    new = lesson.portion(kept, TODAY)
    expect(check.dialog).to_contain_text(f"1 of {len(new)}")
    check.expect_followed(kept, check.play())


def test_the_glance_leads_back_to_the_text(review):
    check = review(due([SENTENCE])).start()
    check.play(askings=1, end="answered")
    check.button("Back to the text").click()
    check.expect_closed()
    check.r.expect_chapter(6, 71)
    assert check.content() == ({SENTENCE: [1, after(3)]}, 1)


def test_a_review_does_not_run_into_the_exercises(review, lesson):
    """After a review is left, a mistake in an exercise is free practice again."""
    check = review(due(lesson.some(3))).start()
    check.play(askings=1, end="answered")
    check.button("All exercises").click()
    check.choice(APART).click()
    expect(check.heading(APART)).to_be_visible()
    expect(check.dialog).to_contain_text("1 of 5")
    count = check.content()[1]
    check.take_apart(1)
    assert "right at the first try" in check.dialog.inner_text()
    assert check.content()[1] == count == 1
    assert len(held(check.stored())["items"]) > 3
