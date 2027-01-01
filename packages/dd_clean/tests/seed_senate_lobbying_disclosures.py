"""A few filings of LDA.gov, landed as ``dd_scrape`` lands them; none is real.

Smith & Lee LLP registers to lobby for Acme Corp., reports a quarter and amends it, and its lobbyist
Ann B. Lee reports a gift. Old Guild, which no list of the API has, files twice for a half-year of
1999, once on an impossible day.
"""

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from hashlib import sha256
from typing import Final

import polars as pl
from pdfs import pdf

from dd_scrape.senate.lobbying_disclosures._source import (
    SCHEMAS,
    SHAPES,
    Endpoint,
    Json,
    Page,
    Shape,
    records,
)
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, SOURCED_AT
from duckdata.registry import table

_AS_AT: Final = datetime(2026, 10, 21, 17, 0, tzinfo=UTC)
_LINEAGE: Final = {
    EFFECTIVE_DATE: date(2026, 10, 21),
    AS_AT_DATE: _AS_AT,
    SOURCED_AT: datetime(2026, 10, 21, 16, 51, 5, tzinfo=UTC),
}


def _sent(shape: Shape | None, **given: Json) -> dict[str, Json]:
    """An object of the API, null but for what is ``given``."""
    if not shape or given.keys() - shape.keys():
        raise ValueError(f"no such keys: {given}")
    return dict.fromkeys(shape) | given


_HOME: Final[dict[str, Json]] = {
    "country": "US",
    "country_display": "United States of America",
    "ppb_country": "",
    "ppb_country_display": "* Undetermined",
}


def _registrant(id_: int, name: str, **given: Json) -> dict[str, Json]:
    url = f"https://lda.gov/api/v1/registrants/{id_}/"
    updated = "2026-10-20T16:05:06.123456-04:00"
    stated: dict[str, Json] = {
        "id": id_,
        "url": url,
        "name": name,
        "address_1": "1 K ST NW",
        "contact_name": "",
        "contact_telephone": "",
        "dt_updated": updated,
    }
    return _sent(SHAPES["registrants"], **(stated | _HOME | given))


def _client(id_: int, name: str, **given: Json) -> dict[str, Json]:
    url = f"https://lda.gov/api/v1/clients/{id_}/"
    stated: dict[str, Json] = {"id": id_, "url": url, "client_id": 12, "name": name}
    return _sent(SHAPES["filings"]["client"], **(stated | _HOME | given))


def _report(endpoint: Endpoint, no: int, kind: str, name: str, **given: Json) -> dict[str, Json]:
    uuid = f"00000000-0000-0000-0000-{no:012}"
    stated: dict[str, Json] = {
        "url": f"https://lda.gov/api/v1/{endpoint}/{uuid}/",
        "filing_uuid": uuid,
        "filing_type": kind,
        "filing_type_display": name,
        "filing_document_url": f"https://lda.gov/filings/public/filing/{uuid}/print/",
        "filing_document_content_type": "application/pdf",
    }
    return _sent(SHAPES[endpoint], **(stated | given))


def _activity(issue: str, name: str, agencies: Sequence[tuple[int, str]]) -> dict[str, Json]:
    return _sent(
        SHAPES["filings"]["lobbying_activities"],
        general_issue_code=issue,
        general_issue_code_display=name,
        description=" H.R. 1 ",
        foreign_entity_issues="",
        lobbyists=[{"lobbyist": dict(_LEE), "covered_position": "Aide, Sen. Doe", "new": False}],
        government_entities=[{"id": n, "name": agency} for n, agency in agencies],
    )


_LEE: Final = _sent(
    SHAPES["contributions"]["lobbyist"],
    id=301,
    first_name="ANN",
    middle_name="B.",
    last_name="LEE",
)
_FIRM: Final = _registrant(101, "SMITH & LEE LLP", house_registrant_id=3001)
_RENAMED: Final = _FIRM | {"name": "SMITH LLP", "dt_updated": "2025-10-20T16:05:06-04:00"}
_ACME: Final = _client(201, "ACME CORP", effective_date="1899-12-30", client_self_select=False)
_NO_LISTS: Final[dict[str, Json]] = {
    "lobbying_activities": [],
    "conviction_disclosures": [],
    "foreign_entities": [],
    "affiliated_organizations": [],
}
_THIRD_QUARTER: Final[dict[str, Json]] = _NO_LISTS | {
    "filing_year": 2026,
    "filing_period": "third_quarter",
    "filing_period_display": "3rd Quarter (July 1 - Sep 30)",
    "registrant": _FIRM,
    "client": _ACME,
    "registrant_state": "DC",
    "registrant_country": "United States of America",
    "lobbying_activities": [
        _activity("TAX", "Taxation/Internal Revenue Code", [(1, "SENATE"), (2, "HOUSE")]),
        _activity("HCR", "Health Issues", [(1, "SENATE")]),
    ],
}
_YEAR_END: Final[dict[str, Json]] = _NO_LISTS | {
    "filing_year": 1999,
    "filing_period": "year_end",
    "filing_period_display": "Year-End (July 1 - Dec 31)",
    "registrant": _registrant(102, "OLD GUILD"),
    "client": _client(202, "OLD GUILD", client_id="New", client_self_select=True),
    "expenses_method": "A",
    "expenses_method_display": "A",
}
_GIFTS: Final[dict[str, Json]] = {
    "filing_year": 2026,
    "filing_period": "mid_year",
    "filing_period_display": "Mid-Year (Jan 1 - Jun 30)",
    "dt_posted": "2026-07-30T09:00:00-04:00",
    "registrant": _FIRM,
}
_SENT: Final[Mapping[Endpoint, list[Json]]] = {
    "filings": [
        _report(
            "filings",
            1,
            "RR",
            "Registration",
            **_THIRD_QUARTER
            | {
                "dt_posted": "2026-07-01T09:00:00-04:00",
                "registrant": _RENAMED,
                "foreign_entities": [
                    _sent(
                        SHAPES["filings"]["foreign_entities"],
                        name="ACME S.A.",
                        contribution="0.00",
                        ownership_percentage="40",
                        country="FR",
                        country_display="France",
                    )
                ],
                "affiliated_organizations": [
                    _sent(SHAPES["filings"]["affiliated_organizations"], name="ACME HOLDING")
                ],
                "conviction_disclosures": [
                    {"lobbyist": _LEE, "date": "2020-02-03", "description": "Bribery"}
                ],
            },
        ),
        _report(
            "filings",
            2,
            "Q3",
            "3rd Quarter - Report",
            **_THIRD_QUARTER | {"dt_posted": "2026-10-19T16:05:06-04:00", "income": "40000.00"},
        ),
        _report(
            "filings",
            3,
            "3A",
            "3rd Quarter - Amendment",
            **_THIRD_QUARTER | {"dt_posted": "2026-10-20T16:05:06-04:00", "income": "50000.00"},
        ),
        _report(
            "filings",
            4,
            "YY",
            "Year-End Report",
            **_YEAR_END | {"dt_posted": "1905-06-24T00:00:00-05:00", "expenses": "10000.00"},
        ),
        _report(
            "filings",
            5,
            "YY",
            "Year-End Report",
            **_YEAR_END | {"dt_posted": "2000-02-14T00:00:00-05:00", "expenses": "20000.00"},
        ),
    ],
    "contributions": [
        _report(
            "contributions",
            6,
            "MM",
            "Mid-Year Report",
            **_GIFTS,
            filer_type="lobbyist",
            filer_type_display="Lobbyist",
            lobbyist=_LEE,
            no_contributions=False,
            pacs=["SMITH & LEE PAC"],
            contribution_items=[
                _sent(
                    SHAPES["contributions"]["contribution_items"],
                    contribution_type="feca",
                    contribution_type_display="FECA",
                    contributor_name="Self",
                    payee_name="Doe for Senate",
                    honoree_name="Sen. Doe",
                    amount="1000.00",
                    date="2026-05-01",
                )
            ],
        ),
        _report(
            "contributions",
            7,
            "MM",
            "Mid-Year Report",
            **_GIFTS,
            filer_type="organization",
            filer_type_display="Organization",
            no_contributions=True,
            pacs=[],
            contribution_items=[],
        ),
    ],
    "registrants": [_FIRM],
    "clients": [_ACME | {"registrant": _FIRM}],
    "lobbyists": [_LEE | {"registrant": _FIRM}],
}
_PDF: Final = pdf(["LOBBYING REPORT"])
_OF_NO_RECORD: Final[Mapping[str, Sequence[Mapping[str, object]]]] = {
    "constants": [
        {"list": name, "row_no": 1, "value": value, "name": said}
        for name, value, said in (
            ("general/states", "DC", "District of Columbia"),
            ("general/countries", "US", "United States of America"),
        )
    ],
    "listings": [
        {
            "part": "filings_2026",
            "kind": kind,
            "listing": "filing_year=2026",
            "posted_to": date(2026, 10, 20),
            "count": 4,
            "records": 4,
            "requests": 1,
            "restarts": 0,
        }
        for kind in ("listing", "total")
    ],
    # one that a later reading of its part no longer had
    "unlisted": [
        {
            "endpoint": "clients",
            "id": "201",
            "part": "clients",
            SOURCED_AT: datetime(2026, 10, 22, tzinfo=UTC),
        }
    ],
    "documents": [
        {
            "document_id": "00000000-0000-0000-0000-000000000005",
            "url": "https://lda.gov/filings/public/filing/5/print/",
            "media_type": "application/pdf",
            "bytes": len(_PDF),
            "sha256": sha256(_PDF).hexdigest(),
            "part_no": 1,
            "parts": 1,
            "content": _PDF,
        }
    ],
}

RAW: Final[Mapping[str, pl.DataFrame]] = {
    table("raw", "senate.lobbying_disclosures", name): rows
    for name, rows in (
        *(
            (
                endpoint,
                pl.DataFrame(
                    [r.row for r in records(endpoint, Page(len(sent), sent, _AS_AT))],
                    SCHEMAS[endpoint],
                    orient="row",
                )
                .rename({"effective": EFFECTIVE_DATE, "as_at": AS_AT_DATE})
                .with_columns(pl.lit(_LINEAGE[SOURCED_AT]).alias(SOURCED_AT)),
            )
            for endpoint, sent in _SENT.items()
        ),
        *(
            (name, pl.DataFrame([{**_LINEAGE, **r} for r in rows]))
            for name, rows in _OF_NO_RECORD.items()
        ),
    )
}
