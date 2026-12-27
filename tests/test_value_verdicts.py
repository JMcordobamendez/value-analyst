"""The phrases that are a verdict in the prose of a note, a value per share among them (spec of the sum of
the parts, E), and the ordinary ones of a note that are not: ``check_template`` on the phrase alone, so no
analysis has to be built (``test_check_delivery.py`` has them in a whole note)."""

from time import perf_counter

import pytest

from valor.delivery import Delivery, check_template


def verdicts(text):
    result = Delivery()
    check_template(text, {}, result)
    return [f["message"] for f in result.findings if f["code"] == "verdict_in_note"]


@pytest.mark.parametrize("phrase", [
    # the verb in its other forms, and the hedges between it and the amount
    "Las dos clases de acciones valen 3 € por acción.", "Prosegur valdrá 3 € por acción.",
    "Podría valer 3 € por acción.", "Puede valer hasta 4 € por acción.",
    "Cada acción tendría que valer 3 € por acción.", "La empresa vale al menos 3 € por acción.",
    "La empresa vale entre 3 y 4 € por acción.", "Vale, como mínimo, 3 € por acción.",
    "Valdría a cierre de 2025 unos 3 € por acción.", "Vale aprox. 3 € por acción.",
    # the amount and what stands for the share
    "La empresa vale 3 € por título.", "La empresa vale 3 € cada acción.", "La empresa vale 3 € la acción.",
    "La empresa vale 3 por acción.", "La empresa vale €3 por acción.",
    "La empresa vale 3 €/acción.", "La empresa vale 3,5 EUR / acción.",
    "La empresa vale 250 peniques por acción.",
    "La empresa vale 3 € netos por acción.", "La empresa vale 3 € de valor por acción.",
    "La empresa vale **3 €** por acción.", "La empresa vale 3 € **por acción**.",
    "La empresa vale 3 €\npor acción.", "La empresa vale\n3 € por acción.",
    # a total said first and then the same per share
    "Prosegur vale 1.400 millones de euros, o 2,60 € por acción.",
    "Prosegur vale 1.400 M EUR (2,60 € por acción).",
    "Prosegur vale 1.400 millones, es decir, 2,60 € por acción.",
    # the figure of the engine, with its anchor and its mark
    "La empresa vale <!--valor:per_share.book_value@2023-->3,00 USD ✓<!--/valor--> por acción.",
    "La empresa vale <!--valor:per_share.book_value@2023-->3,00 USD ✓<!--/valor-->"
    "<!--valor:per_share.book_value@2023--><!--/valor--> por acción.",
    # without «por acción»: the share is the subject and the value is an opinion
    "La acción valdría 3 €.", "La acción debería valer unos 3 €.",
    "Cada acción de Prosegur podría valer 3 €.",
    "Un título debería valer 3 euros.", "La acción vale en realidad 5 €.", "La acción vale al menos 5 €.",
    # other ways of saying it
    "La acción debería cotizar a 3 €.", "La valoramos en 3 € por acción.", "Valoro la acción en 3 €.",
    "La suma de las partes da 3 € por acción.", "La suma de las partes es de unos 3 € por acción.",
    "Las partes suman 3 € por acción.", "Hay 3 € de valor por acción.", "Por acción, la empresa vale 3 €.",
    "La empresa vale, por acción, 3 €.",
    "Su precio justo por acción.", "El precio razonable de la acción.", "Su valor objetivo por acción.",
    "El valor intrínseco de cada acción.", "El valor razonable del título.",
    "El valor justo de Prosegur por acción.",
    "La acción tiene recorrido al alza.", "La cotización tiene un potencial de subida del 30 %.",
    "Una revalorización potencial del 30 %.", "Dos potenciales alcistas.",
    "La empresa vale 3 € por cada una de sus acciones.", "La empresa vale 3 € por acción de Prosegur.",
    "El precio justo serían 3 € por acción.", "Un precio de 3 € por acción sería razonable.",
    "La empresa merece 3 € por acción.", "3 € por acción es lo que vale.",
    "La suma de las partes, 3 € por acción, supera la cotización.", "Suma de las partes por acción: 3 €.",
    "La acción vale, según las partes, 3 €.", "La acción vale sumando las partes 3 €.",
    "La acción podría llegar a 3 €.", "La cotización puede subir hasta 3 €.",
    "La acción tiene margen de subida.",
    # the market price elsewhere in the sentence does not free an opinion
    "En bolsa se paga menos, pero la empresa vale 5 € por acción.",
    "La empresa vale 5 € por acción, muy por encima de su precio de cierre.",
    "En bolsa, la empresa debería valer 5 € por acción."])
def test_other_ways_of_giving_a_value_per_share_are_a_verdict_too(phrase):
    assert verdicts(phrase), phrase


@pytest.mark.parametrize("phrase", [
    # figures per share that are facts
    "El contrato vale 0,20 € por acción de beneficio.", "La rebaja vale 0,10 € por acción en dividendos.",
    "El dividendo por acción es de 0,20 €.", "El valor en libros por acción es de 12 €.",
    "El EPRA NTA es de 15 € por acción.", "El NTA vale 15 € por acción según la empresa.",
    "El valor en libros vale 12 € por acción.", "La acción cotiza a 2,60 €.",
    "La acción vale 2,60 € en bolsa.",
    "La acción vale hoy 2,60 € al cierre.", "Cada acción vale 1 € de nominal.",
    "El valor nominal es de 0,06 € por acción.", "El beneficio por acción fue de 0,35 €.",
    "Las acciones se emitieron a un valor de 2 € por acción.", "La emisión se hizo a 2 € por acción.",
    "La opa ofrece 12 € por acción.", "La opa valoraba la empresa en 12 € por acción.",
    "La opa vale 12 € por acción.", "La oferta de Iberdrola vale 12 € por acción.",
    "Cada opción vale 2,10 € por acción.", "El derecho de suscripción preferente vale 0,40 € por acción.",
    "El dividendo en acciones vale 0,20 € por acción.",
    "El precio de ejercicio de las opciones del plan de acciones es de 2 € por acción.",
    "El mercado valora la acción en 2,60 €.",
    # «vale» that is not a value
    "No vale la pena discutir los 0,05 € por acción.", "Podría valer la pena mirar los 0,05 € por acción.",
    "Lo mismo vale para el dividendo de 0,20 € por acción.",
    "La filial vale 762 millones y reparte 0,04 € por acción.",
    "La participación vale 762 millones, paga 0,30 € por acción.",
    "La acción vale 20 veces el beneficio por acción.", "El dividendo equivale a 0,20 € por acción.",
    "La marca vale mucho. El dividendo es de 0,20 € por acción.",
    "- La marca vale mucho\n- 0,20 € por acción de dividendo",
    "La marca vale mucho\n\n0,20 € por acción fue el dividendo.",
    "Si la filial valdría 762 millones, el resto saldría gratis.", "La participación valdría 762 millones.",
    "La suma de las partes incluye el 0,9 % de Telefónica, que paga 0,30 € por acción.",
    "La suma de las partes no se da por acción.",
    # the closing lines of the engine, copied into prose
    "Es una cuenta con cifras publicadas y precios del día del cierre. No dice lo que vale la acción ni lo "
    "que debería valer. El descuento de una sociedad de cartera puede durar siempre.",
    # accounting fair values of shares
    "El valor razonable de la acción entregada como contraprestación fue de 5 €.",
    "En la combinación de negocios el valor razonable por acción fue de 5 €.",
    "Pagos basados en acciones: el valor razonable de cada acción fue de 2,10 €.",
    # words about potential that are not about the price
    "Los márgenes tienen recorrido al alza.", "El recorrido de la marca es largo.",
    "El potencial de crecimiento es alto.",
    # the market's figure, with the price of a share beside it
    "En bolsa, Cash vale 762 millones (0,63 € por acción).",
    "A su precio de cierre, la participación vale 172,8 millones (3,50 € por acción).",
    "La empresa vale en bolsa 1.385 millones, a 2,60 € por acción.",
    "A precio de mercado vale 762 millones, o 0,63 € por acción.",
    # other things that «vale» an amount per share
    "Lo que vale es la caja: 0,20 € por acción de dividendo.", "La prima de emisión vale 3 € por acción.",
    "El nominal vale 0,06 € por acción.", "El scrip vale 0,11 € por acción.",
    "El valor razonable de la acción concedida fue de 2,10 €.",
    "Valoramos la prudencia: el dividendo es de 0,20 € por acción.",
    "La marca, dicen, vale \"mucho.\" El dividendo fue de 0,20 € por acción.",
    "La deuda neta equivale a 1,20 € por acción.",
    "La participación vale en bolsa 2,60 € por acción.", "Cada acción podría valer 1 € de nominal.",
    "El recorrido de la historia de dividendos es corto."])
def test_ordinary_phrases_of_a_note_about_a_company_are_not_a_verdict(phrase):
    assert verdicts(phrase) == [], phrase


@pytest.mark.parametrize("phrase", [
    "La concesión de la autopista acaba en 2040 y el valor razonable de la acción es de 3 €.",
    "El valor razonable de la acción en la fecha de concesión fue de 2 €. El valor razonable de la acción es "
    "de 3 €.",
    "El valor razonable de la acción en la fecha de concesión fue de 2 €.\n\nEl valor razonable de la acción "
    "es de 3 €.",
    "En el plan de acciones hay opciones. El valor intrínseco de la acción es de 3 €.",
    "En el plan de acciones, el valor intrínseco de la acción es de 3 €.",
    "El valor razonable de la acción es de 3 €. El plan de acciones acaba en 2027.",
    # the same without «es de», which frees nothing whatever is around it
    "La concesión de la autopista acaba en 2040 y el valor razonable de la acción supera los 3 €.",
    "El valor razonable de la acción en la fecha de concesión fue de 2 €. El valor razonable de la acción "
    "supera los 3 €.",
    "El valor razonable de la acción en la fecha de concesión fue de 2 €.\n\nEl valor razonable de la acción "
    "supera los 3 €.",
    "El valor razonable de la acción supera los 3 €. El plan de acciones acaba en 2027.",
    "En el plan de acciones, el valor intrínseco de la acción supera los 3 €."])
def test_a_payment_in_shares_elsewhere_does_not_free_a_verdict(phrase):
    assert verdicts(phrase), phrase


def test_a_finding_of_a_value_per_share_names_the_line_of_the_note():
    found = verdicts("Uno.\n\nDos <!-- una\nnota --> líneas.\n\n**La empresa** vale\n3 € por acción.")
    assert [m.split(":")[0] for m in found] == ["line 6"]
    assert "«vale 3 € por acción»" in found[0]


@pytest.mark.parametrize("piece", [
    "La empresa vale mucho y no dice cuánto, ni en 2025 ni después. ",
    "vale ", "valor razonable de la acción ", "1.", "1 € ", "vale 1 € ", "La suma de las partes es de ",
    "La acción de Prosegur ", " ", "* ", "por acción, ", "[", "[a](", "_", "`", "el dividendo de ",
    "la cartera de ", "upside ", "- x\n", "# x\n", "1 % ", "vale 1 millones, ", "\n"])
def test_the_search_for_a_verdict_ends_on_a_long_text(piece):
    """200 KB of the worst a note could hold: no expression grows with the square of the text."""
    long = (piece * (200_000 // len(piece) + 1))[:200_000]
    start = perf_counter()
    verdicts(long)
    assert perf_counter() - start < 20


# What the independent review found: the exemptions freed opinions, and plain forms got through.

@pytest.mark.parametrize("phrase", [
    # the market said somewhere before does not free an opinion: only what opens its sentence
    "Con Cash a precio de mercado, Prosegur vale 5 € por acción.",
    "Valorando las participadas a su precio de cierre, la empresa vale 5 € por acción.",
    "Contando la filial que cotiza en bolsa, la matriz vale 5 € por acción.",
    "La posición en el mercado es tan buena que la empresa vale 5 € por acción.",
    "A precio de mercado las partes dicen que Prosegur vale 3,10 € por acción.",
    # a percentage between the verb and the amount, and a total said first
    "Prosegur valdría, contando el 81 % de Cash, 3 € por acción.",
    "La empresa vale, con un descuento del 20 %, 3 € por acción.",
    "La empresa vale 1.400 millones, 2,60 € por acción.",
    "La empresa vale 1.400 millones, que son 2,60 € por acción.",
    "La empresa vale 1.400 millones, equivalentes a 2,60 € por acción.",
    "La empresa vale 1.400 millones, casi 2,60 € por acción.",
    "La empresa vale 1.400 millones, unos 2,60 € por acción.",
    "La empresa vale 1.400 millones, o lo que es lo mismo, 2,60 € por acción.",
    "La empresa vale 1.400 millones y eso son 2,60 € por acción.",
    # a payment in shares does not free «el valor razonable de la acción es de»
    "Descontado el plan de incentivos, el valor razonable de la acción es de 5 €.",
    "Tras la combinación de negocios, el valor razonable de la acción es de 5 €.",
    "### Plan de acciones\nEl valor razonable de la acción es de 5 €.",
    # nor from a heading or a list item to the next line
    "### Plan de acciones\nEl valor razonable de la acción supera la cotización.",
    "- Plan de retribución en acciones\nEl valor razonable de la acción supera la cotización.",
    # what is left alone is the subject of the verb, not a word that goes by
    "La suma del NAV vale 3,10 € por acción.",
    "Lo que queda de la empresa tras el dividendo vale 5 € por acción.",
    "La empresa, incluida la prima, vale 5 € por acción.",
    "El dividendo sube y la empresa vale 5 € por acción.",
    # plain forms that got through
    "El valor por acción es de 3 €.", "El valor por acción de Prosegur sería de unos 3 €.",
    "La suma arroja un valor de 3 € por acción.", "El cálculo da un valor de 3 € por acción.",
    "Las acciones valdrían 3 €.", "Las acciones de Prosegur deberían valer 3 €.",
    # room left to the price of the share, the company, or of nothing said
    "La acción tiene potencial de revalorización.",
    "El potencial de revalorización de la cotización es alto.",
    "Hay upside en la acción.", "El precio tiene recorrido alcista.",
    "La empresa tiene un potencial alcista.",
    "La acción tiene potencial de revalorización por las rentas.",
    "El potencial de revalorización del título está en su cartera.",
    # nor a longer stretch after the market, nor what somebody thinks
    "A precio de mercado, creo que vale 5 € por acción.",
    "A precio de mercado de las participadas la matriz vale 5 € por acción.",
    "Prosegur valdría a cierre de 2025 alrededor de 3 € por acción.",
    "La empresa vale 1.400 millones, o casi 2,60 € por acción.",
    "El valor justo por acción de la cartera supera la cotización.",
    # a date after it does not free an opinion
    "La empresa debería valer 5 € por acción al cierre.",
    # marks of the Markdown that the page does not print
    "La empresa vale _3 €_ por acción.", "La empresa vale `3 €` por acción.",
    "La empresa vale [3 €](https://example.com/a_(b)) por acción."])
def test_a_verdict_the_review_found_getting_through(phrase):
    assert verdicts(phrase), phrase


@pytest.mark.parametrize("phrase", [
    # room for rents, buildings, land, a portfolio or a commodity is not about the share
    "El potencial de revalorización de las rentas es alto.",
    "Las rentas tienen potencial de revalorización.",
    "Los inmuebles ofrecen un potencial de revalorización.", "El suelo tiene recorrido alcista.",
    "La cartera tiene un potencial de revalorización del 20 %.",
    "El recorrido de revalorización de su cartera de suelo es largo.",
    "El potencial alcista del cobre apoya el plan.", "El precio del cobre tiene recorrido alcista.",
    "Hay upside en las rentas.", "El upside del suelo depende de las licencias.",
    "Hay recorrido alcista en el precio del cobre.",
    # the market's figure, dated after it
    "La participación vale 762 millones (0,63 € por acción al 31 de diciembre).",
    "Las acciones de Telefónica valen 3,50 € por acción al cierre.",
    # the subject of the verb, with its adjective
    "El dividendo extraordinario vale 0,30 € por acción.",
    "El dividendo de la compañía vale 0,30 € por acción.",
    "El dividendo sube y cada opción vale 2 € por acción.",
    "Según el folleto, la opa vale 12 € por acción.",
    # a payment in shares in a list item that goes on in the next line
    "- En el plan de retribución en acciones,\n  el valor razonable de la acción fue de 2 €.",
    # book and nominal value are not a value of the share
    "El valor contable por acción es de 12 €.", "El valor nominal por acción es de 0,06 €.",
    "Las acciones de Cash valdrían 762 millones.",
    # a gap of many blank lines joins nothing
    "La empresa vale 3 €\n\n\n\n\n\n/ acción.",
    "La empresa vale 1.400 millones\n\n\n\n\n\n(2,60 € por acción)."])
def test_what_the_review_said_to_leave_alone(phrase):
    assert verdicts(phrase) == [], phrase
