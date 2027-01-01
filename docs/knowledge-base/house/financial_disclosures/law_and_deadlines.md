# Law, filers and deadlines

What obliges a filing, who owes one, by when, and what the public may do with it. The rules are those of calendar year 2025 reports, filed in 2026, as the [Committee on Ethics' guide](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf) states them; earlier rules are in [forms and system history](forms_and_system_history.md).

## The law

| Source | What it does |
|---|---|
| [Ethics in Government Act 1978, title I](https://www.law.cornell.edu/uscode/text/5/13101) (5 U.S.C. 13101 to 13111) | The duty to report, the contents, public access. Before December 2022 it stood in the appendix to title 5, sections 101 to 111, so older forms and guides cite those numbers |
| [House Rule 26](https://clerk.house.gov/legislative/house-rules.pdf) | Makes title I a rule of the House, and has the Clerk send the Committee a copy of every report within 7 days |
| [STOCK Act 2012](https://www.govinfo.gov/content/pkg/PLAW-112publ105/html/PLAW-112publ105.htm) (Pub. L. 112-105) | Trade reports (section 6), online access (section 8), mortgages on Members' homes (section 13) |
| [Pub. L. 113-7](https://www.govinfo.gov/content/pkg/PLAW-113publ7/html/PLAW-113publ7.htm) (April 2013) | Limits online access to Members of Congress and candidates for it |
| [2 U.S.C. 4712](https://www.law.cornell.edu/uscode/text/2/4712) (2007) | The Clerk's own duty to post Members' reports in a form that can be searched, sorted and downloaded. The first were due by August 1, 2008, which is why the lists begin with 2008 |

The Clerk only receives and publishes. The [Committee on Ethics](https://ethics.house.gov/financial-disclosure/) writes the forms, reviews the reports, grants extensions and waivers and sets late fees.

## Who files

| Filer | Files | In this dataset |
|---|---|---|
| Members, Delegates, the Resident Commissioner | Annual report, PTRs, termination report | Yes |
| New Members | New filer report instead of the first annual one; PTRs | Yes |
| Candidates who raise or spend [over $5,000](https://ethics.house.gov/faqs-about-financial-disclosure-for-candidates/) in an election cycle | One report a calendar year while they run; no PTRs | Yes |
| Officers, and staff paid at the [senior staff rate](schedules_and_value_bands.md#thresholds-by-year) for 60 days | The same as Members | No: [not online](#public-access) |
| Principal assistants (at least one filer in each Member's office), staff shared by three or more offices | Annual report; PTRs only if also paid at the senior rate | No |
| Staff of the Library of Congress, CBO, GPO, Architect of the Capitol, Capitol Police | The same, to the Clerk, reviewed by their own office | No |

- **A Member's report covers the household:** the filer, the spouse and dependent children. [Three tests](#exemption) allow a spouse's or child's item to be left out.
- **Stopping a campaign does not end the duty.** A candidate must [withdraw by notice](https://ethics.house.gov/faqs-about-financial-disclosure-for-candidates/), a [`W`](filing_types.md#notices), before the report is due. Nothing is owed for a year after all the elections were held ([5 U.S.C. 13103(c)](https://www.law.cornell.edu/uscode/text/5/13103)).

## Deadlines

| Report | Type | Due |
|---|---|---|
| Annual | `O` | May 15, or the next working day if that is a weekend |
| New Member | `H` | May 15, for those sworn in between early November and mid-April; those sworn in later file a Form A the year after |
| Candidate | `C` | 30 days after passing $5,000 or May 15, whichever is later, but no later than 30 days before any election; and each May 15 while still a candidate |
| Termination | `T` | 30 days after leaving, unless a job with its own public report starts within 30 days ([`E`](filing_types.md#notices)) |
| PTR | `P` | The earlier of 30 days after hearing of the trade and 45 days after the trade |
| Request for extension | `X` | Before the report is due |

Sources: [5 U.S.C. 13103](https://www.law.cornell.edu/uscode/text/5/13103), [13105(l)](https://www.law.cornell.edu/uscode/text/5/13105), the [guide](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf).

- **Extensions are at most 90 days** in all, by [law](https://www.law.cornell.edu/uscode/text/5/13103). From May 15 that is August 13, the commonest filing day of the annual reports for 2019, 2020, 2023, 2024 and 2025.
- **Weekends and holidays** move the due date of annual, new Member and termination reports to the next working day, not that of a candidate's report or the end of 90 days of extension.
- **Leavers get 30 days from the Clerk's letter** in practice, not from the day they go. A `T` that looks late by the law may be on time, and no list has the date of the letter.
- **PTRs cannot be extended,** nor do weekends move them. The Committee has a [calculator](https://ethics.house.gov/periodic-transaction-report-calculator/).
- **In 2020 and 2021 the Committee gave every annual filer the 90 days** unasked ([April 2020](https://ethics.house.gov/wp-content/uploads/2020/04/FD_Pink_Sheet_CY_2019-04072020-FINAL-1.pdf), [April 2021](https://ethics.house.gov/wp-content/uploads/2021/04/FD_Pink_Sheet_CY_2020-04232021-FINAL.pdf)). Candidates, new filers and leavers were not included. No `X` stands for those extensions.

The data show it. Median day on which annual reports (`O`) came, counted from May 15:

| Report for | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Days after May 15 | 0 | 1 | 0 | 0 | 0 | 89 | 87 | 1 | 24.5 | 63 | 60 | 79 |

Half the annual reports for 2025 came 79 days or more after May 15, 2026. A dataset of "the latest annual reports" read in June is less than half full.

## Late filing and penalties

- **$200** for a report [more than 30 days late](https://www.law.cornell.edu/uscode/text/5/13106), counted from the end of any extension. For PTRs it can be charged for each late trade ([2020 memorandum](https://ethics.house.gov/wp-content/uploads/2020/04/STOCK-Act-6.11.2020-Final.pdf)). The Committee may waive it.
- **Neither the fee nor a waiver is public,** nor is any list of late filers published. To estimate lateness from the dates here, read [when trades reach the list](periodic_transaction_reports.md#when-trades-reach-the-list) first.
- **Knowing and wilful falsehood or omission:** a civil penalty, and for falsehood up to a year in prison ([5 U.S.C. 13106](https://www.law.cornell.edu/uscode/text/5/13106)). The [guide](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf) gives the maximum fine as $75,540; it is raised for inflation.

## Amendments

An amendment is public like the original, filed as a corrected form or as a letter to the Clerk. The Committee's letters asking for one are confidential. By the [guide](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf):

- **Any report can still be amended,** however old: a letter of 2012 amended ten reports back to 2002, and a former Member then in the Senate amended six in May 2017.
- **It counts as timely only to the end of the year of the original filing,** and then is presumed to be in good faith if the filer says why it is needed. So the Committee decided on April 23, 1986 (appendix D of the guide).
- **One with a due date can be extended,** on the paper form only, and costs $200 if more than 30 days late, like a report.

No list shows such a due date, nor whether an amendment was asked for.

## Exemption

A spouse's or dependent child's item may be left out only if the filer has no knowledge of it, it owes nothing to the filer's income, assets or activity, and the filer neither gets nor expects any benefit from it ([5 U.S.C. 13104(e)(1)(E)](https://www.law.cornell.edu/uscode/text/5/13104)). The form asks whether the filer used this, and the answer is a yes or no near the end of the PDF, with no detail. So a "Yes" says that something is missing, not what.

## Trusts

| Kind | What is disclosed |
|---|---|
| Qualified blind trust, approved by the Committee | The trust, its total value and its income as one figure each; its papers as type [`B`](filing_types.md#notices); not its holdings |
| Excepted trust, not created by the filer and whose holdings nobody in the household knows | The same, without the papers |
| Any other trust, family trusts among them | Each holding, like the filer's own |

The form asks about the first two with a yes or no. Asset code `EQ` covers both.

## Public access

- **Reports are public within 30 days** of filing, or of May 15 for those filed before it ([5 U.S.C. 13107(b)](https://www.law.cornell.edu/uscode/text/5/13107)).
- **Online: Members and candidates only.** Staff reports are seen on a written application at the Legislative Resource Center, B-81 Cannon; [how](../../../sourcing/house/FD_financial_disclosure_reports.md#keys-and-accounts).
- **What Members may leave out:** home address, account numbers, names of children ([2 U.S.C. 4712](https://www.law.cornell.edu/uscode/text/2/4712)). E-filed reports have comments that only the Committee sees.
- **The signature page of a paper form is not posted.**

## Retention

Reports are destroyed six years after a Member leaves, six years after receipt for others, and one year after an election for a candidate who is not elected ([5 U.S.C. 13107(d)](https://www.law.cornell.edu/uscode/text/5/13107)). On 2026-12-31 the Clerk still listed reports filed in 2008 and served the ones asked for. The Clerk is free to take them down; the lake keeps what it has landed.

## Permitted use

By [5 U.S.C. 13107(c)](https://www.law.cornell.edu/uscode/text/5/13107) nobody may use a report for an unlawful purpose, for a commercial purpose (news media excepted), to set a credit rating, or to solicit money. The Attorney General can sue whoever does, for up to $25,132 by the [guide](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf) for 2025.
