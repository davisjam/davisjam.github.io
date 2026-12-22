# TODO

Working list, driven top to bottom. Items move to DONE with the commit that
closed them. Epic-level scope lives in `_dev/epics/`; this is the queue.

## NOW — driving top to bottom

- [ ] **R1b. Drop `--dry-run` from install-site.** Every record joins (146, 0
  site-only); regenerate the page from the installed data and confirm
  OBL-PUBS-001 passes with the current record set. Earlier failures came from
  the data and the page describing different generations, not the section
  filter.
- [ ] **S2-S5. Migrate service, awards, theses, people** to the website from
  records. Teaching stays authored prose (user's call).
- [ ] **M3. Drive the pyright ceiling to 0.** 1210 now, all of it `Any`
  reaching field access. `_schema.py` has the shapes; the work is adopting
  them call site by call site. The ratchet makes every step permanent.
- [ ] **R2. `build_publications.py` must refuse to run** — a one-time
  migration whose re-run reverts the SSOT output; it cost four reverts.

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

- [x] **EMSE J-1 settled.** User supplied the bib 261222: online-first 07
  August 2026, **volume 32 article 20 (2027)**. Both earlier values were right
  about different things -- the `'26` tag was the online-first year, the 2027
  field the volume year -- and the CV dates by VOLUME (its sibling at volume
  31 is 2026). Synced to 2027 per the user; tag now bare `EMSE` like its seven
  siblings, locator `32(20)`. The migration's tag-split moved AFTER
  corrections, because splitting first judged the pre-correction value and
  reported a resolved disagreement as unresolved.
- [x] **Promotion policy enforced** (`test_promotion_policy.py`, 5 checks,
  injection-verified) rather than listed as one `retired_site_ids` entry.
- [x] **Strict pyright rig**: typed `_schema.py` with NewType join primitives
  and TypedDict records, a ratchet that only falls, and FATAL pre-commit +
  pre-push hooks installed through the repo's own tracked mechanism.

- [x] **Identity resolution completed.** 146 records, **0 site-only**, every
  work joined. Required four fixes, each found by the one before it: the
  site-only filter was keyed by (title, section) so a work that MOVED sections
  slipped through; `canonical_title` had to become a per-pair human ruling
  because the merge took the site's spelling three times over confirmed CV
  titles; its DEFAULT then silently reverted J-1 to the preprint title; and
  the alias lookup matched by title alone where three site rows share
  "Model-Based Agentic Software Engineering" -- the book under its former
  name, its tech report, and the workshop paper -- so it now honours the
  `site_id` the pair already records.

- [x] **V1/V2. Venue tags derive their year.** `\VenueTag[track]{year}{ACRONYM}`;
  109 tags converted, pushed as `256f0e8`. Found and fixed three further
  defects while verifying it: ordering sorted on the positional id the
  exporter reassigns (so the CV reshuffled every cycle), the page-count guard
  was not idempotent and was rewriting AUTHORED macros, and `venue_display`
  held the website's wording where the CV read it. Regeneration is now a
  FIXPOINT -- feeding the output back in reproduces it byte-for-byte, and the
  record count holds at 146 where it had grown 145 -> 152.
- [x] **Duplicate works resolved.** Seven site-only records were duplicates of
  CV entries under variant titles; four merged via confirmed aliases, and
  aliases gained `canonical_title` because the merge cannot infer which
  spelling is right. Pinned: at most one site-only record, and every alias
  confirmed with evidence.
- [x] **T1 partial. pyright wired and drained 89 -> 55 errors** (13 -> 4
  warnings): unused imports removed, `extraPaths` declared for the bare-name
  imports, test parameters annotated.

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
