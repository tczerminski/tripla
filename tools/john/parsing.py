"""Turns a Robinson parsing code into words, with the terms Mounce's grammar uses."""

import re

CASES = {"N": "nominative", "G": "genitive", "D": "dative", "A": "accusative", "V": "vocative"}
NUMBERS = {"S": "singular", "P": "plural"}
GENDERS = {"M": "masculine", "F": "feminine", "N": "neuter"}
PERSONS = {"1": "1st", "2": "2nd", "3": "3rd"}
TENSES = {
    "P": "present",
    "I": "imperfect",
    "F": "future",
    "A": "aorist",
    "R": "perfect",
    "L": "pluperfect",
}
VOICES = {
    "A": "active",
    "M": "middle",
    "P": "passive",
    "E": "middle-passive",
    "D": "middle (deponent)",
    "O": "passive (deponent)",
    "N": "middle-passive (deponent)",
}
MOODS = {"S": "subjunctive", "M": "imperative", "O": "optative"}

# Codes that stand for the whole description.
WHOLE = {
    "ADV": "adverb",
    "ADV-C": "adverb, comparative",
    "ADV-S": "adverb, superlative",
    "ADV-I": "interrogative adverb",
    "ADV-N": "negative adverb",
    "ADV-K": "adverb, crasis",
    "CONJ": "conjunction",
    "CONJ-N": "negative conjunction",
    "COND": "conditional particle",
    "COND-K": "conditional particle, crasis",
    "PRT": "particle",
    "PRT-I": "interrogative particle",
    "PRT-N": "negative particle",
    "HEB": "Hebrew word",
    "ARAM": "Aramaic word",
    "N-PRI": "proper noun, indeclinable",
    "A-NUI": "numeral, indeclinable",
}
KINDS = {
    "N": "noun",
    "A": "adjective",
    "T": "article",
    "P": "personal pronoun",
    "D": "demonstrative pronoun",
    "R": "relative pronoun",
    "K": "relative pronoun",
    "I": "interrogative pronoun",
    "X": "indefinite pronoun",
    "C": "reciprocal pronoun",
    "F": "reflexive pronoun",
    "S": "possessive adjective",
}
SUFFIXES = {"C": "comparative", "S": "superlative", "K": "crasis"}
# Declined numbers carry the code of an ordinary adjective.
NUMERALS = {"εἷς", "τρεῖς", "τέσσαρες", "διακόσιοι", "τριακόσιοι", "πεντακισχίλιοι"}

PREPOSITION_CASES = {
    "ἐν": "dative",
    "σύν": "dative",
    "εἰς": "accusative",
    "ἀνά": "accusative",
    "ἐκ": "genitive",
    "ἀπό": "genitive",
    "πρό": "genitive",
    "ἀντί": "genitive",
    "ἔμπροσθεν": "genitive",
    "ἐνώπιον": "genitive",
}
# Coded as adverbs, but prepositions when a genitive follows.
ADVERBS_WITH_GENITIVE = {"χωρίς", "ὀπίσω"}
# Coded as deponent, though these have an active in the same tense and a true middle sense.
NOT_DEPONENT = {"ποιέω", "βουλεύω", "θερμαίνω"}

# Possessives have two numbers: the possessor's, then that of the thing possessed.
NOMINAL = re.compile(
    r"([NATPDRKIXCFS])-([123]?)([SP]?)([NGDAV])([SP])([MFN]?)(?:-(C|S|N|K|ATT))?"
)
# Each mood takes its own ending: person and number, case, number and gender, or nothing.
VERB = re.compile(
    r"V-(2?)([PIFARL])([AMPEDON])"
    r"(?:([ISMO])-([123])([SP])|(P)-([NGDAV])([SP])([MFN])|(N))(?:-ATT)?"
)


def governed_case(following):
    """The case of the first declined word among the codes that follow a preposition."""
    for code in following:
        if nominal := NOMINAL.fullmatch(code):
            return CASES[nominal[4]]
        if (verb := VERB.fullmatch(code)) and verb[8]:
            return CASES[verb[8]]
    return None


def describe(code, lemma, governs=None):
    """The description of a word; `governs` is the case of the words after it."""
    if code == "PREP":
        case = PREPOSITION_CASES.get(lemma, governs)
        oblique = case in ("genitive", "dative", "accusative")
        return f"preposition with {case}" if oblique else "preposition"
    if code == "ADV" and lemma in ADVERBS_WITH_GENITIVE and governs == "genitive":
        return "preposition with genitive"
    # The accent marks that οὐκοῦν ("so then") no longer negates, whatever its code says.
    if lemma == "οὐκοῦν":
        code = "ADV"
    if code in WHOLE:
        return WHOLE[code]
    if nominal := NOMINAL.fullmatch(code):
        return _nominal(nominal, lemma)
    if verb := VERB.fullmatch(code):
        return _verb(verb, lemma)
    raise ValueError(f"unknown parsing code: {code!r}")


def _nominal(match, lemma):
    letter, person, possessor, case, number, gender, suffix = match.groups()
    # Only personal words may lack a gender; anything else is a cut-off code.
    if not (person or gender):
        raise ValueError(f"unknown parsing code: {match[0]!r}")
    kind = KINDS[letter]
    if suffix == "N":
        kind = "negative pronoun"
    elif lemma in NUMERALS:
        kind = "numeral"
    parts = [kind]
    if person:
        owner = f" {NUMBERS[possessor]}" if possessor else ""
        parts.append(f"{PERSONS[person]} person{owner}")
    parts.append(f"{CASES[case]} {NUMBERS[number]}")
    if gender:
        parts.append(GENDERS[gender])
    if suffix in SUFFIXES:
        parts.append(SUFFIXES[suffix])
    return ", ".join(parts)


def _verb(match, lemma):
    second, tense, voice, mood, person, number, participle, case, case_number, gender, infinitive = (
        match.groups()
    )
    name = TENSES[tense]
    if second and tense in "AF":
        name = f"second {name}"
    elif tense == "A" and voice not in "PO":
        name = f"first {name}"
    if lemma != "εἰμί":
        words = VOICES[voice]
        if lemma in NOT_DEPONENT:
            words = words.removesuffix(" (deponent)")
        # ἀπεκρίθη and ἀπεκρίνατο share one code, so neither middle nor passive is safe to say.
        if lemma == "ἀποκρίνομαι" and tense == "A":
            words = words.removeprefix("middle ")
        name = f"{name} {words}"
    if infinitive:
        return f"infinitive, {name}"
    if participle:
        return f"participle, {name}, {CASES[case]} {NUMBERS[case_number]}, {GENDERS[gender]}"
    if mood in MOODS:
        name = f"{name}, {MOODS[mood]}"
    return f"{name}, {PERSONS[person]} person {NUMBERS[number]}"
