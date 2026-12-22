> DRAFT: not usable until Task 13 of the real-estate plan. See `README.md`.

# Edits of files that exist

## Descriptions (`SKILL.md` front matter, `plugin.json`, `marketplace.json`)

«Analyse a listed non-financial company with value-investing criteria» becomes «Analyse a listed company that is not
a bank, an insurer or a fund, property owners (REITs, SOCIMIs) and homebuilders included, with value-investing
criteria». The rest stays.

## `SKILL.md`, step 1, last point

> If `candidates[].in_scope` is false, or `fetch` answers `out_of_scope` (exit code 3), stop and say why: banks,
> insurers, funds, property agencies and mortgage REITs are out of scope, and `--kind` does not bring them in.

## `SKILL.md`, step 2, new points at the end

> - **The kind of company.** `fetch` says it in `kind`: `kind.kind` is `general`, `property_owner` or `developer`,
>   `kind.also` names a second business of a tenth of the assets or more, `kind.candidate` is what the engine
>   suspects and cannot say. Read the reference of the kind now, before any figure:
>   `references/property-owner.md` or `references/homebuilder.md`; with `kind.also`, both. For `general`
>   without a candidate, neither.
>   - `kind.candidate` is `developer`: half the assets of an IFRS filer are stock. Read what the stock is in the
>     inventory note. Homes and land to sell: `valor fetch <LEI> --kind developer --kind-reason "<the passage and
>     its place>"`. Anything else (drink that ages, goods of a shop): go on as general.
>   - `fetch` answers `kind_undecided` (exit code 2): it is a property company by its SEC code and its balance
>     sheet does not say which. Read Item 1 on the SEC's site. Rents: `property_owner`. Homes built to be sold:
>     `developer`. Neither (loans, commissions, fees): stop and tell Josemi.
>   - A kind you set is a mandatory question of the interrogation.

## `SKILL.md`, step 3, new point after the own cash

> - A property owner or a homebuilder: record the measures its reference lists, as
>   `references/printed-measures.md` says, before `valor report-tables`.

## `SKILL.md`, the step that writes the note

> For a property owner or a homebuilder, take `templates/note.md` and add the pieces of
> `templates/note-property-owner.md` or `templates/note-homebuilder.md` where each says. With `kind.also`, add both.

## `SKILL.md`, step 9

> `printed_measure_not_removed` needs `valor printed-measure <company> remove <id>`, without `valor fetch`;
> `company_kind_not_removed` needs `valor fetch <company> --kind auto` or the right `--kind`.

## `contract.toml`

- `[commands.fetch]`: reads `kind`, `kind.kind`, `kind.also`, `kind.candidate`, `kind.evidence`; errors
  `kind_undecided`; options `--kind`, `--kind-reason`.
- `[commands.find]`: reads `candidates.kind_hint`.
- `[commands.printed-measure]`: reads `id`, `next`, `measure`, `label`, `definition`, `quotes`, `cross_check`; the
  errors of Task 5.
- `[commands.metrics]`, `[commands.report-tables]`: the blocks and tables of Tasks 8 and 10.

## `plugin/agents/value-auditor-*.md` and `value-judge.md`

After the page of each own cash, in «What you have»:

> for each printed measure of `judgements.printed_measures`, the text of the page it cites
> (`sources/printed-measure-<id>.txt`, its `text_path`; a measure taken from a filing cites that filing),

and `company_kind|printed_measures` in the list of `mandatory.kind`.
