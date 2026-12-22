# TODO

Working list, driven top to bottom. Items move to DONE with the commit that
closed them. Epic-level scope lives in `_dev/epics/`; this is the queue.

Reconciled 261222 against measured state — it had drifted: three MAGE items
were listed open while done, and the pyright count still read 1210. That is
the doc-vs-reality drift this project exists to remove, sitting in the
project's own queue file.

## NOW — one step from the live website

- [ ] **R1b. Drop `--dry-run` from `install-site`.** Every record now joins
  (146 records, 0 site-only) and the only unrepresented row is R-1, retired on
  purpose. What remains: install, regenerate the publications page from the
  installed data, and confirm OBL-PUBS-001 passes with the CURRENT record set.
  Earlier failures came from the data and the page describing different
  generations, not from the section filter. **This is the last step between
  the records and the published site.**
- [ ] **R2. `build_publications.py` must refuse to run.** A one-time migration
  whose docstring says so; re-running it rewrites `data/publications.yaml`
  from a stale `cv-extract.json` and reverts the SSOT output. It cost four
  reverts in one session. Delete it in Phase 8 or gate it behind an explicit
  flag.

## NEXT — the SSOT work the user has scoped

- [ ] **S1. CV grant sections from records.** Phase 5's remainder: it always
  specified GENERATED blocks for publications, grants, students AND service,
  and only publications were built. The 27 grant records exist and the ingest
  side is done. Watch the `\ifAnnualReview` triple-render and the
  `IG-`/`G-`/`GK-` positional numbering.
- [ ] **S2. Website service from records.** User: auto-generable.
- [ ] **S3. Website awards from records.** User: auto-generable.
- [ ] **S4. Website theses from records.** User: auto-generable. Must carry
  `advisee` vs `committee` — losing it once put another advisor's student's
  thesis on the publications page. `load_activity` now reads those records, so
  the Literal is finally checked.
- [ ] **S5. Website people from records.** User: can be SSOT'd. 308 roster
  entries.
- [x] **S6. Teaching stays authored prose.** User's call — natural prose, not
  a record view. Closed as a decision, not a build.

## MAGE — 4 of 8 DoD criteria met (`scholarly-profile-mage-261221`)

- [x] **DoD 1. pytest green from the root** — 1014 passed, 2 skipped.
- [x] **DoD 2. Type check clean at STRICT** — pyright 0 errors, from 1210.
  `tools/typecheck.py` is now an ordinary fail-on-any gate, fatal in
  pre-commit and pre-push.
- [x] **DoD 3. A test per §1 defect** — 14 REGRESSION-marked tests across 5
  files, each injection-verified against the defect it names.
- [ ] **DoD 4. Every gate injection-tested — PARTIAL.** Coverage and privacy
  verified firing by hand; the two RENDER gates were never exercised
  end-to-end, and nothing pins any of it in a test file. Needs
  `tests/test_gates.py` with a fixture per leak shape.
- [ ] **DoD 5. `schema/*.md` generated from the types.** NOT BEGUN — still one
  hand-written markdown file with no provenance banner, so it can drift from
  `_schema.py` silently. Codegen + a staleness check.
- [ ] **DoD 6. README architecture diagram generated from the layer model.**
  NOT BEGUN — still hand-drawn mermaid, so it can describe a structure the
  code no longer has.
- [ ] **DoD 7. Typecheck + tests as `build.py` stages.** NOT BEGUN — they run
  in the git hooks only, so a build can pass while the suite is red.
- [ ] **DoD 8. Fresh clone -> `setup.py` -> green.** UNVERIFIED. `setup.py`
  exists; nobody has run it from a clean checkout.

## LATER

- [ ] L1. 13 packet entries short a venue acronym or arXiv id; four reports
  with no URL (`solarin2026reproducibility`, `kalu2026longitudinal`,
  `chou2026separate`, `ravi2025improving`).
- [ ] L2. Phase 8 decommission — delete `davis-web` and the six deprecated
  microsite repos. Last, because it deletes the fallbacks.
- [ ] L3. **CORRECTED 261222 -- this was my error, not missing data.** I
  recorded the Google/Intel/OpenAI/Socket grants as carrying "no dates in any
  source". The CV carries all four, as
  `\AnnualReviewHighlight{2023}{2023}` and friends; `ingest/grants.py` DROPS
  them, so the records arrive undated and `test_records_carry_a_date` holds a
  ceiling of 4 that is covering a parser bug rather than a data gap. Fix the
  ingest, then lower the ceiling to 0. Found by the S1 grant dispatch.
- [ ] L4. `FSE-Artifact`/`FSE-Artifacts` collapse; 21 venues absent from the
  Purdue sheet (covered by the `davis` fallback scheme).
- [ ] L5. `reconcile.py`'s row order is non-deterministic across processes
  (set iteration) — PRE-EXISTING, found by G7b. Byte-identity of its output
  needs `PYTHONHASHSEED=0`. Worth making deterministic before anyone diffs it.
- [ ] L6. R-1 and W-37 are one work (same arXiv id). Collapsing them into one
  record with the report as an `eprint` would retire the `retired_site_ids`
  entry entirely.
- [ ] L7. A recovery section for the README: restoring records after a bad
  regeneration, re-pointing the exporters' reference, recovering the CV source
  when a generated artifact overwrote it. All three were done by hand this
  session and a fresh session would re-derive them.

## DONE

- [x] **Strict typing driven to ZERO** across 12 dispatches in four waves,
  audited on the DIFF rather than the count — the design pass measured that
  crude widening clears 630 of 1210 while typing nothing. 16 `Any` survive in
  ~18k lines, each at a §2-named surface or a C-4 copy-loop source, each
  citing its reason. Found on the way: a grants-through-the-publication-loader
  bug, a NameError in the privacy gate, two silent `"other"` fallbacks, a dead
  provenance flag, our own tiering output read back as `Any`, and 150 activity
  records nothing ever read.
- [x] **Identity resolution complete** — 146 records, 0 site-only, every work
  joined. Four fixes, each found by the one before it.
- [x] **Venue tags derive their year** (`\VenueTag`); regeneration is a
  byte-for-byte FIXPOINT and the record count holds at 146.
- [x] **Promotion policy enforced**, not listed — 5 checks, injection-verified.
- [x] **EMSE J-1 settled** from the user's bib: volume 32, article 20, synced
  to the 2027 volume year.
- [x] D1-D5, the shipped-CV defects: duplicate patent, 71 venue acronyms, six
  CERIAS posters, and the root cause — two transforms that were never
  `build.py` stages.
- [x] Three ICSE'27 acceptances + Danny Lugo's NPS abstract -> news + pubs.
- [x] Website publications + funding generated; packet bib closing a 25-entry
  drift; CV pushed to Overleaf.
- [x] README with mermaid architecture; `setup.py`.
