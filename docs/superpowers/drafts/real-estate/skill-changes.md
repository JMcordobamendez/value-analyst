> DRAFT: not usable until Task 8 of the real-estate plan. See `README.md` of the drafts.

# Edits of files that exist

## Descriptions (`SKILL.md` front matter, `plugin.json`, `marketplace.json`)

«Analyse a listed non-financial company with value-investing criteria» becomes «Analyse a listed company that is not
a bank, an insurer or a fund, European property companies (SOCIMIs, owners, developers with rented property) included,
with value-investing criteria». The rest stays.

## `SKILL.md`, step 1, last point

> If `candidates[].in_scope` is false, or `fetch` answers `out_of_scope` (exit code 3), stop and say why: banks,
> insurers, funds and US property companies are out of scope, and `--kind` does not bring them in.

## `SKILL.md`, step 2, new points at the end

> - **The kind of company.** `fetch` says it in `kind`. For `general` without a candidate, nothing changes. With
>   `property_owner`, read `references/property-owner.md` now, before any figure; with `kind.also`, read
>   `references/homebuilder.md` too.
>   - `kind.candidate` is a question to you: the balance sheet shows a second business, or a mix the engine cannot
>     name. Read what the inventories and the joint ventures are in their notes. If the company also builds to sell:
>     `valor fetch <LEI> --kind <main> --also <second> --kind-reason "<the passage and its place>"`. If it does not:
>     `--also none`, with its reason. When `kind.kind` is `general` and it is neither an owner nor a developer:
>     `--kind general`, with its reason. Until you answer, `report-tables` stops with `kind_undecided`.
>   - The order of the two moves no figure. Take the main one from revenue and profit by segment, and say in
>     section 1 what the balance sheet says if it disagrees.
>   - `kind_not_ready`: a developer with no rented property. The engine does not measure it properly yet: tell Josemi
>     before going on as an ordinary company.
>   - A kind you set is a mandatory question of the interrogation.

## `SKILL.md`, step 3, new point after the own cash

> - A property company: **record its total debt first**, then the three items of the operating result, then the rest of
>   its list, as `references/printed-measures.md` says, before `valor report-tables`. Until then its debt, EV and
>   operating result without appraisals are gaps, whatever `valor accounts` shows in the debt lines. The report leaves those
>   lines out and says so: do not quote them in the note either.

## `SKILL.md`, the step that writes the note

> For a property company, take `templates/note.md` and add the pieces of `templates/note-property-owner.md`; with
> `kind.also`, also those of `templates/note-homebuilder.md`, and each table once.

## `SKILL.md`, step 9

> `printed_measure_not_removed` needs `valor printed-measure <company> remove <id>`, without `valor fetch`;
> `company_kind_not_removed` needs `valor fetch <company>` with the right `--kind` and `--also`, or `--kind auto`.

## `contract.toml`

- `[commands.fetch]`: reads `kind`, `kind.kind`, `kind.also`, `kind.candidate`, `kind.evidence`; errors
  `kind_not_ready`; options `--kind`, `--also`, `--kind-reason`.
- `[commands.printed-measure]`: reads `id`, `next`, `measure`, `label`, `value`, `parts`, `definition`, `quotes`,
  `cross_check`; the options `--basis`, `--appraiser`, `--holders`, `--later`, `--later-quote`, `--later-page`,
  `--later-until`; the errors of Task 2.
- `[commands.metrics]`, `[commands.report-tables]`: the block `real_estate` and the two tables of Task 6; error
  `kind_undecided`.
- `[commands.compare]`: error `kind_not_comparable`.

## `plugin/agents/value-auditor-*.md` and `value-judge.md`

After the page of each own cash, in «What you have»:

> for each printed measure of `judgements.printed_measures`, the text of the pages it cites
> (`sources/printed-measure-<id>.txt`, its `text_path`),

and `company_kind|printed_measures` in the list of `mandatory.kind`.
