"""Members of Congress by Bioguide ID, into ``lake.raw.house.members``: today's and the past's.

Five parts, each a task:

- ``lists``, the Clerk's XML of the current Congress and of Members-elect, and its committee sheet;
- ``directory``, GPO's records of the Congressional Directory, which name the Members of both
  chambers from the 105th Congress to the 117th;
- ``roll_calls``, the roster of the first House roll call of each month and the last of each year;
- ``documents``, the Clerk's lists that are PDFs or pages, every volume of the Congressional
  Directory, and the Biographical Directory of 1774 to 2005 in print;
- ``records``, the Members whom GPO's records name: of each year's History of Bills since 1983, of
  an issue of the Congressional Record a month since 1994, and of committee hearings up to then.

The Biographical Directory online, bioguide.congress.gov, is not asked: its robots.txt refuses us.
See ``docs/sourcing/house/MEM_member_lists.md``.
"""

import io
import json
import re
from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from datetime import date
from itertools import batched
from pathlib import Path
from typing import Final, Literal, get_args
from xml.etree import ElementTree as ET
from xml.etree.ElementTree import Element

import niquests
import polars as pl
from loguru import logger

from dd_scrape._documents import land_documents
from dd_scrape._member_lists import (
    SESSION,
    Listed,
    Page,
    changed,
    documents,
    fetch,
    flat,
    frame,
    land,
    row,
)
from dd_scrape._run import Dataset, Landed, Mode, Run, Subset, Task, landed
from duckdata import SOURCED_AT, current, open_lake
from duckdata.registry import table

type Part = Literal["lists", "directory", "roll_calls", "documents", "records"]
"""What a task lands, and its subset token."""

PARTS: Final[tuple[Part, ...]] = get_args(Part.__value__)
CLERK: Final = "https://clerk.house.gov"
GPO: Final = "https://www.govinfo.gov"
SEATS: Final = 435 + 6
"""Representatives, and the Delegates and the Resident Commissioner, vacant seats included."""
OLDER_LISTS: Final = ("unofficial-119-member-elect-data.xml",)
"""Under ``/xml/lists/`` still, though the Clerk's pages link them no more."""
OLDER_PDFS: Final = (
    *(
        f"member_info/{k}-{n}.pdf"
        for n in (116, 117, 118)
        for k in ("olm", "TTD", "duplicate-names")
    ),
    "member_info/UOLM-119.pdf",
    "member_info/UTTD-119.pdf",
)
"""The same of the PDFs; those of earlier Congresses are gone."""
PAGES: Final = ("Members/ViewVacancies", "Members/ViewMemberOaths")
"""Tabs of the Members page with dates the XML lacks: of a special election, of the secrecy oath."""
BIOGRAPHIES: Final = "GPO-CDOC-108hdoc222"
"""The Biographical Directory of the United States Congress, 1774-2005, printed 2005-01-03."""
FIRST_ROLL_CALLS: Final = 1990
"""The first year whose roll calls the Clerk serves."""
LAST_HEARINGS: Final = 1994
"""The last year whose hearings are read: the Congressional Record online begins with it."""
BATCH: Final = 500
"""Records to a transaction, some ten minutes of asking."""
LAST_ROLL: Final = 999
"""The Clerk lists and links rolls of four digits, 1000 to 1186 of 2007, but answers a 404."""

FILE: Final[Mapping[str, str]] = {
    "@publish-date": "publish_date",
    "title-info/congress-num": "congress_num",
    "title-info/congress-text": "congress_text",
    "title-info/session": "session",
    "title-info/majority": "majority",
    "title-info/minority": "minority",
    "title-info/clerk": "clerk",
    "title-info/weburl": "weburl",
}
MEMBER: Final[Mapping[str, str]] = {
    "statedistrict": "statedistrict",
    "member-info/namelist": "namelist",
    "member-info/bioguideID": "bioguide_id",
    "member-info/lastname": "lastname",
    "member-info/firstname": "firstname",
    "member-info/middlename": "middlename",
    "member-info/sort-name": "sort_name",
    "member-info/suffix": "suffix",
    "member-info/courtesy": "courtesy",
    "member-info/prior-congress": "prior_congress",
    "member-info/official-name": "official_name",
    "member-info/formal-name": "formal_name",
    "member-info/party": "party",
    "member-info/caucus": "caucus",
    "member-info/state@postal-code": "state_postal_code",
    "member-info/state/state-fullname": "state_fullname",
    "member-info/district": "district",
    "member-info/townname": "townname",
    "member-info/office-building": "office_building",
    "member-info/office-room": "office_room",
    "member-info/office-zip": "office_zip",
    "member-info/office-zip-suffix": "office_zip_suffix",
    "member-info/phone": "phone",
    "member-info/elected-date@date": "elected_date",
    "member-info/elected-date": "elected_date_text",
    "member-info/sworn-date@date": "sworn_date",
    "member-info/sworn-date": "sworn_date_text",
    "member-info/footnote-ref": "footnote_ref",
    "member-info/footnote": "footnote",
    "predecessor-info@cause": "predecessor_cause",
    "predecessor-info/pred-lastname": "predecessor_lastname",
    "predecessor-info/pred-firstname": "predecessor_firstname",
    "predecessor-info/pred-middlename": "predecessor_middlename",
    "predecessor-info/pred-official-name": "predecessor_official_name",
    "predecessor-info/pred-formal-name": "predecessor_formal_name",
    "predecessor-info/pred-title": "predecessor_title",
    "predecessor-info/pred-memindex": "predecessor_memindex",
    "predecessor-info/pred-sort-name": "predecessor_sort_name",
    "predecessor-info/pred-party": "predecessor_party",
    "predecessor-info/pred-vacate-date@date": "predecessor_vacate_date",
    "predecessor-info/pred-vacate-date": "predecessor_vacate_date_text",
    "predecessor-info/pred-footnote-ref": "predecessor_footnote_ref",
    "predecessor-info/pred-footnote": "predecessor_footnote",
}
CHANGED_SEAT: Final = frozenset(
    c for c in MEMBER.values() if c.startswith(("footnote", "predecessor_"))
)
"""The columns null but where a seat changed hands in the Congress."""
ASSIGNMENT: Final = ("statedistrict", "bioguide_id", "kind", "code", "rank", "leadership")
COMMITTEE: Final[Mapping[str, str]] = {
    "@comcode": "comcode",
    "@type": "type",
    "committee-fullname": "fullname",
    "@com-header-text": "header_text",
    "@com-room": "room",
    "@com-zip": "zip",
    "@com-zip-suffix": "zip_suffix",
    "@com-building-code": "building_code",
    "@com-phone": "phone",
    "ratio/majority": "ratio_majority",
    "ratio/minority": "ratio_minority",
}
SUBCOMMITTEE: Final[Mapping[str, str]] = {
    "@subcomcode": "subcomcode",
    "subcommittee-fullname": "fullname",
    "@subcom-room": "room",
    "@subcom-zip": "zip",
    "@subcom-zip-suffix": "zip_suffix",
    "@subcom-building-code": "building_code",
    "@subcom-phone": "phone",
    "ratio/majority": "ratio_majority",
    "ratio/minority": "ratio_minority",
}
SHEET: Final[Mapping[str, str]] = {
    "Committee Name": "committee_name",
    "Committee Code": "committee_code",
    "Committee Type": "committee_type",
    "Parent Committee": "parent_committee",
    "Address": "address",
    "City": "city",
    "State": "state",
    "Zip Code": "zip_code",
    "Telephone": "telephone",
    "Website": "website",
}

MODS_BY: Final = {"identifier": "type", "url": "displayLabel"}
EDITION: Final[Mapping[str, str]] = {
    "extension/accessId": "package_id",
    "titleInfo/title": "title",
    "extension/congress": "congress",
    "extension/congress@years": "congress_years",
    "extension/session": "session",
    "originInfo/edition": "edition",
    "originInfo/dateIssued": "date_issued",
    "extension/closeDate": "close_date",
    "extension/isDigitized": "is_digitized",
    "extension/isInterim": "is_interim",
    "extension/isCurrentEdition": "is_current_edition",
    "originInfo/publisher": "publisher",
    "physicalDescription/digitalOrigin": "digital_origin",
    "physicalDescription/extent": "extent",
    "classification": "sudocs",
    "identifier[ILS system id]": "ils_system_id",
    "identifier[isbn]": "isbn",
    "identifier[former package identifier]": "former_package_id",
    "identifier[preferred citation]": "preferred_citation",
    "extension/waisDatabaseName": "wais_database_name",
    "extension/dateIngested": "date_ingested",
    "recordInfo/recordCreationDate": "record_creation_date",
    "recordInfo/recordChangeDate": "record_change_date",
    "extension/congDoc@type": "cong_doc_type",
    "extension/congDoc@congress": "cong_doc_congress",
    "extension/congDoc@number": "cong_doc_number",
    "extension/congCommPrint@chamber": "cong_comm_print_chamber",
    "extension/congCommPrint@congress": "cong_comm_print_congress",
    "extension/congCommPrint@number": "cong_comm_print_number",
    "location/url[PDF rendition]": "pdf_url",
    "location/url[Text rendition]": "text_url",
}
EDITION_OPTIONAL: Final = frozenset(
    {"session", "edition", "isbn", "wais_database_name", "text_url"}
    | {c for c in EDITION.values() if c.startswith("cong_")}
)
EDITION_SAME: Final[Mapping[str, str | None]] = {
    "@version": "3.3",
    "@schemaLocation": None,
    "@ID": None,
    "typeOfResource": "text",
    "genre": "government publication",
    "genre@authority": "marcgt",
    "language/languageTerm": "eng",
    "language/languageTerm@type": "code",
    "language/languageTerm@authority": "iso639-2b",
    "extension/collectionCode": "CDIR",
    "extension/category": "Directories of Organizations and Officials",
    "extension/branch": "legislative",
    "originInfo/dateIssued@encoding": "w3cdtf",
    "originInfo/issuance": "continuing",
    "originInfo/frequency": "Biennial",
    "originInfo/frequency@authority": "marcfrequency",
    "physicalDescription/note": "deposited",
    "physicalDescription/note@type": "source content type",
    "classification@authority": "sudocs",
    "identifier[uri]": None,
    "identifier[local]": None,
    "accessCondition": "fdlp",
    "accessCondition@type": "GPO scope determination",
    "extension/docClass": "CDIR",
    "extension/editionId": "CDIR",
    "extension/congDoc": "",
    "extension/congCommPrint": "",
    "recordInfo/recordCreationDate@encoding": "w3cdtf",
    "recordInfo/recordChangeDate@encoding": "w3cdtf",
    "recordInfo/recordContentSource": "DGPO",
    "recordInfo/recordContentSource@authority": "marcorg",
    "recordInfo/recordIdentifier": None,
    "recordInfo/recordIdentifier@source": "DGPO",
    "recordInfo/recordOrigin": "machine generated",
    "recordInfo/languageOfCataloging/languageTerm": "eng",
    "recordInfo/languageOfCataloging/languageTerm@type": "code",
    "recordInfo/languageOfCataloging/languageTerm@authority": "iso639-2b",
    "location/url[PDF rendition]@access": "raw object",
    "location/url[Text rendition]@access": "raw object",
}
"""What every record says alike, checked and not landed; ``None``: an ID or address of the record
itself, which its ``package_id`` spells."""
GRANULE: Final[Mapping[str, str]] = {
    "extension/accessId": "granule_id",
    "titleInfo/title": "title",
    "titleInfo/partName": "part_name",
    "extension/granuleClass": "granule_class",
    "extension/subGranuleClass": "sub_granule_class",
    "extension/state": "state",
    "extension/state@type": "state_type",
    "extension/state@population": "state_population",
    "subject/hierarchicalGeographic/state": "state_name",
    "subject/hierarchicalGeographic/territory": "territory_name",
    "extension/graphicsInPDF": "graphics_in_pdf",
    "extension/searchTitle": "search_title",
    "identifier[former granule identifier]": "former_granule_id",
    "identifier[preferred citation]": "preferred_citation",
    "location/url[Content Detail]": "details_url",
    "location/url[PDF rendition]": "pdf_url",
    "location/url[HTML rendition]": "html_url",
}
GRANULE_OPTIONAL: Final = frozenset(
    {"part_name", "sub_granule_class", "state", "state_type", "state_population", "state_name"}
    | {"territory_name", "graphics_in_pdf"}
)
GRANULE_SAME: Final[Mapping[str, str | None]] = {
    "@type": "constituent",
    "@ID": None,
    "@href": None,
    "subject/hierarchicalGeographic/country": "United States of America",
    "identifier[uri]": None,
    "location/url[Content Detail]@access": "object in context",
    "location/url[PDF rendition]@access": "raw object",
    "location/url[HTML rendition]@access": "raw object",
}
DIRECTORY_MEMBER: Final[Mapping[str, str]] = {
    "extension/congMember@bioGuideId": "bioguide_id",
    "extension/congMember@authorityId": "authority_id",
    "extension/congMember@chamber": "chamber",
    "extension/congMember@congress": "congress",
    "extension/congMember@party": "party",
    "extension/congMember@state": "state",
    "extension/congMember@type": "member_type",
    "name/namePart": "display_name",
    "name/affiliation": "affiliation",
    "extension/congMember/name[parsed]": "name_parsed",
    "extension/congMember/name[authority-fnf]": "name_first_last",
    "extension/congMember/name[authority-lnf]": "name_last_first",
    "extension/biography": "biography",
    "extension/district": "district",
    "extension/zipcodes": "zipcodes",
    "extension/constituents": "constituents",
    "extension/constituents@year": "constituents_year",
}
DIRECTORY_MEMBER_OPTIONAL: Final = frozenset(
    {"bioguide_id", "authority_id", "party", "name_first_last", "name_last_first", "biography"}
    | {"district", "zipcodes", "constituents", "constituents_year"}
)
DIRECTORY_MEMBER_SAME: Final[Mapping[str, str | None]] = {
    "name@type": "personal",
    "name/role/roleTerm": "other",
    "name/role/roleTerm@type": "text",
    "name/description": "United States Congress Member",
}

RECORD: Final[Mapping[str, str]] = {
    ":extension/:accessId": "package_id",
    ":extension/:collectionCode": "collection",
    ":titleInfo/:title": "title",
    ":titleInfo/:partNumber": "part_number",
    ":originInfo/:dateIssued": "date_issued",
    ":extension/:docClass": "doc_class",
    ":extension/:chamber": "chamber",
    ":extension/:congress": "congress",
    ":extension/:session": "session",
    ":physicalDescription/:extent": "pages",
    ":location/:url[@displayLabel='PDF rendition']": "pdf_url",
}
"""By its path, ``:`` for the namespace; whatever more a record has, its ``extension`` keeps."""
MENTION: Final[Mapping[str, str]] = {
    "@bioGuideId": "bioguide_id",
    "@chamber": "chamber",
    "@congress": "congress",
    "@party": "party",
    "@state": "state",
    "@role": "role",
    "name[parsed]": "name_parsed",
    "name[authority-fnf]": "name_first_last",
    "name[authority-lnf]": "name_last_first",
}

ROLL_CALL: Final[Mapping[str, str]] = {
    "majority": "majority",
    "committee": "committee",
    "congress": "congress",
    "session": "session",
    "chamber": "chamber",
    "rollcall-num": "rollcall_num",
    "legis-num": "legis_num",
    "amendment-num": "amendment_num",
    "amendment-author": "amendment_author",
    "vote-question": "vote_question",
    "vote-type": "vote_type",
    "vote-result": "vote_result",
    "action-date": "action_date",
    "action-time": "action_time",
    "action-time@time-etz": "time_etz",
    "vote-desc": "vote_desc",
    "vote-totals/totals-by-vote/yea-total": "yea_total",
    "vote-totals/totals-by-vote/nay-total": "nay_total",
    "vote-totals/totals-by-vote/present-total": "present_total",
    "vote-totals/totals-by-vote/not-voting-total": "not_voting_total",
}
ROLL_CALL_OPTIONAL: Final = (
    "chamber",
    "committee",
    "legis_num",
    "amendment_num",
    "amendment_author",
)
"""``chamber``, or ``committee`` in its place where the House sat as one."""
OTHER_TOTALS: Final = (
    "vote-totals/totals-by-party-header",
    "vote-totals/totals-by-party",
    "vote-totals/totals-by-candidate",
)
"""Counts of the roster by party, and by candidate for Speaker, which its rows give."""
TOTALS: Final = ("yea_total", "nay_total", "present_total", "not_voting_total")
RECORDED: Final[Mapping[str, str]] = {
    "legislator@name-id": "name_id",
    "legislator@sort-field": "sort_field",
    "legislator@unaccented-name": "unaccented_name",
    "legislator@party": "party",
    "legislator@state": "state",
    "legislator@role": "role",
    "legislator": "name",
    "vote": "vote",
}


def without(values: Mapping[str, str], same: Mapping[str, str | None]) -> dict[str, str]:
    """``values`` but for those of ``same``, a ``ValueError`` where one says anything else."""
    for path, value in same.items():
        if value is not None and values.get(path, value) != value:
            raise ValueError(f"{path} is {values[path]!r}, not {value!r}")
    return {path: value for path, value in values.items() if path not in same}


def lists(run: Run, mode: Mode) -> list[Landed]:
    """Every XML of Members that the Clerk serves, and the sheet of its committees.

    ``ValueError`` unless a file has every seat of the House once, no Bioguide ID twice and no
    assignment to a committee it does not list.
    """
    into = run.dir("house.members")
    site: str = fetch(f"{CLERK}/Members", into).body.decode()
    linked: list[str] = sorted(set(re.findall(r"/xml/lists/([\w.-]+\.xml)", site)))
    if "MemberData.xml" not in linked:
        raise ValueError(f"{CLERK}/Members links {linked}, not MemberData.xml")
    read: dict[str, list[pl.DataFrame]] = {}
    for name in dict.fromkeys((*linked, *OLDER_LISTS)):
        try:
            page = fetch(f"{CLERK}/xml/lists/{name}", into)
        except niquests.exceptions.HTTPError as e:
            if name in linked or e.response is None or e.response.status_code != 404:
                raise
            logger.warning(f"{name}: no longer served; the lake keeps what it landed")
            continue
        root = ET.fromstring(page.body)
        header = row(flat(root, skip=("members", "committees")), FILE)
        published: date = date.strptime(header["publish_date"] or "", "%B %d, %Y")
        members, assigned = list[dict[str, str | None]](), list[dict[str, str | None]]()
        for member in root.iterfind("members/member"):
            members.append(
                row(flat(member, skip=("committee-assignments",)), MEMBER, optional=CHANGED_SEAT)
            )
            for place in member.iterfind("committee-assignments/*"):
                code: str = {"committee": "comcode", "subcommittee": "subcomcode"}[place.tag]
                assigned.append(
                    {"statedistrict": members[-1]["statedistrict"]}
                    | {"bioguide_id": members[-1]["bioguide_id"], "kind": place.tag}
                    | row(
                        {k: v for k, v in flat(place).items() if k},
                        {f"@{code}": "code", "@rank": "rank", "@leadership": "leadership"},
                        optional=("code", "leadership"),
                    )
                )
        committees, subcommittees = list[dict[str, str | None]](), list[dict[str, str | None]]()
        for committee in root.iterfind("committees/committee"):
            committees.append(
                row(flat(committee, skip=("subcommittee",)), COMMITTEE, optional=("header_text",))
            )
            subcommittees += [
                {"comcode": committees[-1]["comcode"]} | row(flat(sub), SUBCOMMITTEE)
                for sub in committee.iterfind("subcommittee")
            ]
        ids: list[str] = [i for m in members if (i := m["bioguide_id"])]
        codes = {c["comcode"] for c in committees} | {c["subcomcode"] for c in subcommittees}
        if (
            len(members) != SEATS
            or len({m["statedistrict"] for m in members}) != SEATS
            or len(set(ids)) != len(ids)
            or not all(re.fullmatch(r"[A-Z]\d{6}", i) for i in ids)
        ):
            raise ValueError(f"{name}: not {SEATS} seats, each with a Member of its own or vacant")
        if stray := {a["code"] for a in assigned} - codes - {None}:
            raise ValueError(f"{name}: assignments to {sorted(map(str, stray))}, not listed")
        for target, rows, columns in (
            ("member_files", [header], FILE.values()),
            ("members", members, MEMBER.values()),
            ("committee_assignments", assigned, ASSIGNMENT),
            ("committees", committees, COMMITTEE.values()),
            ("subcommittees", subcommittees, ("comcode", *SUBCOMMITTEE.values())),
        ):
            read.setdefault(target, []).append(frame(rows, columns, page, published, filename=name))
        logger.info(f"{name}: {len(ids)} Members and {SEATS - len(ids)} vacant seats")
    page = fetch(f"{CLERK}/Committees/ExcelCommitteeData", into)
    sheet: pl.DataFrame = pl.read_excel(
        io.BytesIO(page.body), sheet_id=1, schema_overrides=dict.fromkeys(SHEET, pl.String())
    )
    if sheet.columns != [*SHEET]:
        raise ValueError(f"the committee sheet has the columns {sheet.columns}")
    if sheet.is_empty():
        logger.warning("the committee sheet lists none; the lake keeps what it landed")
    offices: pl.DataFrame = frame(
        sheet.rename(SHEET).with_columns(pl.all().fill_null("")).to_dicts(),
        SHEET.values(),
        page,
        page.as_at.date(),
        filename="Committee Data.xlsx",
    )
    done: list[Landed] = []
    for frames in (
        {n: pl.concat(f) for n, f in read.items()},
        {} if sheet.is_empty() else {"committee_sheet": offices},
    ):
        if not frames or landed(table("raw", "house.members", next(iter(frames))), run):
            continue  # by this run, before it was cut
        if "member_files" in frames:
            frames["member_files"] = frames["member_files"].drop("row_no")
        new = changed("house.members", frames, "filename") if mode == "if-changed" else frames
        done += land(run, "house.members", new, "filename")
    return done


def sitemap(collection: str, into: Path, years: Collection[int] = ()) -> dict[str, str]:
    """GPO's packages of ``collection`` and when each last changed, of ``years`` or of them all."""
    index: str = fetch(f"{GPO}/sitemap/{collection}_sitemap_index.xml", into).body.decode()
    packages: dict[str, str] = {}
    for url, year in sorted(
        set(re.findall(rf"<loc>([^<]*/{collection}_(\d{{4}})_sitemap\.xml)</loc>", index))
    ):
        if not years or int(year) in years:
            for package in ET.fromstring(fetch(url, into).body):
                of = flat(package)
                packages[of["loc"].rpartition("/")[2]] = of["lastmod"]
    if not packages:
        raise ValueError(f"GPO's sitemaps list no {collection}: {index[:200]!r}")
    return packages


def directory(run: Run, mode: Mode) -> list[Landed]:
    """GPO's record of every edition of the Congressional Directory, and the Members they name.

    ``if-changed`` asks only for the records whose sitemap gives them another date than the lake
    holds. ``ValueError`` where an edition from 1997 to 2022 names no Members.
    """
    editions: str = table("raw", "house.members", "directory_editions")
    if landed(editions, run):
        return []
    into = run.dir("house.members")
    held: frozenset[tuple[object, ...]] = frozenset()
    if mode == "if-changed":
        with open_lake() as con:
            held = frozenset(
                con.sql(f"select package_id, sitemap_lastmod from {current(editions)}").fetchall()  # noqa: S608
            )
    heads, granules, members = list[pl.DataFrame](), list[pl.DataFrame](), list[pl.DataFrame]()
    for package, lastmod in sitemap("CDIR", into).items():
        if (package, lastmod) in held:
            continue
        page = fetch(f"{GPO}/metadata/pkg/{package}/mods.xml", into)
        root = ET.fromstring(page.body)
        parts = [e for e in root if e.tag.endswith("}relatedItem")]
        for e in [*parts, *(e for e in root if e.tag.endswith("}name"))]:
            root.remove(e)  # the names are GPO's and Congress's own, in every record
        head = row(
            without(flat(root, by=MODS_BY), EDITION_SAME),
            EDITION,
            optional=EDITION_OPTIONAL,
        )
        if head["package_id"] != package:
            raise ValueError(f"{package}: the record is of {head['package_id']}")
        issued: date = date.fromisoformat(head["date_issued"] or "")
        sections, named = list[dict[str, str | None]](), list[dict[str, str | None]]()
        for part in parts:
            # each has two <relatedItem>, GPO's own IDs of the files its addresses name
            values = flat(
                part,
                by=MODS_BY,
                skip=("relatedItem", "extension/congMember/name", "extension/online"),
            )
            member = part.find("{*}extension/{*}congMember")
            if member is not None:
                names: dict[str, list[str]] = {}
                for name in member:
                    names.setdefault(name.get("type", ""), []).append(name.text or "")
                others: list[str] = names.pop("authority-other", [])
                if any(len(texts) > 1 for texts in names.values()):
                    raise ValueError(f"{package}: a Member of several names, {names}")
                links = [
                    {"href": a.get("href", ""), "text": a.text or ""}
                    for a in part.iterfind("{*}extension/{*}online/{*}a")
                ]
                values |= {f"extension/congMember/name[{k}]": t for k, (t,) in names.items()}
                own = without(values, DIRECTORY_MEMBER_SAME)
                own.pop("extension/congMember", "")
                named.append(
                    {"granule_id": values["extension/accessId"]}
                    | row(
                        {k: v for k, v in own.items() if k in DIRECTORY_MEMBER},
                        DIRECTORY_MEMBER,
                        optional=DIRECTORY_MEMBER_OPTIONAL,
                    )
                    | {"names_other": json.dumps(others, ensure_ascii=False)}
                    | {"online": json.dumps(links, ensure_ascii=False)}
                )
                values = {k: v for k, v in own.items() if k not in DIRECTORY_MEMBER}
            sections.append(row(without(values, GRANULE_SAME), GRANULE, optional=GRANULE_OPTIONAL))
        if not named and 1997 <= issued.year <= 2022:
            raise ValueError(f"{package}: GPO's record names no Member")
        seats = Counter(m["chamber"] for m in named)
        if named and (seats["H"] < 435 or seats["S"] < 100):
            logger.warning(f"{package}: seats vacant, or Members GPO's record leaves out: {seats}")
        heads.append(
            frame([head], EDITION.values(), page, issued)
            .drop("row_no")
            .with_columns(sitemap_lastmod=pl.lit(lastmod))
        )
        granules.append(frame(sections, GRANULE.values(), page, issued, package_id=package))
        columns = ("granule_id", *DIRECTORY_MEMBER.values(), "names_other", "online")
        members.append(frame(named, columns, page, issued, package_id=package))
    if not heads:
        return []
    return land(
        run,
        "house.members",
        {
            "directory_editions": pl.concat(heads),
            "directory_granules": pl.concat(granules),
            "directory_members": pl.concat(members),
        },
        "package_id",
    )


def roll(name: str, page: Page, year: int, number: int) -> tuple[pl.DataFrame, pl.DataFrame]:
    """A row of ``roll_calls`` and its rows of ``roll_call_members``.

    ``ValueError`` where the totals are not the roster's, or the roll is another.
    """
    root = ET.fromstring(page.body)
    if (metadata := root.find("vote-metadata")) is None or root.tag != "rollcall-vote":
        raise ValueError(f"{name}: a <{root.tag}>, no roll call")
    head = row(
        {
            k: v
            for k, v in flat(metadata, skip=OTHER_TOTALS).items()
            if k != "vote-totals/totals-by-vote/total-stub"
        },
        ROLL_CALL,
        optional=(*TOTALS, *ROLL_CALL_OPTIONAL),
    )
    roster = [
        row(
            flat(vote),
            RECORDED,
            optional=("name_id", "sort_field", "unaccented_name") if year < 2003 else (),
        )
        for vote in root.iterfind("vote-data/recorded-vote")
    ]
    counted = [head[t] for t in TOTALS] + [
        e.text for e in metadata.iterfind("vote-totals/totals-by-candidate/candidate-total")
    ]
    total: int = sum(int(count or 0) for count in counted)
    if not roster or total != len(roster):
        raise ValueError(f"{name}: totals of {total}, a roster of {len(roster)}")
    taken: date = date.strptime(head["action_date"] or "", "%d-%b-%Y")
    in_session: bool = date(year, 1, 1) <= taken < date(year + 1, 1, 4)
    if not in_session or head["rollcall_num"] != str(number):
        raise ValueError(f"{name}: roll {head['rollcall_num']} of {taken}")
    return (
        frame([head], ROLL_CALL.values(), page, taken, filename=name).drop("row_no"),
        frame(roster, RECORDED.values(), page, taken, filename=name),
    )


def roll_calls(run: Run, mode: Mode) -> list[Landed]:
    """The roster of the first roll call of each month and of the last of each year.

    A Member absent from all of them served for less than a month, between two. ``if-changed``
    leaves out the years it landed after their session, and reads the others again: the Clerk may
    have corrected a roll. ``ValueError`` where a year's list skips a number, or is another year's.
    """
    calls: str = table("raw", "house.members", "roll_calls")
    if landed(calls, run):
        return []
    into = run.dir("house.members")
    held: dict[str, date] = {}
    if mode == "if-changed":
        with open_lake() as con:
            for name, last in con.sql(
                f"select filename, max({SOURCED_AT})::date::text from {calls} group by all"  # noqa: S608
            ).fetchall():
                held[str(name)] = date.fromisoformat(str(last))
    over: set[int] = {  # a session may vote until noon of the next January 3
        year for n, last in held.items() if last >= date((year := int(n.split("/")[1])) + 1, 1, 4)
    }
    heads, rosters = list[pl.DataFrame](), list[pl.DataFrame]()
    for year in range(FIRST_ROLL_CALLS, run.sourced_at.year + 1):
        if year in over:
            continue
        folder: str = f"{CLERK}/evslegacy/{year}"
        text: str = ""
        try:
            text = fetch(f"{folder}/index.asp", into).body.decode("latin-1")
        except niquests.exceptions.HTTPError as e:
            if e.response is None or e.response.status_code != 404:
                raise
        if f"year={year}&" not in text:  # until its first, the last year's are sent
            if year < run.sourced_at.year:
                raise ValueError(f"{folder}: not the roll calls of {year}")
            logger.info(f"{year}: no roll call yet")
            continue
        for more in sorted(set(re.findall(r'(?i)href="(ROLL_\d+\.asp)"', text)), reverse=True):
            text += fetch(f"{folder}/{more}", into).body.decode("latin-1")
        months: dict[int, str] = {
            int(n): month.title()
            for n, month in re.findall(
                r"(?i)rollnumber=(\d+)\">\d+</A></TD>\s*<TD><FONT[^>]*>\d+-(\w{3})<", text
            )
        }
        if not months or sorted(months) != [*range(1, max(months) + 1)]:
            raise ValueError(f"{folder}: lists {len(months)} roll calls, not each from 1 on")
        if max(months) > LAST_ROLL:
            logger.warning(f"{year}: rolls {LAST_ROLL + 1} to {max(months)} are not served")
        served: list[int] = [n for n in sorted(months, reverse=True) if n <= LAST_ROLL]
        firsts: dict[str, int] = {months[n]: n for n in served}
        for number in sorted({*firsts.values(), served[0]}):
            name = f"evs/{year}/roll{number:03}.xml"
            page = fetch(f"{CLERK}/{name}", into)
            head, roster = roll(name, page, year, number)
            heads.append(head)
            rosters.append(roster)
    if not heads:
        return []
    frames = {"roll_calls": pl.concat(heads), "roll_call_members": pl.concat(rosters)}
    if mode == "if-changed":
        frames = changed("house.members", frames, "filename")
    return land(run, "house.members", frames, "filename")


type Tree = dict[str, str | list[Tree]]
"""An XML element: its ``tag``, its attributes, and its ``text`` or its ``children``."""


def tree(e: Element) -> Tree:
    """``e`` with everything under it, without namespaces."""
    told: Tree = {"tag": e.tag.rpartition("}")[2], **e.attrib}
    if len(e):
        return told | {"children": [tree(child) for child in e]}
    return told | ({"text": e.text} if e.text else {})


def mentions(package: str, page: Page, lastmod: str) -> tuple[pl.DataFrame, pl.DataFrame]:
    """A row of ``gpo_records`` and its rows of ``gpo_record_members``, each Member as first named.

    The ``extension`` of the first is every element of the record's own, the Members left out.
    """
    root = ET.fromstring(page.body)
    mods: str = root.tag.removesuffix("mods")
    head: dict[str, str | None] = {
        column: root.findtext(path.replace(":", mods)) for path, column in RECORD.items()
    }
    if head["package_id"] != package or not head["title"] or not head["date_issued"]:
        raise ValueError(f"{package}: the record is of {head}")
    issued: date = date.fromisoformat(head["date_issued"])
    about: list[Tree] = [
        tree(e)
        for extension in root.iterfind(f"{mods}extension")
        for e in extension
        if e.tag != f"{mods}congMember"
    ]
    head |= {
        "extension": json.dumps(about, ensure_ascii=False),
        "sitemap_lastmod": lastmod,
    }
    named: list[dict[str, str | None]] = []
    for member in root.iter(f"{mods}congMember"):
        sent: dict[str, str] = {f"@{name}": value for name, value in member.attrib.items()}
        names: list[str] = []
        for name in member:
            path: str = f"name[{name.get('type')}]"
            if name.tag != f"{mods}name":
                raise ValueError(f"{package}: a Member with a <{name.tag}>")
            if path in MENTION and path not in sent:
                sent[path] = name.text or ""
            else:  # an alternative, or the same with an accent
                names.append(name.text or "")
        ids = {path[1:]: sent.pop(path) for path in sorted(sent.keys() - MENTION.keys())}
        named.append(
            row(sent, MENTION, optional=MENTION.values())
            | {"names_other": json.dumps(names, ensure_ascii=False)}
            | {"ids_other": json.dumps(ids, ensure_ascii=False)}
        )
    columns = (*MENTION.values(), "names_other", "ids_other")
    return (
        frame([head], head, page, issued).drop("row_no"),
        frame(named, columns, page, issued, package_id=package)
        .group_by(pl.exclude("row_no"), maintain_order=True)
        .agg(mentions=pl.len().cast(pl.Int64()))
        .with_row_index("row_no", 1)
        .cast({"row_no": pl.Int64()}),
    )


def records(run: Run, mode: Mode) -> list[Landed]:
    """The Members named by GPO's records of bills, of the Congressional Record and of hearings.

    A year's History of Bills has who sponsored or cosponsored one, nearly everybody who sat. A
    hearing's are the committee's members. An issue's are those who spoke or voted that day; read
    are the middle one of each past month, as its first and last are often without business, and
    each Congress's opening day. A Member named several times alike is one row. They land newest
    first, ``BATCH`` to a transaction. ``if-changed`` leaves out those whose sitemap date the lake
    holds, a resumed run those it has landed. A package listed but not served is logged.
    """
    heads, mentioned = (
        table("raw", "house.members", name) for name in ("gpo_records", "gpo_record_members")
    )
    into = run.dir("house.members") / "records"
    with open_lake() as con:
        ours = {
            str(package)
            for (package,) in con.execute(
                f"select package_id from {heads} where {SOURCED_AT} = ?",  # noqa: S608
                [run.sourced_at],
            ).fetchall()
        }
        held: frozenset[tuple[object, ...]] = frozenset(
            con.sql(f"select package_id, sitemap_lastmod from {current(heads)}").fetchall()  # noqa: S608
            if mode == "if-changed"
            else ()
        )
    issues: dict[str, str] = sitemap("CREC", into)
    months, openings = dict[str, list[str]](), dict[str, str]()
    for package in sorted(issues):
        # a day of two issues tells them by number or volume: CREC-2023-01-03-v169 opens a Congress
        if not re.fullmatch(r"CREC-\d{4}-\d\d-\d\d(-[iv]\d+)?", package):
            raise ValueError(f"{package}: not the Congressional Record of a day")
        year, day = package[5:9], package[:15]
        months.setdefault(package[5:12], []).append(package)
        if int(year) % 2 and day[10:] >= "01-03" and openings.get(year, day).startswith(day):
            openings[year] = package
    past: str = f"{run.sourced_at:%Y-%m}"
    read = {days[len(days) // 2] for month, days in months.items() if month < past}
    hearings = sitemap("CHRG", into, range(1789, LAST_HEARINGS + 1))
    wanted: dict[str, str] = dict(sorted(sitemap("HOB", into).items(), reverse=True))
    wanted |= {p: issues[p] for p in sorted(read | {*openings.values()})[::-1]}
    # CHRG-95hhrg96217 is the 95th Congress's
    newest = sorted(hearings, key=lambda p: (int(re.sub(r"\D.*", "", p[5:])), p), reverse=True)
    wanted |= {p: hearings[p] for p in newest}
    todo: list[str] = [p for p, at in wanted.items() if p not in ours and (p, at) not in held]
    logger.info(f"{len(todo):,} of {len(wanted):,} records to read")
    total: Counter[str] = Counter()
    for batch in batched(todo, BATCH, strict=False):
        packages, members, absent = list[pl.DataFrame](), list[pl.DataFrame](), list[str]()
        for package in batch:
            try:
                page = fetch(f"{GPO}/metadata/pkg/{package}/mods.xml", into)
            except (ValueError, niquests.exceptions.HTTPError) as e:
                if isinstance(e, niquests.exceptions.HTTPError) and (
                    e.response is None or e.response.status_code not in (404, 410)
                ):
                    raise
                logger.warning(f"{package}: listed but not served: {e}")
                absent.append(package)
                continue
            head, people = mentions(package, page, wanted[package])
            packages.append(head)
            members.append(people)
        if len(absent) * 10 > len(batch) + 10:
            raise ValueError(f"GPO serves {len(absent)} of {len(batch)} records not: {absent[:5]}")
        if packages:
            frames = {"gpo_records": pl.concat(packages), "gpo_record_members": pl.concat(members)}
            for name, rows in land(run, "house.members", frames, "package_id"):
                total[name] += rows
    return [Landed(name, total[name]) for name in (heads, mentioned) if total[name]]


def files(run: Run, _: Mode) -> list[Landed]:
    """The Clerk's PDFs, those it no longer links included, and the Directories' volumes.

    Of an edition of the Congressional Directory the text GPO made of it, or its PDF where there is
    none. It is asked after when the edition itself has landed anew, or is not held.
    """
    page = fetch(f"{CLERK}/Members", run.dir("house.members")).body.decode()
    linked = sorted(set(re.findall(r"/((?:member|committee)_info/[\w/-]+\.pdf)", page)))
    listed = {
        path: Listed(f"{CLERK}/{path}") for path in dict.fromkeys((*linked, *OLDER_PDFS, *PAGES))
    } | {
        f"biographical_directory/{BIOGRAPHIES}.pdf": Listed(
            f"{GPO}/content/pkg/{BIOGRAPHIES}/pdf/{BIOGRAPHIES}.pdf", date(2005, 1, 3)
        )
    }
    editions, held = (
        table("raw", "house.members", name) for name in ("directory_editions", "documents")
    )
    with open_lake() as con:
        for package, url, issued in con.execute(
            f"select package_id, coalesce(text_url, pdf_url), date_issued from {current(editions)} "  # noqa: S608
            f"and ({SOURCED_AT} = ? or not exists "
            f"(from {held} where document_id like 'directory/' || package_id || '.%')) order by 1",
            [run.sourced_at],
        ).fetchall():
            suffix: str = str(url).rpartition(".")[2]
            listed[f"directory/{package}.{suffix}"] = Listed(
                str(url), date.fromisoformat(str(issued))
            )
    return land_documents(
        run,
        "house.members",
        documents(run, "house.members", listed),
        SESSION,
        media_types=("application/pdf", "text/html", "text/plain"),
    )


def named(token: str) -> Part:
    """The part of that name, else a ``ValueError``."""
    for part in PARTS:
        if part == token:
            return part
    raise ValueError(f"{token!r} is no part")


def tasks(subset: tuple[str, ...]) -> Iterable[Task]:
    """A task for each part named, or for every one."""
    scrapes = {
        "lists": lists,
        "directory": directory,
        "roll_calls": roll_calls,
        "documents": files,
        "records": records,
    }
    return [Task(p, scrapes[p]) for p in dict.fromkeys(map(named, subset)) or PARTS]


DATASET: Final = Dataset(
    "Members of Congress by Bioguide ID: the Clerk's current lists, the Congressional Directory "
    "since 1997, rosters of House roll calls since 1990, the Members that GPO's records of "
    "bills, hearings and the Congressional Record name (about 13,250 requests, 4 to 5 h)",
    tasks,
    Subset(f"parts ({', '.join(PARTS)})", named),
    resumes=True,
)
