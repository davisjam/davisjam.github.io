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
- [ ] **R1b. `install-site` is BLOCKED -- installing today would REVERT this
  morning's acceptances.** Measured 261222, field by field, against the live
  data. Six entries differ; four are regressions and two are losses:

      J-1   venue  EMSE                      -> arXiv
      J-2   venue  EMSE                      -> arXiv
      R-16  venue  Proceedings of ICSE-SEET  -> "Technical report"
      R-3   title  Ambiguous Metadata...     -> Reproducibility is Not Enough...
            type   conference                -> report
            year   2027                      -> 2026
            venue  Proceedings of ICSE       -> arxiv.org/pdf/2608.18180
      W-23  LOSES  doi 10.1109/ASP-DAC... and page_range 532--537
      C-17  LOSES  pages: 22

  **Cause, and it is my design error.** The RECORDS are correct -- R-16 holds
  `venue_display: Proceedings of the 49th IEEE/ACM ICSE...`, J-1 and J-2 hold
  EMSE -- which is why the CV renders right. The site exporter reads
  `venue_display_site`, a field I added 261222 to stop the website's wording
  overwriting the CV's. It is populated from the PINNED REFERENCE, and I
  pinned that to davis-web `3c00b79`, which PREDATES the ICSE'27 acceptances.
  So the CV-facing field is current and the web-facing field is frozen at a
  moment before three papers were accepted. Pinning fixed the feedback loop
  and created this.

  Two fixes, separable:
  (a) STRANGLER-FIG STEP: re-pin the reference to a commit that includes the
      261222 corrections.
  (b) THE REAL FIX: the site exporter should prefer `venue_display` when
      `venue_display_site` disagrees AND the record's type says the work has
      been accepted. A frozen reference should never outrank a record.

  Blocked on neither -- both are mine to do -- but (b) changes what the
  website says, so it wants the author's eye.

- [ ] **R-3 identity question for the author.** Is "Reproducibility is Not
  Enough: Artifact Verifiability in Decentralized-Build Package Ecosystems"
  the EARLIER title of "Ambiguous Metadata and Uncommitted Changes: A Study of
  Artifact Verifiability in Four Ecosystems"? The record is the preprint
  (`type: report`, 2026) and the live site has the accepted version (ICSE'27).
  If one work, it needs a title-aliases entry; if two, the CV carries both and
  the website carries one.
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
