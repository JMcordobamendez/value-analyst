# Review 1 of the plan of insurers, phase 1 (0a4bd88) and rulings of the controller

Verdict of the reviewer: ready with changes. The 17 rulings of the plan stand. Every finding below is accepted, with these rulings.

High
1. BROKEN_LINES (Task 14) misses profit, EPS, ROE, loss ratio, expense ratio, float and book value across 2021/2022. Let through today: «El beneficio creció un 80 % desde 2018.», «El ROE subió del 10 % en 2021 al 22 % en 2025.», «…siniestralidad bajaron 5 puntos de 2021 a 2025.». Add the terms, one test each, and passing cases: dividends, shares, premiums written, and a sentence that only names years after 2022.
2. snake_case ids reach the first page and the tables («falta «investment_result» de 2023-2024», own_funds, non_attributable_expenses, insurance_finance_result, past_claims_estimate, insurance_assets, gross_written_premiums, hybrid_capital). Spanish name for every measure, from the catalogue's label_es, one source. Test over the RENDERED page and tables: no snake_case between «».
3. QUALIFIED (Task 14) asks for «descont» and the engine's own labels say «con descuento»/«sin descuento». Accept both; test with the literal labels of the catalogue.
4. Sign of the claims of earlier years: fixed note under the row and in the first page if it prints there: «positivo: se había reservado de más y suma al resultado; negativo: se reservó de menos y resta».
5. Solvency sentences (Task 10) only when perimeter, model and date are those of the `solvency_ratio` of the header; if not, no sentence, and the figure stays in the table with its own qualifiers. Test solo/group mixed, both ways, and for the deferred tax sentence.

Medium
6. a) loss + expense against combined printed: checked in Task 7, warning in the tables, never a correction. Tolerance: the rounding of the three printed figures. Only when the three have the same qualifiers. b) 2022 of Línea Directa without the expected loss of IFRS 9: mark on the year (note), not a cut. c) a solo ratio prints the name of its company. d) guide by school and the compulsory questions in the interrogation, not only in the auditors.
7. The tests named by the reviewer are rewritten so that they fail without the change: Task 13 `declared_differs` (plan:4900) with `reproduce == []` without a base and the 89.0 % case of the spec; Línea Directa asserts `[filed.NET]`; the acceptance rows missing (combined by formula, printed ratios, premiums and growth 11.3/4.8/2.8, solvency 188/180/185/183, profit); Task 12 with 12 years or more; `price_book` of an insurer with a value.
8. The table by year carries a foot note when net/gross, perimeter or model change along a row, and «antes de reaseguro» where gross.
9. Generic rows of sales of an insurer (sales, its growth, counts and stability) are dropped by rule, with one reason that points to the underwriting table. Never «sin dato: Ingresos» for a company whose revenue is printed two tables away.

Low
10. Tests with Tryg's figures and for «the 2,752 tag» and «the label of p. 18», only if they can be built from frozen or synthetic data.
11. A tagged zero of insurance assets: stays unanswered, as the plan does. Write it as ruling 18 with its reason and its cost.
12. `_old_standard`: a year with equity and profit but without the two old tags prints what it has, the rest as a gap.
13. Row 5 says «media»; gloss once, short, what a combined ratio under 100 % means, the underwriting margin, that 100 % is the minimum of solvency, and «neto en los dos lados». No verdict words.
14. check-note codes: ADD the three new ones, never replace the line. Say that hunks go by their meaning.
15. Remove the dead branch in `combined_check`.
16. Task 9 split in two: block of the analysis, and what is dropped by rule.
Also: `judgement_wrong_kind` changes its text for every company. Keep the old text byte for byte for the kinds that exist, or say in the plan why not.
