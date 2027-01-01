"""The printed volumes of Members' financial disclosure reports that GPO has scanned.

Into ``lake.raw.house.printed_financial_disclosures``: House Documents of the 98th to the 102nd
Congress, one to three volumes a year.
See ``docs/sourcing/house/FDP_printed_financial_disclosures.md``.
"""

import re
from typing import Final

from dd_scrape._run import Dataset
from dd_scrape.house._govinfo import Series, Shelf, dataset

DATASET: Final[Dataset] = dataset(
    Series(
        "house.printed_financial_disclosures",
        # the 95th Congress of 1977 passed the Ethics in Government Act, which asks for the reports
        (Shelf("cdoc", re.compile(r"(09[5-9]|1\d\d)-\d{4}.\d{4}(/hdoc(/\[.+\])?)?")),),
        re.compile(r"^financial disclosure reports[, ]+(of )?members of ", re.IGNORECASE),
        "Scanned volumes of Members' financial disclosure reports, 1982 to 1991, from GPO: 5 GB",
    )
)
