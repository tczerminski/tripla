"""The sentences of a chapter, from its rows of syntax.tsv and the hand-written labels.

Reading and checking the files is the work of build.py.
"""

import re

KINDS = {"purpose", "result", "reason", "content", "condition", "time", "comparison"}
# Participles and infinitives by the mood in their code: they never carry a sentence.
NOT_FINITE = {"P": "participle", "N": "infinitive"}


def _depth(clause, clauses):
    parent = clauses[clause]["parent"]
    return _depth(parent, clauses) + 1 if parent else 0


def _link(clause, clauses):
    """The word that a clause depends on: its own, or the one it goes on under.

    In "that he may not perish but have life" the second clause has no link of its own.
    """
    before = [
        one["link"]
        for number, one in clauses.items()
        if one["parent"] == clauses[clause]["parent"] and "link" in one and number <= clause
    ]
    return before[-1]


def _clause(number, clauses, labels):
    clause = {"words": clauses[number]["words"], "depth": _depth(number, clauses)}
    if link := clauses[number].get("link"):
        clause |= {"link": link, **labels[tuple(link)], "checked": False}
    return clause


def _verb(word, clause, role, code, clauses):
    if role == "verb":
        return {"word": word, "why": "link", "link": _link(clause, clauses)}
    if role == "pointer":
        return {"word": word, "why": "pointer"}
    # Letters only: in V-2API-3S the P is the voice, and a dot would take the 2 for the tense.
    mood = re.match("V-2?[A-Z]{2}([PN])", code)
    return {"word": word, "why": NOT_FINITE[mood[1]] if mood else "relative"}


def sentences(chapter, rows, codes, labels):
    """The sentences in the shape of the JSON file.

    A row is (verse, word number, sentence, clause, parent, role). The codes and the labels
    are by (verse, word number).
    """
    grouped = {}
    for row in rows:
        grouped.setdefault(row[2], []).append(row)
    found = []
    for words in grouped.values():
        clauses = {}
        for verse, n, _, number, parent, role in words:
            clause = clauses.setdefault(number, {"parent": parent, "words": []})
            clause["words"].append([verse, n])
            if role == "link":
                clause["link"] = [verse, n]
        found.append(
            {
                # A reader's record of reviews will point at it, so it may not depend on how
                # many sentences stand before this one.
                "id": f"{chapter}:{words[0][0]}:{words[0][1]}",
                "main": [[verse, n] for verse, n, *_, role in words if role == "main"],
                "clauses": [_clause(number, clauses, labels) for number in clauses],
                "verbs": [
                    _verb([verse, n], number, role, codes[verse, n], clauses)
                    for verse, n, _, number, _, role in words
                    if codes[verse, n].startswith("V-") and role != "main"
                ],
            }
        )
    return found
