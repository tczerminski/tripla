"""The exercise "Find the backbone": what the page must say about the sentences of a chapter, and
a player that goes through its rounds.

The player clicks inside the page, as those in exercises.py do, and writes down all that it sees;
the tests judge it. Besides what is said there, it relies on this:
- in the first step the words of the sentence are buttons in a text with lang="grc";
- the longest text with lang="grc" is the sentence, and its words are divided by spaces;
- where words are left out stands "…", an image with the name "words left out";
- a clause at a glance is a list item: its Greek has lang="grc", and what is not Greek is its label;
- the translation is all that stands between the last clause and the line "In red: the main verbs.".
"""

import json
import re
from dataclasses import dataclass

from exercises import ENTRY, SEE
from grammar import letters
from pages import JOHN, ROOT

BACKBONE = "Find the backbone"
GREEN = "rgb(60, 92, 28)"
# In the order in which they are always offered.
KINDS = {
    "purpose": "what for?",
    "result": "with what outcome?",
    "reason": "why?",
    "content": "what is it, or what is said?",
    "condition": "if what?",
    "time": "when?",
    "comparison": "like what?",
}
OPTIONS = [f"{kind.capitalize()}: {question}" for kind, question in KINDS.items()]
QUESTIONS = {
    1: "Which is the main verb?",
    2: "This sentence has two main verbs. Find both.",
    3: "This sentence has three main verbs. Find all three.",
    4: "This sentence has four main verbs. Find all four.",
    5: "This sentence has five main verbs. Find all five.",
}
LEFT_OUT = "words left out"
START = "Choose a word in the sentence."
MORE = "✓ Correct. One more."


def bare(text):
    """A word as the page names it: without punctuation, but with the mark of elision."""
    return re.sub(r"^[(—]+|[.,·;()—]+$", "", text)


@dataclass
class Link:
    word: int
    kinds: list
    note: str
    clause: list


@dataclass
class Clause:
    text: str
    label: str
    depth: int
    main: list


class Sentence:
    """A sentence of the data as its reader should meet it. Its words are numbered from 0."""

    def __init__(self, data, verses):
        texts = {(v["verse"], n): w["text"] for v in verses for n, w in enumerate(v["greek"], 1)}
        places = sorted(tuple(w) for c in data["clauses"] for w in c["words"])
        number = {place: i for i, place in enumerate(places)}
        # Words that follow each other in the chapter, also over the end of a verse.
        order = {place: i for i, place in enumerate(texts)}
        near = [order[b] == order[a] + 1 for a, b in zip(places, places[1:], strict=False)]

        def numbers(words):
            return [number[tuple(w)] for w in words]

        def shown(words):
            """These words as they are shown: with a mark wherever the text between is missing."""
            parts = [self.words[words[0]]]
            for a, b in zip(words, words[1:], strict=False):
                parts += [self.words[b]] if b == a + 1 and near[a] else ["…", self.words[b]]
            return parts

        self.id = data["id"]
        self.words = [texts[place] for place in places]
        self.shown = shown(list(range(len(places))))
        self.text = " ".join(self.shown)
        self.place = "John " + self.id.rsplit(":", 1)[0]
        self.main = numbers(data["main"])
        self.verbs = {number[tuple(v["word"])]: v for v in data["verbs"]}
        self.clauses, links = [], []
        for c in data["clauses"]:
            words = numbers(c["words"])
            label = "goes on" if c["depth"] else "main statement"
            if "link" in c:
                label = " or ".join(c["kinds"])
                links.append(Link(number[tuple(c["link"])], c["kinds"], c["note"], words))
            text = " ".join(shown(words))
            main = [self.words[i] for i in words if i in self.main]
            self.clauses.append(Clause(text, label, c["depth"], main))
        self.links = sorted(links, key=lambda link: link.word)
        # Not more than three are asked.
        self.asked = self.links[:3]
        self.first_link = letters(self.words[self.links[0].word]) if links else None
        self.long = len(self.clauses) > 2
        self.fits = bool(self.main and (self.verbs or self.links))
        self.reasons = {
            i: "✗ Incorrect. " + self._reason(i, texts)
            for i in range(len(places))
            if i not in self.main
        }

    def _reason(self, i, texts):
        word = self.bare_word(i)
        if i not in self.verbs:
            return "Not a verb."
        verb = self.verbs[i]
        if verb["why"] == "link":
            return f"{word} stands in the clause that {bare(texts[tuple(verb['link'])])} opens."
        call = "come" if letters(word).startswith("δευ") else "look"
        return {
            "participle": f"{word} is a participle: it describes, it is not a main verb.",
            "infinitive": f"{word} is an infinitive: it depends on another word, "
            "it is not a main verb.",
            # True of "whom God sent" and of "he knows who opened" alike.
            "relative": f"{word} stands in a clause that is only a part of another one.",
            "pointer": f"{word} points (“{call}!”). It is not a main verb.",
        }[verb["why"]]

    def bare_word(self, i):
        return bare(self.words[i])

    def named(self):
        """Its main verbs, as the page names them when all are found."""
        return ", ".join(self.bare_word(i) for i in self.main)


def wrong_kind(kind):
    return (
        f"✗ Incorrect. {kind.capitalize()} would answer “{KINDS[kind]}”. "
        "Try that question on the sentence."
    )


def fitting(data):
    """The sentences of a chapter's JSON that the exercise may ask about, by id."""
    made = [Sentence(s, data["verses"]) for s in data.get("sentences", [])]
    return {s.id: s for s in made if s.fits}


def chapter_file(chapter):
    path = ROOT / JOHN / f"{chapter:02}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def sentences_of(chapter):
    return fitting(chapter_file(chapter))


# What the reader sees of one view.
LOOK = (
    SEE
    + r"""
const HEADS = {
  verbs: /^(Which is the main verb\?|This sentence has \w+ main verbs\..*)$/,
  link: /^What does \S+ bring in\?$/,
  glance: /^The sentence at a glance$/,
  end: /^\d of \d right the first time$/,
};
const heads = () => all('h1, h2, h3, h4, [role=heading]').map(text);
const head = () => heads().find(t => Object.values(HEADS).some(h => h.test(t)));
const kind = () => Object.keys(HEADS).find(k => heads().some(t => HEADS[k].test(t)))
  || (named('Go on') ? 'open' : null);
const place = () => all('*').filter(e => !e.children.length).map(text)
  .find(t => /^John \d+:\d+ · /.test(t));
const textNodes = root => {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), found = [];
  while (walker.nextNode()) found.push(walker.currentNode);
  return found;
};
// How a text is painted: its colour, how far it is dimmed, and the colour under it.
const paint = e => {
  const color = getComputedStyle(e).color;
  let opacity = 1, under = null;
  for (; e; e = e.parentElement) {
    const style = getComputedStyle(e);
    opacity *= style.opacity;
    if (!under && !/^rgba\(.*, 0\)$|^transparent$/.test(style.backgroundColor))
      under = style.backgroundColor;
  }
  return [color, opacity, under].join(' / ');
};
const isGap = n => n.data.trim() === '…';
// Whether every mark of words left out has its name and is nothing to press.
const gaps = () => textNodes(dialog()).filter(isGap).map(n => n.parentElement)
  .map(e => e.matches('[role=img]') && e.ariaLabel === 'words left out' && !e.closest('button'));
// The Greek words of an element, each with the paint of its first letter.
const painted = root => {
  const letters = textNodes(root)
    .filter(n => n.parentElement.closest('[lang]').lang === 'grc' || isGap(n))
    .flatMap(n => { const p = paint(n.parentElement); return [...n.data].map(c => [c, p]); });
  const words = [];
  let word = null;
  for (const [c, p] of letters) {
    if (/\s/.test(c)) { word = null; continue; }
    if (!word) words.push(word = {text: '', paint: null});
    word.text += c;
    if (/\p{L}/u.test(c)) word.paint ||= p;
  }
  return words;
};
const greek = () => all('[lang=grc]').filter(e => !e.closest('h1, h2, h3, h4, [role=heading]'))
  .sort((a, b) => text(b).length - text(a).length)[0];
const wordButtons = () => all('button').filter(b => b.closest('[lang]').lang === 'grc');
// The colours of a sign and of the word beside it.
const ink = sign => [...new Set(textNodes(dialog()).filter(n => sign.test(n.data))
  .map(n => getComputedStyle(n.parentElement).color))];
const verdict = () => all('*').filter(e => getComputedStyle(e).display !== 'inline')
  .map(text).filter(t => t.startsWith('✓')).pop() || null;
// What a screen reader says when the focus comes to a new view. A status that is there from the
// start is not read out: only a change of it is.
const heard = () => {
  const e = document.activeElement;
  const ids = (e.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean);
  return [e, ...ids.map(id => document.getElementById(id))].filter(Boolean).map(text)
    .concat(e.ariaDescription || '').join(' ');
};
const boxes = e => {
  const range = document.createRange();
  range.selectNodeContents(e);
  return [...range.getClientRects()];
};
// What stands between the tree and the line below it: the pieces of its text that can be seen, each
// with its colour, whether it is dimmed, and its language; and how many boxes there are.
const between = found => {
  const last = all('li').pop(), line = textNodes(dialog())
    .find(n => n.data.trim().startsWith('In red: the main verbs.'));
  const follows = (a, b) => a.compareDocumentPosition(b) === Node.DOCUMENT_POSITION_FOLLOWING;
  return found.filter(n => follows(last, n) && follows(n, line));
};
const isSeen = e => e.getClientRects().length
  && e.checkVisibility({opacityProperty: true, visibilityProperty: true});
const translation = () => ({
  pieces: between(textNodes(dialog())).filter(n => isSeen(n.parentElement)).map(n => ({
    text: n.data, color: getComputedStyle(n.parentElement).color,
    dim: !!n.parentElement.closest('.dim'), lang: n.parentElement.closest('[lang]').lang,
  })),
  // The colour of a word that is neither red nor dimmed.
  plain: getComputedStyle(all('li')[0]).color,
  boxes: between(all('*')).filter(isSeen).length,
});
// The faults of any view, a title that touches its neighbours, and a word too narrow to touch.
const allFaults = () => {
  const found = faults();
  const title = all('h2')[0], beside = [all('button')[0],
    all('*').find(e => !e.children.length
    && /^(John \d+(:\d+ · .*)?|\d+ of \d+|again)$/.test(text(e)))].filter(Boolean);
  for (const a of boxes(title)) for (const b of beside.flatMap(boxes))
    if (a.top < b.bottom && b.top < a.bottom && a.left < b.right + 4 && b.left < a.right + 4)
      found.push('the title touches its neighbour: ' + place());
  for (const b of wordButtons())
    if (b.getBoundingClientRect().width < 23.9) found.push('narrow: ' + text(b));
  return [...new Set(found)];
};
"""
)

# Plays rounds from the start. sentences: by place and text, which words and which kinds are right.
# A mistake is made only in the sentences with a number in "at" (all of them without it), and in
# one that has come back only with "again": words, kinds = 'one' or 'all' of the wrong answers.
# With luck, chance alone tells in which sentences, also those that have come back, and whether
# with a word or a kind; it is a chance of the player's own, because the page needs that of the
# browser. With stop, the player leaves the exercise at the first question about this sentence.
PLAY = (
    "async ({sentences, offered, rounds, words, kinds, at, again, layout, last, stop,"
    " luck, seed = 1}) => {"
    + LOOK
    + r"""
  const log = [];
  const wrongs = (some, how) => how === 'all' ? some : how === 'one' ? some.slice(0, 1) : [];
  const roll = () => { seed = (seed * 48271) % 2147483647; return seed / 2147483647; };
  const see = () => ({
    kind: kind(), head: head(), text: text(dialog()), place: place(), verdict: verdict(),
    ink: ink(/✓|Correct/), heard: heard(), gaps: gaps(), faults: layout ? allFaults() : [],
  });
  // Clicks what is wrong and tells what came of it.
  const miss = async (b, more) => {
    b.click();
    await until('a word or an answer struck out: ' + text(b), () => b.disabled);
    const e = document.activeElement;
    return {
      ...more,
      text: text(dialog()),
      said: all('[role=status]').map(text).join(' '),
      ink: ink(/✗|Incorrect/),
      struck: getComputedStyle(b).textDecorationLine,
      lost: !dialog().contains(e) || e === dialog() || e.disabled,
    };
  };
  await open('Find the backbone');
  for (let r = 0; r < rounds; r++) {
    const round = {came: []};
    log.push(round);
    await until('a sentence', () => kind() === 'verbs');
    while (kind() !== 'end') {
      const step = see(), sentence = text(greek());
      const own = sentences[place().split(' · ')[0] + '|' + sentence];
      if (!own) throw Error(`not a sentence to ask about: ${place()} ${sentence}`);
      if (stop && own.id === stop) return log;
      const back = !/ · \d of \d$/.test(place()), number = +place().match(/ · (\d)|$/)[1];
      const failing = luck ? roll() < luck : back ? again : !at || at.includes(number);
      if (luck) [words, kinds] = roll() < .5 ? ['one', 'none'] : ['none', 'one'];
      const it = {
        id: own.id, back, verbs: step, sentence: painted(greek()), buttons: wordButtons().map(text),
        said: all('[role=status]').map(text), missed: [], found: [], links: [],
      };
      round.came.push(it);
      const buttons = wordButtons();
      if (failing) for (const i of wrongs(own.wrong, words))
        it.missed.push(await miss(buttons[i], {i}));
      for (const i of own.main) {
        const before = paint(buttons[i]);
        buttons[i].click();
        await until('the mark of a right word: ' + text(buttons[i]),
          () => kind() !== 'verbs' || paint(buttons[i]) !== before);
        if (kind() === 'verbs')
          it.found.push({said: all('[role=status]').map(text).join(' '), ink: ink(/✓|Correct/)});
      }
      for (const right of own.kinds) {
        await until('a question about a link', () => kind() === 'link');
        const asked = {...see(), sentence: painted(greek()), missed: []};
        it.links.push(asked);
        const options = all('button').filter(b => /^[A-Z][a-z]+: .*\?$/.test(text(b)));
        asked.options = options.map(text);
        const option = k => options.find(b => text(b).toLowerCase().startsWith(k + ':'));
        if (failing) for (const k of wrongs(offered.filter(k => !right.includes(k)), kinds))
          asked.missed.push(await miss(option(k), {kind: k}));
        const question = head();
        asked.chosen = right.at(last ? -1 : 0);
        const chosen = option(asked.chosen);
        chosen.click();
        await until('an answer to ' + question, () => !chosen.isConnected);
        if (kind() === 'open') {
          asked.open = {...see(), sentence: text(greek())};
          named('Go on').click();
        }
      }
      await until('the sentence at a glance', () => kind() === 'glance');
      it.glance = {...see(), clauses: all('li').map(li => {
        const words = painted(li), first = textNodes(li).find(n => n.data.trim());
        const range = document.createRange();
        range.selectNodeContents(first);
        return {
          words,
          label: textNodes(li)
            .filter(n => n.parentElement.closest('[lang]').lang !== 'grc' && !isGap(n))
            .map(n => n.data).join('').trim(),
          left: range.getBoundingClientRect().left,
        };
      }), buttons: all('button').map(text), translation: translation()};
      (named('Next sentence') || named('See the result')).click();
      await until('what follows', () => kind() === 'verbs' || kind() === 'end');
    }
    round.end = {...see(), buttons: all('button').map(text), rows: all('li').map(li => ({
      greek: painted(li).map(w => w.text).join(' '),
      verses: [...li.querySelectorAll('button, a')].map(text),
    }))};
    if (r < rounds - 1) named('Another round').click();
  }
  return log;
}"""
)


def play(check, sentences, rounds=1, **plan):
    """Plays rounds of the exercise from the choices; the plan is explained at PLAY."""
    assert check.entry.count() == 1, f'the header has no button "{ENTRY}"'
    if not check.dialog.count():
        check.open()
    elif check.button("All exercises").count():
        check.button("All exercises").click()
    assert check.choice(BACKBONE).count() == 1, f'there is no exercise "{BACKBONE}"'
    known = {
        f"{s.place}|{s.text}": {
            "id": s.id,
            "main": s.main,
            "wrong": list(s.reasons),
            "kinds": [link.kinds for link in s.asked],
        }
        for s in sentences.values()
    }
    return check.page.evaluate(
        PLAY, {"sentences": known, "offered": list(KINDS), "rounds": rounds, **plan}
    )


def missed(it):
    """Whether a sentence got a wrong answer when it came."""
    return bool(it["missed"] or any(view["missed"] for view in it["links"]))


class Rounds:
    """The rules of the order, as a model beside the page: which sentences a chapter still has
    waiting in this pass, which one closed the last round, and what is on its way back. The page
    chooses by chance, so the model does not foretell a round; it says of each step whether the
    rules allow it."""

    def __init__(self, own):
        self.own, self.closed = own, None
        self.size = min(5, len(own))
        self.start()

    def start(self):
        """Coming in from the choices: a new pass, but the last round is not forgotten."""
        self.waiting = set(self.own)
        self.passes = 0
        # How often a long sentence was asked while short ones were left for later rounds.
        self.long_early = 0

    def follow(self, r):
        came = r["came"]
        new = [it["id"] for it in came if not it["back"]]
        assert len(set(new)) == len(new) == self.size
        spare = max(0, self.size - len(self.waiting))
        filling = [i for i in new if i not in self.waiting]
        assert len(filling) == spare, "a sentence comes again before all have come"
        asked, coming_back = [], {}
        for n, it in enumerate(came):
            own = self.own[it["id"]]
            for other in coming_back:
                coming_back[other][0] += 1
            if it["back"]:
                others, enough = coming_back.pop(own.id)
                # The count includes the sentence itself.
                assert others - 1 >= enough, f"{own.id} came back after {others - 1} others"
            else:
                self._new(own, asked, new, filling)
                asked.append(own.id)
                if missed(it):
                    pending = self.size - len(asked) + len(coming_back)
                    coming_back[own.id] = [0, min(2, pending)]
            assert it["verbs"]["place"].endswith(
                " · again" if it["back"] else f" · {len(asked)} of {self.size}"
            ), n
        assert not coming_back
        wrong = [it["id"] for it in came if not it["back"] and missed(it)]
        assert r["end"]["head"] == f"{self.size - len(wrong)} of {self.size} right the first time"
        assert [row["greek"] for row in r["end"]["rows"]] == [self.own[i].text for i in wrong]
        self.closed = came[-1]["id"]
        if spare:
            self.waiting = set(self.own) - set(filling)
            self.passes += 1
            return
        self.waiting -= set(new)
        if any(self.own[i].long for i in new) and any(not self.own[i].long for i in self.waiting):
            self.long_early += 1
        if not self.waiting:
            self.waiting = set(self.own)
            self.passes += 1

    def _new(self, own, asked, new, filling):
        later = new[len(asked) + 1 :]
        if not asked:
            assert own.id != self.closed or self.size == 1, "it closed the last round"
        # The sentence that closed the last round may be the only short one, and then waits.
        short_later = [i for i in later if not self.own[i].long and i != self.closed]
        assert not own.long or not short_later, f"{own.id} is long and comes before short ones"
        before = self.own[asked[-1]] if asked else None
        if not before or not own.first_link or before.first_link != own.first_link:
            return
        # Which others could stand here instead.
        could = set(later)
        if own.id in filling:
            could |= set(self.own)
        elif not filling:
            could |= self.waiting
        others = [
            i
            for i in could - set(asked) - {own.id}
            if self.own[i].long == own.long and self.own[i].first_link != own.first_link
        ]
        assert not others, f"{own.id} has the same first link as {before.id} before it"
