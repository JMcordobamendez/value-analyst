"""Whether a short text is written in a language other than Spanish, told by its function words. It only
says so when it is sure enough (spec 2026-12-26): a leaf module, with no dependency."""

from __future__ import annotations

import re

# Function words of Spanish.
SPANISH = frozenset(
    "de la en que se un y el los las del al una por para con su sus es lo le pero como más muy también "
    "está están hay este esta estos estas desde hasta sin sobre ser fue han".split())
# Each other language: the function words Spanish does not write, and those of SPANISH that it writes too
# (they say nothing against it: «de la» is French as well, while in a text in English it is a name).
FOREIGN = tuple((frozenset(own.split()), frozenset(shared.split())) for own, shared in (
    ("the of and to in is are was were be been have had we our their its that this with for from at by not "
     "will would which or it they than but an", ""),
    ("les des et est sont nous vous dans pour avec aux ont été cette leur leurs qui du au ne notre",
     "de la en que se un y es"),
    ("der die und ist sind mit von nicht auf für im den dem ein eine wir werden wurde hat haben", "es"),
    ("il gli della delle dei degli di che è sono nel nella dell alla anche stato stati sulla",
     "la lo le un una con del al se"),
))
# Words of Portuguese and of Catalan: with one of them the text is in doubt, for both are close to Spanish.
DOUBTFUL = frozenset(
    "amb els dels aquest aquesta però perquè més não uma são foi com em ao pelo pela".split())
LETTERS = re.compile(r"[^\W\d_]+")


def not_spanish(text: str) -> bool:
    """True when the function words of one other language are two at least and more than twice those of
    Spanish that the language does not share, and none is of Portuguese or Catalan."""
    words = LETTERS.findall(text.casefold())
    if DOUBTFUL.intersection(words):
        return False
    for own, shared in FOREIGN:
        theirs = sum(word in own for word in words)
        if theirs >= 2 and theirs > 2 * sum(word in SPANISH - shared for word in words):
            return True
    return False
