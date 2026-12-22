# scholarly-profile-ssot-261221 — one record set behind the CV, the website, and the promotion packet

**Status:** active — Phases 1–6 LANDED and the CV is PUSHED TO OVERLEAF
261221. Website publications + funding, the CV's publication blocks, and the
packet bibliography all derive from one record set. **Phase 5 is part-done**:
it specified GENERATED blocks for publications, grants, students AND service,
and only publications were ever built (§Q). Phase 7 part-done (publications,
grants, activities migrated IN; only publications and grants flow OUT).
Phase 8 (decommission) remains. Testing and static enforcement are split out
to the sibling Epic `scholarly-profile-mage-261221`.
**Dispatch posture:** dispatch-ready
**Owner:** James C. Davis
**Created:** 261221

---

## §1 Rationale

Three systems hold the same facts today, and all three are hand-maintained:

| Source | Shape | Publications | Also holds |
|---|---|---|---|
| Overleaf CV (`5db5d22c…`) | one 2,496-line `.tex`, ~10 structured macros | 139 | grants, students, teaching, talks, awards, service |
| `davisjam.github.io/_dev/data/` | 14 YAML files + 57-obligation alignment engine | 142 (139 rendered) | news, VIP teams, theses, program narrative |
| `purdue-tenure-packet-generator/database/` | BibTeX + 3 YAML | 120 | CVEs, evals, patent impacts, student roster |

They agree more than you would expect and disagree in exactly the places that
cost time. A full three-way reconciliation run on 261221:

```
       CV   site
  B     3      3
  C    46     46
  J    11     11
  M     3      3
  Pa    8      8
  Ps   15     15
  R    16     19   <-- the 3 records flagged not_yet_in_cv
  W    37     37
  tenure bib: 120  -- 19 behind both
```

The site and the CV are in lockstep **because a check forces them to be**
(`OBL-RECORD-004` counts `[X-N]` prefixes in the published PDF against the
records). That check is a parity CONTROL standing in for a missing UNIFY — the
weakest rung that still works. The tenure bib has no such control and has
drifted 19 entries.

### §1.1 The finding that decides the schema

**The CV's record numbers are positional.** Every section is
`\begin{enumerate}[label={[C-\arabic*]}]` — `C-1` is whichever paper sits first,
newest-first. The site's record ids are a frozen snapshot of those positions
(site `C-46` = Node.fz 2017 = CV `C-46`, the oldest). So **every new conference
paper renumbers all 46**, and the site ids silently stop meaning what they say.

This is not hypothetical: three reports became ICSE'27 conference papers on
261221. Under the current scheme they could not be renumbered `C-N` without
breaking CV-count parity, so they kept `R-` ids and a new `section:` field was
added to place them on the right page. That field is a workaround for the
absence of a stable key.

**Therefore:** the record key is a stable opaque slug (`davis2027cheap`), and
`[C-N]` is DERIVED at render time by the CV exporter. This retires `section:`,
retires `data/cv-extract.json` (a snapshot of the CV kept only to run the parity
check), and retires `not_yet_in_cv`.

### §1.2 The two fields that are the actual work

Everything else is mechanical. These two are not:

**Authors.** Three renderings are required from one fact:

| Target | Rendering |
|---|---|
| CV | mentees `\ul{underlined}`, self `\textbf{bold}`, `*` corresponding |
| Website | **bold Davis only** — no other formatting (standing rule) |
| Promotion packet | superscript `G`/`U` for grad/undergrad mentee, `#` advisor, `*` corresponding |

Today the CV stores LaTeX (`\ul{P.C. Amusuo}, … \textbf{J.C.~Davis}`) and the
site stores a flat string (`"J.C. Davis, P. Amusuo, …"`). Neither can produce
the other. Authors must be an ordered list of person keys; roles come from a
roster. **The tenure generator already solved this** — `database/config.yaml`
carries `me` / `advisors` / `students` / `corresponding_authors` /
`canonical_forms` / `known_bare` (52 entries). Adopt it; do not re-derive it.

**Venues.** The CV prints the full proceedings name plus acceptance rate, ratio
and page count; the site prints `ICSE · 2027`; news prints `ICSE'27`. One
structured venue record with a `short` tag, full name, and per-year stats.
Again the tenure generator has the raw material: `venue_full_names`,
`acronyms` (77), `ranks`.

### §1.3 Greatest risks

1. **Breaking a live site.** `davisjam.github.io` is published and indexed. The
   cutover gate is byte-identical output: the monorepo's website exporter must
   reproduce today's generated pages exactly before anything is switched over.
   Not "looks the same" — `diff` clean.
2. **Privacy by path alone is not enough.** A `git ls-files` check over
   `*/private/` catches a misplaced *file*; it does not catch a confidential
   *fact* pasted into a public record. See §2 Phase 2.
3. **Schema-first paralysis.** The union schema touches ~10 record types across
   three sources. It is tempting to design all of it before moving any data.
   Publications first, end-to-end, through all three exporters; the rest
   follows the proven path.
4. **The reconciliation is judgment work, not a script.** 142 vs 139 vs 120 with
   different field coverage. It needs a per-record decision log, not a merge.

### §1.4 What already exists and must be reused, not rebuilt

- `davis-web/checks/alignment.py` — 57 obligations, the thing that caught every
  error in the 261221 session. Port it; it becomes the monorepo's `tests/`.
- `purdue-tenure-packet-generator/src/` — the packet exporter, the Crossref/DOI
  backfill, the school-pack abstraction (already written for forking).
- `davis-web/generators/` — 9 working exporters for the website.

---

## §2 Phases

**Phase 1 — Schema (top model).** The union data model: per-record-type schema,
the person roster, the venue registry, the stable-key scheme. Deliverable:
`schema/` plus a migration report naming every field that exists in one source
and not the others. Publications only; other record types sketched.

**Phase 1b — Independent top-model review.** Fresh agent, re-derives from the
three codebases, rules on the §G forks. Reviewer wins conflicts.

**Phase 2 — Repo skeleton and the confidentiality boundary.** Build the walls
before any data goes in:
- `profiles/<id>/<type>/{public,private}/`, identical schemas both sides.
- `private/**` and private-derived artifacts gitignored.
- **Public publishing cannot load private records** — a separate loader, not a
  flag on a shared one. A flag is one bug away from a leak.
- Repo check (pre-commit + CI) rejecting tracked private records, including
  `git add -f`.
- **Taint check:** no string unique to a private record may appear in any
  public artifact. This is the check that catches the real failure mode — a
  confidential fact retyped into a public record — which path checking cannot
  see.

**Phase 3 — Migrate publications.** 142 records into
`profiles/davisjam/publications/public/`, reconciling the three sources with a
per-record decision log. Port the 57 obligations.

**Phase 4 — Website exporter.** Byte-identical gate against the current
generated pages, then GitHub Actions deploys from the monorepo.

**Phase 5 — CV exporter.** Gate: the rendered CV is `diff`-clean against today's
(G-1). Macro selection is derived from populated fields (G-2). The `.tex` is
partitioned into GENERATED blocks
(publications, grants, students, service — overwritten every build) and
AUTHORED blocks (biosketch, research statement — never touched). Overleaf stays
editable for the prose that has no record representation, and one-way
record→Overleaf push handles everything else. No two-way sync.

**Phase 6 — Promotion exporter.** Port the tenure packet generator onto the new
schema; `--include-private`. Its BibTeX becomes a generated export, not a
source.

**Phase 2b — Venue scheme ingest.** The §H.2 three-piece pipeline. Independent
of the schema work, so it can run in parallel with Phase 1; it also proves the
private-overlay and gitignore mechanics on a real case before any publication
records exist.

**Phase 7 — Remaining record types.** Grants, teaching, service, students,
talks, awards, patents, venues (with the §H tiering split). `news` is NOT among
them — it lives in `website/` (G-3).

**Phase 8 — Decommission.** Delete `davis-web`, `data/cv-extract.json`, the
`_dev/` mirror, the `section:` field, `not_yet_in_cv`, and the six deprecated
research microsite repos. `davisjam.github.io` is reduced to generated output
plus its theme — the authoring source leaves with `_dev/` (G-5).

---

## §G Resolved 261221

**G-1 — RATIFIED: the CV's rendered output must not change without approval.**
The Phase 5 gate is therefore a `diff`-clean render, not content parity. Any
visual change is a separate, approved decision.

**G-2 — RATIFIED: acceptance rates and page counts migrate into the model.**
The CV currently expresses "no acceptance statistics available" by *switching
macro* (`\PeerReviewedConferenceEntry` vs
`\PeerReviewedConferenceEntryNoAcceptanceStats`, 59 and 19 uses). Under SSOT
the exporter owns that choice: **macro selection is derived from which fields
are populated**, so the absence of a stat is a property of the record rather
than a hand-made call at the call site. Collapsing the two macros into one with
optional arguments is permitted *if* the rendered output is unchanged — that
edits the `.tex` source, not the PDF, and so does not engage G-1.

**G-3 — RATIFIED: `news` lives in `website/`.** The CV and the promotion packet
are long-term documents with no notion of news; the feed has exactly one
consumer and the layout should say so.

**G-4 — RATIFIED: `private/` means "do not publicly disclose."** Not
"unpublished." Preprints, technical reports and acceptance announcements stay
public, so the news feed is unaffected.

**G-5 — RESOLVED: a new repo; `davisjam.github.io` becomes a deploy target.**
Measured 261221: **6,955 of 7,537 tracked files in the site repo are vendored
`node_modules`** (92%) and `.git` is 618 MB. Two further reasons:

1. **Forkability.** A GitHub *user site* repo must be named `<user>.github.io`.
   Nobody can fork `davisjam.github.io` and get a working site without renaming,
   which defeats the open-source goal.
2. **Symmetry.** With the site repo demoted to a destination, both publication
   targets behave identically: the monorepo pushes generated site output to
   `davisjam.github.io` exactly as it pushes generated CV sections to Overleaf.
   Neither destination authors anything.

Cost is one extra push step in CI. The `_dev/` arrangement already proves the
in-site-repo pattern works, so reuse would be less work today — but only if the
forkable-product goal were abandoned.

---

## §H Venue tiering — a second confidentiality boundary

Purdue's venue tiering is **Purdue-private**. The *schema* and *worked
examples* are public; the real tier assignments are not.

A venue therefore carries tier assignments from **several named schemes**, each
with its own disclosure status, rather than one `tier` field:

- `schema/venue-tiering.yaml` — public: the shape.
- `profiles/example/venues/public/core2026.yaml` — public. **CORE2026 is the
  scheme the CV cites** ("these venues are CORE2026 rank A or A*"), so it is
  both a worked example and a production input.
- `profiles/example/venues/public/csrankings.yaml` — public: a second example,
  from CSrankings' openly published venue list, so the schema is exercised by
  more than one scheme before anyone forks it.
- `profiles/davisjam/venues/private/purdue.yaml` — the Purdue assignments.

Exporters name the scheme they consume. The CV consumes `core2026` (public);
the promotion packet consumes `purdue` (private, so a packet built with it is a
private-derived artifact per §2 Phase 2).

**This is the first case where the taint check earns its keep** — a tier
assignment is a short string, trivially pasted into a public venue record
without noticing.

### §H.1 FINDING (261221): the Purdue tiering is already published

`database/config.yaml` is tracked in `davisjam/purdue-tenure-packet-generator`,
which is **public**, and is live on `raw.githubusercontent.com`. Verified
261221:

```
ranks:    Rank 1: 20 · Rank 2: 11 · Rank 3: 7 · Workshop: 25 · Magazine: 4
students: G: 23 names · U: 49 names
```

Exposure is small (0 forks, 0 stars) but the data is publicly readable and
indexable. Not a Phase-2 concern — an open item now. Options, cheapest first:

1. Move `ranks:` into a gitignored private overlay and delete it from the
   tracked file going forward. Leaves it in history.
2. As (1), plus purge from history (`git filter-repo`) and force-push. Viable
   precisely because there are no forks.
3. Make the repo private until the split lands.

The student roster needs its own call: student *names* are public via their
papers, but a roster labelling who was a graduate vs undergraduate mentee is
personnel-adjacent. Treated as an open question rather than assumed.

**The tiering spreadsheet is not in that repo**; `config.yaml: ranks:` is a
transcription. The source is
`computer_engineering_tiering-2025.xlsx` (sheet `Tiering`), supplied 261221.

### §H.2 Spreadsheet ingest (automation requirement)

Profiled 261221: **1,766 venue rows**, columns `sort_order | research_group |
abbreviation | Full Name | default_tier | final_tier | manual_tier |
manual_author`. `final_tier` (col F) is the ranking: **160 tier-1, 358 tier-2,
1,248 tier-3** across four research groups. **143 rows carry a `manual_tier`
override** with an attributed author, and 142 differ from `default_tier` — that
provenance is worth keeping, because "why is this venue tier 2" is a question
that gets asked.

Requirement: drop in an updated sheet, re-run, everything works. **Three
pieces, not one** — because exact-abbreviation matching against the current
venue list resolves only **21 of 67 (31%)**:

| Miss class | Examples |
|---|---|
| Co-located tracks the sheet does not list | ASE-NIER, ASE-Demos, FSE-Artifacts, ICSE-NIER, MSR-Challenge, DSN-Disrupt, CVPR-Findings |
| Spelling variants | `ESEC/FSE` vs `FSE`, `S&P` vs `SP` |
| Journals | EMSE, JSS, EJEE, D&T |

1. **Ingest** — pure deterministic `xlsx → profiles/davisjam/venues/private/
   purdue-2025.yaml`, keyed on the sheet's abbreviation, carrying `final_tier`,
   `default_tier`, `manual_tier`, `manual_author`, `research_group`. No
   matching logic lives here; it is a faithful transcription so a new sheet
   drops straight in.
2. **Alias map** — hand-maintained, separate file: venue key → sheet row, with
   an explicit `track_of:` for satellite events, so an ASE-NIER paper inherits
   ASE's tier *by a stated rule* rather than by string similarity.
3. **Resolver** — **fails loud on an unmapped venue.** No default, no fuzzy
   match. A silent 69% fuzzy-match rate would mis-tier papers in a promotion
   packet, and a wrong tier there is worse than a missing one. Unmapped venues
   surface as a diff when a new sheet is dropped in, which is the signal that
   makes the automation trustworthy.

---

## §J Where the line falls between SSOT and the website layer (261221)

Ratified: a page is one of three things, and most pages are the third.

| Page | Nature |
|---|---|
| `/publications/` | **pure SSOT projection** — every element is a fact about a work |
| `/research/<programme>/` | **website layer** — the six focus areas, their selection, their prose, and which papers they claim are an *argument about* the work, not a property of it |
| `/research/` | **mixed** — the patent list and paper titles project from SSOT; the six areas do not |

**Consequence, and it is the largest single change to the records.** Today the
editorial layer lives *inside* the SSOT: 79 of 142 publication records carry
`program_notes`, and records also carry `projects`, `role_in_project`,
`cluster`, and `program_titles`. Those are claims about how a paper serves a
narrative — they change when the narrative is re-argued, and they have no
meaning to the CV or the promotion packet.

They move to `website/programs/<id>.yaml`, which owns the programme definition
*and* its membership list (publication keys). The publication record keeps only
facts about the publication. The CV and the packet then cannot see programme
prose at all, which is the correct blast radius.

### §J.1 News — accepted with one amendment

The flag should not be `ListInNews`. **News items are events, not properties.**
One record generates several events on different dates — submitted, accepted,
published, awarded — so a boolean cannot express which happened, and a single
record-level date cannot order them. The 261221 session already hit this: the
three ICSE'27 items needed `event: accepted` to stop reading as though the
papers were already out.

The existing shape is right and stays: `news.yaml` holds **events** that
reference SSOT records; the record supplies the facts (title, venue, authors,
link) and the event supplies the date, the kind, and the byline.

The two real needs underneath the request are better served without a flag:

1. **Chronological usefulness.** Events carry an explicit `date:`, not just
   `year:` (the current shape). Cheap, and it is the actual fix for an
   unsorted feed.
2. **Not forgetting to announce something.** A *check*, not a generator: flag
   any publication whose acceptance has no corresponding news event. This is
   the alignment-engine pattern already in use, it catches the omission, and
   it keeps the byline — which is the only reason a news feed is worth reading.
   An auto-derived feed would have no voice in it.

---

## §I Interim home: build it inside `_dev/`, split it out later (G-5b)

The work happens in `_dev/scholarly-profile/` in the site repo, and becomes its
own repo later via `git subtree split --prefix=_dev/scholarly-profile`. This is
sound because `_dev` is already in Jekyll's `exclude:` list, so nothing in it is
ever served, and the split carries only that subtree's history — the new repo
sheds the 618 MB of `node_modules` history rather than inheriting it.

**One constraint, load-bearing from the first commit:** everything must live
under that single directory, or the split stops being one command. The known
exception is CI — GitHub Actions must sit at `.github/workflows/` in the repo
root, so the interim workflow lives there and is rewritten at migration. That
is the whole cost of deferring.

Private records stay gitignored inside a public repo exactly as planned. Note
that this makes the taint check *more* important during the interim, not less:
`_dev` is excluded from the Jekyll build, so private records would never be
*served* — but they would be *committed to a public repo* if the ignore rules
were wrong.

---

## §K State after 261221

### §K.1 What landed

`_dev/scholarly-profile/`, nine pipeline stages, 17s end to end via
`python3 build.py`:

| stage | output |
|---|---|
| `cv` | 139 publication records, 752 author slots (139 self, 266 mentee, 347 collaborator) |
| `venues` | 88 venues, acceptance stats per venue-year, **no disagreements** |
| `roster` | 307 people, 14 merges proposed |
| `grants` | 27 grants, $6,751,133 awarded / $3,483,045 own share |
| `activities` | 150 mentoring / talk / teaching / award / impact records |
| `tiering` | 1,766 Purdue venues (PRIVATE) |
| `aliases` | 27 resolved, 16 tracks by policy, 23 pending |
| `reconcile` | 170 distinct works across CV / site / bib |
| `privacy` | confidentiality gate |

Both acceptance gates exist and are injection-tested:
`generator/gate/cv_render_gate.py` (compile both, compare `pdftotext` text
plus `pdftoppm` pages — never `.tex`) and `generator/gate/site_render_gate.py`
(list order allowed per G-1, everything else exact).

### §K.2 Extraction defect log

Seven defects, every one found by checking the DATA rather than the counts.
In all seven the counts were right or plausible, and the run looked clean.
Recorded because the pattern is the finding:

| # | Defect | Consequence if unnoticed |
|---|---|---|
| 1 | Commented-out `\item`s parsed as live | 3 retired reports resurrected |
| 2 | `BookEntry`/`BookChapterEntry` put authors first, title third | title and authors swapped on 3 books |
| 3 | Role regexes used `[^{}]*` | 16 accented names kept literal LaTeX |
| 4 | Author split on commas only | 11 two-author papers became one author, typed as *self* |
| 5 | Year read only from `\AnnualReviewHighlight` | 38 of 139 records (27%) had no year |
| 6 | Grants: 3 macros, brace-wrapped `\item`, triple-rendered | 2 grants found of 27; no award numbers; then 77 |
| 7 | Activities macros used outside `\item` lists; highlight flattened | 13 records of 150; terms read `2023S23` |

The same discipline applied to the controls themselves. The taint check was
wrong three times — token comparison gave 275 false positives, scheme-name
matching flagged the CV's own text because the scheme is the employer's
name, and the venue-plus-tier check never fired at all because `.` does not
cross a newline without `re.S`. It passed a tree containing a deliberate
leak. The site gate likewise failed a pure reorder until a list ITEM was made
to include its continuation lines.

### §K.3 The one open decision

**14 person-merge proposals, none applied.** Same surname, one initial set a
prefix of the other: `amusuo-p`/`amusuo-pc`, `davis-k`/`davis-ka`,
`kalu-k`/`kalu-kg`, `eliopoulos-n`/`-nj`, a three-way
`chou-b`/`chou-bs`/`chou-bsh`, `yun-ky`/`yun-kyj`, `solari-av`/`-avv`, and
five where one side has no papers at all because the key came from the
student roster's full name.

Phase 3 writes records keyed on person, so it bakes these in. Merging two
people wrongly attributes one person's papers to another in a packet;
splitting one costs a line in a review list. The costs are not symmetric,
which is why none are applied.

`davis-k`/`davis-ka` is the one to look at: Kirsten, but `J.C. Davis` and
`W. Davis` are different people with that surname.

### §K.4 Decisions ratified in conversation

- FSE is **Foundations of Software Engineering** (tier 1, Group 4), not Fast
  Software Encryption (tier 3). Resolves the venue and five `FSE-*` tracks.
- `R-12` and `Ps-3` are **not a duplicate**: the arXiv report and the GCASR
  poster of one work.
- Track tiers: NIER and Data one lower, Findings the same, everything else
  **workshop grade**. `MSR-Challenge` ≡ `MSR-MiningChallenge`.
- The journal rows of the Purdue sheet use ISI-style abbreviations
  (`EMPIR SOFTW ENG`), so EMSE, JSS and FSE are all present at tier 1,
  agreeing with the author's own Rank 1.


---

## §L State at end of 261221

### §L.1 Phase 5 — the CV builder WORKS

`generator/export/cv_tex.py` regenerates the CV's 8 publication lists from
records and leaves the 5 grant blocks and all authored prose untouched. The
regenerated CV compiles (27 pages), and the three ICSE'27 papers appear
automatically at C-1/C-2/C-3 — the CV picking up what the website already
knew, which is the project's whole purpose.

The `[X-N]` numbers are derived from list position, so records keep stable
slugs. The macro is chosen by which fields a record carries rather than by
hand at each call site.

Two fatal bugs fixed: `r"\item \\" + macro` emits a DOUBLE backslash, which
LaTeX reads as a line break; and `$` was missing from the escape set, so an
award string containing "$50" opened math mode and the CV would not compile
at all.

### §L.2 Phase 4 — zero regressions, 21 editorial rulings left

Generating the website from records would LOSE NOTHING it has, and would ADD
31 things it lacks: 16 venues, 11 poster years (the site buries the year
inside the title string), and 3 Best Poster awards never recorded.

The 21 remaining differences are CV-vs-site disagreements, not defects:

| class | n | nature |
|---|---|---|
| title | 13 | Title Case (CV) vs sentence case (site), plus 2 typography |
| year | 4 | J-1, J-2, J-9, Ps-15 — likely online-first vs issue date |
| authors | 2 | Oxford "and" normalization; `K. Kalu` vs `K.G. Kalu` |
| type | 1 | B-2 is `chapter` on the site, `book` in the records |
| award | 1 | W-13 reads richer in the CV |

Plus three title rulings: W-23/24 (Network/Networks), C-7 (A Reproduction /
A Large-Scale Reproduction), and the BOOK — *Model-Based Agentic
Engineering* (CV) vs *Model-Based Agentic Software Engineering* (site).

### §L.3 Retitles are curated, never fuzzy-matched

A paper accepted under a new name sits in the CV under the old title and on
the site under the new one; an exact join produced TWO records for ONE work,
15 pairs. `profiles/davisjam/publications/title-aliases.yaml` holds curated
pairs — 8 auto-confirmed on a MECHANICAL test (the site title is the CV
title with the venue appended, a data-shape difference), the rest confirmed
by hand. An unconfirmed pair stays two records and is reported.

### §L.4 Ruled by James, 261221

- All 14 roster merges confirmed and applied; 309 → 296 people.
- C-17's accepted title is *Finding 709 Defects in 258 Projects…* (ISSTA'25).
  The site was wrong; the CV was right. Fixed on the site.
- C-6 is *…with Evolutionary Algorithms*, not *via*. Fixed on the site.
- C-14's AAAI'25 title is *Detecting Music Performance Errors with
  Transformers*.
- CERIAS posters are not to be added to the CV; the SecDev poster is.
- Five works to add to the CV: the Software Engineering Handbook, both
  ICSE'27 papers, and three technical reports.


---

## §M Closing state, 261221

### §M.1 Rulings applied from published records

James supplied the published metadata; several corrections followed that
NEITHER source had right:

- **J-1** was wrong in both. The article is *AI failures in the eyes of the
  downstream developer: a first look at concerns, practices, and challenges*
  in **EMSE vol 32 art 20 (2027)** — not *AI Safety in the Eyes of…* on
  arXiv in 2025. Title, venue and year all corrected. It surfaced only
  because the CV and site disagreed about the YEAR.
- **J-9** EMSE vol 27 art 125 (2022); the ICSE'22 Journal-First mention was
  a talk, not the venue. **Ps-15** is 2021.
- **C-17** the accepted ISSTA'25 title is *Finding 709 Defects in 258
  Projects…*; the CV was right and the site was stale.
- **C-6** *with*, not *via*. **C-7** the ACM title has no "Large-Scale".
- The **book** drops "Software": *Model-Based Agentic Engineering*. The
  ASE-JAWs talk and its arXiv preprint KEEP it. Separating them fixed a real
  defect — while they shared a title the mage site gave the JAWs paper the
  BOOK's PDF.

### §M.2 A ruling of mine that was wrong

I ruled C-13 to the site's plain-text `ZTD-JAVA` for BOTH surfaces. James
confirmed the LaTeX subscript is correct, so that would have silently
dropped the subscript from the CV. The record now carries `title_tex`
alongside `title`: the CV renders `ZTD$_{JAVA}$`, the website `ZTD-JAVA`.
The same two-surface split already used for venue wording — worth
remembering as a shape, because it recurs whenever one surface can express
something the other cannot.

### §M.3 Open

1. **J-2** (Software Dependencies 2.0) — site 2025/arXiv, CV 2026.
2. **Venue rank scheme for the packet.** Its `RANKS` list is a FOURTH
   scheme beside `core2026` and the private `purdue` sheet. The exporter
   must name which it consumes; nobody has reconciled them.
3. **W-23/24** — "Hierarchical Neural Network" vs "Networks".
4. **21 venues** still absent from the Purdue sheet (was 23; `ESEC/FSE` and
   `D&T` resolved once James ruled FSE is Foundations).

### §M.4 Phase 6 gaps closed

Stable `key:` on all records (the schema declared one; nothing carried it),
arXiv `eprint` on 67 (the packet RAISES without it), and structured patent
numbers and ISO grant dates on 8 of 8 / 7 of 8. The G/U degree level the
roster was reading and discarding is kept — 21 G, 47 U.

Still needed by the packet: a venue RANK (see §M.3), and the journal issue
number (0 of 146 records carry it; 9 bib entries do).


---

## §N Phases 4–6 landed (261221, late)

### §N.1 The website is cut over and LIVE

`data/publications.yaml` carries a GENERATED banner and is produced by
`generator/export/site_publications.py` from the records. Measured before
flipping: **128 fields ADDED, 0 LOST, 15 CHANGED**, all 15 being ratified
rulings. Verified live: the publications page serves "Node.fz: Fuzzing the
Server-Side Event-Driven Architecture" — the Title Case form, from the SSOT.

The site gained page counts on 97 records, article numbers on 3, DOIs, and
venues and years its posters never carried.

### §N.2 Three exporters, one record set

| exporter | output |
|---|---|
| `site_publications.py` | the website's publication data (LIVE) |
| `cv_tex.py` | the CV's 8 publication lists; prose untouched |
| `packet_bib.py` | the tenure packet's BibTeX |

Pipeline is **12 stages**. The packet's hand-maintained bib had drifted 25
entries behind, which is why it missed recent work; generating it closes
that permanently.

### §N.3 Bugs worth remembering

- **Site-only records were keyed with an EMPTY author list**, producing keys
  like `anon2026identity`. The key is the packet's join to its page cache
  and corresponding-author map, so those would have matched NOTHING and lost
  data silently in the packet. James spotted the odd key.
- **The adapter had a hardcoded field list.** `volume`, `number`, `doi` and
  `pages` existed in the records and were silently dropped at the cutover. A
  field added to the records but not listed there disappears without a word.
- **The journal macro NAMES its 4th argument a volume; the CV puts the YEAR
  there.** Every journal record had `volume: 2026`.
- **A page RANGE is not a page count.** "532--537 pages" is wrong; a reader
  wants to know whether it is a 2-page or a 50-page document. The count is
  now derived from a range when not recorded directly.
- **The gap-fill only ran when the site was NEWER than the CV**, so
  correcting J-1/J-2/J-9's years silently stopped their article numbers
  coming through — a fix breaking a different thing, twice in one session.

### §N.4 Open

1. **13 packet entries** short a venue acronym or an arXiv id. Four are
   reports with NO url at all (`solarin2026reproducibility`,
   `kalu2026longitudinal`, `chou2026separate`, `ravi2025improving`); two are
   hosted on the website rather than arXiv.
2. **The Overleaf push.** The CV generator works and compiles; pushing needs
   James's approval of the rendered result, which grows 26 → 27 pages
   because the records carry work the CV does not.
3. **J-2's title** is now Springer's sentence case, which differs from the
   Title Case ruling. Worth a glance.
4. **Phase 7** — grants, teaching, service, students, talks, awards.
   **Phase 8** — delete `davis-web` and the deprecated microsites.


---

## §O Phase 7 part 1: grants and activities (261221, late)

### §O.1 Funding is cut over and LIVE

`data/funding.yaml` is GENERATED from `profiles/davisjam/grants/public/`
(27 records). Three grants James had never added to the website appear
simply by being recorded -- `IG-1` ECE curriculum reform, `IG-2` a Provost
GenAI award, `IG-3` the VEIL intercultural programme.

Grants carry `category: education | research` (5 / 22) so the site can list
educational funding separately. **Intel is credited in the funders rail**:
its grant recorded the KIND where the sponsor belongs ("Gift in Kind
(Equipment)") and named the real funder in the title, so the rail had been
crediting a category rather than a company.

Amounts stay OUT of the website deliberately -- the records hold the total,
institution share and own share; publishing them is a decision.

### §O.2 Activity records

150 records across `talks/` (34), `awards/` (31), `supervision/` (60),
`teaching/` (12) and `impact/` (13). Supervision carries the
chair-vs-member relationship from the CV subheading -- 20 advisee, 10
committee -- because losing it is what put another advisor's thesis on the
publications page.

These have NO website counterpart to join against; the site's teaching and
service pages are authored prose. One-way migration.

### §O.3 Bugs the alignment engine caught

Every one of these was found by a check, not by reading:

- Grants with no CV start year LOST the website's, leaving five with no
  date -- any date-ordered view mis-sorts or drops them (OBL-FUND-004).
- "Intel: Gift of Laptops..." did not join to the site's "Gift of
  Laptops...", duplicating one award as two.
- Internal Purdue grants took external `G-` ids. The CV numbers them `IG-`
  and OBL-RECORD-004 counts PREFIXES, so the external total inflated.
- The CV prefixes a sponsor onto a grant title when there is no award
  number ("Rolls Royce: Securing..."); the site stores it without. Ten
  grants looked unmatched.

### §O.4 Open

1. **The Overleaf push.** Needs James's sign-off: the generated CV grows
   26 -> 27 pages because the records carry work the CV does not.
2. **13 packet entries** short a venue acronym or arXiv id; four are reports
   with NO url (`solarin2026reproducibility`, `kalu2026longitudinal`,
   `chou2026separate`, `ravi2025improving`).
3. **Phase 7 remainder** -- service and teaching pages still read authored
   YAML rather than records.
4. **Phase 8** -- delete `davis-web` and the six deprecated microsites.


---

## §P The CV is pushed to Overleaf (261221)

`git.overleaf.com/5db5d22c...` commit `ba59fde`. The 8 publication blocks
are generated from the records; grant blocks and ALL authored prose are
untouched. **Still 26 pages** — not the 27 feared, because the CERIAS
titles shortened once the venue stopped being folded into them.

Landed: two ICSE'27 papers, Cheap Code promoted report→conference, three
technical reports, a patent, two corrected titles (*AI failures in the eyes
of the downstream developer*, EMSE 32(20) 2027; *Detecting Music
Performance Errors with Transformers*), and the Epilogue moved from
Technical Reports to Books and Book Chapters.

### §P.1 The bug that nearly shipped

Fixing the CERIAS posters (whose website titles fold the venue in) I wrote
"the shorter title wins". That rule then picked the STALE *AI Safety in the
Eyes of...* over the published *AI failures in the eyes of...* — because the
old title is three characters shorter.

Length cannot distinguish "venue appended" from "retitled". The rule now
keys on whether the site title is a PREFIX EXTENSION of the CV's. Caught
only by checking each expected entry in the compiled PDF; the page count
and the entry counts were both fine.

### §P.2 Also landed

- **Funders rail**: Purdue-internal awards collapse to "Various
  Purdue-internal grants", sorted last. 11 entries → 9.
- **Two extractor fixes behind it**: LaTeX `---` is an em dash, and the
  grant SPONSOR was never passed through `_clean` — together they put
  "OpenAI --- Cybersecurity Grant Program" in the rail, which then missed
  its display-name mapping.
- **README + setup.py**: architecture mermaid, the two pipeline rules, the
  four gates, the confidentiality model, and what was adopted from the
  tenure-packet generator. `setup.py` checks and installs nothing without
  `--install`.
- **One key builder**: `make_key` existed three times with three drifted
  stopword sets. All 146 publication and 27 grant keys verified unchanged.

### §P.3 Open

1. ~~ISSTA'27 missing from the CV~~ **— WRONG, retracted.** The entry
   reads `2024, 2025, 2027`; a PC-service line lists MULTIPLE years in one
   field and my check captured only the first. All three of the day's news
   items are in the CV: ISSTA'27, CCS'27, DSN'27. Worth keeping as a
   reminder that a regex over a multi-value field reports a confident,
   specific, wrong answer.
2. **13 packet entries** short a venue acronym or arXiv id; four reports
   have no url at all.
3. **Phase 7 remainder** — service and teaching still read authored YAML.
4. **Phase 8** — delete `davis-web` and the six deprecated microsites.

---

## §Q What is actually grounded, and what only looks it (261221)

Asked directly whether the three surfaces are "fully done", and the honest
answer is no. Verified by classifying every data file by whether it carries a
GENERATED banner, rather than from memory:

| surface | grounded? |
|---|---|
| website publications (`data/publications.yaml`, 2030 lines) | **generated** |
| website funding (`data/funding.yaml`, 269 lines) | **generated** |
| CV publication sections (8 enumerate blocks) | **generated** |
| packet BibTeX | **generated** |
| CV grant sections (5 blocks) | authored |
| website service, teaching, awards, theses, people, vip | authored |
| website news | authored — correctly, it is prose (G-3) |

So roughly 340 records exist in the SSOT and only **publications and grants
flow outward**. Talks (34), awards (31), supervision (60), teaching (12) and
impact (13) were migrated *into* records in Phase 7 part 1 and **nothing reads
them**. A record nothing reads is not a single source of truth; it is a second
copy that happens to be newer. Worth stating plainly because the pipeline
reports fourteen green stages either way.

### Q.1 CV grant sections — Phase 5 remainder, not new scope

Phase 5 said the `.tex` partitions into GENERATED blocks for "publications,
grants, students, service". Only publications were built. The grant records
already exist (27, with sponsor, number, role, dates, and the amounts the
website deliberately does not publish), and the CV's `\GrantEntry` /
`\ShortGrantEntry` macros are already parsed well enough to have extracted
them — so this is the exporter half of work whose ingest half is done.

Two frictions known in advance, both found while extracting:
- 20 of 26 `\GrantEntry` calls in the CV are **commented out**, and the list is
  rendered three times behind `\ifAnnualReview`. A regenerating exporter must
  preserve which variant is live, not flatten them.
- The CV numbers internal grants `IG-`, external `G-`, gifts `GK-`. The
  numbering is positional and load-bearing; `site_funding.py` already had to
  learn this after giving a Purdue-internal award a `G-` id and inflating the
  external count.

### Q.2 Order of the remainder

1. CV grant sections (Q.1) — ingest done, records exist, highest ratio.
2. Website service + teaching from records — closes the drift class that
   started this project, and the records are already written.
3. Phase 8 decommission — last, because it deletes the fallbacks.
