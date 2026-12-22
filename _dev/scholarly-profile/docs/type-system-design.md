# Type-system design: driving the pyright ceiling to 0

Closes the decisions that TODO item **M3** ("drive the pyright ceiling to 0,
1210 now") would otherwise force each per-file dispatch to invent for itself.
The conversion runs as ~13 independent dispatches on one working tree; the
point of this document is that they reach the same answers without talking to
each other.

Everything numeric below was measured on 261222 against the live tree
(`pyright 1.1.409`, Python 3.14.4, 1210 errors / 14 warnings, `python3 -m
pytest` 1013 passed + 2 skipped). Where a claim is an estimate, it says so.

---

## §0. The premise correction — read this first

**The brief for this work said the cascade comes from `yaml.safe_load`
returning `Any`. That is wrong, and acting on it would produce the wrong
conversion.**

Pyright's `reportUnknown*` family does **not** fire on an *explicitly
declared* `Any`. Measured, in a scratch project at `typeCheckingMode:
strict`:

```python
def takes_str(s: str) -> int: return len(s)

def explicit_any(d: dict[str, Any]) -> int:
    return takes_str(d["title"])        # 0 errors

def from_safe_load(p: str) -> int:
    doc = yaml.safe_load(p)            # typeshed declares -> Any
    return takes_str(doc["title"])     # 0 errors
```

Both are clean. `load_mapping -> dict[str, Any]` is therefore already a
complete stop, and the `Any` entering from `safe_load` costs nothing on its
own.

What the 1210 errors actually are:

| rule | n | what it really means |
|---|---|---|
| `reportUnknownVariableType` | 377 | a local bound from a `dict[Unknown, Unknown]` |
| `reportUnknownMemberType` | 329 | 195 of them are literally `Type of "get" is partially unknown` |
| `reportUnknownArgumentType` | 296 | that value passed onward |
| `reportMissingTypeArgument` | 64 | 57 are `Expected type arguments for generic class "dict"` |
| `reportUnknownParameterType` | 49 | `Type of parameter "rec" is partially unknown` |
| 10 other rules | 95 | genuine findings — see §6 |

The source is the project's **own bare `dict` / `list[dict]` annotations** —
the 62 that `pyrightconfig.json`'s comment block already names. `def
build(cv_records: list[dict], cfg: dict) -> dict:` makes every `.get` on
those parameters a `dict[Unknown, Unknown].get`, and `Unknown` *does*
propagate where `Any` does not.

**This has a dangerous consequence the plan must forbid up front.** A crude
mechanical widening — regex `list[dict]` → `list[dict[str, Any]]`, `: dict` →
`: dict[str, Any]` across 17 files, nothing else — was measured at:

```
  1210 -> 580 errors   (52% of the ceiling, 17 files, zero safety gained)
```

So the ratchet can be more than half "won" by an agent that types nothing. A
dispatch that reports a large drop is not thereby doing the work.

> **Convention C-0 (binding).** Widening a bare `dict`/`list[dict]` to
> `dict[str, Any]` is permitted **only** at the surfaces §2 names as
> deliberately schemaless. Everywhere else, a bare `dict` annotation on a
> record, a record collection, or a registry must be replaced by the
> corresponding `_schema` type, not by `Any`. A reviewer checks the diff for
> `Any`, not the error count.

### What a correct conversion looks like, measured

`generator/export/cv_tex.py` was converted in a scratch copy as a pilot:
~15 edits — typed signatures (`rec: Publication`, `roster: dict[PersonKey,
Person]`, `venues: dict[VenueKey, Venue]`), `tex_escape(s: object)`,
`re.Match[str]`, the `in`-guard idiom of C-3, and one `_schema` fix
(`Venue.years` keyed by `Year`). Result:

```
  147 -> 1 error      (the 1 is one more `in`-guard site)
```

No `Any` added. That is the shape every dispatch should produce.

---

## §1. Decision — `total=False` stays; `Required[]` is rejected

**Decision.** Keep every record TypedDict `total=False`. Do **not** introduce
`Required[]` / `NotRequired[]`. Solve the ergonomics with a *guard idiom*
instead (convention C-3 below).

**Reason.** Pyright narrows a `total=False` TypedDict on a `in` test.
Measured:

```python
class P(TypedDict, total=False):
    title: str

def f(p: P) -> str:
    if "title" in p:
        return p["title"]       # reveal_type -> "str"; 0 errors
    return p.get("title", "")   # reveal_type -> "str"; 0 errors
```

So `rec["title"]` is *already* available where title is guaranteed — it just
has to be guarded by `if "title" in rec:` rather than `if rec.get("title"):`.
The complaint that drove the question ("`total=False` forces `.get()` at every
read") is an idiom problem, not a type problem, and costs a one-line change
per site rather than a schema change.

Against `Required[]`, three things, the third decisive:

1. **It makes a claim about data, in the place that claims shape.** The live
   tree's publication records are `key`/`type`/`title`/`authors`/`year`/`_cv_id`
   at 146/146 — but `build/cv-records.json`, the *same* kind of record one
   stage earlier, is `year` at 138/146, because 8 CV entries carry no parseable
   year. A `Required[Year]` would make the migration's own inputs
   un-typeable with the type that describes its outputs. `profiles/example/`
   and any fork carry no such guarantee at all.
2. **It breaks every incremental builder.** All three migrations build a record
   by progressive assignment — `migrate/publications.py:154` is
   `rec: dict = {"type": kind, "title": c["title"]}` and fills `authors`,
   `key`, `year` later. Under `Required[key, type, title, authors]` that
   literal is an error on line 1 of the builder, and the only escape is a
   `cast` at ~12 sites — i.e. you trade 7 read-site errors for 12 casts, and a
   `cast` in a builder is precisely the thing §2 bans.
3. **The payoff is 7 errors.** `reportTypedDictNotRequiredAccess` is 7 of
   1210, and the pilot showed the `in` idiom clears them.

**Rejected alternative.** `Required[key, type, title, authors]` on
`Publication`, `Required[key, title, sponsor]` on `Grant`, `NotRequired` for
the rest — mirroring the existing `REQUIRED` dict. Rejected for reasons 1–3.

### `REQUIRED` — keep it, do not derive it, do not delete it

`REQUIRED` in `_schema.py` answers *"which fields does every record in the
live tree actually carry?"*. The TypedDict answers *"which fields may a record
carry at all?"*. Those are different propositions, checked at different times
(the first against 146 files by `test_records.py`, the second at author time),
and the whole reason for decision §1 is that we are refusing to collapse them.

Do add the cheap join between them, since a fact now lives in two places:

> **[LINT]/[FIX] — assert `set(REQUIRED[k]) ⊆ <field names of the matching
> TypedDict>`** for each of the four kinds, via
> `typing.get_type_hints(Publication).keys()`. One test in `test_records.py`.
> Without it, a typo in `REQUIRED` names a field the shape does not have and
> `test_publication_has_the_fields_every_exporter_reads`
> (`tests/test_records.py:152`) fails for a reason that is about the table,
> not about the data.

---

## §2. Decision — narrow once, in `_schema.py`, by `isinstance` + `cast`

**Decision.** Keep the existing pattern and *extend* it: all narrowing happens
in `_schema.py`, in a loader, as a shape check followed by `cast`. No
third-party validator. No narrowing at call sites.

New loaders to add, each measured against the live files (field counts in
§7):

| loader | returns | current callers |
|---|---|---|
| `load_grants(dir)` | `list[Grant]` | `export/site_funding.py` (which today wrongly calls `load_publication`) |
| `load_venue_registry(path)` | `VenueRegistry` | `ingest/venue_match.py`, the `stat_conflicts` key no type covers |
| `load_roster_document(path)` | `RosterDocument` | `ingest/roster.py` (reads `proposed_merges_PENDING_REVIEW`, which `load_roster` drops) |
| `load_site_reference(path)` | `SiteReference` | `migrate/{publications,grants}.py`, `ingest/{grants,roster}.py`, `export/site_{publications,funding}.py`, `test_promotion_policy.py` |
| the three JSON loaders | see §3 | 10 sites |

**Reason, and why not pydantic.**

- The dependency is not the cost. The cost is that a pydantic model would
  become a *second* home for the record vocabulary — and this project has
  `_keys.py` and `_titles.py` precisely because two drifted copies of a shared
  definition is its recurring defect shape. `_schema.py` must stay the single
  place a field name is spelled.
- A single validation policy would contradict a documented design decision.
  The pipeline deliberately wants *different* strictness per surface:
  `publication` records should fail loud on a bad field, while
  `ingest/purdue_tiering.py` states the opposite in its own comment —
  *"transcription stays faithful so one typo in a 1,766-row sheet cannot block
  the pipeline. Strictness lives in the resolver."* A validator at the loader
  cannot honour both without a per-surface config, which is the config a
  hand-written loader already is.
- The validator already exists and is better than a generic one.
  `tests/test_records.py` checks the live tree with domain messages
  ("another advisor's thesis", "patent duplicated", "key does not match
  filename") that no schema engine produces. It runs in 3.1 s over 1013 tests.
- Fresh-checkout risk: `pydantic 2.14.1` is importable on this machine but is
  **not** in `setup.py`'s `PACKAGES`. Adding it means adding it there, and
  `setup.py` exists to tell a fork what it needs.

**Rejected alternatives.**

- **`TypeGuard` / `TypeIs` per record.** A `TypeGuard[Publication]` whose body
  is `isinstance(doc, dict)` is a lie with a type annotation on it; one that
  checks every field is a hand-rolled validator, i.e. the option above with
  more surface. Rejected.
- **Narrowing at call sites.** Spreads `cast` to ~45 loader call sites, each
  invisible to the next reader.
- **pydantic / attrs / msgspec.** Above.

> **Convention C-1 (binding).** `cast` to a record type appears **only** in
> `generator/_schema.py`. A dispatch that wants a `cast` to `Publication`,
> `Grant`, `Person`, `Venue`, `CvRecord`, … in a stage file is asking for a
> loader; add the loader. `cast` to a *module-local* working shape, inside the
> module that defines it, is fine.

### The surfaces that stay `dict[str, Any]`, deliberately

Not every YAML in this tree is ours, and pretending otherwise is the dishonest
version of typing it:

| surface | why it stays `Any` |
|---|---|
| the tenure `config.yaml` (`$TENURE/config.yaml`) | another repo's schema; we read `students`, `advisors`, `venues` out of it and nothing guarantees the rest |
| `profiles/*/venues/private/*.yaml` — the document SET | 3 files, 11 distinct top-level keys — `davis-ranks.yaml` carries ranks/overrides, `venue_aliases.yaml` carries resolved/tracks/unmatched. Genuinely unrelated documents sharing a filename pattern |
| `ingest/venue_match.py`'s prior-decisions file (its own `--out`, re-read) | a human-edited decision log whose shape is "whatever a reviewer wrote last" |
| `tools/typecheck.py`'s `pyright --outputjson` parse | pyright's schema, not ours; see §6 |

> **AMENDED 261222, on a finding from dispatch G7a.** The row above originally
> covered the private scheme documents wholesale, and that conflated two
> different things. The document SET is a union, as stated. But
> `venue_match.py --scheme` defaults to **`purdue.yaml` specifically**, which
> our own `ingest/purdue_tiering.py` writes one stage earlier with a declared
> shape. Reading our own output as `Any` is the omission §2 exists to prevent,
> not the decision it sanctions.
>
> So `TieringScheme` / `TieringVenue` / `VenueTranscription` / `VenueOverride`
> moved into `_schema.py` — plain TypedDicts with no openpyxl dependency, so
> the consumer pays nothing at runtime and the `TYPE_CHECKING`-only import
> G7a proposed is unnecessary — and `load_tiering_scheme()` VALIDATES the keys
> rather than asserting them, because the three documents are not
> interchangeable and "wrong scheme file" would otherwise be
> indistinguishable from "scheme with no venues".
>
> This was the one sanctioned `Any` that cost something concrete: `tier` is the
> field separating FSE as *Fast Software Encryption* (3) from FSE as
> *Foundations of Software Engineering* (1) — and the tiering stage reports
> exactly that ambiguity on every run. Two underscore-prefixed shapes were
> renamed public in the move, for the reason G1 gave: a symbol two modules
> import is not private.

These four keep `dict[str, Any]` **with an inline comment naming this section**
— so the next reader can tell a decision from an omission.

---

## §3. Decision — the `build/*.json` boundary gets typed, and it is the cheapest win in the tree

**Decision.** Add `CvRecord`, `CvActivity`, `CvGrant`, `ReconcileReport` to
`_schema.py` with `load_cv_records` / `load_cv_activities` / `load_cv_grants`
loaders. The `build/site-baseline.json` snapshot stays `dict[str, Any]` (it is
`{page path: rendered text}`, a mapping with no schema beyond that).

**Reason.** There are exactly **10** `json.loads` sites, over 4 artifacts,
and unlike the YAML these are a *closed* contract: one in-repo producer, one
or more in-repo consumers, no hand editing. That makes them the one place in
the tree where a type is purely upside.

| artifact | producer | consumers |
|---|---|---|
| `build/cv-records.json` (146 rows) | `ingest/cv_tex.py` | `ingest/venues.py`, `ingest/roster.py`, `ingest/reconcile.py`, `migrate/publications.py`, `gate/coverage.py` |
| `build/cv-activities.json` (150) | `ingest/activities.py` | `ingest/roster.py`, `migrate/activities.py`, `gate/coverage.py` |
| `build/cv-grants.json` (27) | `ingest/grants.py` | `migrate/grants.py`, `gate/coverage.py` |
| `build/reconcile.json` | `ingest/reconcile.py` | report only |
| `build/site-baseline.json` | `gate/site_render_gate.py` | itself |

`gate/coverage.py` is the argument clincher. Its `FLOORS` table is keyed on
field-name *strings* — `("build/cv-records.json", "records with a venue",
"venue", 128)` — and `count()` does `d.get(field)`. Rename a field in
`ingest/cv_tex.py` and the floor silently counts zero of something, which is
exactly the "clean run that lost data" the gate exists to catch. A typed
`CvRecord` is what lets that table be checked against the shape.

**Rejected alternatives.** Leaving them `Any` (gives up the only closed
contract in the pipeline). A JSON Schema file plus runtime validation —
a second source of truth for a shape whose producer is one function in one
file; the stable-lint-reads-meta-files rung is not worth climbing when the
producer *is* the meta-file.

> **Measured caveat, must be in the brief.** `build/reconcile.json`'s work
> rows carry a field named **`in`** — a Python keyword. `ReconcileWork` must
> use the functional form:
> `ReconcileWork = TypedDict("ReconcileWork", {"key": str, "in": list[str], "title": str}, total=False)`.
> The class form will not parse.

---

## §4. Decision — adopt the five string NewTypes fully; fix `Year`; leave `NormTitle` at one site

**Decision.**

| type | verdict | adoption surface |
|---|---|---|
| `RecordKey`, `PersonKey`, `VenueKey`, `SiteId`, `CvId` | **adopt fully** | TypedDict fields (already), the ~10 key-*producing* function return types, and the **key position** of every registry dict (`dict[PersonKey, Person]`, `dict[VenueKey, Venue]`) |
| `Year` | **keep, and fix the inconsistency** | wrap at the one parse site; key `Venue.years` by `Year` |
| `NormTitle` | **keep, adopt at exactly one site** | `_titles.norm_title(...) -> NormTitle` |
| — | **do not** adopt on ordinary parameters | `tex_escape(s: object)`, `slug(s: object)`, `bib_escape(s: object)` stay untyped-by-key |

**The cost, measured, not estimated.** A `NewType` in a TypedDict field makes
a bare-`str` write an error — verified:

```python
rec["venue"] = vk          # vk: str   -> error: Could not assign item in TypedDict
rec["venue"] = VenueKey(vk)                                      # ok
f({"year": 2026, "venue_short": "CCS"})   # -> error: dict[str, int | str] not assignable
f({"year": Year(2026), "venue_short": "CCS"})                    # ok
```

So adoption costs a constructor call at every **producer** and every
**literal**. The producers are few and already centralised:

- `ingest/roster.py: key_for()` → `PersonKey` (1)
- `ingest/venues.py: venue_key()` → `VenueKey` (1)
- `_keys.py: compose()` → `RecordKey` (1); `slug()` stays `str`, it is a
  general sanitiser
- `make_key()` in `migrate/{publications,grants,activities}.py` → `RecordKey` (3)
- `cv_id` in `ingest/cv_source.py` (today `ingest/cv_tex.py`; renamed in D0)
  → `CvId` (1); `_site_id` from the site reference → `SiteId` (1)

~8 sites. The literal cost is ~7 fixture dicts in `tests/test_cv_export.py`
plus a handful in `tests/test_records.py`.

**Reason to pay it.** The one defect class this project has actually paid for
is a join-key confusion — `_schema.py`'s own docstring records a draft of
`test_records.py` comparing `SiteId` against `CvId` and "finding" 56 split
works, every one spurious. Those two are the same shape and different
meanings; nothing but a distinct name can catch it, and the cost is 8
constructor calls. That is the cheapest control in this document.

**Why `Year` survives but needs a fix.** `_schema.py` is internally
inconsistent today: `Publication.year: Year` but `Venue.years: dict[int,
VenueYear]`. The pilot hit it as a real error — at
`export/cv_tex.py:158` (`venue = (yrs.get(rec.get("year")) or {}) …`),
`Argument of type "Year | None" cannot be assigned to
parameter "key" of type "int"`. Fix `Venue.years: dict[Year, VenueYear]` in
the prelude; then wrap at the single parse site in
`ingest/cv_source.py` (`rec["year"] = Year(int(nums[0]))`, and the `'YY`
fallback beside it). The documented reason — the CV's venue tag derives its
two-digit suffix arithmetically, so a `"2026"` string must not pass — still
holds.

**Rejected alternatives.**

- **Demote everything to bare `str`.** Makes the `SiteId`/`CvId` confusion
  untypeable again, which is the stated reason `_schema.py` exists. Rejected.
- **Confine NewType to "the few genuine join keys" and drop the rest.** All
  five *are* join keys: `RecordKey` joins the packet's page cache,
  `PersonKey` joins author slots to the roster, `VenueKey` joins the registry
  (and `_schema.py` records the website once storing a display string in that
  slot and the exporter silently dropping it), and `SiteId`/`CvId` are the
  pair the whole file was written for. There is no subset to cut.
- **Adopt on every parameter.** Would push key types into text helpers
  (`tex_escape`, `bib_escape`) that legitimately take anything. Adoption is on
  **return types, TypedDict fields, and dict key positions** — nowhere else.

---

## §5. Per-dispatch work breakdown

### Ground rules for every dispatch

1. **Never run `python3 tools/typecheck.py`.** It rewrites
   `tools/typecheck-ceiling.json` whenever the count drops, and parallel
   dispatches would race on that file and on each other's partial trees.
   Dispatches verify with **`pyright`** directly, scoped to their own files:
   `pyright generator/export/cv_tex.py` (and read the count for those paths out
   of `pyright --outputjson`). The **orchestrator** runs
   `python3 tools/typecheck.py` once, on main, after each group lands, and
   commits the lowered ceiling with it.
2. **Green gates before declaring done:** `python3 -m pytest` from the repo
   root (1013 passed, 2 skipped — any other number is a regression), and
   `python3 build.py --only <the stage this file is>` for a stage file.
   Not the full `build.py` — it is ~35 s and touches external checkouts.
3. **Stay inside your file list.** Shared-helper changes belong to the prelude;
   if you find you need one, stop and report rather than editing a file another
   dispatch owns.

### D0 — prelude (sequential, alone, nothing parallel with it)

Everything cross-cutting, so that no later dispatch has to answer it twice.

**Files:** `generator/_schema.py`, `pyrightconfig.json`, `build.py`,
`setup.py`, plus one-line touches to the 21 other files that call
`__doc__.split`, plus the rename below.

1. **`_schema.py` corrections** (details and measured field counts in §7):
   `Grant` rebuilt from the 27 live records; `Person` split into the persisted
   `Person` and the in-flight `RosterPerson`; `Venue.short: str | None`;
   `Venue.years: dict[Year, VenueYear]`; `VenueRegistry`, `RosterDocument`,
   `MergeProposal`, `SiteReference`, `SiteRefPublication`, `SiteRefGrant`,
   `CvRecord`, `CvActivity`, `CvGrant`, `ReconcileReport`, `ActivityRecord`;
   the new loaders from §2 and §3.
2. **`pyrightconfig.json`:** delete the `"//"` key (pyright prints `Config
   contains unrecognized setting "//"` on **every** run today — see §6);
   move the prose to a sibling `README` line or this document;
   `pythonVersion` → `"3.14"`; add `"tools"` to `include`.
3. **The `__doc__` codemod, 23 sites.** `description=__doc__.split("\n")[0]`
   → `description=(__doc__ or "").split("\n")[0]`. `__doc__` is `str | None`.
   Purely mechanical; doing it once is the point — 23 dispatches would
   otherwise invent 23 spellings (a module-level `_DESC`, a helper import, a
   `# pyright: ignore`, `__doc__ or ""` with the `or` in a different place).
4. **`generator/gate/no_private_tracked.py:70` — real bug, 1 line.** It calls
   `_load_mapping`; the module imports `load_mapping`. See §6 finding 4.
5. **The `cv_tex` module-name collision.** Rename
   `generator/ingest/cv_tex.py` → `generator/ingest/cv_source.py`; update the
   `"cv"` stage argv in `build.py` and the `import cv_tex` in
   `ingest/activities.py:43` and `ingest/grants.py:102`. See §6 finding 11 for
   why no `extraPaths` ordering fixes it and why the **ingest** side is the one
   to rename (`tests/test_architecture_lint.py` exempts
   `export/cv_tex.py` *by filename* from the GENERATED-banner rule).
6. **Pin the two signatures the migrations import from roster**, so Wave 2 can
   start without waiting on G2's internals:
   `key_for(name: str) -> PersonKey` and
   `supervision_relationship(subsection: str) -> SupervisionRelationship | None`.

**Expected clearance:** ~35 (11 owned in `build.py`+`setup.py`, 21 `__doc__`
elsewhere, 1 NameError, 2 from the rename). Its real job is to unblock
everything else.

### Wave 1 — four dispatches, file-disjoint, after D0 lands

| id | files | errors now | notes |
|---|---|---|---|
| **G1** | `ingest/cv_source.py` (48), `ingest/activities.py` (28), `ingest/grants.py` (52) | **125** | **Must be one dispatch.** `activities.py` and `grants.py` import `cv_source`'s `_COMMENT`, `_clean`, `_args_at` — the 11 `reportPrivateUsage` errors. Resolve by **renaming them public** (`COMMENT`, `clean`, `args_at`): a symbol two other modules import is not private, and the underscore is the lie. Owns `CvRecord`/`CvActivity`/`CvGrant` *producers* and the `Year(...)` wrap. Also `ingest/cv_source.py:208` `a["equal_contribution"] = True` needs `a: Author = {"name": name}`. |
| **G2** | `ingest/roster.py` | **182** | Alone: biggest file, and a library for both migrations. Owns `RosterPerson` (the in-flight shape: `role: str \| None`, plus `works`/`note`/`degree_level`/`relationship`/`supervision`/`merged_from`) and `MergeProposal`. Must honour the D0 signature pins. |
| **G3** | `export/cv_tex.py` (147), `tests/test_cv_export.py` (4) | **150** | One dispatch: the test imports `_year_slot` and pins its argument shape, so the fixture literals change with the signature. **Piloted — 147→1 is reproducible.** Will hit §6 finding 10 (`edition`/`note`/`url`); report, do not invent. |
| **G4** | `ingest/purdue_tiering.py` | **50** | Alone, and a different problem class: openpyxl's typeshed stubs give `cell.value` an 11-member union (`str \| bool \| float \| int \| Decimal \| CellRichText \| datetime \| date \| time \| timedelta \| DataTableFormula \| ArrayFormula`). Fix with two narrowing helpers — `_cell_str(row, i) -> str \| None`, `_cell_int(row, i) -> int \| None` — that **raise** on an unexpected type, and annotate the nested `def cell(name)`. Do **not** suppress: a silently-wrong type here is the documented FSE-tier-3-vs-1 failure. |

### Wave 2 — six dispatches, after G2 lands (the migrations import roster)

| id | files | errors now | notes |
|---|---|---|---|
| **G5a** | `migrate/publications.py` | **100** | The copy-loop file: 3 loops of the `for f in ("year", …): rec[f] = c[f]` form, plus 27 indexed accesses. See C-4 — those loops type-check **only** while the tuple stays unannotated and the source stays `Any`-valued. |
| **G5b** | `migrate/grants.py` (28), `migrate/activities.py` (44) | **70** | `activities.py` writes five record kinds through one generic loop over `act.items()`. Type as **one** `ActivityRecord` TypedDict (`total=False`, with `type: Literal["talk","course","award","impact","supervision","mentoring"]`), **not** a 5-way union — the writer is one loop and a union would need a `cast` per branch. |
| **G6a** | `export/packet_bib.py` (48), `export/site_publications.py` (41) | **87** | `site_publications.py:97` uses `load_mapping`, the only exporter bypassing the typed loader — switch to `load_publication`. |
| **G6b** | `export/site_funding.py` (24), `export/install_site_data.py` (16) | **38** | `site_funding.py:48` loads **grant** records with `load_publication` — switch to the new `load_grants`. That one change is what finding 8's two errors are. |
| **G7a** | `ingest/venues.py` (70), `ingest/venue_match.py` (57) | **125** | One dispatch: `venues.py` writes the registry, `venue_match.py` reads it; they share the `VenueRegistry` shape. `venue_match`'s prior-decisions re-read stays `dict[str, Any]` per §2. |
| **G7b** | `ingest/reconcile.py` | **58** | Owns `ReconcileReport`/`ReconcileWork` and the keyword-field caveat from §3. |

### Wave 3 — two dispatches, last

| id | files | errors now | notes |
|---|---|---|---|
| **G8** | `gate/coverage.py` (18), `gate/no_private_tracked.py` (23), `gate/site_render_gate.py` (22), `gate/cv_render_gate.py` (14) | **72** | One dispatch — small and same-directory. `coverage.py` consumes the §3 JSON types and its `FLOORS` field-name strings should be checked against them. `site_render_gate.py`'s `list[tuple[str, object]]` becomes a tagged union of two `NamedTuple`s (`LineBlock`, `ListBlock`) so the `wk == "line"` branch narrows — that is the only place `object` is load-bearing and it accounts for 7 of its errors. `cv_render_gate.py` is mostly `CompletedProcess` → `CompletedProcess[str]`. |
| **G9** | `tests/test_records.py` (118), `tests/test_architecture_lint.py` (2), `tests/test_identity.py` (1) | **119** | **Last.** `test_records.py` derives `PUBLICATION_TYPES` from `export/cv_tex.SECTION_OF` (so it depends on G3 and on D0's rename) and asserts over every record kind (so it depends on every `_schema` type being final). Its two raw `yaml.safe_load` calls (lines 58, 296, 316) are the only ones left outside `_schema.py` and should move to loaders. Model to copy: `tests/test_promotion_policy.py`, the one file already at **0 errors** using the TypedDicts. |

Per-file counts sum to 1210 with a ±1 overlap where D0's `no_private_tracked`
NameError fix is also inside G8's file set; D0 touches that one line only.

### Coupling index (anything one dispatch can break for another)

| imported | by |
|---|---|
| `generator/_schema.py` | everything except `_keys`, `_titles`, the two render gates, `build.py` |
| `generator/_keys.py` (`STOPWORDS`, `slug`, `compose`, `content_word`) | `migrate/{publications,grants,activities}.py`, `tests/test_identity.py` |
| `generator/_titles.py` (`norm_title`) | `ingest/reconcile.py`, `migrate/{publications,grants}.py`, `export/site_funding.py`, `tests/test_promotion_policy.py` |
| `generator/ingest/roster.py` (`key_for`, `supervision_relationship`) | `migrate/activities.py:27`, `migrate/publications.py:69` — **library, not a stage** |
| `generator/ingest/cv_source.py` (`_COMMENT`, `_clean`, `_args_at`) | `ingest/activities.py:43`, `ingest/grants.py:102` — **inline imports inside functions** |
| `generator/export/cv_tex.py` (`SECTION_OF`, `_year_slot`) | `tests/test_records.py:51`, `tests/test_cv_export.py:12` |
| `tests/conftest.py` (the 6-entry `sys.path` prelude) | every test; **do not reorder it** — see finding 11 |

---

## §6. Shared conventions — paste these into every brief

> **C-0.** Do not widen a record, record collection, or registry annotation to
> `dict[str, Any]` to clear an error. `Any` is permitted only at the four
> surfaces §2 names, with a comment citing §2. (Measured: mechanical widening
> alone clears 630 of 1210 and buys nothing.)
>
> **C-1.** `cast` to a record type lives only in `generator/_schema.py`. Need
> one elsewhere? You need a loader.
>
> **C-2.** Record TypedDicts are `total=False`. Do not add `Required[]` /
> `NotRequired[]`.
>
> **C-3 (the idiom).** When you will index a field, guard with
> **`if "field" in rec:`** — not `if rec.get("field"):`. Pyright narrows the
> first and not the second. When you want a value with a fallback, use
> **`rec.get("field", "")`** (returns `str`, not `str | None`) or
> **`rec.get("field") or ""`**. This is the whole answer to
> `reportTypedDictNotRequiredAccess`; the pilot's last 2 errors were both this.
>
> **MEASURED CORRECTION (G9, 261222).** `.get("typo")` on a TypedDict does NOT
> error under strict -- it yields `Any | None`, single TypedDict and union
> alike. Only `rec["typo"]` errors. The two forms protect different things:
> prefer `in`-guard-plus-subscript wherever the field NAME matters, and reserve
> `.get(..., default)` for where a fallback is genuinely wanted.
>
> **C-4 (copy loops).** `for f in ("year", "pages"): rec[f] = src[f]`
> type-checks **only** because pyright infers `f` as a literal union *and*
> `src[f]` is `Any`. Verified to break if you annotate the tuple
> (`CARRY: tuple[str, ...]`) or if `src` is itself a TypedDict. So: **leave
> those tuples unannotated**, and keep the *source* of a copy loop loosely
> typed (`dict[str, Any]` from the JSON side). Do not "improve" either.
>
> **C-5 (NewType).** Adopt `RecordKey`/`PersonKey`/`VenueKey`/`SiteId`/`CvId`/
> `Year` on **return types, TypedDict fields, and dict key positions** only.
> Wrap at the producer: `return PersonKey(...)`. Never add a key type to a
> general text helper's parameter.
>
> **C-6 (text helpers).** `tex_escape`, `bib_escape`, `slug`, `content_word`,
> `norm_title` already begin with `str(s or "")`. Their parameter is
> **`object`**, not `str` — that is what they actually accept, and it absorbs
> `str | None` from a `.get` without a call-site `or ""`. (Piloted; it removes
> several `reportArgumentType`.)
>
> **C-7 (collections).** `rec: list[dict]` → `list[Publication]`, never
> `list[dict[str, Any]]`. Note: a TypedDict is **not** assignable to
> `dict[str, Any]` (verified) — so `xs: list[dict[str, Any]]; xs.append(rec)`
> fails. It **is** assignable to `Mapping[str, object]`, and `dict(rec)` and
> `yaml.safe_dump(rec)` both type-check. Use those to widen deliberately.
>
> **C-8 (suppressions).** Default against. The only sanctioned form is
> `# pyright: ignore[<specific-rule>]  # <reason>` on the line. Blanket
> `# type: ignore`, file-level `# pyright: basic`, and adding a rule to
> `pyrightconfig.json` with severity `none` are all out. There is exactly one
> sanctioned site in this plan — §6 finding 3.
>
> **C-9 (gates).** `python3 -m pytest` must report **1013 passed, 2 skipped**.
> Verify with `pyright`, never `tools/typecheck.py`.
>
> **C-10 (`re`).** `re.Match` → `re.Match[str]`, `collections.Counter` →
> `Counter[str]`, `subprocess.CompletedProcess` → `CompletedProcess[str]`.
> 64 `reportMissingTypeArgument` are these plus the bare `dict`s.

### What should NOT be typed — one site

Three candidates were considered and two rejected:

1. **openpyxl cell values** (`ingest/purdue_tiering.py`, 11
   `reportAttributeAccessIssue` + 6 `reportArgumentType`). **Rejected as a
   suppression** — type it with raising helpers (G4). This is the input where
   a silently-wrong type is the documented catastrophic failure.
2. **`reportPrivateUsage` ×11** (`ingest/{activities,grants}.py` reaching into
   `cv_source`'s underscored helpers). **Rejected as a suppression** — rename
   them public (G1). The rule is right; the code is wrong.
3. **`tools/typecheck.py`'s parse of `pyright --outputjson`** — **sanctioned.**
   Keep `cast("dict[str, Any]", json.loads(r.stdout))` and
   `cast("list[dict[str, Any]]", doc.get("generalDiagnostics", []))`.
   A TypedDict here would vendor *pyright's* schema into our repo and go stale
   on a pyright upgrade with no signal. Add `"tools"` to `include` (D0) so the
   rest of the file is checked, and keep the two casts with a comment naming
   this item. No `# pyright: ignore` needed — explicit `Any` is silent.

---

## §7. What the code says that contradicts the plan — findings

Verified against the tree on 261222. Several are latent defects, not typing
issues. **A dispatch that hits one of these must report it, not resolve it by
guessing.**

1. **The cascade's root cause is misattributed.** §0. Explicit `Any` is silent
   under strict; `dict[Unknown, Unknown]` from the project's own bare `dict`
   annotations is the source. A mechanical widening measured 1210 → 580.

2. **`pyrightconfig.json` contradicts itself and the run.** Its `"//"` comment
   block says *"basic, not strict, DELIBERATELY as the landing state"* while
   `"typeCheckingMode": "strict"`. `"pythonVersion": "3.13"` against an
   interpreter at 3.14.4. And `"//"` is not a legal pyright key — every run
   prints `Config contains unrecognized setting "//"` to **stderr**, which is
   one config typo away from tripping `tools/typecheck.py`'s
   *"pyright produced no output; is it installed?"* branch and masking a real
   failure as a tooling failure.

3. **`tools/` is not in `include`.** The ratchet tool that enforces the type
   policy is itself unchecked.

4. **Real defect — the confidentiality gate's YAML taint check is dead.**
   `generator/gate/no_private_tracked.py:70` calls `_load_mapping(path)`; the
   module imports `load_mapping` (line 34). `_load_mapping` does not exist, so
   every YAML path raises `NameError` — which the bare `except Exception` on
   line 71 swallows, returning `False` ("not evidence of a leak"). So
   `_has_key` works for `.json` and silently reports *no finding* for every
   `.yaml`. Pyright caught it as the tree's single
   `reportUndefinedVariable`. One-line fix; also worth a test that asserts
   `_has_key` returns `True` on a known private YAML key.

5. **`Grant` is largely fiction.** Declared: `amount_total`,
   `amount_institution`, `amount_own`, `url`, `category`. Measured over the 27
   live records in `profiles/davisjam/grants/public/`:
   `key` 27/27, `role` 27/27, `sponsor` 27/27, `title` 27/27,
   **`total_usd` 27/27**, **`my_share_usd` 27/27**, **`personnel` 27/27**,
   `category` 27/27, `_site_id` 24/27, `start_year` 23/27, `end_year` 20/27,
   `projects` 18/27, `sponsor_short` 16/27, `number` 10/27, `url` 9/27,
   `institution_share_usd` 5/27, `gift_kind` 1/27. The three `amount_*` fields
   **do not occur at all**. `migrate/grants.py` can additionally emit
   `_site_only`, `year` and `amount` on site-only rows (0 today — all 27
   matched).

6. **`Person` describes neither shape it is used for.** Declared: `key`,
   `full_name`, `role`, `spellings`. Measured over the 308 live roster
   entries: `key` 308, `spellings` 308, `role` 308, **`works` 308**,
   `full_name` 73, **`degree_level` 68**, **`relationship` 30**,
   **`supervision` 30**, **`merged_from` 12**, **`note` 9**. And
   `ingest/roster.py` works internally with `role: str | None` (it writes an
   explicit `None` then fills `"collaborator"` at the end), which the persisted
   shape never has. Two shapes, one name — hence `RosterPerson` in D0.

7. **`Venue` is wrong in two ways, one of them an error today.**
   `short: str` but 74/74 live venues include `None` values in that slot.
   `years: dict[int, VenueYear]` while `Publication.year: Year` — the pilot hit
   it as `export/cv_tex.py:161`. Also: the registry document's top level is
   `{venues, stat_conflicts}` and no type covers it; `load_venues` silently
   drops `stat_conflicts`.

8. **`export/site_funding.py` loads grants with `load_publication`** (line 48).
   Two of its errors (`"number" is not a required key in "Publication"` at :81,
   `"category" is not a defined key in "Publication"` at :92) are that bug
   reported as type errors.

9. **`export/site_publications.py` bypasses the typed loader** — `load_mapping`
   at line 97, where every sibling exporter uses `load_publication`. It is the
   reason its errors read `Any | None` rather than TypedDict complaints.

10. **`export/cv_tex.py` reads three fields nothing writes.**
    `rec.get("edition")` (line 208) appears **once in the whole repo** — no
    signature in `ingest/cv_source.SIGNATURES` produces it, no migration
    carries it, no record has it, and no TypedDict declares it. `note` and
    `url` *are* extracted (`BookEntry` → `["authors","year","title","pages",
    "note","url"]`) but `migrate/publications.py`'s carry list (line 206)
    omits them, so the `\BookEntry` branch's last two arguments can never be
    populated from a record. **This is a data question, not a typing
    question** — extend the carry list, or delete the reads. G3 must report it.

11. **The checker and the interpreter disagree about which `cv_tex` a test
    imports.** Two modules are named `cv_tex` (`generator/ingest/`,
    `generator/export/`) and both directories are on the path.
    - *pyright* resolves `import cv_tex` to **ingest/cv_tex.py** —
      `extraPaths` lists `generator/ingest` before `generator/export`. Hence
      `tests/test_records.py:51` *"`SECTION_OF` is not a known attribute of
      module `cv_tex`"* and `tests/test_cv_export.py:12` *"`_year_slot` is an
      unknown import symbol"*: both symbols exist only in the **export**
      module.
    - *CPython* resolves it to **export/cv_tex.py** — `tests/conftest.py`
      inserts all six paths at index 0 in order, so `export` ends up ahead of
      `ingest`. Verified: `cv_tex.__file__` is
      `generator/export/cv_tex.py`, `hasattr(cv_tex, "SECTION_OF")` is `True`.

    **No `extraPaths` ordering fixes this**, because `ingest/activities.py` and
    `ingest/grants.py` need the *other* one. There is also a latent runtime
    landmine: those two import `cv_tex` from inside a function body, after
    `main()` has pushed `generator/ingest` onto the path — which works only
    because no test has yet imported `ingest/activities.extract()`. The first
    one that does will find `cv_tex` already in `sys.modules` as the export
    module and fail with `AttributeError: _COMMENT`. Rename the **ingest** side
    (D0 step 5).

12. **`load_mapping(...) or {}` is dead defence.** `load_mapping` raises
    `SystemExit` when the document is not a mapping, and an empty or truncated
    file parses to `None` — so the `or {}` at
    `migrate/publications.py:141`, `gate/no_private_tracked.py:112`,
    `export/{install_site_data,site_publications}.py` can never fire. Worse,
    the inverse: `prior = load_mapping(a.out) if a.out.is_file() else {}`
    (`ingest/roster.py:298,312`, `ingest/venue_match.py:217`) hard-exits on a
    file that exists but is empty, where the author clearly meant to default.
    Consider a `load_mapping_or_empty(path) -> dict[str, Any]` in `_schema.py`
    and route those six sites through it.

13. **`pydantic 2.14.1` is installed but undeclared.** It is importable on this
    machine and absent from `setup.py`'s `PACKAGES`. Do not read its presence
    as availability.

14. **The copy-loop idiom is load-bearing and fragile.** See C-4. Measured
    both ways.

15. **`tests/test_promotion_policy.py` reads a field the reference does not
    have.** `row.get("eprint")` at line 113 — the pinned
    `_site-reference/publications.yaml` has 142 rows and **no `eprint` field**
    (measured: `id` 142, `type` 142, `title` 142, `authors` 142, `year` 130,
    `venue` 121, `paper_url` 119, `links` 100, … no `eprint`). The branch is
    dead and the test passes on its title fallback. Typing `SiteRefPublication`
    will surface it. Report, don't delete — it may be describing an intended
    field.

16. **Five record kinds have no type at all.** `migrate/activities.py` writes
    `talks/` (34), `teaching/` (12), `awards/` (31), `impact/` (13),
    `supervision/` (60) — 150 records — and nothing in `_schema.py` describes
    them. All six carry `key`/`section`/`subsection`/`type` at 100%;
    `supervision/` additionally carries `who`/`when`/`person`/`name` at 60/60
    with `degree` 30/60, `relationship` 30/60, `unresolved_name` 15/60. Hence
    the single `ActivityRecord` in G5b.

---

## §8. The pyright configuration, and why it says what it says

`pyrightconfig.json` carried this rationale as a `"//"` key, which pyright is
not obliged to understand and does not: every run printed `Config contains
unrecognized setting "//"` to **stderr**, one config typo away from tripping
`tools/typecheck.py`'s *"pyright produced no output; is it installed?"* branch
and reporting a real failure as a tooling failure (§7 finding 2). The key is
gone; the prose lives here, corrected where the tree has since contradicted it.

- **pyright rather than mypy** because pyright is what is installed on this
  machine. The neighbouring tenure-packet generator uses mypy with
  `disallow_untyped_defs`; `reportMissingParameterType: error` plus
  `typeCheckingMode: strict` are the equivalents.
- **`typeCheckingMode: strict`, with a ratchet rather than a clean tree.** The
  original note argued for `basic` "DELIBERATELY as the landing state"
  while the file already said `strict` -- it described a plan the config had
  moved past. The landing state is strict + `tools/typecheck.py`'s
  monotonically-falling ceiling, which makes the direction enforceable today
  and the destination reachable. The note's stated reason (62 bare `dict`
  annotations) was also the correct diagnosis of the cascade, which §0 only
  had to restate because the brief had replaced it with the `safe_load` story.
- **`pythonVersion: "3.14"`**, matching the interpreter. It read `3.13`
  against a 3.14.4 interpreter, which is how a checker and a runtime come to
  disagree about what is legal.
- **`"tools"` is in `include`** so the ratchet tool that enforces the type
  policy is itself checked (§7 finding 3). Its two `cast`s over
  `pyright --outputjson` are the one sanctioned suppression-shaped escape in
  this plan -- see §6 item 3.
- **`extraPaths` lists the five generator directories** because the modules
  import each other by bare name, the way `build.py` invokes them. The order
  is not load-bearing and cannot be made to resolve a duplicate module name;
  see §7 finding 11.
