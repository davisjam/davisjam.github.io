# TODO

Working list, driven top to bottom. Items move to DONE with the commit that
closed them. Epic-level scope lives in `_dev/epics/`; this is the queue.

Reconciled 261222 against measured state — it had drifted: three MAGE items
were listed open while done, and the pyright count still read 1210. That is
the doc-vs-reality drift this project exists to remove, sitting in the
project's own queue file.

## NOW

- [ ] **T1. The three external money totals.** Internal ($234,431) and gifts
  ($16,478) reconcile EXACTLY from the records, so the arithmetic is proven.
  The three external constants do not. `export/cv_tex.py` now computes all five
  and prints them beside the constants with a per-grant breakdown, writing
  none. Needs the CV's own definition applied -- "awards TO PURDUE on which I
  was PI or Co-PI" -- against a per-grant table a human can check. Four of my
  own attempts at this were wrong; it wants the breakdown, not another guess.
- [x] **R1b. `install-site` is UNBLOCKED and the site is republished.** Both
  fixes landed 261222. (a) the reference pin was re-pinned surgically -- four
  rows, J-1/J-2/R-16/R-3; the 3722-line churn in that file is YAML
  re-serialisation, not content. (b) the real fix: a preprint venue no longer
  survives contact with an accepted record, because the record's TYPE is the
  authority. The installed delta came to four intentional changes: R-1 removed,
  J-9 gains the Journal-First note, and G-2/G-10 go from "PI" to "Purdue PI".

  Of the six entries that differed, five are resolved and one was never what it
  looked like:

      J-1 J-2 R-16  fixed by the pin repair plus the accepted-record rule
      W-23          doi and page_range were a field the CV never carried, so
                    regenerating DELETED published metadata. Ruled into
                    title-corrections; its title was also missing a trailing
                    "s" ("Neural Network" for the published "Networks")
      C-17          NOT a lost `pages: 22`. The pinned reference disagreed with
                    the live website about which of two ISSTA'25 entries owns
                    this id, so the export would have swapped the published
                    paper for a metadata-less stub. Pin repaired to what the
                    site actually publishes; see the duplicate below

- [x] **R-3 identity question -- ANSWERED by the author 261222.** One work.
  "Reproducibility is Not Enough" is the submission title of what ICSE'27
  accepted as "Ambiguous Metadata and Uncommitted Changes". The report is
  retired via `retired_cv_records` and its arXiv id 2608.18180 moved to the
  accepted entry. Retirement is DECLARED rather than performed by deletion,
  because the CV's blocks are generated from records ingested from the CV --
  a hand deletion is undone by the next run.

- [x] **ISSTA'25 duplicate -- RULED 261222.** One work, published as "Finding
  709 Defects in 258 Projects: An Experience Report on Applying CodeQL to
  Open-Source Embedded Software (Experience Paper)"; only the published title
  is listed. The stub (no pages, no acceptance figures, no identifiers) is
  retired via `retired_cv_records` naming the published entry as its
  successor. The CV loses one line; the website does not change, because the
  stub never had a site id.

  `resolution: same-work` was added to the closed set, and it is the only
  resolution that makes a further checkable claim -- that a retirement exists
  for every key but one, each naming the survivor. Declaring the verdict
  without performing the retirement would leave the CV listing the work twice
  under an overlay asserting the question was settled, which is how an
  allowlist rots.

  **Mechanism finding while applying it.** A declared retirement is
  load-bearing for exactly ONE regeneration cycle. It keeps the work out of
  the CV export, the CV ships without it, and because records are ingested
  FROM the CV the record file is then DELETED -- so from that point the
  retirement covers nothing. The first version of the check called that a
  stale key and failed on the solarin retirement one commit after it worked.
  "Covers nothing" is the intended end state and cannot be the failure; the
  failure is a key that never named anything, which looks identical from the
  live tree. Git separates them exactly -- a real key has a record file in
  history, a typo has none -- so the check now consults the archive. Verified
  by injecting a one-letter typo and confirming it fires.

- [ ] **The published CV PDF has no freshness check.** It was a month stale
  (27 November) and nothing caught it; OBL-RECORD-004 only fired because the
  R- count happened to diverge, and that equality was itself wrong (the site
  carries a subset, so it now tests for a shortfall). Matching record titles
  against the PDF text was tried and REJECTED: LaTeX typography and layout
  hyphenation gave 17 false misses against a PDF rendered from the current
  source. A sound check probably compares the PDF against the CV repo's HEAD
  rather than its contents.

- [ ] **CV remainder.** Phase 5 named publications, grants, students AND
  service. Publications and grants are generated; **students and service are
  still hand-maintained.**
- [ ] **Website remainder.** service, awards, theses, people -- all
  auto-generable per the author. Teaching stays authored prose (his call).
- [ ] **DoD 8.** Fresh clone -> `python3 setup.py` -> green. Never run from a
  pristine checkout. The only MAGE criterion still open.
- [ ] **Epic defects.** DoD criterion 2 and Phase 3 both name `mypy`; this
  project has never used it (pyright strict + ratchet). C-9 pins a test COUNT
  ("1013 passed"), which goes stale every dispatch -- should say green or name
  a floor.
- [ ] **R2. `build_publications.py` must refuse to run** -- a one-time
  migration whose re-run reverts the SSOT output. It cost four reverts.

## MAGE -- 7 of 8 DoD criteria (`scholarly-profile-mage-261221`)

- [x] **DoD 1-3.** Suite green; **strict pyright at 0** from 1210, across 12
  dispatches in four waves, audited on the DIFF not the count; 14
  revert-verified regression tests.
- [x] **DoD 4.** `tests/test_gates.py`, 45 tests, a fixture per LEAK SHAPE.
  Removing `re.S` now fails the taint test by name -- the defect that once let
  the gate PASS a tree containing a deliberate leak.
- [x] **DoD 5.** 16 `schema/*.md` GENERATED from `_schema.py`, staleness-checked
  both ways. Replaced a FOURTH hand-maintained copy of the record model.
- [x] **DoD 6.** README data-flow diagram generated from the pipeline model --
  which DoD 6 had silently presupposed and nothing had built.
- [x] **DoD 7.** `typecheck` and `tests` are build stages; 20 total. A build
  cannot pass while the suite is red. **It caught its author twice.**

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

- [x] **CV grant sections generated** (Phase 5's unbuilt half). 96 live call
  sites -> 27, one per record, across [G-N] 23, [IG-N] 3, [GK-N] 1. Sloan mode
  and both `\iffalse` blocks deleted -- none of it rendered. Render gate: TEXT
  IDENTICAL, ALL 26 PAGES PIXEL-IDENTICAL in both branches. 111 lines removed,
  nothing moved. **Shipped to Overleaf 674d054.**
- [x] **Grant ingest year bug.** `clean()` glued `\AnnualReviewHighlight`'s two
  arguments into "20232023", which no four-digit-year regex matches; four
  grants lost `start_year`, and the multi-year ones were right only by luck.
  Fixed by `cv_source.highlight_display()`. **Retired a ceiling I wrote that
  was hiding it** -- see L3.
- [x] **VIP Fall 2026.** Five teams captured, four published; `publish` field
  added so withholding keeps the roster and is REPORTED on every run. Card
  grid fixed (`auto-fit` -> `auto-fill`, three across, roster no longer gold
  link-coloured). Intro copyedited 107 -> 56 words.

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
