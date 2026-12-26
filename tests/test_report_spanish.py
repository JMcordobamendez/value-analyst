"""What the engine writes in English as data is said in Spanish when it reaches a page."""

import ast
from pathlib import Path

import pytest

from valor import reasons
from valor.pdf import merge
from valor.report import basis_evidence, ifrs_extra, pdf_why

# every ``why`` of a year the PDF merge leaves out, as it writes them
WHYS = {
    "mislabelled: a period that ends on 2019-03-30 is fiscal year 2018, not 2019":
        "mal etiquetado: un periodo que termina el 2019-03-30 es del ejercicio 2018, no de 2019",
    "no figure with a value in the PDF": "el PDF no da ninguna cifra con valor",
    "the primary's labels collide there":
        "dos ejercicios de la fuente principal caen ahí en la misma etiqueta",
    "the primary's currency is not one, so no currency can be matched; never converted":
        "la fuente principal no tiene una sola moneda con la que comparar; nunca se convierten",
    "another currency: GBP, USD, not EUR; never converted":
        "cifras en otra moneda (GBP, USD, no EUR); nunca se convierten",
    "figures in more than one currency": "cifras en más de una moneda",
    "the primary's currency of the year is not one: EUR, GBP":
        "la fuente principal no tiene una sola moneda ese año: EUR, GBP",
    "the primary's currency of the year is not one: none":
        "la fuente principal no tiene una sola moneda ese año: ninguna",
    "another currency: GBP, not EUR": "cifras en otra moneda (GBP, no EUR)",
    "another period end": "otra fecha de cierre",
}


@pytest.mark.parametrize("why,said", WHYS.items())
def test_a_year_left_out_of_the_pdf_says_why_in_spanish(why, said):
    assert pdf_why(why) == said


def test_a_why_the_engine_adds_later_prints_as_unknown():
    assert pdf_why("something new") == reasons.UNTRANSLATED.format(code="something new")


def _written_whys():
    """Each ``"why":`` of ``pdf.merge``, its formatted values replaced by a year."""
    tree = ast.parse(Path(merge.__file__).read_text(encoding="utf-8"))

    def text(node):
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.JoinedStr):
            return "".join(text(v) if isinstance(v, ast.Constant) else "2019" for v in node.values)
        if isinstance(node, ast.BinOp):
            return text(node.left) + text(node.right)
        return "2019"

    return [text(v) for d in ast.walk(tree) if isinstance(d, ast.Dict)
            for k, v in zip(d.keys, d.values, strict=True)
            if isinstance(k, ast.Constant) and k.value == "why"
            # a value copied from elsewhere (``not_looked``, a code with its own texts) writes nothing here
            and isinstance(v, ast.Constant | ast.JoinedStr | ast.BinOp)]


def test_every_why_the_merge_writes_has_a_translation():
    found = [w for w in _written_whys() if w != "short_period"]  # shown in a row of its own
    assert len(found) >= 8
    for why in found:
        assert pdf_why(why) != reasons.UNTRANSLATED.format(code=why), why


@pytest.mark.parametrize("evidence,said", [
    ("ifrs-full:RightofuseAssets first tagged at 2019-12-31 in R2019",
     "ifrs-full:RightofuseAssets, etiquetado por primera vez a 2019-12-31 en R2019"),
    ("restated in F-2025", "cifras reexpresadas en F-2025"),
    ("basis reading 3: annual.pdf, note 2", "lectura de las cuentas: annual.pdf, note 2"),
    ("20-F", "20-F"),  # a reference, no sentence of the engine's: as it is
])
def test_the_evidence_of_a_change_of_basis_is_said_in_spanish(evidence, said):
    assert basis_evidence(evidence) == said


def test_the_ifrs_16_line_carries_no_english():
    basis = {"standard": "ifrs-full", "events": [{
        "id": "ifrs16", "first_fiscal_year": 2019,
        "evidence": "ifrs-full:RightofuseAssets first tagged at 2019-12-31 in R2019"}]}
    said = " ".join(ifrs_extra([2018, 2019], basis))
    assert "por primera vez" in said and "first tagged" not in said
