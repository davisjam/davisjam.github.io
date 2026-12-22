# Phase 6 — what the tenure packet would need from the records

A read-only analysis. No exporter is proposed here and nothing was changed in
either repository.

The packet generator lives at `/Users/davisjam/Downloads/purdue-tenure-packet-generator`.
It builds from `database/my_papers_full.bib` (120 entries), `database/non-scholar-work.yaml`
and `database/config.yaml`. Every claim below was checked against those files or
against `src/packet_builder/`; every count was measured, not estimated. Where a
measurement is an artifact of the tooling used to take it, that is said in place
rather than left for the reader to discover.

Paths in the *packet* repo are given relative to its root; paths in *this* repo
are given relative to `_dev/scholarly-profile/`.

---

## 0. How the packet consumes a publication

Worth stating first, because it determines what "a missing field" even means.

The bib is read into `list[BibEntry]`, and `BibEntry = dict[str, str]`
(`src/packet_builder/types.py:133`) — an untyped bag of raw BibTeX fields.
Two filters run before anything else:

| step | keyed on | site |
|---|---|---|
| `filter_ignored` | normalized **title** | `src/packet_builder/pipeline_helpers.py:105` |
| `filter_hidden` | BibTeX **citation key** (`ID`) | `src/packet_builder/pipeline_helpers.py:138` |
| `merge_pages_cache` | BibTeX **citation key** | `src/packet_builder/pipeline_helpers.py:62` |

Then `Compiler._build_records` (`src/packet_builder/compiler.py:508-527`) routes each
entry by *BibTeX entry type* to one of four builders:

- `is_patent_entry` — `@misc` + "patent" in `publisher` or `note` (`src/packet_builder/venue.py:73-79`)
- `is_thesis_entry` — `@phdthesis` / `@mastersthesis` (`src/packet_builder/venue.py:82-84`)
- `is_book_chapter_entry` — `@incollection` / `@inbook` (`src/packet_builder/venue.py:87-89`)
- otherwise `build_citation`

So the packet's discriminator is the BibTeX entry type plus the venue
bracket-tag — not a declared `type` field. The records' `type:` is a close but
not identical substitute; see §3.

Two things the packet **does not** consume, which is worth knowing because the
records carry them: `grep -rn "acceptance" src/` returns nothing, and `award`
appears nowhere in `builders/citations.py` or `rtf/per_record.py`. The records'
74 acceptance rates and 8 awards are CV-only facts as far as the packet is
concerned. They are not a gap in either direction.

---

## 1. Fields the packet needs per publication that the records do not carry

Measured against all 159 records in `profiles/davisjam/publications/public/`.

### 1.1 Hard blockers — no record field, and no derivation offered

| need | consumed at | records today |
|---|---|---|
| **Venue acronym as a `RANKS` key** (`ASE`, `S&P`, `FSE-IVR`) | `parse_venue` pulls `[ACRONYM'YY]` off the venue string, `src/packet_builder/venue.py:95-106`; a missing tag raises `MissingBracketTag` at `src/packet_builder/builders/citations.py:52-53` | the record has `venue:` (a registry key, e.g. `ase`) and the registry has `short: "ASE'26"`. Stripping the year suffix yields an acronym — but see §1.4, only 79 of 159 records resolve to a *ranked* acronym |
| **Venue rank** (`Rank 1`/`Rank 2`/`Rank 3`/`Workshop`/`Magazine`) | `lookup_rank`, `src/packet_builder/venue.py:109-116`; rank drives both the C.X section (`derive_section`, `src/packet_builder/builders/common.py:100-106`) and the printed tier label (`TIER_LABELS`, `src/packet_builder/config.py:274-285`) | **absent.** No `rank` or `tier` field on any record. `schema/publication.md` says this is deliberate: "a venue has assignments from several named schemes … Exporters name the scheme they consume." The packet's `RANKS` is a *fourth* scheme (66 acronyms in `database/config.yaml`), distinct from `core2026` and from the private `purdue` tiering |
| **Journal issue (`number`)** | `format_details`, `src/packet_builder/builders/common.py:79-80` — renders `volume(number)` | **0 of 159 records carry `number`.** 9 of 120 bib entries do |
| **Patent number** | `extract_patent_number(entry.get("note", ""))`, `src/packet_builder/builders/citations.py:220`, impl at `src/packet_builder/lookups.py:80` | **no structured field.** The number is embedded in free-text `patent_status`, e.g. `"IBM, U.S. patent 11,176,090 B2. Granted Nov. 16, 2021"`. `Patent.number` needs a display form and a digits-only form (`src/packet_builder/types.py:154-163`) |
| **Patent issue date** | `fetch_patent_date` with `format_bib_date(entry)` as fallback — reads `month` + `year`, `src/packet_builder/builders/common.py:118-124` | **0 records carry `month`.** The date is inside `patent_status` prose, in a form (`"Granted Nov. 16, 2021"`) that is not the ISO date `format_iso_date` expects (`src/packet_builder/builders/common.py:109-115`) |
| **Patent impact statement** | `patent_impacts` map, keyed by digits-only patent number — `src/packet_builder/compiler.py:505-507`, applied at `src/packet_builder/builders/citations.py:229` | not a publication fact at all; lives in `database/non-scholar-work.yaml` (9 entries). Stays there |
| **Thesis school** | `src/packet_builder/builders/citations.py:168` | no `school` field, and the one thesis in the bib has no record at all (§4) |
| **arXiv / figshare identifier** | `resolve_link` constructs the DOI from the ID and **raises `MissingArxivId`** when absent — `src/packet_builder/builders/common.py:137-147`, extractors at `src/packet_builder/venue.py:130-157` | no `eprint` field. Of the 19 `report` records: 12 have an arXiv `paper_url` the ID could be parsed from, 2 have a non-arXiv URL (`anon2026open`, `anon2026small`), and **5 have no `paper_url` at all** (`anon2025improving`, `chou2026separate`, `kalu2026longitudinal`, `ravi2025improving`, `solarin2026reproducibility`). The 7 non-arXiv ones would hard-fail `build_citation` today |
| **A stable per-work key** | `entry.get("ID", "")` at `src/packet_builder/builders/citations.py:62`, used for `CORRESPONDING_AUTHORS`, `publication_hide`, and the `page-cache.yaml` join (79 rows) | **no `key:` field exists on any record**, despite `schema/publication.md:13` declaring one. The filename stem is the de facto key. 96 of the 159 stems happen to equal a BibTeX key, but see §5.2 — five of those agree on key while disagreeing on title |

### 1.2 Present but semantically different

**`pages`.** The packet treats pages as a *length signal*, not a span:
`_format_pages` turns `"1--13"` into `"13 pages"`
(`src/packet_builder/builders/common.py:34-73`, with the explicit rationale "is this a
full paper, a short paper, or a poster?"). Measured shapes:

- records: 98 have `pages`; **97 are bare counts** (`"13"`), 1 is a range
- bib: 32 have `pages`; 23 are ranges, 4 bare counts, 5 malformed (`"61--pages"`, `"arXiv--2406"`)

A bare `"13"` falls through `_format_pages` unchanged, so `format_details` would
emit `", 13"` where the bib path emits `", 13 pages"`. The records hold *three
times* the page coverage, in the semantics the packet actually wants, but in a
form the current formatter does not recognise as already-a-count. This is an
exporter-side concern, not a missing field.

**`publisher` on book records.** `davis2023epilogue.yaml` carries
`publisher: '2nd edition'`. The bib entry for the same work says
`publisher={CRC Press}` and `build_book_chapter` composes the venue as
`"{booktitle} ({publisher})"` (`src/packet_builder/builders/citations.py:120-122`). The
record's `publisher` holds an edition, not a publisher. One record, but it is
the only one, so the field is 100% wrong where it is populated.

**Book vs book chapter.** `schema/publication.md:14-15` declares both `book` and
`book-chapter`; **0 records use `book-chapter`** and 5 use `book`. The packet
routes `@incollection`/`@inbook` to C.3 "Books and Chapters" and everything else
elsewhere, so the single real chapter (`davis2023epilogue`) is indistinguishable
from the four monograph/under-contract records by `type` alone.

### 1.3 Resolved at packet build time, not stored anywhere

These are *not* record gaps — flagged so an exporter does not try to supply them.
`schema/publication.md:64` already says DOIs come from "NONE of the three."

- `link` — `fetch_doi_or_url` against a sqlite cache (`src/packet_builder/lookups.py:243`);
  `database/lookup_cache.sqlite` holds 96 `doi_cache` rows, 7 `patent_cache`, 24 `cve_cache`
- page backfill — `database/page-cache.yaml`, 79 rows, 40 with a DOI, keyed by BibTeX key
- 0 of 159 records carry a `doi`; 0 of 120 bib entries do either (as `reconcile.py:7-8` records)

### 1.4 Rank derivability, measured

Joining each record's `venue:` key → `registry.yaml` `short:` → strip the
`'YY` suffix → match case-insensitively against `RANKS`:

```
registry venues               77
  short-acronym in RANKS      42
  short-acronym not in RANKS  35   (18 of which are degenerate — see §5.3)

records (n=159)
  rank-resolvable             79
  venue known but unranked    46
  no `venue` key at all       34   (8 patent, 7 poster, 7 conference,
                                    5 book, 4 report, 3 workshop)
```

So **80 of 159 records cannot be assigned a packet rank today** — 46 because the
venue's acronym is not in `RANKS`, 34 because they have no venue key. Rank is
the single highest-leverage gap in §1: it gates the tier label *and* the C.X
section assignment, so without it neither §3's codes nor the rendered citation
can be produced.

---

## 2. G / U / # / * author markers

### 2.1 What the packet does today

`format_author` (`src/packet_builder/authors.py:77-115`) appends markers in a fixed
order:

- `G` or `U` — `lookup_student_type(conn, bib_name)`, `src/packet_builder/authors.py:22-44`
- `#` — `name_matches(bib_name, ADVISORS)`, `src/packet_builder/authors.py:101`
- `*` — `is_last`, `src/packet_builder/authors.py:103-104`

`lookup_student_type` queries a per-run sqlite table seeded from
`database/config.yaml`'s `students:` block (`populate_students`,
`src/packet_builder/db.py:62-81`; `STUDENTS` at `src/packet_builder/config.py:60-63`).
The match is structural: **last name must be equal, and the bib name's initials
must be a prefix of the canonical name's initials** (docstring at
`src/packet_builder/authors.py:26-30`).

`ADVISORS` and `ME` are flat name-string lists (`src/packet_builder/config.py:58-59`);
`ME` detection is currently a no-op branch, bold-for-self having been removed
2026-07-17 (`src/packet_builder/authors.py:1-7`).

Measured, by running the packet's own `populate_students` + `lookup_student_type`
over the 120 bib entries:

```
bib author slots            678
  G marks                   111
  U marks                    51
  (distinct surnames marked)  54
# advisor marks              13
* corresponding marks       120   (one per entry)
ME detections               119
```

### 2.2 Is role + relationship enough for G vs U? **No.**

`role` is `self | mentee | collaborator` — measured over all 299 roster people:
`collaborator: 180, mentee: 118, self: 1`. `mentee` means "underlined in the
published CV"; it carries no degree level. `relationship` is `advisee | committee`
and is present on only 30 of 299 people (`advisee: 20, committee: 10`), and it
encodes *committee chair vs committee member*, not graduate vs undergraduate.

The gap is exact and measurable:

```
person keys cited by records                286   (all 286 are in the roster)
  of those, roster role == mentee           107
    have a G/U determination                 55
    have NO G/U determination                52

author slots on records                     835
  would get G/U from config.yaml's lists     217   (G 148, U 69)
  mentee slots with no G/U available          96
```

**Nothing in the records or the roster distinguishes G from U.** The 52
undetermined mentees include heavily-published advisees: `eliopoulos-nj`
(11 works), `anandayuvaraj-d` (8), `tung-c` (5), `gupte-a` (3).

### 2.3 Where the missing fact lives, and why it is missing

It lives in `database/config.yaml`, `students: G: […] / U: […]` — 23 G names and
49 U names, 72 total, 71 distinct after key normalization.

The roster ingest **already reads that block and throws the group away**:

```python
# generator/ingest/roster.py:114
for group, names in (cfg.get("students") or {}).items():
    for full in names:
        k = key_for(full)
        if k in people:
            people[k].setdefault("full_name", full)      # line 118
```

`group` is bound and never used. `generator/ingest/roster.py:23-27` states the
intent — "The graduate/undergraduate split lives only in the private overlay:
it is the packet's concern, and it is personnel detail the CV does not
disclose." **That private overlay does not exist.** `profiles/davisjam/people/`
contains only `public/`; there is no `private/` sibling (compare
`profiles/davisjam/venues/`, which does have one). So the split is currently
nowhere in this repo.

What the overlay would need, per person key: a `student_level: G | U` (or
equivalent). Joining on `key_for` today reaches 68 of the 71 config keys. The
three misses and two role disagreements are listed in §5.1 — they are a
join-quality problem, not a schema problem.

Note also that the packet's matcher and `key_for` are differently brittle rather
than one being strictly better. The packet requires
`canonical_initials.startswith(bib_initials)`, so a bib spelling with *more*
initials than the canonical name fails: config `"Nick Eliopoulos"` (canonical
`N`) does not match a bib author `"Eliopoulos, N. John"` (`NJ`). That is why the
config list carries three hand-written spelling variants of
Ricardo Calvo Méndez (`database/config.yaml:39-41`).

### 2.4 `#` for advisors — also not producible

`role: advisor` is emitted by `generator/ingest/roster.py:126-127`, but via
`people.setdefault(...)` — so if the advisor already appears as a CV co-author,
the existing entry wins and the advisor fact is dropped. Measured: **0 of 299
roster people have `role: advisor`.** Dongyoon Lee, the sole name in `ADVISORS`,
is in the roster as:

```yaml
lee-d:
  spellings: [D. Lee, Dongyoon Lee]
  role: collaborator
  works: [C-31, C-36, C-39, C-4, C-40, C-41, C-43, C-44, C-45, C-46, Ps-3, R-12, W-37, W-5]
```

The packet produces 13 `#` marks today; the records would produce 0. The fix is
in the ingest (`setdefault` → explicit merge that preserves `advisor`), not in
the record schema. Note that `advisor` and `collaborator` are not mutually
exclusive here — Lee is a co-author on 14 works *and* the doctoral advisor — so
a single-valued `role` may be the wrong shape for this fact.

### 2.5 `*` — a name collision, not a gap

The packet's `*` means **corresponding author**: the structural last author by
default, overridable per bib key via `CORRESPONDING_AUTHORS`
(`src/packet_builder/builders/citations.py:60-73`; `database/config.yaml` has exactly
one override, `herbold2022fine: "Herbold"`).

The records' `*` means something else. `equal_contribution: true` appears on 10
author slots, and `generator/export/cv_tex.py:71-72` renders it as a trailing
`*`. These are two different facts rendered with the same glyph. An exporter
that forwarded `equal_contribution` as the packet's `*` would be asserting
corresponding-authorship it has no evidence for.

So: `*` needs nothing new for the default (last author is derivable from the
record's ordered `authors`), but the one `CORRESPONDING_AUTHORS` override keys
on a BibTeX key the records do not have (§1.1, last row).

### 2.6 Name form

`lookup_student_type` and `format_author` parse `"Last, First Middle"` or
`"First Middle Last"` (`parse_name_parts`, `src/packet_builder/authors.py:50-74`).
Records carry the CV's initials-first form — `name: P.C. Amusuo` — on all 835
author slots. That parses correctly as `last="Amusuo", initials="P.C."` → `P`.
`full_name` (the `"Paschal C. Amusuo"` form) exists on only 73 of 299 roster
people, so the initials form is what an exporter would have to use. This is
adequate for the structural matcher but is worth stating because it is the
input on which §2.2's whole match rests.

---

## 3. Section codes (C.X.Y)

### 3.1 How they are derived today

Entirely at build time; **nothing is stored**. Three steps:

**(a) C.X — the section.** `derive_section(category, rank)`,
`src/packet_builder/builders/common.py:100-106`, maps the pair to a `Section`
literal; `SECTION_CODES` (`src/packet_builder/config.py:134-186`) maps that to the
string:

```
Key Works                          C.1
Journals                           C.2
Books and Chapters                 C.3
Conferences and Workshops          C.4
Other publications and products    C.5
Patents                            C.19
```

`category` comes from `classify_entry` (`src/packet_builder/venue.py:58-70`):
`journal` field → `Journals` unless the venue string contains "arxiv" or
"figshare" → `arXiv / Preprints`; `booktitle` → `Conferences and Workshops`;
`eprint` or nothing → `arXiv / Preprints`. `rank` comes from `lookup_rank`.
Magazines and preprints both land in C.5.

**(b) .Y — the position.** Publications are sorted
`key=(c.year, c.venue.lower())` — chronological ascending, then alphabetical by
venue within a year (`src/packet_builder/compiler.py:700-706`). The index is built
*after* the sort so the codes are stable (`src/packet_builder/compiler.py:730-732`).
`build_paper_index` (`src/packet_builder/rtf/publications.py:39-81`) then walks
`SECTION_ORDER`, skips `Patents`, skips CVE-ranked entries, and emits
`{section_code}.{1-based index}` keyed by **normalized title**.

**(c) C.5's extra level.** C.5 nests by subcategory —
`Magazine → C.5.1`, `Technical Reports → C.5.2`,
`Direct computing industry impacts → C.5.3` — so its entries get
`C.5.{subcat}.{within}` (`_C5_SUBCATEGORY_ORDER` / `_C5_SUBCATEGORY_IDX`,
`src/packet_builder/rtf/per_record.py:534-550`). The re-ordering lives in
`order_citations_for_emission` (`src/packet_builder/rtf/per_record.py:556-580`),
which is shared by the index builder and the renderers — the docstring records
a 260603 defect where the two diverged and `C.16.2.3.25` linked to the wrong
paper.

So `C.X.Y` is a **rendered position**, exactly as `[C-N]` is in the CV.
`generator/export/cv_tex.py:14-17` already makes this argument for the CV side.

### 3.2 Can they be derived from the records? Yes in principle; not today.

Derivable from a record **if** four things hold:

1. `type` → `category`. This works: `conference`/`workshop`/`poster` carry a
   venue → `Conferences and Workshops`; `journal` → `Journals`; `magazine` and
   `report` → C.5; `book` → C.3; `patent` → C.19. Posters are worth noting
   explicitly — they are `@inproceedings` with a `[S&P-Poster'25]`-style tag, so
   `lookup_rank` returns `Workshop` and `derive_section` sends them to **C.4**,
   not C.5.
2. `year` — present on 153 of 159 records (6 lack it).
3. **`rank`** — the blocker from §1.4. Needed to separate `journal` from
   `Magazine` (C.2 vs C.5) and to pick the C.5 subcategory. 80 of 159 records
   cannot supply it.
4. **The exact venue display string**, because it is the intra-year sort
   tiebreak. And it is not the raw string: `build_citation` strips the bracket
   tag and then *appends the acronym* — `"… Automated Software Engineering (ASE)"`
   (`src/packet_builder/builders/citations.py:88-89`) — before the sort sees it.
   Reproducing the codes byte-identically means reproducing that post-processed
   string, including the `ORG_EXPANSIONS` acronym expansion applied downstream
   (`src/packet_builder/config.py:299-302`).

For scale, the section distribution the packet produces today, computed by
running its own `classify_entry` / `parse_venue` / `lookup_rank` /
`derive_section` over the 119 entries that survive `bib_ignore`:

```
Conferences and Workshops (C.4)        80
Other publications and products (C.5)  19
Journals (C.2)                         11
Patents (C.19)                          7
Books and Chapters (C.3)                1
thesis (built, never emitted)           1
                                      ---
                                      119
```

*Caveat, stated rather than hidden:* six of those entries raised `UnrankedVenue`
under my measurement harness because I used this repo's dependency-free
`load_bib` (`generator/ingest/reconcile.py:43`), which does not decode `\&`. The
real pipeline calls `decode_latex` before `parse_venue`
(`src/packet_builder/builders/citations.py:50-51`), so `S\&P` → `S&P` resolves
normally. I reassigned those six by hand from `RANKS` (`S&P` ×3 → Rank 1 → C.4;
`D&T` and `S&P Magazine` → Magazine → C.5; `S&P-Poster` → Workshop → C.4) and
the totals above include that correction. The six are not a packet defect.

### 3.3 The derivation that is *not* reproducible

`Key Works` (C.1) is not derivable from the records at all. Its five entries
come from `key_works:` in `database/non-scholar-work.yaml`, each naming a
`paper_title` plus a 100-word `impact` statement
(`src/packet_builder/compiler.py:545-557`; `KeyWork` at `src/packet_builder/types.py:368-373`).
That is an editorial claim about narrative, which `schema/publication.md:69-75`
explicitly places outside the record layer. Same for `conference_presentations`
(12), `cves` (24) and `security_disclosures` (16) — all join to publications by
title and all live in the packet's own YAML.

---

## 4. Bib entries with no record counterpart

Join: `norm_title` from `generator/_titles.py` applied to both sides, exact
equality only. No fuzzy matching was used to *resolve* anything.

```
bib entries parsed                 120   (0 lacking a title)
distinct bib titles                120
record files                       159
distinct record titles             157   (two collisions — §5.2)
bib titles with a record match      108
bib titles with NO record match      12
record titles with no bib match      49
```

### The 12

| # | BibTeX key | type | year | title |
|---|---|---|---|---|
| 1 | `davis2020impact` | `@phdthesis` | 2020 | On the Impact and Defeat of Regular Expression Denial of Service |
| 2 | `veselsky2022poster` | `@inproceedings` | 2022 | Poster: Establishing Trust in Vehicle-to-Vehicle Coordination: A Sensor Fusion Approach |
| 3 | `davis2022exploring` | `@article` | 2022 | Exploring the Process and Outcomes of Leading a Study Abroad Program Using Real-Time Perspectives |
| 4 | `jiang2022empirical` | `@inproceedings` | 2022 | An Empirical Study of Artifacts and Security **Risks** in the Pre-trained Model Supply Chain |
| 5 | `davis2023conversations` | `@article` | 2023 | Conversations with ChatGPT about C Programming: An Ongoing Study |
| 6 | `davis2018plausible` | `@article` | 2018 | Plausible Plausible Deniability with an Epistemological Gap |
| 7 | `okafor2024diverify` | `@article` | 2025 | DiVerify: Hardening Identity-Based Software Signing with Diverse-Context Scopes |
| 8 | `schorlemmer2025establishing` | `@article` | 2025 | Establishing Provenance Before Coding: Traditional and **Next-Generation** Software Signing |
| 9 | `hasler2024can` | `@article` | 2024 | Can Large-Language Models Help us Better Understand and Teach the Development of Energy-Efficient Software? |
| 10 | `amusuo2025poster` | `@inproceedings` | 2025 | Poster: A Unit Proofing Framework for Code-level Verification |
| 11 | `bhuiyan2025sok` | `@inproceedings` | 2025 | SoK: A Literature and Engineering Review of Regular Expression Denial of Service **(ReDoS)** |
| 12 | `kalu2025software` | `@article` | 2025 | Why Software Signing (Still) Matters: Trust Boundaries in the Software Supply Chain |

### What is known about each, without resolving identity

**#6 `davis2018plausible` is not a gap — it is suppressed on purpose.**
`database/config.yaml` lists exactly that title under `bib_ignore:`, and
`filter_ignored` (`src/packet_builder/pipeline_helpers.py:105`) drops it before any
builder runs. The packet itself builds 119 entries, not 120. This is the only
one of the twelve with a documented disposition.

**#1 `davis2020impact` is a structural category the records do not have.** It is
the sole `@phdthesis` in the bib, and `build_thesis` says it is "built but NOT
emitted in any section" (`src/packet_builder/builders/citations.py:162-163`). There is
no record type for a dissertation (`schema/publication.md:14-15`).

**Five have a record whose filename stem equals the BibTeX key while the title
differs.** Reported as an observation about the two files, not as a resolution:

| BibTeX key | bib title | record title |
|---|---|---|
| `jiang2022empirical` | … Security **Risks** … | … Security **Practices** … |
| `schorlemmer2025establishing` | … **Next-Generation** Software Signing | … **Next-Gen** Software Signing |
| `bhuiyan2025sok` | … Denial of Service **(ReDoS)** | … Denial of Service |
| `kalu2025software` | **Why Software Signing (Still) Matters: Trust Boundaries in the Software Supply Chain** | **Software Signing: Practical Adoption, Challenges, and Tooling Usability** |
| `ahmed2025advancing` | … LLM Vulnerabilities **and Bypassing Modern Defenses** | … LLM Vulnerabilities |

The first four of those five are in the unmatched 12. `ahmed2025advancing` is
*not* — its longer bib title matches `anon2025advancing.yaml` exactly, while the
same-stem file `ahmed2025advancing.yaml` carries the shorter title. `kalu2025software`
is the odd one: stem agreement with a wholly different title is as likely to be
key reuse as retitling, and only a human can say which.

**Nomination-only near misses.** Run purely to stop someone hunting for a paper
that is already present, in the spirit of `reconcile.py:136-141`. These resolve
nothing:

| bib key | best record, by `difflib` ratio |
|---|---|
| `veselsky2022poster` | 0.958 `veselsky2022establishing.yaml` — differs by the `"Poster: "` prefix |
| `bhuiyan2025sok` | 0.965 `bhuiyan2025sok.yaml` |
| `schorlemmer2025establishing` | 0.952 `schorlemmer2025establishing.yaml` |
| `jiang2022empirical` | 0.947 `jiang2022empirical.yaml` |
| `amusuo2025poster` | 0.814 `amusuo2025unit.yaml` — `"Poster: A Unit Proofing Framework for Code-level Verification"` vs `"A Unit Proofing Framework for Code-level Verification: A Research Agenda"`. Low ratio and a different subtitle; these may well be two distinct works (a poster and a paper) |
| `davis2020impact`, `davis2022exploring`, `davis2023conversations`, `davis2018plausible`, `okafor2024diverify`, `hasler2024can`, `kalu2025software` | nothing at or above 0.80 |

So of the twelve: one is deliberately ignored, one is a dissertation with no
record type, four look like title drift against a same-stem record, one is a
poster/paper pair needing a judgment, and **five appear genuinely absent from
the records** — `davis2022exploring`, `davis2023conversations`, `okafor2024diverify`,
`hasler2024can`, `kalu2025software`. The word "appear" is load-bearing: absence
is the strongest claim exact title matching can support.

One asymmetry worth noting: 7 of the bib's `@misc` patents match records, but
the records carry **8** patents. The extra is `jiangndmethod.yaml` (Purdue
provisional 63/813,549) — a work the bib does not have.

---

## 5. Incidental findings

These were not asked for; they surfaced while measuring and each would bite an
exporter.

### 5.1 Five roster/config join defects

Three config student names reach no roster key under `key_for`:

| config name | group | key_for | roster key present | roster spellings |
|---|---|---|---|---|
| Nick Eliopoulos | G | `eliopoulos-n` | `eliopoulos-nj` | `N. Eliopoulos`, `N. John Eliopoulos`, `N.J. Eliopoulos` |
| Kyung Ko | U | `ko-k` | `ko-km` | `K.M. Ko` |
| Kyle Robinson | U | `robinson-k` | `robinson-ka` | `K.A. Robinson` |

All three are initials-prefix cases — exactly what
`proposed_merges_PENDING_REVIEW` is for, and all three roster keys are cited by
records (`eliopoulos-nj` on 11 works).

And two config students carry `role: collaborator` in the roster, not `mentee`:
`bushagour-jr` (`"Joseph R Bushagour"`, U) and `sethi-r` (`"Rohan Sethi"`, U).
Being in the tenure student roster and being a CV-underlined mentee are
apparently not the same predicate.

### 5.2 Two pairs of records share a normalized title

```
isreuseallyouneedasystematiccomparison…   cakar2025reuse.yaml   cakar2025reuse-2.yaml
modelbasedagenticsoftwareengineering      anon2027model.yaml    davis2026model-2.yaml
```

`build_paper_index` keys on normalized title (`src/packet_builder/rtf/publications.py:80`),
so a duplicate silently overwrites — the second occurrence wins and every
cross-reference to the first resolves to the wrong entry. This is the same defect
class as the 260603 incident its docstring describes. Add
`ahmed2025advancing.yaml` / `anon2025advancing.yaml` (§4) as a near-duplicate
pair that escapes detection only because the titles differ by a trailing clause.

### 5.3 Eighteen degenerate venue keys

`profiles/davisjam/venues/public/registry.yaml` contains venue keys that are
mangled URLs or run-together prose, with an empty `short:`:

```
httpsarxivorgabs210700821, httpsarxivorgpdf240418801, … (16 arXiv URLs)
theieeecvfconferenceoncomputervisionandpatternre
theloyolauniversitychicagoundergraduateresearcha
```

These are 18 of the 35 registry venues whose acronym is not in `RANKS` (§1.4),
so a chunk of that gap is a data-quality artifact rather than a genuine
unranked venue.

### 5.4 Two CV exporter fields that are never populated

`generator/export/cv_tex.py:129-131` reads `rec.get("note")` and `rec.get("url")`
for `\BookEntry`. **0 of 159 records carry either.** Both arguments always render
empty. Out of Phase 6 scope, noted because it is one `grep` away.

---

## 6. What I could not determine

- **Whether the 5 apparently-absent bib works are real omissions or retitles.**
  Exact-after-normalization matching can prove presence; it cannot prove absence.
  Four have no near miss at all, which is suggestive but not conclusive.
- **Whether `kalu2025software` the bib entry and `kalu2025software.yaml` the
  record are the same work.** The stem agrees, the titles share no phrase.
- **Whether `amusuo2025poster` (bib) and `amusuo2025unit.yaml` (record) are one
  work or two.** A `"Poster: "` prefix plus a changed subtitle is consistent with
  either a poster/paper pair or a single retitled work.
- **Whether `role` should stay single-valued.** Dongyoon Lee is simultaneously
  the doctoral advisor (`#`) and a co-author on 14 works. The current schema
  makes those mutually exclusive and the ingest silently resolves in favour of
  `collaborator` (§2.4). Whether that wants a second field, a set-valued `role`,
  or a separate `advisors:` list is a design question, not a measurement.
- **Which `RANKS`-equivalent scheme the records should name.** `schema/publication.md:80-82`
  says exporters name the scheme they consume, and the packet's `RANKS` is a
  fourth scheme alongside `core2026` and the private `purdue` tiering. Whether a
  packet exporter should consume `purdue`, re-derive `RANKS`, or have `RANKS`
  moved into the venue registry as a named scheme is the main open design
  question Phase 7 inherits.


---

## RESOLVED 261221 — the venue-rank scheme question

James ruled:

> "The tenure packet is private, not public, and it consumes the purdue
> tiering spreadsheet."

So §1.1's open question is closed:

1. **The packet consumes the `purdue` scheme.** Its output is therefore a
   PRIVATE-DERIVED ARTIFACT under the §2 Phase 2 rules -- git-ignored, and
   the confidentiality gate must refuse it the way it refuses the tiering
   file itself.
2. **Venues absent from the Purdue sheet fall back to the `davis` scheme**,
   recorded at `profiles/davisjam/venues/private/davis-ranks.yaml` -- private,
   because the packet that consumes it is. 22 venues, covering every venue
   the sheet omits, so no publication prints untiered.
3. **Three rank corrections** James made to his own scheme: artifact tracks
   move to Workshop grade (FSE-Artifact and its alternate spelling), FSE-IVR
   moves to Rank 2 on the rule "one below the parent venue", and ASP-DAC --
   absent from the sheet entirely -- is Rank 3 and explicitly NOT a workshop.

Still open from §1: the journal issue `number` (0 of 146 records carry it,
9 bib entries do).
