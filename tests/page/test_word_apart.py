"""The exercise "Take a word apart": every form of the Gospel, and all that each of them can be."""

import re
import unicodedata

import pytest
from playwright.sync_api import expect

from backbone_player import GREEN
from exercises import APART, Check, once_per_chapter, seeded
from grammar import QUESTIONS, Gospel, bare, forms_to_ask, letters, parsing, words_to_match
from reader import RED
from test_find_the_backbone import STAND, expect_one_line, expect_still

CHAPTERS = range(1, 22)
CASE = "Which case?"
FORM = "Which form of the verb?"
# What the result calls a question that was missed.
MISSED = dict(
    zip(
        QUESTIONS,
        [
            "part of speech",
            "form of the verb",
            "tense",
            "voice",
            "person and number",
            "case",
            "number and gender",
            "number",
        ],
        strict=True,
    )
)

# A form, a chapter that has it, and the answers in order; after a plus what the page adds:
# "This form can also be ...". Spelled out, so that a mistake in grammar.py would show here.
RULES = """
Neuter: nominative = accusative
  τέκνα 1: noun; nominative + accusative; plural, neuter
  σημεῖα 2: noun; accusative + nominative; plural, neuter
  λόγον 5: noun; accusative; singular, masculine
Genitive and dative, not of nouns: masculine = neuter
  ἐκείνου 18: pronoun; genitive; singular, masculine + singular, neuter
  τούτου 8: pronoun; genitive; singular, masculine + singular, neuter
  τεθεραπευμένῳ 5: verb; participle; perfect; passive + middle; dative; singular, masculine + singular, neuter
  κόσμου 1: noun; genitive; singular, masculine
  ἐμαυτοῦ 5: pronoun; genitive; singular, masculine
  σεαυτοῦ 8: pronoun; genitive; singular, masculine
  σεαυτῷ 17: pronoun; dative; singular, masculine
Genitive plural of pronouns, adjectives in -ος and participles in -μένων: all genders
  ὧν 7: pronoun; genitive; plural, neuter + plural, masculine + plural, feminine
  πτωχῶν 12: adjective; genitive; plural, masculine + plural, feminine + plural, neuter
  ἰδίων 8: adjective; genitive; plural, neuter + plural, masculine + plural, feminine
  πάντων 13: adjective; genitive; plural, masculine + plural, neuter
  ἀνακειμένων 12: verb; participle; present; genitive; plural, masculine + plural, feminine + plural, neuter
  κεκλεισμένων 20: verb; participle; perfect; passive + middle; genitive; plural, feminine + plural, masculine + plural, neuter
  ἀκολουθησάντων 1: verb; participle; aorist; active; genitive; plural, masculine + plural, neuter
Adjectives in -ος, form in -ον, and participles in -μενον
  καλὸν 2: adjective; accusative + nominative; singular, masculine + singular, neuter
  ἀληθινὸν 1: adjective; nominative + accusative; singular, neuter
  ἄλλον 14: adjective; accusative; singular, masculine
  ἐρχόμενον 1: verb; participle; present; accusative + nominative; singular, masculine + singular, neuter
  κείμενον 20: verb; participle; present; accusative + nominative; singular, neuter + singular, masculine
  γεγραμμένον 6: verb; participle; perfect; passive + middle; nominative + accusative; singular, neuter
  μένον 1: verb; participle; present; active; accusative + nominative; singular, neuter
  μεῖζόν 10: adjective; nominative + accusative; singular, neuter
  πλέον 21: adjective; accusative + nominative; singular, neuter
Participles in -τα, τίνα and τινα
  ἔχοντα 11: verb; participle; present; active; accusative + nominative; singular, masculine + plural, neuter
  περισσεύσαντα 6: verb; participle; aorist; active; accusative + nominative; plural, neuter + singular, masculine
  τίνα 6: pronoun; accusative + nominative; singular, masculine + singular, feminine + plural, neuter
  τινα 13: pronoun; accusative + nominative; singular, masculine + singular, feminine + plural, neuter
  ἱμάντα 1: noun; accusative; singular, masculine
Nouns in -εις: nominative = accusative
  ἱερεῖς 1: noun; accusative + nominative; plural, masculine
  ἀρχιερεῖς 11: noun; nominative + accusative; plural, masculine
  ὑμεῖς 4: pronoun; nominative; plural
Feminine in -ας: genitive singular = accusative plural
  ἁμαρτίας 8: noun; accusative + genitive; plural, feminine
  ἀληθείας 1: noun; genitive + accusative; singular, feminine
  ὑδρίας 2: noun; accusative + genitive; plural, feminine
  θύρας 10: noun; genitive + accusative; singular, feminine
  περιστερὰς 2: noun; accusative; plural, feminine
  τραπέζας 2: noun; accusative; plural, feminine
A vocative equal to the dictionary form can be nominative, and not the other way round
  θυγάτηρ 12: noun; vocative + nominative; singular, feminine
  τεκνία 13: noun; vocative + nominative + accusative; plural, neuter
  παιδία 21: noun; vocative + nominative + accusative; plural, neuter
  κύριε 4: noun; vocative; singular, masculine
  ἄνθρωπος 1: noun; nominative; singular, masculine
Present, 2nd person plural: indicative = imperative
  πιστεύετε 3: verb; indicative + imperative; present; active; 2nd person plural
  φέρετε 2: verb; imperative + indicative; present; active; 2nd person plural
  δύνασθε 5: verb; indicative + imperative; present; 2nd person plural
  ἐστὲ 8: verb; indicative; present; 2nd person plural
Present, 1st person singular in -ω: indicative = subjunctive
  λέγω 1: verb; indicative + subjunctive; present; active; 1st person singular
  ποιῶ 4: verb; subjunctive + indicative; present; active; 1st person singular
  ὦ 9: verb; subjunctive; present; 1st person singular
  δίδωμι 10: verb; indicative; present; active; 1st person singular
Present, 2nd person singular in -ῃ, not active: indicative = subjunctive
  ἐργάζῃ 6: verb; indicative + subjunctive; present; 2nd person singular
  ἀποκρίνῃ 18: verb; indicative + subjunctive; present; 2nd person singular
Present of verbs in -άω: indicative = subjunctive
  ἀγαπᾷ 3: verb; indicative + subjunctive; present; active; 3rd person singular
  ἐρωτᾷς 18: verb; indicative + subjunctive; present; active; 2nd person singular
  ἀγαπᾶτε 13: verb; subjunctive + indicative + imperative; present; active; 2nd person plural
  φιλεῖς 21: verb; indicative; present; active; 2nd person singular
In -σω: aorist subjunctive = future indicative
  λύσω 1: verb; subjunctive + indicative; aorist; active; 1st person singular
  ἐρωτήσω 14: verb; indicative + subjunctive; future; active; 1st person singular
  θήσω 13: verb; indicative; future; active; 1st person singular
  ἀφήσω 14: verb; indicative; future; active; 1st person singular
  δώσω 4: verb; indicative; future; active; 1st person singular
  ἀπολέσω 6: verb; subjunctive + indicative; aorist; active; 1st person singular
  κατηγορήσω 5: verb; indicative + subjunctive; future; active; 1st person singular
  ἐμφανίσω 14: verb; indicative + subjunctive; future; active; 1st person singular
Imperfect in -ον, -ουν, -ων, second aorist in -ον: 1st person singular = 3rd person plural
  ἔλεγον 4: verb; indicative; imperfect; active; 3rd person plural + 1st person singular
  ἐτήρουν 17: verb; indicative; imperfect; active; 1st person singular + 3rd person plural
  ἠρώτων 4: verb; indicative; imperfect; active; 3rd person plural + 1st person singular
  ἔλαβον 1: verb; indicative; aorist; active; 3rd person plural + 1st person singular
  εἶπαν 1: verb; indicative; aorist; active; 3rd person plural
  ἔγνων 17: verb; indicative; aorist; active; 1st person singular
In -ουσι(ν): 3rd person plural = a participle, dative plural
  λέγουσιν 7: verb; indicative + participle; present; active; 3rd person plural
  ἀκούσουσιν 5: verb; indicative + participle; future; active; 3rd person plural
  πιστεύουσιν 1: verb; participle + indicative; present; active; dative; plural, masculine + plural, neuter
  εἰσὶν 6: verb; indicative; present; 3rd person plural
Present, imperfect, perfect, pluperfect: middle = passive
  κρίνεται 3: verb; indicative; present; passive + middle; 3rd person singular
  ἀπολλυμένην 6: verb; participle; present; middle + passive; accusative; singular, feminine
  ἐγεννήθησαν 1: verb; indicative; aorist; passive; 3rd person plural
Two rules, one after the other
  γεγραμμένον 2: verb; participle; perfect; middle + passive; nominative + accusative; singular, neuter
Met elsewhere in John as something else
  δόξῃ 16: noun + verb; dative; singular, feminine
  ἀληθής 5: adjective; nominative; singular, feminine + singular, masculine
  ἦτε 9: verb; indicative + subjunctive; imperfect; 2nd person plural
  ἦτε 14: verb; subjunctive + indicative; present; 2nd person plural
"""


def cases():
    for line in RULES.strip().splitlines():
        if not line.startswith(" "):
            rule = line
            continue
        form, chapter, answers = re.fullmatch(r"  (\S+) (\d+): (.*)", line).groups()
        steps = [step.split(" + ") for step in answers.split("; ")]
        yield pytest.param(form, int(chapter), steps, id=f"{rule}: {form}")


CASES = list(cases())


@pytest.fixture(scope="module")
def grammar(john):
    return Gospel(john)


@pytest.fixture(scope="module")
def played(browser, john):
    """Every form of a chapter taken apart, and one round more. Answers are
    given by chance, but the forms of the rules take the way that the rules describe."""

    def play(check, chapter):
        prefer = {
            letters(form): [step[0] for step in steps]
            for form, n, steps in (case.values for case in CASES)
            if n == chapter
        }
        rounds = -(-len(forms_to_ask(john[chapter])) // 5) + 1
        return check.take_apart(rounds, prefer=prefer, layout=True, seed=chapter)

    return once_per_chapter(browser, play)


def entry(verses, word):
    """The Greek word of the data that the page has marked, and its verse."""
    [v] = [v for v in verses if " ".join(w["text"] for w in v["greek"]) == word["verse"]]
    return v["greek"][word["n"]], v["verse"]


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_every_form_of_a_chapter_comes_once_and_then_they_start_again(john, played, chapter):
    forms = set(forms_to_ask(john[chapter]))
    *rounds, again = played(chapter)
    came = [letters(w["marked"][0]) for r in rounds for w in r["words"]]
    assert len(came) == len(set(came))
    assert set(came) == forms
    # Five in a round, and fewer only in the last one.
    assert {len(r["words"]) for r in rounds[:-1]} == {5}
    assert len(again["words"]) == 5
    assert {letters(w["marked"][0]) for w in again["words"]} <= forms


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_a_round_mixes_the_parts_of_speech(john, played, chapter):
    first = played(chapter)[0]["words"]
    kinds = {parsing(entry(john[chapter], w)[0]["form"]).kind for w in first}
    assert len(kinds) >= 3


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_the_word_is_marked_in_its_verse_and_shown_alone(john, played, chapter):
    for r in played(chapter):
        for i, w in enumerate(r["words"], 1):
            greek, _ = entry(john[chapter], w)
            [marked] = w["marked"]
            assert letters(marked) == letters(greek["text"])
            assert not re.search(r"[.,·;()—]", marked)
            assert marked in w["large"]
            assert w["place"] == f"{i} of {len(r['words'])}"


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_whatever_the_form_allows_is_right_and_nothing_else(john, grammar, played, chapter):
    order = list(QUESTIONS)
    for w in (w for r in played(chapter) for w in r["words"]):
        greek, _ = entry(john[chapter], w)
        own = parsing(greek["form"])
        # What the answers so far leave.
        possible = grammar.parsings(greek["text"])
        after = 0
        for asked in w["questions"]:
            q, where = asked["q"], (chapter, greek["text"], asked)
            here = {p for p in possible if own not in possible or p == own}
            expected = {next(x for x in order[after:] if x in p.answers()) for p in here}
            assert q in expected, where
            after = order.index(q) + 1
            right = {asked["right"], *asked["also"]}
            assert right == {p.answers()[q] for p in possible}, where
            assert len(right) == 1 + len(asked["also"]), where
            assert not right & set(asked["wrong"]), where
            # Up to four options, in the order of the tables; this verse's answer among them.
            offered, table = asked["shown"], QUESTIONS[q]
            assert offered == [a for a in table if a in offered], where
            assert len(offered) == min(4, len(set(table) - {"vocative"} | set(offered))), where
            assert "vocative" not in offered or "vocative" in right, where
            assert own not in possible or own.answers()[q] in offered, where
            possible = {p for p in possible if p.answers()[q] == asked["right"]}
        assert all(not set(order[after:]) & set(p.answers()) for p in possible), (chapter, w)


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_a_word_ends_with_its_parsing_dictionary_form_and_meaning(john, played, chapter):
    for w in (w for r in played(chapter) for w in r["words"]):
        greek, _ = entry(john[chapter], w)
        answers = [asked["right"] for asked in w["questions"]]
        other = answers != list(parsing(greek["form"]).answers().values())
        for told in (greek["form"], greek["lemma"], greek["meaning"]):
            assert told in w["end"]
        assert (f"In this verse: {greek['form']}" in w["end"]) == other
        assert (f"Your answer, {', '.join(answers)}, fits the form too." in w["end"]) == other
        assert ("fits the form too" in w["end"]) == other


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_the_result_counts_first_tries_and_names_what_was_missed(john, played, chapter):
    for r in played(chapter):
        asked = [q for w in r["words"] for q in w["questions"]]
        good = sum(not q["wrong"] for q in asked)
        assert r["heading"] == f"{good} of {len(asked)} answers right at the first try"
        missed = [w for w in r["words"] if any(q["wrong"] for q in w["questions"])]
        assert len(r["rows"]) == len(missed)
        for w, row in zip(missed, r["rows"], strict=True):
            greek, verse = entry(john[chapter], w)
            names = "; ".join(MISSED[q["q"]] for q in w["questions"] if q["wrong"])
            assert row["text"].startswith(w["marked"][0])
            assert greek["form"] in row["text"]
            assert re.search(f"Missed: {names}(?! ?[;a-z])", row["text"])
            assert row["verses"] == [f"John {chapter}:{verse}"]


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_no_step_loses_the_focus_or_leaves_a_phone_screen(played, chapter):
    for r in played(chapter):
        assert r["faults"] == []
        assert [fault for w in r["words"] for fault in w["faults"]] == []


@pytest.mark.parametrize(("form", "chapter", "steps"), CASES)
def test_a_rule_and_its_counterexample(played, form, chapter, steps):
    [asked] = [
        w["questions"]
        for r in played(chapter)[:-1]
        for w in r["words"]
        if letters(w["marked"][0]) == letters(form)
    ]
    assert [q["right"] for q in asked] == [right for right, *_ in steps]
    assert [sorted(q["also"]) for q in asked] == [sorted(also) for _, *also in steps]


# One word, step by step


def at(reader, chapter, form, **options):
    """The exercise at the first question about this form."""
    check = Check(reader(script=seeded(1), **options).open(f"#{chapter}"))
    check.take_apart(100, stop=letters(form))
    check.question("What is it?")
    return check


def style(locator, name):
    return locator.evaluate("(e, name) => getComputedStyle(e)[name]", name)


def test_a_wrong_answer_is_struck_out_and_another_try_follows(reader):
    check = at(reader, 8, "ἁμαρτίας")
    expect(check.status).to_have_text("")
    for wrong in ("verb", "pronoun"):
        assert style(check.option(wrong), "textDecorationLine") == "none"
        check.option(wrong).click()
        expect(check.option(wrong)).to_be_disabled()
        assert style(check.option(wrong), "textDecorationLine") == "line-through"
        expect(check.status).to_have_text("✗ Incorrect. Try again.")
        assert check.ink("✗|Incorrect") == [RED]
        # On the question, or on an answer that is still open.
        assert check.r.in_focus() in ("What is it?", "Noun", "Adjective")
    expect(check.option("adjective")).to_be_enabled()
    check.option("noun").click()
    check.question(CASE)
    # The next question starts clean.
    expect(check.status).to_have_text("")
    for answer in ("nominative", "genitive", "dative", "accusative"):
        expect(check.option(answer)).to_be_enabled()


def test_the_focus_goes_to_the_next_open_answer(reader):
    check = at(reader, 8, "ἁμαρτίας")
    # Noun, verb, adjective, pronoun: a noun is right.
    for wrong, following in [("verb", "adjective"), ("adjective", "pronoun"), ("pronoun", "noun")]:
        check.option(wrong).click()
        expect(check.option(wrong)).to_be_disabled()
        expect(check.option(following)).to_be_focused()


def test_the_answers_stay_and_the_sign_stands_on_its_line(reader):
    check = at(reader, 8, "ἁμαρτίας")
    before = check.dialog.evaluate(STAND)
    check.option("verb").click()
    expect_one_line(check, "✗ Incorrect.", "Try again.")
    expect_still(before, check.dialog.evaluate(STAND))
    check.option("noun").click()
    check.option("accusative").click()
    expect_one_line(check, "✓ Correct.", "This form can also be genitive.")


def test_the_next_questions_follow_the_answer_chosen(reader):
    check = at(reader, 8, "ἁμαρτίας")
    check.option("noun").click()
    check.option("accusative").click()
    expect(check.dialog).to_contain_text("✓ Correct. This form can also be genitive.")
    assert check.ink("✓|Correct") == [GREEN]
    # Right in this verse, and wrong after "accusative". It need not be among the options.
    if "singular, feminine" in check.options():
        check.option("singular, feminine").click()
        expect(check.option("singular, feminine")).to_be_disabled()
    check.option("plural, feminine").click()
    expect(check.dialog).to_contain_text("In this verse: noun, genitive singular, feminine")
    expect(check.dialog).to_contain_text(
        "Your answer, noun, accusative, plural, feminine, fits the form too."
    )


def test_the_answer_of_this_verse_is_told_without_another(reader):
    check = at(reader, 8, "ἁμαρτίας")
    for answer in ("noun", "genitive", "singular, feminine"):
        check.option(answer).click()
    expect(check.dialog).to_contain_text("noun, genitive singular, feminine")
    expect(check.dialog).to_contain_text("ἁμαρτία: sin")
    expect(check.dialog).not_to_contain_text("In this verse")
    expect(check.dialog).not_to_contain_text("fits the form too")


@pytest.mark.parametrize(
    ("form", "ways", "note"),
    [
        ("ἁμαρτίας", ["noun", "accusative"], "genitive"),
        ("τούτου", ["pronoun", "genitive", "singular, masculine"], "singular, neuter"),
    ],
    ids=["with the next question", "with the end of the word"],
)
def test_what_else_the_form_can_be_is_read_out(reader, form, ways, note):
    check = at(reader, 8, form)
    for answer in ways:
        assert "This form can also be" not in check.read_out()
        # Several options may be right, but only four are offered.
        check.option(answer).click()
    assert f"✓ Correct. This form can also be {note}." in check.read_out()
    assert check.r.in_focus()


def test_a_double_click_answers_one_question(reader):
    check = at(reader, 8, "ἁμαρτίας")
    # The next question has its answers in the same places.
    check.option("noun").dblclick()
    check.question(CASE)
    expect(check.status).to_have_text("")
    for answer in ("nominative", "genitive", "dative", "accusative"):
        expect(check.option(answer)).to_be_enabled()


@pytest.mark.parametrize("width", [375, 1440])
def test_the_word_stands_out_in_the_verse_and_above_the_question(reader, john, width):
    check = at(reader, 8, "ἁμαρτίας", width=width, height=800)
    words = check.dialog.get_by_text("ἁμαρτίας", exact=True)
    expect(words).to_have_count(2)
    marked, alone = words.first, words.last
    verse = marked.locator("..")
    assert verse.text_content().strip() in [
        " ".join(w["text"] for w in v["greek"]) for v in john[8]
    ]
    assert any(style(marked, x) != style(verse, x) for x in ("backgroundColor", "color"))
    size = float(style(alone, "fontSize")[:-2])
    assert size >= 1.4 * float(style(verse, "fontSize")[:-2])
    assert check.r.box(verse)["y"] < check.r.box(alone)["y"]
    assert check.r.box(alone)["y"] < check.r.box(check.heading("What is it?"))["y"]


@pytest.mark.parametrize(
    ("chapter", "one", "two"),
    [
        (4, ["ἐστιν", "ἐστὶν", "ἔστιν"], []),
        (6, ["οὗτος", "οὗτός"], []),
        (8, ["μου", "μού"], []),
        (7, ["τινες", "τινὲς"], ["τίς"]),
        (12, ["τις"], ["τίς"]),
        (6, ["τις"], ["τίνες"]),
    ],
)
def test_an_accent_makes_another_word_only_where_it_tells_words_apart(
    john, played, chapter, one, two
):
    """The accent that an enclitic loses, keeps or gives to the word before it does not."""
    texts = {bare(w["text"]).lower() for v in john[chapter] for w in v["greek"]}
    assert {*one, *two} <= {unicodedata.normalize("NFC", text) for text in texts}
    came = [
        unicodedata.normalize("NFC", w["marked"][0].lower()).replace("ὶ", "ί").replace("ὲ", "έ")
        for r in played(chapter)[:-1]
        for w in r["words"]
    ]
    for forms in (one, *([form] for form in two)):
        forms = [form.replace("ὶ", "ί").replace("ὲ", "έ") for form in forms]
        assert sum(came.count(form) for form in forms) == 1


# Nouns in some dictionaries, or adjectives whose endings cannot be told for sure.
LEFT_OUT = """φίλος ἀνθρωποκτόνος διάβολος ἁμαρτωλός ἔρημος ὄψιος πρεσβύτερος συγγενής τετράμηνος
λιθόστρωτος ὀρφανός ἐπαυτοφώρῳ πλήρης""".split()


@pytest.mark.parametrize("lemma", LEFT_OUT)
def test_a_word_without_one_sure_answer_is_matched_but_not_taken_apart(john, played, lemma):
    met = 0
    for chapter, verses in john.items():
        forms = {letters(w["text"]) for v in verses for w in v["greek"] if w["lemma"] == lemma}
        if forms:
            met += 1
            assert lemma in {w.lemma for w in words_to_match(verses)}
            came = {letters(w["marked"][0]) for r in played(chapter) for w in r["words"]}
            assert not came & forms
    assert met


def test_entering_from_the_choices_starts_anew(reader, john):
    """Not where the last round ended: every form of the chapter comes, five in a round."""
    check = Check(reader(script=seeded(1)).open("#17"))
    forms = set(forms_to_ask(john[17]))
    check.take_apart(1)
    rounds = check.take_apart(-(-len(forms) // 5))
    came = [[letters(w["marked"][0]) for w in r["words"]] for r in rounds]
    assert {len(r) for r in came[:-1]} == {5}
    assert sorted(form for r in came for form in r) == sorted(forms)


def test_the_whole_exercise_from_the_keyboard(reader):
    r = reader(script=seeded(3)).open("#6")
    check = Check(r)
    keyboard = r.page.keyboard
    assert check.entry.count() == 1
    check.entry.press("Enter")
    check.choice(APART).press("Enter")
    for _ in range(400):
        if check.dialog.get_by_text("answers right at the first try").count():
            break
        # The first button after the focus that is an answer or leads on.
        for _ in range(8):
            if r.in_focus()[0].lower() + r.in_focus()[1:] in check.options() or r.in_focus() in (
                "Next word",
                "See the result",
            ):
                break
            keyboard.press("Tab")
        keyboard.press("Enter")
    assert r.in_focus() == "More words"
    keyboard.press("Space")
    check.question("What is it?")
    keyboard.press("Escape")
    check.expect_closed()
    expect(check.entry).to_be_focused()


@pytest.mark.parametrize("chance", ["0", "0.5", "0.999999999"])
def test_no_chance_stops_the_exercise(reader, john, chance):
    check = Check(reader(script=f"Math.random = () => {chance}").open("#17"))
    rounds = check.take_apart(3)
    forms = [letters(w["marked"][0]) for r in rounds for w in r["words"]]
    assert len(forms) == len(set(forms)) == 15
    assert set(forms) <= set(forms_to_ask(john[17]))
