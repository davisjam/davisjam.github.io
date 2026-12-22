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

```mermaid
flowchart LR
  subgraph sources["Sources (hand-authored)"]
    CV["Overleaf CV<br/><code>.tex</code>"]
    SITE["website YAML"]
    TEN["tenure config<br/>roster, ranks"]
    XLS["Purdue tiering<br/><code>.xlsx</code>"]
  end

  subgraph ingest["Ingest — faithful transcription, no matching"]
    I1["cv_source"]
    I2["grants"]
    I3["activities"]
    I4["purdue_tiering"]
  end

  subgraph records["Records — the source of truth"]
    R1["publications/"]
    R2["grants/"]
    R3["people/ roster"]
    R4["venues/ registry"]
    R5["talks, awards,<br/>teaching, supervision"]
  end

  subgraph exporters["Exporters — each owns its rendering"]
    E1["site_publications"]
    E2["site_funding"]
    E3["cv_tex"]
    E4["packet_bib"]
  end

  subgraph out["Outputs"]
    O1["davisjam.github.io"]
    O2["the CV's .tex"]
    O3["packet BibTeX"]
  end

  CV --> I1 & I2 & I3
  SITE --> I1
  TEN --> I3
  XLS --> I4
  I1 --> R1 & R4
  I2 --> R2
  I3 --> R3 & R5
  I4 --> R4
  R1 --> E1 & E3 & E4
  R2 --> E2
  R3 & R4 --> E1 & E3 & E4
  E1 & E2 --> O1
  E3 --> O2
  E4 --> O3
```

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
