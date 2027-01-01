"""Raw rows of ``house.members`` as its scrape lands them: two Members, a vacant seat, the book."""

import json
from collections.abc import Mapping
from datetime import UTC, date, datetime
from hashlib import sha256
from typing import Final

import polars as pl
import polars.selectors as cs
from pdfs import pdf

from duckdata import AS_AT_DATE, EFFECTIVE_DATE, SOURCED_AT
from duckdata.registry import KnownDatasetName, table

type Cell = str | int | bytes | date | datetime | None
_LINEAGE: Final[Mapping[str, Cell]] = {
    EFFECTIVE_DATE: date(2026, 12, 31),
    AS_AT_DATE: datetime(2026, 12, 31, 14, 0, tzinfo=UTC),
    SOURCED_AT: datetime(2027, 1, 1, 0, 30, tzinfo=UTC),
}


def landed(
    dataset: KnownDatasetName, rows: Mapping[str, list[Mapping[str, Cell]]]
) -> dict[str, pl.DataFrame]:
    """The ``rows`` of each raw table of ``dataset``, by its path, with one landing's lineage."""
    return {
        table("raw", dataset, name): pl.DataFrame([{**row, **_LINEAGE} for row in some]).cast(
            {cs.by_dtype(pl.Null()): pl.String()}
        )
        for name, some in rows.items()
    }


def file(document_id: str, media_type: str, content: bytes) -> Mapping[str, Cell]:
    """A row of ``documents``: a file in one part."""
    return {
        "document_id": document_id,
        "url": f"https://example.gov/{document_id}",
        "media_type": media_type,
        "bytes": len(content),
        "sha256": sha256(content).hexdigest(),
        "part_no": 1,
        "parts": 1,
        "content": content,
    }


BOOK: Final = (
    "ADAMS, John, a Senator from Ohio; born in Lima, Ohio,",
    "May 1, 1850; elected as a Republican to the United States Senate",
    "and served from March 4, 1901, until his death in Lima,",
    "Ohio, June 2, 1902.",
    "BISHOP, Sanford Dixon, Jr., a Representative from Georgia;",
    "born in Mobile, Ala., February 4, 1947; attended the public",
    "schools; lawyer, private practice; member, Georgia state house",
    "of representatives, 1977-1990; elected as a Democrat to the One",
    "Hundred Third and to the five succeeding Congresses (January 3,",
    "1993-January 3, 2005).",
    "Bibliography: None known.",
)
"""Two biographies as the book sets them, the first of them of nobody with a Bioguide ID."""
_MEMBER: Final[Mapping[str, Cell]] = dict.fromkeys(
    (
        "bioguide_id", "lastname", "firstname", "middlename", "suffix", "courtesy", "official_name",
        "formal_name", "namelist", "sort_name", "party", "caucus", "townname", "elected_date",
        "elected_date_text", "sworn_date", "sworn_date_text",
    ),
    "",
) | {
    "filename": "MemberData.xml", "prior_congress": "0", "office_building": "LHOB",
    "office_room": "1203", "office_zip": "20515", "office_zip_suffix": "0307",
    "phone": "(202) 225-2435",
}  # fmt: skip
_BISHOP: Final[Mapping[str, Cell]] = {
    **_MEMBER, "row_no": 2, "statedistrict": "GA02", "bioguide_id": "B000490",
    "lastname": "Bishop", "firstname": "Sanford", "middlename": "D.", "suffix": "Jr.",
    "courtesy": "Mr.", "official_name": "Sanford D. Bishop, Jr.", "formal_name": "Mr. Bishop",
    "namelist": "Bishop, Sanford", "sort_name": "BISHOP,SANFORD", "party": "D", "caucus": "D",
    "prior_congress": "118", "state_postal_code": "GA", "state_fullname": "Georgia",
    "district": "2nd", "townname": "Albany", "elected_date": "20241105",
    "elected_date_text": "November  5, 2024", "sworn_date": "20250103",
    "sworn_date_text": "January  3, 2025",
}  # fmt: skip
_GRIJALVA: Final[Mapping[str, Cell]] = {
    **_MEMBER, "row_no": 1, "statedistrict": "AZ07", "bioguide_id": "G000606",
    "lastname": "Grijalva", "firstname": "Adelita", "middlename": "S.", "courtesy": "Mrs.",
    "official_name": "Adelita S. Grijalva", "formal_name": "Mrs. Grijalva",
    "namelist": "Grijalva, Adelita", "sort_name": "GRIJALVA,ADELITA", "party": "D", "caucus": "D",
    "state_postal_code": "AZ", "state_fullname": "Arizona", "district": "7th",
    "townname": "Tucson", "elected_date": "20250923", "elected_date_text": "September 23, 2025",
    "sworn_date": "20251112", "sworn_date_text": "November 12, 2025", "footnote_ref": "0",
    "footnote": "Elected September 23, 2025, to fill the vacancy", "predecessor_cause": "D",
    "predecessor_lastname": "Grijalva", "predecessor_firstname": "Raúl",
    "predecessor_middlename": "M.", "predecessor_official_name": "Raúl M. Grijalva",
    "predecessor_formal_name": "Mr. Grijalva", "predecessor_title": "",
    "predecessor_memindex": "G000551", "predecessor_sort_name": "GRIJALVA,RAUL",
    "predecessor_party": "D", "predecessor_vacate_date": "20250313",
    "predecessor_vacate_date_text": "March 13, 2025", "predecessor_footnote_ref": "0",
    "predecessor_footnote": "",
}  # fmt: skip
_LIST: Final[Mapping[str, Cell]] = {
    "filename": "MemberData.xml", "publish_date": "December 22, 2026", "congress_num": "119",
    "congress_text": "One Hundred Nineteenth Congress", "session": "2", "majority": "R",
    "minority": "D", "clerk": "KEVIN F. McCUMBER", "weburl": "https://clerk.house.gov",
}  # fmt: skip
_ROOM: Final[Mapping[str, Cell]] = {
    "filename": "MemberData.xml", "room": "1036", "zip": "20515", "zip_suffix": "6015",
    "building_code": "LHOB", "phone": "225-2771", "ratio_majority": "34", "ratio_minority": "28",
}  # fmt: skip
_SHEET: Final[Mapping[str, Cell]] = {
    "filename": "Committee Data.xlsx", "address": "1036 Longworth House Office Building",
    "city": "Washington", "state": "DC", "zip_code": "20515", "telephone": "(202) 225-2771",
}  # fmt: skip
_GPO: Final = "https://www.govinfo.gov"
_NAMED: Final[Mapping[str, Cell]] = {
    "bioguide_id": "B000490", "chamber": "H", "party": "D", "state": "GA",
    "name_first_last": "Sanford D. Bishop, Jr.", "name_last_first": "Bishop, Sanford D.",
    "names_other": '["Sanford Bishop"]',
}  # fmt: skip


def _said(**elements: str) -> list[Mapping[str, object]]:
    return [{"tag": tag, "text": text} for tag, text in elements.items()]


_HEARING: Final[list[Mapping[str, object]]] = [
    *_said(collectionCode="CHRG", dateIngested="2018-11-14", type="G", heldDate="1993-11-16"),
    *_said(searchTitle="WHEELING", granuleClass="OTHERPART", isAppropriation="false"),
    *_said(isNomination="false", isErrata="false", jacketId="78-797"),
    {"tag": "congSerial", "chamber": "H", "congress": "103", "number": "62"},
    {
        "tag": "congCommittee", "authorityId": "hsii00", "chamber": "H", "congress": "103",
        "type": "S", "children": [
            {"tag": "name", "type": "authority-standard", "text": "Committee on Resources"},
            {"tag": "name", "type": "authority-short", "text": "Resources"},
        ],
    },
    {"tag": "bill", "congress": "103", "context": "COVER", "number": "1104", "type": "HR"},
]  # fmt: skip
_ISSUE: Final[list[Mapping[str, object]]] = [
    *_said(collectionCode="CREC", waisDatabaseName="2026_record", dateIngested="2026-11-17"),
    *_said(volume="172", issue="173", bookCount="1"),
]
_BILLS: Final[list[Mapping[str, object]]] = [
    *_said(collectionCode="HOB", waisDatabaseName="1993_hob", dateIngested="2011-09-01"),
    *_said(volume="139"),
]
RAW: Final[Mapping[str, pl.DataFrame]] = landed(
    "house.members",
    {
        "member_files": [
            _LIST,
            {**_LIST, "filename": "unofficial-120-member-elect-data.xml", "congress_num": "120"},
        ],
        "members": [
            _GRIJALVA,
            _BISHOP,
            {
                **_MEMBER, "row_no": 3, "statedistrict": "TX18", "state_postal_code": "TX",
                "state_fullname": "Texas", "district": "18th",
            },
            {
                **_BISHOP, "filename": "unofficial-120-member-elect-data.xml", "row_no": 1,
                "sworn_date": "", "sworn_date_text": "",
            },
        ],
        "committees": [
            {
                **_ROOM, "row_no": 1, "comcode": "AP00", "type": "standing",
                "fullname": "Committee on Appropriations", "header_text": "",
            },
        ],
        "subcommittees": [
            {**_ROOM, "row_no": 1, "comcode": "AP00", "subcomcode": "AP02", "fullname": "Defense"},
        ],
        "committee_sheet": [
            {
                **_SHEET, "row_no": 1, "committee_name": "Committee on Appropriations",
                "committee_code": "AP00", "committee_type": "Standing", "parent_committee": "",
                "website": "https://appropriations.house.gov",
            },
            {
                **_SHEET, "row_no": 2, "committee_name": "Defense", "committee_code": "AP02",
                "committee_type": "Subcommittee", "parent_committee": "AP00", "website": "",
            },
        ],
        "committee_assignments": [
            {
                "filename": "MemberData.xml", "row_no": 1, "statedistrict": "GA02",
                "bioguide_id": "B000490", "kind": "committee", "code": "AP00", "rank": "5",
                "leadership": None,
            },
        ],
        "directory_editions": [
            {
                "package_id": "CDIR-2001-12-07", "title": "Congressional Directory", "congress":
                "107", "congress_years": "2001-2002", "date_issued": "2001-12-07", "close_date":
                "2001-12-07", "is_digitized": "false", "is_interim": "false",
                "is_current_edition": "false", "publisher": "U.S. Government Printing Office",
                "digital_origin": "born digital", "extent": "1200 digital object pages", "sudocs":
                "Y 4.P 93/1:1", "ils_system_id": "000631754", "former_package_id": "cd107",
                "preferred_citation": "Cong. Dir. 107th Congress", "date_ingested": "2011-04-29",
                "record_creation_date": "2011-04-29", "record_change_date": "2026-07-14",
                "pdf_url": "https://example.gov/directory/CDIR-2001-12-07.pdf",
                "sitemap_lastmod": "2026-07-14T14:09:00.014Z",
            },
        ],
        "directory_granules": [
            {
                "package_id": "CDIR-2001-12-07", "row_no": 124,
                "granule_id": "CDIR-2001-12-07-GA-H-2", "title": "Sanford D. Bishop, Jr.",
                "granule_class": "CONGRESSMEMBERSTATE", "state_population": "8,186,453",
                "search_title": "\n  Cong. Dir.", "former_granule_id": "cd107_txt-1",
                "preferred_citation": "Cong. Dir. 107th Congress", "details_url": _GPO,
                "pdf_url": _GPO, "html_url": _GPO,
            },
        ],
        "directory_members": [
            {
                **_NAMED, "package_id": "CDIR-2001-12-07", "row_no": 124, "congress": "107",
                "granule_id": "CDIR-2001-12-07-GA-H-2", "member_type": "REPRESENTATIVE",
                "display_name": "Sanford D. Bishop, Jr.", "district": "2",
                "affiliation": "United States House of Representatives",
                "name_parsed": "SANFORD D. BISHOP", "zipcodes": "30230 31006",
                "online": '[{"href": "http://www.house.gov/bishop", "text": "bishop"}]',
                "biography": "SANFORD D. BISHOP, Jr., Democrat, of Albany, GA; born on\n"
                "February 4, 1947 in Mobile, AL",
                "constituents": "Population, 591,699.", "constituents_year": "1990",
            },
        ],
        "roll_calls": [
            {
                "filename": "evs/2002/roll001.xml", "majority": "R", "congress": "107",
                "session": "2nd", "chamber": "U.S. House of Representatives", "rollcall_num": "1",
                "vote_question": "On Passage", "vote_type": "RECORDED VOTE", "vote_result":
                "Passed", "action_date": "23-Jan-2002", "action_time": "12:31 PM", "time_etz":
                "12:31", "vote_desc": "", "yea_total": "1", "nay_total": "0",
                "present_total": "0", "not_voting_total": "0",
            },
        ],
        "roll_call_members": [
            {
                "filename": "evs/2002/roll001.xml", "row_no": 1, "party": "D", "state": "GA",
                "role": "legislator", "name": "Bishop (GA)", "vote": "Aye",
            },
        ],
        "gpo_records": [
            {
                "package_id": "CHRG-103hhrg78797", "collection": "CHRG", "title": "WHEELING",
                "date_issued": "1993-11-16", "doc_class": "HHRG", "chamber": "HOUSE",
                "congress": "103", "session": "1", "pages": "90 p.",
                "extension": json.dumps(_HEARING),
                "sitemap_lastmod": "2023-02-15T07:45:00.172Z",
            },
            {
                "package_id": "CREC-2026-11-16", "collection": "CREC",
                "title": "Congressional Record", "date_issued": "2026-11-16",
                "congress": "119", "session": "2", "extension": json.dumps(_ISSUE),
                "sitemap_lastmod": "2026-11-17T11:56:00.011Z",
            },
            {
                "package_id": "HOB-1993", "collection": "HOB", "title": "History of Bills",
                "date_issued": "1993-12-31", "congress": "103", "session": "1",
                "extension": json.dumps(_BILLS), "sitemap_lastmod": "2023-02-15T07:45:00.172Z",
            },
        ],
        "gpo_record_members": [
            {
                **_NAMED, "package_id": "HOB-1993", "row_no": 1, "congress": "103",
                "role": "SPONSOR", "name_parsed": "Mr. BISHOP", "ids_other": "{}", "mentions": 12,
            },
            {
                **_NAMED, "package_id": "CHRG-103hhrg78797", "row_no": 1, "congress": "103",
                "role": "COMMMEMBER", "ids_other": '{"authorityId": "91"}', "mentions": 1,
            },
            {
                **_NAMED, "package_id": "CREC-2026-11-16", "row_no": 1, "congress": "119",
                "role": "VOTED YES", "name_parsed": "Bishop", "ids_other": "{}", "mentions": 6,
            },
        ],
        "documents": [
            file(
                "biographical_directory/GPO-CDOC-108hdoc222.pdf",
                "application/pdf",
                pdf(("Contents",), ("BIOGRAPHIES", *BOOK)),
            ),
            file(
                "member_info/Terms_of_Service.pdf",
                "application/pdf",
                pdf(
                    (
                        "Beginning of present service",
                        "Bishop Sanford D., Jr. 17 GA Democrat 103rd to 119th January 3, 1993",
                    )
                ),
            ),
            file("directory/CDIR-2001-12-07.pdf", "application/pdf", pdf(("The Directory",))),
            file("directory/CDIR-1887-01-01.txt", "text/plain", b"the Deaf\x92s"),
        ],
    },
)  # fmt: skip
