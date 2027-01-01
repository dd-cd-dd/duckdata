"""Raw rows of ``senate.members`` as its scrape lands them: one Senator of today, a few of old."""

from collections.abc import Mapping
from typing import Final

import polars as pl
from pdfs import pdf
from seed_house_members import file, landed

CHRONOLOGY: Final = (
    "* * * 1789 * * *",
    "March 4 Grayson, William (Anti-Admin-VA) March 12, 1790",
    "* * * 1864 * * *",
    "February 1 Stewart, William M. (R/Silver-NV) March 3, 1875",
    "* * * 1985 * * *",
    "January 15 Rockefeller, John D., IV (D-WV) January 3, 2015",
    "* * * 1997 * * *",
    "January 7 Reed, Jack (D-RI)",
)
"""The Historical Office's list, as it prints a year, a day and the end of a service."""
_BIO: Final = "https://bioguide.congress.gov/search/bio"
_PAGES: Final[Mapping[str, str]] = {
    "senators/AppointedSenators.htm": '<tr><td><span style="display:none">Glass</span>'
    f'<a href="{_BIO}/G000232">Glass, Carter</a> (D-VA)</td>'
    '<td><span style="display:none">1920</span>Feb 2, 1920</td>'
    "<td>Feb 2, 1920</td><td>Yes</td></tr>",
    "senators/SenatorsDiedinOffice.htm": f"<p>There have been 1 senators who have died</p><tr><td>"
    f'<a href="{_BIO}/G000403">Grayson, William </a> (VA)</td><td>1/2</td><td>03/12/1790</td></tr>',
    "senators/Biographical/former_senators_alphabetical.htm": f'<p><a href="{_BIO}/A000360">'
    "Alexander, Lamar  </a> (R-TN)</p>",
    "senators/Biographical/necrology.htm": f'<tr><td><a href="{_BIO}/R000361">Rockefeller, John '
    "D., IV</a> (D-WV)</td><td>01/15/1985-01/03/2015<br></td><td>11/06/2026</td></tr>",
    "senators/SenatorsWhoChangedPartiesDuringSenateService.htm": '<div class="contenttitle">'
    '<a name="1">&nbsp;</a>William M. Stewart of Nevada</div><p><i>Republican, 1864-75<br>'
    "Silver, 1893-1901</i></p><p>The issue of silver.</p>",
    "states/NV/senators.htm": '<tr><th colspan="5">Class 1</th></tr><tr>'
    f'<td data-label="CONGRESS">38th-43rd</td><td data-label="SENATOR"><a href="{_BIO}/S000922">'
    'William M. Stewart (R)</a></td><td data-label="TERM BEGAN">Feb. 1, 1865</td>'
    '<td data-label="TERM ENDED">Mar. 3, 1875</td><td data-label="COMMENTS"></td></tr>',
}
RAW: Final[Mapping[str, pl.DataFrame]] = landed(
    "senate.members",
    {
        "senators": [
            {
                "row_no": 1, "member_full": "Reed (D-RI)", "last_name": "Reed", "first_name":
                "Jack", "party": "D", "state": "RI", "address": "728 Hart Senate Office Building",
                "phone": "(202) 224-4642", "email": "https://www.reed.senate.gov/contact",
                "website": "https://www.reed.senate.gov", "class": "Class II",
                "bioguide_id": "R000122", "last_updated": "2026-12-15T10:08-05:00",
            },
        ],
        "senators_lis": [
            {
                "row_no": 1, "lis_member_id": "S259", "bioguide_id": "R000122", "prefix": "Mr.",
                "first": "Jack ", "last": "Reed", "suffix": " ", "party": "D", "state": "RI",
                "home_town": "Jamestown", "state_rank": "1", "office": "728 Hart ",
                "last_update_date": "Thursday, December 31, 2026",
                "last_update_time": "5:00:13 AM EST",
            },
        ],
        "senators_lis_committees": [
            {
                "row_no": 1, "lis_member_id": "S259", "bioguide_id": "R000122", "code": "SSAS00",
                "position": "Ranking", "name": "Committee on Armed Services",
            },
        ],
        "committees": [
            {
                "row_no": 1, "committee_code": "SSAS00", "majority_party": "R",
                "committee_name": "Committee on Armed Services",
            },
        ],
        "committee_members": [
            {
                "row_no": 1, "committee_code": "SSAS00", "first": "Jack", "last": "Reed",
                "state": "RI", "party": "D", "position": "Ranking",
            },
        ],
        "documents": [
            file(
                "artandhistory/history/resources/pdf/chronlist.pdf",
                "application/pdf",
                pdf(CHRONOLOGY),
            ),
            *(file(name, "text/html", page.encode()) for name, page in _PAGES.items()),
        ],
    },
)  # fmt: skip
