"""What the two exercises of "Check yourself" may ask and must accept, worked out from data/john.

This is code of the tests' own. The page has to come to the same answers by itself.

Some forms are left open here (OPEN): a rule would give them a parsing that Greek does not have,
or the rules do not reach one that it does have. The tests take either answer for that parsing.
"""

import re
import unicodedata
from collections import Counter
from typing import NamedTuple

GREEK = re.compile("[\u0370-\u03ff\u1f00-\u1fff]")


def bare(text):
    """A word without the punctuation around it; in 5:3 a bracket opens right after a word."""
    return text.strip("().,·;—")


def letters(text):
    """What makes two words the same form: not the case of letters, grave or acute, punctuation
    or the mark of elision."""
    text = unicodedata.normalize("NFD", bare(text).lower())
    return text.replace("\u0300", "\u0301").replace("’", "").replace("'", "")


def without_accents(text):
    return re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFD", text))


def is_name(lemma):
    return lemma[0].isupper()


# Match the pairs

KINDS = "noun|adjective|adverb|participle|infinitive"
TENSES = "present|imperfect|future|first|second|aorist|perfect|pluperfect"
# "Negative adverb" and "interrogative adverb" are other kinds of words, as in the prototype.
PAIRED = re.compile(rf"({KINDS}|{TENSES})\b")
# The words of a meaning that two pairs of one round may share.
SMALL = set("to the of a an be for in on at up out into with one’s own not one".split())


class Word(NamedTuple):
    lemma: str
    meaning: str
    verses: tuple


def shown_meaning(meaning):
    return re.sub(r"\s*\([^)]*\)", "", meaning).strip()


def telling(meaning):
    """The words of a meaning that count when two meanings are compared."""
    return set(re.findall("[a-z’]+", shown_meaning(meaning).lower())) - SMALL


def clash(a, b):
    return bool(telling(a.meaning) & telling(b.meaning))


def words_to_match(verses):
    """The words of a chapter, the most common first, those equally common as they are met."""
    count, meaning, where = Counter(), {}, {}
    for verse in verses:
        for w in verse["greek"]:
            if PAIRED.match(w["form"]) and not is_name(w["lemma"]) and telling(w["meaning"]):
                count[w["lemma"]] += 1
                meaning[w["lemma"]] = shown_meaning(w["meaning"])
                where.setdefault(w["lemma"], {})[verse["verse"]] = None
    return [Word(x, meaning[x], tuple(where[x])) for x, _ in count.most_common()]


def next_round(waiting):
    """The Greek words of a round: from the front, each that shares no meaning with one before."""
    chosen = []
    for word in waiting:
        if len(chosen) < 6 and not any(clash(word, other) for other in chosen):
            chosen.append(word)
    return chosen


# Take a word apart

CASES = ["nominative", "genitive", "dative", "accusative", "vocative"]
GENDERS = ["masculine", "feminine", "neuter"]
NUMBERS = ["singular", "plural"]
# Every question, in the order of asking, with its answers in the order of the grammar tables.
QUESTIONS = {
    "What is it?": ["noun", "verb", "adjective", "pronoun"],
    "Which form of the verb?": [
        "indicative",
        "subjunctive",
        "imperative",
        "infinitive",
        "participle",
    ],
    "Which tense?": ["present", "imperfect", "future", "aorist", "perfect", "pluperfect"],
    "Which voice?": ["active", "middle", "passive"],
    "Which person and number?": [f"{p} person {n}" for n in NUMBERS for p in ("1st", "2nd", "3rd")],
    "Which case?": CASES,
    "Which number and gender?": [f"{n}, {g}" for n in NUMBERS for g in GENDERS],
    "Singular or plural?": NUMBERS,
}


class Parsing(NamedTuple):
    kind: str
    mood: str = ""
    tense: str = ""
    voice: str = ""
    person: str = ""  # with its number: "3rd person plural"
    case: str = ""
    number: str = ""
    gender: str = ""

    def answers(self):
        """The right answer to every question that applies, by question."""
        both = f"{self.number}, {self.gender}" if self.gender else ""
        alone = "" if self.gender else self.number
        first = (self.kind, self.mood, self.tense, self.voice, self.person, self.case)
        answers = zip(QUESTIONS, (*first, both, alone), strict=True)
        return {question: answer for question, answer in answers if answer}


def parsing(form):
    """The parsing that the exercise asks for, or None for a word that it never asks about."""
    kind = next((k for k in ("noun", "adjective") if form.startswith(k)), "")
    if "pronoun," in form and not re.match("negative|reciprocal", form):
        kind = "pronoun"
    if re.match(rf"(participle|infinitive|{TENSES})\b", form):
        kind = "verb"
    if not kind:
        return None
    found = {}
    if kind == "verb":
        mood = re.search("participle|infinitive|subjunctive|imperative", form)
        voice = re.search(r" (active|middle|passive)(?!-| \(deponent)", form)
        person = re.search(r"\d\w\w person (singular|plural)", form)
        found["mood"] = mood[0] if mood else "indicative"
        found["tense"] = re.search(rf"\b({'|'.join(QUESTIONS['Which tense?'])})\b", form)[0]
        found["voice"] = voice[1] if voice else ""
        found["person"] = person[0] if person else ""
    ending = re.search(rf"({'|'.join(CASES)}) (singular|plural)(?:, (\w+))?", form)
    if ending:
        case, number, gender = ending.groups(default="")
        found.update(case=case, number=number, gender=gender if gender in GENDERS else "")
    return Parsing(kind, **found)


FIRST, THIRD = "1st person singular", "3rd person plural"
STRAIGHT = ("nominative", "accusative")  # the two cases that a neuter does not tell apart


def by_rules(form, lemma, p, stems):
    """The parsings that one step of the rules gives to a form that has this one. stems: the
    verbs with a first aorist active somewhere in John."""
    end, head = without_accents(letters(form)), without_accents(lemma)
    case, number, gender = p.case, p.number, p.gender
    turned = {"nominative": "accusative", "accusative": "nominative"}.get(case)
    mood = {"indicative": "subjunctive", "subjunctive": "indicative"}.get(p.mood)
    # 1 Neuter: nominative = accusative.
    if gender == "neuter" and turned:
        yield p._replace(case=turned)
    # 2 Not nouns, genitive or dative: masculine = neuter.
    if p.kind != "noun" and case in ("genitive", "dative") and gender in ("masculine", "neuter"):
        yield p._replace(gender="neuter" if gender == "masculine" else "masculine")
    # 3 Genitive plural of pronouns and of adjectives in -ος: all genders.
    if (case, number) == ("genitive", "plural") and gender:
        if p.kind == "pronoun" or p.kind == "adjective" and head.endswith("ος"):
            yield from (p._replace(gender=g) for g in GENDERS)
    # 4 Adjectives in -ος, form in -ον; 5 participles in -τα, and τίνα and τινα.
    many = p.mood == "participle" and end.endswith("τα") or p.kind == "pronoun" and end == "τινα"
    one = p.kind == "adjective" and head.endswith("ος") and end.endswith("ον")
    if one or many:
        neuter = "plural" if many else "singular"
        if (case, number, gender) == ("accusative", "singular", "masculine"):
            yield from (p._replace(case=c, number=neuter, gender="neuter") for c in STRAIGHT)
        if (number, gender) == (neuter, "neuter") and turned:
            yield p._replace(case="accusative", number="singular", gender="masculine")
    # 6 Nouns and adjectives in -εις, plural: nominative = accusative.
    if p.kind in ("noun", "adjective") and end.endswith("εις") and number == "plural" and turned:
        yield p._replace(case=turned)
    # 7 Feminine in -ας, not accented there: genitive singular = accusative plural.
    if gender == "feminine" and re.search("[ριε]α$", head) and re.search("ας$", letters(form)):
        other = {("genitive", "singular"): ("accusative", "plural")}
        other |= {there: here for here, there in other.items()}
        if (case, number) in other:
            case, number = other[case, number]
            yield p._replace(case=case, number=number)
    # 8 A vocative equal to the dictionary form can be nominative; not the other way round.
    if p.case == "vocative" and letters(form) == letters(lemma):
        yield p._replace(case="nominative")
    if p.tense == "present" and p.person:
        # 9 The 2nd person plural: indicative = imperative.
        if p.person == "2nd person plural" and lemma != "εἰμί" and p.mood != "subjunctive":
            yield p._replace(mood="imperative" if p.mood == "indicative" else "indicative")
        # 10 The 1st person singular in -ω, and 11 verbs in -άω: indicative = subjunctive.
        regular = p.person == FIRST and end.endswith("ω") and not head.endswith("μι")
        if mood and (regular or head.endswith("αω")):
            yield p._replace(mood=mood)
    if p.voice == "active":
        # 12 In -σω, -ξω, -ψω: first aorist subjunctive = future indicative.
        if p.person == FIRST and re.search("[σξψ]ω$", end):
            if (p.tense, p.mood) == ("aorist", "subjunctive"):
                yield p._replace(tense="future", mood="indicative")
            if p.tense == "future" and lemma in stems:
                yield p._replace(tense="aorist", mood="subjunctive")
        # 13 Imperfect in -ον, -ουν, -ων and second aorist in -ον: the 1st person singular = the
        # 3rd plural.
        past = {"imperfect": "(ον|ουν|ων)$", "aorist": "ον$"}.get(p.tense)
        if past and p.mood == "indicative" and p.person in (FIRST, THIRD) and re.search(past, end):
            yield p._replace(person=THIRD if p.person == FIRST else FIRST)
        # 14 Present or future in -ουσι(ν): the 3rd person plural = a participle, dative plural.
        if p.tense in ("present", "future") and re.search("ουσιν?$", end):
            if (p.mood, p.person) == ("indicative", THIRD):
                dative = p._replace(mood="participle", person="", case="dative", number="plural")
                yield from (dative._replace(gender=g) for g in ("masculine", "neuter"))
            if (case, number) == ("dative", "plural") and gender != "feminine":
                yield Parsing("verb", "indicative", p.tense, "active", THIRD)
    # 15 Present, imperfect, perfect, pluperfect: middle = passive.
    if p.tense not in ("", "future", "aorist") and p.voice in ("middle", "passive"):
        yield p._replace(voice="middle" if p.voice == "passive" else "passive")


# Left open, by the letters of the form and what is in doubt about it.
OPEN = {
    # The neuter of ἄλλος is ἄλλο, so rule 4 is wrong.
    "ἄλλον": lambda p: p.gender == "neuter",
    # These pronouns have no neuter, so rule 2 is wrong.
    **dict.fromkeys(["ἐμαυτοῦ", "σεαυτοῦ", "σεαυτῷ"], lambda p: p.gender == "neuter"),
    # The aorist in -κα has another subjunctive (θῶ, ἀφῶ, δῶ), so rule 12 is wrong; yet John 17:2
    # has δώσῃ.
    **dict.fromkeys(["δώσω", "θήσω", "ἀφήσω"], lambda p: p.tense == "aorist"),
    # The dictionary form is the masculine ὄψιος, so rule 7 does not say whether it applies.
    "ὀψίας": lambda p: p.case == "accusative",
    # Vocatives that can be nominative and accusative too, but no rule says so.
    **dict.fromkeys(["τεκνία", "παιδία"], lambda p: p.case in STRAIGHT),
}
OPEN = {letters(form): doubt for form, doubt in OPEN.items()}


class Gospel:
    """What the letters of a form can be, by all of John and by the rules."""

    def __init__(self, john):
        self.met, self.stems = {}, set()
        for word in (w for verses in john.values() for v in verses for w in v["greek"]):
            p = parsing(word["form"])
            if p:
                self.met.setdefault(letters(word["text"]), {})[word["lemma"], p] = None
            if "first aorist active" in word["form"]:
                self.stems.add(word["lemma"])

    def parsings(self, form):
        """All that the form can be. What a rule gives is the start of the next step."""
        found = dict(self.met[letters(form)])
        waiting = list(found)
        while waiting:
            lemma, p = waiting.pop()
            for q in by_rules(form, lemma, p, self.stems):
                if (lemma, q) not in found:
                    found[lemma, q] = None
                    waiting.append((lemma, q))
        return {p for _, p in found}

    def sure_and_possible(self, form):
        """The parsings that must be right, and with them those that are left open."""
        possible, doubt = self.parsings(form), OPEN.get(letters(form))
        if not doubt:
            return possible, possible
        if letters(form) in (letters("τεκνία"), letters("παιδία")):
            more = {p._replace(case=c) for p in possible for c in STRAIGHT}
            return possible, possible | more
        return {p for p in possible if not doubt(p)}, possible


def forms_to_ask(verses):
    """The forms of a chapter that the exercise asks about: their letters, with every place
    (verse, word) of each, both from 0."""
    places = {}
    for v, verse in enumerate(verses):
        for n, w in enumerate(verse["greek"]):
            if parsing(w["form"]) and not is_name(w["lemma"]):
                places.setdefault(letters(w["text"]), []).append((v, n))
    return places
