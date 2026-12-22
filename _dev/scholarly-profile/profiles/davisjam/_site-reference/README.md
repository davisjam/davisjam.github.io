# Pinned site reference

The website data as it stood **before** the SSOT cutover, frozen here as the
exporters' `--reference` input.

## Why this exists

The exporters carry editorial fields the records do not model yet — `projects`
tags, `cluster`, `program_notes`, `role_in_project`, prose `note` — from a
reference copy of the website data, so a diff isolates what the migration
changed instead of drowning it in everything not yet migrated.

That reference used to be the **live** `data/publications.yaml`, which is also
where the exporter WRITES. Once the live file became generated, the exporter
was reading its own output: every install carried forward only the fields that
survived the previous one, and the set shrank each time.

It is not a hypothetical. Two consecutive installs reported **8** entry-level
changes and then **126**, and all three `omit_from_page` flags were lost —
re-publishing two works a human had chosen to hide. The repo's own
OBL-PUBS-001 obligation caught it; nothing in this project did.

A pinned input breaks the loop: the reference cannot change as a side effect
of running the pipeline, so the same records always produce the same output.

## Updating it

Deliberately, by hand, when a field genuinely moves into the records — then
delete it from here, because a field in both places has two owners. Never by
copying the generated file back: that re-creates the loop this prevents.

Source: `davis-web` commit `3c00b79` ("Mirror the R-16 arXiv reroute"), the
last revision authored before the cutover.
