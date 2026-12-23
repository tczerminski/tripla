"""The exercise "Match the pairs": its rounds in all chapters, and one round step by step."""

import re

import pytest
from playwright.sync_api import expect

from exercises import APART, ENTRY, PAIRS, Check, once_per_chapter, seeded
from grammar import GREEK, SYNONYMS, clash, next_round, words_to_match
from reader import RED
from test_find_the_backbone import expect_one_line
from test_forms import page_with, verses_of

CHAPTERS = range(1, 22)


def rounds_of(words):
    """The Greek words of every round when nothing goes wrong."""
    rounds, waiting = [], words
    while waiting:
        rounds.append(next_round(waiting))
        waiting = [w for w in waiting if w not in rounds[-1]]
    return rounds


@pytest.fixture(scope="module")
def played(browser, john):
    """Every round of a chapter, without a mistake, and one round more."""

    def play(check, chapter):
        words = words_to_match(john[chapter])
        return check.match(words, len(rounds_of(words)) + 1)

    return once_per_chapter(browser, play)


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_every_word_of_a_chapter_comes_up_the_most_common_first(john, played, chapter):
    words = words_to_match(john[chapter])
    expected = [{w.lemma for w in r} for r in rounds_of(words)]
    *rounds, again = [set(r["greek"]) for r in played(chapter)]
    assert rounds == expected
    # After the last round they start again.
    assert again == expected[0]


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_a_round_has_two_meanings_too_many_and_none_that_fits_twice(john, played, chapter):
    words = words_to_match(john[chapter])
    meanings = {w.lemma: w.meaning for w in words}
    # Several words of a chapter can have one meaning.
    one_with = {w.meaning: w for w in words}
    for r in played(chapter):
        # Only meanings of words of this chapter, without their parentheses.
        shown = [one_with[meaning] for meaning in r["meanings"]]
        assert len(r["meanings"]) == len(r["greek"]) + 2
        assert {meanings[g] for g in r["greek"]} < set(r["meanings"])
        for i, a in enumerate(shown):
            assert not any(clash(a, b) for b in shown[i + 1 :]), r["meanings"]
        assert not any(GREEK.search(m) or "(" in m for m in r["meanings"])


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_the_end_of_a_round_says_how_far_the_chapter_is(john, played, chapter):
    *rounds, last, _ = played(chapter)
    total, matched = len(words_to_match(john[chapter])), 0
    for r in rounds:
        matched += len(r["greek"])
        assert r["heading"] == f"{len(r['greek'])} of {len(r['greek'])} at the first try"
        assert f"{matched} of {total} words of this chapter matched." in r["text"]
        assert "Next round" in r["text"] and "Start again" not in r["text"]
        assert r["rows"] == []
    assert "That was every word of this chapter." in last["text"]
    assert "Start again" in last["text"] and "Next round" not in last["text"]


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_no_round_loses_the_focus_or_leaves_a_phone_screen(played, chapter):
    assert [fault for r in played(chapter) for fault in r["faults"]] == []


def test_both_sides_are_shuffled(john, played):
    common, partners = 0, 0
    for chapter in CHAPTERS:
        first = played(chapter)[0]
        words = {w.lemma: w.meaning for w in words_to_match(john[chapter])}
        common += first["greek"] == [w for w in words if w in first["greek"]]
        # The meanings of the six stand neither in the order of their words nor before the rest.
        partners += first["meanings"][:6] == [words[w] for w in first["greek"]]
        assert len(first["greek"]) == 6
    assert common <= 2 and partners <= 2
    last_two = [
        set(r["meanings"][-2:]).isdisjoint(
            {w.meaning for w in words_to_match(john[c]) if w.lemma in r["greek"]}
        )
        for c in CHAPTERS
        for r in played(c)[:5]
    ]
    assert sum(last_two) < len(last_two) / 3


def test_the_two_meanings_too_many_change(john, reader):
    words = words_to_match(john[6])
    check = Check(reader(script=seeded(1)).open("#6"))
    seen = set()
    for _ in range(8):
        [r] = check.match(words, 1)
        own = {w.meaning for w in words if w.lemma in r["greek"]}
        seen.add(frozenset(set(r["meanings"]) - own))
    # The same six words each time.
    assert len(seen) >= 6


@pytest.fixture(scope="module")
def synonyms(john, tmp_path_factory):
    """A page with a chapter for each group of near synonyms: they stand side by side before
    words of other meanings, so that nothing but the rule keeps them apart."""
    entries = {w["lemma"]: w for verses in john.values() for v in verses for w in v["greek"]}
    chapters = {}
    for n, group in enumerate(SYNONYMS, 1):
        chosen = sorted(group)
        for word in words_to_match(john[2]):
            met = words_to_match(verses_of([entries[x] for x in chosen]))
            if len(chosen) < len(group) + 7 and not any(clash(word, other) for other in met):
                chosen.append(word.lemma)
        chapters[n] = verses_of([entries[x] for x in chosen])
    return page_with(tmp_path_factory.mktemp("synonyms"), chapters), chapters


@pytest.mark.parametrize("n", range(1, len(SYNONYMS) + 1))
def test_near_synonyms_never_meet_in_a_round(reader, synonyms, n):
    """Not even as a meaning that is left over: a right answer could count as wrong."""
    page, chapters = synonyms
    words = words_to_match(chapters[n])
    check = Check(reader(script=seeded(1)).open(f"#{n}", page=page))
    log = check.match(words, len(rounds_of(words)))
    assert [set(r["greek"]) for r in log] == [{w.lemma for w in r} for r in rounds_of(words)]
    alike = {w.meaning for w in words if w.lemma in SYNONYMS[n - 1]}
    for r in log:
        assert len(alike & set(r["meanings"])) == 1


# One round, step by step


@pytest.fixture
def start(reader, john):
    """Opens the exercise, and gives the meaning of every word of the chapter."""

    def begin(chapter=6, **options):
        r = reader(**{"script": seeded(1), **options}).open(f"#{chapter}")
        words = {w.lemma: w for w in words_to_match(john[chapter])}
        return Check(r).open(PAIRS), words

    return begin


def finish(check, words, misses=()):
    """Matches what is left of a round; the words in misses are tried with a wrong one first."""
    greek, meanings = check.cards()
    spare = next(m for m in meanings if m not in [words[g].meaning for g in greek])
    for g in greek:
        if g in misses:
            check.card(g).click()
            check.card(spare).click()
        check.card(g).click()
        check.card(words[g].meaning).click()
    expect(check.dialog).to_contain_text("at the first try")
    return greek


def test_greek_stands_on_the_left_and_the_meanings_on_the_right(start):
    check, _ = start()
    greek, meanings = check.cards()
    assert (len(greek), len(meanings)) == (6, 8)
    left = [check.r.box(check.card(g)) for g in greek]
    right = [check.r.box(check.card(m)) for m in meanings]
    assert max(b["x"] + b["width"] for b in left) < min(b["x"] for b in right)
    for column in (left, right):
        assert all(a["y"] + a["height"] <= b["y"] for a, b in zip(column, column[1:], strict=False))


def test_a_choice_is_marked_moves_and_can_be_cleared(start):
    check, _ = start()
    for side in check.cards():
        one, other = side[:2]
        assert check.chosen() == []
        check.card(one).click()
        assert check.chosen() == [one]
        check.card(other).click()
        assert check.chosen() == [other]
        check.card(other).click()
        assert check.chosen() == []


@pytest.mark.parametrize("first", ["Greek", "meaning"])
def test_a_right_pair_is_joined_and_cannot_be_chosen_again(start, first):
    check, words = start()
    threads = check.dialog.locator("svg path")
    greek, meanings = check.cards()
    expect(threads).to_have_count(0)
    for i, g in enumerate(greek[:2], 1):
        pair = [check.card(g), check.card(words[g].meaning)]
        for card in pair if first == "Greek" else pair[::-1]:
            card.click()
        assert check.chosen() == []
        expect(threads).to_have_count(i)
        for card in pair:
            card.evaluate("card => card.click()")
            assert check.chosen() == []
    # A matched card clears no choice and joins nothing.
    check.card(greek[2]).click()
    check.card(words[greek[0]].meaning).evaluate("card => card.click()")
    assert check.chosen() == [greek[2]]
    expect(threads).to_have_count(2)


def test_a_thread_joins_the_two_cards_also_when_the_window_changes(start):
    check, words = start(width=1440, height=900)
    greek, _ = check.cards()
    g, m = check.card(greek[0]), check.card(words[greek[0]].meaning)
    g.click()
    m.click()
    path = check.dialog.locator("svg path")
    for width in (1440, 800, 375):
        check.page.set_viewport_size({"width": width, "height": 900})
        check.r.frames()
        ends = path.evaluate("""p => [0, p.getTotalLength()].map(at => {
          const {x, y} = p.getPointAtLength(at).matrixTransform(p.getScreenCTM());
          return [x, y];
        })""")
        left, right = check.r.box(g), check.r.box(m)
        for (x, y), edge, box in zip(
            sorted(ends), (left["x"] + left["width"], right["x"]), (left, right), strict=True
        ):
            assert abs(x - edge) <= 3
            assert box["y"] <= y <= box["y"] + box["height"]


@pytest.mark.parametrize("first", ["Greek", "meaning"])
def test_a_wrong_pair_is_said_cleared_and_can_be_tried_again(start, first):
    check, words = start()
    greek, meanings = check.cards()
    g = greek[0]
    expect(check.status).to_have_text("")
    for wrong in [m for m in meanings if m != words[g].meaning][:2]:
        pair = [check.card(g), check.card(wrong)]
        for card in pair if first == "Greek" else pair[::-1]:
            card.click()
        expect(check.status).to_have_text(f"✗ Incorrect. {g} is not “{wrong}”. Try again.")
        assert check.ink("✗|Incorrect") == [RED]
        expect_one_line(check, "✗ Incorrect.", "Try again.")
        assert check.chosen() == []
        expect(check.dialog.locator("svg path")).to_have_count(0)
    check.card(g).click()
    check.card(words[g].meaning).click()
    expect(check.dialog.locator("svg path")).to_have_count(1)
    expect(check.status).to_have_text("")
    # Two mistakes with one word are one word that went wrong.
    finish_rest(check, words, greek[1:])
    expect(check.heading("5 of 6 at the first try")).to_be_visible()


def finish_rest(check, words, greek):
    for g in greek:
        check.card(g).click()
        check.card(words[g].meaning).click()


def test_words_that_went_wrong_are_listed_and_come_first_next_time(start, john):
    check, words = start()
    order = list(words.values())
    missed = next_round(order)[2:4]
    finish(check, words, misses=[w.lemma for w in missed])
    expect(check.heading("4 of 6 at the first try")).to_be_visible()
    expect(check.dialog).to_contain_text(f"4 of {len(words)} words of this chapter matched.")
    rows = check.dialog.get_by_role("listitem")
    expect(rows).to_have_count(2)
    for w in missed:
        row = rows.filter(has_text=re.compile(rf"^\s*{w.lemma}"))
        expect(row).to_contain_text(w.meaning)
        links = row.get_by_role("button").or_(row.get_by_role("link")).all_inner_texts()
        assert links == [f"John 6:{v}" for v in w.verses[:3]]
    check.button("Next round").click()
    expect(check.dialog).not_to_contain_text("at the first try")
    left = [w for w in order if w not in next_round(order)]
    assert set(check.cards()[0]) == {w.lemma for w in next_round([*missed, *left])}
    # Both are right now, so nothing of them is left to say.
    finish(check, words)
    expect(rows).to_have_count(0)
    expect(check.dialog).to_contain_text(f"10 of {len(words)} words of this chapter matched.")


def test_a_mistake_in_the_last_round_brings_one_round_more(reader, john):
    words = words_to_match(john[17])
    rounds = rounds_of(words)
    check = Check(reader(script=seeded(1)).open("#17"))
    log = check.match(words, len(rounds) + 1, misses=[rounds[0][0].lemma])
    # The word comes back in the second round, so the rounds differ, but none is lost.
    assert rounds[0][0].lemma in log[1]["greek"]
    assert {g for r in log for g in r["greek"]} == {w.lemma for w in words}
    ends = [r for r in log if "That was every word of this chapter." in r["text"]]
    assert len(ends) >= 1
    right = [g for r in log[: log.index(ends[0]) + 1] for g in r["greek"]]
    assert sorted(right) == sorted([rounds[0][0].lemma, *(w.lemma for w in words)])


def test_the_exercise_starts_again_after_the_last_word(start, john):
    check, words = start(17)
    while True:
        finish(check, words)
        if check.button("Start again").count():
            break
        check.button("Next round").click()
        expect(check.dialog).not_to_contain_text("at the first try")
    expect(check.dialog).to_contain_text("That was every word of this chapter.")
    check.button("Start again").click()
    expect(check.dialog).not_to_contain_text("at the first try")
    assert set(check.cards()[0]) == {w.lemma for w in next_round(list(words.values()))}


@pytest.mark.parametrize(
    ("after", "way"),
    [
        ("a mistake", "All exercises"),
        ("a round", "All exercises"),
        ("a new round", "Back to the text"),
    ],
)
def test_entering_from_the_choices_starts_anew(start, after, way):
    check, words = start()
    first = [w.lemma for w in next_round(list(words.values()))]
    if after == "a mistake":
        g = first[0]
        check.card(g).click()
        check.card(next(m for m in check.cards()[1] if m != words[g].meaning)).click()
    else:
        finish(check, words, misses=first[2:4])
    if after == "a new round":
        check.button("Next round").click()
        expect(check.dialog).not_to_contain_text("at the first try")
    check.button("All exercises").click()
    if way == "Back to the text":
        check.button(way).click()
        check.expect_closed()
        check.open()
    check.choice(PAIRS).click()
    expect(check.heading(PAIRS)).to_be_visible()
    assert set(check.cards()[0]) == set(first)
    finish(check, words)
    expect(check.heading("6 of 6 at the first try")).to_be_visible()
    expect(check.dialog).to_contain_text(f"6 of {len(words)} words of this chapter matched.")


# The last pair is seen for a moment before the end of the round, unless motion is reduced.


def ready_to_leave(start):
    """A round whose last pair has just been matched, with the clock of the page stopped."""
    check, words = start()
    check.page.emulate_media(reduced_motion="no-preference")
    check.page.clock.install(time=0)
    check.page.clock.pause_at(1000)
    greek, _ = check.cards()
    finish_rest(check, words, greek)
    return check, words


def test_the_round_ends_by_itself(start):
    check, _ = ready_to_leave(start)
    # Long enough to see the last thread, and not so long that the reader wonders what to do.
    check.page.clock.run_for(500)
    expect(check.dialog).not_to_contain_text("at the first try")
    expect(check.dialog.locator("svg path")).to_have_count(6)
    check.page.clock.run_for(1000)
    expect(check.heading("6 of 6 at the first try")).to_be_visible()


@pytest.mark.parametrize("next_step", ["stay", PAIRS, APART])
def test_leaving_right_after_the_last_pair_is_not_undone(start, next_step):
    check, _ = ready_to_leave(start)
    if check.button("All exercises").count():
        check.button("All exercises").click()
    title = ENTRY
    if next_step != "stay":
        title = next_step
        check.choice(next_step).click()
    check.page.clock.run_for(5000)
    expect(check.heading(title)).to_be_visible()
    expect(check.dialog).not_to_contain_text("at the first try")


def test_closing_right_after_the_last_pair_opens_nothing(start):
    check, _ = ready_to_leave(start)
    check.page.keyboard.press("Escape")
    check.page.clock.run_for(5000)
    check.expect_closed()


def test_a_round_from_the_keyboard(start):
    check, words = start()
    greek, _ = check.cards()
    for n, g in enumerate(greek):
        for card, key in ((check.card(g), "Enter"), (check.card(words[g].meaning), "Space")):
            card.focus()
            check.page.keyboard.press(key)
            if n < len(greek) - 1:
                check.r.frames()
                assert check.r.in_focus() not in (None, "HTML")
    expect(check.button("Next round")).to_be_focused()
    check.page.keyboard.press("Enter")
    expect(check.dialog).not_to_contain_text("at the first try")
    assert check.r.in_focus()


@pytest.mark.parametrize("chance", ["0", "0.5", "0.999999999"])
def test_no_chance_stops_the_exercise(reader, john, chance):
    words = words_to_match(john[2])
    check = Check(reader(script=f"Math.random = () => {chance}").open("#2"))
    log = check.match(words, len(rounds_of(words)))
    assert "That was every word of this chapter." in log[-1]["text"]
    assert all(len(r["meanings"]) == len(r["greek"]) + 2 for r in log)
