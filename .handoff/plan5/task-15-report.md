# Task 15 — métricas de un arrendatario NIIF 16 (informe)

Estado: DONE. Aplicada tal cual el plan (pruebas rojas primero: 2 failed, 5 passed; luego 7 passed).

Adaptación mínima: el código ya tenía `_holds_finance_leases` y `_flagged`; los reemplazos del plan encajaron sin cambios (anclas únicas).
No depende de las Tasks 1-14.

Puerta:
- tests de la tarea: 7 passed
- ruff: sin salida
- mutate p5-15: 4 KILLED, "KILLS by assertion 4, by error 0, unknown 0"
- mutations.toml: 1875 filas, todas con `old` exactamente una vez
- suite completa: 5067 passed in 435.00s
