# Money of the committees

Where a committee's budget comes from, what the lines show of it, and how to compare the two. Spending is read from `duckdata.data.house.disbursements.transactions`, landed 2026-12-31: lines posted to 2026 Q3.

## The budget

| Step | Rule |
|---|---|
| Two years at once | Every standing and select committee but Appropriations asks for money at the start of a Congress. The House grants it in one *primary expense resolution*, with a limit for each committee and each session ([Committees' handbook](https://cha.house.gov/sites/evo-subsites/cha.house.gov/files/evo-media-document/committees-congressional-handbook-6.25.26_0.pdf), Biennial Funding): [H.Res. 197](https://www.govinfo.gov/content/pkg/BILLS-118hres197eh/html/BILLS-118hres197eh.htm) of 2023, [H.Res. 198](https://www.govinfo.gov/content/pkg/BILLS-119hres198eh/html/BILLS-119hres198eh.htm) of 2025 |
| Until it passes | In an odd year, 9% of the last session's amount for each month from January to March, by House Rule X, clause 7 (same place) |
| Year | January 3 to January 2, like a Member's. Nothing moves to the next session ([glossary, Authorization](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/glossary-of-terms)) |
| Reserve fund | For what nobody foresaw: $9 million a year in the 118th Congress, $2 million in the 119th. The Committee on House Administration (CHA) gives it out. In 2024: Judiciary $4,500,000 ([118-26](https://cha.house.gov/sites/evo-subsites/republicans-cha.house.gov/files/migrated/documents/198F9C9A2EC0143C7C187BFCE8F4AEF7AC614D347CE5632F7EEA109C58D733B0.cmte-res-118-26-reserve-fund-allocation---judiciary-cmte-4.5m.pdf)), House Administration $375,000 ([118-29](https://cha.house.gov/sites/evo-subsites/republicans-cha.house.gov/files/migrated/documents/1B4CAACF9927B7D33EB6D1C5EA23ED927016D639A16CFFDFAF93CA59651D47F9.cmte-res-118-29-reserve-fund-allocation---house-administration.pdf)) and $1,080,000, Education $450,000 ([118-35](https://cha.house.gov/sites/evo-subsites/republicans-cha.house.gov/files/migrated/documents/CFACAE31B90B3135311FE6A3D162A0FABDFB4D7E347F069311B1DBAD9DC1EC5B.cmte-res-118-35-reserve-fund-allocation---ed-worforce-and-cha.pdf)) |
| Franked mail | $5,000 a committee and session, which buys nothing else ([119-11](https://cha.house.gov/sites/evo-subsites/republicans-cha.house.gov/files/migrated/documents/6B71D5A74DF5C5A02C71D6291D454AEBE63FA27237CF934B003DE3BA9C37E4AC.cmte-res-119-11-franked-mail-allowances-for-committees.pdf)) |
| Interns | An allowance of their own since 2022, half to each party: $2.6 million for 2026 ([119-20](https://cha.house.gov/sites/evo-subsites/republicans-cha.house.gov/files/migrated/documents/2C4835DDE43B258377531E385931605C6107C9F1FD7F3CEFEE0ED7C48EA423C8.cmte-res-119-20-committee-house-paid-internship-program-allocation-2026.pdf)) |
| Appropriations | No resolution: a line of its own in the Legislative Branch appropriation, by fiscal year |
| Joint Committee on Taxation | The same, by fiscal year |

Each committee also hands CHA a monthly report with its spending, travel, staff and salaries, open to the public on CHA's site (handbook, Monthly Reports). It is not collected.

## In the lines

| Money | `appropriation` | `program` | Code |
|---|---|---|---|
| The resolution and the reserve fund | `SPECIAL & SELECT COMMITTEES` | `GENERAL EXPENDITURES` | `EXPEN` |
| Interns | `SPECIAL & SELECT COMMITTEES` or `APPROPRIATIONS COMMITTEE`, from 2022 Q2 | `INTERN ALLOWANCES` | `INTRN` |
| Franked mail | `ALLOWANCES & EXPENSES - C MAIL`, from 2020 Q1; $12,573 in all | `OFFICIAL MAIL` | `AE200` |
| Pandemic supplement, 2020 Q4 to 2022 Q1 | `SPECIAL & SELECT COMMITTEES`, `APPROPRIATIONS COMMITTEE` | `CARES SUPPLEMENTAL PL 116-136` | |
| Hearing rooms: sound, video, renovation | `HEARING ROOM ACTIVITIES`, then `SPECIAL & SELECT COMM-NO YEAR` from 2020 Q4 | `COMMITTEE BROADCAST ROOM`, `ADMIN (COMM ROOM)`, `LIFECYCLE (COMM ROOM)` | `CBROM`, `CBADM`, `CBLIF` |
| Appropriations | `APPROPRIATIONS COMMITTEE`, to 2010 Q3 `COMMITTEES` | `APPROPRIATIONS COMMITTEE` | `APEXP` |

The `program` of committees and of leadership is the same, `GENERAL EXPENDITURES`: tell them apart by `appropriation`.

## Limits and spending

$ million, by budget year, interns left out. The limit of 2024 includes the reserve fund.

| Committee | Code | 2023 limit | Spent | 2024 limit | Spent | 2025 limit | Spent |
|---|---|---:|---:|---:|---:|---:|---:|
| Oversight and Government Reform | `10GO000` | 14.77 | 12.71 | 15.15 | 14.69 | 15.15 | 13.83 |
| Judiciary | `10JU000` | 11.36 | 10.65 | 15.86 | 13.41 | 15.00 | 13.59 |
| Energy and Commerce | `10CM000` | 13.61 | 12.35 | 13.80 | 12.86 | 14.30 | 13.56 |
| Ways and Means | `10WM000` | 11.54 | 10.29 | 12.69 | 12.01 | 13.10 | 12.70 |
| Armed Services | `10NS000` | 11.72 | 10.37 | 13.02 | 11.04 | 12.99 | 10.54 |
| Transportation and Infrastructure | `10TI000` | 10.88 | 9.88 | 10.88 | 10.54 | 11.43 | 11.34 |
| Foreign Affairs | `10IR000` | 10.83 | 10.17 | 10.83 | 10.65 | 11.20 | 11.01 |
| Financial Services | `10BA000` | 10.19 | 8.80 | 10.19 | 9.63 | 10.50 | 10.18 |
| Education and Workforce | `10EE000` | 9.06 | 8.35 | 10.06 | 9.95 | 10.06 | 8.67 |
| Homeland Security | `10HM000` | 9.39 | 8.56 | 9.39 | 8.77 | 9.75 | 8.37 |
| Intelligence | `10IT000` | 8.20 | 7.36 | 9.00 | 8.75 | 9.30 | 8.91 |
| Natural Resources | `10RE000` | 8.77 | 7.32 | 8.77 | 8.62 | 9.18 | 8.09 |
| House Administration | `10HO000` | 7.41 | 6.59 | 9.36 | 9.12 | 8.03 | 6.63 |
| Science, Space, and Technology | `10SY000` | 6.84 | 6.13 | 7.27 | 6.57 | 7.47 | 7.14 |
| Agriculture | `10AG000` | 7.10 | 6.01 | 7.10 | 6.46 | 7.23 | 6.56 |
| Budget | `10BU000` | 6.00 | 5.73 | 6.00 | 5.59 | 6.00 | 5.73 |
| Veterans' Affairs | `10VR000` | 5.27 | 5.21 | 5.48 | 5.43 | 5.87 | 5.86 |
| Select Committee on the Chinese Communist Party | `10US000` | 4.47 | 3.80 | 4.42 | 4.40 | 5.00 | 4.86 |
| Ethics | `10SO000` | 4.52 | 3.92 | 4.76 | 4.23 | 4.53 | 4.38 |
| Rules | `10RU000` | 4.17 | 3.97 | 4.17 | 3.73 | 4.27 | 3.55 |
| Small Business | `10SM000` | 3.62 | 3.50 | 3.75 | 3.66 | 4.00 | 3.35 |
| All | | 179.71 | 161.65 | 191.93 | 180.14 | 194.35 | 178.84 |

No committee is over its limit in any year, which also says that the appropriation and the program of these lines are right. Bills still come in: 2025 is nearly complete, and posting for 2023 went on into 2026.

- The limit is for a committee, majority and minority together. The lines tell the two apart only where the office does: Energy and Commerce from 2026 (`10CM999`, `-MIN`).
- `TASK FORCE` (`10TF000`, 2024 Q3 to 2025 Q4, $1.6 million) has no limit of its own in H.Res. 197. Which money paid for it is unverified.
- Names change with each majority, as `COMMITTEE ON OVERSIGHT AND ACCOUNTABILITY`, which the 119th Congress calls Oversight and Government Reform: group by `organization_code` from 2022 Q4.

## Sample query

What each committee has spent of its 2025 limit:

```sql
select organization_code,
       max_by(office_name, quarter) as committee,
       sum(amount_usd) as spent_usd
from duckdata.data.house.disbursements.transactions
where budget_year = 2025
  and appropriation = 'SPECIAL & SELECT COMMITTEES'
  and program = 'GENERAL EXPENDITURES'
group by organization_code
order by spent_usd desc;
```
