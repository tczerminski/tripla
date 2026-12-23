"""The sounds for right and wrong answers: the switch, one sound for each answer and none for
anything else, what is stored, and a browser that cannot make them.

The seam is the browser's own API. RECORD puts a context in the place of AudioContext that has the
real nodes of the browser but is rendered only when a test asks. So the page may make its sounds in
any way, no test needs a sound card, and time stands still unless a test moves it.
"""

import json

import pytest
from playwright.sync_api import expect

from backbone_player import BACKBONE, KINDS, play, sentences_of
from exercises import APART, KEY, PAIRS, SEE, Check, seeded
from grammar import letters, words_to_match
from review import REVIEW, after
from test_files import OTHER
from test_find_the_backbone import page_with_sentences
from test_saved import BLOCKED, expect_notice

SOUND = "tripla-sound"
OFF, ON = "Sound: off", "Sound: on"

# The accepted sounds. A note: its start (s), pitch (Hz), level, attack (s), and its partials as
# [ratio, share, fade (s)].
WOOD = [[1, 1, 0.28], [3.93, 0.28, 0.07], [9.2, 0.08, 0.03]]
NOTES = {
    "right": [[0, 523.25, 0.20, 0.002, WOOD], [0.09, 783.99, 0.18, 0.002, WOOD]],
    "wrong": [[0, 220, 0.17, 0.003, [[1, 1, 0.2], [2.4, 0.12, 0.05]]]],
}
PITCHES = {
    name: sorted(pitch * ratio for _, pitch, _, _, partials in notes for ratio, _, _ in partials)
    for name, notes in NOTES.items()
}

# Writes down every click and the pitches of what it starts. A tone in a context that was not
# resumed since the click has no pitch here, because a browser may have suspended the context.
RECORD = """(() => {
  window.now = 0;
  window.contexts = [];
  window.unhandled = [];
  window.clicks = [{on: 'the opening of the page', pitches: []}];
  addEventListener('unhandledrejection', e => window.unhandled.push(String(e.reason)));
  addEventListener('click', e => {
    const b = e.target.closest('button');
    window.clicks.push({on: b ? b.textContent.replace(/\\s+/g, ' ').trim() : '', pitches: []});
  }, true);
  const at = () => window.clicks[window.clicks.length - 1];
  window.AudioContext = class AudioContext extends OfflineAudioContext {
    constructor() {
      super(1, 4 * 44100, 44100);
      window.contexts.push(this);
    }
    get currentTime() { return window.now; }
    get state() { return 'suspended'; }
    resume() { at().resumed = this; return Promise.resolve(); }
  };
  delete window.webkitAudioContext;
  const set = AudioParam.prototype.setValueAtTime, values = new WeakMap();
  AudioParam.prototype.setValueAtTime = function (value, when) {
    values.set(this, value);
    return set.call(this, value, when);
  };
  const start = AudioScheduledSourceNode.prototype.start;
  AudioScheduledSourceNode.prototype.start = function (...when) {
    const pitch = values.get(this.frequency) ?? this.frequency.value;
    at().pitches.push(at().resumed === this.context ? pitch : 'not resumed');
    return start.apply(this, when);
  };
})();"""


def named(pitches):
    """The sound with these pitches: "right", "wrong", "" for none, or the pitches themselves."""
    if not pitches:
        return ""
    if "not resumed" not in pitches:
        for name, own in PITCHES.items():
            if sorted(pitches) == pytest.approx(own, abs=0.01):
                return name
    return tuple(pitches)


def heard(check):
    """Every click since the last call, with the sound that came of it."""
    # What comes later without a click still needs a place.
    clicks = check.page.evaluate(
        "window.clicks.splice(0, window.clicks.length, {on: 'nothing', pitches: []})"
    )
    return [(c["on"], named(c["pitches"])) for c in clicks if c["on"] != "nothing" or c["pitches"]]


def contexts(check):
    return check.page.evaluate("window.contexts.length")


def switch(check, name):
    """The switch, which says this. Without a wait: as long as the page has none, every test says
    so at once."""
    found = check.button(name)
    assert found.count() == 1, f'the choices have no switch "{name}"'
    return found


def turn(check, on=True):
    """Uses the switch on the choices, which are open."""
    switch(check, OFF if on else ON).click()
    expect(check.button(ON if on else OFF)).to_be_visible()
    return check


@pytest.fixture
def at_choices(reader):
    """The choices of a page with these records, whose sounds are written down."""

    def new(address="#6", records=None, script="", seed=1, **options):
        r = reader(script=RECORD + script + seeded(seed), **options)
        if records:
            r.seed(records)
        return Check(r.open(address)).open()

    return new


# The switch


@pytest.mark.parametrize("width", [375, 1440])
def test_the_switch_stands_in_the_middle_under_the_exercises(at_choices, width):
    check = at_choices(width=width, height=800)
    for name in (OFF, ON):
        button = switch(check, name)
        assert check.dialog.get_by_role("button").all_inner_texts()[-1] == name
        button.scroll_into_view_if_needed()
        box, last = check.r.box(button), check.r.box(check.choice(BACKBONE))
        assert box["y"] >= last["y"] + last["height"]
        assert box["height"] >= 44
        today = check.r.box(check.heading("Today"))
        assert abs(box["x"] + box["width"] / 2 - today["x"] - today["width"] / 2) <= 1
        # Nothing scrolls sideways, is too low to touch, or has lost the focus.
        assert check.page.evaluate("() => {" + SEE + "return faults(); }") == []
        if name == OFF:
            turn(check)


def test_the_switch_looks_like_the_other_text_buttons(at_choices):
    check = at_choices()
    look = """b => {
      const s = getComputedStyle(b);
      return ['fontFamily', 'fontSize', 'color', 'backgroundColor', 'borderTopWidth',
        'textDecorationLine', 'textDecorationColor', 'cursor'].map(name => s[name]);
    }"""
    other = check.button("Back to the text").evaluate(look)
    assert switch(check, OFF).evaluate(look) == other
    turn(check)
    check.r.rest()
    assert switch(check, ON).evaluate(look) == other


def test_a_chapter_without_sentences_has_the_switch_too(reader, tmp_path):
    page, _ = page_with_sentences(tmp_path, lambda s: s is None)
    check = Check(reader(script=RECORD).open("#2", page=page)).open()
    expect(check.choice(BACKBONE)).to_have_count(0)
    turn(check)
    assert heard(check)[-1] == (OFF, "right")


@pytest.mark.parametrize("way", ["click", "Enter", "Space"])
def test_the_switch_is_used_and_keeps_the_focus(at_choices, way):
    check = at_choices()
    heard(check)
    for name, other in [(OFF, ON), (ON, OFF), (OFF, ON)]:
        button = switch(check, name)
        # The words alone tell the state: a pressed state would be read beside them.
        assert button.get_attribute("aria-pressed") is None
        if way == "click":
            button.click()
        else:
            button.focus()
            check.page.keyboard.press(way)
        expect(check.button(other)).to_be_focused()
        expect(check.button(name)).to_have_count(0)
        # Turned on, it lets the reader hear what was chosen; turned off, it is silent.
        assert heard(check) == [(name, "right" if name == OFF else "")]
    assert contexts(check) == 1


def test_the_switch_takes_the_focus_where_a_click_gives_none(at_choices):
    """Safari does not focus a button that is clicked; here the page is kept from it as well."""
    check = at_choices(script="addEventListener('mousedown', e => e.preventDefault(), true);")
    for name, other in [(OFF, ON), (ON, OFF)]:
        check.dialog.get_by_role("heading").first.focus()
        switch(check, name).hover()
        check.page.mouse.down()
        expect(check.button(name)).not_to_be_focused()
        check.page.mouse.up()
        expect(check.button(other)).to_be_focused()


def test_the_switch_stays_under_the_finger(at_choices):
    """On a low screen the choices scroll, and using the switch must not scroll them back."""
    check = at_choices(width=375, height=500)
    switch(check, OFF).scroll_into_view_if_needed()
    before = check.r.box(check.button(OFF))
    turn(check)
    assert check.r.box(check.button(ON))["y"] == pytest.approx(before["y"], abs=1)
    turn(check, on=False)
    assert check.r.box(check.button(OFF))["y"] == pytest.approx(before["y"], abs=1)


# What is kept


def first_pair(john, check, chapter=6):
    """Opens "Match the pairs" from the choices: its first word, the meaning of it, another one."""
    check.choice(PAIRS).click()
    greek, meanings = check.cards()
    own = {w.lemma: w.meaning for w in words_to_match(john[chapter])}[greek[0]]
    return greek[0], own, next(m for m in meanings if m != own)


def wrong_then_right(check, john, chapter=6):
    """Two answers in "Match the pairs", which opens from the choices, and what was heard."""
    word, own, other = first_pair(john, check, chapter)
    heard(check)
    check.card(word).click()
    check.card(other).click()
    expect(check.status).to_contain_text("✗ Incorrect.")
    check.card(word).click()
    check.card(own).click()
    expect(check.status).to_have_text("")
    first, wrong, second, right = heard(check)
    assert first == second == (word, "")
    return wrong[1], right[1]


def test_the_choice_outlasts_the_page(at_choices, john):
    check = turn(at_choices())
    assert check.r.storage() == {SOUND: "on"}
    check.r.open("#6")
    check.open()
    switch(check, ON)
    assert wrong_then_right(check, john) == ("wrong", "right")
    check.button("All exercises").click()
    turn(check, on=False)
    # Off is what a reader has who never chose, so nothing is left of it.
    assert SOUND not in check.r.storage()
    assert wrong_then_right(check, john) == ("", "")
    check.r.open("#6")
    check.open()
    switch(check, OFF)
    assert wrong_then_right(check, john) == ("", "")
    # What an earlier visit wanted makes nothing in this one.
    assert contexts(check) == 0


def test_every_tab_keeps_its_own_choice_until_it_is_loaded_again(at_choices, john):
    told = (
        "addEventListener('storage', e => { if (e.key === 'tripla-sound') window.told = true; });"
    )
    first = at_choices(script=told)
    tab = first.r.tab()
    tab.page.add_init_script(RECORD + told + seeded(1))
    second = Check(tab.open("#6")).open()
    one, other = first, second
    for on in (True, False):
        turn(one, on)
        # The other page has heard of the change before it is looked at.
        other.page.wait_for_function("window.told")
        for check, sounds in ((one, on), (other, not on)):
            switch(check, ON if sounds else OFF)
            heard_there = wrong_then_right(check, john)
            assert heard_there == (("wrong", "right") if sounds else ("", ""))
            check.button("All exercises").click()
            switch(check, ON if sounds else OFF)
        other.r.open("#6")
        other.open()
        switch(other, ON if on else OFF)
        one, other = other, one


@pytest.mark.parametrize(
    "value", ["off", "", "ON", " on", "on\n", '"on"', "true", "1", "null", "{}"]
)
def test_any_other_value_counts_as_off(at_choices, value):
    check = at_choices(records={SOUND: value})
    turn(check)
    assert heard(check)[-1] == (OFF, "right")
    assert check.r.storage()[SOUND] == "on"


NO_REMOVING = """Storage.prototype.removeItem = () => {
  throw new DOMException('denied', 'SecurityError');
};"""


@pytest.mark.parametrize("reason", [*BLOCKED, "no removing"])
def test_the_switch_works_while_the_storage_refuses(reader, john, reason):
    stored = {SOUND: "on"} if reason != "full" else {}
    script = BLOCKED.get(reason, NO_REMOVING)
    r = reader(script=RECORD + seeded(1))
    # The empty page for seeding needs a storage that works.
    r.seed(stored)
    r.page.add_init_script(script)
    check = Check(r.open("#6")).open()
    # What cannot be read is off.
    on = reason == "no removing"
    for _ in range(3):
        switch(check, ON if on else OFF)
        assert wrong_then_right(check, john) == (("wrong", "right") if on else ("", ""))
        check.button("All exercises").click()
        on = not on
        turn(check, on)
    # Nothing of the reader's is lost, so nothing is said.
    check.button("Back to the text").click()
    expect_notice(r)


def test_the_choice_changes_nothing_else_that_is_stored(at_choices):
    records = {
        "tripla-john-6": {"open": [0, 2], "mine": ["", "za Nim szedł tłum"]},
        "tripla-lang": "en",
        KEY: {"items": {"w:φῶς": [1, after(2)]}, "today": [after(0), 3]},
        "prolog-jana-v1": "old",
    }
    check = at_choices(records=records)
    before = check.r.storage()
    turn(check)
    assert check.r.storage() == before | {SOUND: "on"}
    turn(check, on=False)
    assert check.r.storage() == before
    assert {write[1] for write in check.r.writes()} == {SOUND}


@pytest.mark.parametrize("on", [True, False])
def test_the_choice_is_no_part_of_a_file(at_choices, on):
    check = at_choices(records={"tripla-john-6": {"open": [], "mine": ["mój wers"]}})
    turn(check)
    if not on:
        turn(check, on=False)
    check.button("Back to the text").click()
    r = check.r
    _, text = r.my_work().save_file()
    file = json.loads(text)
    assert file.keys() == {"format", "version", "saved", "chapters", "review"}
    assert "sound" not in text.lower()
    # Opened from the choices of a file, the work is replaced and the sound stays as it is.
    r.choose_file(OTHER)
    r.expect_dialog("Save your current work first?")
    r.in_dialog("Open without saving").click()
    r.expect_dialog("Opened")
    assert r.storage().get(SOUND) == ("on" if on else None)
    r.page.keyboard.press("Escape")
    switch(check.open(), ON if on else OFF)


# One sound for one answer

# Plays rounds of "Match the pairs" with cards chosen by chance, half of the time the right one.
# Returns every card in turn with what its click has to sound like by the rules of the exercise.
MATCH_BY_CHANCE = (
    "async ({meanings, rounds, seed}) => {"
    + SEE
    + r"""
  const chance = n => { seed = (seed * 48271) % 2147483647; return seed % n; };
  const steps = [], isGreek = b => /[\u0370-\u03ff\u1f00-\u1fff]/.test(text(b));
  await open('Match the pairs');
  for (let i = 0; i < rounds; i++) {
    const cards = all('button[aria-pressed]'), joined = new Set();
    let chosen = null, left = cards.filter(isGreek).length;
    while (left) {
      const fits = (a, b) => isGreek(a) ? meanings[text(a)] === text(b)
        : isGreek(b) && meanings[text(b)] === text(a);
      const own = chosen && cards.find(b => fits(chosen, b));
      const b = own && chance(2) ? own : cards[chance(cards.length)];
      let sound = '';
      if (joined.has(b)) sound = '';
      else if (!chosen) chosen = b;
      else if (chosen === b) chosen = null;
      else if (isGreek(chosen) === isGreek(b)) chosen = b;
      else {
        sound = fits(chosen, b) ? 'right' : 'wrong';
        if (sound === 'right') { joined.add(chosen).add(b); left--; }
        chosen = null;
      }
      steps.push([text(b), sound]);
      b.click();
      // A page that waits for its context starts the tones a moment later.
      await new Promise(r => setTimeout(r));
    }
    await until('the end of the round', () => summary().heading);
    if (i < rounds - 1) {
      const on = named('Next round') || named('Start again');
      steps.push([text(on), '']);
      on.click();
    }
  }
  return {steps, end: text(dialog())};
}"""
)


def big(answer):
    return answer[0].upper() + answer[1:]


def match_by_chance(check, chapter, john, rounds=4):
    meanings = {w.lemma: w.meaning for w in words_to_match(john[chapter])}
    log = check.page.evaluate(MATCH_BY_CHANCE, {"meanings": meanings, "rounds": rounds, "seed": 7})
    return log, [tuple(step) for step in log["steps"]]


def take_apart(check, chapter, john, rounds=6):
    """Answers by chance until each question is answered."""
    log, steps = check.take_apart(rounds, seed=chapter), []
    for n, r in enumerate(log, 1):
        assert r["faults"] == [] and [f for w in r["words"] for f in w["faults"]] == []
        for i, w in enumerate(r["words"], 1):
            for q in w["questions"]:
                steps += [(big(a), "wrong") for a in q["wrong"]] + [(big(q["right"]), "right")]
            steps.append(("Next word" if i < len(r["words"]) else "See the result", ""))
        steps += [("More words", "")] * (n < rounds)
    return log, steps


def option(kind):
    return f"{kind.capitalize()}: {KINDS[kind]}"


def find_backbones(check, chapter, john, rounds=4):
    """Goes wrong in half of the sentences, with a word or with a kind of link."""
    own, steps = sentences_of(chapter), []
    log = play(check, own, rounds, luck=0.5, seed=chapter)
    for n, r in enumerate(log, 1):
        for i, it in enumerate(r["came"], 1):
            words = it["buttons"]
            steps += [(words[m["i"]], "wrong") for m in it["missed"]]
            steps += [(words[k], "right") for k in own[it["id"]].main]
            for link in it["links"]:
                steps += [(option(m["kind"]), "wrong") for m in link["missed"]]
                steps.append((option(link["chosen"]), "right"))
                steps += [("Go on", "")] * ("open" in link)
            steps.append(("Next sentence" if i < len(r["came"]) else "See the result", ""))
        steps += [("Another round", "")] * (n < rounds)
    return log, steps


PLAYERS = {PAIRS: match_by_chance, APART: take_apart, BACKBONE: find_backbones}


@pytest.mark.parametrize("chapter", [3, 19])
@pytest.mark.parametrize("exercise", PLAYERS)
def test_every_answer_has_one_sound_and_nothing_else_has_any(at_choices, john, exercise, chapter):
    logs = {}
    for on in (True, False):
        check = at_choices(f"#{chapter}")
        switch(check, OFF)
        if on:
            turn(check)
        heard(check)
        logs[on], steps = PLAYERS[exercise](check, chapter, john)
        kinds = [sound for _, sound in steps]
        # Enough of each to mean something.
        assert min(kinds.count("right"), kinds.count("wrong"), kinds.count("")) >= 5
        (entry, silent), *clicks = heard(check)
        assert entry.startswith(exercise) and silent == ""
        assert clicks == [(on_what, sound if on else "") for on_what, sound in steps]
        # Without a sound there is nothing to make one with, and one is enough for all of them.
        assert contexts(check) == on
    # What is written says all that a sound says: with it and without it the page is the same.
    assert logs[True] == logs[False]


def steps_of(lesson, it, how):
    """The clicks of one asking in a review, and what each has to sound like."""
    own, wrong = lesson.answers(it["id"]), [(w["answer"], "wrong") for w in it["wrong"]]
    slip = "last" if how == "last" else "first"
    if "meaning" in own:
        steps = [*wrong, (own["meaning"], "right")]
    elif "path" in own:
        steps = []
        for q in it["asked"]:
            steps += wrong if how and q == own["slips"][slip] else []
            steps.append((big(own["path"][q]["right"]), "right"))
    else:
        s = lesson.sentences[it["id"]]
        late = how == "last" and s.asked
        steps = [*([] if late else wrong), *((s.words[i], "right") for i in s.main)]
        for link in s.asked:
            steps += wrong if late and link is s.asked[-1] else []
            steps.append((option(link.kinds[0]), "right"))
            steps += [("Go on", "")] * (len(link.kinds) > 1)
    return [*steps, ("Go on", "")]


@pytest.mark.parametrize("on", [True, False])
def test_every_answer_of_a_review_has_one_sound(review, lesson, on):
    """Three portions, in which every kind of item is right, wrong early, late, and all wrong."""
    items = lesson.some(12, 9, 9)
    ways = [None, "first", "last", "all"]
    plan = {i: ways[k % 4] for k, i in enumerate(items)}
    check = review({i: [0, after(0)] for i in items}, script=RECORD + seeded(1)).open()
    switch(check, OFF)
    if on:
        turn(check)
    way, met = REVIEW, set()
    for _ in range(3):
        heard(check)
        check.dialog.get_by_role("button", name=way).click()
        log = check.play(items, plan=plan)
        steps = []
        for it in log["askings"]:
            how = None if it["at"].endswith("again") else plan[it["id"]]
            met.add((it["id"][0], how))
            steps += steps_of(lesson, it, how)
        (entry, silent), *clicks = heard(check)
        assert entry.startswith(way) and silent == ""
        assert clicks == [(what, sound if on else "") for what, sound in steps]
        way = "Go on with"
    assert met >= {(kind, how) for kind in "wfs" for how in ways}
    check.button("Done for today").click()
    assert heard(check) == [("Done for today", "")]
    assert contexts(check) == on


def test_a_double_click_has_one_sound(at_choices):
    check = turn(at_choices("#8"))
    check.take_apart(100, stop=letters("ἁμαρτίας"))
    heard(check)
    check.option("verb").dblclick()
    expect(check.status).to_contain_text("✗ Incorrect.")
    check.option("noun").dblclick()
    check.question("Which case?")
    sounds = [sound for _, sound in heard(check) if sound]
    assert sounds == ["wrong", "right"]


def test_looking_around_is_silent(at_choices, john):
    """Nothing sounds without an answer. With the sound on from an earlier visit there is no
    context until then either."""
    check = at_choices(records={SOUND: "on"})
    switch(check, ON)
    for exercise in PLAYERS:
        check.choice(exercise).click()
        expect(check.heading(exercise)).to_be_visible()
        if exercise == PAIRS:
            greek, meanings = check.cards()
            for card in (greek[0], greek[1], greek[1], meanings[0], meanings[1]):
                check.card(card).click()
        check.button("All exercises").click()
    check.button("Back to the text").click()
    check.open(APART)
    check.page.keyboard.press("Escape")
    check.expect_closed()
    check.r.greek(1, 1).click()
    check.r.button("Next chapter").click()
    check.r.expect_chapter(7)
    clicks = heard(check)
    assert len(clicks) > 15 and {sound for _, sound in clicks} == {""}
    assert contexts(check) == 0
    assert wrong_then_right(check.open(), john, 7) == ("wrong", "right")
    assert contexts(check) == 1


# A browser that cannot make a sound

OUT_OF_ORDER = (
    "window.met = (window.met || 0) + 1; throw new DOMException('no', 'NotSupportedError');"
)
FAILURES = {
    "no AudioContext": "delete window.AudioContext;",
    "an empty AudioContext": "window.AudioContext = undefined;",
    "making it throws": f"""window.AudioContext = class {{
      constructor() {{ {OUT_OF_ORDER} }}
    }};""",
    "a tone throws": f"""AudioScheduledSourceNode.prototype.start = () => {{
      {OUT_OF_ORDER}
    }};""",
    "resume throws": f"AudioContext.prototype.resume = () => {{ {OUT_OF_ORDER} }};",
    "resume is refused": f"AudioContext.prototype.resume = async () => {{ {OUT_OF_ORDER} }};",
    # As Chromium does while it waits for the reader to touch the page.
    "resume never ends": """AudioContext.prototype.resume = () => {
      window.met = (window.met || 0) + 1;
      return new Promise(() => {});
    };""",
}


def few_rounds(check, john):
    return [
        match_by_chance(check, 6, john, rounds=1)[0],
        take_apart(check, 6, john, rounds=1)[0],
        find_backbones(check, 6, john, rounds=1)[0],
    ]


@pytest.fixture(scope="module")
def kept():
    return {}


@pytest.mark.parametrize("failure", FAILURES)
def test_the_exercises_go_on_without_a_sound(at_choices, john, kept, failure):
    if not kept:
        check = at_choices()
        switch(check, OFF)
        kept["silent"] = few_rounds(check, john)
    check = at_choices(script=FAILURES[failure])
    switch(check, OFF).click()
    # The switch keeps what the reader wants, and says nothing of the failure.
    expect(check.button(ON)).to_be_focused()
    assert check.r.storage() == {SOUND: "on"}
    assert few_rounds(check, john) == kept["silent"]
    check.r.frames()
    assert check.page.evaluate("window.unhandled") == []
    if "AudioContext" not in failure:
        assert check.page.evaluate("window.met") >= 1


@pytest.mark.parametrize("first", [True, False], ids=["the first sound", "a later one"])
def test_a_refusal_does_not_silence_the_next_sound(at_choices, john, first):
    check = at_choices(
        script="""window.refusals = 0;
        const works = AudioContext.prototype.resume;
        AudioContext.prototype.resume = function () {
          if (!window.refusals) return works.call(this);
          window.refusals--;
          return Promise.reject(new DOMException('not now', 'NotAllowedError'));
        };"""
    )
    heard(check)
    if first:
        check.page.evaluate("window.refusals = 1")
    turn(check)
    assert heard(check) == [(OFF, "" if first else "right")]
    if not first:
        check.page.evaluate("window.refusals = 1")
    assert wrong_then_right(check, john) == ("wrong" if first else "", "right")
    assert check.page.evaluate("[window.refusals, window.unhandled]") == [0, []]


# A context that waits, as in a browser that lets no sound through yet. While window.waits is true
# resume() has no answer; letThrough() gives it to all who wait, in the order of asking, and what
# sounds then stands beside "let through" in the list of clicks.
WAITS = """window.waits = false;
const waiting = [], goesOn = AudioContext.prototype.resume;
Object.defineProperty(AudioContext.prototype, 'state', {
  get() { return window.waits ? 'suspended' : 'running'; },
});
AudioContext.prototype.resume = function () {
  const done = goesOn.call(this);
  return window.waits ? new Promise(resolve => waiting.push(resolve)) : done;
};
window.letThrough = async () => {
  window.waits = false;
  window.clicks.push({on: 'let through', pitches: [], resumed: window.contexts[0]});
  const asked = waiting.splice(0);
  asked.forEach(resolve => resolve());
  await new Promise(r => setTimeout(r));
  return asked.length;
};"""


@pytest.mark.parametrize(
    ("answers", "then", "sound"),
    [
        (["wrong"], None, "wrong"),
        (["wrong", "wrong", "right"], None, "right"),
        (["wrong", "right", "wrong"], None, "wrong"),
        (["wrong", "right"], "off", ""),
        # Turned on again, it lets the reader hear the sound of a right answer.
        (["right", "wrong"], "off and on", "right"),
    ],
)
def test_only_the_last_sound_is_left_of_those_that_waited(at_choices, john, answers, then, sound):
    check = at_choices(script=WAITS)
    check.page.evaluate("window.waits = true")
    turn(check)
    meanings = {w.lemma: w.meaning for w in words_to_match(john[6])}
    check.choice(PAIRS).click()
    greek, shown = check.cards()
    # A meaning that is left over at the end, so it is never joined.
    spare = next(m for m in shown if m not in {meanings[g] for g in greek})
    for word, answer in zip(greek, answers, strict=False):
        own = meanings[word]
        check.card(word).click()
        check.card(own if answer == "right" else spare).click()
        if answer == "right":
            expect(check.card(own)).to_have_attribute("aria-disabled", "true")
        else:
            expect(check.status).to_contain_text("✗ Incorrect.")
    if then:
        check.button("All exercises").click()
        turn(check, on=False)
    if then == "off and on":
        turn(check)
    # Nothing sounded so far, and something did wait.
    assert {made for _, made in heard(check)} == {""}
    assert check.page.evaluate("window.letThrough()") >= 1
    check.r.frames()
    assert heard(check) == [("let through", sound)]
    # From now on every answer has its own sound again.
    if not then:
        check.button("All exercises").click()
    elif then == "off":
        turn(check)
    assert wrong_then_right(check, john) == ("wrong", "right")
    assert contexts(check) == 1


def test_quick_answers_have_a_sound_each_while_the_context_runs(at_choices, john):
    """As fast as a browser can hand over clicks: one after another, with nothing between."""
    check = turn(at_choices(script=WAITS))
    word, own, other = first_pair(john, check)
    heard(check)
    check.page.evaluate(
        """async names => {
          const cards = [...document.querySelectorAll('dialog button[aria-pressed]')];
          for (const name of names) {
            cards.find(b => b.textContent === name).click();
            await new Promise(r => setTimeout(r));
          }
        }""",
        [word, other, word, other, word, own],
    )
    assert [sound for _, sound in heard(check)] == ["", "wrong", "", "wrong", "", "right"]


def test_the_browser_as_it_is(reader, john):
    """Nothing replaced and nothing fetched: the sounds are made by the page, from disk."""
    r = reader(script=seeded(1)).open("#6")
    check = Check(r).open()
    asked_for = list(r.requests)
    turn(check)
    few_rounds(check, john)
    assert r.requests == asked_for


# The sounds themselves

# Renders all that the page has scheduled, and beside it the accepted notes, each sound at its
# place in time. Returns the largest difference and what can be heard of each sound of the page.
RENDER = """async ({notes, times}) => {
  const rate = 44100, page = window.contexts[0], own = new OfflineAudioContext(1, 4 * rate, rate);
  for (const [now, sound] of times)
    for (const [at, pitch, level, attack, partials] of notes[sound])
      for (const [ratio, share, fade] of partials) {
        const tone = own.createOscillator(), gain = own.createGain(), start = now + 0.01 + at;
        tone.frequency.value = pitch * ratio;
        gain.gain.setValueAtTime(0, start);
        gain.gain.linearRampToValueAtTime(level * share, start + attack);
        gain.gain.exponentialRampToValueAtTime(0.0001, start + attack + fade);
        tone.connect(gain).connect(own.destination);
        tone.start(start);
        tone.stop(start + attack + fade + 0.02);
      }
  const samples = async c => (await c.startRendering()).getChannelData(0);
  const [a, b] = [await samples(page), await samples(own)];
  const top = part => part.reduce((most, x) => Math.max(most, Math.abs(x)), 0);
  // How much of a pitch is in a part.
  const share = (part, pitch) => {
    let re = 0, im = 0;
    part.forEach((x, i) => {
      re += x * Math.cos(2 * Math.PI * pitch * i / rate);
      im += x * Math.sin(2 * Math.PI * pitch * i / rate);
    });
    return Math.hypot(re, im);
  };
  return {
    difference: top(a.map((x, i) => x - b[i])),
    sounds: times.map(([now]) => {
      const from = now * rate, first = a.slice(from, from + 0.3 * rate);
      let pitch = 0, most = 0;
      for (let p = 100; p <= 1200; p += 5) {
        const found = share(first, p);
        if (found > most) [pitch, most] = [p, found];
      }
      return {
        peak: top(first), power: Math.sqrt(first.reduce((sum, x) => sum + x * x, 0) / first.length),
        pitch, late: top(a.slice(from + 0.6 * rate, from + rate)),
      };
    }),
  };
}"""


def test_the_sounds_are_the_accepted_ones(at_choices, john):
    check = at_choices()
    greek, own, other = first_pair(john, turn(check))
    times = [(0, "right")]
    # Apart from one another in the time of the page, and not at the start of it.
    for now, meaning, sound in [(1, other, "wrong"), (2.5, own, "right")]:
        check.page.evaluate("now => { window.now = now }", now)
        check.card(greek).click()
        check.card(meaning).click()
        times.append((now, sound))
    made = check.page.evaluate(RENDER, {"notes": NOTES, "times": times})
    # The last places of a sample differ with the way in which the same notes are made.
    assert made["difference"] < 2e-5
    on, wrong, right = made["sounds"]
    assert wrong["peak"] < right["peak"] < 0.6 and wrong["power"] < right["power"]
    assert 200 <= wrong["pitch"] <= 240 and right["pitch"] >= 500
    for sound in (on, wrong, right):
        assert sound["peak"] > 0.1
        assert sound["late"] == 0
