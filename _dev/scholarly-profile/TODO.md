# TODO

Working list, driven top to bottom. Items move to DONE with the commit that
closed them. Epic-level scope lives in `_dev/epics/`; this is the queue.

## NOW

- [ ] **R1. Reconcile the publications-page SECTION FILTER.** `install-site`
  is `--dry-run` because installing makes the website's own page generator
  drop ~20 records its filter excludes (OBL-PUBS-001 reports them as "in the
  record but not on the page"). The records and the staged artifact are
  correct; which sections the page shows is a website decision. Drop the flag
  once settled. **This is the last step between the records and the live
  website.**
- [ ] **R2. `build_publications.py` is a one-time migration that must not be
  re-run** -- its own docstring says so, and running it rewrites
  `data/publications.yaml` from a stale `data/cv-extract.json`, reverting the
  SSOT output. It cost four reverts in one session. Delete it in Phase 8, or
  make it refuse to run without `--i-know-this-is-a-migration`.
- [ ] **T1. Typing pass.** pyright wired, basic mode, 89 errors / 13 warnings
  over 26 files: 35 `reportMissingParameterType`, 21
  `reportOptionalMemberAccess`, 14 `reportArgumentType`, 11
  `reportUnusedImport`, 11 `reportAttributeAccessIssue`, 5
  `reportMissingImports`. Drive to 0 at basic, then type the record model
  (M3), then strict.

## NEXT — the SSOT work the user has scoped

- [ ] **S1. CV grant sections from records.** Phase 5 remainder. 27 grant
  records exist. Watch the `\ifAnnualReview` triple-render and the
  `IG-`/`G-`/`GK-` positional numbering.
- [ ] **S2. Website service from records.** User: auto-generable.
- [ ] **S3. Website awards from records.** User: auto-generable.
- [ ] **S4. Website theses from records.** User: auto-generable. Must carry
  the `advisee` vs `committee` distinction — a committee student's thesis was
  presented as an advisee's once already.
- [ ] **S5. Website people from records.** User: can be SSOT'd. 299 roster
  entries.
- [ ] **S6. Teaching stays authored prose.** User's call — natural prose, not
  a record view. Close the item by documenting the decision, not by building.

## THEN — MAGE (sibling Epic `scholarly-profile-mage-261221`)

- [x] M1. Identity model pinned — `test_identity.py`, 35 tests, four
  injections verified to fire.
- [ ] **M2. Finish `test_records.py`** — green, after D1 closes.
- [ ] **M3. Types.** `TypedDict` per record type; `mypy` with
  `disallow_untyped_defs`; `schema/*.md` generated from the types.
- [ ] **M4. Layer lints.** No `ingest/` → `migrate/`/`export/` import; no
  fuzzy matcher in `ingest/`; every exporter writes a GENERATED banner;
  every `build.py` stage resolves to a module.
- [ ] **M5. Gate injection tests.** One fixture per leak shape for the taint
  check, which once passed a tree containing a deliberate leak.
- [ ] **M6. CV parser fixtures.** The year-vs-tag disambiguation that has now
  broken twice.
- [ ] **M7. Generate the README diagram from the layer model.**

## LATER

- [ ] L1. 13 packet entries short a venue acronym or arXiv id; four reports
  with no URL (`solarin2026reproducibility`, `kalu2026longitudinal`,
  `chou2026separate`, `ravi2025improving`).
- [ ] L2. Phase 8 decommission — delete `davis-web` and the six deprecated
  microsite repos. Last, because it deletes the fallbacks.
- [ ] L3. Four gift grants (Google, Intel, OpenAI, Socket) carry no dates in
  any source. Data task.
- [ ] L4. `FSE-Artifact`/`FSE-Artifacts` collapse; 21 venues absent from the
  Purdue sheet (covered by the `davis` fallback scheme).

## DONE

- [x] **D1–D5, the shipped-CV defects.** Found by the first run of
  `test_records.py`, fixed, and re-pushed to Overleaf as `ae4bd51`:
  duplicate patent (join on patent number, not title); 71 of 81 venue
  acronyms restored (`venue_short` carried onto records — NOT derived from
  the registry, which would invent 35 the author never wrote); 6 CERIAS
  posters restored; `migrate/publications.py` and `export/cv_tex.py` added
  to `build.py` STAGES; the publication migration now deletes records it no
  longer produces and names them; the render gate now compiles the
  `\ifAnnualReview` branch too. Verified: 26 pages both, CERIAS 6 both,
  per-entry year slot differs on exactly 3 entries, all intended.
- [x] **R3. The exporters' feedback loop.** Every read of the website data
  is pinned to `profiles/davisjam/_site-reference/`; `SITE_DATA` is
  write-only. Two installs had reported 8 then 126 entry-level changes, and
  lost all three `omit_from_page` flags, re-publishing two deliberately
  hidden works. Idempotence verified: a second install is a clean no-op.
- [x] **R4. Editorial omissions keyed by record key**, not positional site id,
  in `omit-from-page.yaml` with a reason per entry.
- [x] **R5. Section-blind title join** for the preprint-becomes-paper case --
  R-16 (report) on the site is C-1 (conference) in the CV the day it is
  accepted.
- [x] **R6. Architecture lints** -- 1024 tests. Every migrate/export script
  must be a `build.py` stage; no ingest fuzzy-matching without a justified
  marker; exporters stamp output; gates exit non-zero; no exporter reads what
  it writes. Injection-verified.
- [x] **M1/M2. Test suite exists** — 958 passing, 1 skipped. Identity model
  pinned with property tests; four injections verified to fire; records
  validated against the live tree.
- [x] Three ICSE'27 acceptances + Danny Lugo's NPS abstract → news + pubs.
- [x] SSOT pipeline built; website publications + funding generated.
- [x] CV publication blocks generated; pushed to Overleaf (but see D1, D2).
- [x] Packet BibTeX generated, closing a 25-entry drift.
- [x] README with mermaid architecture; `setup.py`.
- [x] Retracted the false ISSTA'27 finding — it was in the CV all along.
