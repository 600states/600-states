# Working rules for this repository

Read this before proposing or writing any code here.

600 STATES produces one artwork per UTC day from 600 news observations. The
rules below are not tidiness preferences. Most of them exist because breaking
them silently destroys the project's only real asset: that a finished State can
be shown to be a consequence of the method rather than of taste.

## Never propose changing — binding from 2026-11-05

- **Colour protocol v0.4** (`src/color_protocol.py`). Constants, weights,
  thresholds and clamps are frozen. No simplification, no vectorisation that
  changes floating-point results, no "readability refactor".
- **The ranking rule** for primary/secondary: stable sort with the index in
  `vocab.EMOTION_STATES` as tiebreak. That order is semantic and frozen.
- **Observation Day Rule v1.0** — UTC day, INFORMATION_DAY.
- **SHA256 hashing** of manifests, selections and snapshots.
- **Validation thresholds** (0.90, 0.95, 0.25, 25, 15 and others). They are
  evidence with measurements behind them, not magic numbers to clean up.

## The architecture rule that must not be optimised away — binding from 2026-11-05

Selection is frozen **before** emotion classification, and the colour model is
unreachable until the 600-observation manifest is frozen.

In practice: `run_state.py` (selection, classification input) and
`run_color.py` (colour, render) are separate programs. They do not import each
other. `consensus.py` does not import the colour protocol — it writes an
emotion manifest with no `hex` column and freezes it with a SHA256 sidecar,
which `run_color.py` verifies before colour is applied.

Never merge them, even when it would mean fewer lines. **The separation is the
function.** `tests/test_separation.py` imports each program in its own
interpreter and fails if either side reaches the other.

## The day is always a parameter — binding from 2026-11-05

Every step takes the observation day as an argument (`YYYYMMDD`, UTC). A daily
run and a run of an older day must take exactly the same path, or the days are
not comparable.

**One function turns a clock into a day — binding from 2026-11-22.**
`statepaths.senast_stangda_dygnet(nu_utc)` is that function, and the `main()`
of each program calls it, once, and only when no day was given on the command
line. Nothing else may derive a day from a clock. The result is the `YYYYMMDD`
string immediately, and every step, gate and module downstream is handed that
string. A gate that needs the time takes it as an argument: a gate that reads
the clock itself cannot be tried against a forged one, and a check that cannot
be tried is not a check. The function takes the clock as an argument for the
same reason.

This replaces "the clock is read in exactly one place — `main()` in
`src/run_state.py`", binding from 2026-11-20. That rule named a location, and
it stopped being true the day `src/acquire.py` needed the same derived day:
`acquire` had no derived mode at all, so `python3 src/acquire.py
--vanta-events` tried to read the flag as a date and the nightly run could not
call it. A rule that names one `main()` has to be rewritten every time a second
program needs the day, and each rewrite is a chance to copy the three lines
instead of calling them. Naming the function instead makes the rule hold for
however many programs there are, and makes "two programs disagree about what
yesterday is" impossible rather than merely unlikely.

No other function, gate or module calls `datetime.now`, `time.time` or anything
equivalent to decide **what day is being produced**. Three places read the
clock to measure the world, and none of them chooses a day:

- `src/fetch_evidence.py` stamps `retrieved_at_utc` on a fetch. That stamp is a
  measurement of the world, not a choice of day, and the evidence level is
  computed from it against the day the step was given.
- `src/classify.py` measures elapsed time against its own limits and stamps the
  run record. Neither value reaches a manifest row.
- `src/acquire.py` stamps `mentions_frozen_at_utc` and `events_frozen_at_utc` in
  the snapshot manifest, and `events_last_404_utc` on the last attempt that came
  back empty. **Binding from 2026-11-21.** The day is chosen in `main()` and
  nowhere else; what these three stamps measure is when a file that did not exist became fetchable. GDELT
  publishes a day's Events file hours after that day closed - measured
  2026-11-21 on 20261120, from the NAS: 404 every 15 minutes from 23:00 UTC
  through 07:45, 200 at 08:00:02, `Last-Modified` 07:00:11 - so the raw flow is
  frozen in two rounds, and a manifest that did not say which part was frozen
  when could not be told from one assembled days later. The two stamps bracket
  the publication time, which is the quantity to be measured over December.
  `acquire` also reads `time.monotonic` for the retry ceiling; that measures
  elapsed time, like `classify.py`, and chooses nothing.

A fourth exception needs its reason written here before the call is written.
A second way to derive a day does not get one: it is the rule itself.

Never write a separate backfill script.

`src/statepaths.py` derives the day's identity and every filename. Do not build
a `state_id` string anywhere else — the format drifted from `2026/001` to
`2026-001` once already, and because `state_id` feeds the `observation_id`
hash, every identifier in that generation changed.

## Runs must be idempotent — binding from 2026-11-05

The same day run twice gives an identical result and does not duplicate or
overwrite frozen artefacts. An interruption must not leave a half-written
manifest: all manifest writes go through `src/atomic.py`.

## Determinism outranks performance — binding from 2026-11-05

If a proposal could change output bit-for-bit, do not put it forward.
Embeddings lost to lexical clustering for this reason, and were rejected.

## The classifier's locked parameters — binding from 2026-11-05

Model id, prompt sha256, spec sha256, batch size — and **thinking is off**.
`src/classify.py` sends `thinking={"type": "disabled"}` and writes
`thinking_disabled: true` into the run record for every day, next to the model
id and the hashes. A State classified with thinking is not the same instrument
as one classified without, so the record has to say which.

The reason is not cost. The model's thinking is never returned: the blocks come
back empty by design. A reasoning step whose content cannot be read is a step
without derivation, in an instrument whose whole claim is that every step can
be audited.

Measured 2026-11-05, the failure that found this: Opus 5 thinks adaptively by
default, those tokens count against `max_tokens`, and the first call returned
`stop_reason=max_tokens` with 16000 output tokens and **zero characters** of
text. The answer was not cut off. It never started. Raising `max_tokens` would
not have fixed that — the ceiling is a separate question, settled below.

## The classifier's output ceiling and output format — binding from 2026-11-05

`max_tokens` is 32000, and that number is measured. With thinking off, 16000
output tokens produced 41-42 complete rows out of 60 on all three attempts
(2026-11-05, batch 01): **387 output tokens per row**. Sixty rows need 23 250.
A ceiling has to be a measured quantity, not a round number — re-measure it if
the row format ever changes.

`OUTPUT_RULE` also asks for compact JSON: no indentation, no line breaks
between objects. The truncated response came back indented — 1 134 lines for
41 objects — and whitespace is billed as output tokens. This is formatting,
not content: the frozen protocol specifies what each row must contain, never
how it is laid out, so the rule lives in `src/classify.py` and not in the
frozen prompt whose sha256 the gate checks.

**Do not touch the compact-JSON rule until the rate is measured.** One attempt
in three on 2026-11-05 came back as broken JSON in the middle of an otherwise
complete response — the model stuttered and wrote half a field twice
(`"primary_emotion":"Joy":0.00},"primary_emotion":"Joy"`). The compact format
may be what provokes it. If that rate holds it means roughly ten re-runs a day
and about $5 extra, which is worth knowing but not worth guessing about. The
run record counts it per batch as `parse_failures`, and per run under `totals`
so a run where every attempt failed still leaves the number. Collect it over
several days first.

Anthropic's own documentation warns that Opus 5 with thinking off sometimes
leaks internal XML tags into the visible output. `parse()` is strict and
`validate()` checks every row, so such a response fails rather than being
saved — and the raw response is written to
`classifier_passes/FAILED_*.txt`. If it happens, it is a measurement: record
it, do not make the parser more forgiving.

## The two things `parse()` settles before `validate()` sees a row — binding from 2026-11-05

Both were measured on batch 01 of 2026/308 on 2026-11-05, and both are decided
in `src/classify.py` before validation — never by softening validation.

**An empty-named score key is struck out and counted.** One row in 60 came back
with a seventeenth score key whose name was the empty string —
`"Fatigue":0.28,"":0` — with all sixteen real keys correct. That is an emission
artefact of compact JSON, not a protocol violation. **Only the exact empty
string is removed.** Every other extra key still fails validation: a misspelt
emotion such as `Joie` is a different thing entirely and must never slip
through. The count goes into the run record per batch as `emission_artifacts`.
The defect is not hidden; it is counted.

**`primary_emotion` and `secondary_emotion` are derived from `scores`.** The
spec says `primary_must_rank_first` and `secondary_must_rank_second`, so it
already defines these fields as derived — computing them is the strictest
reading of that rule, not a relaxation of it. The model's own labels are kept
as `stated_primary` and `stated_secondary`, and the model is still required to
deliver them: we stop requiring that they agree, not that they exist.

Ties go to the lowest index in the frozen `EMOTION_STATES` order, the same
arbitration `vocab.arbitrate()` uses for consensus — `derive()` sorts by
`(-score, ORDER[emotion])`. The derivation must stay a pure function of the
values and never of the key order in the model's JSON, or the field is not
reproducible.

Why it was needed: the model names as `secondary_emotion` what it judges to be
the event's second character, not the arithmetic runner-up. Four measured
cases, none of them ties — Hope 0.36 while Tension had 0.38; Surprise 0.52
while Tension had 0.58; Surprise 0.50 while Tension had 0.54; Hope 0.46 while
Concern had 0.50. At two rows in 60 per attempt, nearly every batch failed
all three attempts and no day could finish.

`diagnostics()` reports `stated_primary_differs` and `stated_secondary_differs`
per batch, so the calibration battery gets the number without an extra call. A
model whose narrative and whose numbers drift apart often is measurably worse,
whatever it costs. Replaying the three saved responses of 2026/308 through the
new code: primary diverged **0** times, secondary 3 and 1.

`src/consensus.py` is untouched. It reads `primary_emotion` and
`secondary_emotion` from the pass files and now always gets derived values.

## The run record grows; it is never overwritten — binding from 2026-11-05

A day's thirty calls are taken in several rounds — `--budget` is the normal
mode for a resumable run — so the record is read, this round's calls are
appended and `totals` is recomputed over all of them. Each call carries a
`run` stamp (UTC, one per round) so it is visible which calls belong together.
The write goes through `src/atomic.py` like every other manifest write.

It is written on **every** exit from `run()`: the budget ceiling, a gate
failure, an interruption, a normal finish. The `finally` around the batch loop
is what guarantees that, and it is not decoration: the budget exit used to
return before the write, so on most runs the token accounting for a call that
had already been paid for existed nowhere. The record is the manifest's
provenance claim; it may not describe one round out of three.

**And it says what it does not cover.** On every write, the pass files on disk
are compared with the calls in the record and the ones with no call are listed
under `unrecorded`, with an `unrecorded_note` saying why they cannot be
accounted for. A record that is silent about its gaps is a silent untruth —
the rule has stood since FYND 001. The gap appears whenever a batch was
classified without its call reaching the record, which an interruption can
cause again at any time; it is not a one-off for 2026/308. The list is
recomputed from disk at every write and never inherited from an earlier
record, so an empty list is a statement too: the check ran.

Before the first call, `las_journal()` checks `model`, `prompt_sha256` and
`spec_sha256` against the existing record and stops the run if any of them
differs — a different instrument half way through a day means the day cannot
become a work. The gate runs before the calls, not at the write: discovering
the swap at the write means the money is already spent.

## An ugly day is a valid result — binding from 2026-11-05

Output that looks bad is not a bug to fix. Nothing may be made prettier by
hand, no tile substituted, no composition rebalanced. If a State looks dull or
muddy, that is what the day's news flow produced under a method that was fixed
before the day began — and it is the strongest evidence the method is real.

Never propose a change whose justification is that the image would look better.

## The chain of traceability may never be shortened — binding from 2026-11-05

news item -> observation -> emotion -> colour

Every link must stay walkable in the manifests: the URL behind a tile, the
evidence capture behind the URL, the three classifier passes behind the
consensus, the frozen formula behind the hex. Do not collapse a step, cache
away an intermediate, or drop a column because nothing reads it yet.

## The manifest version names a shape: write `V`, read `frozen()` — binding from 2026-11-10

`v3.2` has 17 columns in the pre-emotion manifest, `v3.3` has 19. Two shapes
under one version name is what made "Execution Spec v2.2" useless as a
reference, so the columns and the version move together.

2026/308 is frozen as v3.2 and stays that way. So production steps
(`run_state`, `consensus`, `run_color`, `render`) write `statepaths.V` and
nothing else — what happens to be on disk must never decide the shape that is
written — while the steps that read a finished day (`audit_state`,
`build_site`, `build_battery`) go through `statepaths.frozen()`, which takes
the day's own file. Audit of 2026/308 passes unchanged under v3.3 code.

`frozen()` says so when it substitutes, naming the file asked for and the file
read, and the audit report prints the version of each file it actually read.
A silent substitution is FINDING 011's shape again: the record does not say
which form it read.

Two versions of the same file in one day stop the read. The first version took
`sorted(...)[-1]` and carried on. A day has one shape; if its directory holds
two, someone re-ran half the chain, and which one counts is not the code's
decision. `site/build.py` is the exception and keeps globbing: the pilot days
carry v3.0 and v3.1 on purpose, because they were re-rendered.

A day that was produced under an older version cannot be half re-run: colour
and render would write `V` beside its older manifests. Produce it whole, or
leave it alone.

## Two `basis()`, and only one of them is the series — binding from 2026-11-10

`capture_state.basis()` belongs to the pilot path. It can return three levels
and `CAPTURED_IN_WINDOW` is not among them, because that path fetches long
after the day it describes. It is still called by `repair_evidence.py`. Leave
it alone; do not "complete" it.

`pool_evidence.basis(candidate, day)` is the v3.0 path and the only producer of
`CAPTURED_IN_WINDOW`. Three lines in it are decisions, not implementation:

- **The window has two sides**: after the observation's own `first_mention_utc`,
  and at most `FONSTER_TIMMAR` after the observation day closed at 24:00 UTC.
  The upper bound is a margin for a run that starts at `KORNING_START_UTC`, not
  a target. The lower bound is deliberate: a page fetched before the story
  existed does not carry the story, however early we were. The level that
  misses either side is `RETROSPECTIVE`.
- **Both numbers live in exactly one place**, the two constants at the top of
  `pool_evidence.py`, never inside `basis()` and never repeated in a scheduler.
  The batch size showed what two copies of one number cost: 60 in the code, 50
  in the spec, for months.
- **The evidence is the hashed page, not the attempt.** `fetch_one` stamps
  `retrieved_at_utc` even when the fetch fails, so a row without
  `content_sha256` is `NO_EVIDENCE` however promptly we tried.

The level was called `OBSERVED_AT_CAPTURE` while the boundary was the fetch's
own calendar day. That boundary was wrong - a fetch at 00:30 the next day is
methodologically identical to one at 23:50 - and the name went with it.

`gate_evidence_time` stops the freeze when a row carries no timestamp or no
level, and it runs on the rows in memory, before the manifest is written. The
field existed in the working file and was dropped at the freeze for three days
before anyone looked; see FINDING 011.

## `protocols/` is a copy; the archive is the source — binding from 2026-11-20

The twelve frozen constants are published in `protocols/` so that whoever
clones the repository to check the instrument holds the documents the run was
held to. **No code reads them.** `config.FROZEN` points into the archive and
every reader goes there: `canonical_batch_size()`, the prompt check in
`classify.py`, `REGISTRY_FILE`. A copy that is allowed to be the source for
somebody becomes a second truth, and then the world audits a document the
instrument does not run.

Never edit a file in `protocols/` by hand. Change the document in the archive
and run `python tools/publicera_protokoll.py`, which copies the bytes and
rewrites `MANIFEST_SHA256__600_STATES_PROTOCOLS_v1.0.{json,txt}`.

The manifest carries no timestamp, deliberately: it is then a pure function of
the documents, so a clean tree after running the tool means the published
hashes match the published files. `.gitattributes` holds `protocols/** -text`
because the source registry is CRLF and the rest LF - normalised line endings
would give a Windows clone and a Linux clone different bytes, and one published
SHA-256 could match at most one of them.

**In `.gitattributes` the LAST matching line wins, not the first.** A protective
line such as `-text` must therefore stand AFTER the general rule, not before it:
put `protocols/** -text` above `* text=auto eol=lf` and the general rule overrides
it, the frozen copies get normalised, and the published SHA-256 stops matching the
file it names. Checked by `tests/test_radslutsreglerna.py`.

## This repository is public — binding from 2026-11-05

Never commit, in code, comments, documentation, test fixtures or commit
messages:

- personal names or private email addresses
- an employer's or a client's name
- local filesystem paths of any kind

This applies to history as much as to the current tree — a deleted file still
carries its content in the object database. The path to the data archive comes
from `STATES_DATA` and is never hardcoded; see `config.py`.

Before any push, run the gate:

```
python tools/fore_push.py
```

It reads the whole object database with `git cat-file --batch-all-objects
--batch` — commit objects included, unreachable ones included — and it exits
non-zero on a hit, naming the pattern, the object, the file or commit, and the
line. A report that cannot stop a push is a wish; this is why the gate exits
with a code rather than printing a summary. A push does not go out on a red
gate, and a gate is never edited to make a push go out.

What it looks for: personal names with spelling variants, an employer's name,
any email address outside `600states.com`, local filesystem paths, attribution
lines in commit messages, and the commercial terms of the first public offering
of the work — the floor, the form, the chain, the rights share. The floor must
not be known in advance, and those documents live in the archive, never here.

This paragraph names none of those terms, and that is deliberate. The gate
tests attribution on the line, `^Co-Authored-By:`, so that the rules can quote
what they forbid; there is no line to anchor for the commercial terms, so a
rule book that spelled them out would be the first thing the gate stopped.

The words it matches — names, organisations, and the commercial terms — live in
the data archive as `fore_push_ordlista.txt`, read through `STATES_DATA`, and
never in this repository. A list of what must stay hidden is itself a leak once
it is published, and a pattern that spells out what it forbids fails on itself
on the next run. Without that file the gate exits 2 and says what was not
tested. It never reports "clean" without it.

Its allowlist stands on content, not on filenames: an entry is a pattern, the
exact text matched, and the reason. The same string elsewhere passes; another
string under the same pattern falls. A filename allowlisted once stays
allowlisted on the day the file contains something else.

## Where documentation and code disagree, code wins — and say so — binding from 2026-11-05

One open divergence and two resolved. Do not "fix" the code to match the documents:

- **`Uncertainty` lightness branch.** The frozen formula list does not state
  which emotion belongs to which branch, and an earlier handover stated it
  incorrectly. Every rendered State treats `Uncertainty` as negative, and
  `color_protocol.py` does the same. Verified against 3 600 known tiles.
- ~~**Master dimensions.**~~ Resolved 2026-11-05: the master is 3087x2057.
  The frozen spec gave cell 100, separator 3, no external border and master
  3000x2000, which cannot all hold (30x100 + 29x3 = 3087). The derived value
  was corrected, the three constitutive values stand. `render.py` already does
  this; nothing was re-rendered. See the Grid Specification Addendum A. Do not
  "fix" render.py to 3000x2000.
- ~~**Two different `v2.2`.**~~ Resolved 2026-11-05. The Execution Spec exists
  only as v2.1, `600_STATES_Emotion_Classification_Execution_Spec_v2.1_FROZEN.json`.
  A reference to "Execution Spec v2.2" is an error; it came from the parameter
  registry, since corrected, and `src/consensus.py` said it until e31ce22.
  `FROZEN_PRE_EMOTION_PACKAGE_v2.2` is a different artefact and that version is
  right. **Never search and replace on `v2.2`**: it would corrupt
  `docs/MATNINGAR.md`, `tests/test_candidates.py` and `tests/test_evidence_hash.py`.
  Read what the version belongs to before touching it.

If you find another, report it. Do not resolve it in a commit.

## May be reviewed and cut hard — binding from 2026-11-05

I/O, paths, CLI arguments, logging, error messages. Duplicated code between
steps. Dependencies — is `pandas` or `sklearn` justified, or does stdlib do it?
Dead code and unused imports.

## Style — binding from 2026-11-05

Code comments and commit messages are in Swedish, written without diacritics
(`foljer`, not `följer`) to match the existing codebase. Commit messages state
what changed and why, with the measurement or finding that motivated it.

A comment explains why a rule exists, not what the line does.

## Nobody checks their own work — binding from 2026-11-10

Whoever writes a thing does not write the check for it.

This is not an opinion about who codes better. A test written by the author of
the code inherits the author's assumptions, and the test then asks precisely
the question the author already believed the answer to. The failure is
structural and applies to every agent and every person working here.

It is written down because it happened, on 2026-11-10, in this repository.
Five tests were written for `tools/bygg_referens.py` by the same author as the
program. Every one of them asserted on the *source text* rather than on
behaviour:

    assert "if NY.exists():" in inspect.getsource(bygg_referens.main)

Replace `sys.exit(...)` with `print(...)` and the gate stops protecting
anything while that assertion still passes. One of the five asserted that a
sentence existed in a docstring — a test whose only way to fail is for someone
to edit a comment. An independent reviewer found all five in one reading.

It is the same shape as FINDING 001-004, and as the source-registry gate that
compared a filename with itself, and as `audit_state.py` returning a hardcoded
`True`. The difference is that this time the gate was the test suite.

**The rule, in both directions:**

| Who writes it | Who writes the test, the gate, and the review |
|---|---|
| Claude (this session) | Claude Code |
| Claude Code | Claude (this session) |

Applies to: code, gates, tests, anything that changes a frozen artefact, and
any number that will be published.

**The reviewer does not get the author's tests.** Only what must hold. Handing
over the existing test file turns an independent question into an edit of the
author's assumptions, which is the thing being guarded against.

**Procedure.** The author writes the implementation, then writes a brief for
the other agent stating what must hold and what must not be assumed, and tells
the operator explicitly that it goes to the other agent. The operator carries
it; the two agents do not talk directly. Disagreements go to the operator only
when they are real disagreements.

## What a report must state — binding from 2026-11-20

Separation of duties catches the author's assumptions. It does not catch a
check aimed at the wrong object, because in that case the author did run a
check, the check did pass, and the report said so truthfully.

That failure has now appeared five times in this project:

- FINDING 012: the day gate counted attempts instead of rows, and would have
  disqualified a model over an error the code itself had already repaired.
- The membership floor was first specified against rows carrying a content
  hash instead of rows carrying the window. A retrospective day scored 94 per
  cent on that measure and would have entered the series.
- A storage quota was put on the folder it was meant to protect rather than on
  the folders that could starve it. The quota was real and protected nothing.
- An SMB permission was verified on the filesystem. SMB does not consult the
  filesystem for an account in the administrators group, and the write went
  through.
- A raw API field was read as a protocol version when it was a list index.

In every one of them the work was competent and a check was run. It was aimed
one step to the side of the thing that decides.

**Every report of completed work states four things.**

1. **Which path decides.** Not the path that was convenient to test.
2. **What was verified, and on which path it was run.**
3. **What was NOT verified, and why.**
4. **Which commit was verified.** Added 2026-11-22. The verified version and
   the version that runs are not the same thing by default, and nothing in a
   green suite says they are.

**Every factual claim in a report carries the command that produced it and that
command's output — added 2026-11-23.** The rule above covers numbers. It does
not cover claims about what a file says, what a document settles, or what did
not change, and those failed the same day it was written.

A claim without a pasted command is not a claim. Write "unverified" instead.

Two incidents, both on 2026-11-23, both with a check that ran and passed:

- `git diff 170a2fc..HEAD -- site/` returned nothing and was reported as "the
  site is unchanged". `site/dist/` is in `.gitignore` line 12, so that diff
  could not see the built page at all. The live page and the built page
  differed by two commits. Empty output means either "nothing changed" or
  "nothing here is tracked", and only one command tells them apart:
  `git ls-files site/dist`.
- A probe for a corrected sentence searched for a phrase the replacement text
  deliberately kept, and reported the fix as missing. The control that settled
  it searched for the clause that was actually removed.

**A negative claim carries a positive control.** Before "nothing changed",
"it does not appear", or "there is no such file", run the same measurement in a
form that must produce output, and paste that too. Otherwise the report
establishes that the instrument was pointed somewhere, not that it was pointed
at the right thing.

**No figure in a report is typed from memory — added 2026-11-23.** Every number
is pasted from the run that produced it. The suite's counts come from
`python tools/matt.py`, which runs it with and without the archive, reads both
exit codes directly, and prints the line to paste. It prints nothing when the
suite is red.

This was written after the same error twice in two days: a report stated 279
and 299 where the suite had 280 and 298. Neither was carelessness in the
ordinary sense. The report and the test run were issued in one shell call, so
the heredoc holding the message was written before the output existed — the
number could only ever be an estimate at the moment it was typed. **The order
of operations made the error certain.**

The project had already decided this question elsewhere and in the other
direction: the website's test count stood written as 42 when it was 16, and
since `0ac74ec` it is counted at build time. The rule was enforced on the page
and not on the reports about it.

*Uppmätt slår uppräknat* is not a disposition. It is a question of where the
number comes from.

Point 3 is the one that works. It costs the author nothing, because the author
already knows it, and it is the only part a reviewer cannot reconstruct from
the diff. Both errors found on 2026-11-18 were found because the author wrote
it down without being asked.

### Point 4: the version verified is not the version that runs

On 2026-11-22 a report stated that `main` carried the fix it had just verified.
It did not: a second commit had landed in between. The run that night took the
later one. Nothing was wrong — `git diff <verified>..origin/main -- src/ tools/
deploy/ config.py` was empty, so the deciding path was identical and the extra
commit touched only tests.

But that was established after the fact, by someone who thought to look. The
report asserted it, and the report had no way to know.

A scheduled run pulls whatever `main` holds when it fires. Between a report and
a run there is always a window, and the longer the work queue the wider it gets.
So the report names its commit, and whoever relies on it runs:

    git diff <that commit>..origin/main -- src/ tools/ deploy/ config.py

Empty means the deciding path has not moved. Anything else means the report
describes a version that is no longer the one running.

**This is not yet a gate, and saying so is the point.** Nothing stops a run
whose deciding path moved after its last verification. Making it one requires
recording a verified commit somewhere the run can read, and that has not been
built. Until then this is a rule in a document — which this project's own
record says is a wish, not a rule.

*Verified in both directions* is not a report. *Verified on the filesystem;
the SMB path could not be reached from here* is.

**This binds measurements as much as code.** A number is reported together
with the population it was measured on. The four v3 days were measured for
content hash, not for capture in the window, and on a retrospective day those
are not the same number.

**The three points go in the commit message - binding from 2026-11-21.** Not
only in the handover or the chat window the work happened in. The reviewer
reads the repository, and a report that lives in someone else's conversation
has to be carried across by hand to get there; one that lives in the commit is
versioned, travels with the change, and can still be found in three months by
whoever runs `git log` on the line that broke. A chat window is for questions
and for what needs a decision. What merely describes what the code does belongs
in the commit.

### After an amend, the page is rebuilt — binding from 2026-11-24

An amend gives the commit a new sha, and a `site/dist/` built before the amend
stamps a commit that is no longer on the branch. The content can be identical
and the stamp still point at nothing anyone can fetch. The same holds for a
rebased branch.

The gate is `test_stampeln_pekar_pa_en_commit_som_finns_i_historiken`, and it
requires the stamp to name an **ancestor of `HEAD`**. An older built page is
honest: it says when it was built, and that commit can be fetched. An orphaned
stamp is not.

**Do not write a measured figure into a commit message after the page has been
built from that commit. Measure before, or rebuild after.**

The circle is real, which is why it needs a rule rather than care. The `527`
test requires a built page, `site/build.py` refuses to build a dirty tree, so
the suite line can only be measured after the build. On 2026-11-24 it was
amended in; the amend gave the commit a new sha and `site/dist/` stood with the
old one — `3b184f5`, identical tree and identical parent, but no longer
reachable from `main`. That page was live for some hours, stamped with a commit
nobody could look up, on a site whose own published history records that it was
once rewritten.

## Search before proposing a change — binding from 2026-11-23

Before an identifier, a constant or a published sentence is proposed for
change, it is searched for across `protocols/`, `src/`, `tests/` and `site/`.
The proposal states where it occurs. A proposal made without that search is
withdrawn, not argued.

The field `neutral_source_claim` was recommended for renaming because its name
asserts a property its content does not have. The name is written into
`protocols/600_STATES_Emotion_Classification_Execution_Prompt_v2.1_FROZEN.txt`
on lines 10 and 16. Renaming it would have required thawing and rehashing a
frozen protocol eight nights before the series opens, and would have touched
five source files and three tests. One `grep` would have found that before the
recommendation was made rather than after. The field keeps its name; the public
sentence was corrected instead, and the wrong name is now stated publicly as
wrong rather than quietly fixed.

## A settled question is not reopened by asking — binding from 2026-11-23

Whoever knows the subject decides it, in the message that raises it. Handing a
technical question back costs a day of someone else's attention and buys
nothing. What belongs to the owner: a name, money, legal exposure, time. Not a
measurement, a format, a parameter or a wording.

Before a question is raised as open, the folder it would be settled in is read.
`master_px` was raised as a decision about the meaning of the freeze. It had
been settled on 2026-11-05 in
`protocols/600_STATES_Grid_Specification_v1.0_ADDENDUM_A_MASTER_PX.md`, which
states the measurement, the two rejected alternatives and the reason the frozen
files are not rewritten. The addendum was in the same folder as the file it
corrects, and its hash was already in the manifest. What was actually missing
was a reader's guide, which is a smaller thing than a frozen decision and was
written as `protocols/README.md`.

## No figure is published on one measurement — binding from 2026-11-10

A number that has been measured once does not go on the public site, into the
message bank, or into any document presented as evidence. Measure again,
independently, and publish the pair or the range.

Also written down because it happened the same day. A self-agreement figure of
0.86 was measured once, published, and described as "five times the noise
floor" — where the noise floor itself came from two measurements. The next run
of the same configuration gave 0.82. The claim was wrong by the time it was
read, and the error was public for a day on a page whose entire claim is that
its numbers can be trusted.

Two consequences, both binding:

- **A measure with one measurement behind it carries no multiple.** At n = 50
  the standard error is ±0.059. The figure has been in `tools/calibrate.py`
  since the battery was built.
- **Name the measure, not just the number.** The error that caused the above
  was conflating agreement *between the three passes* with agreement *against
  the reference*. Both are "tiles in fifty that differ". They are not the same
  quantity and must never be written as if they were.

Neither gate nor reviewer caught that one. The next measurement did, which is
the only mechanism that could have — and is the reason this rule is about
measuring twice rather than about reading more carefully.

## No attribution trailer goes into a commit — binding from 2026-11-11

Commit messages carry no `Co-Authored-By:` line, no `Claude-Session:` line, no
bare link to the session that produced the work, and no personal name.

This repository is public, and a commit message is as public as a source file.
"This repository is public" above already said that for personal names. It was
followed in file content and not in commit messages, which is why the history
had to be rewritten rather than corrected going forward.

It is written down because it happened. Measured on 2026-11-11 over all 115
commits: 72 carried `Co-Authored-By`, 23 carried a `Claude-Session` link, and 9
named the owner by first name. File content was clean. The scan that was meant
to catch this before a push read blobs only and skipped commit objects, so it
reported zero and the push was cleared. The history was rewritten the same day;
all 115 tree hashes were unchanged and no byte of file content moved.

Two consequences, both binding:

- **A scan that does not read commit objects has not scanned the repository.**
  `git cat-file --batch-all-objects --batch` reads every object. `git rev-list
  --objects` lists blobs and trees, and misses exactly the class of leak found
  here. Whatever `fore_push.py` ends up doing, it reads commit objects, and it
  reads unreachable ones too: three of the 75 trailers sat in commit objects
  that no branch pointed at.
- **The rule is about the next commit, not about the rewrite.** One commit with
  a trailer puts the string back in the object database, and the only way out
  is another rewrite of every commit after it.

Open, and deliberately not resolved here: `COPYRIGHT.md` states that commits
carry `Co-Authored-By` trailers where AI assistance applies. After the rewrite
that sentence is no longer true of this history. Whether the file changes or
the provenance is stated some other way is the owner's call; see "Where
documentation and code disagree".

## The commit identity — binding from 2026-11-25

Every commit carries exactly this author and committer string, byte for byte:

    600 STATES <archive@600states.com>

The section above forbids what a commit must not carry. This one states what it
must. The prohibition was written down on 2026-11-11 and the identity was not,
so the repository ran for two weeks with the positive half of the rule living
nowhere.

`600 STATES` is the work's author: a pseudonym with continuity, decided
2026-11-25 and recorded in `PARAMETER_REGISTER` section 1.18. The whole argument
of the method is that the instrument decides the image, so a named author invites
the one question the method exists to make irrelevant. Company-anonymous does not
qualify either: a company can change owners and signatories without the signature
changing, and then there is no continuity left to check.

**The signing key's UID is the same string.** Not a variant of it. The identity
then appears in two independent public places — the git history and the signature
over the manifest hash — and a reader can match one against the other. Two
spellings are two identities, and continuity is the entire claim.

**Measured 2026-11-25, and the measurement is why this section is not a
formality:**

    archive@600states.com  137 commits  2026-09-07 .. 2026-11-25
    noreply@600states.com   48 commits  2026-11-06 .. 2026-11-11

The name is identical across all 185 commits. The address was two and was
corrected on 2026-11-11, the same day as the history rewrite above. So this is
one identity plus a closed episode, not two live ones — but any public sentence
about "the same hand, every day" states both halves. A sentence that mentions
only the current address is the same shape as a claim about a gate that does not
run.

Nothing here is enforced by a gate yet. The gate belongs with the signature: one
test reading that the key's UID, the string in `PARAMETER_REGISTER` 1.18 and
HEAD's author field are the same string, written by whoever did not build the
signing step.

The signature itself exists from 2026-11-25. `src/sign.py` signs the frozen
manifest's sha256 with minisign and writes that identity string as the
signature's trusted comment; `gates.gate_signerat_manifest` refuses to publish a
day whose record does not carry a verified one. What is still missing is the
test above — the one that reads all three strings and compares them. A signature
that spells the identity one way while the history spells it another is exactly
what that test exists to catch, and nothing in the signing step can catch it.

## Reference environment — binding from 2026-11-13

The instrument runs in the container described in `deploy/`. That container is
the reference environment: Python is pinned there, by digest, and nowhere else.
Per 2026-11-13 it is Python 3.13.18 on Debian trixie; `deploy/Dockerfile` is
the authority for the exact image.

The Windows venv is a development copy and follows the container, never the
other way round. Same minor version is required; a patch-level difference is
expected and is not a defect. When the two disagree on a result, the container
is right and the venv is what gets fixed. When the reference version changes,
it changes in `deploy/Dockerfile` first, on purpose, in its own commit, and the
venv is brought after it.

## Tests — binding from 2026-11-05

Dependencies live in a virtual environment inside the repository, with locked
versions in `requirements.txt`. The daily run goes on for years on one machine,
and a global install can be changed by any other installation without anyone
noticing.

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m pytest -q

A clone without the data archive must skip, never crash, because the README
promises an outside reader it can. That rule stands.

Test counts are not written here. A count in prose is a value kept in two
places, and the second copy goes stale the day a test is added; the suite is
the authority for how many tests there are.

~~**Known deviation, 2026-11-13:**~~ Resolved 2026-11-20. The suite was run in
a fresh clone with `STATES_DATA` unset: 36 tests failed instead of skipping.
Every one of them failed on the same two lines, and neither is what those tests
are about — `classify.validate()` reads the decimal requirement from the frozen
spec on every call, and the delivery path hashes the frozen prompt to give a job
its identity. Both are now pinned in `tests/conftest.py`, in every environment,
so the suite answers the same in both places; a value pinned only on the machine
without the archive would make the suite prove one thing here and another there.
That the pinned decimal is the spec's own is a test of its own, and that one
skips without the archive.

Five tests needed the archive to mean anything — the instrument gate, and the
calibration gate derived from the spec's own fields — and they skip with
`kraver_arkiv` rather than being watered down to assert something else against a
fabricated spec.

`requirements.txt` is a lock file, and that was verified rather than assumed on
2026-11-05: a second environment built from it in an empty venv froze to an
identical list, 23 packages, no differences, and ran the suite to the same
result as the primary environment. Installing
it against an environment that already satisfies it proves only that the
conditions hold, not that a restoration reproduces the instrument. Whoever
restores this in a year has the file and nothing else. A rule that cannot stop a run is not a rule: gates
live in `src/gates.py` and raise.
