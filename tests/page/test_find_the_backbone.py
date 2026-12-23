"""The exercise "Find the backbone": every sentence of the Gospel that has something to find, and
a few of them step by step."""

import json
import re

import pytest
from playwright.sync_api import expect

from backbone_player import (
    BACKBONE,
    GREEN,
    KINDS,
    LOOK,
    MORE,
    OPTIONS,
    QUESTIONS,
    LEFT_OUT,
    START,
    Rounds,
    bare,
    chapter_file,
    fitting,
    missed,
    play,
    sentences_of,
    wrong_kind,
)
from backbone_said import expect_line, expect_said, given_away, translations
from exercises import APART, KEY, PAIRS, Check, once_per_chapter, seeded
from pages import build_page, split_page
from reader import RED
from test_layout import copy_of_the_page

CHAPTERS = range(1, 22)
WIDTHS = [375, 1440, 1920, 2560]
LANGUAGE = "tripla-lang"
CREDIT = "Structure from the syntax trees of MACULA Greek (CC BY 4.0)."


@pytest.fixture(scope="module")
def sentences():
    return {n: sentences_of(n) for n in CHAPTERS}


@pytest.fixture(scope="module")
def played(browser, sentences):
    """A chapter played in one visit: every sentence without a mistake and a round more, then,
    with the English translation, every sentence with every mistake that can be made in it."""

    def run(check, chapter):
        own = sentences[chapter]
        rounds = -(-len(own) // 5)
        clean = play(check, own, rounds + 1, layout=True)
        check.button("Back to the text").click()
        check.r.button("English").click()
        wrong = play(check, own, rounds, words="all", kinds="all", last=True)
        return {"clean": clean, "wrong": wrong}

    return once_per_chapter(browser, run, chosen=[LANGUAGE])


def all_came(played, chapter):
    log = played(chapter)
    return [it for rounds in log.values() for r in rounds for it in r["came"]]


def news(r):
    """The sentences of a round in their order, without those that came back."""
    return [it["id"] for it in r["came"] if not it["back"]]


# The choices


def test_the_choices_are_in_two_groups_in_every_chapter(reader):
    check = Check(reader().open("#1"))
    for chapter in CHAPTERS:
        check.r.go(f"#{chapter}")
        check.open()
        heads = check.dialog.get_by_role("heading").all_inner_texts()
        words, sentences = f"Words from John {chapter}", f"Sentences from John {chapter}"
        assert heads == ["Check yourself", "Today", words, sentences]
        pairs, apart, backbone = (check.choice(name) for name in (PAIRS, APART, BACKBONE))
        order = [check.heading(words), pairs, apart, check.heading(sentences), backbone]
        ends = [check.r.box(e)["y"] for e in order]
        assert ends[0] < ends[1] <= ends[2] < ends[3] < ends[4]
        # The way back, the switch for the sound, and nothing else.
        expect(check.dialog.get_by_role("button")).to_have_count(5)
        check.button("Back to the text").click()


def test_a_choice_tells_what_the_exercise_is(reader):
    check = Check(reader().open("#3")).open()
    for name, *lines in [
        (PAIRS, "Six Greek words and their meanings.", "φῶς — light"),
        (
            APART,
            "What part of speech is it? Which case, which tense? One question at a time.",
            "φῶς — noun, nominative…",
        ),
        (
            BACKBONE,
            "The main verb, and what hangs on it.",
            "ἠγάπησεν ← ὥστε ← ἵνα",
        ),
    ]:
        for line in lines:
            expect(check.choice(name)).to_contain_text(line)


# The rounds


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_every_sentence_comes_up_before_any_comes_again(played, sentences, chapter):
    every = set(sentences[chapter])
    for rounds in played(chapter).values():
        unseen = set(every)
        for r in rounds:
            came = news(r)
            assert len(came) == len(set(came)) == min(5, len(every))
            if len(unseen) >= len(came):
                assert set(came) <= unseen
                unseen -= set(came)
            else:
                # The last of them are all in one round, filled up with others.
                assert unseen <= set(came)
                unseen = every - (set(came) - unseen)
            unseen = unseen or set(every)


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_short_sentences_come_before_long_ones_in_a_new_order(played, sentences, chapter):
    own, last = sentences[chapter], None
    for rounds in played(chapter).values():
        for r in rounds:
            came = news(r)
            # Never the one that closed the last round, even if it is the only short one.
            assert came[0] != last
            only = {i for i in came if not own[i].long} == {last}
            assert only or came == sorted(came, key=lambda i: own[i].long)
            last = r["came"][-1]["id"]
    clean, wrong = ([i for r in rounds for i in news(r)] for rounds in played(chapter).values())
    assert clean[: len(own)] != wrong[: len(own)]
    in_the_text = list(own)
    assert clean[:5] != [i for i in in_the_text if i in clean[:5]] or clean[5:10] != [
        i for i in in_the_text if i in clean[5:10]
    ]


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_the_same_linking_word_does_not_open_two_sentences_in_a_row(played, sentences, chapter):
    own = sentences[chapter]
    for rounds in played(chapter).values():
        unseen = set(own)
        for r in rounds:
            came = news(r)
            # The round that ends one pass through the chapter also begins the next.
            if not set(came) <= unseen:
                break
            for before, after in zip(came, came[1:], strict=False):
                unseen.discard(before)
                first = own[before].first_link
                if first and own[after].first_link == first:
                    level = [own[i] for i in unseen if own[i].long == own[after].long]
                    others = [s.id for s in level if s.first_link != first]
                    assert not others, f"{after} after {before}"
            unseen.discard(came[-1])


def same_link_in_a_row_when_filled_up(rounds, own):
    """Where a round that takes the last sentences of a chapter and fills up with others has the
    same first link twice in a row, though another sentence of that length could have come."""
    unseen, found, filled = set(own), [], 0
    for r in rounds:
        came = news(r)
        if set(came) <= unseen:
            unseen = unseen - set(came) or set(own)
            continue
        filled += 1
        for i, (before, after) in enumerate(zip(came, came[1:], strict=False), 1):
            first = own[before].first_link
            if first is None or own[after].first_link != first:
                continue
            # What is still to come in the round could change places with this one. If this one is
            # there only to fill the round up, any other sentence could be there instead.
            could = set(came[i + 1 :]) if after in unseen else set(own) - set(came[: i + 1])
            others = [own[o] for o in could if own[o].first_link != first]
            if any(o.long == own[after].long for o in others):
                found.append(f"{after} after {before}")
        unseen = set(own) - (set(came) - unseen)
    return filled, found


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_a_round_that_is_filled_up_mixes_the_linking_words_too(reader, sentences, chapter):
    own = sentences[chapter]
    check = Check(reader(script=seeded(1)).open(f"#{chapter}"))
    filled, found = same_link_in_a_row_when_filled_up(play(check, own, 4 * len(own) // 5 + 1), own)
    # Only a number of sentences that five divides leaves none over.
    assert bool(filled) == bool(len(own) % 5)
    assert found == []


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_the_header_tells_the_verse_and_the_place_in_the_round(played, sentences, chapter):
    own = sentences[chapter]
    for rounds in played(chapter).values():
        for r in rounds:
            total, number = len(news(r)), 0
            for it in r["came"]:
                number += not it["back"]
                place = "again" if it["back"] else f"{number} of {total}"
                views = [it["verbs"], *it["links"], it["glance"]]
                views += [link["open"] for link in it["links"] if "open" in link]
                expected = f"{own[it['id']].place} · {place}"
                assert {view["place"] for view in views} == {expected}


# What a sentence shows


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_the_first_question_shows_the_words_and_gives_nothing_away(played, sentences, chapter):
    for it in all_came(played, chapter):
        s = sentences[chapter][it["id"]]
        assert it["buttons"] == s.words
        assert it["verbs"]["head"] == QUESTIONS[len(s.main)]
        assert it["said"] == [START]
        # Every word looks like the others.
        assert [w["text"] for w in it["sentence"]] == s.shown
        assert len({w["paint"] for w in it["sentence"] if w["text"] != "…"}) == 1, s.id
        left = it["verbs"]["text"]
        for known in ("All exercises", BACKBONE, it["verbs"]["place"], it["verbs"]["head"], START):
            left = left.replace(known, "", 1)
        assert re.sub(r"\s", "", left) == re.sub(r"\s", "", s.text)


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_every_wrong_word_gets_its_own_reason(played, sentences, chapter):
    met = 0
    for r in played(chapter)["wrong"]:
        for it in r["came"]:
            s = sentences[chapter][it["id"]]
            if it["back"]:
                assert it["missed"] == []
                continue
            assert {m["i"]: m["said"] for m in it["missed"]} == s.reasons
            for m in it["missed"]:
                assert (m["ink"], m["struck"], m["lost"]) == ([RED], "line-through", False)
                met += 1
    assert met


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_every_main_verb_is_asked_for(played, sentences, chapter):
    for it in all_came(played, chapter):
        s = sentences[chapter][it["id"]]
        # The last one leads on.
        assert it["found"] == [{"said": MORE, "ink": [GREEN]}] * (len(s.main) - 1)
        after = (it["links"] or [it["glance"]])[0]
        assert after["verdict"] == f"✓ Correct: {s.named()}"


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_the_first_three_links_are_asked_about_with_their_clause(played, sentences, chapter):
    for it in all_came(played, chapter):
        s = sentences[chapter][it["id"]]
        assert len(it["links"]) == len(s.asked)
        for view, link in zip(it["links"], s.asked, strict=True):
            assert view["head"] == f"What does {s.bare_word(link.word)} bring in?"
            assert view["options"] == OPTIONS
            assert [w["text"] for w in view["sentence"]] == s.shown
            paint = [w["paint"] for w in view["sentence"] if w["text"] != "…"]
            clause = {paint[i] for i in link.clause if i != link.word}
            rest = {p for i, p in enumerate(paint) if i not in link.clause}
            assert len(clause) <= 1 and len(rest) <= 1, s.id
            assert not {paint[link.word]} & (clause | rest) and not clause & rest, s.id


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_a_wrong_kind_is_answered_with_its_question(played, sentences, chapter):
    for r in played(chapter)["wrong"]:
        for it in r["came"]:
            s = sentences[chapter][it["id"]]
            for view, link in zip(it["links"], s.asked, strict=True):
                wrong = [] if it["back"] else [k for k in KINDS if k not in link.kinds]
                assert [(m["kind"], m["said"]) for m in view["missed"]] == [
                    (kind, wrong_kind(kind)) for kind in wrong
                ]
                for m in view["missed"]:
                    assert (m["ink"], m["struck"], m["lost"]) == ([RED], "line-through", False)


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_every_right_kind_is_accepted_and_an_open_question_is_called_one(
    played, sentences, chapter
):
    for it in all_came(played, chapter):
        s = sentences[chapter][it["id"]]
        following = [*it["links"], it["glance"]][1:]
        for view, link, after in zip(it["links"], s.asked, following, strict=True):
            chosen = view["chosen"]
            others = [k for k in link.kinds if k != chosen]
            assert ("open" in view) == bool(others)
            if others:
                # The panel is a view between the two, and what follows it opens without a sign.
                assert after["verdict"] is None
                after = view["open"]
                assert "It is an open question" in after["text"]
                told = f"You chose {chosen}. Others read it as {' or '.join(others)}."
                assert told in after["text"]
                assert after["sentence"] == s.text
            assert after["verdict"] == f"✓ Correct: {chosen}"
            assert link.note in after["text"]


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_the_glance_shows_every_clause_in_its_place(played, sentences, chapter):
    for it in all_came(played, chapter):
        s = sentences[chapter][it["id"]]
        clauses = it["glance"]["clauses"]
        assert [(" ".join(w["text"] for w in c["words"]), c["label"]) for c in clauses] == [
            (c.text, c.label) for c in s.clauses
        ]
        for shown, clause in zip(clauses, s.clauses, strict=True):
            red = [w["text"] for w in shown["words"] if (w["paint"] or "").startswith(RED)]
            assert red == clause.main, s.id
        # One step further in for each step down.
        place = {c.depth: shown["left"] for shown, c in zip(clauses, s.clauses, strict=True)}
        for shown, clause in zip(clauses, s.clauses, strict=True):
            assert abs(shown["left"] - place[clause.depth]) < 1
        steps = [place[depth] for depth in sorted(place)]
        assert all(b - a >= 12 for a, b in zip(steps, steps[1:], strict=False))
        assert CREDIT in it["glance"]["text"]
        assert "In red: the main verbs." in it["glance"]["text"]


@pytest.mark.parametrize("chapter", CHAPTERS)
@pytest.mark.parametrize(("visit", "lang"), [("clean", "pl"), ("wrong", "en")])
def test_the_glance_shows_the_translation_of_the_sentence(played, chapter, visit, lang):
    said = translations(chapter_file(chapter), lang)
    for it in (it for r in played(chapter)[visit] for it in r["came"]):
        expect_said(it["glance"]["translation"], said[it["id"]])


@pytest.mark.parametrize("chapter", CHAPTERS)
@pytest.mark.parametrize(("visit", "lang"), [("clean", "pl"), ("wrong", "en")])
def test_the_line_below_speaks_of_what_is_dimmed_only_if_something_is(
    played, chapter, visit, lang
):
    said = translations(chapter_file(chapter), lang)
    for it in (it for r in played(chapter)[visit] for it in r["came"]):
        expect_line(it["glance"]["text"], said[it["id"]])


@pytest.mark.parametrize("chapter", CHAPTERS)
@pytest.mark.parametrize(("visit", "lang"), [("clean", "pl"), ("wrong", "en")])
def test_no_view_before_the_glance_shows_the_translation(played, sentences, chapter, visit, lang):
    """It would give the next answer away."""
    said = translations(chapter_file(chapter), lang)
    for it in (it for r in played(chapter)[visit] for it in r["came"]):
        assert it["glance"]["translation"]["pieces"] or not said[it["id"]].verses
        views = [it["verbs"], *it["missed"]]
        for link in it["links"]:
            views += [link, *link["missed"], *([link["open"]] if "open" in link else [])]
        for view in views:
            # A note on a link may use the same English words, and it is there without this.
            left = view["text"]
            for link in sentences[chapter][it["id"]].links:
                left = left.replace(link.note, "")
            assert given_away(left, said[it["id"]]) == [], it["id"]


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_the_way_on_from_the_glance(played, chapter):
    for rounds in played(chapter).values():
        for r in rounds:
            for it in r["came"]:
                on = "See the result" if it is r["came"][-1] else "Next sentence"
                assert it["glance"]["buttons"] == ["All exercises", on, "Back to the text"]


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_what_is_right_is_green_and_read_out(played, chapter):
    for it in all_came(played, chapter):
        views = [*it["links"], it["glance"], *(v["open"] for v in it["links"] if "open" in v)]
        for view in views:
            if view["verdict"]:
                assert view["ink"] == [GREEN]
                assert view["verdict"] in view["heard"]
            else:
                assert view["ink"] == []


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_every_view_fits_a_phone_and_none_names_its_makers(played, chapter):
    log = played(chapter)
    views = [r["end"] for r in log["clean"]]
    for it in (it for r in log["clean"] for it in r["came"]):
        views += [it["verbs"], *it["links"], it["glance"]]
        views += [view["open"] for view in it["links"] if "open" in view]
    assert [fault for view in views for fault in view["faults"]] == []
    assert not any(re.search("Claude|teacher", view["text"]) for view in views)


# Words left out, because someone's speech or another clause stands between

IN_A_SENTENCE = {
    "18:6:1": "ὡς οὖν εἶπεν αὐτοῖς … ἀπῆλθαν εἰς τὰ ὀπίσω καὶ ἔπεσαν χαμαί.",
    "4:53:1": "ἔγνω οὖν ὁ πατὴρ ὅτι ἐκείνῃ τῇ ὥρᾳ ἐν ᾗ εἶπεν αὐτῷ ὁ Ἰησοῦς … καὶ ἐπίστευσεν "
    "αὐτὸς καὶ ἡ οἰκία αὐτοῦ ὅλη.",
    "16:17:9": "Τί ἐστιν τοῦτο ὃ λέγει ἡμῖν … καί Ὅτι ὑπάγω πρὸς τὸν Πατέρα;",
}
IN_A_CLAUSE = {
    "9:31:1": ["ἀλλ’ … τούτου ἀκούει."],
    "1:31:1": ["ἀλλ’ … διὰ τοῦτο ἦλθον ἐγὼ ἐν ὕδατι βαπτίζων."],
    "13:2:1": [
        "καὶ δείπνου γινομένου, τοῦ διαβόλου ἤδη βεβληκότος εἰς τὴν καρδίαν … εἰδὼς … "
        "ἐγείρεται ἐκ τοῦ δείπνου"
    ],
    "21:23:15": ["οὐκ εἶπεν δὲ αὐτῷ ὁ Ἰησοῦς … ἀλλ’"],
}


def joined(words):
    return " ".join(w["text"] for w in words)


@pytest.mark.parametrize("sentence", IN_A_SENTENCE)
def test_a_sentence_shows_where_words_are_left_out(played, sentence):
    text, chapter = IN_A_SENTENCE[sentence], int(sentence.split(":")[0])
    [it, *_] = [it for it in all_came(played, chapter) if it["id"] == sentence]
    assert joined(it["sentence"]) == text
    assert "…" not in it["buttons"]
    assert all(joined(view["sentence"]) == text for view in it["links"])
    ends = [row["greek"] for r in played(chapter)["wrong"] for row in r["end"]["rows"]]
    assert text in ends


@pytest.mark.parametrize("sentence", IN_A_CLAUSE)
def test_a_clause_shows_where_words_are_left_out(played, sentence):
    chapter = int(sentence.split(":")[0])
    [it, *_] = [it for it in all_came(played, chapter) if it["id"] == sentence]
    texts = [joined(clause["words"]) for clause in it["glance"]["clauses"]]
    assert [text for text in texts if "…" in text] == IN_A_CLAUSE[sentence]


def test_a_screen_reader_hears_that_words_are_left_out(played, reader, sentences):
    named = []
    for chapter in CHAPTERS:
        for rounds in played(chapter).values():
            for it in (it for r in rounds for it in r["came"]):
                for view in (it["verbs"], *it["links"], it["glance"]):
                    named += view["gaps"]
            named += [mark for r in rounds for mark in r["end"]["gaps"]]
    assert named
    assert all(named)
    check = at(reader, sentences, 18, "18:6:1")
    expect(check.dialog.get_by_role("img", name=LEFT_OUT, exact=True)).to_have_text("…")
    # Between the words: not reached with Tab, and nothing to answer.
    expect(words(check)).to_have_count(11)


# The rounds against a model of their rules


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_a_long_sentence_comes_while_short_ones_are_waiting(played, sentences, chapter):
    model = Rounds(sentences[chapter])
    early = 0
    for rounds in played(chapter).values():
        model.start()
        for r in rounds:
            model.follow(r)
        early += model.long_early
    assert early


@pytest.mark.parametrize("chapter", [2, 6])
def test_three_passes_with_random_mistakes_follow_the_rules(reader, sentences, chapter):
    own = sentences[chapter]
    check = Check(reader(script=seeded(chapter)).open(f"#{chapter}"))
    model, slips = Rounds(own), 0
    # Two starts in one visit: the second one begins where the first has ended.
    for seed in (1, 2):
        model.start()
        for r in play(check, own, 3 * len(own) // 5 + 2, luck=0.4, seed=seed):
            model.follow(r)
            slips += sum(map(missed, r["came"]))
        assert model.passes >= 3
        assert model.long_early
    assert slips >= 10


# What went wrong


def expect_returns(r, sentences):
    """A sentence with a wrong answer comes back once, after two others or, if there are fewer,
    at the end; the end of the round names it."""
    came = r["came"]
    missed = [
        i for i, it in enumerate(came) if it["missed"] or any(v["missed"] for v in it["links"])
    ]
    ids = [it["id"] for it in came]
    first = [i for i in missed if not came[i]["back"]]
    assert sorted(it["id"] for it in came if it["back"]) == sorted(ids[i] for i in first)
    for i in first:
        again = ids.index(ids[i], i + 1)
        # What was still to come then: new sentences, and others on their way back.
        waiting = [
            k
            for k in range(i + 1, len(came))
            if not came[k]["back"] or ids.index(ids[k]) in first and ids.index(ids[k]) < i
        ]
        assert again - i - 1 >= min(2, len(waiting)), [i, again, len(waiting)]
    total = len(news(r))
    assert r["end"]["head"] == f"{total - len(first)} of {total} right the first time"
    assert r["end"]["rows"] == [
        {"greek": sentences[ids[i]].text, "verses": [sentences[ids[i]].place]} for i in first
    ]


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_the_end_of_a_round_names_what_went_wrong(played, sentences, chapter):
    for rounds in played(chapter).values():
        for r in rounds:
            expect_returns(r, sentences[chapter])
            buttons = [r["end"]["rows"][i]["verses"][0] for i in range(len(r["end"]["rows"]))]
            assert [b for b in r["end"]["buttons"] if b not in buttons] == [
                "All exercises",
                "Another round",
                "Back to the text",
            ]
    assert all(r["end"]["rows"] == [] for r in played(chapter)["clean"])


@pytest.mark.parametrize("at", [[1], [2], [3], [4], [5], [1, 2], [4, 5], [1, 3, 5], [2, 3, 4]])
@pytest.mark.parametrize("wrong", [{"words": "one"}, {"kinds": "one"}], ids=["word", "kind"])
def test_a_sentence_comes_back_after_two_others(reader, sentences, at, wrong):
    # In John 14 the first links are mixed, and most of the sentences have one.
    check = Check(reader(script=seeded(sum(at))).open("#14"))
    own = sentences[14]
    rounds = play(check, own, 4, at=at, **wrong)
    for r in rounds:
        expect_returns(r, own)
    assert any(it["back"] for r in rounds for it in r["came"])


def test_a_sentence_comes_back_only_once(reader, sentences):
    check = Check(reader(script=seeded(2)).open("#14"))
    [r] = play(check, sentences[14], 1, words="one", again=True)
    assert [it["back"] for it in r["came"]].count(True) == 5
    assert all(it["missed"] for it in r["came"])
    expect_returns(r, sentences[14])
    assert r["end"]["head"] == "0 of 5 right the first time"


# Chapters with hardly anything to ask


def page_with_sentences(root, chosen, chapter=2):
    """The page with only these sentences in this chapter, which are its own or nobody's."""
    path = copy_of_the_page(root).with_name(f"{chapter:02}.json")
    data = chapter_file(chapter)
    data["sentences"] = [s for s in data["sentences"] if chosen(fitting(data).get(s["id"]))]
    path.write_text(json.dumps(data), encoding="utf-8")
    build_page(root)
    return root / "index.html", fitting(data)


def few(n):
    """Lets only the first n short sentences through that have something to find."""
    left = iter(range(n))
    return lambda s: s is not None and not s.long and next(left, None) is not None


@pytest.mark.parametrize("n", [1, 2, 3])
def test_a_round_is_shorter_only_if_the_chapter_has_too_little(reader, tmp_path, n):
    page, own = page_with_sentences(tmp_path, few(n))
    assert len(own) == n
    check = Check(reader(script=seeded(1)).open("#2", page=page))
    for r in play(check, own, 2, words="one"):
        assert len(news(r)) == n
        expect_returns(r, own)


def test_a_round_never_opens_with_the_sentence_that_closed_the_last(reader, tmp_path):
    """With two sentences chance alone would do so in every second round."""
    page, own = page_with_sentences(tmp_path, few(2))
    check = Check(reader(script=seeded(1)).open("#2", page=page))
    model = Rounds(own)
    # Neither after "Another round" nor after a new start from the choices.
    for start in [8, *[1] * 8]:
        model.start()
        for r in play(check, own, start):
            assert r["came"][0]["id"] != model.closed
            model.follow(r)


def test_a_sentence_with_nothing_to_find_is_not_asked_about(reader, tmp_path):
    asked = few(1)
    page, own = page_with_sentences(tmp_path, lambda s: s is None or asked(s))
    assert len(own) == 1
    check = Check(reader(script=seeded(1)).open("#2", page=page))
    # The player stops at any other sentence.
    assert [news(r) for r in play(check, own, 3)] == [list(own)] * 3


def test_a_chapter_with_nothing_to_find_does_not_offer_the_exercise(reader, tmp_path):
    page, own = page_with_sentences(tmp_path, lambda s: s is None)
    assert own == {}
    check = Check(reader().open("#2", page=page))
    for chapter, kinds in [(2, ["Words"]), (3, ["Words", "Sentences"]), (2, ["Words"])]:
        check.r.go(f"#{chapter}")
        check.open()
        shown = check.dialog.get_by_role("heading").all_inner_texts()
        heads = [f"{kind} from John {chapter}" for kind in kinds]
        assert shown == ["Check yourself", "Today", *heads]
        expect(check.choice(BACKBONE)).to_have_count(len(kinds) - 1)
        check.button("Back to the text").click()


def test_markup_in_the_data_is_shown_and_not_obeyed(reader, tmp_path):
    path = copy_of_the_page(tmp_path)
    data = chapter_file(2)
    for w in (w for v in data["verses"] for w in v["greek"]):
        w["text"] += "<i>&lt;"
    for c in (c for s in data["sentences"] for c in s["clauses"] if "link" in c):
        c["note"] = "<b>note</b> &amp; <img src=x onerror=boom()>"
    path.write_text(json.dumps(data), encoding="utf-8")
    build_page(tmp_path)
    own = fitting(data)
    check = Check(reader(script=seeded(1)).open("#2", page=tmp_path / "index.html"))
    rounds = play(check, own, -(-len(own) // 5), words="all", kinds="one")
    views = [link for r in rounds for it in r["came"] for link in it["links"]]
    assert views
    for r in rounds:
        for it in r["came"]:
            assert it["buttons"] == own[it["id"]].words
            assert (
                not it["missed"]
                or {m["i"]: m["said"] for m in it["missed"]} == own[it["id"]].reasons
            )
            if it["links"]:
                assert "<b>note</b> &amp; <img src=x onerror=boom()>" in it["glance"]["text"]
        expect_returns(r, own)


# Leaving in the middle

STEPS = ["a verb found", "a wrong word", "a link", "a wrong kind", "the open question"]
STEPS += ["the glance", "the end"]


def go_to(check, step):
    """From the first question about 3:19 to this step, with a mistake on the way."""

    def click(name):
        # From the inside, which is faster; what follows is waited for.
        check.button(name).evaluate("b => b.click()")

    click("ἐστιν")
    if step == "a verb found":
        return
    click("κρίσις,")
    expect(check.button("κρίσις,")).to_be_disabled()
    if step == "a wrong word":
        return
    click("ἦν")
    check.question("What does ὅτι bring in?")
    if step == "a link":
        return
    click("Time: when?")
    expect(check.button("Time: when?")).to_be_disabled()
    if step == "a wrong kind":
        return
    click("Reason: why?")
    if step == "the open question":
        expect(check.button("Go on")).to_be_visible()
        return
    click("Go on")
    expect(check.heading("The sentence at a glance")).to_be_visible()
    if step == "the end":
        # The sentence comes back, and is right this time.
        click("Next sentence")
        for name in ("ἐστιν", "ἦν", "Reason: why?", "Go on", "See the result"):
            click(name)
        expect(check.heading("0 of 1 right the first time")).to_be_visible()


def test_leaving_anywhere_and_coming_back_starts_afresh(reader, tmp_path):
    page, own = page_with_sentences(tmp_path, lambda s: s and s.id == "3:19:1", 3)
    assert list(own) == ["3:19:1"]
    r = reader(script=seeded(1)).open("#3", page=page)
    check, keyboard = Check(r), r.page.keyboard
    for step in STEPS:
        exits = ["Escape", "All exercises", "another chapter"]
        exits += ["Back to the text"] if step in ("the glance", "the end") else []
        exits += ["John 3:19"] if step == "the end" else []
        for way in exits:
            check.open(BACKBONE)
            # Afresh: nothing of the last visit is left.
            expect(check.dialog).to_contain_text("John 3:19 · 1 of 1")
            check.question("This sentence has two main verbs. Find both.")
            expect(check.status).to_have_text(START)
            expect(check.dialog.locator("button:disabled, [aria-pressed=true]")).to_have_count(0)
            assert r.in_focus() == "This sentence has two main verbs. Find both."
            go_to(check, step)
            if way == "Escape":
                keyboard.press("Escape")
            elif way == "another chapter":
                r.go("#4")
                r.expect_chapter(4)
                check.expect_closed()
                r.go("#3")
                r.expect_chapter(3)
                continue
            else:
                check.button(way).click()
            if way == "All exercises":
                expect(check.heading("Check yourself")).to_be_visible()
                assert r.in_focus() == "Check yourself"
                keyboard.press("Escape")
            check.expect_closed()
            if way == "John 3:19":
                expect(r.greek(19, 1)).to_be_focused()
            else:
                expect(check.entry).to_be_focused()
    # The mistakes on the way, and nothing else.
    assert {write[1] for write in r.writes()} == {KEY}


# Chance


@pytest.mark.parametrize("chance", ["0", "0.5", "0.999999999"])
def test_no_chance_stops_the_exercise(reader, sentences, chance):
    check = Check(reader(script=f"Math.random = () => {chance}").open("#2"))
    own = sentences[2]
    rounds = play(check, own, 4, words="one")
    assert set(own) == {i for r in rounds for i in news(r)}


def test_the_order_is_new_at_every_start(reader, sentences):
    check = Check(reader(script=seeded(1)).open("#8"))
    starts = [tuple(news(play(check, sentences[8], 1)[0])) for _ in range(12)]
    assert len(set(starts)) == 12
    # Any short sentence can be the first one, not only a few.
    assert len({start[0] for start in starts}) >= 6


# Step by step


def at(reader, sentences, chapter, sentence, **options):
    """The exercise at the first question about this sentence."""
    check = Check(reader(script=seeded(1), **options).open(f"#{chapter}"))
    play(check, sentences[chapter], 100, stop=sentence)
    expect(check.dialog).to_contain_text(
        re.compile(rf"John {sentence.rsplit(':', 1)[0]} · \d of 5")
    )
    return check


def words(check):
    return check.dialog.locator("[lang=grc] button")


def test_john_3_16(reader, sentences):
    check = at(reader, sentences, 3, "3:16:1")
    check.question("Which is the main verb?")
    expect(words(check)).to_have_count(25)
    expect(check.status).to_have_text(START)
    for word, reason in [
        ("κόσμον,", "Not a verb."),
        ("ἔδωκεν,", "ἔδωκεν stands in the clause that ὥστε opens."),
        (
            "πιστεύων",
            "πιστεύων is a participle: it describes, it is not a main verb.",
        ),
        ("ἀπόληται", "ἀπόληται stands in the clause that ἵνα opens."),
        ("ἔχῃ", "ἔχῃ stands in the clause that ἵνα opens."),
    ]:
        button = words(check).get_by_text(word, exact=True)
        button.click()
        expect(check.status).to_have_text(f"✗ Incorrect. {reason}")
        expect(button).to_be_disabled()
        # On the question, or on a word that is still open.
        focus = check.r.in_focus()
        assert focus == "Which is the main verb?" or focus in sentences[3]["3:16:1"].words
    check.button("ἠγάπησεν").click()

    check.question("What does ὥστε bring in?")
    expect(check.dialog).to_contain_text("✓ Correct: ἠγάπησεν")
    # The next question starts clean.
    expect(check.status).to_have_text("")
    check.button("Reason: why?").click()
    expect(check.status).to_have_text(
        "✗ Incorrect. Reason would answer “why?”. Try that question on the sentence."
    )
    expect(check.button("Reason: why?")).to_be_disabled()
    check.button("Result: with what outcome?").click()

    check.question("What does ἵνα bring in?")
    expect(check.dialog).to_contain_text("✓ Correct: result")
    expect(check.button("Reason: why?")).to_be_enabled()
    check.button("Purpose: what for?").click()

    expect(check.heading("The sentence at a glance")).to_be_visible()
    expect(check.dialog).to_contain_text("✓ Correct: purpose")
    rows = check.dialog.get_by_role("listitem")
    expect(rows).to_have_text(
        [
            re.compile(
                r"^\s*οὕτως γὰρ ἠγάπησεν ὁ Θεὸς τὸν κόσμον,\s*main statement\s*$", re.IGNORECASE
            ),
            re.compile(r"^\s*ὥστε .* ἔδωκεν,\s*result\s*$"),
            re.compile(r"^\s*ἵνα .* ἀπόληται\s*purpose\s*$"),
            re.compile(r"^\s*ἀλλ.* αἰώνιον\.\s*goes on\s*$"),
        ]
    )
    check.button("Back to the text").click()
    check.expect_closed()
    expect(check.entry).to_be_focused()


@pytest.mark.parametrize(("chosen", "other"), [("content", "reason"), ("reason", "content")])
def test_john_3_19_is_an_open_question(reader, sentences, chosen, other):
    check = at(reader, sentences, 3, "3:19:1")
    check.question("This sentence has two main verbs. Find both.")
    check.button("ἐστιν").click()
    expect(check.status).to_have_text(MORE)
    # The same word again is no second verb.
    check.button("ἐστιν").click()
    check.question("This sentence has two main verbs. Find both.")
    expect(check.status).to_have_text(MORE)
    assert check.r.in_focus()
    check.button("ἦν").click()
    check.question("What does ὅτι bring in?")
    check.option(chosen + ": " + KINDS[chosen]).click()
    for told in [
        f"✓ Correct: {chosen}",
        "It is an open question",
        f"You chose {chosen}. Others read it as {other}.",
        "Does ὅτι tell what αὕτη stands for, or does it give a reason?",
    ]:
        expect(check.dialog).to_contain_text(told)
    check.button("Go on").click()
    expect(check.heading("The sentence at a glance")).to_be_visible()
    expect(check.dialog).to_contain_text("content or reason")
    expect(check.dialog).not_to_contain_text("✓")


@pytest.mark.parametrize(
    ("chapter", "sentence", "word", "reason"),
    [
        (
            3,
            "3:30:1",
            "αὐξάνειν,",
            "αὐξάνειν is an infinitive: it depends on another word, it is not a main verb.",
        ),
        (
            3,
            "3:34:1",
            "ἀπέστειλεν",
            "ἀπέστειλεν stands in a clause that is only a part of another one.",
        ),
    ],
)
def test_an_infinitive_and_a_verb_inside_a_phrase(
    reader, sentences, chapter, sentence, word, reason
):
    check = at(reader, sentences, chapter, sentence)
    check.button(word).click()
    expect(check.status).to_have_text(f"✗ Incorrect. {reason}")


@pytest.mark.parametrize(
    ("chapter", "verse", "pointer", "reason"),
    [
        (16, 32, "ἰδοὺ", "ἰδοὺ points (“look!”)."),
        (3, 26, "ἴδε", "ἴδε points (“look!”)."),
        (21, 12, "Δεῦτε", "Δεῦτε points (“come!”)."),
    ],
)
def test_a_word_that_points_is_no_main_verb(reader, tmp_path, chapter, verse, pointer, reason):
    path = copy_of_the_page(tmp_path).with_name(f"{chapter:02}.json")
    data = chapter_file(chapter)
    greek = data["verses"][verse - 1]["greek"]
    [n] = [n for n, w in enumerate(greek, 1) if bare(w["text"]) == pointer]
    [s] = [
        s for s in data["sentences"] if [verse, n] in [w for c in s["clauses"] for w in c["words"]]
    ]
    # Written here, so that the test does not depend on what the chapter says of the word.
    s["main"] = [w for w in s["main"] if w != [verse, n]]
    s["verbs"] = [v for v in s["verbs"] if v["word"] != [verse, n]]
    s["verbs"].append({"word": [verse, n], "why": "pointer"})
    assert s["main"]
    path.write_text(json.dumps(data), encoding="utf-8")
    build_page(tmp_path)
    check = Check(reader(script=seeded(1)).open(f"#{chapter}", page=tmp_path / "index.html"))
    play(check, fitting(data), 100, stop=s["id"])
    words(check).get_by_text(greek[n - 1]["text"], exact=True).click()
    expect(check.status).to_have_text(f"✗ Incorrect. {reason} It is not a main verb.")


CONTRAST = r"""() => {
  const rgb = color => color.match(/[\d.]+/g).map(Number);
  const light = c => c.slice(0, 3).map(x => x / 255)
    .map(x => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4)
    .reduce((sum, x, i) => sum + x * [.2126, .7152, .0722][i], 0);
  return paint => {
    const [ink, dimmed, under] = paint.split(' / '), a = rgb(ink), b = rgb(under);
    const seen = a.slice(0, 3).map((x, i) => x * dimmed + b[i] * (1 - dimmed));
    const [hi, lo] = [light(seen), light(b)].sort((x, y) => y - x);
    return (hi + .05) / (lo + .05);
  };
}"""


def test_the_clause_stands_out_and_the_rest_steps_back(reader, sentences):
    check = at(reader, sentences, 3, "3:16:1")
    check.button("ἠγάπησεν").click()
    check.question("What does ὥστε bring in?")
    contrasts = check.page.evaluate(
        "() => {" + LOOK + f"const contrast = ({CONTRAST})();"
        "return painted(greek()).map(w => contrast(w.paint)); }"
    )
    rest = contrasts[:7] + contrasts[13:]
    assert min(contrasts[8:13]) >= 7
    assert max(rest) < min(contrasts[8:13]) / 2
    # The linking word itself is easy to read, whatever is under it.
    assert contrasts[7] >= 4.5


def test_a_double_click_answers_one_question(reader, sentences):
    check = at(reader, sentences, 3, "3:16:1")
    check.button("ἠγάπησεν").dblclick()
    check.question("What does ὥστε bring in?")
    expect(check.status).to_have_text("")
    for option in OPTIONS:
        expect(check.button(option)).to_be_enabled()
    check.button("Result: with what outcome?").dblclick()
    check.question("What does ἵνα bring in?")
    expect(check.status).to_have_text("")


# The way out


def test_the_result_leads_to_the_verse(reader, sentences):
    check = Check(reader(script=seeded(1)).open("#3"))
    [r] = play(check, sentences[3], 1, words="one", at=[3])
    [name] = r["end"]["rows"][0]["verses"]
    verse = int(name.split(":")[1])
    check.link(name).click()
    check.expect_closed()
    check.r.frames()
    assert check.page.evaluate("location.hash") == f"#3:{verse}"
    expect(check.r.greek(verse, 1)).to_be_focused()
    assert check.r.lit() == []


def test_a_new_start_forgets_the_old_round(reader, sentences):
    check = Check(reader(script=seeded(1)).open("#3"))
    own = sentences[3]
    play(check, own, 20, stop="3:16:1", words="one")
    [r] = play(check, own, 1)
    assert not any(it["back"] for it in r["came"])
    assert r["end"]["head"] == "5 of 5 right the first time"


def test_the_exercise_stores_only_what_went_wrong(reader, sentences):
    records = {"tripla-john-3": {"open": [1], "mine": ["Był człowiek"]}, "tripla-lang": "en"}
    check = Check(reader(script=seeded(1)).seed(records).open("#3"))
    stored = check.r.storage()
    play(check, sentences[3], 2, words="one", kinds="one")
    check.button("Back to the text").click()
    assert {write[1] for write in check.r.writes()} == {KEY}
    assert {k: v for k, v in check.r.storage().items() if k != KEY} == stored
    assert check.page.evaluate("Object.keys(sessionStorage).length") == 0


# The keyboard and the widths


def press_on(check, target, key):
    """Goes to a button with Tab alone and presses the key."""
    for _ in range(90):
        if target.evaluate("e => e === document.activeElement"):
            break
        check.page.keyboard.press("Tab")
    expect(target).to_be_focused()
    check.page.keyboard.press(key)


def test_a_round_from_the_keyboard(reader, sentences):
    check = Check(reader(script=seeded(1)).open("#3"))
    own = {(s.place, " ".join(s.words)): s for s in sentences[3].values()}
    assert check.entry.count() == 1
    check.entry.press("Enter")
    assert check.choice(BACKBONE).count() == 1
    press_on(check, check.choice(BACKBONE), "Enter")
    came = 0
    while not check.button("Another round").count():
        expect(words(check).first).to_be_visible()
        text = " ".join(words(check).all_inner_texts())
        place = check.dialog.get_by_text(re.compile(r"^John \d+:\d+ · ")).inner_text()
        s = own[place.split(" · ")[0], text]
        came += 1
        if came == 1:
            i = next(iter(s.reasons))
            press_on(check, words(check).nth(i), "Space")
            expect(words(check).nth(i)).to_be_disabled()
            assert check.r.in_focus()
        for i in s.main:
            press_on(check, words(check).nth(i), "Enter")
        for link in s.asked:
            press_on(check, check.option(f"{link.kinds[0]}: {KINDS[link.kinds[0]]}"), "Space")
            if len(link.kinds) > 1:
                press_on(check, check.button("Go on"), "Enter")
        expect(check.heading("The sentence at a glance")).to_be_visible()
        on = check.button("Next sentence").or_(check.button("See the result"))
        # The way on has the focus already.
        expect(on).to_be_focused()
        check.page.keyboard.press("Enter")
    assert came == 6
    expect(check.heading("4 of 5 right the first time")).to_be_visible()
    expect(check.button("Another round")).to_be_focused()


@pytest.mark.parametrize("width", WIDTHS)
def test_every_view_fits_the_window(reader, sentences, width):
    check = Check(reader(script=seeded(1), width=width, height=800).open("#19")).open()
    box = check.r.box(check.dialog)
    assert (box["x"], box["y"], box["width"], box["height"]) == (0, 0, width, 800)
    faults = "() => {" + LOOK + "return allFaults(); }"
    assert check.page.evaluate(faults) == []
    for r in play(check, sentences[19], 7, layout=True, words="one", kinds="one"):
        views = [r["end"]]
        for it in r["came"]:
            views += [it["verbs"], *it["links"], it["glance"]]
            views += [view["open"] for view in it["links"] if "open" in view]
        assert [fault for view in views for fault in view["faults"]] == []


# The line of the result, and where the focus goes

SIZES = [(375, 667), (1440, 900), (1920, 1080), (2560, 1440)]
# Three views of the exercise in which there is something to answer: long and short sentences.
ASKED = {
    "a word, 3:16": (3, "3:16:1", []),
    "a word, 6:22": (6, "6:22:1", []),
    "a link, 3:16": (3, "3:16:1", ["ἠγάπησεν"]),
    "a link, 3:19": (3, "3:19:1", ["ἐστιν", "ἦν"]),
}

# The answers that can be seen, wherever the view is scrolled to, and what lies over them.
COVERED = (
    "async () => {"
    + LOOK
    + r"""
  const answers = all('[lang=grc] button, button').filter(b => b.closest('[lang]').lang === 'grc'
    || /^[A-Z][a-z]+: .*\?$/.test(text(b)));
  let scroller = answers[0];
  while (!/auto|scroll/.test(getComputedStyle(scroller).overflowY))
    scroller = scroller.parentElement;
  const found = new Set(), frame = () => new Promise(requestAnimationFrame);
  // What lets a click through can still be painted over an answer.
  const solid = document.createElement('style');
  solid.textContent = 'dialog * { pointer-events: auto !important }';
  const opaque = e => !/^rgba\(.*, 0\)$/.test(getComputedStyle(e).backgroundColor);
  for (let y = 0; ; y += 40) {
    scroller.scrollTop = y;
    await frame();
    const seen = scroller.getBoundingClientRect();
    const points = [];
    // A word that is broken over two lines has two boxes.
    for (const b of answers) for (const r of b.getClientRects()) {
      const top = Math.max(r.top, seen.top) + 3, bottom = Math.min(r.bottom, seen.bottom) - 3;
      for (let py = top; py <= bottom; py += 6)
        for (let px = r.left + 3; px < r.right - 3; px += 6) points.push([b, px, py]);
    }
    const tell = (b, over) => {
      if (over && !b.contains(over)) found.add(`${text(b)} under ${over.outerHTML.slice(0, 60)}`);
    };
    for (const [b, px, py] of points) tell(b, document.elementFromPoint(px, py));
    document.head.append(solid);
    for (const [b, px, py] of points) {
      const stack = document.elementsFromPoint(px, py);
      tell(b, stack.slice(0, stack.indexOf(b)).filter(e => !b.contains(e)).find(opaque));
    }
    solid.remove();
    if (scroller.scrollTop < y) break;
  }
  return {answers: answers.length, covered: [...found]};
}"""
)


def asked_at(reader, sentences, view, size):
    chapter, sentence, found = ASKED[view]
    check = at(reader, sentences, chapter, sentence, width=size[0], height=size[1])
    for word in found:
        check.button(word).click()
    return check, sentences[chapter][sentence]


def wrong_answers(check, sentence, view):
    if view.startswith("a word"):
        return [words(check).nth(i) for i in sentence.reasons]
    wrong = [kind for kind in KINDS if kind not in sentence.links[0].kinds]
    return [check.option(f"{kind}: {KINDS[kind]}") for kind in wrong]


@pytest.mark.parametrize("size", SIZES, ids=str)
@pytest.mark.parametrize("view", ASKED)
def test_nothing_covers_an_answer_while_there_is_no_result(reader, sentences, view, size):
    check, _ = asked_at(reader, sentences, view, size)
    seen = check.page.evaluate(COVERED)
    assert seen["answers"] >= 7
    assert seen["covered"] == []


# Where the answers stand in the view, whatever part of it is scrolled into the window.
STAND = r"""d => {
  let place = d.querySelector('[role=status]');
  while (!/auto|scroll/.test(getComputedStyle(place).overflowY)) place = place.parentElement;
  return [...d.querySelectorAll('button')].filter(b => place.contains(b)).map(b => {
    const r = b.getBoundingClientRect();
    return [r.left, r.top + place.scrollTop];
  });
}"""


def expect_still(before, after):
    assert len(before) == len(after)
    moved = [
        (a, b)
        for a, b in zip(before, after, strict=True)
        if max(abs(x - y) for x, y in zip(a, b, strict=True)) > 0.5
    ]
    assert moved == []


@pytest.mark.parametrize("size", SIZES, ids=str)
@pytest.mark.parametrize("view", ASKED)
def test_the_answers_do_not_move_when_a_result_appears(reader, sentences, view, size):
    check, sentence = asked_at(reader, sentences, view, size)
    before = check.dialog.evaluate(STAND)
    for answer in wrong_answers(check, sentence, view)[:4]:
        answer.click()
        expect(check.status).to_contain_text("✗ Incorrect.")
        expect_still(before, check.dialog.evaluate(STAND))


# Every line of text beside a sign: its size, and how far its baseline is from that of the sign.
BESIDE = r"""d => {
  const nodes = [], walker = document.createTreeWalker(d, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) if (walker.currentNode.data.trim()) nodes.push(walker.currentNode);
  const measure = n => {
    const probe = document.createElement('span');
    probe.style.cssText = 'display:inline-block;width:0;height:0;padding:0;margin:0;border:0';
    n.before(probe);
    const y = probe.getBoundingClientRect().bottom;
    probe.remove();
    return {text: n.data.trim(), size: getComputedStyle(n.parentElement).fontSize, y};
  };
  return nodes.filter(n => /[✓✗]/.test(n.data)).map(n => {
    let line = n.parentElement;
    while (getComputedStyle(line).display.startsWith('inline')) line = line.parentElement;
    return nodes.filter(m => line.contains(m)).map(measure);
  });
}"""


def expect_one_line(check, sign, *texts):
    [line] = check.dialog.evaluate(BESIDE)
    whole = " ".join(part["text"] for part in line)
    assert whole.startswith(sign) and all(text in whole for text in texts), whole
    assert len({part["size"] for part in line}) == 1, line
    assert max(p["y"] for p in line) - min(p["y"] for p in line) < 0.6, line


def test_the_sign_stands_on_the_line_of_its_text(reader, sentences):
    check, sentence = asked_at(reader, sentences, "a word, 3:16", (1440, 900))
    words(check).nth(0).click()
    expect_one_line(check, "✗ Incorrect.", "Not a verb.")
    check.button("πιστεύων").click()
    expect_one_line(check, "✗ Incorrect.", "is a participle")
    check.button("ἠγάπησεν").click()
    expect_one_line(check, "✓ Correct:", "ἠγάπησεν")
    check.option("time: when?").click()
    lines = check.dialog.evaluate(BESIDE)
    assert len(lines) == 2
    for line in lines:
        assert len({part["size"] for part in line}) == 1, line
        assert max(p["y"] for p in line) - min(p["y"] for p in line) < 0.6, line


def test_the_sign_of_one_more_verb_stands_on_its_line(reader, sentences):
    check = at(reader, sentences, 3, "3:19:1")
    check.button("ἐστιν").click()
    expect_one_line(check, "✓ Correct.", "One more.")


# The result: whether all its lines are in sight, and the answers that show through it.
RESULT = r"""d => {
  const status = d.querySelector('[role=status]'), box = status.getBoundingClientRect();
  let place = status;
  while (!/auto|scroll/.test(getComputedStyle(place).overflowY)) place = place.parentElement;
  const seen = place.getBoundingClientRect(), range = document.createRange(), faults = [];
  range.selectNodeContents(status);
  const lines = [...range.getClientRects()];
  if (lines.some(r => r.top < seen.top - .5 || r.bottom > Math.min(seen.bottom, innerHeight) + .5
      || r.left < 0 || r.right > innerWidth)) faults.push('out of sight');
  let solid = 1;
  for (let e = status; e !== place; e = e.parentElement) solid *= getComputedStyle(e).opacity;
  const alpha = getComputedStyle(status).backgroundColor.match(/^rgba\(.*, ([\d.]+)\)$/);
  if (alpha) solid *= alpha[1];
  for (const r of lines) for (let x = r.left + 2; x < r.right; x += 6)
    for (let y = r.top + 2; y < r.bottom; y += 4) {
      const all = document.elementsFromPoint(x, y);
      if (!status.contains(all[0])) faults.push('covered');
      if (solid < 1 && all.some(e => e.closest('button'))) faults.push('an answer shows through');
    }
  return {tops: new Set(lines.map(r => Math.round(r.bottom / 8))).size, height: box.height,
    faults: [...new Set(faults)]};
}"""


@pytest.mark.parametrize("view", ASKED)
def test_a_result_of_two_lines_is_in_sight_on_a_phone(reader, sentences, view):
    check, sentence = asked_at(reader, sentences, view, (375, 667))
    lines = set()
    for answer in wrong_answers(check, sentence, view):
        answer.click()
        expect(answer).to_be_disabled()
        check.r.frames()
        result = check.dialog.evaluate(RESULT)
        assert result["faults"] == [], check.status.inner_text()
        lines.add(result["tops"])
    assert max(lines) >= 2


@pytest.mark.parametrize("view", ["a word, 3:16", "a link, 3:16"])
def test_the_focus_goes_to_the_next_open_answer(reader, sentences, view):
    check, sentence = asked_at(reader, sentences, view, (1440, 900))
    if view.startswith("a word"):
        # οὕτως γὰρ ἠγάπησεν ὁ Θεὸς τὸν κόσμον, ὥστε
        answers, order = words(check), [(4, 5), (3, 5), (1, 2), (6, 7), (5, 7)]
    else:
        answers = check.dialog.locator("button").filter(has_text=re.compile(r"^[A-Z]\w+: "))
        # Result is the right one.
        order = [(3, 4), (2, 4), (0, 1), (4, 5)]
    for wrong, following in order:
        answers.nth(wrong).click()
        expect(answers.nth(wrong)).to_be_disabled()
        expect(answers.nth(following)).to_be_focused()


@pytest.mark.parametrize("view", ["a word, 3:16", "a link, 3:16"])
def test_after_the_last_answer_the_focus_goes_to_the_first_open_one(reader, sentences, view):
    check, _ = asked_at(reader, sentences, view, (1440, 900))
    if view.startswith("a word"):
        answers = words(check)
    else:
        answers = check.dialog.locator("button").filter(has_text=re.compile(r"^[A-Z]\w+: "))
    answers.first.click()
    answers.last.click()
    expect(answers.last).to_be_disabled()
    expect(answers.nth(1)).to_be_focused()


def test_a_verb_that_is_found_is_no_open_answer(reader, sentences):
    check = at(reader, sentences, 3, "3:19:1")
    # αὕτη δέ ἐστιν ἡ
    check.button("ἐστιν").click()
    check.button("δέ").click()
    expect(words(check).nth(3)).to_be_focused()


# The term of the textbooks


def test_no_verb_of_the_page_carries_a_sentence():
    before, chapters, after = split_page()
    # Of what is written by hand: the description of the page, its texts and its comments. The
    # word may stand in the data, where people carry things: only hints and notes speak of verbs.
    lines = after.split("\n")
    [notes] = [line for line in lines if line.startswith("const Z=")]
    by_hand = before + "\n".join(line for line in lines if line != notes)
    assert re.findall(r".{0,60}\bcarr(?:y|ies|ied|ying)\b.{0,60}", by_hand, re.IGNORECASE) == []
    hints = [hint[2] for verses in chapters for verse in verses for hint in verse["h"]]
    picture = r"\bcarr(?:y|ies)\b[^.]*\b(?:sentence|clause)"
    assert [text for text in [*hints, notes] if re.search(picture, text, re.IGNORECASE)] == []


# Who made it


def test_the_sources_say_who_made_the_kinds_of_link(reader):
    footer = reader().open().page.get_by_role("contentinfo")
    about = footer.get_by_text(re.compile("kinds of link", re.IGNORECASE))
    expect(about).to_have_count(1)
    expect(about).to_contain_text("Claude, an AI model")
    expect(about).to_contain_text(re.compile("no teacher has checked them", re.IGNORECASE))
    expect(footer).to_contain_text(re.compile("syntax trees", re.IGNORECASE))


def test_the_sources_say_how_the_sentences_are_divided(reader):
    footer = reader().open().page.get_by_role("contentinfo")
    about = footer.locator("p").filter(has_text="sentences and clauses")
    expect(about).to_have_count(1)
    expect(about).to_contain_text("rules of this project")
    expect(about).to_contain_text("MACULA")
    expect(about).to_contain_text(re.compile("no teacher has checked", re.IGNORECASE))
