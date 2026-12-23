"""The daily review: what the page must keep, offer and say, and a player that goes through one.

The first half is a model of the rules beside the page, in Python and with a calendar of its own.
It works on the text of the record, as the page finds it in the storage, so it needs to know
nothing of what the page holds in its memory. The second half drives the page as the players in
exercises.py do. The player relies, besides the texts, on this:
- the marked word is the only element inside the verse, which is the longest Greek text;
- where the reader is stands in an element of its own: "3 of 8", "again", "John 3:16 · 3 of 8";
- a wrong answer is a disabled button.
"""

import json
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from playwright.sync_api import expect

from backbone_player import KINDS, LOOK, bare, chapter_file, fitting
from exercises import ENTRY, KEY, Check
from grammar import (
    LEFT_OUT,
    QUESTIONS,
    Gospel,
    is_name,
    letters,
    parsing,
    words_to_match,
)
from reader import RED

REVIEW = "Today’s review"
GAPS = (1, 3, 7, 21)
PORTION = 10
ZONE = "Europe/Warsaw"
TODAY = date(2026, 12, 23)
TOMORROW = "These come back in your review tomorrow:"
NEXT_ROUND = "These come back in the next round, and in your review tomorrow:"
NOTHING = "Nothing to review yet. What goes wrong in an exercise comes back here on another day."


def after(days, day=TODAY):
    return (day + timedelta(days)).isoformat()


# What can be asked


class Lesson:
    """All that an exercise can ask about in the whole Gospel, by the ids of the record."""

    def __init__(self, john):
        self.john = john
        self.words, self.sentences = {}, {}
        self.forms = {}
        for chapter, verses in john.items():
            for w in words_to_match(verses):
                self.words.setdefault(f"w:{w.lemma}", w)
            for i, sentence in fitting(chapter_file(chapter)).items():
                self.sentences[f"s:{i}"] = sentence
            for verse in verses:
                for n, w in enumerate(verse["greek"], 1):
                    if parsing(w["form"]) and not (is_name(w["lemma"]) or w["lemma"] in LEFT_OUT):
                        self.forms[f"f:{chapter}:{verse['verse']}:{n}"] = w
        self.gospel = Gospel(john)
        self.known = self.words.keys() | self.forms.keys() | self.sentences.keys()

    def text(self, item):
        """The verse in which a form stands."""
        chapter, verse = map(int, item.split(":")[1:3])
        return " ".join(w["text"] for w in self.john[chapter][verse - 1]["greek"])

    def forms_like(self, text):
        """Every place where a form with the same letters is asked about."""
        return [i for i, w in self.forms.items() if letters(w["text"]) == letters(text)]

    def answers(self, item):
        """What the player has to know in order to answer about an item, right or wrong."""
        if item[0] == "w":
            return {"meaning": self.words[item].meaning}
        if item[0] == "s":
            s = self.sentences[item]
            return {
                "place": s.place,
                "text": s.text,
                "main": s.main,
                "wrong": list(s.reasons),
                "kinds": [link.kinds for link in s.asked],
            }
        w = self.forms[item]
        own, left = parsing(w["form"]).answers(), self.gospel.parsings(w["text"])
        path = {}
        for q, answer in own.items():
            # Every answer that the form allows, after the right answers so far.
            path[q] = {"right": answer, "allowed": sorted({p.answers().get(q, "") for p in left})}
            left = [p for p in left if p.answers().get(q) == answer]
        # The last question for which a wrong answer is offered whatever chance chooses.
        sure = [q for q, a in path.items() if min(4, len(QUESTIONS[q])) > len(a["allowed"])]
        return {
            "text": self.text(item),
            "n": int(item.rsplit(":", 1)[1]) - 1,
            "path": path,
            "slips": {"first": sure[0], "last": sure[-1]},
        }

    def some(self, words=0, forms=0, sentences=0):
        """So many different items of each kind, from all over the Gospel."""
        by_letters = {letters(w["text"]): i for i, w in self.forms.items()}
        found = []
        for items, n in (
            (self.words, words),
            (by_letters.values(), forms),
            (self.sentences, sentences),
        ):
            items = list(items)
            # Spread evenly, and never the same item twice.
            found += [items[(2 * k + 1) * len(items) // (2 * n)] for k in range(n)]
        return found

    # The rules of the record. A record is given as the text in the storage, or None.

    def items(self, stored, day):
        """What is sound in a record and can be asked, in its order: (id, step, day)."""
        return [
            (i, x[0], when)
            for i, x in held(stored)["items"].items()
            if i in self.known and (when := sound(x, day))
        ]

    def due(self, stored, day):
        items = [x for x in self.items(stored, day) if x[2] <= day]
        # A stable sort: the order in the record settles ties.
        return [i for i, _, _ in sorted(items, key=lambda x: x[2])]

    def portion(self, stored, day):
        done = answered(stored, day)
        due = self.due(stored, day)
        room = PORTION - done if done < PORTION else PORTION
        first = [i for kind, n in (("s", 3), ("f", 3), ("w", 4)) for i in of(due, kind)[:n]]
        rest = [i for i in due if i[0] != "s" and i not in first]
        return (first + rest)[:room]

    def disc(self, stored, day):
        """The name of the button in the header."""
        n = 0 if answered(stored, day) >= PORTION else len(self.portion(stored, day))
        return f"{ENTRY} ({n} to review today)" if n else ENTRY

    def section(self, stored, day):
        """What stands under "Today"."""
        due, portion = self.due(stored, day), self.portion(stored, day)
        done = answered(stored, day)
        if portion and done >= PORTION:
            some = "it" if len(portion) == 1 else "them" if len(portion) == len(due) else "some"
            return f"Done for today. {waiting(len(due))}, or go over {some} now."
        if portion:
            rest = len(due) - len(portion)
            text = f"{REVIEW} {tally(portion)} that went wrong before."
            return f"{text} {waiting(rest)}." if rest else text
        later = self.items(stored, day)
        if not later:
            return "Done for today." if done else NOTHING
        soon = min(when for _, _, when in later)
        gap = (soon - day).days
        when = "Tomorrow" if gap == 1 else f"In {gap} days"
        items = tally([i for i, _, x in later if x == soon])
        return f"{'Done for today.' if done else 'Nothing to review today.'} {when}: {items}."


def of(items, kind):
    return [i for i in items if i[0] == kind]


def tally(items):
    count = [(len(of(items, k)), name) for k, name in (("w", "word"), ("f", "form"))]
    count.append((len(of(items, "s")), "sentence"))
    parts = [f"{n} {name}{'s' * (n > 1)}" for n, name in count if n]
    return " and ".join(filter(None, [", ".join(parts[:-1]), parts[-1]]))


def come_back(n, beside=False):
    """What the end of a review says of n items that come back later than tomorrow. beside: after
    those that went wrong."""
    if not n:
        return []
    if n == 1:
        return [f"{'The other one' if beside else 'It'} comes back later, after a longer break."]
    return [
        f"{'The others' if beside else 'They'} come back later: each time after a longer break."
    ]


def coming_back(text):
    """All that a text says of it."""
    return re.findall(r"(?:It|They|The others?(?: one)?) comes? back later[^.]*\.", text)


def waiting(n):
    return f"{n} other{'s' * (n > 1)} can wait until tomorrow"


def held(stored):
    """A record with both its keys, whatever is in the storage."""
    try:
        record = json.loads(stored)
    except (TypeError, ValueError):
        record = {}
    record = record if isinstance(record, dict) else {}
    items = record.get("items")
    return {"items": items if isinstance(items, dict) else {}, "today": record.get("today")}


def sound(value, day):
    """The day on which an item is due, or None if its value is not sound."""
    if not isinstance(value, list) or len(value) != 2:
        return None
    step, when = value
    if type(step) is not int or step not in range(len(GAPS)):
        return None
    if not isinstance(when, str) or not re.fullmatch(r"\d{4}-\d\d-\d\d", when, re.ASCII):
        return None
    try:
        when = date.fromisoformat(when)
    except ValueError:
        return None
    # Further ahead than the step allows: a clock was wrong.
    return day if when > day + timedelta(GAPS[step]) else when


def answered(stored, day):
    """How many items had their first answer in a review on this day."""
    today = held(stored)["today"]
    if not isinstance(today, list) or len(today) != 2 or today[0] != day.isoformat():
        return 0
    return today[1] if type(today[1]) is int and today[1] > 0 else 0


def content(stored, day):
    """What a record says, whatever the order of its keys."""
    return held(stored)["items"], answered(stored, day)


def slipped(content, item, day):
    """After a first wrong answer in free practice."""
    items, count = content
    return items | {item: [0, after(1, day)]}, count


def reviewed(lesson, stored, item, right, day):
    """After the outcome of the first asking of an item in a review."""
    items, count = content(stored, day)
    due = item in lesson.due(stored, day)
    if not right:
        return slipped((items, count + due), item, day)
    if not due:
        return items, count
    step = items[item][0] + 1
    items = {i: x for i, x in items.items() if i != item}
    if step < len(GAPS):
        items[item] = [step, after(GAPS[step], day)]
    return items, count + 1


# The player

# The name of a button for a screen reader, which does not hear the number in the disc twice.
SPOKEN = r"""
const spoken = b => {
  const heard = b.cloneNode(true);
  heard.querySelectorAll('[aria-hidden=true]').forEach(e => e.remove());
  return (b.ariaLabel || heard.textContent).replace(/\s+/g, ' ').trim();
};
"""

# Goes on from the view that is open. plan: how an item is answered at its first asking, by id,
# and again: at its repeat; "first" and "last" are a mistake as early and as late as the item
# allows, "all" is every mistake of the first question, and anything else is right. askings: how
# many of them; the last one ends as "end" says: "wrong" after its mistake, "answered" before
# "Go on", else with the next view.
PLAY = (
    "async ({known, questions, key, plan = {}, again = {}, askings = 1e9, end, layout}) => {"
    + LOOK
    + SPOKEN
    + r"""
  const log = {askings: [], end: null}, PORTION = 10;
  const isEnd = () => heads().some(t => /^\d+ of \d+ right the first time$/.test(t));
  const question = () => heads().find(t => questions[t] || t === 'What does it mean?');
  const at = () => all('*').filter(e => !e.children.length).map(text)
    .find(t => /^(John \d+:\d+ · )?(\d+ of \d+|again)$/.test(t));
  const lower = t => t[0].toLowerCase() + t.slice(1);
  const state = () => ({
    // Without a key it is not looked at: a storage that fails would fail the player too.
    record: key ? localStorage.getItem(key) : null,
    entry: spoken([...document.querySelectorAll('header button')]
      .find(b => text(b).startsWith('Check yourself'))),
    title: heads()[0], faults: layout ? allFaults() : [], heard: heard(),
  });
  // Where a word stands: its verse, how many words are before it, and the word below.
  const shown = () => {
    const texts = all('[lang=grc]').sort((a, b) => text(b).length - text(a).length);
    const verse = texts[0], range = document.createRange();
    range.selectNodeContents(verse);
    if (verse.children[0]) range.setEndBefore(verse.children[0]);
    return {verse: text(verse), marked: [...verse.children].map(text),
      n: range.toString().trimStart().split(/\s/).length - 1,
      below: texts.filter(e => !verse.contains(e)).map(text)};
  };
  const click = async (b, what, met) => { b.click(); await until(what, met); };
  while (log.askings.length < askings) {
    await until('a question or the end', () => isEnd() || question() || kind() === 'verbs');
    if (isEnd()) {
      log.end = {...state(), text: text(dialog()), heads: heads(), buttons: all('button').map(text),
        rows: all('li').map(li => ({
          text: text(li), links: [...li.querySelectorAll('button, a')].map(text),
        }))};
      return log;
    }
    const it = {at: at(), first: state(), wrong: [], heads: heads()}, back = /again$/.test(it.at);
    log.askings.push(it);
    // Ten items and a repeat of each are the most, so a review that does not end is a fault.
    if (log.askings.length > 2 * PORTION) throw Error('the review does not end');
    const last = log.askings.length === askings;
    if (kind() === 'verbs') {
      const [place, sentence] = [it.at.split(' · ')[0], text(greek())];
      it.id = Object.keys(known)
        .find(i => known[i].place === place && known[i].text === sentence);
    } else {
      Object.assign(it, shown());
      it.id = question() === 'What does it mean?' ? 'w:' + it.below[0]
        : Object.keys(known)
          .find(i => known[i].path && known[i].text === it.verse && known[i].n === it.n);
    }
    const own = known[it.id], how = (back ? again : plan)[it.id];
    if (!own) throw Error('not an item of this review: ' + JSON.stringify(it));
    const miss = async b => {
      await click(b, 'an answer struck out: ' + text(b), () => b.disabled);
      const e = document.activeElement;
      it.wrong.push({answer: text(b), said: all('[role=status]').map(text).join(' '), ...state(),
        lost: !dialog().contains(e) || e === dialog() || e.disabled});
    };
    if (own.meaning) {
      const options = all('button').filter(b => text(b) !== 'All exercises');
      it.options = options.map(text);
      const wrong = options.filter(b => text(b) !== own.meaning);
      if (how) for (const b of how === 'all' ? wrong : wrong.slice(0, 1)) await miss(b);
      if (how && last && end === 'wrong') return log;
      const right = options.find(b => text(b) === own.meaning);
      if (!right) throw Error('its own meaning is not offered: ' + JSON.stringify(it));
      await click(right, 'the end of the word', () => named('Go on'));
    } else if (own.path) {
      it.asked = [];
      while (question()) {
        const q = question(), {right, allowed} = own.path[q];
        const options = all('button').filter(b => questions[q].includes(lower(text(b))));
        it.asked.push(q);
        if (how && q === own.slips[how === 'last' ? 'last' : 'first']) {
          const wrong = options.filter(b => !allowed.includes(lower(text(b))));
          for (const b of how === 'all' ? wrong : wrong.slice(0, 1)) await miss(b);
          if (last && end === 'wrong') return log;
        }
        await click(options.find(b => lower(text(b)) === right), 'what follows ' + q,
          () => question() !== q);
      }
    } else {
      const buttons = wordButtons(), late = how === 'last' && own.kinds.length;
      if (how && !late) {
        for (const i of how === 'all' ? own.wrong : own.wrong.slice(0, 1)) await miss(buttons[i]);
        if (last && end === 'wrong') return log;
      }
      for (const [n, i] of own.main.entries()) await click(buttons[i], 'a right word',
        () => n < own.main.length - 1 ? buttons[i].getAttribute('aria-pressed') === 'true'
          : kind() !== 'verbs');
      for (const [n, right] of own.kinds.entries()) {
        await until('a question about a link', () => kind() === 'link');
        const option = k => all('button').find(b => text(b).toLowerCase().startsWith(k + ':'));
        if (late && n === own.kinds.length - 1) {
          await miss(option(Object.keys(questions.kinds).find(k => !right.includes(k))));
          if (last && end === 'wrong') return log;
        }
        const b = option(right[0]);
        await click(b, 'an answer', () => !b.isConnected);
        if (kind() === 'open') named('Go on').click();
      }
      await until('the sentence at a glance', () => kind() === 'glance');
    }
    await until('the way on', () => named('Go on'));
    it.end = {...state(), text: text(dialog()), buttons: all('button').map(text),
      translation: kind() === 'glance' ? translation() : null};
    if (last && end === 'answered') return log;
    const on = named('Go on');
    await click(on, 'what follows', () => !on.isConnected);
  }
  return log;
}"""
)


class Review(Check):
    """The review of an open page. A day is a day of the page's own zone."""

    def __init__(self, r, lesson, zone=ZONE):
        super().__init__(r)
        self.lesson, self.zone = lesson, ZoneInfo(zone)

    def set_time(self, day=TODAY, hour=12, minute=0):
        """Sets the clock of all tabs. Nothing tells the page of it."""
        self.now = datetime(day.year, day.month, day.day, hour, minute, tzinfo=self.zone)
        self.day = day
        self.page.clock.set_fixed_time(self.now)
        return self

    def look_again(self):
        """What a browser tells a page that is seen again: a test cannot cover its window."""
        self.page.evaluate("""() => {
          document.dispatchEvent(new Event('visibilitychange'));
          window.dispatchEvent(new Event('focus'));
        }""")

    def write(self, items, today=None):
        """Another tab writes the record, and this page hears of it."""
        record = json.dumps({"items": items, "today": today or [self.day.isoformat(), 0]})
        other = self.r.tab()
        other.open("#1").page.evaluate("([k, v]) => localStorage.setItem(k, v)", [KEY, record])
        # The number may be the same as before, and the record comes from another process.
        self.page.wait_for_function("([k, v]) => localStorage[k] === v", arg=[KEY, record])
        self.expect_disc(record)
        other.page.close()

    def expect_disc(self, stored):
        """The header comes to say what follows from this record."""
        name = self.lesson.disc(stored, self.day)
        expect(self.entry).to_have_accessible_name(re.compile(f"^{re.escape(name)}$"))

    def stored(self):
        return self.r.storage().get(KEY)

    def content(self):
        return content(self.stored(), self.day)

    @property
    def entry(self):
        """The button in the header, with a number or without."""
        return self.page.locator("header").get_by_role("button", name=re.compile(f"^{ENTRY}"))

    def disc(self):
        """The name of the button in the header."""
        return self.entry.evaluate("b => {" + SPOKEN + "return spoken(b); }")

    def section(self):
        """What the choices say under "Today", on one line."""
        text = " ".join(self.dialog.inner_text().split("\n"))
        found = re.search(r" Today (.*?) Words from John \d+ ", re.sub(r"\s+", " ", text))
        assert found, f'there is no section "Today" before the words: {text}'
        return found[1]

    def expect_told(self, stored=None):
        """The header and the choices, which are open, say what follows from the record."""
        stored = self.stored() if stored is None else stored
        assert self.section() == self.lesson.section(stored, self.day)
        assert self.disc() == self.lesson.disc(stored, self.day)

    def start(self):
        """Opens the review from the text."""
        self.open()
        self.section()
        self.begin()
        return self

    def begin(self):
        """Opens the review from the choices, also a further portion of the day."""
        way = self.choice(REVIEW).or_(
            self.dialog.get_by_role("button", name=re.compile("^go over"))
        )
        way.click()
        expect(self.heading(REVIEW)).to_be_visible()

    def play(self, items=None, **plan):
        """Plays on from the view that is open and returns what was seen. items: those that can
        come, if they are not in the record; the plan is explained at PLAY."""
        items = items or [i for i in held(self.stored())["items"] if i in self.lesson.known]
        return self.page.evaluate(
            PLAY,
            {
                "known": {i: self.lesson.answers(i) for i in items},
                "questions": QUESTIONS | {"kinds": KINDS},
                "key": KEY,
                **plan,
            },
        )

    def expect_followed(self, before, log):
        """Whether a review that was played from its start followed the rules, from the record
        before it. Every step is judged by the record that the page itself had stored."""
        lesson, day = self.lesson, self.day
        portion = lesson.portion(before, day)
        new, queue, wrong, known = list(portion), [None] * len(portion), [], []
        stored = before
        for i, it in enumerate(log["askings"]):
            item, back = it["id"], queue[i]
            assert it["heads"][0] == REVIEW
            assert it["first"]["record"] == stored
            if back:
                assert item == back
                where = "again"
            else:
                assert item in new, f"{item} is not in the portion of today or came twice"
                new.remove(item)
                where = f"{len(portion) - len(new)} of {len(portion)}"
            if item[0] == "s":
                where = f"{lesson.sentences[item].place} · {where}"
            assert it["at"] == where
            for state in [*it["wrong"], *([it["end"]] if "end" in it else [])]:
                right = not it["wrong"]
                expected = content(stored, day)
                if not back and state in (it["wrong"][:1] or [it.get("end")]):
                    expected = reviewed(lesson, stored, item, right, day)
                    # Not one that was gone already: it was right here, and not for the fourth time.
                    if right and item in content(stored, day)[0] and item not in expected[0]:
                        known.append(item)
                    if not right:
                        wrong.append(item)
                        queue.insert(i + 3, item)
                assert content(state["record"], day) == expected, item
                stored = state["record"]
                assert state["entry"] == lesson.disc(stored, day)
        end = log["end"]
        if end:
            assert len(log["askings"]) == len(queue) and not new
            assert end["record"] == stored
            self._expect_end(end, stored, portion, wrong, known)
        return stored

    def _expect_end(self, end, stored, portion, wrong, known):
        right = len(portion) - len(wrong)
        assert end["heads"][:2] == [REVIEW, f"{right} of {len(portion)} right the first time"]
        text = end["text"]
        assert ("These come back tomorrow:" in text) == bool(wrong)
        rows = [("".join(row["text"].split()), row["links"]) for row in end["rows"]]
        assert sorted(rows) == sorted(self._row(i) for i in wrong)
        later = [i for i in portion if i not in wrong and i in held(stored)["items"]]
        assert coming_back(text) == come_back(len(later), beside=bool(wrong))
        assert ("right four times in a row" in text) == bool(known)
        if known:
            them = "it" if len(known) == 1 else "them"
            assert (
                f"{tally(known)} right four times in a row, the last time after three weeks. "
                f"You know {them}: no more reviews." in text
            )
        more = len(self.lesson.portion(stored, self.day))
        names = ["Done for today"] + [f"Go on with {more} more"] * bool(more)
        # A reminder to save the work may stand among them.
        buttons = [name for name in end["buttons"] if name != "Save to file"]
        assert buttons[-len(names) :] == names
        assert ("Go on with" in text) == bool(more)

    def _row(self, item):
        """A line of the result: its text without spaces, and its links."""
        place, links = "John " + item[2:].rsplit(":", 1)[0], []
        if item[0] == "w":
            text = self.lesson.words[item].lemma + self.lesson.words[item].meaning
        elif item[0] == "s":
            text, links = self.lesson.sentences[item].text + place, [place]
        else:
            w = self.lesson.forms[item]
            text, links = bare(w["text"]) + w["form"] + place, [place]
        return "".join(text.split()), links


def number_on_disc(check):
    """The number in the red disc on the button, as it is seen, or None."""
    return check.page.locator("header").evaluate(
        """(header, red) => {
          const disc = [...header.querySelectorAll('button *')]
            .find(e => getComputedStyle(e).backgroundColor === red);
          return disc ? disc.textContent.trim() : null;
        }""",
        RED,
    )
