# Publication record schema

One record per work. Every field below is a fact *about the work*; anything
that is a claim about how the work serves a narrative lives in the website
layer (§J of the Epic), and anything confidential lives in a `private/`
overlay.

Shaped against all three existing sources rather than designed in the
abstract — 139 CV entries, 142 website records, 120 bib entries, reconciled
to 170 distinct works.

```yaml
key: davis2027cheap          # stable, opaque, never renumbered
type: conference             # conference | journal | workshop | magazine
                             # report | book | book-chapter | patent | poster
title: "Cheap Code, Costly Judgment: ..."
authors:                     # ORDERED; order is a fact about the work
  - person: davis-jc
  - person: amusuo-pc
  - person: singla-t
    equal_contribution: true
venue: icse                  # key into the venue registry, not a string
year: 2027
```

## Why each shape

**`key` is opaque and stable.** The CV numbers works positionally
(`\begin{enumerate}[label={[C-\arabic*]}]`), so `C-1` is whichever paper
currently sits first and *every* conference paper renumbers when one is added.
The website's ids are a frozen snapshot of those positions and already drift.
`[C-N]` is therefore DERIVED by the CV exporter at render time, and the record
key never moves.

**`authors` are person keys, not a string.** Three renderings are required
from one fact — the CV underlines mentees and bolds Davis, the website bolds
Davis and nothing else, the packet adds superscript G/U and `#` for advisors.
A formatted string can produce exactly one of them. The CV is the only current
source that encodes roles at all, which is why migration runs CV → records.

**Author ROLE lives on the person, not the paper.** Measured: of 294 people,
289 have one role across every paper. The 5 that vary look like CV slips
rather than real changes — `P. Jajal` is a mentee on 9 papers and a
collaborator on 1. So the roster holds the role, a record MAY override it with
`role:` on an author entry, and the 5 are review items rather than schema
pressure.

**`venue` is a key.** The acceptance rate for a venue-year was retyped on
every sibling paper. Holding it once per venue-year made a new check possible:
across 126 works there are no disagreements, which is only knowable once the
fact has one home.

## Per-type fields

| field | types | source today |
|---|---|---|
| `acceptance_rate`, `acceptance_ratio` | conference, workshop | CV only (74 works) |
| `pages` | most | CV; bib has 32 |
| `award` | any | CV (8 works) + website (6) |
| `volume` | journal, magazine | CV |
| `patent_number`, `patent_status` | patent | website, CV |
| `publisher`, `editors`, `book_title` | book, book-chapter | CV |
| `paper_url`, `slides`, `links` | any | website only (119 URLs, 5 decks) |
| `doi` | any | NONE of the three — fetched at packet build |

The last two rows are the migration's whole argument: no source is a superset,
so a fact added to one is absent from the others until someone retypes it.

## What is deliberately absent

`projects`, `role_in_project`, `program_notes`, `cluster`, `program_titles` —
79 of 142 website records carry these today. They are editorial claims that
change when the narrative is re-argued, and they mean nothing to the CV or the
packet. They move to `website/programs/<id>.yaml`, which owns the programme
definition and its membership list.

`section`, `not_yet_in_cv` — both workarounds for the absence of a stable key,
retired by it.

`tier` — a venue has assignments from several named schemes with different
disclosure status (`core2026` public, `purdue` private), so there is no single
tier field. Exporters name the scheme they consume.
