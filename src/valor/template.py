"""The sections of the note, as the template of the skill writes them (spec, "Report template"): a
level-two heading each, in this order, numbered from 0 («Resumen») to 11 («Interrogatorio»), and from
template version 2 a 12th, the annex. Leaf module: the interrogation reads section 10 from it,
``check-delivery`` the whole list."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from valor.tablesyntax import table_blocks

# The title of each section as ``pdfreport.title_of`` reads it (its number and emphasis dropped,
# casefolded), in the order of the template. Version 1 is the twelve of the parent spec; version 2 (Plan 8)
# adds the annex, which holds what a decision does not need on a first reading and a reviewer does.
SECTIONS_V1 = ("resumen", "ficha", "clasificación de lynch", "contabilidad a 10 años", "métricas a 10 años",
               "graham", "fosos (dorsey)", "calidad (buffett, munger, fisher)", "competencia",
               "señales de alerta contables", "lo que no sé", "interrogatorio")
ANNEX_TITLE = "anexo técnico"
SECTIONS_V2 = (*SECTIONS_V1, ANNEX_TITLE)
UNKNOWN_SECTION, INTERROGATION_SECTION, ANNEX_SECTION = 10, 11, 12
TEMPLATE_VERSIONS = (1, 2)
TEMPLATE_VERSION = 2  # what ``report-tables --run`` writes; a run that says nothing is a version 1
HEADING = re.compile(r"(?m)^## +(.+?)[ \t]*$")


class TemplateVersionError(Exception):
    """The run file names a template version this engine does not read."""


def template_version(run: dict[str, Any]) -> int:
    """The template version of a run: 1 when the run says none (written before Plan 8), else what it says,
    which has to be a whole number this engine knows (a ``True``, a ``2.0`` or a text is not one)."""
    found = run.get("template_version", 1)
    if type(found) is int and found in TEMPLATE_VERSIONS:
        return found
    raise TemplateVersionError(f"the run file declares template version {found!r}, which this engine does "
                               "not read (it knows 1 and 2): run `valor report-tables ... --run` again, "
                               "or use the engine that wrote it")


def sections_of(version: int) -> tuple[str, ...]:
    """The titles of the sections a note of that template version has, in order."""
    return SECTIONS_V2 if version == 2 else SECTIONS_V1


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
    """The section of the template with that number, if the note has it (the numbers of version 2 start
    like those of version 1)."""
    wanted = SECTIONS_V2[number]
    return next((s for s in sections(text) if s.title == wanted), None)
