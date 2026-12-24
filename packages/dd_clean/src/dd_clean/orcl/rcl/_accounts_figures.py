"""What a person read off the Registrar's statements of accounts: figures, and the firms fined.

Prose and tables no parser reads safely, so each is typed here once, beside the page and the words
it was read from; ``_accounts`` finds every one of them on its page before it writes a table.

A new statement: add a ``Quote`` for each figure it gives, under the name of its column, and a
``Penalty`` for each notice it names a firm in. Where its comparative column differs from what the
year before first stated, add ``fee_income_restated_gbp`` or ``operating_cost_restated_gbp`` to that
year. The two fees are the full charge for the calendar year the financial year ends in.

A printed dash, "nil" or "£0" is 0, and so is a sentence that there were none. What no statement
gives has no figure here, and is null in the table.
"""

from collections.abc import Mapping
from datetime import date
from typing import Final, Literal, NamedTuple

type Figure = Literal[
    "registrants",
    "notices_of_intention",
    "information_notices",
    "investigations_concluded",
    "investigations_active",
    "penalties_issued",
    "penalties_collected_gbp",
    "penalties_owed_gbp",
    "annual_registration_fee_gbp",
    "quarterly_return_fee_gbp",
    "fee_income_gbp",
    "fee_income_restated_gbp",
    "fee_receipts_gbp",
    "operating_cost_gbp",
    "operating_cost_restated_gbp",
    "compliance_cost_gbp",
    "fees_deferred_gbp",
]
"""A figure of a financial year: the column of ``accounts_years`` it goes in."""


class Quote(NamedTuple):
    """Words of a statement, and the figures read in them."""

    page_no: int
    """The page of the PDF, from 1: not the number printed on it."""
    words: str
    """As the page has them, however it spaces them, and with each figure in them: as a number, or
    up to ten in words (0 as no, nil, none or a dash; 1 as one, first or only). A figure of 100 or
    more may be found on the page by its number instead, where the text layer has shuffled the words
    of a table."""
    figures: Mapping[tuple[str, Figure], float]
    """By financial year (``2024-25``) and column: a statement gives the year before's too."""


class Penalty(NamedTuple):
    """Words of a statement that name the firms of one civil penalty notice, or of several alike."""

    page_no: int
    words: str
    """With the name of each firm, the day (``14 May 2024``) and the amount in them."""
    firms: tuple[str, ...]
    """Each as the statement spells it; one row of ``civil_penalties`` each."""
    issued_on: date
    amount_gbp: int | None
    """What each firm was charged; ``None`` where the statement gives no amount."""
    reason: str
    return_quarter_start: date | None
    """The quarter of the return at fault; ``None`` if the fault is not one return."""


FIGURES: Final[Mapping[str, tuple[Quote, ...]]] = {
    "5a80bb95ed915d74e33fc18a": (  # 2014-15
        Quote(7, "The Register went live on 25 March and by 31 March we had 41 registrants.",
            {("2014-15", "registrants"): 41}),
        Quote(17, "Total expenditure 264,340", {("2014-15", "operating_cost_gbp"): 264_340}),
        Quote(26, "Registration charge from consultant lobbyists 2,463",
            {("2014-15", "fee_income_gbp"): 2_463}),
        Quote(26, "Fund 2,463 10,036", {("2014-15", "fee_receipts_gbp"): 10_036}),
        Quote(26, "There were no investigations and enforcement actions during the year.",
            {("2014-15", "information_notices"): 0, ("2014-15", "investigations_concluded"): 0,
             ("2014-15", "notices_of_intention"): 0, ("2014-15", "penalties_issued"): 0}),
    ),
    "5a8031f9e5274a2e87db8696": (  # 2015-16
        Quote(8, "I issued my first civil penalty notice during the year, which was uncontested.",
            {("2015-16", "penalties_issued"): 1}),
        Quote(8, "driving up the number of registrations to 116 on 31 March 2016",
            {("2015-16", "registrants"): 116}),
        Quote(15, "Civil penalty from 7 - 2,000 - -",
            {("2014-15", "penalties_collected_gbp"): 0,
             ("2015-16", "penalties_collected_gbp"): 2_000}),
        Quote(15, "Registration fees from 3, 7 80,093 157,772 2,463 10,036",
            {("2015-16", "fee_receipts_gbp"): 157_772}),
        Quote(28, "Total 295,217 264,340", {("2015-16", "operating_cost_gbp"): 295_217}),
        Quote(29, "The 2015 fee was £700 and the 2016 fee is £950.",
            {("2014-15", "annual_registration_fee_gbp"): 700,
             ("2015-16", "annual_registration_fee_gbp"): 950}),
        Quote(29,
            "The quarterly information return fee has remained at £12.50 per quarter for both "
            "2015 and 2016.",
            {("2014-15", "quarterly_return_fee_gbp"): 12.5,
             ("2015-16", "quarterly_return_fee_gbp"): 12.5}),
        Quote(29, "Registration fees from consultant lobbyists 80,093 2,463",
            {("2015-16", "fee_income_gbp"): 80_093}),
    ),
    "5b50b9a840f0b61863d61d19": (  # 2017-18
        Quote(8,
            "The Register opened on 26 March 2015, and by the end of the following financial year "
            "had 123 registrants.",
            {("2016-17", "registrants"): 123}),
        Quote(8,
            "By the end of 2017-2018 financial year, the number of registrants had grown to 132",
            {("2017-18", "registrants"): 132}),
        Quote(18, "Registration fees from 3, 7 131, 2931 136,966 128,104 129,100",
            {("2016-17", "fee_receipts_gbp"): 129_100, ("2017-18", "fee_receipts_gbp"): 136_966}),
        Quote(19, "The income collected was £1,500 (2016-17: £900).",
            {("2016-17", "penalties_collected_gbp"): 900,
             ("2017-18", "penalties_collected_gbp"): 1_500}),
        Quote(19, "This was the only civil penalty issued by the Registrar in 2017-18.",
            {("2017-18", "penalties_issued"): 1}),
        Quote(20, "Compliance and enforcement 14,985 - 14,985 11,707",
            {("2016-17", "compliance_cost_gbp"): 11_707,
             ("2017-18", "compliance_cost_gbp"): 14_985}),
        Quote(34, "Total 248,981 268,082",
            {("2016-17", "operating_cost_gbp"): 268_082,
             ("2017-18", "operating_cost_gbp"): 248_981}),
        Quote(35, "The fee for 2018 and 2017 is £950.",
            {("2016-17", "annual_registration_fee_gbp"): 950,
             ("2017-18", "annual_registration_fee_gbp"): 950}),
        Quote(35, "Registration fees from consultant lobbyists 131,293 128,104",
            {("2016-17", "fee_income_gbp"): 128_104, ("2017-18", "fee_income_gbp"): 131_293}),
        Quote(35,
            "The quarterly information return fee has remained at £12.50 per quarter for both "
            "2018 and 2017.",
            {("2016-17", "quarterly_return_fee_gbp"): 12.5,
             ("2017-18", "quarterly_return_fee_gbp"): 12.5}),
        Quote(36, "Deferred income 95,612 90,721",
            {("2016-17", "fees_deferred_gbp"): 90_721, ("2017-18", "fees_deferred_gbp"): 95_612}),
    ),
    "5d42d3e8e5274a0a195ba7d1": (  # 2018-19
        Quote(8, "The Register opened on 26 March 2015 and at 31 March 2019 had 140 registrants.",
            {("2018-19", "registrants"): 140}),
        Quote(16, "Registration fees from 3, 7 139,8151 149,200 131,293 136,966",
            {("2018-19", "fee_receipts_gbp"): 149_200}),
        Quote(17,
            "The civil penalties collected amounted to £550 (2017-18: £1,500) and £150 invoiced "
            "as receivable (2017-18: nil).",
            {("2017-18", "penalties_owed_gbp"): 0, ("2018-19", "penalties_collected_gbp"): 550,
             ("2018-19", "penalties_owed_gbp"): 150}),
        Quote(18, "Compliance and enforcement 11,514 - 11,514 14,985",
            {("2018-19", "compliance_cost_gbp"): 11_514}),
        Quote(33, "Total 223,664 248,981", {("2018-19", "operating_cost_gbp"): 223_664}),
        Quote(34, "The fee for 2019 and 2018 is £950.",
            {("2018-19", "annual_registration_fee_gbp"): 950}),
        Quote(34, "Registration fees from consultant lobbyists 139,815 131,293",
            {("2018-19", "fee_income_gbp"): 139_815}),
        Quote(34,
            "The quarterly information return fee has remained at £12.50 per quarter for both "
            "2019 and 2018.",
            {("2018-19", "quarterly_return_fee_gbp"): 12.5}),
        Quote(36, "Deferred income 105,002 95,612", {("2018-19", "fees_deferred_gbp"): 105_002}),
    ),
    "5f1703a2d3bf7f596d94f8e0": (  # 2019-20
        Quote(8,
            "At 31 March 2020 the Register had 143 registrants, compared to 140 at the end of "
            "March 2019.",
            {("2019-20", "registrants"): 143}),
        Quote(10, "Two information notices issued (2018-2019: one).",
            {("2018-19", "information_notices"): 1, ("2019-20", "information_notices"): 2}),
        Quote(10,
            "Ten notices of intention to issue a civil penalty issued during the year (2018-2019: "
            "five), the bulk of which resulted in a penalty being issued.",
            {("2018-19", "notices_of_intention"): 5, ("2019-20", "notices_of_intention"): 10}),
        Quote(10,
            "The Registrar conducted four formal investigations and published summaries of the "
            "findings.",
            {("2019-20", "investigations_concluded"): 4}),
        Quote(18, "Registration fees from 7 149,485 149,485 149,200 149,200",
            {("2019-20", "fee_receipts_gbp"): 149_485}),
        Quote(19,
            "The civil penalties collected amounted to £2,150 (2018-19: £550) and £300 invoiced "
            "as receivable (2018-19: £150).",
            {("2019-20", "penalties_collected_gbp"): 2_150,
             ("2019-20", "penalties_owed_gbp"): 300}),
        Quote(20, "Compliance and enforcement 15,351 - 15,351 11,514",
            {("2019-20", "compliance_cost_gbp"): 15_351}),
        Quote(37, "Total 264,862 224,255",
            {("2018-19", "operating_cost_restated_gbp"): 224_255,
             ("2019-20", "operating_cost_gbp"): 264_862}),
        Quote(38, "Fees from consultant lobbyists 144,851 140,4061",
            {("2018-19", "fee_income_restated_gbp"): 140_406,
             ("2019-20", "fee_income_gbp"): 144_851}),
        Quote(38, "The fee for 2020 and 2019 is £950.",
            {("2019-20", "annual_registration_fee_gbp"): 950}),
        Quote(38,
            "The quarterly information return fee has remained at £12.50 per quarter for both "
            "2020 and 2019.",
            {("2019-20", "quarterly_return_fee_gbp"): 12.5}),
        Quote(40, "Deferred income 108,098 105,002", {("2019-20", "fees_deferred_gbp"): 108_098}),
    ),
    "63529c7de90e07768a8cf8ab": (  # 2020-21
        Quote(7,
            "At 31 March 2021 the Register had 152 registrants, compared to 143 at the end of "
            "March 2020.",
            {("2020-21", "registrants"): 152}),
        Quote(10, "Three information notices issued (2019-20: two).",
            {("2020-21", "information_notices"): 3}),
        Quote(10,
            "The Registrar conducted eight formal investigations and published summaries of the "
            "findings (2019-20: four).",
            {("2020-21", "investigations_concluded"): 8}),
        Quote(10,
            "37 notices of intention to issue a civil penalty issued during the year (2019-20: "
            "10), the bulk of which resulted in a penalty being issued.",
            {("2020-21", "notices_of_intention"): 37}),
        Quote(18, "Registration fees from 7 155,836 155,836 149,485 149,485",
            {("2020-21", "fee_receipts_gbp"): 155_836}),
        Quote(19,
            "The civil penalties collected amounted to £5,055 (2019-20: £2,150) and £0 invoiced "
            "as receivable (2019-20: £300).",
            {("2020-21", "penalties_collected_gbp"): 5_055, ("2020-21", "penalties_owed_gbp"): 0}),
        Quote(20, "Compliance and enforcement 1,408 - 1,408 15,351",
            {("2020-21", "compliance_cost_gbp"): 1_408}),
        Quote(36, "Total 254,930 264,862", {("2020-21", "operating_cost_gbp"): 254_930}),
        Quote(37, "The fee for 2021 and 2020 was £950.",
            {("2020-21", "annual_registration_fee_gbp"): 950}),
        Quote(37, "Fees from consultant lobbyists (149,529) (144,851)",
            {("2020-21", "fee_income_gbp"): 149_529}),
        Quote(37,
            "The quarterly information return fee has remained at £12.50 per quarter for both "
            "2021 and 2020.",
            {("2020-21", "quarterly_return_fee_gbp"): 12.5}),
        Quote(38, "Deferred income1 116,190 108,098", {("2020-21", "fees_deferred_gbp"): 116_190}),
    ),
    "63529cfe8fa8f554c876f7fa": (  # 2021-22
        Quote(7,
            "At 31 March 2022 the Register had 194 registrants, compared to 152 at the end of "
            "March 2021.",
            {("2021-22", "registrants"): 194}),
        Quote(10, "Four information notices issued (2020-21: three).",
            {("2021-22", "information_notices"): 4}),
        Quote(10,
            "The Registrar concluded 17 formal investigations and published summaries of the "
            "findings (2020-21: eight).",
            {("2021-22", "investigations_concluded"): 17}),
        Quote(10,
            "Nine notices of intention to issue a civil penalty issued during the year (2020-21: "
            "37), the bulk of which resulted in a penalty being issued.",
            {("2021-22", "notices_of_intention"): 9}),
        Quote(19, "Cash receipts in 2021-22 amounted to £215,518 (2020-21: £155,836).",
            {("2021-22", "fee_receipts_gbp"): 215_518}),
        Quote(19,
            "The civil penalties collected amounted to £3,675 (2020-21: £5,055) and £0 invoiced "
            "as receivable (2020-21: £0).",
            {("2021-22", "penalties_collected_gbp"): 3_675, ("2021-22", "penalties_owed_gbp"): 0}),
        Quote(20, "Compliance and enforcement 21,425 - 21,425 1,408",
            {("2021-22", "compliance_cost_gbp"): 21_425}),
        Quote(40, "Total 285,545 248,645",
            {("2020-21", "operating_cost_restated_gbp"): 248_645,
             ("2021-22", "operating_cost_gbp"): 285_545}),
        Quote(41, "The fee for 2022 and 2021 was £950.",
            {("2021-22", "annual_registration_fee_gbp"): 950}),
        Quote(41, "Fees from consultant lobbyists (177,430) (149,529)",
            {("2021-22", "fee_income_gbp"): 177_430}),
        Quote(41,
            "The quarterly information return fee has remained at £12.50 per quarter for both "
            "2022 and 2021.",
            {("2021-22", "quarterly_return_fee_gbp"): 12.5}),
        Quote(42, "Deferred income1 145,494 116,190", {("2021-22", "fees_deferred_gbp"): 145_494}),
    ),
    "64cb642647915a00142a9193": (  # 2022-23
        Quote(4,
            "At 31 March 2023 the Register had 209 registrants, compared to 194 at the end of "
            "March 2022.",
            {("2022-23", "registrants"): 209}),
        Quote(7, "Four information notices issued (2021-22: four).",
            {("2022-23", "information_notices"): 4}),
        Quote(7,
            "18 notices of intention to issue a civil penalty issued during the year (2021-22: "
            "nine), the bulk of which resulted in a penalty being issued.",
            {("2022-23", "notices_of_intention"): 18}),
        Quote(8,
            "Registrar concluded 15 formal investigations and published summaries of findings "
            "(2021- 22: 17).",
            {("2022-23", "investigations_concluded"): 15}),
        Quote(16, "Cash receipts in 2022-23 amounted to £219,169 (2021-22: £215,518).",
            {("2022-23", "fee_receipts_gbp"): 219_169}),
        Quote(16,
            "The civil penalties collected amounted to £4,523 (2021-22: £3,675) and £0 invoiced "
            "as receivable (2021-22: £0).",
            {("2022-23", "penalties_collected_gbp"): 4_523, ("2022-23", "penalties_owed_gbp"): 0}),
        Quote(17, "Compliance and enforcement 45,656 - 45,656 21,425",
            {("2022-23", "compliance_cost_gbp"): 45_656}),
        Quote(33, "Total 325,677 285,545", {("2022-23", "operating_cost_gbp"): 325_677}),
        Quote(34, "The fee for 2023 and 2022 was £950.",
            {("2022-23", "annual_registration_fee_gbp"): 950}),
        Quote(34, "Fees from consultant lobbyists (206,196) (177,430)",
            {("2022-23", "fee_income_gbp"): 206_196}),
        Quote(34,
            "The quarterly information return fee has remained at £12.50 per quarter for both "
            "2023 and 2022.",
            {("2022-23", "quarterly_return_fee_gbp"): 12.5}),
        Quote(35, "Deferred income6 157,670 145,494", {("2022-23", "fees_deferred_gbp"): 157_670}),
    ),
    "66ab4186ce1fd0da7b59313a": (  # 2023-24
        Quote(6,
            "At 31 March 2024 the Register had 213 registrants, compared to 209 at the end of "
            "March 2023.",
            {("2023-24", "registrants"): 213}),
        Quote(10,
            "Registrar initiated or continued 18 formal investigations (2022-23: 17) and "
            "published summaries of findings of 15 concluded investigations (2022-23: 15).",
            {("2022-23", "investigations_active"): 17, ("2023-24", "investigations_active"): 18,
             ("2023-24", "investigations_concluded"): 15}),
        Quote(10, "Three information notices issued (2022-23: four).",
            {("2023-24", "information_notices"): 3}),
        Quote(10,
            "19 notices of intention to issue a civil penalty issued during the year (2022-23: "
            "18), the bulk of which resulted in a penalty being issued.",
            {("2023-24", "notices_of_intention"): 19}),
        Quote(19, "Cash receipts in 2023-24 amounted to £221,754 (2022-23: £219,169).",
            {("2023-24", "fee_receipts_gbp"): 221_754}),
        Quote(19,
            "The civil penalties collected amounted to £2,632 (2022-23: £4,523) and £810 invoiced "
            "as receivable (2022-23: £0).",
            {("2023-24", "penalties_collected_gbp"): 2_632,
             ("2023-24", "penalties_owed_gbp"): 810}),
        Quote(20, "Compliance and enforcement 25,388 - 25,388 45,656",
            {("2023-24", "compliance_cost_gbp"): 25_388}),
        Quote(36, "Total 324,147 325,677", {("2023-24", "operating_cost_gbp"): 324_147}),
        Quote(37, "The fee for 2024 and 2023 was £950.",
            {("2023-24", "annual_registration_fee_gbp"): 950}),
        Quote(37, "Fees from consultant lobbyists (216,656) (206,196)",
            {("2023-24", "fee_income_gbp"): 216_656}),
        Quote(37,
            "The quarterly information return fee has remained at £12.50 per quarter for both "
            "2024 and 2023.",
            {("2023-24", "quarterly_return_fee_gbp"): 12.5}),
        Quote(38, "Deferred income5 158,041 157,670", {("2023-24", "fees_deferred_gbp"): 158_041}),
    ),
    "68906b2e25ba7325501b0987": (  # 2024-25
        Quote(5,
            "At 31 March 2025 the Register had 240 registrants, compared to 213 at the end of "
            "March 2024.",
            {("2024-25", "registrants"): 240}),
        Quote(9, "One information notice issued (2023-24: three).",
            {("2024-25", "information_notices"): 1}),
        Quote(9,
            "Registrar initiated or continued 13 formal investigations (2023-24: 18) and "
            "published summaries of findings of 10 concluded investigations (2023-24: 15).",
            {("2024-25", "investigations_active"): 13,
             ("2024-25", "investigations_concluded"): 10}),
        Quote(9,
            "12 notices of intention to issue a civil penalty issued during the year (2023-24: "
            "19), the bulk of which resulted in a penalty being issued.",
            {("2024-25", "notices_of_intention"): 12}),
        Quote(19, "Registration fees from 8 240,430 240,430 221,754 221,754",
            {("2024-25", "fee_receipts_gbp"): 240_430}),
        Quote(19, "Civil penalties from 8 9,921 10,7312 2,632 2,632",
            {("2024-25", "penalties_collected_gbp"): 10_731}),
        Quote(19, "Civil penalties from 8 150 - 810 -", {("2024-25", "penalties_owed_gbp"): 150}),
        Quote(20, "Compliance and enforcement 33,638 - 33,638 25,388",
            {("2024-25", "compliance_cost_gbp"): 33_638}),
        Quote(39, "Total 375,262 324,147", {("2024-25", "operating_cost_gbp"): 375_262}),
        Quote(40, "The fee for 2024 and 2025 was £950.",
            {("2024-25", "annual_registration_fee_gbp"): 950}),
        Quote(40, "Fees from consultant lobbyists (235,771) (216,656)",
            {("2024-25", "fee_income_gbp"): 235_771}),
        Quote(40,
            "The quarterly information return fee has remained at £12.50 per quarter for both "
            "2024 and 2025.",
            {("2024-25", "quarterly_return_fee_gbp"): 12.5}),
        Quote(41, "Deferred income9 167,693 158,041", {("2024-25", "fees_deferred_gbp"): 167_693}),
    ),
    "6a58e5753ae256c99b702f48": (  # 2025-26
        Quote(6,
            "At 31 March 2026 the Register had 247 registrants, compared to 240 at the end of "
            "March 2025.",
            {("2025-26", "registrants"): 247}),
        Quote(10,
            "4 information notices were also issued, although 1 was cancelled (2024 to 2025: 1).",
            {("2025-26", "information_notices"): 4}),
        Quote(10,
            "The Registrar initiated or continued 14 formal investigations (2024 to 2025: 13) and "
            "published summaries of findings of 14 concluded investigations (2024 to 2025: 10).",
            {("2025-26", "investigations_active"): 14,
             ("2025-26", "investigations_concluded"): 14}),
        Quote(10,
            "4 notices of intention to issue a civil penalty were issued during the year (2024 to "
            "2025: 12), which resulted in 4 penalties being issued.",
            {("2025-26", "notices_of_intention"): 4, ("2025-26", "penalties_issued"): 4}),
        Quote(19, "Registration fees from 7 250,997 250,997 240,430 240,430",
            {("2025-26", "fee_receipts_gbp"): 250_997}),
        Quote(19, "Civil penalties from 7 596 7462 9,921 10,7312",
            {("2025-26", "penalties_collected_gbp"): 746}),
        Quote(19, "Civil penalties from 7 1,096 - 150 -",
            {("2025-26", "penalties_owed_gbp"): 1_096}),
        Quote(20, "Compliance and enforcement 5,159 - 5,159 33,638",
            {("2025-26", "compliance_cost_gbp"): 5_159}),
        Quote(36, "Total 368,714 375,262", {("2025-26", "operating_cost_gbp"): 368_714}),
        Quote(37, "The fee for 2025 and 2026 remained at £950.",
            {("2025-26", "annual_registration_fee_gbp"): 950}),
        Quote(37, "Fees from consultant lobbyists (252,568) (235,771)",
            {("2025-26", "fee_income_gbp"): 252_568}),
        Quote(37,
            "The quarterly information return fee has remained at £12.50 per quarter for both "
            "2025 and 2026.",
            {("2025-26", "quarterly_return_fee_gbp"): 12.5}),
        Quote(38, "Deferred income10 171,063 167,693", {("2025-26", "fees_deferred_gbp"): 171_063}),
    ),
}  # fmt: skip
"""The figures of every statement, by the asset id of the PDF they were read in."""

PENALTIES: Final[Mapping[str, tuple[Penalty, ...]]] = {
    "5a8031f9e5274a2e87db8696": (  # 2015-16
        Penalty(
            15,
            "On the 19 December 2015, a Civil Penalty Notice in the sum of £2,000 was issued to "
            "Advocate Policy and Public Affairs Consulting Ltd as a result of lobbying during the "
            "pre-registration quarter.",
            ("Advocate Policy and Public Affairs Consulting Ltd",),
            date(2015, 12, 19), 2_000,
            "lobbying during the pre-registration quarter", None,
        ),
    ),
    "5b50b9a840f0b61863d61d19": (  # 2017-18
        Penalty(
            19,
            "iNHouse Communications Limited was issued a civil penalty on 25 May 2017 for "
            "conducting pre- registration lobbying.",
            ("iNHouse Communications Limited",),
            date(2017, 5, 25), None,
            "lobbying before registration", None,
        ),
    ),
    "5d42d3e8e5274a0a195ba7d1": (  # 2018-19
        Penalty(
            17,
            "Kreab Gavin Anderson was issued a civil penalty of £250 on 30 November 2018, for "
            "failing to submit a statutory Quarterly Information Return for the July \u2013 "
            "September 2018 quarter.",
            ("Kreab Gavin Anderson",),
            date(2018, 11, 30), 250,
            "Quarterly Information Return not submitted", date(2018, 7, 1),
        ),
        Penalty(
            17,
            "Portland PR Limited was issued a civil penalty of £150 on 26 February 2019, for "
            "failing to submit a statutory Quarterly Information Return for the October - "
            "December 2018 quarter.",
            ("Portland PR Limited",),
            date(2019, 2, 26), 150,
            "Quarterly Information Return not submitted", date(2018, 10, 1),
        ),
        Penalty(
            17,
            "Tristan Fitzgerald Associates was issued a civil penalty of £150 on 26 February "
            "2019, for failing to submit a statutory Quarterly Information Return for the October "
            "- December 2018 quarter.",
            ("Tristan Fitzgerald Associates",),
            date(2019, 2, 26), 150,
            "Quarterly Information Return not submitted", date(2018, 10, 1),
        ),
        Penalty(
            17,
            "Quatro Public Relations Limited was issued with a civil penalty of £150 on 12 March "
            "2019, for failing to submit a complete statutory Quarterly Information Return for "
            "the October \u2013 December 2018 quarter.",
            ("Quatro Public Relations Limited",),
            date(2019, 3, 12), 150,
            "incomplete Quarterly Information Return", date(2018, 10, 1),
        ),
    ),
    "5f1703a2d3bf7f596d94f8e0": (  # 2019-20
        Penalty(
            19,
            "Portland PR Limited was issued a civil penalty of £500 on 10 April 2019, for "
            "consultant lobbying whilst unregistered (registration renewal unpaid), and "
            "submission of an incomplete Quarterly Information Return (failure to update "
            "registered address).",
            ("Portland PR Limited",),
            date(2019, 4, 10), 500,
            "lobbying whilst unregistered (renewal unpaid) and incomplete return", None,
        ),
        Penalty(
            19,
            "Gen Comms Limited was issued a civil penalty of £700 on 18 April 2019 for two "
            "instances of consultant lobbying activity prior to registration.",
            ("Gen Comms Limited",),
            date(2019, 4, 18), 700,
            "two instances of lobbying before registration", None,
        ),
        Penalty(
            19,
            "The Corporate Comms Shop was issued a civil penalty of £200 on 14 August 2019 for "
            "one instance of consultant lobbying activity prior to registration.",
            ("The Corporate Comms Shop",),
            date(2019, 8, 14), 200,
            "one instance of lobbying before registration", None,
        ),
        Penalty(
            19,
            "Charlotte Street Partners, Cratus Communications Limited, Mercury International UK "
            "Ltd, and ZPR Ltd, were each issued a civil penalty of £150 on 20 August 2019 for "
            "failing to submit their Quarterly Information Return in respect of the period "
            "April-June 2019.",
            ("Charlotte Street Partners", "Cratus Communications Limited",
             "Mercury International UK Ltd", "ZPR Ltd"),
            date(2019, 8, 20), 150,
            "Quarterly Information Return not submitted", date(2019, 4, 1),
        ),
        Penalty(
            19,
            "Aspect Consulting Limited, Norton Rose Fulbright, and Stratagem were each issued a "
            "civil penalty of £150 on 17 March 2020 for failing to submit their Quarterly "
            "Information Return in respect of the period October \u2013 December 2019.",
            ("Aspect Consulting Limited", "Norton Rose Fulbright", "Stratagem"),
            date(2020, 3, 17), 150,
            "Quarterly Information Return not submitted", date(2019, 10, 1),
        ),
    ),
}  # fmt: skip
"""The penalties a statement names a firm for, by the asset id of the PDF."""
