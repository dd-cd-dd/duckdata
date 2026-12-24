# Register of Consultant Lobbyists (`orcl/rcl`)

The UK register of firms that are paid to lobby ministers and permanent secretaries for others, with the clients each declared every quarter since 2015, and the Registrar's statements of accounts. How it is fetched: [sourcing](../../../sourcing/orcl/RCL_register_of_consultant_lobbyists.md). Counts are of the crawl of 2026-12-21.

| Aspect | Value |
|---|---|
| Unit | A return: one firm, one quarter; and the client names on it |
| Producer | The firms declare; the [Registrar of Consultant Lobbyists](https://www.gov.uk/government/organisations/office-of-the-registrar-of-consultant-lobbyists) publishes, under [Part 1 of the Lobbying Act 2014](https://www.legislation.gov.uk/ukpga/2014/4/part/1) |
| Tables | Clean: 13 in `duckdata.data.orcl.rcl`; start with `return_clients`. Raw: 18 in `duckdata.raw.orcl.rcl` |
| Time span | Returns for 2015 Q1 to 2026 Q3, without 2023 Q2. Accounts for 2014-15 to 2025-26 |
| Size | 6,599 returns of 304 firms; 31,275 client rows; 352 register entries, 256 of them current |
| Frequency and lag | Quarterly, due two weeks after the quarter's end; the register follows within 4 working days, 8 for a late return ([section 6](https://www.legislation.gov.uk/ukpga/2014/4/section/6)) |
| Revised | In place, without a date |
| Not in it | In-house lobbyists, special advisers, officials below permanent secretary, unpaid work, the subject, the fee, the meeting |

## Quirks

1. **A client row is "lobbied for, or was paid to".** The return does not say which, and the client may be neither the payer nor the beneficiary. [What a client row states](what_a_return_says.md#what-a-client-row-states).
2. **Nil, blank and no row are three things.** Nil is a declaration; blank is a page that says nothing; no row can mean late, unpaid, not registered or lost. [Nil, blank and no return](what_a_return_says.md#nil-blank-and-no-return).
3. **Profiles are survivors.** No profile ceased before 13 February 2025, so earlier leavers are missing with all their returns: 69 firms at 31 March 2016 against an official 116. [Coverage](coverage_and_comparability.md#profiles-are-survivors).
4. **2023 Q2 is on no profile,** and four quarterly files are fragments. [The gap](coverage_and_comparability.md#2023-q2-is-missing).
5. **The past is edited.** Clients are removed, names changed, without a mark on the return. The quarterly files keep an earlier state from 2023 on. [Rewritten in place](coverage_and_comparability.md#returns-are-rewritten-in-place).
6. **One firm makes the largest jump.** Policy Connect went from no clients to 239 in 2017 Q3. [Policy Connect](coverage_and_comparability.md#one-firm-policy-connect).
7. **Three returns of 2015 Q4 look misdated** and hold clients of 2020-21 (inference). [Quarters listed twice](coverage_and_comparability.md#a-quarter-listed-twice).
8. **A firm's name is today's, on old rows too.** LEWIS Communications Ltd stands on 201 client rows up to 2024 that Instinctif declared (the last 9, of 2024 Q4, by inference). [Names](names_and_identifiers.md#names-are-overwritten).
9. **Clients have no identifier.** Names are typed by each firm, so one organisation has several. [Client names](names_and_identifiers.md#client-names).
10. **`funded_by` is free text,** is not only for all-party groups, and is not as at the quarter. [Funders](what_a_return_says.md#funded_by).
11. **Company numbers can lead to the wrong company,** and partnerships owe none. [Company number](names_and_identifiers.md#company-number).
12. **Officers are directors and partners, not lobbyists.** Four accountancy firms make 3,535 of 7,344 rows.
13. **The search announces more than it lists:** 6,400 clients against 6,237, 317 lobbyists against 316. [The counters](coverage_and_comparability.md#the-search-counts-more-than-it-lists).

## Files in this directory

| File | Covers |
|---|---|
| [what_a_return_says.md](what_a_return_says.md) | What a client, a nil, a funder and a code of conduct state in law, and what they do not |
| [coverage_and_comparability.md](coverage_and_comparability.md) | Survivors, the missing quarter, fragments, corrections, misdated returns, changes of rules |
| [names_and_identifiers.md](names_and_identifiers.md) | Which key joins what; renames, ids, company numbers, dates, client names, ministers' meetings |
| [statements_of_accounts.md](statements_of_accounts.md) | The yearly figures and named penalties, each with its page and quote |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried; what to do when a check refuses; decisions |
| [rcl_clean_data_dictionary.md](rcl_clean_data_dictionary.md) | Every column of the 13 clean tables |
| [rcl_data_dictionary.md](rcl_data_dictionary.md) | Every column of the 18 raw tables |

The Registrar's own site, registrarofconsultantlobbyists.org.uk, answers 403 and was not read. So the guidance in force and the penalties published there are not covered here.

## References

| Document | What it covers |
|---|---|
| [Lobbying Act 2014, Part 1](https://www.legislation.gov.uk/ukpga/2014/4/part/1) and [Schedule 1](https://www.legislation.gov.uk/ukpga/2014/4/schedule/1) | Who must register, what an entry and a return must state, penalties, exceptions |
| [SI 2015/379](https://www.legislation.gov.uk/uksi/2015/379), [SI 2015/1998](https://www.legislation.gov.uk/uksi/2015/1998/made) | Particulars of an application, charges; the charge from 2016 |
| [Guidance on registration, November 2015](https://assets.publishing.service.gov.uk/media/5a80626eed915d74e33fa1f5/20151111Guidancerevised.pdf) | The last guidance on GOV.UK: clients, naming, nil returns. Since superseded |
| [Guidance on compliance, July 2015](https://assets.publishing.service.gov.uk/media/5a80c8f740f0b623026957c5/20150723_Issue_of_guidance_on_compliance_with_the_Register_of_Consultant_Lobbyists._For_Publication._21.07.2015.pdf) | Corrections, notices and penalties. Since superseded |
| [Joining the register](https://www.gov.uk/guidance/joining-the-register-of-consultant-lobbyists) | The first joining guide; withdrawn in December 2015 |
| [The Registrar's publications on GOV.UK](https://www.gov.uk/government/organisations/office-of-the-registrar-of-consultant-lobbyists) | Statements of accounts |
| [Register search](https://orcl.my.site.com/CLR_Search), [bulk files](https://orcl.my.site.com/CLR_Annual_Returns_Downloads) | The register itself |
| [Registrar's evidence to Parliament, LOB02](https://committees.parliament.uk/writtenevidence/111492/pdf) (2022), [APG0033](https://committees.parliament.uk/writtenevidence/21091/html/) (2020) | What a return leaves out; all-party groups as clients |
| [Ethics and Integrity Commission: lobbying report](https://eic.independent-commission.uk/document/report-lobbying-business-appointment-rules-and-disclosure/) (2026), its [research report](https://eic.independent-commission.uk/wp-content/uploads/2026/05/EIC-research-report-lobbying-May-2026.pdf), and the [government response](https://www.gov.uk/government/publications/government-response-to-the-ethics-and-integrity-commissions-report/government-response-to-the-ethics-and-integrity-commissions-report-html) | The register's limits, matching it to ministers' meetings, planned changes |
| [McKay and Wozniak, 2020](https://doi.org/10.1057/s41309-019-00074-9) | The register of 2015-16 against ministers' meetings |
| [Global Witness, 2025](https://globalwitness.org/en/campaigns/fossil-fuels/uk-pr-firms-increased-fossil-fuels-lobbying-since-paris-agreement/) | Fossil fuel clients 2015 to 2024, from the register's files |
