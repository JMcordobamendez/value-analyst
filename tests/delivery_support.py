"""A complete analysis of Apple on the frozen data, every step of the skill done by hand: the note with
the twelve sections of the template, its judgements, section 11 from a record, the PDF, its check and the
review of every page. ``check-delivery`` passes on it; each test breaks one thing."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from interrogation_support import record
from run_support import World

from valor.cli import main
from valor.delivery import NO_VERDICT, REQUIRED_JUDGEMENTS
from valor.interrogation import audited_path, record_path
from valor.pdfpages import REVIEW_FORMAT, review_path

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


def note_text() -> str:
    return f"""# Apple (AAPL)

## Resumen

{{{{valor-table:summary_figures}}}}

Las ventas de 2023 fueron {{{{valor:line.revenue:2023}}}}. Apple tiene un foso amplio por su marca.

{NO_VERDICT}.

## 1. Ficha

Datos de la SEC.

## 2. Clasificación de Lynch

{judgements()}

## 3. Contabilidad a 10 años

Las cuentas, del motor.

## 4. Métricas a 10 años

Las métricas, del motor.

## 5. Graham

Los criterios, del motor.

## 6. Fosos (Dorsey)

Las fuentes del foso, arriba.

## 7. Calidad (Buffett, Munger, Fisher)

La dirección, arriba.

## 8. Competencia

Sin pares en este ejemplo.

## 9. Señales de alerta contables

Ninguna que el motor vea.

## 10. Lo que no sé

{{{{valor-table:unknowns}}}}

La cuota de mercado en servicios no la sé.

## 11. Interrogatorio

{{{{valor-table:sources}}}}
"""


@dataclass
class Analysis:
    note: Path
    run: Path
    pdf: Path


def run_ok(*argv: str) -> None:
    assert main(list(argv), env=ENV) == 0, argv


def complete(world: World, folder: Path, capsys) -> Analysis:
    """Every step, in the skill's order."""
    run = world.copy_to(folder)
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["restatements"] = []  # the frozen cache keeps only the last 10-K: nothing to cite
    run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    note = run.with_suffix(".md")
    note.write_text(note_text(), encoding="utf-8")
    run_ok("render-note", str(note), str(run))
    run_ok("check-note", str(note), str(run))
    audited = note.read_text(encoding="utf-8")
    audited_path(note).write_text(audited, encoding="utf-8")
    record_path(note).write_text(json.dumps(record(audited)), encoding="utf-8")
    run_ok("interrogation", str(note), str(run))
    note.write_text(audited + "\n{{valor-table:interrogation}}\n", encoding="utf-8")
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
