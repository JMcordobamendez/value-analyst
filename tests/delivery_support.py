"""A complete analysis of Apple on the frozen data, every step of the skill done by hand: the note with
the sections of the template (twelve, thirteen from template version 2), its judgements, section 11
from a record, the PDF, its check and the review of every page. ``check-delivery`` passes on it; each
test breaks one thing."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from interrogation_support import question, record, write_record
from run_support import World

from valor.cli import main
from valor.delivery import NO_VERDICT, REQUIRED_JUDGEMENTS
from valor.interrogation import audited_path
from valor.pdfpages import REVIEW_FORMAT, review_path
from valor.report import table_base

FILING = "0000320193-23-000106"
ENV = {"VALOR_OFFLINE": "1"}


def judgements() -> str:
    """One marker of each judgement the template asks for, with the filing (tier A) as its source."""
    lines = []
    for key in REQUIRED_JUDGEMENTS:
        if key == "lynch":
            lines.append("Con ventas de {{valor:line.revenue:2023}}, es una estable. "
                         "[juicio: lynch=stalwart]")
        elif key == "foso.confianza":
            lines.append("[juicio: foso.confianza=media]")
        else:
            lines.append(f"Sin evidencia bastante. [juicio: {key}=no_lo_se]")
    return "\n\n".join(lines)


# Where the template puts each table of the run (``templates/note.md``); the interrogation is added after.
PLACES = {"1": ("identity", "overrides"), "3": ("accounts_is", "accounts_bs", "accounts_cf", "restatements"),
          "4": ("metrics_returns", "metrics_cash", "metrics_solidity", "metrics_growth",
                "metrics_per_share", "metrics_stability", "market", "latest_quarter", "latest_ytd",
                "latest_ltm", "latest_balance", "latest_market"),
          "5": ("graham",), "8": ("compare",)}


def markers(section: str, order: list[str]) -> str:
    """The markers of the tables of ``section`` the run has, each alone on its line."""
    bases = {table_base(name) for name in order}
    return "".join(f"{{{{valor-table:{b}}}}}\n\n" for b in PLACES[section] if b in bases)


ANCHOR = "vende teléfonos, ordenadores y servicios"


def asked(qid: str, **kw) -> dict:
    """A question of auditor A on the one claim of the summary (neutral: it asserts no judgement)."""
    q = question(qid, ["A"], anchor=ANCHOR, **kw)
    q["text"] = "¿Qué prueba que vende sobre todo teléfonos, ordenadores y servicios?"
    return q


def note_text(order: list[str], version: int = 2) -> str:
    """The note of the analysis: every table of the run where the template puts it (``order``). Version
    1 is the twelve sections (the engine's unknowns in 10, the sources in 11); version 2 adds the annex
    «Anexo técnico», where those two tables go, and leaves 10 with the analyst's own list."""
    bridge = "{{valor-table:fcf_bridge}}\n\n" if any(table_base(n) == "fcf_bridge" for n in order) else ""
    if version == 1:
        unknown = bridge + "{{valor-table:unknowns}}\n\nLa cuota de mercado en servicios no la sé."
        tail = "{{valor-table:sources}}\n"
    else:
        unknown = "La cuota de mercado en servicios no la sé. Lo que el motor no sabe, en el anexo técnico."
        tail = "## 12. Anexo técnico\n\n" + bridge + "{{valor-table:unknowns}}\n\n{{valor-table:sources}}\n"
    return f"""# Apple (AAPL)

## Resumen

{{{{valor-table:summary_figures}}}}

Las ventas de 2023 fueron {{{{valor:line.revenue:2023}}}}. Apple vende teléfonos, ordenadores y servicios.

{NO_VERDICT}.

## 1. Ficha

{markers("1", order)}Datos de la SEC.

## 2. Clasificación de Lynch

{judgements()}

## 3. Contabilidad a 10 años

{markers("3", order)}Las cuentas, del motor.

## 4. Métricas a 10 años

{markers("4", order)}Las métricas, del motor.

## 5. Graham

{markers("5", order)}Los criterios, del motor.

## 6. Fosos (Dorsey)

Las fuentes del foso, arriba.

## 7. Calidad (Buffett, Munger, Fisher)

La dirección, arriba.

## 8. Competencia

{markers("8", order)}Sin pares en este ejemplo.

## 9. Señales de alerta contables

Ninguna que el motor vea.

## 10. Lo que no sé

{unknown}

## 11. Interrogatorio

{tail}"""


@dataclass
class Analysis:
    note: Path
    run: Path
    pdf: Path


def run_ok(*argv: str) -> None:
    assert main(list(argv), env=ENV) == 0, argv


def complete(world: World, folder: Path, capsys, version: int = 2) -> Analysis:
    """Every step, in the skill's order, for the template ``version`` (1: a run without the field, as one
    written before Plan 8)."""
    run = world.copy_to(folder)
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["restatements"] = []  # the frozen cache keeps only the last 10-K: nothing to cite
    if version == 1:
        del saved["template_version"]
    assert saved.get("template_version", 1) == version
    run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    note = run.with_suffix(".md")
    note.write_text(note_text(saved["order"], version), encoding="utf-8")
    run_ok("render-note", str(note), str(run))
    run_ok("check-note", str(note), str(run))
    audited = note.read_text(encoding="utf-8")
    audited_path(note).write_text(audited, encoding="utf-8")
    write_record(note, record(audited, [asked("q1")]))
    run_ok("interrogation", str(note), str(run))
    heading = "## 11. Interrogatorio\n"
    assert audited.count(heading) == 1
    note.write_text(audited.replace(heading, heading + "\n{{valor-table:interrogation}}\n", 1),
                    encoding="utf-8")
    run_ok("render-note", str(note), str(run))
    run_ok("check-note", str(note), str(run))
    run_ok("render-pdf", str(note), str(run))
    pdf = note.with_suffix(".pdf")
    run_ok("check-pdf", str(pdf), str(run))
    capsys.readouterr()
    pages = json.loads(pdf.with_name(pdf.stem + ".pdfcheck.json").read_text(encoding="utf-8"))["pages"]
    review_path(pdf).write_text(json.dumps({
        "format": REVIEW_FORMAT, "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "contact_sheet_seen": True, "ok": True,
        "pages": [{"page": n, "seen": True, "defects": []} for n in range(1, pages + 1)]}), encoding="utf-8")
    return Analysis(note, run, pdf)
