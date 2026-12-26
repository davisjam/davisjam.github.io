"""Regenerate the CV's publication and grant lists from the records.

The CV is NOT regenerated wholesale. It is partitioned:

    GENERATED   the publication enumerate blocks -- the [C-N], [J-N], [W-N],
                [R-N], [Pa-N], [Ps-N], [B-N], [M-N] lists -- and the three
                grant blocks, [G-N] external, [IG-N] internal, [GK-N] gifts
    AUTHORED    everything else -- the biographical summary, the research
                statement, the teaching narrative, the preamble and macros

Only the generated blocks are rewritten, in place, byte-for-byte around the
edges. The authored prose has no record representation and must never be
touched; that is what keeps Overleaf worth editing in.

Two things make grants unlike publications.

First, the SOURCE had six grant lists, not one: the live block, a Sloan-packet
regrouping behind `\\ifSloanTrim`, and three dead `\\iffalse` copies whose role
convention had already drifted from the live one. Writing the records into all
six would have printed every grant up to four times, so `delete_sloan_mode`
excises the conditional and the dead copies BEFORE anything is generated. That
transform runs against the authored `.tex` and writes only to `build/`; the
Overleaf checkout is never touched by this exporter.

Second, the grant records cannot express everything the CV's grant arguments
carry, and three gaps are load-bearing. `my_share_usd` is an INTEGER, so three
awards split as ".5" lose their half dollar and two gift valuations lose a
parenthetical ("(API credits)"). `role` is "PI" / "Co-PI", so the five
multi-institution entries lose "(Columbia University is lead)". And
`start_year` is absent on four records outright -- `ingest/grants.py` reads the
year out of a cleaned `\\AnnualReviewHighlight{2025}{2025}`, which collapses to
"20252025" and matches no four-digit year (a FINDING against the ingest, not
something this exporter can repair without editing records).

So each argument is DERIVED from the record, and the AUTHORED argument is
carried where it holds strictly more than the record can -- the same editorial
carry `export/site_funding.py` and `export/site_publications.py` already use
for `projects` and `note`. Every carry is counted and printed per field, so
the set is visible rather than silent.

The [X-N] numbering is DERIVED here, from list position, which is what the
CV already does -- `\\begin{enumerate}[label={[C-\\arabic*]}]`. The records
carry stable slugs and say nothing about order, so the ordering rule lives
here: newest first, which is what the CV shows today.

A macro is chosen by which fields the record has, rather than being stored:
an entry with acceptance statistics gets `\\PeerReviewedConferenceEntry`, one
without gets the `NoAcceptanceStats` variant, one with an award gets the
`Award` variant. That decision used to be made by hand at each call site. The
grant blocks choose the same way: `institution_share_usd` is the discriminator
between `\\SingleInstitutionGrant` and `\\MultiInstitutionGrant`, and the 5
records carrying that field are exactly the 5 the CV wrote as multi.
"""

from __future__ import annotations

import argparse
import dataclasses
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import (RetiredCvRecord, load_overlay, Grant, NormTitle, Person, PersonKey,   # noqa: E402  (path set above)
                     Publication, RecordKey, Venue, VenueKey, VenueYear, Year,
                     load_grants, load_publication, load_roster, load_venues)
from _grants import grant_section            # noqa: E402  (path set above)
from _titles import norm_title               # noqa: E402  (path set above)
# The brace-matched argument reader. It lives in `ingest/` because that is
# where the CV is read, and reading the authored arguments is exactly what the
# carry below does -- a second copy of a nesting-aware TeX parser is the
# drift `_titles.py` and `_keys.py` exist to prevent.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "ingest"))
from cv_source import args_at, clean         # noqa: E402  (path set above)

SECTION_RE = re.compile(r"(\\begin\{enumerate\}\[label=\{\[([A-Za-z]+)-\\arabic\*\]\}\])"
                        r"(.*?)(\\end\{enumerate\})", re.S)

# Record type -> the CV section it belongs in.
# A chapter sits in the BOOKS section -- the CV already has
# \BookChapterEntry there. Falling through to the report default put
# "Epilogue: The Computer Engineer as Tool-User" among the technical reports.
#
# Keyed by bare `str`, not `PublicationType`: the lookup is deliberately open
# -- an unrecognised type falls through to the "R" default rather than raising,
# and `tests/test_records.py` derives its closed vocabulary from this table's
# keys as a `set[str]`.
SECTION_OF: dict[str, str] = {"conference": "C", "journal": "J", "workshop": "W",
                              "report": "R", "book": "B", "chapter": "B",
                              "patent": "Pa", "poster": "Ps", "magazine": "M"}


def tex_escape(s: object) -> str:
    """Only what LaTeX actually requires in a text argument."""
    # The full set LaTeX reserves. `$` was missing on the first pass and the
    # CV failed to compile at all: an award string carrying "$50" opened math
    # mode. The extractor UNESCAPES these on the way in (\$ -> $), so the
    # exporter has to put them back, or the round-trip is lossy in a way that
    # only shows up as a fatal TeX error.
    out = str(s or "").replace("\\", r"\textbackslash{}")
    for ch in ("&", "%", "#", "_", "$", "{", "}"):
        out = out.replace(ch, "\\" + ch)
    return out.replace("~", r"\textasciitilde{}").replace("^", r"\textasciicircum{}")


def author_tex(rec: Publication, roster: dict[PersonKey, Person]) -> str:
    """`\\ul{mentee}`, `\\textbf{self}`, plain otherwise -- the CV's own marks."""
    raw = rec.get("authors_raw")
    if not (rec.get("authors") or []) and raw:
        # Better an unmarked author list than none: an entry with no authors
        # at all is worse in a CV than one missing its underlines.
        return tex_escape(str(raw).replace("**", ""))
    out: list[str] = []
    for a in rec.get("authors") or []:
        name = tex_escape(a.get("name") or "")
        pk = a.get("person")
        # `or {}` kept, not replaced by an `in` test: a roster entry that
        # parses to null is a mapping key with no mapping, and the old
        # expression tolerated it.
        person: Person = (roster.get(pk) or {}) if pk is not None else {}
        role = person.get("role")
        if "role" in a and a["role"]:
            role = a["role"]
        if role == "self":
            name = r"\textbf{" + name + "}"
        elif role == "mentee":
            name = r"\ul{" + name + "}"
        if a.get("equal_contribution"):
            name += "*"
        out.append(name)
    if len(out) <= 1:
        return "".join(out)
    if len(out) == 2:
        return f"{out[0]} and {out[1]}"
    return ", ".join(out[:-1]) + f", and {out[-1]}"


# No registry-derived fallback for the venue tag. It was tried and reverted the
# same hour: the registry knows an acronym for every venue, so deriving one puts
# a tag on entries where the author deliberately wrote a plain year, and
# `\AnnualReviewHighlight` always typesets its SECOND argument -- so a derived
# tag CHANGES the rendered CV (116 tags against the authored 81). Inventing a
# venue acronym is the same fidelity violation as inventing alt text.
#
# The real fix was upstream: carry the extracted `venue_short` onto the record
# in migrate/publications.py. Absence of the field is authored intent, and the
# `{year}{year}` form preserves it.


def year_slot(rec: Publication) -> str:
    r"""The CV's year argument: a venue tag where one is known, else the year.

    `\VenueTag{2026}{CCS}` renders "CCS'26", deriving the suffix from the year
    rather than repeating it. The literal form stated the year twice and the
    two drifted -- one entry carried EMSE'26 beside a year argument of 2027.

    Three cases, deliberately distinguishable in the output rather than
    collapsed:

      acronym known        \VenueTag[ Demo]{2019}{SIGMOD}  -> SIGMOD'19 Demo
      acronym DISPUTES     \AnnualReviewHighlight{2027}{EMSE'26}
        the year           kept literal, because which of the two is right is
                           a question about the publication
      no acronym           \AnnualReviewHighlight{2026}{2026}
                           absence is authored intent; a registry-derived tag
                           would invent 35 the author never wrote
    """
    year = rec.get("year")
    short = rec.get("venue_short")
    if not year:
        return ""
    if not short:
        return r"\AnnualReviewHighlight{" + str(year) + "}{" + str(year) + "}"
    # The migration strips a MATCHING year off the acronym; one that survives
    # here disagreed with the record and was left alone on purpose.
    if re.search(r"'\d{2}", str(short)):
        return r"\AnnualReviewHighlight{" + str(year) + "}{" + tex_escape(short) + "}"
    track = rec.get("venue_track")
    opt = "[" + tex_escape(track) + "]" if track else ""
    return r"\VenueTag" + opt + "{" + str(year) + "}{" + tex_escape(short) + "}"


def entry_tex(rec: Publication, venues: dict[VenueKey, Venue],
              roster: dict[PersonKey, Person]) -> str:
    """One `\\item \\Macro{...}` line, macro chosen by populated fields."""
    # A record may carry a TeX-specific rendering the plain title cannot
    # express -- C-13 is "ZTD" with a subscript "JAVA", which flattens to
    # "ZTD-JAVA" in plain text. Emitted verbatim: it is already LaTeX.
    title_tex = rec.get("title_tex")
    title = title_tex if title_tex else tex_escape(rec.get("title"))
    authors = author_tex(rec, roster)
    sec = SECTION_OF.get(rec.get("type", ""), "R")

    vk = rec.get("venue")
    # The CV's OWN wording. `venue_display` is the CV's; the website's lives in
    # `venue_display_site` and is read only by the site exporter.
    #
    # The two genuinely differ: the site writes "Empirical Software Engineering
    # (EMSE) (also appeared at ICSE Journal-First)" and, for a work it still
    # lists as a preprint, "arXiv" where the CV names the journal that accepted
    # it. One field held both and the site's overwrote the CV's.
    #
    # The registry was tried as the source here and is WORSE: its per-year
    # full_name is keyed by venue, and several ICSE-family venues share a key,
    # so 2027 ICSE papers came out as ICSE-SEET and USENIX Security as
    # "SECURITY".
    venue = rec.get("venue_display") or rec.get("venue_name") or ""
    if not venue and vk and vk in venues:
        yrs = venues[vk].get("years") or {}
        ryear = rec.get("year")
        vy: VenueYear = (yrs.get(ryear) or {}) if ryear is not None else {}
        venue = vy.get("full_name") or ""
    venue = tex_escape(venue)

    yr = year_slot(rec)

    if sec in ("C", "W"):
        rate = tex_escape(rec.get("acceptance_rate") or "")
        ratio = tex_escape(rec.get("acceptance_ratio") or "")
        pages = tex_escape(rec.get("pages") or "")
        award = rec.get("award")
        if award:
            return (r"\item \AwardPeerReviewedConferenceEntry{" + title + "}{" + authors +
                    "}{" + venue + "}{" + yr + "}{" + rate + "}{" + ratio + "}{" + pages +
                    "}{" + tex_escape(award) + "}")
        macro = ("PeerReviewedConferenceEntry" if rate
                 else "PeerReviewedConferenceEntryNoAcceptanceStats")
        return (r"\item " + "\\" + macro + "{" + title + "}{" + authors + "}{" + venue +
                "}{" + yr + "}{" + rate + "}{" + ratio + "}{" + pages + "}")
    if sec in ("J", "M"):
        kind = "Journal" if sec == "J" else "Magazine"
        # The macro renders "#3, #4 (#5)". #4 is the citation locator:
        # "32(20)" where a volume and an article/issue number are both known,
        # the volume alone where only it is, and the YEAR where neither is --
        # which is what the hand-written CV does today, so an entry without
        # volume data renders exactly as before.
        vol, num = rec.get("volume"), rec.get("number")
        if vol and num:
            locator = f"{tex_escape(vol)}({tex_escape(num)})"
        elif vol:
            locator = tex_escape(vol)
        else:
            locator = str(rec.get("year") or "")
        return (r"\item \PeerReviewed" + kind + "Entry{" + title + "}{" + authors +
                "}{" + venue + "}{" + locator + "}{" +
                yr + "}{" + tex_escape(rec.get("pages") or "") + "}")
    if sec == "R":
        return (r"\item \TechReportPublicationEntry{" + title + "}{" + authors +
                "}{" + venue + "}{" + yr + "}")
    if sec == "Pa":
        return (r"\item \PatentEntry{" + title + "}{" + authors + "}{" +
                tex_escape(rec.get("patent_status") or "") + "}")
    if sec == "Ps":
        poster_award = rec.get("award")
        macro = ("ShortAwardPeerReviewedPublicationEntry" if poster_award
                 else "ShortPeerReviewedPublicationEntry")
        tail = "{" + tex_escape(poster_award) + "}" if poster_award else ""
        return (r"\item " + "\\" + macro + "{" + title + "}{" + authors + "}{" + venue +
                "}{" + yr + "}" + tail)
    if rec.get("type") == "chapter":
        return (r"\item \BookChapterEntry{" + authors + "}{" + yr + "}{" + title +
                "}{" + tex_escape(rec.get("editors") or "") + "}{" +
                tex_escape(rec.get("book_title") or "") + "}{" +
                tex_escape(rec.get("edition") or "") + "}{" +
                tex_escape(rec.get("page_range") or rec.get("pages") or "") + "}{" +
                tex_escape(rec.get("publisher") or "") + "}")
    return (r"\item \BookEntry{" + authors + "}{" + yr + "}{" + title + "}{" +
            tex_escape(rec.get("pages") or "") + "}{" +
            tex_escape(rec.get("note") or "") + "}{" + tex_escape(rec.get("url") or "") + "}")


# ---------------------------------------------------------------------------
# Sloan mode, deleted
# ---------------------------------------------------------------------------

# Each excision is anchored on a string that occurs ONCE in the CV, and is
# applied with `count=1` after asserting the anchor matches at most once. An
# anchor that matches nothing is a no-op, which is what makes the transform
# idempotent: run it against a `.tex` Sloan mode has already left and nothing
# happens.
#
# `\ifSloanTrim` survives this. It still guards three live blocks elsewhere --
# the VIP teaching entries, the ReDoS talks, "Other Talks" -- so `\newif
# \ifSloanTrim`, `\ifSloan` and the derivation that pairs them are all still
# referenced and are NOT removed here.
_SLOAN_EXCISIONS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    # The conditional around the external list: two hand-maintained copies of
    # the same 23 grants, one regrouped "Closely related to proposed research"
    # / "Other external research support", one chronological. Keep the \else
    # branch, which is what every non-Sloan build renders. The NOTE above it
    # documents the duplication and goes with it.
    ("external-grants \\ifSloanTrim branch",
     re.compile(r"(?:^% NOTE: the \d+ external grants appear TWICE below"
                r"(?:\n%[^\n]*)*\n)?"
                r"^\\ifSloanTrim\n"
                r".*?\\NewSubPart\{Other external research support\}.*?"
                r"^\\else\n(?P<keep>.*?)^\\fi\n", re.S | re.M),
     r"\g<keep>"),
    # The guard that omits Internal Grants and Gifts in Kind from the packet.
    ("internal-grants \\ifSloanTrim\\else guard",
     re.compile(r"^% Internal Grants and Gifts in Kind are both omitted from the "
                r"Sloan packet\.\n"
                r"^\\ifSloanTrim\\else\n(?P<keep>.*?)"
                r"^\\fi % end of Internal Grants \+ Gifts in Kind[^\n]*\n", re.S | re.M),
     r"\g<keep>"),
)

# A dead grant list. Three `\iffalse` blocks held one each; one of them still
# used `\GrantEntry`, whose role convention ("PI (Co-PI: Aravind Machiry)")
# had drifted from the live list's ("PI" + a personnel argument) -- which is
# what dead code does. Matched by CONTENT, not position: only an `\iffalse`
# block that contains a grant macro is removed, so the five unrelated
# `\iffalse` blocks in the CV are untouched.
_IFFALSE_BLOCK = re.compile(r"^\\iffalse\n(?P<body>.*?)^\\fi\n", re.S | re.M)
_GRANT_MACRO_USE = re.compile(r"\\(?:Single|Multi)InstitutionGrant\b|\\GrantEntry\b")


def delete_sloan_mode(text: str) -> tuple[str, list[str]]:
    r"""Remove the Sloan-packet grant branches and the dead `\iffalse` copies.

    Returns the rewritten text and one line per excision made. Idempotent.
    """
    done: list[str] = []
    for name, pat, repl in _SLOAN_EXCISIONS:
        hits = list(pat.finditer(text))
        if not hits:
            continue
        if len(hits) > 1:
            raise SystemExit(f"{name}: anchor matched {len(hits)} times -- it is "
                             f"meant to be unique, so refusing to guess which")
        text = pat.sub(repl, text, count=1)
        done.append(name)

    # Right-to-left so an earlier block's span stays valid after a later one
    # is cut.
    dead = [m for m in _IFFALSE_BLOCK.finditer(text)
            if _GRANT_MACRO_USE.search(m.group("body"))]
    for m in reversed(dead):
        text = text[:m.start()] + text[m.end():]
        done.append(f"dead \\iffalse grant list ({m.group('body').count(chr(10))} lines)")
    return text, done


# ---------------------------------------------------------------------------
# grants
# ---------------------------------------------------------------------------

# The CV's two live grant macros and the meaning of each positional argument,
# read from the `\newcommand` bodies. `\GrantEntry` is absent on purpose: all
# of its uses were inside the `\iffalse` blocks the deletion above removes, so
# by the time anything is harvested there are none left to read.
GRANT_SIGNATURE: dict[str, tuple[str, ...]] = {
    "SingleInstitutionGrant": ("title", "role", "sponsor", "when",
                               "total_usd", "my_share_usd", "personnel"),
    "MultiInstitutionGrant": ("title", "role", "sponsor", "when", "total_usd",
                              "institution_share_usd", "my_share_usd", "personnel"),
}

_GRANT_ITEM = re.compile(r"\\item\s*\{?\s*\\(" + "|".join(GRANT_SIGNATURE) + r")\b")

# `clean()` in `ingest/cv_source.py` folds TeX punctuation into Unicode on the
# way in. These put it back, so a round trip is lossless. Applied BEFORE
# `tex_escape`, which introduces no backslash of its own on this input.
_TO_TEX: tuple[tuple[str, str], ...] = (
    ("\u2014", "---"), ("\u2013", "--"),
    ("\u201c", "``"), ("\u201d", "''"), ("\u2018", "`"), ("\u2019", "'"),
)

# A year inside an authored `when` argument, used only for ORDERING -- see
# `grant_sort_key`.
_WHEN_YEAR = re.compile(r"\b(\d{4})\b")

# The leading dollar figure of a money argument: "90,723.5" -> 90723,
# "5,000\ (API credits)" -> 5000. The integer the record stores.
_LEAD_MONEY = re.compile(r"(\d[\d,]*)")


@dataclasses.dataclass(frozen=True)
class AuthoredGrant:
    """One grant `\\item` as the authored CV wrote it.

    `section` is the label prefix of the enclosing enumerate, which is how the
    derived section is CHECKED rather than merely trusted: a record the sponsor
    rule sends to a different list than the author did is a hard failure.
    """

    section: str
    position: int
    macro: str
    args: dict[str, str]


def grant_text(s: object) -> str:
    """A record's text as TeX: Unicode punctuation back to TeX, then escaped."""
    out = str(s or "")
    for uni, tex in _TO_TEX:
        out = out.replace(uni, tex)
    return tex_escape(out)


@dataclasses.dataclass(frozen=True)
class AuthoredIndex:
    """The authored grant items, indexed the two ways a record can be joined.

    Two dicts rather than one, because the keys are different kinds: an award
    number is a funder's identifier and a `NormTitle` is a comparison form that
    `_titles.py` makes un-mistakable for a displayable title. Merging them
    would have to widen one of the two back to `str`.
    """

    by_number: dict[str, AuthoredGrant]
    by_title: dict[NormTitle, AuthoredGrant]
    entries: int

    def lookup(self, rec: Grant) -> AuthoredGrant | None:
        """The authored item for `rec`: award number first, then title.

        The award number is preferred where both sides have one -- it is the
        only identifier a funder issues -- and `migrate/grants.py` joins the
        same way.
        """
        if "number" in rec:
            hit = self.by_number.get(rec["number"])
            if hit is not None:
                return hit
        return self.by_title.get(norm_title(rec.get("title")))


def harvest_authored_grants(text: str) -> AuthoredIndex:
    """Index the authored grant items by award number and by title spelling.

    Two title spellings per entry because the two sides write a title
    differently: the CV writes "NSF \\#2541917: CAREER: PTM-SEER: ..." where the
    record holds the award number as a field and the title without the prefix.
    """
    by_number: dict[str, AuthoredGrant] = {}
    by_title: dict[NormTitle, AuthoredGrant] = {}
    entries = 0
    for section_match in SECTION_RE.finditer(text):
        section, body = section_match.group(2), section_match.group(3)
        if section not in ("G", "IG", "GK"):
            continue
        for position, m in enumerate(_GRANT_ITEM.finditer(body)):
            sig = GRANT_SIGNATURE[m.group(1)]
            got = args_at(body, m.end(), len(sig))
            if got is None:
                raise SystemExit(f"[{section}-{position + 1}] \\{m.group(1)} does not "
                                 f"have its {len(sig)} arguments")
            entry = AuthoredGrant(section, position, m.group(1), dict(zip(sig, got[0])))
            entries += 1
            title = clean(entry.args["title"])
            number = re.search(r"\\#\s*([A-Za-z0-9-]+)", entry.args["title"])
            if number:
                by_number.setdefault(number.group(1), entry)
            # `setdefault`, so a later entry whose title happens to normalise
            # the same cannot displace an earlier one -- it is reported as
            # unmatched instead, which is visible.
            for spelling in (title, title.partition(": ")[2]):
                if spelling:
                    by_title.setdefault(norm_title(spelling), entry)
    return AuthoredIndex(by_number, by_title, entries)


def visible_year_text(arg: str) -> str:
    r"""What `\AnnualReviewHighlight{a}{b}` actually typesets: `b`.

    The macro always emits its SECOND argument, highlighted or not, so this is
    what a reader sees. Needed because the authored arguments are inconsistent
    in a way that shows on the page -- `{2024}{2024--2026}` wraps the range and
    `{2024}{2024}-2025` leaves the tail outside, which renders an ASCII hyphen
    where its neighbours render an en dash.
    """
    out, i = "", 0
    while i < len(arg):
        m = re.compile(r"\\AnnualReviewHighlight\s*").match(arg, i)
        if m is None:
            out += arg[i]
            i += 1
            continue
        got = args_at(arg, m.end(), 2)
        if got is None:
            out += arg[i]
            i += 1
            continue
        out += visible_year_text(got[0][1])
        i = got[1]
    return out


def grant_years(rec: Grant) -> str:
    r"""`\AnnualReviewHighlight{2026}{2026--2031}` -- the CV's year argument.

    Wrapped unconditionally, which is a change in SOURCE and not in output: the
    macro highlights only when its first argument equals `\AnnualReviewYear`,
    and typesets the second either way. The author wraps 2023 and later and
    writes the older ones bare; both render the same, and a uniform form means
    the highlight follows the record's year rather than a hand edit.
    """
    start = rec.get("start_year")
    if start is None:
        return ""
    end = rec.get("end_year")
    span = f"{start}--{end}" if end is not None and end != start else str(start)
    return r"\AnnualReviewHighlight{" + str(start) + "}{" + span + "}"


def grant_title(rec: Grant) -> str:
    r"""`NSF \#2541917: CAREER: ...` -- sponsor prefix, award number, title.

    `ingest/grants.py` split the prefix off the title and `migrate/grants.py`
    promoted a gift's funder out of it ("Intel: Gift of Laptops..."); this puts
    both back, which is the half of the round trip that proves the split was
    lossless.
    """
    title = grant_text(rec.get("title"))
    if "gift_kind" in rec:
        return grant_text(rec.get("sponsor")) + ": " + title
    short = rec.get("sponsor_short")
    if not short:
        return title
    number = f" \\#{grant_text(rec['number'])}" if "number" in rec else ""
    return grant_text(short) + number + ": " + title


def grant_money(value: int) -> str:
    return f"{value:,}"


def grant_role_is_narrowed(role: str, authored: str) -> bool:
    """The authored role NAMES this role and says more: "PI (Purdue is lead)".

    The boundary test is what keeps a record that says "PI" from matching an
    authored "Co-PI" -- which would promote a co-investigator to lead.
    """
    return bool(role) and authored.strip() != role and bool(
        re.search(r"(?<![-\w])" + re.escape(role) + r"(?![-\w])", authored))


def grant_item(rec: Grant, authored: AuthoredGrant | None,
               carried: dict[str, list[RecordKey]]) -> str:
    r"""One `\item \SingleInstitutionGrant{...}` / `\MultiInstitutionGrant{...}`.

    Every argument is derived from `rec`. Where the authored argument holds
    strictly more than the record can express AND the record's own value is
    recoverable from it, the authored argument is carried instead and recorded
    in `carried` under its field name.
    """
    key = rec.get("key") or RecordKey("")
    src = authored.args if authored is not None else {}

    def carry(field: str, derived: str, recoverable: bool) -> str:
        """Prefer the authored argument when it is a strict superset."""
        got = src.get(field)
        if got is None or got.strip() == derived or not recoverable:
            return derived
        carried.setdefault(field, []).append(key)
        return got

    multi = "institution_share_usd" in rec
    macro = "MultiInstitutionGrant" if multi else "SingleInstitutionGrant"

    role = grant_text(rec.get("role"))
    years = grant_years(rec)
    args = [
        grant_title(rec),
        carry("role", role, grant_role_is_narrowed(role, src.get("role", ""))),
        grant_text(rec.get("gift_kind") if "gift_kind" in rec else rec.get("sponsor")),
        # No year on the record at all (4 of 27, see the module docstring), or
        # an authored range the record's two integers cannot spell.
        carry("when", years,
              not years or visible_year_text(src.get("when", "")) != visible_year_text(years)),
    ]
    money: tuple[str, ...] = (("total_usd", "institution_share_usd", "my_share_usd")
                              if multi else ("total_usd", "my_share_usd"))
    for field in money:
        value = rec.get(field)
        derived = grant_money(value) if value is not None else ""
        lead = _LEAD_MONEY.search(src.get(field, ""))
        args.append(carry(field, derived,
                          lead is not None and int(lead.group(1).replace(",", "")) == value))
    args.append(grant_text(rec.get("personnel")))
    return r"\item " + "\\" + macro + "".join("{" + a + "}" for a in args)


def grant_sort_key(rec: Grant, authored: AuthoredGrant | None) -> tuple[int, int, str]:
    """Newest first, ties broken by the author's own sequence.

    The year comes from the record where it has one and from the authored
    argument where it does not, because four records lost theirs in the ingest
    and a derived order would move those four out of the years the CV shows
    them in. The tiebreak is the authored POSITION rather than the record key:
    the CV's within-year order is editorial, and it is a fixed point -- this
    exporter reads the order it last wrote, so regenerating twice converges.
    A record with no authored counterpart (a new grant) sorts last within its
    year, where the author can move it.
    """
    year = rec.get("start_year")
    if year is None and authored is not None:
        found = _WHEN_YEAR.search(visible_year_text(authored.args.get("when", "")))
        if found:
            year = Year(int(found.group(1)))
    position = authored.position if authored is not None else 10_000
    return (-(year or 0), position, str(rec.get("key") or ""))


# ---------------------------------------------------------------------------
# the five money totals, computed and PRINTED -- never written into the .tex
# ---------------------------------------------------------------------------

# The CV's footnote defines the three external figures:
#   Total          every award TO PURDUE on which Davis was PI or Co-PI
#   Total as PI    every award to Purdue on which Davis was the PI
#   My total share the funds Davis has managed
# "Award to Purdue" is `institution_share_usd` on a multi-institution award and
# `total_usd` otherwise. The internal and gift totals reconcile EXACTLY under
# this reading; the three external ones do not, and the per-grant table below
# is what lets a human attribute the gap rather than re-deriving it.
CV_CONSTANTS: dict[str, int] = {
    "TotalExternalMoney": 5_262_934,
    "TotalExternalPIMoney": 2_576_026,
    "TotalExternalMyShareMoney": 3_391_251,
    "Internal Grants heading": 234_431,
    "Gifts in Kind heading": 16_478,
}


def to_purdue(rec: Grant) -> int:
    """The award to Purdue: the institution share where one is recorded."""
    share = rec.get("institution_share_usd")
    return share if share is not None else rec.get("total_usd", 0)


def report_totals(by_section: dict[str, list[Grant]]) -> None:
    external = by_section.get("G", [])
    computed: dict[str, int] = {
        "TotalExternalMoney": sum(to_purdue(g) for g in external
                                  if str(g.get("role", "")) in ("PI", "Co-PI")),
        "TotalExternalPIMoney": sum(to_purdue(g) for g in external
                                    if str(g.get("role", "")) == "PI"),
        "TotalExternalMyShareMoney": sum(g.get("my_share_usd", 0) for g in external),
        "Internal Grants heading": sum(g.get("total_usd", 0)
                                       for g in by_section.get("IG", [])),
        "Gifts in Kind heading": sum(g.get("total_usd", 0)
                                     for g in by_section.get("GK", [])),
    }
    print("\n  money, COMPUTED from the records beside the CV's hardcoded constants")
    print(f"    {'figure':30s} {'in the CV':>12s} {'computed':>12s} {'delta':>12s}")
    for name, want in CV_CONSTANTS.items():
        got = computed[name]
        mark = "  reconciles" if got == want else "  UNRECONCILED"
        print(f"    {name:30s} {want:>12,} {got:>12,} {got - want:>+12,}{mark}")
    # The second reading, because it is the one that nearly works and a human
    # attributing the gap needs to see both. Counting the three internal awards
    # and the equipment gift as "awards to Purdue" too -- which the footnote's
    # wording does not exclude -- moves Total to within $88,635 and pushes My
    # share $91,794 PAST the CV's figure. The same adjustment cannot be right
    # for both, so the residue is not a section-boundary question: something in
    # the spreadsheet is counted that the records do not hold, or vice versa.
    everything = [g for section in ("G", "IG", "GK") for g in by_section.get(section, [])]
    with_internal: dict[str, int] = {
        "TotalExternalMoney": sum(to_purdue(g) for g in everything
                                  if str(g.get("role", "")) in ("PI", "Co-PI")),
        "TotalExternalPIMoney": sum(to_purdue(g) for g in everything
                                    if str(g.get("role", "")) == "PI"),
        "TotalExternalMyShareMoney": sum(g.get("my_share_usd", 0) for g in everything),
    }
    print("\n    the same three, counting internal grants and the gift as awards "
          "to Purdue")
    for name, got in with_internal.items():
        want = CV_CONSTANTS[name]
        print(f"    {name:30s} {want:>12,} {got:>12,} {got - want:>+12,}")

    print(f"\n    per-grant breakdown ({len(external)} external, "
          f"{len(by_section.get('IG', []))} internal, "
          f"{len(by_section.get('GK', []))} gift)")
    print(f"    {'record':31s} {'role':6s} {'total':>10s} {'to Purdue':>10s} "
          f"{'my share':>10s}  counted in")
    for section in ("G", "IG", "GK"):
        for g in by_section.get(section, []):
            role = str(g.get("role", ""))
            counts = [section]
            if section == "G" and role in ("PI", "Co-PI"):
                counts.append("Total")
            if section == "G" and role == "PI":
                counts.append("Total as PI")
            if section == "G" and g.get("my_share_usd"):
                counts.append("My share")
            print(f"    {str(g.get('key', '')):31s} {role:6s} "
                  f"{g.get('total_usd', 0):>10,} {to_purdue(g):>10,} "
                  f"{g.get('my_share_usd', 0):>10,}  {', '.join(counts)}")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("tex", type=pathlib.Path)
    ap.add_argument("--records", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/publications/public"))
    ap.add_argument("--venues", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/venues/public/registry.yaml"))
    ap.add_argument("--roster", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/people/public/roster.yaml"))
    ap.add_argument("--grants", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/grants/public"))
    ap.add_argument("--out", type=pathlib.Path, required=True)
    a = ap.parse_args(argv)

    venues = load_venues(a.venues)
    roster = load_roster(a.roster)
    recs = [load_publication(f) for f in sorted(a.records.glob("*.yaml"))]

    # Records the author has RETIRED from the CV: a report whose peer-reviewed
    # version the CV already carries. Declared rather than deleted, because the
    # CV's blocks are generated FROM records that are ingested FROM the CV --
    # a hand deletion is undone by the next regeneration. See
    # publications/omit-from-page.yaml.
    overlay = load_overlay(a.records.parent / "omit-from-page.yaml")
    retired_entries: list[RetiredCvRecord] = overlay.get("retired_cv_records") or []
    retired: set[str] = {str(e.get("key")) for e in retired_entries if e.get("key")}
    if retired:
        # Reported as "N of M still had a record to drop", because a retirement
        # STOPS having one. It holds the work out of this export, the CV ships
        # without it, and since records are ingested FROM the CV the record is
        # then gone -- so a settled retirement filters nothing. Printing only
        # the filtered count read as a contradiction: "0 record(s) retired from
        # the CV: shen2025usage, solarin2026reproducibility".
        before = len(recs)
        recs = [r for r in recs if r.get("key") not in retired]
        dropped = before - len(recs)
        print(f"  {dropped} of {len(retired)} declared retirement(s) still had a "
              f"record to drop; {len(retired) - dropped} already applied in an "
              f"earlier cycle")
        print(f"      retired: {', '.join(sorted(retired))}")

    # Ordered as the CV orders them: newest first. The record's own CV id is
    # used only as a stable tie-break, never as the position.
    by_section: dict[str, list[Publication]] = {}
    for r in recs:
        by_section.setdefault(SECTION_OF.get(r.get("type", ""), "R"), []).append(r)
    for sec in by_section:
        # Newest first, ties broken by the STABLE record key.
        #
        # The tiebreak used to be `_cv_id` -- the positional number this
        # exporter itself reassigns on the very next line -- compared as a
        # STRING, so "C-10" sorted before "C-2". Two faults in one key: each
        # regeneration renumbered the entries, and the following regeneration
        # then sorted by the new numbers, so the CV reshuffled every cycle
        # without converging. It showed up as a 263-line diff in which
        # everything from C-4 down had moved.
        #
        # The record key is derived from author, year and title and never moves,
        # which makes the order a function of the DATA rather than of the
        # previous run's output. Regenerating twice now yields identical bytes.
        by_section[sec].sort(key=lambda r: (-(r.get("year") or 0), str(r.get("key") or "")))

    text = a.tex.read_text()

    # Guard the page-count clause. Every conference macro prints "#N~pages."
    # unconditionally, so a record with no page count -- the three ICSE'27
    # papers, which are accepted but not yet paginated -- rendered a bare
    # "pages." Output is byte-identical where a page count exists; the clause
    # simply disappears where it does not. James sanctioned the exporter
    # owning the macros (261221).
    guarded = 0
    def guard(m: re.Match[str]) -> str:
        nonlocal guarded
        guarded += 1
        return (r"\ifx\relax" + m.group(1) + r"\relax\else " +
                m.group(1) + r"~pages.\fi")
    # The lookbehind makes this IDEMPOTENT, and it was not. The guard's own
    # output -- "\ifx\relax#7\relax\else #7~pages.\fi" -- still contains
    # "#7~pages.", so a second run wrapped it again and a third wrapped that,
    # nesting one \ifx deeper every time. It surfaced only on a round-trip
    # test, because the nesting renders identically; the exporter was quietly
    # rewriting the AUTHORED macro definitions it promises never to touch.
    text, guarded_n = re.subn(r"(?<!\\else )(#\d)~pages\.", guard, text)

    # BEFORE the grants are harvested or generated. The source carried six
    # G-ish lists across the Sloan conditional and three dead `\iffalse`
    # blocks; writing the records into all of them would print every grant up
    # to four times, and the harvest below would read a role convention that
    # drifted years ago.
    before = len(text.splitlines())
    text, excised = delete_sloan_mode(text)

    grants = load_grants(a.grants)
    authored = harvest_authored_grants(text)
    joined: dict[RecordKey, AuthoredGrant | None] = {}
    by_grant_section: dict[str, list[Grant]] = {}
    unmatched: list[str] = []
    misplaced: list[str] = []
    for g in grants:
        key = g.get("key") or RecordKey("")
        hit = authored.lookup(g)
        joined[key] = hit
        section = grant_section(g)
        if hit is None:
            unmatched.append(f"[{section}] {key}")
        elif hit.section != section:
            # The sponsor rule and the author disagree about which list this
            # grant belongs in. Reported, never silently resolved: the two
            # answers put the grant under a different heading and a different
            # running total.
            misplaced.append(f"{key}: record says {section}, CV has {hit.section}")
        by_grant_section.setdefault(section, []).append(g)
    if misplaced:
        raise SystemExit("grant section disagrees with the authored CV:\n  "
                         + "\n  ".join(misplaced))
    for section in by_grant_section:
        by_grant_section[section].sort(key=lambda g: grant_sort_key(
            g, joined.get(g.get("key") or RecordKey(""))))

    rewritten, kept = 0, 0
    carried: dict[str, list[RecordKey]] = {}

    def replace(m: re.Match[str]) -> str:
        nonlocal rewritten, kept
        head, prefix, tail = m.group(1), m.group(2), m.group(4)
        if prefix in by_section:
            rewritten += 1
            items = "\n".join(entry_tex(r, venues, roster) for r in by_section[prefix])
            return f"{head}\n{items}\n{tail}"
        if prefix in by_grant_section:
            rewritten += 1
            # A BLANK LINE between items, which the authored grant blocks have
            # and the publication blocks do not. It is not cosmetic: without
            # the `\par` it supplies, a grant's trailing "Other personnel:"
            # paragraph loses `\parfillskip` and its last line is JUSTIFIED to
            # the margin instead of set ragged. Measured on [IG-2], whose two
            # personnel lines moved 2.65pt while `pdftotext` reported the page
            # identical -- the pixel channel was the only one that saw it.
            items = "\n\n".join(
                grant_item(g, joined.get(g.get("key") or RecordKey("")), carried)
                for g in by_grant_section[prefix])
            return f"{head}\n\n{items}\n\n{tail}"
        kept += 1
        return m.group(0)                     # anything else: AUTHORED

    out = SECTION_RE.sub(replace, text)
    a.out.write_text(out)
    print(f"  {rewritten} block(s) regenerated, {kept} left authored")
    print(f"  {guarded_n} page-count clause(s) guarded against an empty value")
    print(f"  Sloan mode: {len(excised)} excision(s), {before - len(text.splitlines())} "
          f"lines removed")
    for name in excised:
        print(f"    - {name}")
    print(f"  wrote {a.out}  ({len(out.splitlines())} lines, was {before} before excision)")
    for sec, rs in sorted(by_section.items()):
        print(f"    [{sec}-N] {len(rs)} entries")
    for sec in ("G", "IG", "GK"):
        if sec in by_grant_section:
            print(f"    [{sec}-N] {len(by_grant_section[sec])} entries")
    print(f"  grants: {len(grants)} records, {authored.entries} authored items, "
          f"{len(unmatched)} with no authored counterpart")
    for u in unmatched:
        print(f"    NEW {u}")
    print(f"  authored arguments CARRIED (the record cannot express these):")
    for field in sorted(carried):
        print(f"    {field:24s} {len(carried[field])}  {', '.join(carried[field])}")
    report_totals(by_grant_section)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
