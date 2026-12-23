"""The record of the daily review: what enters it and when, what damage and a failing storage do to
it, two tabs, and the calendar."""

import json
import random
import re
from datetime import date, timedelta

import pytest
from hypothesis import event, example, given, settings
from hypothesis import strategies as st
from playwright.sync_api import expect

from backbone_player import BACKBONE, play
from exercises import APART, ENTRY, KEY, PAIRS, seeded
from grammar import letters, words_to_match
from reader import PLACE, SAVED, Reader
from review import (
    GAPS,
    NEXT_ROUND,
    NOTHING,
    TODAY,
    TOMORROW,
    ZONE,
    Review,
    after,
    come_back,
    coming_back,
    content,
    held,
    number_on_disc,
    reviewed,
    slipped,
)
from test_saved import expect_notice, faulty, key, set_fault

FRESH = [0, after(1)]
FORM = "f:3:16:3"


def due(items, step=0, days=0):
    return {i: [step, after(-days)] for i in items}


def form_here(check, chapter):
    """The id of the form that "Take a word apart" shows, and the ids it can have as well."""
    verse, marked = (e.text_content() for e in check.dialog.locator("[lang=grc]").all()[:2])
    n = check.dialog.locator("[lang=grc]").first.evaluate("""verse => {
      const range = document.createRange();
      range.selectNodeContents(verse);
      range.setEndBefore(verse.children[0]);
      return range.toString().trimStart().split(/\\s/).length;
    }""")
    ids = [i for i in check.lesson.forms if i.startswith(f"f:{chapter}:") and i.endswith(f":{n}")]
    [item] = [i for i in ids if check.lesson.text(i) == " ".join(verse.split())]
    assert letters(check.lesson.forms[item]["text"]) == letters(marked)
    return item


def slip_in_pairs(check, lesson, chapter=6):
    """Joins the first Greek word with a meaning that is not its own; returns the id."""
    greek, meanings = check.cards()
    item = f"w:{greek[0]}"
    wrong = [m for m in meanings if m != lesson.words[item].meaning]
    # From the side of the meanings, where the Greek word is the second to be chosen.
    check.card(wrong[0]).click()
    check.card(greek[0]).click()
    expect(check.status).to_contain_text("✗ Incorrect.")
    return item


def slip_apart(check, lesson, chapter=6):
    """A wrong part of speech for the form that is shown; returns its id."""
    item = form_here(check, chapter)
    allowed = lesson.answers(item)["path"]["What is it?"]["allowed"]
    wrong = next(a for a in ("noun", "verb", "adjective", "pronoun") if a not in allowed)
    check.option(wrong).click()
    expect(check.status).to_contain_text("✗ Incorrect.")
    return item


def slip_in_backbone(check, lesson, chapter=6):
    place = re.search(r"John \d+:\d+(?= · )", check.dialog.inner_text())[0]
    text = " ".join(check.dialog.locator("[lang=grc]").first.text_content().split())
    [item] = [i for i, s in lesson.sentences.items() if (s.place, s.text) == (place, text)]
    wrong = next(iter(lesson.sentences[item].reasons))
    check.dialog.locator("[lang=grc] button").nth(wrong).click()
    expect(check.status).to_contain_text("✗ Incorrect.")
    return item


SLIPS = {PAIRS: slip_in_pairs, APART: slip_apart, BACKBONE: slip_in_backbone}


# What enters


@pytest.mark.parametrize("exercise", SLIPS)
def test_a_first_wrong_answer_is_kept_at_once(review, lesson, exercise):
    check = review().open(exercise)
    assert check.stored() is None
    item = SLIPS[exercise](check, lesson)
    assert check.content() == ({item: FRESH}, 0)
    # Nothing is asked for on the same day, and the next one is told.
    assert check.disc() == ENTRY
    kind = {"w": "word", "f": "form", "s": "sentence"}[item[0]]
    check.button("All exercises").click()
    assert check.section() == f"Nothing to review today. Tomorrow: 1 {kind}."
    check.r.open("#6")
    check.set_time(TODAY + timedelta(1)).look_again()
    assert check.disc() == f"{ENTRY} (1 to review today)"


@pytest.mark.parametrize("exercise", SLIPS)
@pytest.mark.parametrize("step", range(4))
def test_a_wrong_answer_in_an_exercise_puts_an_item_back(review, lesson, exercise, step):
    check = review().open(exercise)
    item = SLIPS[exercise](check, lesson)
    # The same shuffle again, with the item on its way at this step, or due today.
    for when in (after(GAPS[step]), after(0)):
        check.r.seed(
            {KEY: {"items": {"w:νύξ": [1, after(2)], item: [step, when]}, "today": [after(0), 4]}}
        )
        check.r.open("#6")
        check.open(exercise)
        assert SLIPS[exercise](check, lesson) == item
        # Free practice is no review: the count of the day stays.
        assert check.content() == ({"w:νύξ": [1, after(2)], item: FRESH}, 4)


def test_right_answers_in_the_exercises_change_nothing(review, lesson, john):
    pool = [i for i in lesson.known if i.startswith(("f:6:", "s:6:"))]
    items = due([f"w:{w.lemma}" for w in words_to_match(john[6])] + pool, step=1)
    check = review(items)
    before = check.stored()
    check.match(words_to_match(john[6]), 3)
    prefer = {}
    for i in pool:
        if i[0] == "f":
            own = lesson.answers(i)["path"]
            prefer.setdefault(letters(lesson.forms[i]["text"]), [a["right"] for a in own.values()])
    log = check.take_apart(2, prefer=prefer)
    wrong = [w for r in log for w in r["words"] if any(q["wrong"] for q in w["questions"])]
    play(check, {s.id: s for i, s in lesson.sentences.items() if i.startswith("s:6:")}, 1)
    if not wrong:
        assert check.r.writes() == []
    now, was = content(check.stored(), TODAY), content(before, TODAY)
    slips = {letters(w["marked"][0]) for w in wrong}
    assert now[1] == was[1]
    assert {letters(lesson.forms[i]["text"]) for i in now[0] if now[0][i] != was[0][i]} == slips


def test_a_round_of_pairs_says_when_its_words_come_back(review, lesson, john):
    words = words_to_match(john[6])
    check = review()
    [end] = check.match(words, 1, misses=["ἔρχομαι", "πατήρ"])
    came = [g for g in ("ἔρχομαι", "πατήρ") if g in end["greek"]]
    assert came
    assert NEXT_ROUND in end["text"]
    assert check.content() == ({f"w:{g}": FRESH for g in came}, 0)
    [clean] = check.match(words, 1)
    assert "come back" not in clean["text"]


def test_words_taken_apart_say_when_they_come_back(review, lesson):
    check = review()
    items = {}
    for r in check.take_apart(4):
        missed = [w for w in r["words"] if any(q["wrong"] for q in w["questions"])]
        assert missed and TOMORROW in r["text"] and "Worth another look" not in r["text"]
        assert len(r["rows"]) == len(missed)
        for w in missed:
            [item] = [
                i
                for i in lesson.forms
                if i.startswith("f:6:")
                and i.endswith(f":{w['n'] + 1}")
                and lesson.text(i) == w["verse"]
            ]
            items[item] = FRESH
    assert check.content() == (items, 0)


def test_sentences_say_when_they_come_back(review, lesson):
    own = {s.id: s for i, s in lesson.sentences.items() if i.startswith("s:6:")}
    check = review()
    for how in ({"words": "one"}, {"kinds": "one", "again": True}):
        check.r.seed({}).open("#6")
        [r] = play(check, own, 1, **how)
        missed = {
            f"s:{it['id']}"
            for it in r["came"]
            if it["verbs"]
            and not it["back"]
            and (it["missed"] or any(v["missed"] for v in it["links"]))
        }
        assert missed
        assert TOMORROW in r["end"]["text"] and "Worth another look" not in r["end"]["text"]
        assert check.content() == (dict.fromkeys(missed, FRESH), 0)


def test_forms_with_the_same_letters_are_one_item(review, lesson):
    """λέγει stands in most chapters. Known by its place in one, it is not entered from another."""
    like = lesson.forms_like("λέγει")
    old = next(i for i in like if i.startswith("f:1:"))
    assert any(i.startswith("f:6:") for i in like)
    check = review({old: [2, after(5)]})
    check.take_apart(60, stop=letters("λέγει"), prefer={})
    items, _ = check.content()
    assert items[old] == [2, after(5)]
    allowed = lesson.answers(old)["path"]["What is it?"]["allowed"]
    check.option("noun" if "noun" not in allowed else "pronoun").click()
    expect(check.status).to_contain_text("✗ Incorrect.")
    now, _ = check.content()
    assert now == items | {old: FRESH}
    assert [i for i in now if i in like] == [old]


# A record that is not sound


BAD = {
    "a step below": [-1, after(0)],
    "a step above": [4, after(0)],
    "half a step": [1.5, after(0)],
    "a step as text": ["1", after(0)],
    "no step": [None, after(0)],
    "no such day": [0, "2026-02-30"],
    "no such month": [0, "2026-13-01"],
    "a short day": [0, "2026-1-5"],
    "a day with a time": [0, "2026-12-01T00:00:00Z"],
    "a day as a number": [0, 20261201],
    "no day": [0],
    "nothing": None,
    "a text": "0,2026-12-01",
    "an object": {"0": 0, "1": "2026-12-01"},
}


@pytest.mark.parametrize("bad", BAD)
def test_an_item_that_is_not_sound_is_passed_over(review, lesson, bad):
    items = {FORM: BAD[bad], "w:φῶς": [0, after(0)], "w:ζωή": [1, after(1)]}
    check = review(items)
    assert check.disc() == f"{ENTRY} (1 to review today)"
    check.start()
    before = check.stored()
    check.expect_followed(before, check.play())
    check.button("Done for today").click()
    assert check.section() == "Done for today. Tomorrow: 1 word."


UNKNOWN = [
    "w:Ἰησοῦς",  # a name
    "w:καί",  # no exercise asks about it
    "w:λόγχος",
    "w:",
    "w:constructor",
    "f:3:16:1",  # οὕτως has no endings
    "f:3:16:99",
    "f:3:99:1",
    "f:22:1:1",
    "f:0:1:1",
    "f:3:16",
    "s:3:16:2",  # no sentence begins there
    "s:1:16:1",  # it has no main verb
    "s:22:1:1",
    "x:3:16:1",
    "φῶς",
    "",
    "constructor",
]


def test_an_unknown_id_is_not_seen_but_stays(review, lesson):
    left_out = next(
        f"f:{c}:{v['verse']}:{n}"
        for c, vs in lesson.john.items()
        for v in vs
        for n, w in enumerate(v["greek"], 1)
        if w["lemma"] == "φίλος"
    )
    strange = [*UNKNOWN, left_out]
    assert not set(strange) & lesson.known
    kept = {i: [k % 4, after(-3 if k % 2 else 1)] for k, i in enumerate(strange)}
    check = review(kept)
    assert check.disc() == ENTRY
    check.open()
    assert check.section() == NOTHING
    # A mistake beside them, and a review of it on the next day.
    check.choice(PAIRS).click()
    item = slip_in_pairs(check, lesson)
    assert check.content()[0] == kept | {item: FRESH}
    check.page.keyboard.press("Escape")
    check.set_time(TODAY + timedelta(1)).look_again()
    assert check.disc() == f"{ENTRY} (1 to review today)"
    check.start()
    before = check.stored()
    check.expect_followed(before, check.play())
    assert {i: x for i, x in check.content()[0].items() if i != item} == kept


@pytest.mark.parametrize("step", range(4))
def test_a_day_too_far_ahead_counts_as_today(review, step):
    """A clock was wrong for a while. Without this the item would come back in years."""
    gap = GAPS[step]
    check = review({"w:φῶς": [step, after(gap)], "w:ζωή": [step, after(gap + 1)]})
    assert check.disc() == f"{ENTRY} (1 to review today)"
    check.start()
    check.play()
    items, count = check.content()
    assert items["w:φῶς"] == [step, after(gap)]
    assert items.get("w:ζωή") == (None if step == 3 else [step + 1, after(GAPS[step + 1])])
    assert count == 1


def test_a_day_too_far_ahead_keeps_its_place_among_those_of_today(review, lesson):
    """Of eleven words of the same day the one that comes last in the record has to wait."""
    first, *others = lesson.some(11)
    check = review({first: [0, "2030-01-01"], **due(others)}).start()
    came = {it["id"] for it in check.play()["askings"]}
    assert came == {first, *others[:-1]}


@pytest.mark.parametrize(
    "today",
    [
        [after(-1), 10],
        [after(1), 10],
        None,
        [],
        "x",
        [after(0)],
        [after(0), "10"],
        [after(0), None],
        [after(0), -4],
        10,
    ],
)
def test_a_count_of_another_day_or_none_at_all_is_no_count(review, lesson, today):
    record = {"items": due(lesson.some(12))} | ({"today": today} if today is not None else {})
    check = review()
    check.r.seed({KEY: record}).open("#6")
    assert check.disc() == f"{ENTRY} (10 to review today)"
    check.start()
    check.play(askings=1, end="answered")
    assert held(check.stored())["today"] == [after(0), 1]


@pytest.mark.parametrize(
    "stored",
    ["", "{", "null", "[]", "5", '"text"', "{}", '{"items":[]}', '{"items":null}', '{"items":7}'],
)
def test_a_malformed_record_does_not_stop_the_practice(review, lesson, stored):
    check = review()
    check.r.seed({KEY: stored}).open("#6")
    assert check.disc() == ENTRY
    check.open()
    assert check.section() == NOTHING
    check.choice(PAIRS).click()
    item = slip_in_pairs(check, lesson)
    assert check.content() == ({item: FRESH}, 0)


@pytest.mark.fuzz
def test_whatever_is_sound_in_a_record_is_used(browser, lesson):
    """Records with damage in any place: the page and the model pick the same items."""
    known = lesson.some(9, 6, 5)
    junk = st.sampled_from([None, True, -1, 0, 1.5, 4, 0.5, "", "0", [], {}, [0], "__proto__"])
    days = st.integers(-30, 30).map(after) | st.sampled_from(
        [
            "2026-02-29",
            "2028-02-29",
            "2026-00-10",
            "2026-12-32",
            "0000-00-00",
            "9999-12-31",
            " 2026-12-01",
            "2026-12-1",
        ]
    )
    # Mostly sound, so that a record with something wrong still has something to review.
    value = st.tuples(st.integers(0, 3), days).map(list)
    value = st.one_of(
        value, value, value, st.lists(st.integers(-1, 5) | days | junk, max_size=3), junk
    )
    ids = st.one_of(*[st.sampled_from(known)] * 4, st.sampled_from(UNKNOWN))
    items = st.dictionaries(ids, value, max_size=18)
    today = st.tuples(days | st.just(after(0)), st.integers(0, 14) | junk).map(list) | junk
    records = st.fixed_dictionaries(
        {"items": st.one_of(items, items, items, junk)}, optional={"today": today, "more": junk}
    )
    r = Reader(browser, script=seeded(1), zone=ZONE)
    check = Review(r, lesson).set_time()

    @settings(max_examples=80, deadline=None)
    @given(record=records)
    @example(record={"items": {"w:φῶς": [True, after(0)]}, "today": [after(0), 1]})
    def judge(record):
        r.errors.clear()
        r.seed({KEY: record}).open("#6")
        before = check.stored()
        assert check.disc() == lesson.disc(before, TODAY)
        assert r.writes() == []
        check.open()
        check.expect_told()
        portion = lesson.portion(before, TODAY)
        event(f"a portion of {min(len(portion), 3)} or more")
        if portion:
            check.begin()
            log = check.play(items=known, askings=2, plan=dict.fromkeys(known[::2], "first"))
            check.expect_followed(before, log)
        assert r.errors == []

    try:
        judge()
    finally:
        r.context.close()


# A storage that fails


@pytest.mark.parametrize("fault", ["getItem", "setItem", "both"])
def test_a_review_goes_on_without_the_storage_and_is_stored_later(review, lesson, fault):
    items = lesson.some(3, 2, 1)
    check = review(due(items), script=faulty() + seeded(1)).start()
    before = check.stored()
    set_fault(check.r, fault)
    for n in range(1, 6):
        play_blind(check, items, askings=1)
        expect(check.dialog).to_contain_text(f"{n + 1} of 6")
        assert number_on_disc(check) == str(6 - n)
    assert check.stored() == before
    set_fault(check.r, None)
    play_blind(check, items)
    expect(check.heading("6 of 6 right the first time")).to_be_visible()
    assert check.content() == ({i: [1, after(3)] for i in items}, 6)
    # It is practice and not the reader's text: no notice.
    expect_notice(check.r)


def play_blind(check, items, **plan):
    """Plays without a look at the record, which would meet the fault, or be counted."""
    return check.play(items=items, key=None, **plan)


def test_the_page_opens_and_practises_without_any_storage(review, lesson):
    check = review(script=faulty("both") + seeded(1))
    assert check.disc() == ENTRY
    check.open()
    assert check.section() == NOTHING
    check.choice(PAIRS).click()
    first = slip_in_pairs(check, lesson)
    check.button("All exercises").click()
    # Kept in the page.
    assert check.section() == "Nothing to review today. Tomorrow: 1 word."
    check.choice(BACKBONE).click()
    set_fault(check.r, None)
    second = slip_in_backbone(check, lesson)
    assert check.content() == ({first: FRESH, second: FRESH}, 0)


def test_a_record_out_of_reach_at_the_opening_is_not_written_over(review, lesson):
    items = due(lesson.some(4), step=2)
    check = review(items, [after(0), 3], script=faulty("getItem") + seeded(1)).open(PAIRS)
    first = slip_in_pairs(check, lesson)
    set_fault(check.r, None)
    assert check.content() == (items, 3)
    check.button("All exercises").click()
    check.choice(BACKBONE).click()
    second = slip_in_backbone(check, lesson)
    assert check.content() == (items | {first: FRESH, second: FRESH}, 3)


@pytest.mark.parametrize("method", ["getItem", "setItem"])
@pytest.mark.parametrize("on", [False, True], ids=["once", "from then on"])
def test_no_fault_at_any_moment_loses_an_answer(review, lesson, method, on):
    """The same review over and over, with the first, the second... call failing."""
    items = due(lesson.some(2, 1, 1), step=1)
    wrong = [list(items)[0], list(items)[3]]
    expected = {i: FRESH if i in wrong else [2, after(7)] for i in items}
    for nth in range(1, 60):
        check = review(items, script=faulty() + seeded(1))
        r = check.r
        r.page.evaluate(
            """([method, nth, on]) => {
          window.failing = [method, calls[method] + nth, on];
        }""",
            [method, nth, on],
        )
        check.start()
        play_blind(check, list(items), plan=dict.fromkeys(wrong, "first"))
        expect(check.heading("2 of 4 right the first time")).to_be_visible()
        calls = r.page.evaluate("method => [calls[method], window.failing[1]]", method)
        r.page.evaluate("window.failing = []")
        # One more change, and all that was kept in the page is stored with it.
        check.button("All exercises").click()
        check.choice(PAIRS).click()
        last = slip_in_pairs(check, lesson)
        assert last not in items
        assert check.content() == (expected | {last: FRESH}, 4), nth
        r.context.close()
        if calls[0] < calls[1]:
            break
    assert 3 < nth < 59


def test_a_read_refused_while_the_page_opens_loses_nothing(review, lesson):
    """The first, the second... read of a session fails, from the opening of the page on."""
    kept = due(lesson.some(2), step=1)
    chapters = {key(n): {"open": [], "mine": [f"dawny {n}"]} for n in (1, 6)}
    beside = chapters | {PLACE: "6:44", SAVED: after(-3)}
    for nth in range(1, 60):
        script = faulty(nth=("getItem", nth)) + seeded(1)
        check = review(kept, beside=beside, address="", script=script)
        r = check.r
        calls = r.page.evaluate("calls.getItem")
        # Without the place that was kept, the page opens as it does the first time.
        chapter = 6 if r.page.title() == "Tripla: John 6" else 1
        r.expect_chapter(chapter)
        r.field(2).fill("nowy")
        assert r.fields()[1] == "nowy"
        # An unread record is not known to hold anything to review.
        if check.disc() != ENTRY:
            check.start()
            play_blind(check, list(kept))
        else:
            check.open()
        check.page.keyboard.press("Escape")
        r.page.evaluate("window.failing = []")
        r.field(3).fill("trzeci")
        for n in (1, 6):
            mine = r.record(n)["mine"]
            assert mine[0] == f"dawny {n}", (nth, n)
            assert n != chapter or mine[1:3] == ["nowy", "trzeci"], nth
        done = {i: [2, after(7)] for i in kept}
        assert check.content() in ((kept, 0), (done, 2)), nth
        assert r.errors == [], nth
        r.context.close()
        if calls < nth:
            break
    assert 3 < nth < 59
    assert (chapter, check.day) == (6, TODAY)


# Two tabs


def test_two_tabs_do_not_undo_each_other(review, lesson):
    items = lesson.some(4, 2, 2)
    here = review(due(items, step=1))
    there = beside(here)
    here.start()
    there.start()
    done, count = {}, 0
    for n in range(8):
        check = (here, there)[n % 2]
        before = check.stored()
        plan = {} if n % 4 < 2 else dict.fromkeys(items, "first")
        log = check.play(plan=plan, askings=1, end="answered")
        [it] = log["askings"]
        if it["at"].endswith("again"):
            now = content(before, TODAY)
        else:
            now = reviewed(lesson, before, it["id"], not it["wrong"], TODAY)
        assert check.content() == now
        # The other tab hears of it.
        (there, here)[n % 2].expect_disc(check.stored())
        check.button("Go on").click()
        done[it["id"]] = True
        count = now[1]
    assert count == len(done)


def beside(check, address="#6"):
    """The same reader in a second tab."""
    return Review(check.r.tab().open(address), check.lesson, str(check.zone)).set_time(check.day)


@pytest.mark.parametrize("how", [None, "first"])
@pytest.mark.parametrize("known", [False, True])
@pytest.mark.parametrize("item", ["w:φῶς", FORM, "s:3:16:1"])
def test_an_item_that_another_tab_has_answered(review, item, how, known):
    """A right answer changes nothing; a wrong one is as in free practice, without the count."""
    here = review(due([item], step=3 if known else 1))
    there = beside(here)
    here.start()
    there.start()
    there.play()
    answered = {} if known else {item: [2, after(7)]}
    assert here.content() == (answered, 1)
    log = here.play(items=[item], plan={item: how})
    assert here.content() == ({item: FRESH} if how else answered, 1)
    # It was the other tab where it was right for the fourth time.
    assert "right four times" not in log["end"]["text"]
    assert coming_back(log["end"]["text"]) == come_back(int(not how and not known))
    assert log["end"]["heads"][1] == f"{0 if how else 1} of 1 right the first time"


@pytest.mark.parametrize("step", [1, 3])
def test_only_what_was_right_here_for_the_fourth_time_is_called_known(review, lesson, step):
    """Two items on the last step or before it are asked; another tab takes the second away while
    the first is asked: by a file that it opens, or because it was right there."""
    items = lesson.some(2)
    here = review(due(items, step=step)).start()
    first = here.play(items=items, askings=1, end="answered")["askings"][0]["id"]
    [gone] = [i for i in items if i != first]
    kept = {i: x for i, x in here.content()[0].items() if i != gone}
    here.write(kept, [after(0), 2])
    here.button("Go on").click()
    end = here.play(items=items)["end"]
    assert end["heads"][1] == "2 of 2 right the first time"
    assert here.content() == (kept, 2)
    known = "1 word right four times in a row, the last time after three weeks. You know it"
    assert (known in end["text"]) == (step == 3)
    assert ("right four times" in end["text"]) == (step == 3)
    assert coming_back(end["text"]) == come_back(int(step == 1))


def test_an_item_put_off_elsewhere_comes_back_and_is_not_known(review):
    # On the last step still, but not due any more: this answer is not the fourth.
    here = review({"w:φῶς": [3, after(0)]}).start()
    here.write({"w:φῶς": [3, after(20)]})
    end = here.play(items=["w:φῶς"])["end"]
    assert here.content() == ({"w:φῶς": [3, after(20)]}, 0)
    assert "right four times" not in end["text"]
    assert coming_back(end["text"]) == come_back(1)


@pytest.mark.parametrize("fault", ["getItem", "setItem"])
def test_what_is_known_is_said_without_the_storage_too(review, lesson, fault):
    [known, later] = items = lesson.some(2)
    record = {known: [3, after(0)], later: [1, after(0)]}
    check = review(record, script=faulty() + seeded(1)).start()
    set_fault(check.r, fault)
    end = play_blind(check, items)["end"]
    assert "1 word right four times in a row" in end["text"]
    assert coming_back(end["text"]) == come_back(1)


def test_what_waits_for_the_storage_is_added_to_the_work_of_another_tab(review, lesson):
    items = due(lesson.some(4), step=1)
    here = review(items, script=faulty() + seeded(1)).start()
    set_fault(here.r, "setItem")
    first = here.play(askings=1, end="answered")["askings"][0]["id"]
    assert here.content() == (items, 0)
    # The other tab has had three answers of its own since, and a mistake in an exercise.
    record = {"items": items | {"w:ζωή": FRESH}, "today": [after(0), 3]}
    other = here.r.tab().open("#1")
    other.page.evaluate("([k, v]) => localStorage.setItem(k, v)", [KEY, json.dumps(record)])
    set_fault(here.r, None)
    here.button("Go on").click()
    second = here.play(askings=1, end="answered")["askings"][0]["id"]
    done = dict.fromkeys([first, second], [2, after(7)])
    assert here.content() == (record["items"] | done, 5)


def test_what_waits_for_the_storage_does_not_count_twice(review, lesson):
    """The other tab has answered the same item before the storage works again here."""
    items = lesson.some(3)
    here = review(due(items), script=faulty() + seeded(1)).start()
    there = beside(here).start()
    set_fault(here.r, "setItem")
    here.play(askings=1, end="answered")
    there.play()
    set_fault(here.r, None)
    before = here.content()
    assert before == ({i: [1, after(3)] for i in items}, 3)
    here.button("Go on").click()
    here.play(items=items)
    assert here.content() == before


def test_a_mistake_of_another_tab_is_seen_in_the_choices_that_open_next(review, lesson):
    here = review()
    there = beside(here).open(PAIRS)
    item = slip_in_pairs(there, lesson)
    here.open()
    expect(here.dialog).to_contain_text("Nothing to review today. Tomorrow: 1 word.")
    here.choice(BACKBONE).click()
    other = slip_in_backbone(here, lesson)
    assert here.content() == ({item: FRESH, other: FRESH}, 0)


# The calendar


@pytest.mark.parametrize(
    "seen",
    ["window.dispatchEvent(new Event('focus'))"]
    + ["document.dispatchEvent(new Event('visibilitychange'))"],
    ids=["focus", "visibilitychange"],
)
def test_either_sign_of_a_page_seen_again_is_enough(review, lesson, seen):
    # A click into a window that was in sight brings only the first, and a window that comes into
    # sight without a click only the second.
    check = review({i: [1, after(1)] for i in lesson.some(3)})
    assert check.disc() == ENTRY
    check.set_time(TODAY + timedelta(1))
    assert check.disc() == ENTRY
    check.page.evaluate(seen)
    assert check.disc() == f"{ENTRY} (3 to review today)"


@pytest.mark.parametrize("dialog", [False, True])
def test_the_header_is_right_when_the_page_is_seen_on_a_later_day(review, lesson, dialog):
    items = {i: [1, after(1 + k // 2)] for k, i in enumerate(lesson.some(6))}
    check = review(items, [after(0), 10])
    assert check.disc() == ENTRY
    if dialog:
        check.open(PAIRS)
    for days, n in ((1, 2), (2, 4), (3, 6), (40, 6)):
        check.set_time(TODAY + timedelta(days)).look_again()
        assert check.disc() == f"{ENTRY} ({n} to review today)"
    assert check.r.writes() == []


@pytest.mark.parametrize("how", [None, "first"])
@pytest.mark.parametrize("item", ["w:φῶς", FORM, "s:3:16:1"])
def test_midnight_during_a_review(review, lesson, item, how):
    """What is answered after midnight belongs to the new day, with a count of its own."""
    others = [i for i in lesson.some(4, 3, 3) if i != item][:9]
    check = review(due([*others, item], step=1), hour=23).set_time(TODAY, 23, 59).start()
    before = check.stored()
    log = check.play(askings=4)
    check.expect_followed(before, log)
    old = check.content()[0]
    assert check.content()[1] == 4
    check.set_time(TODAY + timedelta(1), 0, 1)
    kept = {i for i in old if old[i] == [1, after(0)]}
    log = check.play(plan=dict.fromkeys(items_left(check), how), askings=6)
    items, count = check.content()
    assert {it["id"] for it in log["askings"][:6] if not it["at"].endswith("again")} <= kept
    assert count == sum(not it["at"].endswith("again") for it in log["askings"])
    day = TODAY + timedelta(1)
    new = [0, after(1, day)] if how else [2, after(7, day)]
    for it in log["askings"]:
        assert items[it["id"]] == new


@pytest.mark.parametrize("how", [None, "first"])
def test_an_answer_stored_after_midnight_belongs_to_its_own_day(review, how):
    items = ["w:φῶς", "w:ζωή", FORM]
    script = faulty() + seeded(1)
    check = review(due(items), script=script).set_time(TODAY, 23, 59).start()
    before = check.stored()
    set_fault(check.r, "setItem")
    first = play_blind(check, items, plan=dict.fromkeys(items, how), askings=1)
    assert check.stored() == before
    check.set_time(TODAY + timedelta(1), 0, 1)
    set_fault(check.r, None)
    second = play_blind(check, items, askings=1)
    one, two = (log["askings"][0]["id"] for log in (first, second))
    # Both are stored now. The first has its day of yesterday, and the count is of today alone.
    kept, count = check.content()
    assert kept[one] == ([0, after(1)] if how else [1, after(3)])
    assert kept[two] == [1, after(3, TODAY + timedelta(1))]
    assert count == 1


@pytest.mark.parametrize("again", [None, "first"])
@pytest.mark.parametrize("item", ["w:φῶς", FORM, "s:3:16:1"])
def test_a_repeat_after_midnight_changes_nothing(review, item, again):
    """What went wrong before midnight is due by now, and still its repeat is only practice."""
    check = review(due([item])).set_time(TODAY, 23, 59).start()
    check.play(plan={item: "first"}, askings=1, end="answered")
    before = check.stored()
    assert check.content() == ({item: FRESH}, 1)
    check.set_time(TODAY + timedelta(1), 0, 1)
    check.button("Go on").click()
    log = check.play(again={item: again})
    assert [it["at"].endswith("again") for it in log["askings"]] == [True]
    assert check.stored() == before
    check.button("Done for today").click()
    assert check.section() == check.lesson.section(before, check.day)


def items_left(check):
    return [i for i, x in check.content()[0].items() if x == [1, after(0)]]


# The clock of a day has 23 or 25 hours when summer time begins or ends. In Santiago it begins at
# midnight, so that this midnight does not exist; the last two are a day apart at any moment.
CLOCKS = [
    ("Europe/Warsaw", date(2027, 3, 27)),
    ("Europe/Warsaw", date(2027, 3, 28)),
    ("Europe/Warsaw", date(2026, 10, 24)),
    ("Europe/Warsaw", date(2026, 10, 25)),
    ("America/Santiago", date(2026, 9, 5)),
    ("America/Santiago", date(2027, 4, 3)),
    ("Pacific/Kiritimati", date(2026, 12, 31)),
    ("Pacific/Pago_Pago", date(2028, 2, 28)),
]


@pytest.mark.parametrize(("zone", "day"), CLOCKS)
@pytest.mark.parametrize(("hour", "minute"), [(0, 5), (12, 0), (23, 55)])
def test_days_are_those_of_the_reader_s_calendar(review, lesson, zone, day, hour, minute):
    pool = lesson.some(5)
    items = {i: [step, day.isoformat()] for step, i in enumerate(pool[:4])}
    items[pool[4]] = [3, after(1, day)]
    check = review(items, day=day, hour=hour, zone=zone).set_time(day, hour, minute)
    check.r.open("#6")
    assert check.disc() == f"{ENTRY} (4 to review today)"
    check.start()
    before = check.stored()
    log = check.play(plan={pool[0]: "first"})
    check.expect_followed(before, log)
    expected = {
        pool[0]: [0, after(1, day)],
        pool[1]: [2, after(7, day)],
        pool[2]: [3, after(21, day)],
    }
    assert check.content() == (expected | {pool[4]: [3, after(1, day)]}, 4)
    # From one step to the next, always on the day itself and not one before.
    for later, n in ((0, 0), (1, 2), (6, 2), (7, 3), (20, 3), (21, 4)):
        check.set_time(day + timedelta(later), hour, minute).look_again()
        assert check.disc() == (f"{ENTRY} ({n} to review today)" if n else ENTRY), later
    # The next day is told in days of the calendar too.
    check.r.seed({KEY: {"items": {pool[2]: [3, after(21, day)]}}})
    check.set_time(day, hour, minute).r.open("#6")
    check.open()
    assert check.section() == "Nothing to review today. In 21 days: 1 word."


# Weeks of practice


@pytest.mark.parametrize("seed", range(4))
def test_weeks_of_practice_go_as_the_model_says(review, lesson, seed):
    """Random days: exercises, reviews with right and wrong answers, left midway or not, days
    without the page. The record of the page is judged after every answer, and the choices and the
    header every day."""
    chance = random.Random(seed)
    # On every step from the start, so that some are known soon and others go wrong on the way.
    items = {i: [k % 4, after(0)] for k, i in enumerate(lesson.some(9, 6, 5))}
    check = review(items, script=seeded(seed + 1))
    seen = {"reviews": 0, "left": 0, "known": 0, "done": 0}
    day = TODAY
    while (day - TODAY).days < 50:
        if chance.random() < 0.5:
            check.r.open(f"#{chance.randint(1, 21)}")
        else:
            check.look_again()
        check.open()
        check.expect_told()
        if chance.random() < 0.5:
            exercise = chance.choice(list(SLIPS))
            chapter = int(re.search(r"Words from John (\d+)", check.dialog.inner_text())[1])
            check.choice(exercise).click()
            before = content(check.stored(), day)
            item = SLIPS[exercise](check, lesson, chapter)
            if item[0] == "f":
                # The same letters may be there already, from another place.
                like = lesson.forms_like(lesson.forms[item]["text"])
                item = next((i for i in before[0] if i in like), item)
            assert check.content() == slipped(before, item, day)
            check.button("All exercises").click()
        for _ in range(chance.choice([1, 1, 2])):
            before = check.stored()
            check.expect_told(before)
            if not lesson.portion(before, day):
                break
            check.begin()
            items = [i for i in held(before)["items"] if i in lesson.known]
            plan = {i: chance.choice(["first", "last"]) for i in items if chance.random() < 0.25}
            again = {i: "first" for i in items if chance.random() < 0.3}
            short = {}
            if chance.random() < 0.3:
                short = {
                    "askings": chance.randint(1, 6),
                    "end": chance.choice(["wrong", "answered", None]),
                }
            log = check.play(plan=plan, again=again, **short)
            stored = check.expect_followed(before, log)
            seen["reviews"] += 1
            seen["left"] += not log["end"]
            seen["known"] += len(held(before)["items"]) - len(held(stored)["items"])
            seen["done"] += content(stored, day)[1] >= 10
            check.button("All exercises").click()
            check.expect_told(stored)
        check.page.keyboard.press("Escape")
        day += timedelta(chance.choice([1, 1, 1, 2, 3, 8]))
        check.set_time(day)
    # The run has been through what it is meant to try.
    assert seen["reviews"] >= 10 and seen["left"] and seen["known"], seen
