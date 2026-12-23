"""Takes John apart into sentences and clauses, from the syntax trees of MACULA Greek.

A tree says which words belong together. What counts as a sentence or a clause is decided here
(ADR 0010), because the trees also call a clause with γάρ subordinate, and make a speech the
object of "said".
"""

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from xml.etree import ElementTree

HEADER = "chapter\tverse\tword\tsentence\tclause\tparent\trole\n"

SUBORDINATING = set("ὅτι ἵνα ὥστε ἐάν εἰ ὅτε ὅταν καθώς ὡς ἕως ὥσπερ ἐπεί πρίν ὅπως κἄν".split())
# Without a finite verb of its own such a word only excepts or compares, and to ask for a
# condition or a time would mislead: εἰ μὴ ἕν "except one", ὡς δεκάτη "about the tenth",
# ἕως ἄρτι "until now". ὅτι and ἵνα open a clause also where the verb is left out.
NEED_A_VERB = {"εἰ", "ἐάν", "ὡς", "καθώς", "ἕως"}
COORDINATING = {"καί", "ἀλλά", "οὐδέ", "μηδέ", "οὔτε", "ἤ", "μέντοι", "καίτοιγε"}
COORDINATING |= {"κἀγώ", "κἀκεῖνος", "κἀκεῖ"}
# These never stand first, so they belong to the clause of the word before them, also where the
# tree joins them to the whole sentence: Ὅτε οὖν ἦλθεν is one clause.
POSTPOSITIVES = {"δέ", "γάρ", "οὖν", "μέν", "μέντοι"}
SAYING = {"λέγω", "ἀποκρίνομαι", "ἐρωτάω", "ἐπερωτάω", "κράζω", "κραυγάζω", "φημί"}
CLOSING = tuple(",.·;)—")
PHRASES = {"np", "pp", "adjp", "advp", "nump"}

# Where the trees mislead in one place only: (chapter, verse, word number) to the word. The
# word is named so that a text whose words have shifted is refused, not quietly corrected in
# the wrong place.
#
# The verb after these is not theirs: "except the one who is from God: he has seen", "like the
# branch, and it withers".
NOT_LINKS = {(6, 46, 7): "εἰ", (15, 6, 9): "ὡς"}
# Verbs that carry a clause of their own, though the tree has them in one that stands for a noun.
MAIN = {
    (1, 45, 17): "εὑρήκαμεν",
    (5, 36, 25): "μαρτυρεῖ",
    # εἰ μὴ ὁ ὢν παρὰ τοῦ Θεοῦ, οὗτος ἑώρακεν.
    (6, 46, 15): "ἑώρακεν",
    (8, 25, 16): "λαλῶ",
    (8, 26, 13): "ἐστιν",
    # ὑμεῖς λέγετε answers "if he called them gods".
    (10, 36, 11): "λέγετε",
    (13, 23, 1): "ἦν",
    # A second question after the first, and not what the first one asks.
    (14, 5, 10): "οἴδαμεν",
    (14, 16, 8): "δώσει",
    (16, 15, 7): "ἐστιν",
    # The verb of ἵνα, after ἣν ἠγάπησάς με.
    (17, 26, 17): "ᾖ",
    # As at 14:5.
    (20, 15, 8): "ζητεῖς",
    # The tree supplies "this is" and takes the verb for a relative clause.
    (21, 14, 4): "ἐφανερώθη",
}
# And the reverse: verbs of a relative clause or of an indirect question, which the tree has as
# a clause beside the main one.
INNER = {
    (1, 33, 18): "ἴδῃς",
    (3, 26, 11): "ἦν",
    (3, 26, 19): "μεμαρτύρηκας",
    (5, 4, 26): "κατείχετο",
    (6, 11, 18): "ἤθελον",
    (9, 21, 4): "βλέπει",
    (9, 21, 9): "ἤνοιξεν",
    (11, 36, 7): "ἐφίλει",
    (12, 26, 9): "εἰμὶ",
    (12, 49, 17): "εἴπω",
    (12, 49, 20): "λαλήσω",
    (13, 28, 9): "εἶπεν",
    (14, 17, 9): "δύναται",
    (19, 20, 17): "ἐσταυρώθη",
}
# Scripture quoted after "that it might be fulfilled", with a noun first: its capital alone
# does not tell it from a name.
SPEECHES = {(19, 36, 8): "Ὀστοῦν"}
# "What is this that he says to us, 'A little while ...', and 'Because I go to the Father'?"
# The tree joins the second quotation to the first; it goes with the question. The value here
# is the place of the verb that the clause hangs on.
HANGS_ON = {(16, 17, 27): (16, 17, 10)}
CORRECTED = NOT_LINKS | MAIN | INNER | SPEECHES | {(16, 17, 27): "Ὅτι", (16, 17, 10): "ἐστιν"}


@dataclass
class Word:
    place: tuple[int, int, int]
    text: str
    code: str
    lemma: str

    @property
    def finite(self):
        return re.match("V-2?[A-Z]{2}[ISMO]", self.code) is not None

    @property
    def closes(self):
        return self.text.endswith(CLOSING)

    @property
    def capital(self):
        """Whether the capital letter is there for the place of the word.

        Names have one everywhere, and so have nouns such as Θεός.
        """
        noun = self.code.startswith(("N-", "A-"))
        return self.any_capital and self.lemma[0].islower() and not noun

    @property
    def any_capital(self):
        return self.text.lstrip("(—")[:1].isupper()


# Compared by identity: two clauses that look the same are still two.
@dataclass(eq=False)
class Clause:
    parent: "Clause | None" = None
    link: Word | None = None
    # Any object, shared by the clauses of one sentence.
    sentence: object = field(default_factory=object)

    def dependent(self, link):
        return Clause(self, link, self.sentence)


def _letters(text):
    """Without accents, case and punctuation, in which the two files differ."""
    return "".join(c for c in unicodedata.normalize("NFD", text) if c.isalpha()).casefold()


def _words(nestle):
    words, last, n = [], None, 0
    for line in nestle.splitlines()[1:]:
        cells = line.split("\t")
        chapter, verse = map(int, cells[0].removeprefix("John ").split(":"))
        n = n + 1 if (chapter, verse) == last else 1
        last = chapter, verse
        words.append(Word((chapter, verse, n), cells[1], cells[2], cells[5]))
    return words


def _place(element):
    return tuple(int(n) for n in re.findall("[0-9]+", element.get("ref", "")))


def _check(book, words):
    """Refuses the trees of another text: their clauses would be given to the wrong words."""
    found = Counter((_place(w), _letters(w.text)) for w in book.iterfind("sentence//w"))
    found.subtract((word.place, _letters(word.text)) for word in words)
    wrong = [place for (place, _), count in found.items() if count]
    for word in words:
        text = word.text.rstrip(",.·;")
        if text != CORRECTED.get(word.place, text):
            wrong.append(word.place)
    if wrong:
        verse = ":".join(map(str, min(wrong)[:2]))
        raise ValueError(
            f"John {verse}: the syntax trees or the corrections have other words than Nestle 1904"
        )


def _after_saying(words):
    """For each word, whether a verb of saying before it still waits for what is said."""
    waits, found = False, []
    for word in words:
        found.append(waits)
        if word.capital or word.finite:
            waits = False
        # Not λεγόμενον, "called".
        if word.lemma in SAYING and not re.match("V-2?.P", word.code):
            waits = True
        if word.text.endswith((",", ".", ";", ")", "—")):
            waits = False
    return found


class _Book:
    """Gives each word its clause (`clause`), by the index of the word in the text."""

    def __init__(self, book, words):
        self.words = words
        self.after_saying = _after_saying(words)
        index = self.index = {word.place: i for i, word in enumerate(words)}
        # The index of the first word in each group. A tree is not in the order of the text.
        self.first = {}
        for element in reversed(list(book.iter())):
            if element.tag == "w":
                self.first[element] = index[_place(element)]
            elif inside := [self.first[child] for child in element if child in self.first]:
                self.first[element] = min(inside)
        self.clause = {}
        # The words inside a relative clause or another clause that stands for a noun.
        self.inner = set()
        for sentence in book.iter("sentence"):
            self._split(self._children(sentence), Clause(), False)

    def _children(self, group):
        """The words and groups directly in a group, in the order of the text.

        The tree puts a linking word before all that it links. That order is kept, because a
        word of the clause may stand before it in the text (καὶ ἐὰν κρίνω, ἅτινα ἐὰν γράφηται).
        """
        children = [child for child in group if child in self.first]
        links = [c for c in children[:1] if self._word(c).lemma in SUBORDINATING]
        return links + sorted(children[len(links) :], key=self.first.get)

    def _word(self, child):
        return self.words[self.first[child]]

    def _is_link(self, child, siblings):
        if child.tag != "w":
            return False
        # ἄν for ἐάν opens its group (ἄν τι αἰτήσητε); in ὃς ἄν and οὐκ ἄν it follows.
        if self._word(child).lemma == "ἄν":
            return child is siblings[0]
        # ὃ ἐάν is "whatever".
        whatever = self.words[self.first[child] - 1].lemma == "ὅς"
        place = self._word(child).place
        return (
            self._word(child).lemma in SUBORDINATING and not whatever and place not in NOT_LINKS
        )

    def _is_dependent(self, group):
        """Whether the group is opened by a linking word, and not by a clause that has one."""
        siblings = self._children(group)
        for n, child in enumerate(siblings):
            if self._is_link(child, siblings):
                return True
            if self._is_clause(child) or self._is_main_as_object(child, siblings[1:]):
                return False
        return False

    def _stands_for_a_noun(self, group):
        # A vp only joins the two words of a verb (ἔστιν γεγραμμένα), and a sub-CL that no
        # linking word opens is a main clause with γάρ.
        kind = group.get("class")
        if (
            kind == "vp"
            or group.get("rule") == "sub-CL"
            or group.get("type") == "group"
            or any(self._word(w).place in MAIN for w in group if w in self.first)
        ):
            return False
        return kind in PHRASES or ("role" in group.keys() and not self._goes_on(group))

    def _goes_on(self, group):
        """Whether an "object" is only the next clause of what is said.

        The tree has "you testify; your testimony is not true" as a verb and its object.
        """
        first = self._word(group)
        return (
            group.get("role") == "o"
            and not first.code.startswith(("R-", "I-", "ADV-I"))
            and self._begins_apart(group)
            and not self._is_speech(group)
        )

    def _is_clause(self, child):
        """Whether a word or a group can be a clause beside another one."""
        if child.tag == "w":
            return self._word(child).finite and self._word(child).place not in INNER
        if self._stands_for_a_noun(child) or self._is_dependent(child):
            return False
        # A subject and a predicate are enough: the copula may be left out (Πνεῦμα ὁ Θεός).
        copula_left_out = {"S", "P"} <= set(child.get("rule", "").split("-"))
        children = self._children(child)
        return copula_left_out or any(map(self._is_clause, children))

    def _is_speech(self, child):
        """Whether direct speech begins here. The edition marks it with a capital letter only."""
        i = self.first[child]
        word, before = self.words[i], self.words[i - 1]
        # "I say to you" is followed by a comma and no capital.
        to_you = before.text in ("ὑμῖν,", "σοι,") and self.words[i - 2].text == "λέγω"
        if to_you or word.place in SPEECHES:
            return True
        if not word.any_capital or before.lemma in ("ὅτι", "καί", "ἀλλά"):
            return False
        role = child.get("role", "")
        if child.tag == "wg" and child.get("class") not in PHRASES:
            return (
                role.startswith("o")
                or (word.capital and not before.closes)
                or self.after_saying[i]
            )
        return self.after_saying[i] and (word.capital or role in ("o", "o2", "aux"))

    def _host(self, link, clause):
        """The clause that this linking word hangs its own on."""
        place = HANGS_ON.get(self._word(link).place)
        return self.clause.get(self.index.get(place), clause)

    def _is_main_as_object(self, child, others):
        """Whether the tree calls the main clause the object of what follows it.

        It does so where it has mended a clause: Αὕτη ἐστὶν ἡ κρίσις, ὅτι ...
        """
        return (
            child.get("role") == "o"
            and any(self._word(w).finite for w in child.iter("w"))
            and any(
                self._is_link(other, others)
                or self._is_speech(other)
                or self._word(other).code.startswith("R-")
                for other in others
            )
        )

    def _joins(self, child):
        return child.tag == "w" and self._word(child).lemma in COORDINATING

    def _begins_apart(self, child):
        """Whether something parts this clause from the one before it.

        Nothing does in Δεῦτε ἴδετε: they stay together.
        """
        closed = self.words[self.first[child] - 1].closes
        return closed or self._word(child).lemma in COORDINATING

    def _split(self, children, clause, inner, full=False):
        """Gives the words of a group to this clause and to the clauses that open in it.

        The clause is full when it has its verb, so that the next verb begins another one.
        Returns the last of the clauses side by side: what follows the group goes with it.
        """
        # What may belong to the next clause: a connective, or the words after a comma.
        waiting = []
        for n, child in enumerate(children):
            rest = children[n + 1 :]
            if n and self._is_speech(child):
                self._give(waiting, clause, inner)
                waiting = []
                speech = self._children(child) or [child]
                if not child.get("role", "").startswith("o"):
                    # The tree does not set the speech apart: it takes all that follows.
                    if child.get("class") in PHRASES:
                        speech = [child]
                    self._split([*speech, *rest], Clause(), False)
                    return clause
                self._split(speech, Clause(), False)
            elif self._is_link(child, children):
                dependent = self._host(child, clause).dependent(self._word(child))
                self._give([*waiting, child], dependent, inner)
                self._split(rest, dependent, False)
                return clause
            elif self._is_dependent(child):
                # In "and that he came" the connective goes with "that".
                if all(map(self._joins, waiting)):
                    self._split([*waiting, *self._children(child)], clause, inner)
                else:
                    self._give([*waiting, child], clause, inner)
                waiting = []
            elif self._is_main_as_object(child, rest):
                clause = self._split(self._children(child), clause, inner)
                full = True
            elif full and child.tag == "w" and self._word(child).code.startswith("R-"):
                # σημεῖα ἐποίησεν ..., ἃ οὐκ ἔστιν γεγραμμένα: the tree has no group for it.
                self._give([*waiting, child, *rest], clause, True)
                return clause
            elif not inner and self._is_clause(child):
                i = self.first[child]
                opened = self._word(child).lemma in COORDINATING or any(
                    word.lemma in POSTPOSITIVES for word in self.words[i + 1 : i + 2]
                )
                if opened and not all(map(self._joins, waiting)):
                    # The connective shows where the next clause begins, so the words after
                    # the comma still go with this one: ..., πάντα ἑωρακότες· καὶ αὐτοὶ γὰρ ...
                    self._give(waiting, clause, inner)
                    waiting = []
                if full and (waiting or self._begins_apart(child)):
                    clause, full = self._next(clause, child), False
                clause = self._give([*waiting, child], clause, inner, full)
                waiting = []
                full = True
            elif self._joins(child):
                self._give(waiting, clause, inner)
                waiting = [child]
            elif waiting or (full and self.words[self.first[child] - 1].closes):
                waiting.append(child)
            else:
                self._give([child], self._nearest(child, clause, full), inner)
        for child in waiting:
            self._give([child], self._nearest(child, clause, full), inner)
        return clause

    def _nearest(self, child, clause, full):
        """The clause of the word before, if it stands beside this full one.

        The tree joins some words to two clauses at once: ὁμοίως in "he took the bread and gave
        it to them, and the fish likewise" (21:13).
        """
        before = self.clause.get(self.first[child] - 1, clause)
        beside = before.sentence is clause.sentence and before.parent is clause.parent
        return before if full and beside else clause

    def _next(self, clause, child):
        """The clause beside this one: under the same link, or a main clause after γάρ."""
        near = [self._word(w).lemma for w in [child, *self._children(child)] if w.tag == "w"]
        main = "γάρ" in near or any(self._word(w).place in MAIN for w in child.iter("w"))
        return Clause(None if main else clause.parent, None, clause.sentence)

    def _give(self, children, clause, inner, full=False):
        last = clause
        for child in children:
            if child.tag == "w":
                self.clause[self.first[child]] = clause
                place = self._word(child).place
                if (inner or place in INNER) and place not in MAIN:
                    self.inner.add(self.first[child])
            else:
                deeper = inner or self._stands_for_a_noun(child)
                last = self._split(self._children(child), clause, deeper, full)
        return last


def _tidy(words, clause, inner):
    """Changes to the clauses that need the whole text: see POSTPOSITIVES and NEED_A_VERB."""
    for i, word in enumerate(words[1:], 1):
        if word.lemma in POSTPOSITIVES:
            clause[i] = clause[i - 1]
    with_verb = {clause[i] for i, word in enumerate(words) if word.finite and i not in inner}

    def kept(one):
        while one.link and one.link.lemma in NEED_A_VERB and one not in with_verb:
            one = one.parent
        return one

    for i in clause:
        clause[i] = kept(clause[i])
    # Then what stood beside it under the same word has lost its link too: καθὼς σύ, Πατήρ,
    # ἐν ἐμοὶ κἀγὼ ἐν σοί.
    linked = {one.parent for one in clause.values() if one.link}
    for i, one in clause.items():
        if one.parent and one.parent not in linked:
            clause[i] = one.parent
    with_words = set(clause.values())
    for one in with_words:
        # What a clause hangs on must have words: a dependent clause may stand alone.
        while one.parent and one.parent not in with_words:
            one.parent = one.parent.parent


def syntax(trees, nestle):
    """The text of syntax.tsv, from the trees and the extract of Nestle 1904."""
    words = _words(nestle)
    book = ElementTree.fromstring(trees)
    _check(book, words)
    reader = _Book(book, words)
    clause = reader.clause
    _tidy(words, clause, reader.inner)

    sentences, numbers, linked = {}, {}, set()
    for i in range(len(words)):
        inside = sentences.setdefault(clause[i].sentence, {})
        numbers.setdefault(clause[i], inside.setdefault(clause[i], len(inside) + 1))
    order = {sentence: n for n, sentence in enumerate(sentences, 1)}
    for one in numbers:
        if one.link:
            linked.add(one.parent)
        elif one.parent not in linked:
            # It would go on under a link that is not in this sentence.
            one.parent = None

    lines = [HEADER]
    for i, word in enumerate(words):
        one = clause[i]
        if word is one.link:
            role = "link"
        elif not word.finite:
            role = ""
        elif i in reader.inner:
            role = "relative"
        else:
            role = "verb" if one.parent or one.link else "main"
        cells = [*word.place, order[one.sentence], numbers[one], numbers.get(one.parent, ""), role]
        lines.append("\t".join(map(str, cells)) + "\n")
    return "".join(lines)
