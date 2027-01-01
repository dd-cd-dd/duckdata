"""The House's printed reports of what it paid and to whom, 1823 to 1994, as GPO has scanned them.

Into ``lake.raw.house.disbursement_scans``: the reports of the Clerk, and the smaller ones of the
other officers, among the House Documents of the Congressional Serial Set, and the committee
prints of fiscal 1962 to 1969.
See ``docs/sourcing/house/SDS_disbursement_scans.md``.
"""

import re
from typing import Final

from dd_scrape._run import Dataset
from dd_scrape.house._govinfo import Series, Shelf, dataset

TITLE: Final = re.compile(
    r"""
    ^(?:
      detailed[ ]statement[ ]of[ ]disbursements
    | contingent[ ]fund[ ]of[ ]the[ ]house
    | house[ ]of[ ]representatives[ ]--[ ]contingent[ ]expenses
    | pay[ ]of[ ]house[ ]employes
    | financial[ ]report[ ]of[ ](?:the[ ])?sergeant.at.arms
    |
      # not what was wanted or held, nor the other reports the Clerk had to make
      (?!.*(?:deficien|estimat|paymasters|inventory|property|contested|attorney.general
             |gorgas|specie|useless|damaged|engraved|contracts))
      # from an officer of the House, addressed in the words of two centuries
      (?=.*(?:
          \b(?:clerk'?s?|doorkeeper|postmaster|sergeant.at.arms)
          (?:,?[ ](?:u\.?[ ]?s\.?|of|to|an?|the|united[ ]states|submitting|transmitting))*
          ,?[ ](?:ho(?:use|\.)|h\.[ ]of|account|report|financial|statement)
        | clerk'?s?'?[ ]office
        | officers,[ ]clerks[ ]and
      ))
      # of what was paid, or to whom
      .*(?:contingen|expenditure|expenses|disburse|employe|salaries|compensation
          |pay[ ]of[ ]representatives|payments?[ ]made|stationery[ ](?:for|furnished)
          |(?:annual|financial)[ ]report
          |report[ ]of[ ](?:the[ ])?(?:clerk|sergeant)
          |(?:statement|list|names)[ ]of[ ](?:the[ ])?clerks)
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)

DATASET: Final[Dataset] = dataset(
    Series(
        "house.disbursement_scans",
        (
            Shelf("cdoc", re.compile(r"\d{3}-\d{4}.\d{4}(/(hdoc|hedoc|hmdoc)(/\[.+\])?)?")),
            Shelf("cprt", re.compile(r"\d+(/HPRT(/Committee on House Administration)?)?")),
        ),
        TITLE,
        "Scanned reports of the House's disbursements, 1823 to 1994, from GPO: 60 GB",
    )
)
