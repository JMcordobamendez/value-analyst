"""Whether a short text is written in a language other than Spanish, told by its function words. It only
says so when it is sure enough (spec 2026-12-26): a leaf module, with no dependency."""

from __future__ import annotations

import re

# Function words of Spanish.
SPANISH = frozenset(
    "de la en que se un y el los las del al una por para con su sus es lo le pero como más muy también "
    "está están hay este esta estos estas desde hasta sin sobre ser fue han".split())
# Each other language: the function words Spanish does not write; those of SPANISH that it writes too
# (they say nothing against it: «de la» is French as well, while in a text in English it is a name); and its
# words that Spanish writes too, which count only beside one of its own.
FOREIGN = tuple(tuple(frozenset(words.split()) for words in language) for language in (
    ("the of and to in is are was were be been have had we our their its that this with for from at by not "
     "will would which or it they than but an has more over these may again across through despite",
     "", "no on all as can"),
    ("les des et est sont nous vous dans pour avec aux ont été cette leur leurs qui du au ne notre",
     "de la en que se un y es", ""),
    ("der die und ist sind mit von nicht auf für im den dem ein eine wir werden wurde hat haben", "es", ""),
    ("il gli della delle dei degli di che è sono nel nella dell alla anche stato stati sulla",
     "la lo le un una con del al se", ""),
))
# The words that join the parts of a name («House of Fraser», «Compagnie des Alpes et du Mont Blanc»): between
# two capitalised words they are of the name and tell nothing of the text.
JOINERS = frozenset("of and the for de des du la le les et und der die den für von del della dei degli da di "
                    "y el".split())
# Words of Portuguese, Catalan and Latin: with one of them the text is in doubt, for they are close to
# Spanish or share words with English or French.
DOUBTFUL = frozenset(
    "amb els dels aquest aquesta però perquè més não uma são foi com em ao pelo pela anys companyia són "
    "vendes cetera dubio aequi sunt quod".split())
LETTERS = re.compile(r"[^\W\d_]+")
POSSESSIVE = re.compile(r"['’]s\b")


def _telling(text: str) -> list[str]:
    """The words of ``text``, folded, without those that join the parts of a name."""
    kept: list[str] = []
    joiners: list[str] = []  # held until the next word says whether they stand between two names
    named = False  # the last word kept is capitalised
    words = LETTERS.findall(POSSESSIVE.sub("", text))
    for i, word in enumerate(words):
        if i and word == "The" and words[i + 1:] and words[i + 1][0].isupper():
            named = True  # «The Walt Disney Company» inside a sentence: the article is of the name
            continue
        if word in JOINERS:
            joiners.append(word)
            continue
        if not (named and word[0].isupper()):
            kept += joiners
        joiners, named = [], word[0].isupper()
        kept.append(word)
    return [word.casefold() for word in kept + joiners]


def not_spanish(text: str) -> bool:
    """True when the function words of one other language are two at least and more than twice those of
    Spanish that the language does not share, and none is of Portuguese, Catalan or Latin. The words that
    join a name do not count."""
    words = _telling(text)
    if DOUBTFUL.intersection(words):
        return False
    for own, shared, weak in FOREIGN:
        theirs = sum(word in own for word in words)
        if theirs:
            theirs += sum(word in weak for word in words)
        if theirs >= 2 and theirs > 2 * sum(word in SPANISH - shared for word in words):
            return True
    return False
