# Names and identifiers

How firms and clients are named in the register, what its ids and dates identify, and how each joins to other data. How the build uses them is in [clean_tables.md](clean_tables.md#finding-the-entry). Counts are of the crawl of 2026-12-21; "inference" marks a reading of ours.

## Which key to use

| Join | Key |
|---|---|
| Tables of `duckdata.data.orcl.rcl` that name a firm | `registrant_id` |
| A return and its clients | `registrant_id`, `quarter_start`, `return_no` |
| Client names across returns and files | `client_name`; `client_id` for one record, where it is not null |
| A firm to Companies House | `company_number`, then compare the names |
| An officer to Companies House | the firm's number first, then the name within it |
| Anything to ministers' meetings or other lists | names only, by hand or with a checked match |

## Names are overwritten

A profile shows today's name, on old returns too; a client page likewise. Former names survive in the bulk files, as at the day each was made:

| Name in a file | Entry now |
|---|---|
| Brunswick Group Advisory Ltd | Brunswick Group Advisory Limited |
| Pagefield Communications Limited | Pagefield Group |
| Dentons Global Advisors UK Limited | DGA Group UK Limited |
| Gemserv Limited | TALAN UK & IRELAND LIMITED |
| London Communications Agency Limited | LCA Communications Limited |
| Orelius Ltd | Pierbrook Ltd |

`register_editions` and `quarterly_file_clients.name_in_file` hold them all. The files' own order says little: `Quarter One 2023` already has some names that `Quarter Four 2023` does not, so it was made later (inference).

**One name can be two firms.** The files of 2023 and 2024 list `WPP Brands (UK) Limited` beside `Hill & Knowlton Limited`. Then the first left and the second took its name. Rows under WPP Brands in those files belong to `files:WPP Brands (UK) Limited`, not to today's WPP Brands.

**One record can be two firms.** The record of `Instinctif Partners Holdings Limited` (2023 and 2024 yearly files) is now held by `LEWIS Communications Ltd`, another company, and with it 201 client rows for 2015 Q1 to 2024 Q4. Instinctif declared them; that it still did in 2024 Q4 (9 rows) is an inference, as the last whole file under its name is of 2024 Q3. Quarterly rows under Instinctif lead to LEWIS as well. Two more records stand under the name of another company: The Good Faith Partnership LLP is now Good Faith Solutions Ltd, and Hill & Knowlton Limited is now WPP Brands (UK) Limited ([their numbers](#company-number)).

## `registrant_id`

- **18 characters, case-sensitive,** from the profile's url: `https://orcl.my.site.com/CLR_Public_Profile?id=<registrant_id>`. The host is Salesforce, whose ids mean nothing elsewhere. A client's page is `CLR_Client_Profile?Id=<client_id>`.
- **It marks an entry, not a company.** A firm that rejoins can get a new one: Capital Public Relations (08799506) and Jefferson Communications JC (14338059) have two each. `Kreab Limited` has an entry of 3 September 2026 and a lost one in the files of 2023.
- **`files:<name>`** is an id of ours for the 36 entries that only a bulk file names, one of them the Registrar's test row `Test CMS`. It can change between builds if a profile is found for the name.

## Company number

Text of 8 characters: eight digits, or two letters and six digits. `company_number` restores lost leading zeros on 22 entries, as [Companies House writes them](https://assets.publishing.service.gov.uk/media/5d08c0f340f0b6094a379078/uniformResourceIdentifiersCustomerGuide.pdf). Prefixes here: `OC` 14 (limited liability partnerships), `SC` 14 (Scotland), `NI` 5, `FC` 1 (overseas company).

- **Not everyone owes one.** The law asks companies for a registered number, partnerships and LLPs only for their partners ([section 4(2)](https://www.legislation.gov.uk/ukpga/2014/4/section/4)). 18 of 25 partnerships give one anyway; KPMG, PwC and EY do not.
- **It is self-declared, so a match can be wrong.** Of the 302 numbers, 301 are in [Companies House's file of live companies](https://download.companieshouse.gov.uk/en_output.html) of 2026-12-23; the other company was dissolved. 11 of the 301 have another name there. Eight are the right firm under an old or loose name. Three lead to another entity:

| Entry | Its number leads to | The company of the entry's name |
|---|---|---|
| DLA Piper UK LLP | DLA Piper Services LLP, [`OC305358`](https://find-and-update.company-information.service.gov.uk/company/OC305358) | [`OC307847`](https://find-and-update.company-information.service.gov.uk/company/OC307847) |
| WPP Brands (UK) Limited | Hill & Knowlton Limited, [`00953243`](https://find-and-update.company-information.service.gov.uk/company/00953243) | [`00390845`](https://find-and-update.company-information.service.gov.uk/company/00390845) |
| Good Faith Solutions Ltd | The Good Faith Partnership LLP, [`OC412989`](https://find-and-update.company-information.service.gov.uk/company/OC412989) | [`16727684`](https://find-and-update.company-information.service.gov.uk/company/16727684) |

- **It is today's number.** Seven entries carry the number of a company incorporated after `registered_since`, such as Headland Consultancy Limited: the entry is older than its present company.

## Registrant type

`registrant_type` is what the firm declared, and it decides which particulars the law asks for: a company its number, registered office and directors; a partnership its partners and main office; an individual a place of business or home. It is not the legal form: five `Partnership` entries carry a private company's number (such as Headland Consultancy Limited).

`officers` lists those particulars, not the people who lobby: the register does not name lobbyists. Four partnerships (EY 997, KPMG 983, Deloitte 791, PwC 764) make 3,535 of its 7,344 rows. There is no id of a person and no date.

## `registered_since` and `record_created_at`

| Column | What it dates | Traps |
|---|---|---|
| `registrants.registered_since` | The entry date the Registrar holds | Can be backdated (Fragomen LLP, per its `notes`). Some that left and rejoined keep the first date (The PHA Group Limited, Quatro), others show the second (Ranelagh Ltd) |
| `register_editions.record_created_at` | When the record was made in the Registrar's system. No zone stated | No date of registration. The same in every file and after a rename, so it identifies the record: 16 records stand under two names |
| `registrants.ceased_on` | When the Registrar holds that the firm stopped | Half are the first day of a quarter: an administrative date |

On the 256 current entries the two dates fall on the same day 178 times; `registered_since` is later 63 times (by up to 177 days) and earlier 15 times (by up to 896).

## Client names

Clients have no identifier in law or in the files, and firms type the names. The Registrar asks for full names used consistently, and her office checks them ([2015 guidance](https://assets.publishing.service.gov.uk/media/5a80626eed915d74e33fa1f5/20151111Guidancerevised.pdf), 3.3).

- **What the clean tables fold:** case and spacing. 6,966 spellings on returns become 6,776 names.
- **What they leave apart:** everything that takes judgement. `Cadent` (6 firms), `Cadent Gas` (6) and `Cadent Gas Limited` (1) are three names, 9 firms together. `Bayer`, `Bayer PLC` and `Bayer UK` are three client records. `Heathrow Southern Railway Limited` is not Heathrow Airport.
- **`client_id` is a record, not an organisation.** It is found by name, and is null on 1,353 rows whose name no single record bears.
- **Two pairs of records share a name:** `Ticketmaster` and `Association of Independent Multiple Pharmacies`. They keep their ids; a join on `client_name` finds both.
- **Respelling looks like churn.** 3,395 of 8,095 pairs of firm and client occur in one quarter only; part of that is the same client under another name (inference).

To follow an organisation, collect its spellings first:

```sql
select client_name, count(*) as client_quarters, count(distinct registrant_id) as firms,
    min(quarter_start) as first_quarter, max(quarter_start) as last_quarter
from duckdata.data.orcl.rcl.return_clients
where client_name ilike '%cadent%'
group by all
order by client_quarters desc;
```

## Joining ministers' meetings

Departments publish ministers' and permanent secretaries' [meetings](https://www.gov.uk/guidance/how-to-publish-ministerial-gifts-hospitality-travel-and-meetings) with organisations by name. They are not in the lake, and the two "were never designed to be reconcilable" ([research for the EIC, 2026](https://eic.independent-commission.uk/wp-content/uploads/2026/05/EIC-research-report-lobbying-May-2026.pdf), para 57):

- The register covers letters and calls too; the meetings lists do not. A client without a meeting proves nothing, nor does a meeting without a client.
- A meeting with a firm does not say for which client. A join on firm and quarter repeats each meeting once per client; only 1,081 of 4,604 returns with clients name exactly one.
- The often quoted "4%" is a share of **organisations**, not of meetings or lobbying: just under 4% of the groups in the 2015 meetings data were in the register, while the register's clients account for 8.6% of the meetings ([McKay and Wozniak](https://doi.org/10.1057/s41309-019-00074-9), pages 112 and 113).
