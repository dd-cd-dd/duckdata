"""The words both chambers' financial disclosures are told in, where both state the same fact.

The House prints codes, the Senate words of its own. A column of a clean table has the word of this
module, and the one named ``<it>_as_published`` beside it what the report says. The mappings are in
both knowledge bases: ``docs/knowledge-base/{house,senate}/financial_disclosures/clean_tables.md``.
"""

from collections.abc import Mapping
from typing import Final, Literal

type Owner = Literal["self", "spouse", "joint", "dependent_child"]
type TransactionType = Literal["purchase", "sale_full", "sale_partial", "exchange"]
type ReportKind = Literal[
    "annual",
    "candidate",
    "new_filer",
    "termination",
    "ptr",
    "extension",
    "blind_trust",
    # of the Senate alone
    "miscellaneous",
    # of the House alone
    "amendment",  # of a report it does not name the kind of
    "withdrawal",
    "below_threshold",
    "termination_exemption",
    "gift_waiver",
    "ptr_waiver",
]
type AssetType = Literal[
    "stock",
    "private_stock",
    "stock_award",
    "option",
    "corporate_bond",
    "government_security",
    "asset_backed_security",
    "structured_note",
    "mutual_fund",
    "exchange_traded_product",
    "private_fund",
    "reit",
    "cryptocurrency",
    "commodity_or_currency",
    "bank_deposit",
    "brokerage_account",
    "retirement_account",
    "deferred_compensation",
    "education_savings",
    "custodial_account",
    "insurance",
    "annuity",
    "real_estate",
    "farm",
    "mineral_rights",
    "business",
    "trust",
    "intellectual_property",
    "personal_property",
    "receivable",
    "other",
]

HOUSE_OWNERS: Final[Mapping[str, Owner]] = {
    "SP": "spouse",
    "DC": "dependent_child",
    "JT": "joint",
}
"""The House has no code of the filer: a blank is the filer, or not stated."""
SENATE_OWNERS: Final[Mapping[str, Owner]] = {
    "Self": "self",
    "Joint": "joint",
    "Spouse": "spouse",
    "Child": "dependent_child",
}
"""In the order of the totals of a PTR, which call the last ``Dependent Child``."""
HOUSE_TRANSACTION_TYPES: Final[Mapping[str, TransactionType]] = {
    "P": "purchase",
    "S": "sale_full",
    "S (partial)": "sale_partial",
    "E": "exchange",
}
"""``S`` is a sale that the filer did not mark as partial."""
SENATE_TRANSACTION_TYPES: Final[Mapping[str, TransactionType]] = {
    "Purchase": "purchase",
    "Sale (Full)": "sale_full",
    "Sale (Partial)": "sale_partial",
    "Exchange": "exchange",
}
HOUSE_ASSET_TYPES: Final[Mapping[str, AssetType]] = {
    "ST": "stock", "PS": "private_stock", "RS": "stock_award", "SA": "stock_award",
    "OP": "option", "CS": "corporate_bond", "GS": "government_security",
    "AB": "asset_backed_security", "MF": "mutual_fund", "EF": "exchange_traded_product",
    "ET": "exchange_traded_product", "HE": "private_fund", "HN": "private_fund",
    "IC": "private_fund", "RE": "reit", "RF": "reit", "RN": "reit", "CT": "cryptocurrency",
    "FU": "commodity_or_currency", "FE": "commodity_or_currency", "BA": "bank_deposit",
    "BK": "brokerage_account", "MA": "brokerage_account", "4K": "retirement_account",
    "IH": "retirement_account", "IR": "retirement_account", "DB": "retirement_account",
    "PE": "retirement_account", "5C": "education_savings", "5F": "education_savings",
    "5P": "education_savings", "VI": "insurance", "WU": "insurance", "FN": "annuity",
    "VA": "annuity", "RP": "real_estate", "FA": "farm", "MO": "mineral_rights",
    "OL": "business", "OI": "business", "TR": "trust", "EQ": "trust", "DS": "trust",
    "IP": "intellectual_property", "CO": "personal_property", "PM": "personal_property",
    "DO": "receivable", "OT": "other",
}  # fmt: skip
"""By the code in brackets after the name of an asset: all 48 of the House's list."""
SENATE_ASSET_TYPES: Final[Mapping[str, AssetType]] = {
    "Stock": "stock", "American Depository Receipt": "stock", "Non-Public Stock": "private_stock",
    "Stock Option": "option", "Corporate Bond": "corporate_bond", "Foreign Bond": "corporate_bond",
    "Foreign Bonds": "corporate_bond", "Municipal Security": "government_security",
    "US Treasury/Agency Security": "government_security",
    "Government Securities": "government_security", "Equity Index-Linked Note": "structured_note",
    "Mutual Fund": "mutual_fund", "Stable Value Fund": "mutual_fund",
    "Common Trust Fund of a Bank": "mutual_fund",
    "Exchange Traded Fund/Note": "exchange_traded_product", "Investment Fund": "private_fund",
    "REIT": "reit", "Cryptocurrency": "cryptocurrency",
    "Commodities/Futures Contract": "commodity_or_currency", "Bank Deposit": "bank_deposit",
    "Brokerage/Managed Account": "brokerage_account", "Retirement Plans": "retirement_account",
    "Deferred Compensation": "deferred_compensation",
    "Education Savings Plans": "education_savings", "UGMA/UTMA": "custodial_account",
    "Life Insurance": "insurance", "Annuity": "annuity", "Residential": "real_estate",
    "Commercial": "real_estate", "Unimproved Land": "real_estate", "Farm/Ranch": "farm",
    "Mineral Rights": "mineral_rights", "Business Entity": "business", "Trust": "trust",
    "Intellectual Property": "intellectual_property", "Personal Property": "personal_property",
    "Accounts Receivable": "receivable", "Other": "other",
}  # fmt: skip
"""By the type a report shows, or where that is not here by its category, as all the types of some
are one here. The types of a PTR are among them."""
HOUSE_REPORT_KINDS: Final[Mapping[str, ReportKind]] = {
    "O": "annual",
    "A": "amendment",
    "B": "blind_trust",
    "C": "candidate",
    "D": "below_threshold",
    "E": "termination_exemption",
    "G": "gift_waiver",
    "H": "new_filer",
    "P": "ptr",
    "R": "ptr_waiver",
    "T": "termination",
    "W": "withdrawal",
    "X": "extension",
}
"""By the letter of the Clerk's index, but for an ``O`` of a candidate, which is ``candidate``."""
HOUSE_PRINTED_KINDS: Final[Mapping[str, ReportKind]] = {
    "Annual Report": "annual",
    "Candidate Report": "candidate",
    "New Filer Report": "new_filer",
    "Terminated Filer Report": "termination",
    "Amendment Report": "amendment",
}
"""By what a report calls itself."""
