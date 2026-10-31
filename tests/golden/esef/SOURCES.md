# ESEF golden sources

Every figure the ESEF golden tests assert (`tests/test_esef_golden.py`), checked by hand once against
the company's published annual report (the PDF on its investor-relations site or the national
officially appointed mechanism), with the page and the printed row it was read in. Filled in by the
person who ran the capture (Plan 5, Task 21); a row is never edited to make the engine pass: a
difference is a finding. Values in millions of the reporting currency, as printed (a cost or an
outflow with its sign as the engine stores it: negative for a payment), with a point for decimals and,
if wanted, commas between thousands (`27,762`); a row of a known company that does not read fails the
tests, it is never skipped.

| Company | Line | FY | Value | Report | Page | Printed row |
|---|---|---|---|---|---|---|
