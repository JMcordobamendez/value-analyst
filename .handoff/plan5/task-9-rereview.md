# Re-revisión acotada de Task 9 (commit 4f5eae9 sobre 0385ff1), worktree /home/user/wt-c89

## Veredicto: (a) FIXED con una salvedad baja; (b) FIXED. Sin hallazgos nuevos de severidad media o alta.

(a) FIXED. tests/test_basis_reading_ifrs.py::test_report_tables_gives_an_ifrs_filer_... recorre `report-tables` con Acme convertida en `ifrs-full` con un evento ifrs16 de 2020. Los años mostrados (2019-2021) no cruzan 2018, así que la aserción "ninguna nota ASC 606" es débil por sí sola, como dice el implementador; pero la aserción positiva (la nota IFRS16 con su evidencia aparece en alguna tabla) sí vigila el cableado: las dos filas nuevas de cli.py (`standard` fijado a us-gaap, `events` vaciado) pasan a no dar la nota IFRS16 y mueren (KILLED). Para esos dos campos basta. Con la nota IFRS16 como guarda, la aserción negativa es redundante pero inofensiva.
- Salvedad BAJA: la clave `readings` del mismo diccionario (src/valor/cli.py:726-728, `{r["event"]: r for r in readings}`) sigue sin prueba de extremo a extremo ni fila de mutación; solo `ifrs_extra` se prueba con un dict armado a mano. Sugerencia: sembrar una lectura ifrs15 antes de `report-tables` y comprobar su IFRS_READ, más una fila que vacíe `readings`. No bloquea.

(b) FIXED. src/valor/report.py: `basis_extra` da ASC 606 solo para `us-gaap` (o ausente), notas IFRS solo para `ifrs-full`, y `[]` en cualquier otro caso. La prueba parametrizada cubre "jgaap", "IFRS-FULL" y "" (años que cruzan 2018 y 2019: lista vacía), y dos filas nuevas matan `if True:` y el retorno de ASC 606. Nótese que `""` cae a la rama `[]` y no a us-gaap (el `.get` solo cubre la clave ausente): coherente con lo pedido.

Extra: la fila p5-8 y las tres pruebas de tests/test_basis_ifrs.py (líneas exactas de IFRS 16, adopción temprana 2018, sin concepto de arrendamientos) son correctas; no revisadas más allá de que pasan y la fila muere.

## Cifras
- pytest test_basis_reading_ifrs.py + test_basis_ifrs.py + test_basis_reading.py: 71 passed (una primera pasada dio 1 fallo en test_basis_ifrs por una mutación concurrente de otra sesión que dejaba basis.py modificado; repetida con el árbol limpio: verde).
- `tools/mutate.py --task p5-9`: KILLS by assertion 14, by error 0, unknown 0 (repetida con árbol limpio).
- git status al final: solo el archivo sin seguimiento .handoff/plan5/task-8-rereview.md, ajeno a esta revisión; nada modificado por mí salvo este informe.
