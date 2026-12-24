# What a return says

What a row of `duckdata.data.orcl.rcl.returns` and `return_clients` states, and what it does not. The law is Part 1 of the [Lobbying Act 2014](https://www.legislation.gov.uk/ukpga/2014/4/part/1); sections 2, 4, 5, 6 and 7 read as enacted, so one legal meaning covers every quarter ([list of changes](https://www.legislation.gov.uk/changes/affected/ukpga/2014/4)).

The Registrar's guidance in force could not be read: her site answers 403. The last guidance on GOV.UK is of [November 2015](https://assets.publishing.service.gov.uk/media/5a80626eed915d74e33fa1f5/20151111Guidancerevised.pdf), cited below as "2015 guidance"; what changed since is known from the [statements of accounts](statements_of_accounts.md). "Inference" marks a reading of ours. Counts are of the crawl of 2026-12-21.

## What is consultant lobbying

A firm must be on the register before it lobbies ([section 1](https://www.legislation.gov.uk/ukpga/2014/4/section/1)). It is a consultant lobbyist if, in the course of a business and for payment, it communicates **personally with a UK minister or permanent secretary** on behalf of someone else about legislation, policy, contracts, grants, licences or another function of the UK government, and is VAT-registered ([section 2](https://www.legislation.gov.uk/ukpga/2014/4/section/2)).

Outside it, so never on a return:

- in-house lobbyists: a company's own staff speaking for the company
- contact with special advisers, private offices, or officials below permanent secretary ([eight posts](https://www.legislation.gov.uk/ukpga/2014/4/schedule/1) count as equivalent)
- unpaid work, firms not registered for VAT, and firms that lobby only incidentally to other work
- the devolved governments

Being registered is no evidence of lobbying: firms may join before they have any ([2015 guidance](https://assets.publishing.service.gov.uk/media/5a80626eed915d74e33fa1f5/20151111Guidancerevised.pdf), 3.1).

## What a client row states

The return names those on whose behalf the firm, in that quarter ([section 5(3)](https://www.legislation.gov.uk/ukpga/2014/4/section/5)):

- (a) lobbied for payment, "whether or not the payment has been received", **or**
- (b) was paid to lobby, "whether or not the lobbying has been done".

The return does not say which. One job can therefore show in two quarters (2015 guidance, 3.3).

**Not stated:** "who was lobbied, the subject of the communication or how many communications were made" ([Registrar's evidence, LOB02](https://committees.parliament.uk/writtenevidence/111492/pdf), section 3), the fee, or the date. One message and twenty messages look the same. So a client row does not mean "met a minister", and counting rows counts client-quarters, not lobbying.

**The client may be neither the payer nor the beneficiary:** "the client may not be the person paying the lobbyists' fees or the intended lobbying beneficiary" ([EIC report, 2026](https://eic.independent-commission.uk/document/report-lobbying-business-appointment-rules-and-disclosure/), chapter 3, para 32).

**A client that is absent** was not declared. That is no proof that nobody lobbied for it.

## Who a client can be

Any person: a company, charity, individual, foreign government, coalition or all-party parliamentary group (APPG). Firms declare the same arrangement in different ways:

| How it is declared | Example |
|---|---|
| The group is the client, its funders in `funded_by` | Most APPGs now |
| Funders and group in one client name | `The Hair Council, sponsoring the provision of support services for the All Party Parliamentary Group on the Hair Industry` (Connect Public Affairs, 2015 to 2016) |
| Each funder is a client, the group named beside it | `Novomatic working in support of the Fixed odds betting terminals APPG` (DGA Group UK, 2016) |
| Each organisation is a client, no group named | Policy Connect since 2017 Q3, about 90 to 250 a quarter. That they are the paying members of its groups is an inference |
| The members as a body, with a date | `non-parliamentary members of the All-Party Parliamentary Sustainable Resource Group, at 5 October 2015` (Policy Connect, 2015) |
| A coalition as one client, then each member | Inflect Partners: `The Future Social Care Coalition` until 2023 Q3, then rows such as `UNISON (Future Social Care Coalition)` |

A jump in one firm's clients can be a change of habit ([Policy Connect](coverage_and_comparability.md#one-firm-policy-connect)).

## `funded_by`

Text the page shows under `Funded by`, on 792 rows of `return_clients`.

- **Not in the Act.** Section 5 asks only for the client's name. No readable official text defines the field. The form for APPG secretariats was simplified in [2022-23](https://assets.publishing.service.gov.uk/media/64cb642647915a00142a9193/Statement_of_Accounts_2022-2023.pdf) (PDF page 5) and clarified in [2025-26](https://assets.publishing.service.gov.uk/media/6a58e5753ae256c99b702f48/Certificate_of_the_Comptroller_and_Auditor_General_on_Office_of_the_Registrar_of_Consultant_Lobbyists_Statement_of_Accounts_Annual_Report_and_Accounts_2025-26_HC_506.pdf) (PDF page 8).
- **Not a flag for APPGs.** 600 of the 792 rows have a client named as an APPG. The rest include `UK Cryptoasset Business Council (UKCBC)`, `Peers for Gambling Reform` and `Policy Liaison Group for Workplace Wellbeing`. 197 rows with an APPG-like name have no funder.
- **Null is not "unfunded".** It means no text is shown.
- **It can deny funding:** `No funders. Operated by secretariat` is on 22 rows of one firm; also `Pro bono` and `N/A`.
- **No safe separator.** Commas, semicolons, bullets, line feeds, numbers or nothing; up to 2,327 characters. That is why the clean tables do not split it.
- **Not as at the quarter.** One text naming TikTok is on returns for 2015 Q2 and 2016 Q2 and on three of 2022, so it was attached to the old ones later (inference). `UK Cryptoasset Business Council (UKCBC)` has one list on all 13 quarters. Other groups do change: `Drugs, Alcohol and Justice APPG` moves to `Collective Voice` in 2025 Q3.
- **No amounts.** Parliament's own Register of All-Party Parliamentary Groups records benefits by source and value; it is a different source, not in the lake.

## Nil, blank and no return

| In the lake | What it says | What it does not say |
|---|---|---|
| `outcome = 'nil'` (1,983) | The published sentence: the firm "made no communications which meet the definition of consultant lobbying" | That it was paid nothing to lobby, though the law asks for that too ([section 5(5)](https://www.legislation.gov.uk/ukpga/2014/4/section/5)); that it had no clients, or no contact with government |
| `outcome = 'blank'` (12) | Nothing: the page has neither clients nor the sentence. No legal state matches it | Nil |
| No row for a quarter | Nothing: late, unpaid ([section 22(4)](https://www.legislation.gov.uk/ukpga/2014/4/section/22)), not registered then, never published (2023 Q2), or the entry is gone | Nil, or not registered |

- **Long runs of nil are lawful.** The Registrar's office contacts firms after more than two in a row ([2025-26 statement](https://assets.publishing.service.gov.uk/media/6a58e5753ae256c99b702f48/Certificate_of_the_Comptroller_and_Auditor_General_on_Office_of_the_Registrar_of_Consultant_Lobbyists_Statement_of_Accounts_Annual_Report_and_Accounts_2025-26_HC_506.pdf), PDF page 8). The three latest returns of 60 entries are all nil.
- **Lateness is not marked.** Returns are due within two weeks of the quarter's end ([section 5(6)](https://www.legislation.gov.uk/ukpga/2014/4/section/5)). Of the ten firms fined for a missing return, the four with a profile under that name now show one for the quarter, and so does Stratagem (NI) LTD if it is the Stratagem fined (inference); the other five are gone from the register or back under a new entry.

## The first return

The law asks a new registrant whom it was **paid** to lobby for in the three months before it applied ([section 4(3) and (4)](https://www.legislation.gov.uk/ukpga/2014/4/section/4)). The register shows that under a calendar quarter, unmarked:

| First return is for | Entries (of 304) |
|---|---:|
| the quarter before `registered_since` | 179 |
| the quarter of `registered_since` | 111 |
| another quarter: rejoined, backdated or lost | 14 |

Of the 182 returns for the quarter before registration, 141 are nil, 39 name clients and 2 are blank. A client there is **not proof of unlawful lobbying**: it can be payment for work still to come. What exactly the quarter covers has changed with the guidance (August 2020 and February 2025, per the statements).

2015 Q1 is such a quarter for many firms. The duty began on 1 April 2015, so it is not a full quarter of the register (inference).

## Codes of conduct

`code_of_conduct_declared` answers whether the firm undertakes to comply with a relevant code, one that governs consultant lobbying and is open to the public ([section 4(2)(g) and 4(6)(b)](https://www.legislation.gov.uk/ukpga/2014/4/section/4)).

- **False is lawful and ordinary.** No law requires a code. False can also mean a code the Registrar does not accept (inference).
- **The test has tightened,** in January 2020 (provisions on lobbying, a complaints process with outside oversight) and July 2023 (addressed to outside parties). After 2020 "many registrants no longer declare a code" ([2020-21 statement](https://assets.publishing.service.gov.uk/media/63529c7de90e07768a8cf8ab/CCS207_CCS0221089028-001_RoCL-Statement-of-Accounts-2020-21_Web-Accessible-2.pdf), page 7). So today's share says little about earlier years.
- **True is a declaration,** not a finding that the firm complies.
- **One code is enough,** so a code that is not named does not show the firm is no member. 61 entries link the PRCA's code of July 2024, which the PRCA [replaced in September 2025](https://prca-uk.prezly.com/prca-launches-simplified-and-strengthened-code-for-professional-lobbying).

## What is about to change

The government said on 16 December 2026 that it will require, by regulations, the subject matter and the "ultimate intended beneficiary", and develop an activity-based register to replace this one ([response to the EIC](https://www.gov.uk/government/publications/government-response-to-the-ethics-and-integrity-commissions-report/government-response-to-the-ethics-and-integrity-commissions-report-html)). It gave no dates.
