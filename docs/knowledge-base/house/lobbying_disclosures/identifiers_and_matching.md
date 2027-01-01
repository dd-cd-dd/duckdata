# Identifiers and matching

Which number stands for whom, how far it can be trusted, and how to find the same filing in the Senate's copy. Counts are of the crawl of 2026-12-31.

| Identifier | Column | Stands for | Unique? |
|---|---|---|---|
| House document ID | `member_name` | A filing | [Within a ZIP](#member_name) |
| House ID | `house_id`; `house_reg_id` on LD-203 | A registrant, and its client | [Yes](#house_id) |
| Senate ID | `senate_id`; `senate_reg_id` on LD-203 | The same, numbered by the Senate | [Registrant yes, client nearly](#senate_id) |
| none | `lobbyists`, `lobbyist_*` | A lobbyist | [Names only](#lobbyists-have-no-number) |
| none | `client_name` | A client across registrants | [Names only](#one-client-several-registrants) |

## `member_name`

The House's document number. LD-1 and LD-2 share a series, `200039048` to `301931333`; LD-203 have their own, `700057562` to `701332986`.

- **Within a ZIP** a number is one filing. **The key is `filename` with `member_name`.**
- **Across ZIPs** 17 LD numbers and 3 LC numbers occur twice. The LD ones are [test filings](coverage_and_comparability.md#test-filings) and real ones with the same number; the LC ones are the same three reports in the ZIPs of 2008 and of 2009.
- **Numbers rise with time** only roughly. Use `signed_date`.

## `house_id`

Nine digits: five for the registrant, four for the client. `house_id[:5]` equals `house_reg_id` of an LD-203.

- **The client number says nothing of the kind of client.** An organisation that lobbies for itself mostly has `0000`, but 32,513 of 159,874 such reports have another, mostly `0001`; and 31,283 reports of firms have `0000`. Use `self_select`.
- **313 registrations have the first five digits alone,** and one has none. They cannot be joined to a report by client.
- **It names a relationship, not a client:** the same client at two firms has two.

## `senate_id`

`<registrant>-<client>`, both of any length: `401108234-58733`. On most registrations (86%) the client part is not there, since the Senate gives it after filing (inference).

- **Registrants match one to one, nearly.** Of 9,922 House registrant numbers on reports, 4 have stood beside more than one Senate number, two of them through [test filings](coverage_and_comparability.md#test-filings); 10 Senate numbers have stood beside more than one House number.
- **Clients do not.** 6,904 of 75,403 House IDs have been filed with more than one Senate ID, up to 7. The usual case is one client filed first as `401108234-0002`, then as `401108234-58733`.
- **It is typed or pasted.** 2,328 reports have spaces, a second hyphen or a full stop in it. Clean it before a join: split at the first `-`, strip what is not a digit, compare as numbers.

**Use `house_id` to follow a client at a registrant over time.** Use the registrant part of `senate_id` to reach LDA.gov.

## Matching the Senate's copy

The House's files hold neither LDA.gov's `filing_uuid` nor any link to it. A filing goes to both at once, and both state when:

| House | [LDA.gov API](https://lda.gov/api/redoc/v1/) |
|---|---|
| `signed_date`, read as New York time; clean `signed_at` | `dt_posted` |
| `senate_id` before the `-`; `senate_reg_id`; clean `registrant_id` | `registrant.id` |
| `senate_id` after the `-`; clean `client_senate_id` | `client.client_id`, not `client.id` |
| First five digits of `house_id` | `registrant.house_registrant_id`, sometimes null |
| `report_year` | `filing_year` |
| `report_type`, and `Y` after it where `no_lobbying` is `Y`; of an amended LD-203 `MA`, `YA` | `filing_type` |

| Sent | The same filing has the same Senate registrant and | Found, of a sample |
|---|---|---|
| From 2022-02-18 | The same second | 148 of 150 |
| To 2022-02-15, with a time | A `dt_posted` 0 to 62 seconds after `signed_date`, half of them over 30; the same type, and client or lobbyist | 181 of 181 |
| To early 2015, a day alone | The same day, type and client; once in 19 `dt_posted` was just after the midnight that ended it | 19 of 19 |

- **The sample** is 14 pages of 25 filings each from LDA.gov, read on 2027-01-01: LD-1 and LD-2 of nine days from 2013 to 2024, LD-203 of five days from 2009 to 2026. The change is between 15 and 18 February 2022: until then `dt_posted` has fractions of a second and runs in batches a minute apart.
- **The two not found:** an LD-203 amendment that the House does not have, and a report the House states 10 seconds earlier.
- **Always compare type, year and name too.** Where they differ on the same second, the filing was still the same in all cases but one: names are typed anew at LDA.gov (`Riot Platforms` for `Riot Blockchain`, `Thomas` for `Tom`). The one is a termination for 2015 here and a fourth quarter of 2017 there.
- **Without type and name,** four of the 181 had a second filing of the registrant in the same minute.
- **On one side only,** for 2016: 222 of the Senate's 72,193 LD-1 and LD-2 are not here, and 1,219 of the House's 73,190 are not at LDA.gov ([compared whole](../../senate/lobbying_disclosures/coverage_and_comparability.md#against-the-houses-copy)).
- **In the clean tables** the two copies have the same names and codes: [one query joins them](../../senate/lobbying_disclosures/coverage_and_comparability.md#one-query-for-both), and finds 99.4% of the Senate's reports for 2016.
- **The key within the House:** registrant and second leave 100 of 1,011,885 LD-2 reports with a time not told apart, sent by one registrant in the same second for two clients. With the client's name every one is alone.
- **118,987 reports of up to early 2015 have a day and no time,** and 581,458 of those with a time were signed before March 2022.

```sql
-- the key to look up at LDA.gov, for one registrant's reports; signed_date has a time since early 2015,
-- and equals dt_posted since 2022-02-18
with archives as (
    from duckdata.raw.house.lobbying_disclosures.archives
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filename)
)
select
    member_name,
    try_cast(regexp_extract(senate_id, '^\s*([0-9]+)', 1) as bigint) as senate_registrant_id,
    strptime(signed_date, '%-m/%-d/%Y %-I:%M:%S %p') at time zone 'America/New_York' as posted_at,
    report_type || if(no_lobbying = 'Y', 'Y', '') as filing_type
from duckdata.raw.house.lobbying_disclosures.reports
join archives using (filename, dd_sourced_at)
where filename = 'LD/2026_3rdQuarter_XML.zip' and house_id[:5] = '36051'
order by posted_at;
```

## From a report to its registration

Join on `house_id`. 59,146 of 75,403 client relationships with a report have an LD-1 here; the others registered before the ZIPs fill up ([coverage](coverage_and_comparability.md#filings-by-year)). Several LD-1s share a `house_id` where one was amended (`RA`).

## From a report to contributions

`house_reg_id` of an LD-203 is `house_id[:5]` of an LD-2. 9,765 of 11,629 registrants with an LD-203 also have an LD-2 here, all but a few with the same Senate number.

- **A registrant's own report** has `filer_type` `O`, a lobbyist's `L`. Both have the registrant's number.
- **A lobbyist's report** joins to the lobbyists of LD-2 by registrant and name only. Of 27,724 pairs of registrant and lobbyist on LD-203 reports since the second half of 2019, 96.4% have their last name on an LD-2 of that registrant, and 91.1% the first name too.

## Lobbyists have no number

`lobbyist_id` on the LD-203 is null on all lobbyists' reports but 14: the House [leaves it out](reading_the_fields.md#contact-details-are-withheld). LDA.gov gives lobbyists an `id`, but one per name and registrant, by [its documentation](https://lda.gov/api/redoc/v1/).

- **Within a registrant,** first and last name in lower case are a fair key: 51,232 pairs of registrant and name on reports.
- **Across registrants** a name is not a person. The covered positions help, as they are often repeated word for word.
- **First names vary** between reports: with and without middle name, initial or nickname. Suffixes are in the last name or in their own field.

## One client, several registrants

There is no number for a client. Names are typed by each registrant, so the same one has several, with `Inc.`, a former name, or a parent.

- **"X on behalf of Y"** names two: the firm that pays the registrant, and the one that pays it. "(formerly known as Z)" keeps old names.
- **`self_select = 'Y'`** is safe: the client is the registrant, though its name is typed otherwise on 4,559 reports.
- **Names under one ID change:** 5,717 of 75,403 House IDs have more than one spelling of the client.

## To other House and Senate data

No other set shares a number with these. What can be tried is names, and each match is an inference:

| From | To | By |
|---|---|---|
| `contributions[].recipient_name` | Members and candidates | Name as typed: [honourees](reading_the_fields.md#who-gave-to-whom) |
| `contributions[].payee_name`, `pacs[].name` | FEC committees | Committee name; the FEC number is not asked for |
| `alis[].lobbyists[].covered_position` | Staff in the House's [statement of disbursements](../disbursements/README.md) | The lobbyist's name and the office named |
| `organization_name`, `client_name` | Sponsors in the House's [gift travel filings](../../../sourcing/house/GTF_gift_travel_filings.md); a registrant of lobbyists may pay for little of it | Name |
| `foreign_entities[].name` | [FARA](../../../sourcing/doj/FARA_foreign_agents_registration.md) principals; a [LEI](../../gleif/README.md) | Name and country |
