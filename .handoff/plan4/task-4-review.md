# Revisión de la Task 4 (Plan 4): regla 7 de `check-note`

Rama `feat/plan4-t4` contra `b35dcf4`. Revisado en un `git archive` aparte, con ejecución real de cada hallazgo.

## Veredicto

**COMPLIANT** con la letra de la Task 4 y de la regla de evidencia de la spec. **APPROVED con reservas**: hay 1 hallazgo Important que conviene arreglar antes de cerrar el plan, pero no rompe el contrato de la tarea.

Recuento: **0 Critical, 1 Important, 4 minor.**

## Lo que cumple (verificado)

- Una fuente A basta. Dos B/C con una C, de dos hosts y con fecha, bastan. Dos C de un mismo host dan `judgement_weak`.
- D sola da `judgement_d_alone`, también con «evidencia débil».
- Una fuente web sin fecha (`stale=None`) no cuenta: C fechada más C sin fecha da `judgement_weak`. Una A sin fecha tampoco.
- Solo B exige «según la empresa» (`judgement_company_only`). B más D también lo exige. B más C sin fecha da `judgement_weak`.
- Los calificativos con otra grafía («Evidencia débil», «evidencia debil», «Según la empresa») dan `judgement_malformed`, es decir, fallan cerrados.
- Un id inventado da `judgement_unknown_source`.
- Un `fuentes:` partido en dos líneas da malformed. El `[juicio ...]` sin dos puntos también.
- Las promesas y Lynch exigen un ancla `<!--valor:` en el mismo párrafo (con una línea en blanco de por medio falla).
- `voz.*` exige `muestra>=30` y dos sitios D.
- D citada fuera de un párrafo `voz.*` da `opinion_as_fact`.
- Los dígitos de los ids no son cifras: el marcador se blanquea y las cifras de uno mal escrito se informan una sola vez.
- Sin regresiones de las reglas 1 a 6. En el checkout revisado pasan `test_judgements`, `test_notecheck` y `test_note_cli`: 140 passed.
- `counts.judgements` es una clave nueva y nadie fuera de los tests la lee con una lista cerrada.

## Hallazgos

### I1 (Important). Los subdominios cuentan como fuentes independientes

Ubicación: `src/valor/judgements.py`, `_host` y `_strong`. El host se compara entero, sin pasar al dominio registrable. Solo se quita `www.`.

Reproducción (`check(...)` con snapshots C):
- `https://www.reuters.com/a` y `https://uk.reuters.com/b` en `fuentes:` pasan sin hallazgo.
- Lo mismo con `news.bbc.co.uk` y `www.bbc.co.uk`.
- B `ir.acme.com` más C `blog.acme.com` también pasan, y es la propia empresa hablando dos veces.
- Es el camino realista: un analista o un LLM cita dos páginas del mismo medio. La spec y el plan dicen «independientes» y «dos fuentes del mismo dominio son una».

Arreglo:
- Normalizar al dominio registrable. Sin red ni PSL basta una heurística, por ejemplo las dos últimas etiquetas, o tres si la penúltima es `co`, `com`, `org`, `gov` o `ac` con un TLD de dos letras.
- Si no, usar una tabla pequeña de sufijos de dos niveles.
- Añadir un test con `www.x.com` y `uk.x.com` que dé `judgement_weak`. Hoy no hay ninguno.

### m1 (minor). El marcador con otra grafía de mayúsculas no se comprueba

Ubicación: `MARKER` y `STRAY_MARKER`, ambos sensibles a mayúsculas.

Reproducción: `check_note("a [Juicio: foso.intangibles=presente]\n", run)` da `ok=True`, sin hallazgos. Con `[JUICIO: ... fuentes: x]` pasa igual. `[ juicio:` (espacio inicial) también.

El juicio queda sin marcador y no se mira. Es plausible en un LLM.

Arreglo: compilar con `re.I` y tolerar el espacio tras `[`, o marcar como malformed todo `\[\s*juicio` que no sea un `MARKER` exacto.

### m2 (minor). Una afirmación sin marcador pasa

`"El foso es amplio.\n"` da `ok=True`. Es el diseño del plan (la regla 7 solo mira los marcadores) y la obligación de poner marcador recae en la skill, en tareas posteriores. Lo dejo anotado: la regla 7 no es una garantía por sí sola.

### m3 (minor). Una promesa puede apoyarse solo en una fuente D

`[juicio: promesa=cumplida; fuentes: d1]` más un ancla pasa, porque `promesa` salta la regla de evidencia y solo exige alguna fuente. La spec dice que D nunca está sola. Arreglo: rechazar `promesa` cuando todas las fuentes sean D.

### m4 (minor). Huecos de test

Tres mutantes sobrevivieron a `tests/test_judgements.py`.
- Desactivar `STRAY_MARKER` (el bloque de marcadores sueltos) no rompe ningún test: `[juicio foo]` y los marcadores en varias líneas no tienen caso.
- Quitar la normalización de `www.` no rompe nada.
- La comprobación `isascii` de `muestra=` tampoco (Unicode exótico, minor).

El mutante `and any(t == "C" ...)` en `_strong` es equivalente, porque `all(B)` ya se trató antes.

Arreglo: añadir esos casos y sus filas en `mutations.toml`.

### Observaciones sin severidad

- «evidencia débil» se acepta siempre que se escriba, incluso en un juicio con una sola fuente C. Es lo que dice la spec.
- Un «párrafo» es lo que está entre líneas en blanco. Una lista sin líneas en blanco es un solo párrafo, así que una cita D en un punto puede quedar «amparada» por un marcador `voz.*` de otro punto de la misma lista.
