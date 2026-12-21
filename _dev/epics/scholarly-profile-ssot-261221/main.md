# scholarly-profile-ssot-261221 — one record set behind the CV, the website, and the promotion packet

**Status:** blocked-user (Phase 1 dispatch gated on the §G calls below)
**Dispatch posture:** dispatch-ready once §G is answered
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

**Phase 5 — CV exporter.** The `.tex` is partitioned into GENERATED blocks
(publications, grants, students, service — overwritten every build) and
AUTHORED blocks (biosketch, research statement — never touched). Overleaf stays
editable for the prose that has no record representation, and one-way
record→Overleaf push handles everything else. No two-way sync.

**Phase 6 — Promotion exporter.** Port the tenure packet generator onto the new
schema; `--include-private`. Its BibTeX becomes a generated export, not a
source.

**Phase 7 — Remaining record types.** Grants, teaching, service, students,
news, talks, awards, patents.

**Phase 8 — Decommission.** Delete `davis-web`, `data/cv-extract.json`, the
`_dev/` mirror, the `section:` field, `not_yet_in_cv`, and the six deprecated
research microsite repos.

---

## §G Open questions for the user

**G-1 — Does the CV's visual output change?** Rendering the CV from records
means the exporter emits the macro calls. Byte-identical output is achievable
but constrains the schema to whatever the current macros express. Cheaper and
more honest: accept small formatting differences and gate on *content* parity.
Which?

**G-2 — Acceptance rates and page counts.** The CV carries them (`21.8`,
`321/1,469`, `13`); the site does not. They are real scholarly facts and belong
in the records. Several carry `% TODO: possibly inaccurate` comments in the
`.tex`. Migrate as-is and flag, or verify during migration?

**G-3 — Where does the news feed live?** It is the one record type with no CV
or packet consumer — it exists only for the website. Keep it in the profile
(uniform) or in `website/` (honest about its single consumer)?

**G-4 — Private-by-default for unpublished work?** Your lifecycle diagram has
records moving `private/ → public/` on acceptance. That is clean, but the site
currently announces acceptances the day they happen and lists technical reports
and preprints — all public well before any packet. Confirm that `private/`
means *confidential* (evaluations, internal budgets, personnel) rather than
*unpublished*, or the website loses its news feed.

**G-5 — Repo name and public timing.** `scholarly-profile`? And public from the
first commit, or private until the migration is done and the records are clean?
