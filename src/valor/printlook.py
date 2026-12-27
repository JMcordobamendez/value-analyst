"""How the printed report dresses the HTML of the note: nothing here changes a figure, and the only words
that are not the note's or the engine's table are the headings of the two groups of the interrogation.

``dress`` works on the text between the tags of what the Markdown parser made: the tags of the note in
words (``printrefs``), the marks beside the figures small, a quoted row of a table set apart from the prose.
``tiles`` turns the key figures into cards, ``flow_html`` joins the parts of a long list into one table
whose header repeats, and ``cards_html`` prints the interrogation question by question. When a table has
not the shape they expect they answer ``None`` and it is printed as any other.
"""

from __future__ import annotations

import html
import re
from collections.abc import Mapping, Sequence

from valor.printrefs import MARK, Label, safe_href, segments
from valor.tokens import numeric_tokens

# The long lists: they have no year to compare across a page, so they may run on to the next one between two
# rows, with their header again. Any other table of the engine is printed whole.
FLOWING = ("interrogation", "unknowns", "sources", "printed_measures")
ROW_NUMBERS = 5  # a quotation with this many numbers is a row of a table, not a sentence
TAG = re.compile(r"(<[^>]*>)")
FIGURE = re.compile(rf"((?:-?&lt;|-)?\d[\d.,]*(?: ?[%x])?(?: M)?(?: [A-Z]{{3}}| acc\.)?|\bno hay) ({MARK})")
QUOTE = re.compile(r"«[^«»]*»")
COMMAND = re.compile(r"\s*\(<code>valor [a-z-]+</code>\)")  # how the analyst fills a gap: not the reader's
HOW_TO_CITE = re.compile(r"Una cita \[cita: &lt;id&gt;, &lt;lugar&gt;\] se lee con esta tabla")
NOTE_REF = re.compile(r" \[(\d{1,2})\]")
CELL = re.compile(r"<td([^>]*)>(.*?)</td>", re.S)
TABLE = re.compile(r"\s*<p>(?P<caption>.*?)</p>\s*<table>\s*<thead>(?P<head>.*?)</thead>\s*"
                   r"<tbody>(?P<body>.*?)</tbody>\s*</table>\s*(?:<ul>(?P<notes>.*?)</ul>\s*)?", re.S)
ITEM = re.compile(r"<li>(.*?)</li>", re.S)
ROW = re.compile(r"<tr>(.*?)</tr>", re.S)
PART = re.compile(r" — parte \d+ de \d+")
QUESTION_NOTE = re.compile(r"Pregunta (\d+)(?:, |: )(.*)", re.S)
# The line that counts the questions (``interrogation``): a table with it numbers first those that changed
# the note, ended in «no lo sé» or stayed open, so the page may head the two groups. An older table is in the
# order of its record.
COUNTED = re.compile(r"\d+ preguntas?: ")
ANSWER = "Respuesta:"
MOVED_HEADING = "Cambiaron el informe, quedan en «no lo sé» o siguen abiertas"
STOOD_HEADING = "Se sostienen"
RUN_INS = ("Clasificación de Lynch:", "De qué depende:", "Dos lecturas.", "Último periodo:",
           "Lo que no sé, lo más importante:", "Sin precio objetivo ni veredicto:")
# one paragraph that says «En contra» once: said twice, where the second reading begins is a guess
_IN = r"(?:(?!</p>|\bEn contra[,:]).)*"
READINGS = re.compile(rf"<p>Dos lecturas\.\s+A favor:\s+({_IN})\s+En contra([,:]{_IN})</p>", re.S)


def _figures(text: str) -> str:
    return FIGURE.sub(r'<span class="fig">\1 <span class="mk">\2</span></span>', text)


def _text(text: str) -> str:
    """A run of plain text (already escaped): its marks small, and its quoted table rows apart."""
    out, last = [], 0
    for m in QUOTE.finditer(text):
        if len(numeric_tokens(m[0])) >= ROW_NUMBERS:
            out += [_figures(text[last:m.start()]), f'<span class="figs">{m[0]}</span>']
            last = m.end()
    return "".join([*out, _figures(text[last:])])


def _segment(kind: str, text: str, url: str | None, linked: bool) -> str:
    if kind == "text":
        return _text(text)
    name = {"cite": "cite", "judgement": "jud", "aside": "aside", "source": "src"}[kind]
    if url and not linked:
        return f'<a class="{name}" href="{html.escape(safe_href(url))}">{text}</a>'
    return f'<span class="{name}">{text}</span>'


def dress(rendered: str, labels: Mapping[str, Label]) -> str:
    """The text of ``rendered`` as the page prints it; its tags stay as they are."""
    escaped = {key: Label(html.escape(label.text, quote=False), label.url, label.pages)
               for key, label in labels.items()}
    out, links = [], 0
    for part in TAG.split(COMMAND.sub("", rendered)):
        if part.startswith("<"):
            links += part.startswith("<a ") - (part == "</a>")
            out.append(part)
        elif part:
            out += [_segment(s.kind, s.text, s.url, links > 0) for s in segments(part, escaped)]
    return "".join(out)


def dress_cells(rendered: str) -> str:
    """The references to the footnotes small, and a cell with no figure grey."""
    def cell(m: re.Match[str]) -> str:
        inner = NOTE_REF.sub(r'<span class="fn"> [\1]</span>', m[2])
        empty = re.match(r"—(?:<|$)", inner)
        return f'<td{m[1]}>' + (f'<span class="nil">{inner}</span>' if empty else inner) + "</td>"

    return CELL.sub(cell, rendered)


def numbered_headings(rendered: str) -> str:
    return re.sub(r"<h2>(\d+\.) ", r'<h2><span class="n">\1</span> ', rendered)


def tiles(rendered: str, anchors: tuple[str, str]) -> str | None:
    """The key figures (a table of a label and a value) as cards, with the table's caption and notes."""
    found = TABLE.fullmatch(rendered)
    rows = [CELL.findall(row) for row in ROW.findall(found["body"])] if found else []
    if not rows or any(len(row) != 2 for row in rows):
        return None
    cards = []
    for (_, label), (_, value) in rows:
        empty = " none" if value.startswith('<span class="nil">') else ""
        cards.append(f'<div class="tile"><div class="v{empty}">{value}</div>'
                     f'<div class="l">{label}</div></div>')
    notes = f'<ul class="notes">{found["notes"]}</ul>' if found["notes"] else ""
    return (f'<div class="tbl t-summary_figures">{anchors[0]}<p>{found["caption"]}</p>'
            f'<div class="tiles">{"".join(cards)}</div>{notes}{anchors[1]}</div>')


def _open(parts: Sequence[str]) -> list[re.Match[str]] | None:
    found = [TABLE.fullmatch(part) for part in parts]
    return found if found and all(found) else None


def _notes(items: Sequence[str]) -> str:
    return f'<ul class="notes">{"".join(f"<li>{i}</li>" for i in items)}</ul>' if items else ""


def flow_html(base: str, parts: Sequence[str], anchors: Sequence[tuple[str, str]]) -> str | None:
    """The parts of a long list as one table. The footnotes of a part (numbered from 1 in each) stay right
    under its rows; a line that closes every part is printed once, at the end."""
    found = _open(parts)
    if not found:
        return None
    lists = [ITEM.findall(m["notes"] or "") for m in found]
    common = [i for i in lists[0] if all(i in items for items in lists)]
    columns, body = len(re.findall(r"<th\b", found[0]["head"])), []
    for m, items, (start, end) in zip(found, lists, anchors, strict=True):
        own = [i for i in items if i not in common]
        rows = m["body"].strip()
        rows = re.sub(r"<td([^>]*)>", lambda t, start=start: f"<td{t[1]}>{start}", rows, count=1)
        if own:
            rows += f'<tr><td class="partnotes" colspan="{columns}">{_notes(own)}{end}</td></tr>'
        else:
            cut = rows.rindex("</td>")
            rows = rows[:cut] + end + rows[cut:]
        body.append(rows)
    caption = PART.sub("", found[0]["caption"])
    if base == "sources":  # the page names each source, not its id
        found_head = found[0]["head"].replace(">Id<", ">Fuente<")
        common = [HOW_TO_CITE.sub("Cada cita del texto lleva el nombre de su fuente en esta tabla", i)
                  for i in common]
    else:
        found_head = found[0]["head"]
    return (f'<div class="flow t-{base}"><p class="cap">{caption}</p><table><thead>{found_head}</thead>'
            f'<tbody>{"".join(body)}</tbody></table>{_notes(common)}</div>')


def cards_html(parts: Sequence[str], anchors: Sequence[tuple[str, str]]) -> str | None:
    """The interrogation: the contrary theses first, then each question with its outcome and its notes."""
    found = _open(parts)
    if not found:
        return None
    lead, rest, cards = [], [], []
    headed: set[bool] = set()  # the groups that have their heading
    for m, (start, end) in zip(found, anchors, strict=True):
        rows = [[inner for _, inner in CELL.findall(row)] for row in ROW.findall(m["body"])]
        if not rows or any(len(row) != 6 for row in rows):
            return None
        notes: dict[str, list[str]] = {re.sub(r"\D", "", row[0]): [] for row in rows}
        for item in ITEM.findall(m["notes"] or ""):
            of = QUESTION_NOTE.fullmatch(item)
            if of and of[1] in notes:
                notes[of[1]].append(of[2][:1].upper() + of[2][1:])
            elif item not in (*lead, *rest):
                (lead if item.startswith("Tesis") else rest).append(item)
        grouped = any(COUNTED.match(item) for item in rest)  # the count is in the first part
        for i, row in enumerate(rows):
            number, question, *outcome = row
            last = end if i == len(rows) - 1 else ""
            own = notes[re.sub(r"\D", "", number)]
            moved = grouped and (outcome[2] != "sostenida" or any(n.startswith("Corregida:") for n in own))
            if grouped and moved not in headed:
                headed.add(moved)
                cards.append(f'<h3 class="qgroup">{MOVED_HEADING if moved else STOOD_HEADING}</h3>')
            kind = "q moved" if moved else "q"
            # the answer is what is read: in the size of the text, never among the small notes
            answers = [f'<p class="ans"><b>{ANSWER}</b>{n[len(ANSWER):]}</p>' for n in own
                       if n.startswith(ANSWER)]
            cards.append(f'<div class="{kind}">{start if i == 0 else ""}<div class="qh"><b>{number}</b>'
                         f'{" · ".join(outcome)}</div><p class="ask">{question}</p>{"".join(answers)}'
                         f'{_notes([n for n in own if not n.startswith(ANSWER)])}{last}</div>')
    theses = "".join(f"<p>{item}</p>" for item in lead)
    return (f'<div class="flow t-interrogation"><div class="theses">{theses}</div>{_notes(rest)}'
            f'{"".join(cards)}</div>')


def dress_summary(rendered: str, masthead: str) -> str:
    """The first page: the name of the company as a masthead, the first paragraph larger, the paragraphs of
    the template with their opening words in bold, and the two readings side by side."""
    out = re.sub(r"<h1>(.*?)</h1>", lambda m: f'<div class="masthead">{masthead.replace("{h1}", m[0])}</div>',
                 rendered, count=1, flags=re.S)
    out = re.sub(r"(</h2>\s*)<p>", r'\1<p class="lede">', out, count=1)
    out = READINGS.sub(r'<div class="two"><p><b class="runin">A favor:</b> \1</p>'
                       r'<p><b class="runin">En contra</b>\2</p></div>', out)
    for words in RUN_INS:
        out = out.replace(f"<p>{words}", f'<p><b class="runin">{words}</b>')
    return out
