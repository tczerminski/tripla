"""Takes John apart into sentences and clauses, from the syntax trees of MACULA Greek.

A tree says which words belong together. What counts as a sentence or a clause is decided here
(ADR 0010), because the trees also call a clause with γάρ subordinate, and make a speech the
object of "said".
"""

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from functools import cache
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
# "Look", "behold" and "come", without accents: they point at what the next verb says. ἴδετε is
# not one of them, because it is what the others are to do (δεῦτε ἴδετε).
POINTING = {"ιδου", "ιδε", "δευτε", "δευρο"}
CLOSING = tuple(",.·;)—")
PHRASES = {"np", "pp"}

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
    # The narrator adds what the servants knew, and at 4:2 who it was that baptised.
    (2, 9, 18): "ᾔδεισαν",
    (4, 2, 5): "ἐβάπτιζεν",
    (5, 36, 25): "μαρτυρεῖ",
    # εἰ μὴ ὁ ὢν παρὰ τοῦ Θεοῦ, οὗτος ἑώρακεν.
    (6, 46, 15): "ἑώρακεν",
    (8, 25, 16): "λαλῶ",
    (8, 26, 13): "ἐστιν",
    # ὑμεῖς λέγετε answers "if he called them gods".
    (10, 36, 11): "λέγετε",
    (13, 23, 1): "ἦν",
    # Here and at 14:5: a question after the first one, and not a part of it.
    (9, 19, 18): "βλέπει",
    (14, 5, 10): "οἴδαμεν",
    (14, 16, 8): "δώσει",
    # "Because I live, you also will live", as the BSB and the UBG have it.
    (14, 19, 18): "ζήσετε",
    # "So I do" is not a part of what the world shall know.
    (14, 31, 17): "ποιῶ",
    (16, 15, 7): "ἐστιν",
    # The verb of ἵνα, after ἣν ἠγάπησάς με.
    (17, 26, 17): "ᾖ",
    # They could read it because the place was near, not because of the languages.
    (19, 20, 21): "ἦν",
    # As at 9:19.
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
# Clauses that hang on another one than in the tree: a word of the clause, and one of the clause
# that it hangs on.
HANGS_ON = {
    # "We know that he does not hear sinners, but hears the one who does his will", and the same
    # at 7:29: what is known, or the reason, has two parts.
    ((7, 29, 10), "ἀπέστειλεν"): ((7, 29, 2), "οἶδα"),
    ((9, 31, 19), "ἀκούει"): ((9, 31, 1), "οἴδαμεν"),
    # "He was a thief and took what was put in": both are the reason why he said it.
    ((12, 6, 21), "ἐβάσταζεν"): ((12, 6, 1), "εἶπεν"),
    ((14, 19, 13), "ὅτι"): ((14, 19, 18), "ζήσετε"),
    # "That the world may know ..., so I do."
    ((14, 31, 2), "ἵνα"): ((14, 31, 17), "ποιῶ"),
    # "What is this that he says to us, 'A little while ...', and 'Because I go to the Father'?"
    # The tree joins the second quotation to the first; it goes with the question.
    ((16, 17, 27), "Ὅτι"): ((16, 17, 10), "ἐστιν"),
}
CORRECTED = NOT_LINKS | MAIN | INNER | SPEECHES
CORRECTED |= dict(HANGS_ON.keys()) | dict(HANGS_ON.values())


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
    found = Counter((_place(w), _letters(w.text or "")) for w in book.iterfind("sentence//w"))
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
        for (place, _), (host, _) in HANGS_ON.items():
            one = self.clause.get(index.get(place))
            above = self.clause.get(index.get(host))
            # Other trees may have both words in one clause, and it cannot hang on itself.
            if one is not above:
                one.parent, one.sentence = above, above.sentence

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
            or self._verb(group) in MAIN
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

    def _verb(self, group):
        """The place of the finite verb that stands highest in a group."""
        level = [group]
        while level:
            for child in level:
                if child.tag == "w" and self._word(child).finite:
                    return self._word(child).place
            level = [child for one in level for child in self._children(one)]
        return None

    def _is_clause(self, child):
        """Whether a word or a group can be a clause beside another one."""
        if child.tag == "w":
            return self._word(child).finite and self._word(child).place not in INNER
        if self._stands_for_a_noun(child) or self._is_dependent(child):
            return False
        # A subject and a predicate are enough: the copula may be left out (Πνεῦμα ὁ Θεός).
        parts = set(child.get("rule", "").split("-"))
        copula_left_out = {"S", "P"} <= parts and "VC" not in parts
        return (
            copula_left_out
            or self._ends_with_a_stop(child)
            or any(map(self._is_clause, self._children(child)))
        )

    def _ends_with_a_stop(self, group):
        """Whether a question mark or a colon ends the clause itself: Τί οὖν;

        Such a clause needs no verb. One that ends inside it does not count.
        """
        last = self._children(group)[-1]
        word = self.words[max(self.first[w] for w in last.iter("w"))]
        own = last.tag == "w" or last.get("class") in PHRASES
        return own and group.get("class") == "cl" and word.text.endswith((";", "·"))

    def _is_speech(self, child):
        """Whether direct speech begins here. The edition marks it with a capital letter only."""
        i = self.first[child]
        word, before = self.words[i], self.words[i - 1]
        # "I say to you" is followed by a comma and no capital.
        to_you = before.text in ("ὑμῖν,", "σοι,") and self.words[i - 2].text == "λέγω"
        if to_you or word.place in SPEECHES:
            return True
        if not word.any_capital or before.lemma in ("ὅτι", "καί"):
            return False
        role = child.get("role", "")
        if child.tag == "wg" and child.get("class") not in PHRASES:
            return (
                role.startswith("o")
                or (word.capital and not before.closes)
                or self.after_saying[i]
            )
        return self.after_saying[i] and (word.capital or role in ("o", "aux"))

    def _subject_before(self, link, others):
        """The subject, if it stands before the linking word: ἡ γυνὴ ὅταν τίκτῃ λύπην ἔχει.

        The tree has it in the dependent clause, but it is the subject of the main verb too. A
        relative word is not: ἅτινα ἐὰν γράφηται.
        """
        return [
            part
            for other in others
            for part in other
            if part.get("role") == "s"
            and self.first[part] < self.first[link]
            and not self._word(part).code.startswith("R-")
        ]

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
                # What follows is a remark of the narrator, not of the one who reports the
                # speech: οὐ γὰρ συνχρῶνται, or that Scripture was fulfilled.
                self._split(rest, Clause(), False)
                return clause
            elif self._is_link(child, children):
                dependent = clause.dependent(self._word(child))
                if all(map(self._joins, waiting)):
                    self._give(waiting, dependent, inner)
                else:
                    # ὃν ὑμεῖς λέγετε, ὅτι ...
                    self._give(waiting, clause, inner)
                self._give([child], dependent, inner)
                self._split(rest, dependent, False)
                self._give(self._subject_before(child, rest), clause, inner)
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
        if waiting and self._word(waiting[0]).lemma == "ἀλλά":
            # "To do not my will but the will of him who sent me": no clause of its own, but a
            # part of the one before it.
            clause = self.clause[self.first[waiting[0]] - 1]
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
        parent = None if "γάρ" in near or self._verb(child) in MAIN else clause.parent
        return Clause(parent, None, clause.sentence)

    def _give(self, children, clause, inner, full=False):
        last = clause
        for child in children:
            if child.tag == "w":
                self.clause[self.first[child]] = clause
                if inner or self._word(child).place in INNER:
                    self.inner.add(self.first[child])
            else:
                deeper = inner or self._stands_for_a_noun(child)
                last = self._split(self._children(child), clause, deeper, full)
        return last


def _cut(words, clause):
    """Ends every sentence at a full stop, also where the tree goes on over it.

    A clause with words on both sides becomes two. Its linking word stays where it stands.
    """
    part, parts = 0, {}
    for word in words:
        parts[word.place] = part
        part += "." in word.text

    @cache
    def piece(one, part):
        link = one.link if one.link and parts[one.link.place] == part else None
        return Clause(one.parent and piece(one.parent, part), link, (one.sentence, part))

    return {i: piece(one, parts[words[i].place]) for i, one in clause.items()}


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
    clause = _cut(words, reader.clause)
    _tidy(words, clause, reader.inner)

    sentences, numbers = {}, {}
    for i in range(len(words)):
        inside = sentences.setdefault(clause[i].sentence, {})
        numbers.setdefault(clause[i], inside.setdefault(clause[i], len(inside) + 1))
    order = {sentence: n for n, sentence in enumerate(sentences, 1)}

    points = [_letters(word.text) in POINTING for word in words]
    carried = {
        clause[i]
        for i, word in enumerate(words)
        if word.finite and i not in reader.inner and not points[i]
    }

    lines = [HEADER]
    for i, word in enumerate(words):
        one = clause[i]
        if word is one.link:
            role = "link"
        elif not word.finite:
            role = ""
        elif i in reader.inner:
            role = "relative"
        elif one.parent or one.link:
            role = "verb"
        else:
            role = "pointer" if points[i] and one in carried else "main"
        cells = [*word.place, order[one.sentence], numbers[one], numbers.get(one.parent, ""), role]
        lines.append("\t".join(map(str, cells)) + "\n")
    return "".join(lines)
