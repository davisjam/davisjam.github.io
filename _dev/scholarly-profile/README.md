# scholarly-profile

One set of records behind an academic's **website**, **CV**, and **promotion
packet**. Record a paper once; all three follow.

Built because the same facts lived in three hand-maintained places — an
Overleaf CV, a website's YAML, and a tenure packet's BibTeX — and drifted.
Measured at the start: 170 distinct works across the three sources, and only
99 present in all of them. The bib was 25 entries behind. A journal article
was published under a title that appeared correctly in **none** of them.

## Why one source

Every surface renders the same fact differently, and that is fine — what is
not fine is storing it three times:

| fact | CV | website | packet |
|---|---|---|---|
| an author | `\ul{mentee}`, `\textbf{Davis}` | **Davis** only | superscript `G`/`U`, `#`, `*` |
| a venue | full name + acceptance rate | `ICSE · 2026` | `[ICSE'26]` + tier |
| a paper's number | `[C-1]`, positional | not shown | `C.2.1`, from rank |

So the record holds the **fact**, and each exporter owns its **rendering**.

## Architecture

The diagram below is **generated from `STAGES` in `build.py`** — the same table
the runner executes — so it cannot describe a pipeline the code does not have.
It replaced a hand-drawn one, which for most of this project's life depicted
two stages that `build.py` was not in fact running.

<!-- BEGIN GENERATED: data-flow -->
<!-- GENERATED from the STAGES table in build.py -- do not edit by hand.
     Regenerate:  python3 build.py --write-diagram
     A hand edit fails tests/test_pipeline_model.py. -->

```mermaid
flowchart LR
  subgraph sources["Sources -- hand-authored"]
    x_JamesDavis_CV_tex["JamesDavis_CV.tex<br/><i>external</i>"]
    x_config_yaml["config.yaml<br/><i>external</i>"]
    x__site_reference_publications_yaml["_site-reference/publications.yaml<br/><i>authored</i>"]
    x__site_reference_funding_yaml["_site-reference/funding.yaml<br/><i>authored</i>"]
    x_non_scholar_work_yaml["non-scholar-work.yaml<br/><i>external</i>"]
    x_computer_engineering_tiering_2025_xlsx["computer_engineering_tiering-2025.xlsx<br/><i>external</i>"]
    x_my_papers_full_bib["my_papers_full.bib<br/><i>external</i>"]
    x_publications_title_aliases_yaml["publications/title-aliases.yaml<br/><i>authored</i>"]
    x_data["data<br/><i>external</i>"]
    x_JamesDavis_CV_pdf["JamesDavis-CV.pdf<br/><i>external</i>"]
    x_davisjam_github_io["davisjam.github.io<br/><i>external</i>"]
  end
  subgraph ingest["ingest -- faithful transcription, no matching"]
    s_cv["cv"]
    s_venues["venues"]
    s_activities["activities"]
    s_roster["roster"]
    s_grants["grants"]
    s_tiering["tiering"]
    s_aliases["aliases"]
    s_reconcile["reconcile"]
  end
  subgraph migrate["migrate -- identity decided here"]
    s_activity_records["activity-records"]
    s_publications["publications"]
    s_grant_records["grant-records"]
  end
  subgraph export["export -- each owns its rendering"]
    s_site_pubs["site-pubs"]
    s_site_funding["site-funding"]
    s_packet_bib["packet-bib"]
    s_cv_export["cv-export"]
    s_install_site["install-site"]
  end
  subgraph gate["gate -- a clean run that lost data is a failure"]
    s_coverage["coverage"]
    s_published_cv["published-cv"]
    s_privacy["privacy"]
  end
  subgraph check["check -- the build cannot pass while these are red"]
    s_typecheck["typecheck"]
    s_tests["tests"]
  end
  o_activity_records[/"talks/public<br/>teaching/public<br/>awards/public<br/>impact/public<br/>supervision/public"/]
  s_activity_records --> o_activity_records
  o_aliases[/"venues/private/venue_aliases.yaml"/]
  s_aliases --> o_aliases
  o_reconcile[/"build/reconcile.json"/]
  s_reconcile --> o_reconcile
  o_packet_bib[/"build/packet.bib"/]
  s_packet_bib --> o_packet_bib
  o_cv_export[/"build/cv-regenerated.tex"/]
  s_cv_export --> o_cv_export
  x_JamesDavis_CV_tex --> s_cv
  x_JamesDavis_CV_tex --> s_activities
  x_config_yaml --> s_roster
  x__site_reference_publications_yaml --> s_roster
  x_JamesDavis_CV_tex --> s_grants
  x__site_reference_funding_yaml --> s_grants
  x_non_scholar_work_yaml --> s_grants
  x_computer_engineering_tiering_2025_xlsx --> s_tiering
  x_config_yaml --> s_aliases
  x__site_reference_publications_yaml --> s_reconcile
  x_my_papers_full_bib --> s_reconcile
  x__site_reference_publications_yaml --> s_publications
  x_publications_title_aliases_yaml --> s_publications
  x__site_reference_funding_yaml --> s_grant_records
  x__site_reference_publications_yaml --> s_site_pubs
  x__site_reference_funding_yaml --> s_site_funding
  x_JamesDavis_CV_tex --> s_cv_export
  x_data --> s_install_site
  x_JamesDavis_CV_pdf --> s_published_cv
  x_davisjam_github_io --> s_privacy
  s_cv -->|"build/cv-records.json"| s_venues
  s_cv -->|"build/cv-records.json"| s_roster
  s_activities -->|"build/cv-activities.json"| s_roster
  s_activities -->|"build/cv-activities.json"| s_activity_records
  s_roster -->|"people/public/roster.yaml"| s_activity_records
  s_tiering -->|"venues/private/purdue.yaml"| s_aliases
  s_venues -->|"venues/public/registry.yaml"| s_aliases
  s_cv -->|"build/cv-records.json"| s_reconcile
  s_cv -->|"build/cv-records.json"| s_publications
  s_roster -->|"people/public/roster.yaml"| s_publications
  s_venues -->|"venues/public/registry.yaml"| s_publications
  s_grants -->|"build/cv-grants.json"| s_grant_records
  s_publications -->|"publications/public"| s_site_pubs
  s_venues -->|"venues/public/registry.yaml"| s_site_pubs
  s_grant_records -->|"grants/public"| s_site_funding
  s_publications -->|"publications/public"| s_packet_bib
  s_venues -->|"venues/public/registry.yaml"| s_packet_bib
  s_publications -->|"publications/public"| s_cv_export
  s_grant_records -->|"grants/public"| s_cv_export
  s_venues -->|"venues/public/registry.yaml"| s_cv_export
  s_roster -->|"people/public/roster.yaml"| s_cv_export
  s_site_pubs -->|"build/site-publications.yaml"| s_install_site
  s_site_funding -->|"build/site-funding.yaml"| s_install_site
  s_cv -->|"build/cv-records.json"| s_coverage
  s_activities -->|"build/cv-activities.json"| s_coverage
  s_grants -->|"build/cv-grants.json"| s_coverage
  s_venues -->|"venues/public/registry.yaml"| s_coverage
  s_roster -->|"people/public/roster.yaml"| s_coverage
  s_cv -->|"build/cv-records.json"| s_published_cv
```

<!-- END GENERATED: data-flow -->

Two rules shape the whole pipeline:

- **Ingest never matches.** A transcription step is faithful; identity
  decisions (is this the same work? the same person? the same venue?) happen
  later, explicitly, and a human confirms them. Fuzzy matching is refused —
  the Purdue sheet lists `FSE` as both *Fast Software Encryption* (tier 3)
  and *Foundations of Software Engineering* (tier 1), so a plausible match
  can be off by two tiers in a promotion packet.
- **Exporters adapt, they do not re-implement.** Each emits the input an
  existing generator already consumes, so that generator runs unchanged.
  Rewriting them would mean re-finding every bug they have already fixed.

## Running it

```bash
python3 build.py              # everything, ~35s
python3 build.py --list       # what the stages are
python3 build.py --only cv    # one stage
```

Stages run in dependency order; a failing stage stops the ones downstream
rather than letting them read stale inputs and report success.

## Gates

Four, and each was wrong on first write — only deliberately breaking them
found it:

| gate | what it holds |
|---|---|
| `cv_render_gate` | compiles both CVs, compares `pdftotext` text and page images. Never diffs `.tex` |
| `site_render_gate` | generated pages render the same content; list reordering allowed, nothing else |
| `coverage` | 12 floors. A clean run that lost data is still a failure |
| `no_private_tracked` | no private record or private-derived artifact is tracked, including `git add -f` |

The coverage floors exist because nearly every defect here had one shape: a
change that produced a clean run while silently dropping records or fields.
Record counts stayed plausible; only a floor caught it.

## Confidentiality

`profiles/<id>/<type>/private/` is git-ignored recursively, and the gate
refuses tracked private records rather than trusting the ignore rules. The
Purdue venue tiering lives there; the packet that consumes it is a
private-derived artifact.

A venue carries tiers from **several named schemes** — `purdue` (private),
`davis` (the author's own, private), `core2026` and `csrankings` (public
examples) — because tiering is not one fact. Exporters name the scheme they
consume.

## What came from the tenure-packet generator

That project solved several problems this one would otherwise have
re-derived, and they were adopted rather than rebuilt:

- **the person roster** — `me` / `advisors` / `students` / `canonical_forms`,
  which is how an author string becomes a person
- **the venue vocabulary** — 77 acronyms, full names, and the rank buckets
- **the packet itself** — DOI backfill, author annotation, section
  numbering, RTF emission. `packet_bib.py` feeds it; it is not replaced
- **the school-pack idea** — school-specific translation separated from
  universal academic data, which is why `profiles/` and `schema/` are split

## Layout

```
schema/           what a record is
generator/
  ingest/         sources -> build/   (faithful, no matching)
  migrate/        build/  -> records  (identity decided here)
  export/         records -> outputs
  gate/           the four checks
profiles/<id>/    the records: publications, grants, people, venues, ...
docs/             analyses
build.py          the pipeline
```

## Forking it

Copy `profiles/example/`, point the source paths in `build.py` at your own
CV and data, and run. The exporters assume the CV's macro names; a different
CV template means editing `SIGNATURES` in `generator/ingest/cv_source.py`,
which is a table, not logic.
