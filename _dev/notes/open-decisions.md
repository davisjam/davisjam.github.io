# Open decisions on the site

Things waiting on James, as of the last session. Each is a small change whose
*direction* is his call, not a task someone forgot.

## Layout

**The wide-display gutter.** Prose is capped at 64rem (1280px). Measured:

| window | measure | right gutter |
|--------|---------|--------------|
| 1440px | 1036px  | 70px (cap does not bind -- laptops unaffected) |
| 1920px | 1280px  | 204px |
| 2400px | 1280px  | 456px |

Letting prose fill its column instead closes the gutter to 70px at 1920, at
~147 characters per line against the current ~133. One value in
`_sass/_research.scss`. The trade is line length against empty frame.

**The navbar is full.** 26px of slack at 1440 with a programme slug expanded,
so a seventh top-level link collapses it to a hamburger on a laptop. That is
why `/undergraduate-research/` is reached from People and Research rather than
the nav. The lever, if it should be in the nav, is shortening the expanded
programme slug.

## Records

**Three VIP semesters are inferred, not read.** PeaTMOSS -> Fall 2023 and
PTMTorrent -> Fall 2022 (MSR closes submissions the preceding autumn); the
TensorFlow Model Garden report -> Spring 2021 (arXiv, July 2021). Reasoning is
recorded per entry in `_dev/data/vip.yaml`. Everything else on that page was
read off a document.

**The Handbook has two titles.** The site calls it "Software Engineering
Handbook"; CV-42 calls it "The Software Engineer's Handbook: A Judgment and
Decision-Making Approach". Decide which is canonical.

**R-19 has no news item.** "How Do Coding Agents Optimize Software and Report
Performance Validation?" was added from CV-42 to restore prefix parity, but no
announcement was written.

**News pronouns.** The 2026 student items are written pronoun-free ("Sofia
defends the MSc thesis") because the records do not state pronouns and a name
is not evidence. Say which to use and they read more naturally.

**JAWs W-4..W-9** still need the long/short partition James mentioned.

## Repos

**Six research-programme repos plus davis-web are ready to delete**, verified
safe: the site regenerates itself from `_dev/` (OBL-SELF-001), and the three
standing OBL-LINK-001 errors are stale builds inside those repos, which clear
when they go.

**`data/cv-extract.json` still holds the old `book/index.html` stub** and R-8's
former title. It is a snapshot of the published CV, so it is left alone
deliberately -- but it is the one record that disagrees with the others.
