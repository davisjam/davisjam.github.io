# scholarly-profile-mage-261221 — explicit engineering models, statically enforced

**Status:** active — founding design (Phase 1) written 261221; no phase landed
**Dispatch posture:** dispatch-ready
**Owner:** James C. Davis
**Created:** 261221
**Sibling:** `scholarly-profile-ssot-261221` builds the pipeline; this Epic
makes its structure checkable by a machine rather than by reading it.

---

## §1 Rationale — why this is a separate Epic

The SSOT pipeline works and its outputs are live. It has **zero tests** and
**no static enforcement of its own architecture**. The neighbouring
tenure-packet generator — the same author, the same problem domain, a direct
dependency of this project — carries **92 test files, 1040 test functions**,
`mypy` with `disallow_untyped_defs`, and seventeen `test_*_lint.py` files that
enforce structural rules the type system cannot express.

That gap is not a stylistic difference, because of what this code does: it
**rewrites a CV and a publication list**. Nearly every defect found while
building it had one shape — a clean run that silently produced wrong output:

| defect | what the run reported | what was true |
|---|---|---|
| `venue_short` took the whole macro argument | success | 57 of 88 venue keys corrupted |
| fixing it regressed the year parse | success | year coverage 129 → 103 |
| site-only records keyed with an empty author list | success | `anon2026identity` keys joining nothing |
| "shorter title wins" | success | the stale title beat the published one |
| `\#` never unescaped | success | zero grant award numbers |
| taint regex missing `re.S` | **gate PASSED** | tree contained a deliberate leak |
| a regex over a multi-value service field | a specific, confident finding | the finding was false |

Every one was caught by a human reading output, and several only after being
published. The coverage floors catch *volume* loss; nothing catches a
*transformation* that is wrong but plausible. That is what unit and property
tests are for, and there are none.

The last row is the reason this Epic exists rather than a "write some tests"
task: the failure was in the *checker*. A gate nobody tests is a claim, not a
control.

### MAGE — what the term means here

**M**odel-based **AG**entic **E**ngineering: the engineering models of the
system are **explicit artifacts**, not implications of the code, and the models
are **enforced mechanically** rather than honoured by convention. Four models
are already real in this codebase and currently live only in prose:

1. **The layer model** — `ingest → migrate → export → gate`, with the rule
   that *ingest never matches* (faithful transcription; identity decided later,
   explicitly, with a human confirming). Today an ingest module could import a
   matcher and nothing would object.
2. **The record model** — what a publication, grant, person, venue, talk is.
   `schema/publication.md` is **markdown**. The code passes `dict[str, Any]`,
   so a typo in a field name is a silent `None`, not an error.
3. **The identity model** — `norm_title`, `slug`, `content_word`, `compose`.
   One definition each, after three copies drifted. The key is the packet's
   join to its page cache and corresponding-author map, so key instability is
   a silent join failure. Nothing pins the key function's behaviour.
4. **The confidentiality model** — public/private per record type, named
   tiering schemes, taint. Enforced by one gate that was wrong three times.

The claim of this Epic is that each of these should be a typed, queryable
artifact with a checker, and that this is worth doing *here* — on a personal
scholarly profile — precisely because it is small enough to do completely and
the outputs are externally visible, so being wrong is embarrassing rather than
catastrophic. It is the author's own research thesis applied to the author's
own CV.

---

## §2 Phases

**Phase 1 — this document.** The four models named, the enforcement rung chosen
for each, the test strategy fixed. No code.

**Phase 1b — independent review.** A fresh agent re-derives the models from the
code, checks whether each proposed enforcement rung is the highest *affordable*
one, and rules on the §G forks. Reviewer wins conflicts.

**Phase 2 — the identity model, pinned.** Unit + property tests for
`_titles.py` and `_keys.py` before anything else, because every other stage
joins through them:
- `norm_title` idempotence; NFC/NFD equivalence (the site stores decomposed,
  the extractor emits composed — this bit once); accent, dash and quote
  normalisation.
- `slug` is filename-safe for every input, including non-ASCII and empty.
- `compose` is **stable**: a property test asserting the key is unchanged by
  input variations that should not matter (case, surrounding whitespace,
  Unicode form) and *changed* by ones that should (different year, different
  first content word).
- A regression test per key-shaped bug above, named for it.

**Phase 3 — the record model, typed.** Replace `dict[str, Any]` with typed
records; `schema/*.md` becomes generated *from* the types, so the doc cannot
drift from the code (rung: CODEGEN).
- `TypedDict` or dataclass per record type, `total=False` where fields are
  genuinely optional (journal issue number is optional *by design* — the
  journal may not supply one).
- `mypy` with `disallow_untyped_defs` on `generator/`, matching the packet's
  settings, wired into `build.py` as a stage so it runs on every build.
- A test asserting every `profiles/**/*.yaml` record validates against its
  type — which is also the check that a hand-edited record cannot silently
  introduce a field no exporter reads.

**Phase 4 — the layer model, enforced.** Lint tests in the packet's
`test_*_lint.py` idiom:
- no `ingest/` module imports from `migrate/` or `export/`;
- no `ingest/` module imports a fuzzy matcher (`difflib`, `rapidfuzz`,
  `Levenshtein`) — *ingest never matches*, made mechanical;
- every `export/` module writes a GENERATED banner naming its emitter
  (the convention exists; nothing enforces it);
- every stage named in `build.py` resolves to a module that exists;
- every record directory under `profiles/` has a corresponding type.

**Phase 5 — the gates, injection-tested.** Each of the four gates gets a test
that **seeds the defect it exists to catch and asserts the gate fails**. This
was done by hand once per gate and found all four wrong; it should be a test,
not a memory. Specifically the taint check, which passed a tree containing a
deliberate leak, gets a fixture tree per leak shape.

**Phase 6 — the extraction, fixture-pinned.** The CV macro parser is the
largest untested surface and the one that regressed twice. Golden-fixture
tests over a trimmed `.tex`: brace matching, comment stripping, the
`SIGNATURES` table, and the year-versus-tag disambiguation (`{ICSE'22}` bare
versus `{2026}{CCS'26}`), which is the exact line that broke both times.

**Phase 7 — a published model view.** The four models rendered as a page a
human can read and an agent can query — the architecture diagram generated
from the layer model rather than hand-drawn in the README, so it cannot
describe a structure the code no longer has.

---

## §3 Enforcement rungs — what holds each model

Chosen per model, highest affordable rung first (UNIFY > CODEGEN > CONTROL >
comment). A comment is never the answer.

| model | rung | mechanism |
|---|---|---|
| identity | CONTROL | property + regression tests; one definition already unified |
| record | CODEGEN | types are the source; `schema/*.md` generated from them |
| layer | CONTROL | import lints in the packet's `test_*_lint.py` idiom |
| confidentiality | CONTROL | gate + per-leak-shape injection fixtures |
| architecture doc | CODEGEN | README diagram generated from the layer model |

`mypy` sits under all of them: it is the only rung that fires in the editor,
before a run exists to be wrong.

---

## §4 Definition of done

1. `python3 -m pytest` runs from the project root and is green.
2. `mypy` clean on `generator/` with `disallow_untyped_defs`.
3. Every defect in the §1 table has a test named for it that fails if the fix
   is reverted — verified by actually reverting each one.
4. Every gate has an injection test; seeding the defect fails the gate.
5. `schema/*.md` is generated, carries a provenance banner, and a check fails
   if it is stale relative to the types.
6. The README's architecture diagram is generated from the layer model.
7. `build.py` runs the type check and the test suite as stages, so a build
   cannot pass while the suite is red.
8. A fresh clone can run `python3 setup.py && python3 -m pytest` and get green
   without network access beyond the declared packages.

---

## §G Open questions for ratification

**G-1 — how far do the types go?** `TypedDict` is the cheap option: it
validates shape, needs no constructor changes, and the YAML loads straight
into it. Dataclasses are stronger — real constructors, defaults, `__post_init__`
validation — but every `yaml.safe_load` site becomes a conversion, and the
exporters currently pass dicts straight through to generators that expect
dicts. **Proposal: `TypedDict` now**, dataclasses only for the record types
that actually carry invariants worth a constructor (publication, venue).
*Recommendation only — the reviewer rules.*

**G-2 — does the test suite gate the build, or run beside it?** Making
`build.py` fail on a red suite is correct in principle and annoying in
practice: a failing test for an exporter you are not running still blocks a CV
regeneration. **Proposal: the suite is a build stage but a *non-blocking* one
for `--only <stage>` runs, and blocking for a full build.**

**G-3 — is the packet generator in scope?** It has 1040 tests already, but the
*seam* between it and this project — `packet_bib.py` emitting what it consumes
— is untested on both sides. **Proposal: the seam is in scope, the generator's
interior is not.**

**G-4 — fixture provenance.** Golden fixtures for the CV parser need a real
`.tex`. The CV is public, so this is not a confidentiality problem, but a
trimmed fixture drifts from the real document. **Proposal: trim from the real
`.tex` at a known commit, record that commit in the fixture header, and add a
check that the macro *set* in the fixture still matches the macro set in the
live CV** — the fixture may lag in content, never in vocabulary.

---

## §5 Scope note — what this Epic is not

Not a rewrite. The pipeline's behaviour is correct as far as anyone has
checked, and its outputs are published. Every phase here adds a checker or a
type to code that stays where it is. If a phase wants to restructure something
to make it checkable, that restructuring is the finding, and it belongs in the
sibling Epic — not smuggled in behind a test.

---

## §R The first test run paid for itself, and found something worse (261221)

Written as Phase 2 before any of this was known. `test_identity.py` (35 tests,
four injections verified to fire) went green immediately. `test_records.py`,
run against the LIVE records rather than fixtures, did not — and the cascade
it opened is the strongest argument this Epic could have made for itself.

### R.1 What it found, in the order the thread unwound

1. **A duplicate patent in the CV pushed to Overleaf.** US 11,023,341 B2 as
   two consecutive `\PatentEntry` lines. The CV ends its title
   "Tolerance-to-Storage-Failure(s)", the website ends it "Tolerance to
   Hardware Failures", and the migration's site-only filter joined on title
   alone, so one patent passed as two records. Fixed by joining on the patent
   NUMBER -- a globally unique identifier, where no title threshold could
   separate "same patent worded differently" from "two patents sharing a lead
   phrase".
2. **A patent with no year.** The CV carries a patent's year only inside its
   prose status string, so the record whose website counterpart failed to join
   arrived undated and keyed `davisnd...`. Fixed by deriving the year from the
   parsed grant date.
3. **71 of 81 venue acronyms missing from the pushed CV.**
   `\AnnualReviewHighlight{2026}{CCS'26}` had become `{2026}{2026}`. The
   exporter read `venue_short` off the record; records store a venue KEY and
   the acronym lives in the registry, so it found the field absent on all but
   ten and quietly fell back to the year.
4. **The render gate could not see it.** That argument is only typeset under
   `\ifAnnualReview`, which the CV sets ON then immediately OFF; the gate
   compiles the default. Text compare, pixel compare and page count were all
   identical for a CV that had lost its venue tags.
5. **And the cause of 1 and 3 both: `build.py` was missing two stages.**
   `migrate/publications.py` and `export/cv_tex.py` were never in `STAGES`.
   They had been run BY HAND all along.

### R.2 The finding behind the findings

Every "14/14 stages green" reported during this project was **true and
meaningless for publications**. The publication migration never ran, so
`site-pubs`, `packet-bib` and `coverage` all read whatever records the last
manual run left behind. The coverage floors could not detect it either: they
count the records ON DISK, so a stale tree passes every floor it has.

This is a sharper version of the §1 thesis. The controls were not merely
absent; the ones that existed **reported success over a pipeline that was not
running**. A gate whose input is stale is not a weak gate, it is a misleading
one -- it converts "nobody checked" into "checked and fine", which is strictly
worse than silence.

Two structural fixes, both beyond the original Phase plan:

- **`build.py` must contain every stage.** Phase 4's layer lint gains a check
  that every script under `generator/migrate/` and `generator/export/`
  appears in `STAGES` -- the mechanical form of "a stage run by hand is a
  stage that goes stale".
- **The migration must delete records it no longer produces.** Writing without
  clearing made `publications/public/` append-only, which is why the duplicate
  survived a fix that had in fact worked: the orphan stayed on disk and every
  count reported it as real. The activities migration already cleared; the
  publication one did not, and nothing noticed the asymmetry. Removals are now
  printed by key, because a record disappearing is either a fix landing or data
  being lost and only a human can tell which.

### R.3 Revision to the DoD

Criterion 7 said the suite should be a build stage. That is now inverted and
strengthened: **the build must be a test fixture**. A test asserts that every
migrate/export script is reachable from `STAGES`, because the failure mode here
was not a red suite being ignored -- it was a green pipeline that was not
executing the code under discussion.
