"""The dialog "Check yourself" as its reader sees it, and players that go through whole chapters.

A chapter has some 230 forms to take apart, so the players click inside the page: a click from
the outside takes a hundred times longer. They know only what the reader can see or hear: the
buttons and their texts, headings, the language of a text, aria-pressed, role="status" and the
focus. They write down all that happened, and the tests judge it with grammar.py.

What the players rely on, besides the texts of the prototype:
- a Greek word and a meaning in "Match the pairs" are the buttons with aria-pressed; so is a
  matched one, and a thread is a path in an svg;
- a Greek text has lang="grc"; in the verse only the marked word is an element of its own;
- a word that went wrong is a list item with its verses as buttons or links;
- a question is a heading, and its answers are buttons;
- one element at most has role="status".
"""

import re

import pytest
from playwright.sync_api import Error, expect

from grammar import ENCLITIC, QUESTIONS
from reader import Reader

ENTRY = "Check yourself"
PAIRS = "Match the pairs"
APART = "Take a word apart"
# The only record that the exercises write: what went wrong, for the daily review.
KEY = "tripla-review"

# Every shuffle and every choice of words of the page, the same in each run.
SEEDED = """seed => { let s = seed; Math.random = () => {
  s = (s + 0x6D2B79F5) | 0;
  let t = Math.imul(s ^ (s >>> 15), 1 | s);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}; }"""


def seeded(seed):
    return f"({SEEDED})({seed})"


# What the reader can see of the dialog, and a way to wait for it without a fixed time.
SEE = r"""
const dialog = () => [...document.querySelectorAll('dialog[open], [role=dialog]')]
  .find(d => d.getClientRects().length);
const text = e => e.textContent.replace(/\s+/g, ' ').trim();
const all = (what, d = dialog()) => d ? [...d.querySelectorAll(what)] : [];
const named = name => all('button').find(b => text(b) === name);
const until = async (what, met) => {
  for (const end = performance.now() + 5000; !met();) {
    if (performance.now() > end) throw Error('waited in vain for ' + what);
    await new Promise(r => setTimeout(r));
  }
};
// What is wrong with the screen: too wide, too low to touch, or without a focus.
const faults = () => {
  const d = dialog(), wide = document.documentElement.clientWidth, found = [];
  const active = document.activeElement;
  if (!d.contains(active) || active === d || active.disabled) found.push('the focus is lost');
  for (const e of [d, ...all('*')]) {
    if (e.closest('svg')) continue;
    const r = e.getBoundingClientRect();
    if (r.width && (r.right > wide + 1 || r.left < -1)) found.push('past the edge: ' + text(e));
    const scrolls = /auto|scroll|hidden/.test(getComputedStyle(e).overflowX);
    if ((scrolls || e.matches('button, a')) && e.scrollWidth > e.clientWidth + 1)
      found.push('wider than its place: ' + text(e));
    if (e.matches('button, a') && r.width && r.height < 43.9) found.push('low: ' + text(e));
  }
  return found;
};
const open = async name => {
  named('All exercises')?.click();
  if (!dialog()) [...document.querySelectorAll('header button')]
    .find(b => text(b).startsWith('Check yourself')).click();
  const choice = () => all('button').find(b => text(b).startsWith(name));
  await until(name, choice);
  choice().click();
};
const summary = () => ({
  heading: all('h1, h2, h3, h4, [role=heading]').map(text).find(t => / at the first try$/.test(t)),
  text: text(dialog()),
  // A word that went wrong: its row, and the verses that it leads to.
  rows: all('li, tr').map(e => ({
    text: text(e),
    verses: [...e.querySelectorAll('button, a')].map(text),
  })),
});
"""

# Plays rounds of "Match the pairs". meanings: the shown meaning of every word of the chapter.
# misses: the words to get wrong once, each time they come, for the first rounds only.
MATCH = (
    "async ({meanings, rounds, misses = []}) => {"
    + SEE
    + r"""
  const log = [];
  await open('Match the pairs');
  for (let i = 0; i < rounds; i++) {
    const cards = () => all('button[aria-pressed]');
    await until('a round', () => cards().length && !summary().heading);
    const isGreek = b => /[\u0370-\u03ff\u1f00-\u1fff]/.test(text(b));
    const greek = cards().filter(isGreek), other = cards().filter(b => !isGreek(b));
    const round = {greek: greek.map(text), meanings: other.map(text), faults: faults()};
    log.push(round);
    for (const [n, g] of greek.entries()) {
      const own = other.find(b => text(b) === meanings[text(g)]);
      if (!own) throw Error('no meaning for ' + text(g));
      // Tried with one of the two meanings that are left over.
      const spare = other.find(b => !greek.some(g => meanings[text(g)] === text(b)));
      if (i === 0 && misses.includes(text(g))) { g.click(); spare.click(); }
      if (n % 2) { own.click(); g.click(); } else { g.click(); own.click(); }
    }
    await until('the end of the round', () => summary().heading);
    Object.assign(round, summary());
    round.faults.push(...faults());
    if (i < rounds - 1) (named('Next round') || named('Start again')).click();
  }
  return log;
}"""
)

# Plays rounds of "Take a word apart". Every question is answered until an answer is right: with
# an answer of prefer[letters of the form], if there is one, and else by chance. With stop, the
# player leaves the exercise at the first question about the form with these letters.
TAKE_APART = (
    "async ({questions, enclitics, rounds, prefer = {}, layout = false, seed = 1, stop}) => {"
    + SEE
    + r"""
  const log = [], answers = new Set(Object.values(questions).flat());
  const chance = n => { seed = (seed * 48271) % 2147483647; return seed % n; };
  const letters = t => {
    t = t.toLowerCase().normalize('NFD').replace(/\u0300/g, '\u0301')
      .replace(/[^\p{L}\p{M}]/gu, '').replace(/([\u0301\u0342].*)\u0301/, '$1');
    const plain = t.replace(/[\u0301\u0342]/g, '');
    return enclitics.includes(plain) && !/^τι\u0301/.test(t) ? plain : t;
  };
  const value = b => text(b)[0].toLowerCase() + text(b).slice(1);
  const options = () => all('button').filter(b => answers.has(value(b)));
  const question = () => all('h1, h2, h3, h4, [role=heading]').map(text).find(t => questions[t]);
  const forward = () => named('Next word') || named('See the result');
  await open('Take a word apart');
  for (let i = 0; i < rounds; i++) {
    const round = {words: []};
    log.push(round);
    for (let more = true; more;) {
      await until('a word', () => question() === 'What is it?' && !summary().heading);
      const greek = all('[lang=grc]').sort((a, b) => text(b).length - text(a).length);
      const verse = greek[0], marked = [...verse.children].map(text);
      const word = {
        verse: text(verse),
        marked,
        large: greek.slice(1).map(text),
        place: all('*').filter(e => !e.children.length).map(text)
          .find(t => /^\d of \d$/.test(t)),
        questions: [],
        faults: [],
      };
      const range = document.createRange();
      range.selectNodeContents(verse);
      if (verse.children[0]) range.setEndBefore(verse.children[0]);
      // How many words stand before the marked one.
      word.n = range.toString().trimStart().split(/\s/).length - 1;
      round.words.push(word);
      if (stop && letters(marked[0]) === stop) return log;
      const wanted = prefer[letters(marked[0] || '')] || [];
      while (question()) {
        const q = question(), shown = options().map(value), asked = {q, shown, wrong: []};
        word.questions.push(asked);
        word.faults.push(...(layout ? faults() : []));
        while (question() === q) {
          const left = options().filter(b => !b.disabled);
          if (!left.length) throw Error(`no way on at ${marked[0]}: ${q}`);
          const b = left.find(b => wanted.includes(value(b))) || left[chance(left.length)];
          const answer = value(b);
          b.click();
          const again = () => options().find(b => value(b) === answer)?.disabled;
          await until('an answer', () => question() !== q || again());
          if (question() === q) {
            asked.wrong.push(answer);
            const said = all('[role=status]').map(text).join(' ');
            if (said !== '✗ Incorrect. Try again.') word.faults.push('said: ' + said);
          } else asked.right = answer;
          const at = document.activeElement;
          if (!dialog().contains(at) || at === dialog() || at.disabled)
            word.faults.push(`the focus is lost after ${q}`);
        }
        const also = text(dialog()).match(/✓ Correct\. This form can also be ([^.]*)\./);
        asked.also = also ? also[1].split(' or ') : [];
      }
      await until('the end of the word', forward);
      word.end = text(dialog());
      word.faults.push(...(layout ? faults() : []));
      more = text(forward()) === 'Next word';
      forward().click();
    }
    await until('the result', () => summary().heading);
    Object.assign(round, summary());
    round.faults = faults();
    if (i < rounds - 1) named('More words').click();
  }
  return log;
}"""
)


class Check:
    """The dialog "Check yourself" of an open page."""

    def __init__(self, r):
        self.r, self.page, self.dialog = r, r.page, r.dialog

    @property
    def entry(self):
        return self.r.button(ENTRY)

    def button(self, name):
        return self.dialog.get_by_role("button", name=name, exact=True)

    def heading(self, name):
        return self.dialog.get_by_role("heading", name=name, exact=True)

    def link(self, name):
        """Something to click that leads to a verse: a button or a link."""
        return self.button(name).or_(self.dialog.get_by_role("link", name=name, exact=True))

    def open(self, exercise=None):
        # Without a wait: as long as the page has no such button, every test says so at once.
        assert self.entry.count() == 1, f'the header has no button "{ENTRY}"'
        self.entry.click()
        expect(self.heading(ENTRY)).to_be_visible()
        if exercise:
            self.choice(exercise).click()
            expect(self.heading(exercise)).to_be_visible()
        return self

    def choice(self, exercise):
        return self.dialog.get_by_role("button", name=re.compile(f"^{exercise}"))

    def expect_closed(self):
        expect(self.dialog).to_have_count(0)

    @property
    def status(self):
        return self.dialog.get_by_role("status")

    def read_out(self):
        """What a screen reader adds to the name of the focused element: its description, and
        the status."""
        return self.dialog.evaluate("""d => {
          const e = document.activeElement;
          const ids = (e.getAttribute('aria-describedby') || '').split(/\\s+/).filter(Boolean);
          const status = [...d.querySelectorAll('[role=status]')];
          return [...ids.map(id => document.getElementById(id)).filter(Boolean), ...status]
            .map(e => e.textContent).concat(e.ariaDescription || '').join(' ');
        }""")

    def ink(self, sign):
        """The colours of a sign and of the word beside it."""
        return self.dialog.evaluate(
            """(d, sign) => {
              const walker = document.createTreeWalker(d, NodeFilter.SHOW_TEXT), found = new Set();
              while (walker.nextNode()) if (RegExp(sign).test(walker.currentNode.data))
                found.add(getComputedStyle(walker.currentNode.parentElement).color);
              return [...found];
            }""",
            sign,
        )

    def card(self, text):
        """A Greek word or a meaning in "Match the pairs"."""
        return self.dialog.locator("button[aria-pressed]").filter(
            has_text=re.compile(f"^\\s*{re.escape(text)}\\s*$")
        )

    def cards(self):
        """The Greek words and the meanings of the round, from the top."""
        texts = self.dialog.locator("button[aria-pressed]").all_inner_texts()
        greek = [t for t in texts if re.search("[\u0370-\u03ff\u1f00-\u1fff]", t)]
        return greek, [t for t in texts if t not in greek]

    def chosen(self):
        return self.dialog.locator("button[aria-pressed=true]").all_inner_texts()

    def question(self, name):
        expect(self.heading(name)).to_be_visible()

    def option(self, answer):
        return self.button(answer[0].upper() + answer[1:])

    def options(self):
        answers = {a[0].upper() + a[1:] for some in QUESTIONS.values() for a in some}
        texts = self.dialog.get_by_role("button").all_inner_texts()
        return [t[0].lower() + t[1:] for t in texts if t in answers]

    def match(self, words, rounds, misses=()):
        """Plays rounds of "Match the pairs" from the start."""
        assert self.entry.count() == 1, f'the header has no button "{ENTRY}"'
        meanings = {w.lemma: w.meaning for w in words}
        return self.page.evaluate(
            MATCH, {"meanings": meanings, "rounds": rounds, "misses": list(misses)}
        )

    def take_apart(self, rounds, **options):
        """Plays rounds of "Take a word apart" from the start."""
        assert self.entry.count() == 1, f'the header has no button "{ENTRY}"'
        fixed = {"questions": QUESTIONS, "enclitics": list(ENCLITIC), "rounds": rounds}
        return self.page.evaluate(TAKE_APART, {**fixed, **options})


def once_per_chapter(browser, play, chosen=()):
    """Plays a chapter once and keeps what happened for all tests that ask, a failure too:
    otherwise each of them would wait for the same thing in vain. The screen is a narrow phone,
    where a word has the least room. chosen: what else the player itself changes in the storage."""
    kept = {}

    def run(chapter):
        r = Reader(browser, width=375, height=800, script=seeded(chapter))
        try:
            log = play(Check(r.open(f"#{chapter}")), chapter)
            assert r.errors == [] and {write[1] for write in r.writes()} <= {KEY, *chosen}
            return log
        except (AssertionError, Error) as error:
            return error
        finally:
            r.context.close()

    def played(chapter):
        if chapter not in kept:
            kept[chapter] = run(chapter)
        if isinstance(kept[chapter], Exception):
            pytest.fail(f"John {chapter} could not be played: {kept[chapter]}", pytrace=False)
        return kept[chapter]

    return played
