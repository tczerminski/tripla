"""What the two exercises of "Check yourself" may ask and must accept, worked out from data/john.

This is code of the tests' own. The page has to come to the same answers by itself.
"""

import re
import unicodedata
from collections import Counter
from typing import NamedTuple

GREEK = re.compile("[\u0370-\u03ff\u1f00-\u1fff]")


def bare(text):
    """A word without the punctuation around it; in 5:3 a bracket opens right after a word."""
    return text.strip("().,·;—")


# Words that lean on the word before them and lose their accent to it, or keep one: μου and μού.
ENCLITICS = "ἐστιν εἰμι εἰσιν ἐστε ἐσμεν με μου μοι σε σου σοι τινα τινες τινων".split()


def letters(text):
    """What makes two words the same form: not the case of letters, grave or acute, punctuation
    or the mark of elision, nor an accent that comes or goes with an enclitic. Τίς and τις stay
    two words, and so do τίνες and τινές."""
    text = unicodedata.normalize("NFD", bare(text).lower())
    text = text.replace("\u0300", "\u0301").replace("’", "").replace("'", "")
    # The second accent of οὗτός comes from the enclitic after it.
    text = re.sub("([\u0301\u0342].*)\u0301", r"\1", text)
    unaccented = re.sub("[\u0301\u0342]", "", text)
    if unaccented in ENCLITIC and not re.match("τι\u0301", text):
        return unaccented
    return text


ENCLITIC = {unicodedata.normalize("NFD", word) for word in ENCLITICS}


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


# Words whose meanings share no word, and still the meaning of one fits the other as well.
SYNONYMS = [
    set(group.split())
    for group in """
    κόλπος στῆθος
    λυπέω θρηνέω κλαίω
    ἱμάτιον ἱματισμός
    νόσημα ἀσθένεια
    ὄχλος πλῆθος
    ζητέω ἐραυνάω
    κράζω κραυγάζω βοάω φωνέω
    κλέπτης λῃστής
    λύπη θλῖψις
    λόγος ῥῆμα λαλιά
    ἔργον κόπος
    πᾶς ἅπας ὅλος
    μένω ἐπιμένω σκηνόω
    ἀπέρχομαι ἀναχωρέω
    φαίνω φωτίζω
    δοκέω λογίζομαι
    ἐγείρω ἐξυπνίζω
    ἀφίημι ἀπολύω
    ἐμβλέπω θεάομαι θεωρέω
    κίνησις ταραχή
    ὀσμή μύρον
    """.strip().splitlines()
]


def clash(a, b):
    """Whether two words may not meet in a round, because a right answer could count as wrong."""
    synonyms = any({a.lemma, b.lemma} <= group for group in SYNONYMS)
    return synonyms or bool(telling(a.meaning) & telling(b.meaning))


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


FIRST, SECOND, THIRD = "1st person singular", "2nd person singular", "3rd person plural"
STRAIGHT = ("nominative", "accusative")  # the two cases that a neuter does not tell apart
# Adjectives in -ος with one form for masculine and feminine, most of them compounds.
TWO_ENDINGS = set(
    """αἰώνιος πολύτιμος ἀποσυνάγωγος ἀναμάρτητος ἄπιστος ἄραφος ἐπάρατος ἐπίγειος ἐπουράνιος""".split()
)
# Never taken apart: adjectives that dictionaries list as nouns too, so that "What is it?" has no
# one answer, and those whose endings were not settled at the time, as with πλήρης.
LEFT_OUT = set(
    """φίλος ἀνθρωποκτόνος διάβολος ἁμαρτωλός ἔρημος ὄψιος πρεσβύτερος συγγενής τετράμηνος
    λιθόστρωτος ὀρφανός ἐπαυτοφώρῳ πλήρης""".split()
)


def by_rules(form, lemma, p):
    """The parsings that one step of the rules gives to a form that has this one."""
    end, head = without_accents(letters(form)), without_accents(lemma)
    case, number, gender = p.case, p.number, p.gender
    adjective, pronoun, participle = (
        p.kind == "adjective",
        p.kind == "pronoun",
        p.mood == "participle",
    )
    # The comparatives in John: μείζων, πλείων, ἐλάσσων, χείρων. Two of them are listed under
    # the plain adjective.
    comparative = adjective and re.match("μειζ|πλει|ελασσ|χειρ", end)
    turned = {"nominative": "accusative", "accusative": "nominative"}.get(case)
    mood = {"indicative": "subjunctive", "subjunctive": "indicative"}.get(p.mood)
    # 1 Neuter: nominative = accusative.
    if gender == "neuter" and turned:
        yield p._replace(case=turned)
    # 2 Not nouns, genitive or dative: masculine = neuter.
    # Not the reflexives of the 1st and 2nd person, which have no neuter.
    oblique = p.kind != "noun" and case in ("genitive", "dative")
    if oblique and gender in ("masculine", "neuter") and lemma not in ("ἐμαυτοῦ", "σεαυτοῦ"):
        yield p._replace(gender="neuter" if gender == "masculine" else "masculine")
    # 3 Genitive plural of pronouns, adjectives in -ος, μέγας and participles in -μένων: all
    # genders.
    if (case, number) == ("genitive", "plural") and gender:
        regular = adjective and re.search("ος$|^μεγας$", head)
        if pronoun or regular or participle and end.endswith("μενων"):
            yield from (p._replace(gender=g) for g in GENDERS)
    # Adjectives of two endings, those of the third declension, comparatives, τίς and τις:
    # masculine = feminine.
    third = adjective and head.endswith("ης")
    if lemma in TWO_ENDINGS or third or comparative or pronoun and head == "τις":
        if gender in ("masculine", "feminine"):
            yield p._replace(gender="feminine" if gender == "masculine" else "masculine")
    # 4 The accusative masculine = the neuter singular: adjectives in -ος, form in -ον, but not
    # ἄλλος with its neuter ἄλλο; -οῦν from -οῦς; ὅσον, ποῖον, τοσοῦτον; participles in -μενον,
    # but not the active μένον, whose masculine is μένοντα.
    one = (
        (adjective and head.endswith("ος") and end.endswith("ον") and lemma != "ἄλλος")
        or (adjective and head.endswith("ους") and end.endswith("ουν"))
        or (pronoun and end in ("οσον", "ποιον", "τοσουτον"))
        or (participle and p.voice != "active" and end.endswith("μενον"))
    )
    # 5 The accusative masculine = the neuter plural: participles in -τα, πάντα and ἅπαντα, τίνα
    # and τινα; ἀληθῆ; μείζω and μείζονα.
    many = (
        (participle and end.endswith("τα"))
        or (adjective and end in ("παντα", "απαντα"))
        or (pronoun and end == "τινα")
        or (third and end.endswith("η"))
        or (comparative and re.search("(ω|ονα)$", end))
    )
    if one or many:
        neuter = "plural" if many else "singular"
        if (case, number, gender) == ("accusative", "singular", "masculine"):
            yield from (p._replace(case=c, number=neuter, gender="neuter") for c in STRAIGHT)
        if (number, gender) == (neuter, "neuter") and turned:
            yield p._replace(case="accusative", number="singular", gender="masculine")
    # Adjectives in -ά, accented there: the feminine singular = the neuter plural. Not ἴδια,
    # whose feminine is ἰδία.
    if adjective and re.search("[ριε]ος$", head) and letters(form).endswith("α\u0301"):
        if (case, number, gender) == ("nominative", "singular", "feminine"):
            yield from (p._replace(case=c, number="plural", gender="neuter") for c in STRAIGHT)
        if (number, gender) == ("plural", "neuter") and turned:
            yield p._replace(case="nominative", number="singular", gender="feminine")
    # 6 Nouns and adjectives in -εις, and πλείους, plural: nominative = accusative.
    alike = p.kind in ("noun", "adjective") and end.endswith("εις") or end == "πλειους"
    if alike and number == "plural" and turned:
        yield p._replace(case=turned)
    # 7 Feminine nouns in -ας, not accented there: genitive singular = accusative plural.
    feminine = p.kind == "noun" and gender == "feminine" and re.search("[ριε]α$", head)
    if feminine and letters(form).endswith("ας"):
        other = {("genitive", "singular"): ("accusative", "plural")}
        other |= {there: here for here, there in other.items()}
        if (case, number) in other:
            case, number = other[case, number]
            yield p._replace(case=case, number=number)
    # 8 A vocative equal to the dictionary form can be nominative; not the other way round.
    if p.case == "vocative" and letters(form) == letters(lemma):
        yield p._replace(case="nominative")
    # So can every neuter vocative, and accusative too.
    if (p.case, p.gender) == ("vocative", "neuter"):
        yield from (p._replace(case=c) for c in STRAIGHT)
    if p.tense == "present" and p.person:
        # 9 The 2nd person plural: indicative = imperative.
        if p.person == "2nd person plural" and lemma != "εἰμί" and p.mood != "subjunctive":
            yield p._replace(mood="imperative" if p.mood == "indicative" else "indicative")
        # 10 The 1st person singular in -ω, the 2nd in -ῃ that is not active, and 11 verbs in
        # -άω: indicative = subjunctive.
        regular = p.person == FIRST and end.endswith("ω") and not head.endswith("μι")
        regular = regular or p.person == SECOND and p.voice != "active" and end.endswith("η")
        if mood and (regular or head.endswith("αω")):
            yield p._replace(mood=mood)
        # The verbs in -νω lose the -σ- of the aorist, so ἀποκρίνῃ is an aorist subjunctive too.
        if end == "αποκρινη":
            yield p._replace(tense="aorist", mood="subjunctive")
    if p.voice == "active":
        # 12 In -σω, -ξω, -ψω: first aorist subjunctive = future indicative.
        if p.person == FIRST and re.search("[σξψ]ω$", end):
            if (p.tense, p.mood) == ("aorist", "subjunctive"):
                yield p._replace(tense="future", mood="indicative")
            # Not for verbs in -μι: θήσω, but θῶ.
            if p.tense == "future" and not head.endswith("μι"):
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
    # Νίψαι: "wash yourself", or "to wash"; ἆραι in the same way. Only a verb with one syllable before the ending has
    # the same accent in both; ποιῆσαι is not ποίησαι.
    if end in ("νιψαι", "αραι"):
        yield Parsing("verb", "infinitive", "aorist", "active")
        yield Parsing("verb", "imperative", "aorist", "middle", SECOND)


class Gospel:
    """What the letters of a form can be, by all of John and by the rules."""

    def __init__(self, john):
        self.met = {}
        for word in (w for verses in john.values() for v in verses for w in v["greek"]):
            p = parsing(word["form"])
            if p:
                self.met.setdefault(letters(word["text"]), {})[word["lemma"], p] = None

    def parsings(self, form):
        """All that the form can be. What a rule gives is the start of the next step."""
        found = dict(self.met[letters(form)])
        waiting = list(found)
        while waiting:
            lemma, p = waiting.pop()
            for q in by_rules(form, lemma, p):
                if (lemma, q) not in found:
                    found[lemma, q] = None
                    waiting.append((lemma, q))
        return {p for _, p in found}


def forms_to_ask(verses):
    """The forms of a chapter that the exercise asks about: their letters, with every place
    (verse, word) of each, both from 0."""
    places = {}
    for v, verse in enumerate(verses):
        for n, w in enumerate(verse["greek"]):
            asked = not is_name(w["lemma"]) and w["lemma"] not in LEFT_OUT
            if parsing(w["form"]) and asked:
                places.setdefault(letters(w["text"]), []).append((v, n))
    return places
