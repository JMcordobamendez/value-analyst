# The interrogation

Once the note passes `check-note`, three auditors try to break it and you answer them one by one, so that
nothing stands only because you wrote it. You are the analyst: you never ask and you never judge. The
engine checks the record you leave (`valor interrogation`); it refuses a record that breaks a rule and
lists every problem by `code`.

## 1. Freeze what the auditors read

1. Copy the note as it stands to `<note stem>.audited.md` beside it. Every question is anchored to a text
   of this copy, and the record keeps its SHA-256 (`audited_note_sha256`). The copy carries the paragraph «Dos lecturas»
   with its favourable reading already written (step 7 of the skill) and its contrary lines still open: the
   auditors question the favourable reading like any other sentence.
2. Make a scratch folder of its own for each copy, outside the working folder and outside the vault, so that
   no copy is a sibling of another: the returns of the auditors now sit on disk, and an auditor must not
   find another's. `A=$(mktemp -d)`, `B=$(mktemp -d)`, `C=$(mktemp -d)` and `J=$(mktemp -d)`. In each of the
   first three, one copy of the run for an auditor, with the store for the read-only commands:
   `valor audit-copy "<note>" "<run file>" --out "$A/audit" --store "<data folder>/valor.sqlite"`
   (and `"$B/audit"`, `"$C/audit"`; the data folder is `$VALOR_DATA_DIR`, or `~/.local/share/valor`), and
   in `$J` one for the judges, without the store: `valor audit-copy "<note>" "<run file>" --out
   "$J/judge"`. The record of the interrogation stays in the working folder: no auditor and no
   judge ever sees it. `audit-copy` refuses a folder that is not empty (`audit_copy_not_empty`), one
   inside the working folder (`audit_copy_inside_analysis`), a note edited since its check
   (`note_changed_since_check`) and a stored text that changed since the run
   (`audit_copy_source_changed`): check again, or fetch again and rerun `report-tables`, before going on.

## 2. Ask

Dispatch the three auditor agents **in parallel and blind**: `value-auditor-sonnet` as A, `value-auditor-opus`
as B, `value-auditor-fable` as C. Give each only the path of its folder (`$A/audit`, `$B/audit`, `$C/audit`)
and, when it is its turn, its mandatory questions. Never give an auditor your reasoning, another auditor's
questions, the working folder or anything from the vault. Each saves its JSON object (its contrary thesis and
its questions) with `valor audit-return --copy <its folder>`, which checks it against the
rules of the record and writes it as `returned.json` in its copy (a long object goes in several short
commands: the first with the thesis, the rest with `--append`, which adds questions and checks the whole
return again), and returns the same object. You never
write an auditor's return. When all three are back, collect each as it is:
`valor audit-collect "$A/audit/returned.json" --auditor A --note "<note>"` (and `B`, `C`). That copies it
byte for byte to `evidence/auditor-A.json` beside the record, overwriting an earlier one (the latest return
is the one that counts), and refuses a file that is not named `returned.json`, a symbolic link, a folder
that is not an audit copy, a file inside the working folder or a return the record would refuse. If a
return is missing or `audit-return` refused it, dispatch that auditor again. Their brief is fixed in the agent files: do not add to it hints about
what to look for or what you expect. (To run an audit with no web, say in the dispatch that it is
closed-world.) The confinement of the auditors and of the judge (their folder only, no vault, no
repository) is a rule of their brief, not a wall: Claude Code cannot limit their tools to a folder, so it
is a convention, and the traces of the subagents are read afterwards to check it. The returns of the
auditors and the briefs of the judge are on disk now, each copy in a temp folder of its own, so an auditor
that walks up one folder finds nothing of another. The engine cannot tell whether you wrote an auditor's
`returned.json` yourself: only those traces show it, so never do.

**What the auditors write is printed.** The thesis and the text of each question go into section 11 as they
are, so their brief tells them to write for the reader: no command and no internal word. An anchor is copied
from the note and is not printed.

**Copy, never reword.** Every question of the record is copied from `evidence/auditor-X.json` exactly:
its `type`, `anchor`, `text` and `sources`, to the letter. `valor interrogation` compares them
(`question_not_returned`), and refuses an auditor's question that the record does not hold
(`returned_question_missing`), so a question cannot be paraphrased or dropped.

Each agent states its model in its file; write that model in `auditors[].model` of the record. If the
runtime resolves a model name differently, write the model that really ran. The engine only requires
three different models.

**Mandatory questions.** One for each judgement of the run: the overrides of `judgements.overrides`, the
readings of `judgements.basis_readings`, the share counts of `judgements.share_counts` and the own cash
of `judgements.own_cash`. Its turn is fixed by its id: override 1 goes to auditor A, 2 to B, 3 to C, 4 to A again, and so on; reading 1 goes
to B, 2 to C, 3 to A; share count 1 goes to C, 2 to A, 3 to B; own cash 1 goes to B, 2 to C, 3 to A.
Removing one judgement never moves the turn of the others. Each is a question with `"mandatory": {"kind": "override", "id": <id>}` (or
`"basis_reading"`, `"share_count"` or `"own_cash"`), asked by that auditor alone, outside its cap. Each copy also holds, for every
stored text of a PDF, `pages/<id>.txt` with the page written before each one, to cite `p. N`. The
page a share count cites is in each copy as `sources/share-count-<id>.txt` (its `text_path` in
`judgements.share_counts`): an answer may quote it as `"kind": "cita"` with `"source":
"share-count-<id>"`, and the quotation must be in that text (two pages, when the treasury shares are on another). The page an own cash cites is in each copy
as `sources/own-cash-<id>.txt` (its `text_path` in `judgements.own_cash`), and an answer quotes it with
`"source": "own-cash-<id>"` in the same way. A `"locator": "p. N"`, the page of the PDF, holds the quotation of any of these page sources
(`share-count-<id>`, `own-cash-<id>`, `printed-measure-<id>`) to that page; it may be left empty. Each entry of `judgements.share_counts` says whose count it is, by the id of its
company: the company's own or a competitor's, whose count gives its shares in the table of comparables
(an entry written by an older run has no company, and is the company's). The mandatory question about a
competitor's count names the competitor, so that a reader of section 11 knows whose shares it asks about.

A kind set by hand (`judgements.company_kind`) is one question, `"mandatory": {"kind": "company_kind", "id":
1}`, asked by auditor C. The printed measures are asked by group: `judgements.printed_measures` gives each
entry its `group`, and the question is `"mandatory": {"kind": "printed_measures", "id": <group>}`: 1 debt, 2
result, 3 value (for a bank 1 is check and result, 2 credit, 3 capital and funding), for the groups that hold a measure, asked by auditor A, B and C in that order. What the
auditor checks in each is in its agent file: add nothing to it. `valor audit-return` writes in these two
what was asked (`asked`, and for a group `listed`, a line for each measure): copy `mandatory` from
`evidence/` as it is, or `valor interrogation` answers `mandatory_unasked`. The pages of an entry are in
each copy as `sources/printed-measure-<id>.txt`, and an answer quotes them with `"source":
"printed-measure-<id>"`. A round on a group with the verdict `no_respaldada` lists in `falls` the ids its
judge returned, and each is removed: write `falls` only as the judge returned it (`[]` included); if it left
it out, dispatch another judge, and never put `[]` in its place. A question none of whose measures is in
force any more stays in the record. When the figures of a question are gone and its last answer quotes their
page (`evidence_not_backed`), change that evidence and give the answer to a new judge.

**An insurer asks six things**, whoever asks them: does the definition match the ratio; is the good year the
cycle; did the confidence level change, and what does the company say of why; are past claims before or after
reinsurance; what is the solvency ratio without transitional measures and adjustments, and without deferred taxes;
what would one more point of combined ratio
cost (if no engine figure says it, it is «no lo sé»). When the three returns are in, check each: it is in a question of
some auditor, or the note already answers it with its source. For one that is neither, dispatch auditor C again with
its folder and the points that are missing; it adds them with `valor audit-return --append`, and you collect it
again. Never write one of these questions yourself. Its printed measures are asked in three groups of its own:
in the number of a mandatory question, 1 is underwriting, 2 reserves, 3 capital.

**Sources of an auditor.** An auditor may store a contrary source in its own copy and name its id in the
question (`sources`). If you rely on it in an answer, store the same URL in the real run (`valor
snapshot`) and cite that id. A new snapshot changes the run: run `valor check-note` again, and before
you ask any judge, rebuild the judge's copy in a new folder of the scratch (`$J2/judge`, with a new
`J2=$(mktemp -d)`: the old one is not empty), so that the judge finds every source you cite.

**A thesis out of the rules.** `valor interrogation` wants a thesis of two or three sentences without digits
(`thesis_length`, `digits_in_text`). If an auditor's thesis breaks either, rewrite it yourself in the
same sense, shorter or without the figures; never change what it argues.

**Merging.** Questions of two auditors about the same anchor and the same point become one, with every
asker in `askers`, each auditor named once (`question_askers`). The question is the first asker's,
copied as it returned it; each other asker must have returned a question on that anchor that no other
question of the record takes (`merged_asker_not_returned`), and one question is taken once. The accepted limit: «same anchor, same
point» lets a different question of B on that anchor be absorbed into a merge, so merge only what is
really the same point. Keep the type the first asker gave. A merged question counts against the cap of each
of its askers: never merge to get around the cap. `valor interrogation` refuses more than 10 questions of one
auditor (`too_many_questions`) or more than 2 of type `dato` (`too_many_dato`), without the mandatory ones.
If an auditor still has more than 10, dispatch that same auditor agent again with its folder, the
questions it returned (as it wrote them, before any merging) and the cap left to it, and ask it which to
keep. It rereads its own `returned.json` and runs `valor audit-return` again (without `--append`: that
replaces the earlier return) with its thesis, the questions it keeps and all its mandatory questions; collect it again and copy the questions from the new
file. Keep its thesis and merge again afterwards. A question you were told to record under an auditor is
recorded with `"imposed": true`: it is in no return, so it is not compared with one, and it takes one place
of that auditor's cap. (`imposed` does not launder a paraphrase: the original stays in the return, and
the record would miss it.) A mandatory question that ended «no lo sé», whose
judgement you then removed from the run, stays outside the cap. Never drop, merge or reword an auditor's
question yourself to fit the cap.

**The passages behind the prose.** A `[dato: <id>, <lugar>; «<pasaje>»; <cifra>; <escala>]` of the note
proves that the source prints that number there, not what it means. The auditors see the marker whole in
their copy: for each `[dato]` with a figure the auditor checks row, column, year and unit on the page, and
for each one without a figure, that the sentence says no more than the passage. `check-note` accepts, and only
the auditors can see:

- the number of a note taken for the figure: «Income tax (25) (1,800)» passes as -25 M EUR;
- a day of a date taken for a figure («At August 31» as 31 M EUR);
- one end of a range: «from 5% to 7%», «between 5 and 7 million»;
- a count or a ratio with no unit beside, written as money in the scale of its table;
- a loss or an outflow that the source says in words, written as positive;
- a scale from the heading of another table, or a named page of other accounts (the parent company's and not
  the group's). The marker names that page after the scale and the annex prints it.

**What counts as a change.** The document and the place of a `[dato]` are printed, so another document or
another page is a change of the sentence, and can be the correction. The passage, the number copied and the
scale are not in the sentence: with the same words, the same document and the same page, a change of only them
corrects nothing and `valor interrogation` refuses it. A `[cita: ...]` added or changed is a change as before.

With parts in the run (`judgements.group_parts`) there are three more mandatory questions, `"mandatory":
{"kind": "group_parts", "id": 1}`, 2 and 3, asked by auditor B, C and A:

1. Is each part what its name says, on that date, and not in another line too? Read its own report, its
   goodwill included.
2. What is still at book or outside, and does it change the reading? Debt, guarantees and minorities inside
   the parts; taxes; what management says of selling.
3. What would the reader wrongly conclude? Who controls the group, what has the discount been in past years,
   who could close it, and is the profit of the rest a normal year?

Every value the company declares itself is attacked: who values it, and what a sale or a flotation gave since.
`valor audit-return` writes what was asked, as with the printed measures. The pages of a part are in each copy
as `sources/group-part-<id>.txt`, quoted with `"source": "group-part-<id>"`. Only the first question has
`falls`: the parts the judge does not support are removed, as section 5 says; write it as for a group of
printed measures. When that question ends «no lo sé» and no judge said which fail, all it asked are removed.
The total debt, the leases and the overrides recorded for a consolidated subsidiary are in the run with its
`company` name: the auditors see them, and they are removed as the company's own are.

## 3. Answer, one by one

Each answer is one round: `{"outcome", "answer", "evidence", "change", "positions", "verdict", "reason",
"brief_sha256"}` (the last two come from the judge, in step 4; a round on a group of printed measures also has `falls`, as the
judge returned it).
The outcome is one of four, never prose alone:

- `sostenida`: backed by evidence the engine can check: `{"kind": "valor", "ref": "<id>", "year": "<FY>"}`
  (a figure of the run; a printed measure of the company is `printed.<id>`, with a recorded year),
  `{"kind": "cita", "quote": "<literal>", "source": "<id>", "locator": "<place>"}`
  (a quotation the engine finds in the stored text), or `{"kind": "command", "argv": ["valor", "<read-only
  command>", ...], "output": "evidence/<file>.json", "sha256": "<hash of that file>"}` (a read-only
  command whose JSON answer you saved beside the record);
- `corregida`: the claim was wrong (see below) and you rewrote its anchored text (a figure, a wording, a
  mark, a conclusion); `change` names the change and is written on this outcome only
  (`change_not_allowed`, because no judge reads the change of any other answer). Make it in the note now;
- `disputada` (also when you answered `sostenida` and the judge rules `disputada`): the evidence is real
  but the judgement admits two readings; `positions` holds
  `{"nota": "<the note's reading>", "contraria": "<the other>"}` and the claim stays with both side by side;
- `no_lo_se`: the claim had no evidence; withdraw it or downgrade it to a judgement, and write in the
  question's `withdrawn` the text that moves to section 10 «Lo que no sé». Write that same text in
  section 10 of the note: `valor interrogation` looks for it there (`withdrawn_not_in_section_10`).
  If the anchor is text the engine prints in one of its tables, the table stays as the engine wrote it:
  the withdrawal is written in section 10 only.

A quotation that is only a heading or the title of a table proves no figure: it shows where the figure
might be, not what it is. Quote the row or the sentence that holds the number; if you cannot, the evidence
is not there.

Answer on the evidence, not on who asked: give way when the question is right, hold when the evidence
holds.

**The answer of a round is written in Spanish, and its first two sentences are the answer**: section 11 prints them,
for every question, and nothing else of it. Say there what you decided and on what; the rest is for the
judge.

**`corregida` is for a claim that was wrong**: as the auditors read it, the anchored text says more, less
or other than its evidence. A claim that says what its cited source says, at the level the note gives
that source, is not wrong because a stronger source could exist: the level already tells the reader what
it weighs. When the claim holds and the question only brings context, answer `sostenida` with the
evidence and give the context in the answer; if the note should carry it, add it in a sentence of its
own and leave the anchored text as it was.

**An `omision` is answered in the note, not only in the record.** Section 11 is where a reader looks last.
If what it asks about could change what a buyer thinks, add the sentence next to the anchor, with its
evidence, and copy it in the answer (its figures in words of line and period). If it could not, the answer
says why, with evidence. If you looked and could not find out, it goes to section 10. «The anchored
sentence is true» does not answer an omission.

Before you answer `corregida` or `no_lo_se`, name what in the anchored text (its words or its marker's
value) the evidence does not support; if you cannot, the answer is `sostenida`, or `disputada` if the
evidence admits two readings. A quotation with its `[cita: …]` is already attributed: saying «según …»
in other words corrects nothing. A judgement with the qualifier `research.md` asks for («evidencia
débil», «según la empresa», «fuente antigua») chose, when it was written, to stay with little weight
instead of `no_lo_se`: a question that only says again that its evidence is weak does not reopen that
choice. A question that brings something new does: its source says something else, or shows a fact from
which the judgement does not follow; a source of the same tier or higher contradicts it; or a rule of
`research.md` is broken. Then correct it or withdraw it, and when in doubt, `no_lo_se`.

`valor interrogation` refuses digits in any text of the record (`digits_in_text`), not even in a name («ASC 606», «10-K»,
«FY»): write «la norma de ingresos», «el informe anual», «el último ejercicio», and put the figure in the
evidence. An anchor has twelve characters at least and is copied from the audited note; a withdrawal
has four words at least. A «corregida» rewrites the anchored text in the note, and a «no lo sé» takes
it out of every section but 10, or rewrites its sentence as not known and closes that same sentence with a
new marker whose value is `no_lo_se` (a marker the sentence already had when the auditors read it, or one
on another sentence of the paragraph, withdraws nothing); `valor interrogation` checks both
(`correction_not_made`, `withdrawn_still_in_note`).

**A passage added or rewritten after the interrogation** (a valuation paragraph written once a price
exists, a new section, a sentence that brings figures or conclusions no auditor read) is not covered by any
answer: a `corregida` may rewrite the anchored text or add a sentence next to it, not bring a paragraph of
conclusions the auditors never saw. Such a passage goes through the interrogation before delivery: run
the whole interrogation again on the changed note (a new audited copy and a new record), or list the passage
in «Lo que no sé» as not interrogated, in words that name it. There is no third way: the engine records no
question that an auditor did not ask.

**Recorded or answered after the panel.** A printed measure recorded after the panel (one that fell and is
recorded again has a new id) and a kind set by hand other than the one asked were asked of nobody
(`printed_measure_not_asked`, `company_kind_not_asked`); an own cash or a share count recorded then has no
question either (`mandatory_missing`). Nor has a part removed and recorded again, which has a new id
(`group_part_not_asked`): that is another round for it. Each needs a question of its own, from the auditor
whose turn it is (the error names it):

1. `valor report-tables` again if the run does not hold it yet, fix the note, `valor render-note` and
   `valor check-note`.
2. `F=$(mktemp -d)`, then `valor audit-copy "<note>" "<run file>" --out "$F/audit" --store
   "<data folder>/valor.sqlite" --follow-up`: the note the auditors read, so that anchors stay, with the run
   as it is now (`audit_copy_no_audited` if there is no audited note).
3. Dispatch that auditor with `$F/audit` and the mandatory question alone. It returns a thesis and it: its
   copy takes no other question.
4. `valor audit-collect "$F/audit/returned.json" --auditor <A, B or C> --note "<note>"` adds the question to
   its earlier return, keeping only what nobody was asked (`audit_collect_follow_up` if nothing is left or
   it brings another question, `audit_collect_no_earlier` without an earlier return; any collection answers
   `audit_collect_turn` for a mandatory question of another auditor's turn, and one of an ordinary
   copy whose note is not the audited one, `audit_collect_not_audited`).
5. Add the question to the record, answer it, and give the answer to a judge with a new judge's copy. A group may so
   have more than one question, each on other measures.

## 4. Judge, separately

For each answer that is not `no_lo_se`, build its brief with the engine, never by hand:
`valor judge-brief "<note>" --question <id> --round <n> --copy "$J/judge"` (or the rebuilt copy). It writes
`briefs/<id>-<n>.md` in the judge's copy and `evidence/judge-<id>-<n>.md` beside the record, from the record
and the saved command outputs it names (their text is in the brief, because the judge cannot read the
working folder), and prints `{"brief", "sha256"}`. It refuses a round that already has its verdict
(`judge_brief_ruled`) and a copy that is not a judge's.
A judge's copy is the one `audit-copy` makes without `--store`:
`judge-brief` refuses any other (`judge_brief_not_judge_copy`), and it has no read-only commands. Then dispatch a **fresh** `value-judge` agent
with only two paths: the judge's copy and the brief inside it. The judge reads the brief from the file: no
prompt is written by hand. Nothing else: never the auditor's contrary thesis, never the path of the working
folder or of an auditor's copy, never what you hope it rules. Keep its `verdict` (and `reason`, and `falls` when it returns it) for the
round, and write the `sha256` the command printed as the round's `brief_sha256`, together with the
verdict. If the answer changes after its judge ruled, `valor interrogation` answers `judge_brief_stale`:
remove `verdict`, `reason` and `brief_sha256` from the round, run `judge-brief` again and dispatch a new
judge; never keep the old verdict. The judge runs on Sonnet: `"judge": {"model":
"sonnet"}` in the record (`valor interrogation` answers `judge_model` if it is missing).

- `respaldada`: the round stands.
- `no_respaldada`: give its reason back to yourself and answer once more (a second round), then a fresh
  judge rules again. If the second ruling is `no_respaldada` too, the engine makes the claim `no lo sé`:
  write its `withdrawn` text and move it to section 10. There is no third round.
- `disputada`: the claim stays disputed with both positions (the engine keeps it so;
  nobody, the judge included, turns it into «no lo sé»). When the judge rules `disputada` on an answer you
  gave as `sostenida`, keep `"outcome": "sostenida"` and add `positions`: the engine already yields
  `disputada`, and since `positions` is not in the brief of a `sostenida` answer, the brief stays valid.

Never type the final outcome: the engine computes it from the rounds.

## 5. Record, check, write section 11

Write `<note stem>.interrogation.json`:

    {"format": "valor-interrogation/2", "audited_note_sha256": "<sha256 of the .audited.md>",
     "judge": {"model": "sonnet"},
     "auditors": [{"id": "A", "model": "sonnet", "thesis": "..."}, {"id": "B", "model": "opus", ...},
                  {"id": "C", "model": "fable", ...}],
     "questions": [{"id": "q1", "askers": ["A"], "type": "juicio", "anchor": "...", "text": "...",
                    "mandatory": null, "sources": [], "withdrawn": null, "rounds": [...]}]}

A question you were told to record carries `"imposed": true`. In a round, `brief_sha256` is the hash that
`judge-brief` printed.

`templates/interrogation.example.json` is a complete example. Section 11 numbers first the questions that
changed the note or left it open, then those that stood; `valor interrogation` answers `numbers`, the id of
each printed number. Then:

1. `valor interrogation "<note>" "<run file>"`. Fix every `problems[].code` and run it again. If it answers
   `override_not_removed` (or `basis_reading_not_removed`, `share_count_not_removed` or
   `own_cash_not_removed`, `company_kind_not_removed`, `printed_measure_not_removed` or
   `group_part_not_removed`), the interrogation did not support that judgement, and `valor interrogation`
   answers so until it is removed: `valor override remove <id>` (or `valor basis-reading remove <id>`,
   `valor share-count remove <id>`, `valor own-cash <company> remove <id>` or `valor printed-measure
   <company> remove <id>`, where `<company>` is the subsidiary for a figure of a subsidiary; for a part of
   the sum, `valor group-part <company> remove <id>`; for the kind of company, `valor fetch <company>
   --kind auto`, or `--kind` with the right one; a company of PDF reports alone, `valor pdf-import <company> "<candidates file>" --kind auto`),
   `valor fetch <TICKER>
   --years 12` (not after a share count or an own cash), which a removed printed measure or part does not
   need either, then
   `valor report-tables <TICKER> --run "<run file>"` again (it drops section 11; it keeps the peers, the
   window and the category of the run, and lists them in `kept_from_run`), fix the note where its figures
   now say `missing:no_mapping` (after a share count, where the market capitalisation is now
   missing) or `render-note` gives `unknown_reference` (after an own cash, where it quotes a «solo caja propia» figure:
   those figures no longer exist; after a part, where it cites a figure of the parts that the table no
   longer gives, and with no part left there is no table, so its subsection goes; with a part left,
   `render-note` does not write again a table the note already holds and `check-note` answers `table_changed`:
   put `{{valor-table:sum_of_parts}}` back in place of the old block; if it was the own market value that
   fell, `render-note` gives `reference_without_value`, not `unknown_reference`; with no part left the table
   `sources` changes too: put `{{valor-table:sources}}` back in place of its old block), `render-note`,
   `check-note`, and `valor interrogation` once more.
   **The diluted shares a share count rested on.** When the judge makes `diluted_shares` fall and the share
   count was checked against it (`printed:diluted_shares`), `valor printed-measure` will not remove the
   measure first (`printed_measure_backs_share_count`). In this order: `valor share-count remove <id>`, then `valor
   printed-measure <company> remove <id>`; if the report has a good passage, record the measure and then the
   count again, and ask a follow-up question for each (`audit-copy --follow-up`). The questions already in
   the record stay as they ended. Run `report-tables --run` again after the removals.
2. Fill the holes «tras el interrogatorio» of the note (`{{valor-table:interrogation}}` alone on its line
   in section 11, the contrary lines of «Dos lecturas», the verdicts of the overrides, the withdrawals in section 10), then `valor
   render-note` and `valor check-note`: the note is final only when check-note passes on it as it stands
   now.
3. In the summary, finish the paragraph «Dos lecturas»: after its favourable reading, which you do not
   touch now, one sentence for each auditor with its contrary thesis in your words and the fact that would
   settle it; and in the Ficha the verdict of each override.
