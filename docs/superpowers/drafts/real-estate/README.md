# DRAFT: skill text for property owners and homebuilders

**Not usable yet.** This text names commands, tables, ids and codes that the engine does not have. Task 13 of
`docs/superpowers/plans/2026-12-22-real-estate.md` moves it to `plugin/`, once Tasks 1 to 12 are merged and the
contract tests confirm every name. It lives here because the plugin's tests read every file under `plugin/` and
refuse a name that `contract.toml` does not hold.

| Draft | Goes to |
|---|---|
| `skill-changes.md` | edits of `SKILL.md`, `contract.toml`, the descriptions and the agents |
| `references/property-owner.md`, `references/homebuilder.md`, `references/printed-measures.md` | `plugin/skills/value-analyst/references/` |
| `interrogation-changes.md` | edits of `references/interrogation.md` |
| `templates/note-property-owner.md`, `templates/note-homebuilder.md` | `plugin/skills/value-analyst/templates/` |

On moving a file, delete its first line («DRAFT ...»). A rule that `SKILL.md`, `writing.md`, `research.md` or
`interrogation.md` already states is not repeated here: if one seems to be missing, it is there.
