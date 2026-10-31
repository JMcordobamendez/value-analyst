# Informe de la Task 17: la decisión 0008 y el README

Rama feat/plan4-t17, sobre b3323c6 (integración con las Tasks 1-16). Sin código ni pruebas ni filas de mutación (la Task 17 no las tiene).

## Hecho
- `docs/decisions/0008-skill-contract-and-interrogation.md`: la del plan, ampliada con lo construido y los rulings de `progress.md`:
  marcador de juicio y regla 7 (niveles, independencia por dominio registrable, D nunca sola, web sin fecha débil, fuentes excluidas);
  ASC 606 con comprobación léxica (estándar nombrado, negación rechazada, informe del año de adopción o el siguiente por fecha de presentación; la advertencia genérica se queda siempre);
  registro del interrogatorio y sus comprobaciones (topes 10/2, preguntas obligatorias incluidos los overrides de los pares con rotación estable por id, rondas, cambio en la nota para «no lo sé»/«corregida», override no respaldado bloquea hasta fetch);
  audit-copy y el confinamiento como convención, comprobada en las trazas de la Task 18 (los ficheros del banco en el repositorio incluidos);
  check-delivery como última puerta (`verdict_in_note`, nueva comprobación del registro);
  el banco (casos numerados, expectativas solo en `--expected`, qué se prueba sin red y qué con modelos);
  tabla de lo aparcado con su destino.
- `README.md`: las órdenes nuevas en «Use» (basis-reading, audit-copy, interrogation, pdf-pages, check-delivery), sección «The skill» con la instalación del plugin y la remisión a la Task 18 para los pasos en vivo, párrafo de Plan 4 al día y dos límites conocidos puestos al día (ASC 606, etiquetas en español).

## Desviaciones
- La fecha de la decisión es 2026-10-31 (la del plan decía 2026-10-30).
- Del README del plan quité la frase sobre la carpeta de trabajo `~/.local/share/valor/runs/` y la ruta de la bóveda (no la verifiqué contra la skill construida, y el contrato lo lleva SKILL.md); no inventé cifras (sin recuentos de filas ni de pruebas en la decisión).
- Sintaxis de las órdenes del README comprobada contra `build_parser()` (`--out` en audit-copy y pdf-pages; `basis-reading` con sus opciones).

## Puerta (visto)
- pytest completo con VALOR_REQUIRE_GOLDEN=1: 4 failed, 4964 passed in 338.12s. Los 4 rojos son los conocidos de la pasada de contrato paralela, aún sin aterrizar:
  tests/test_skill_contract.py::test_the_contract_lists_every_finding_code_the_modules_define,
  ::test_the_contract_lists_every_error_code_of_the_commands_it_describes,
  ::test_every_field_and_code_the_skill_names_is_the_one_of_the_command_it_follows,
  tests/test_skill_template.py::test_the_research_guide_names_every_key_and_the_engines_sample (clave `limite.financiera_cautiva`).
- ruff: sin salida.
- Anclas de tools/mutations.toml: 1824 filas, 0 con `old` ausente o repetido (sin cambios).
- mutate: no procede (sin filas p4-17).
- git status limpio tras el commit; temp root borrado.
