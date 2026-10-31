"""The sections of the note, as the template of the skill writes them (spec, "Report template"): a
level-two heading each, in this order, numbered from 0 («Resumen») to 11 («Interrogatorio»). Leaf
module: the interrogation reads section 10 from it, ``check-delivery`` the whole list."""

from __future__ import annotations

import re
from dataclasses import dataclass

from valor.tablesyntax import table_blocks

# The title of each section as ``pdfreport.title_of`` reads it (its number and emphasis dropped,
# casefolded), in the order of the template.
SECTIONS = ("resumen", "ficha", "clasificación de lynch", "contabilidad a 10 años", "métricas a 10 años",
            "graham", "fosos (dorsey)", "calidad (buffett, munger, fisher)", "competencia",
            "señales de alerta contables", "lo que no sé", "interrogatorio")
UNKNOWN_SECTION, INTERROGATION_SECTION = 10, 11
HEADING = re.compile(r"(?m)^## +(.+?)[ \t]*$")


def title(heading: str) -> str:
    """``## 10. Lo que *no* sé`` -> ``lo que no sé``: what ``pdfreport.title_of`` reads."""
    return re.sub(r"^[\d.\s)-]+", "", re.sub(r"[*_`]", "", heading)).strip().casefold()


@dataclass(frozen=True)
class Section:
    title: str
    start: int  # the offset of its heading
    end: int  # where the next level-two heading starts, or the end of the note

    def body(self, text: str) -> str:
        """The section without its heading line."""
        newline = text.find("\n", self.start, self.end)
        return "" if newline == -1 else text[newline + 1:self.end]


def sections(text: str) -> list[Section]:
    """The level-two sections of the note, in order; a heading inside an engine table is not one."""
    inside = [(start, end) for start, end, _ in table_blocks(text)]
    heads = [m for m in HEADING.finditer(text) if not any(a <= m.start() < b for a, b in inside)]
    return [Section(title(m[1]), m.start(), heads[i + 1].start() if i + 1 < len(heads) else len(text))
            for i, m in enumerate(heads)]


def section(text: str, number: int) -> Section | None:
    """The section of the template with that number, if the note has it."""
    wanted = SECTIONS[number]
    return next((s for s in sections(text) if s.title == wanted), None)
