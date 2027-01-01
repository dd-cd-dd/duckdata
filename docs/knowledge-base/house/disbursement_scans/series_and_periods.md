# Series and periods

Every report with the period it covers, and what is missing between them. Periods are read from the titles, the only place in the raw tables that has them. Counts are of the 230 packages current on 2027-01-01.

| Series | Packages | Reports to add up |
|---|---:|---|
| [Annual accounts, 1824 to 1931](#annual-accounts-1824-to-1931) | 102 | One a year, some in two parts |
| [Other papers, 1836 to 1919](#other-papers) | 65 | None: lists, letters, and money that is in the annual accounts too, or of another officer |
| [Committee prints, 1961 to 1969](#committee-prints-1961-to-1969) | 14 | Three years, then eleven half years |
| [Semiannual reports, 1971 and 1972](#semiannual-and-quarterly-reports-1971-to-1994) | 2 | January to June of each |
| [Quarterly reports, 1982 to 1994](#semiannual-and-quarterly-reports-1971-to-1994) | 47 | 47 of 51 quarters |

## Before adding years up

- **A year is not always one report.** From 1875 to 1895 the Clerk also reported the months from July 1 to the day Congress met. The next annual report begins where that one ended: for fiscal 1882 add July 1 to December 5, 1881, to December 5, 1881, to June 30, 1882. So it is for fiscal 1884, 1890 and 1896 too; the first part of 1896 is inside the volume of fiscal 1895. Of fiscal 1876 the first part is here, and the report of December 22, 1876, does not say in its title whether it has the rest or the whole.
- **The joins overlap by a day or so.** The report of December 1889 ends with December 2, the next begins with December 1. Look for the same voucher in both.
- **The year changes in 1875** from December to November, to July to June. Payments from December 1874 to June 1875 may be in two reports: the title of March 3, 1875, states no period.
- **The subject grows.** To the 1870s the long reports are of the contingent fund alone. "Receipts and disbursements of the House" are in the titles from fiscal 1893. Clerks to Members are in them from fiscal 1920, which took the volume from 366 to 662 pages.
- **Committee prints and the Clerk's reports of 1964 to 1970 are two series:** the [prints have the contingent fund](accounts_and_categories.md#the-contingent-fund) without Members' payroll. The Clerk's own half-yearly reports of those years are not on govinfo.

- **The [sum of 1823 to 1835](https://www.govinfo.gov/app/details/SERIALSET-00288_00_00-017-0074-0000) holds the years before it again.** In the clean tables it is a `single matter`, so a sum over `clerk` leaves it out.

## What is missing

| Years | What | Else |
|---|---|---|
| Accounts of 1824, 1831, 1833, 1837, 1843, 1846, 1850, 1855, 1856, 1869, 1873 | No annual report seen. Which year a report without a stated period covers is an inference from its date | For 1843, 1846 and 1873 a list of employees. A [table of 1836](https://www.govinfo.gov/app/details/SERIALSET-00288_00_00-017-0074-0000) sums 1823 to 1835, so it has a figure for 1824, 1831 and 1833 |
| December 8, 1891, to June 30, 1892 | No report seen. That of December 1891 ends with the 7th | A [letter of April 1892](https://www.govinfo.gov/app/details/SERIALSET-02959_00_00-138-0161-0000) on the state of the contingent fund |
| July 1931 to June 1961 | Nothing. A "detailed statement of disbursements" for July 1960 to June 1961 seems to be in GPO's [Monthly Catalog](https://mocat.library.unt.edu/catalog/808-9386) of 1961 (seen in a search result; the page did not open) | |
| 1970; July to December 1971; July 1972 to 1981 | Nothing on govinfo | The [Boston Public Library](https://guides.bpl.org/Congress/Disbursements) lists scans of July 1970 to March 2008 on the Internet Archive |
| 1984 Q1, 1987 Q4, 1988 Q1, 1993 Q2 | Not on govinfo | The same |
| 1994 Q4 to 2009 Q2 | Not on govinfo | The same, to March 2008. From 2009 Q3: [Statement of Disbursements](../disbursements/README.md) |

Missing means not found by title on govinfo; scans are still being added ([coverage](../../../sourcing/house/SDS_disbursement_scans.md#coverage)).

The quarters of 1982 to 1994 without a report:

```sql
with reports as (
    from duckdata.raw.house.disbursement_scans.packages
    qualify dense_rank() over (partition by package_id order by dd_sourced_at desc) = 1
), quarters as (
    select unnest(generate_series(date '1982-01-01', date '1994-07-01', interval 3 month))::date as starts
)
select q.starts
from quarters as q
left join reports as r on r.date_issued between q.starts + interval 2 month and q.starts + interval 8 month
    and r.title ilike '%' || strftime(q.starts, '%B') || ' 1%'
where r.package_id is null
order by q.starts;
```

## Annual accounts, 1824 to 1931

"Printed" is GPO's issue date. That of H. Doc. 22-4, January 1, 1832, is too early: it is a paper of the session that began in December 1832. Six others are the end of the year reported, not a day of printing: June 30 of 1896 to 1899, 1901 and 1903. The title of eight reports from 1921 to 1931 states no year either: theirs is taken from the reports before and after. "Not stated" is a title without a period; until 1874 such a report covers the year to early December before its date, by the pattern of those that say so.

| Printed | Period | Pages | Report |
|---|---|---:|---|
| 1824-03-19 | Not stated | 9 | [H. Doc. 18-3](https://www.govinfo.gov/app/details/SERIALSET-00113_00_00-004-0003-0000) |
| 1825-12-13 | 1825 | 9 | [H. Doc. 19-10](https://www.govinfo.gov/app/details/SERIALSET-00131_00_00-011-0010-0000) |
| 1826-12-06 | 1826 | 5 | [H. Doc. 19-3](https://www.govinfo.gov/app/details/SERIALSET-00149_00_00-002-0003-0000) |
| 1827-12-10 | 1827 | 5 | [H. Doc. 20-5](https://www.govinfo.gov/app/details/SERIALSET-00169_00_00-006-0005-0000) |
| 1828-12-05 | 1828 | 8 | [H. Doc. 20-4](https://www.govinfo.gov/app/details/SERIALSET-00184_00_00-005-0004-0000) |
| 1829-12-21 | 2nd session of the 20th Congress | 8 | [H. Doc. 21-9](https://www.govinfo.gov/app/details/SERIALSET-00195_00_00-010-0009-0000) |
| 1830-12-13 | 1830, or "for the year 1831" | 8 | [H. Doc. 21-5](https://www.govinfo.gov/app/details/SERIALSET-00206_00_00-006-0005-0000) |
| 1832-01-01 | "1832" | 8 | [H. Doc. 22-4](https://www.govinfo.gov/app/details/SERIALSET-00233_00_00-005-0004-0000) |
| 1834-12-04 | 1834 | 8 | [H. Doc. 23-6](https://www.govinfo.gov/app/details/SERIALSET-00271_00_00-008-0006-0000) |
| 1835-12-16 | 1835 | 6 | [H. Doc. 24-19](https://www.govinfo.gov/app/details/SERIALSET-00287_00_00-004-0019-0000) |
| 1836-12-06 | 1st December, 1835, to 30th November, 1836 | 18 | [H. Doc. 24-7](https://www.govinfo.gov/app/details/SERIALSET-00301_00_00-008-0007-0000) |
| 1838-12-05 | "The past year" | 12 | [H. Doc. 25-6](https://www.govinfo.gov/app/details/SERIALSET-00344_00_00-007-0006-0000) |
| 1839-12-30 | 1839 | 10 | [H. Doc. 26-33](https://www.govinfo.gov/app/details/SERIALSET-00364_00_00-023-0033-0000) |
| 1840-12-10 | 1840 | 16 | [H. Doc. 26-7](https://www.govinfo.gov/app/details/SERIALSET-00382_00_00-008-0007-0000) |
| 1841-12-13 | 1841 | 16 | [H. Doc. 27-13](https://www.govinfo.gov/app/details/SERIALSET-00401_00_00-014-0013-0000) |
| 1842-12-13 | 1842 | 44 | [H. Doc. 27-10](https://www.govinfo.gov/app/details/SERIALSET-00418_00_00-011-0010-0000) |
| 1845-01-07 | 1844 | 218 | [H. Doc. 28-54](https://www.govinfo.gov/app/details/SERIALSET-00464_00_00-032-0054-0000) |
| 1845-12-03 | 18th January to 1st December, 1845 | 128 | [H. Doc. 29-15](https://www.govinfo.gov/app/details/SERIALSET-00482_00_00-004-0015-0000) |
| 1847-12-14 | 1st December, 1846, to 1st December, 1847 | 198 | [H. Misc. Doc. 30-6](https://www.govinfo.gov/app/details/SERIALSET-00523_00_00-007-0006-0000) |
| 1848-12-18 | 1848 | 332 | [H. Misc. Doc. 30-4](https://www.govinfo.gov/app/details/SERIALSET-00544_00_00-005-0004-0000) |
| 1849-12-31 | 1st December, 1848, to 6th December, 1849 | 146 | [H. Misc. Doc. 31-15](https://www.govinfo.gov/app/details/SERIALSET-00581_00_00-016-0015-0000) |
| 1851-12-11 | Not stated | 206 | [H. Misc. Doc. 32-2](https://www.govinfo.gov/app/details/SERIALSET-00652_00_00-003-0002-0000) |
| 1853-01-06 | Not stated | 192 | [H. Misc. Doc. 32-6](https://www.govinfo.gov/app/details/SERIALSET-00685_00_00-006-0006-0000) |
| 1854-01-04 | Not stated | 124 | [H. Misc. Doc. 33-6](https://www.govinfo.gov/app/details/SERIALSET-00741_00_00-007-0006-0000) |
| 1854-12-30 | Not stated | 152 | [H. Misc. Doc. 33-9](https://www.govinfo.gov/app/details/SERIALSET-00807_00_00-010-0009-0000) |
| 1857-12-18 | Year to December 1, 1857 | 164 | [H. Misc. Doc. 35-12](https://www.govinfo.gov/app/details/SERIALSET-00961_00_00-013-0012-0000) |
| 1858-12-13 | Not stated | 212 | [H. Misc. Doc. 35-4](https://www.govinfo.gov/app/details/SERIALSET-01016_00_00-005-0004-0000) |
| 1860-03-01 | Not stated | 208 | [H. Misc. Doc. 36-25](https://www.govinfo.gov/app/details/SERIALSET-01064_00_00-015-0025-0000) |
| 1861-01-01 | Not stated | 208 | [H. Misc. Doc. 36-13](https://www.govinfo.gov/app/details/SERIALSET-01103_00_00-014-0013-0000) |
| 1862-01-20 | Not stated | 202 | [H. Misc. Doc. 37-33](https://www.govinfo.gov/app/details/SERIALSET-01141_00_00-034-0033-0000) |
| 1863-02-21 | Not stated | 144 | [H. Misc. Doc. 37-24](https://www.govinfo.gov/app/details/SERIALSET-01171_00_00-025-0024-0000) |
| 1864-02-12 | Not stated | 48 | [H. Misc. Doc. 38-30](https://www.govinfo.gov/app/details/SERIALSET-01200_00_00-004-0030-0000) |
| 1865-01-30 | Not stated | 72 | [H. Misc. Doc. 38-29](https://www.govinfo.gov/app/details/SERIALSET-01232_00_00-030-0029-0000) |
| 1866-01-12 | Not stated | 62 | [H. Misc. Doc. 39-20](https://www.govinfo.gov/app/details/SERIALSET-01270_00_00-014-0020-0000) |
| 1867-01-01 | 1866 | 172 | [H. Misc. Doc. 39-21](https://www.govinfo.gov/app/details/SERIALSET-01302_00_00-022-0021-0000) |
| 1868-01-20 | Not stated | 232 | [H. Misc. Doc. 40-31](https://www.govinfo.gov/app/details/SERIALSET-01349_00_00-032-0031-0000) |
| 1869-01-19 | Not stated | 120 | [H. Misc. Doc. 40-25](https://www.govinfo.gov/app/details/SERIALSET-01385_00_00-026-0025-0000) |
| 1870-12-07 | Not stated | 164 | [H. Misc. Doc. 41-8](https://www.govinfo.gov/app/details/SERIALSET-01462_00_00-009-0008-0000) |
| 1871-12-05 | Not stated | 98 | [H. Misc. Doc. 42-7](https://www.govinfo.gov/app/details/SERIALSET-01524_00_00-008-0007-0000) |
| 1872-12-03 | Not stated | 106 | [H. Misc. Doc. 42-13](https://www.govinfo.gov/app/details/SERIALSET-01571_00_00-014-0013-0000) |
| 1874-12-11 | Not stated | 98 | [H. Misc. Doc. 43-10](https://www.govinfo.gov/app/details/SERIALSET-01653_00_00-011-0010-0000) |
| 1875-03-03 | Not stated | 92 | [H. Misc. Doc. 43-94](https://www.govinfo.gov/app/details/SERIALSET-01655_00_00-002-0094-0000) |
| 1875-12-06 | June 30, 1875, to December 6, 1875 | 32 | [H. Misc. Doc. 44-4](https://www.govinfo.gov/app/details/SERIALSET-01698_00_00-005-0004-0000) |
| 1875-12-06 | Year to June 30, 1875 | 100 | [H. Misc. Doc. 44-3](https://www.govinfo.gov/app/details/SERIALSET-01698_00_00-004-0003-0000) |
| 1876-12-22 | Not stated | 138 | [H. Misc. Doc. 44-12](https://www.govinfo.gov/app/details/SERIALSET-01762_00_00-013-0012-0000) |
| 1878-01-15 | Not stated: fiscal 1877, or the year 1877 | 152 | [H. Misc. Doc. 45-6](https://www.govinfo.gov/app/details/SERIALSET-01815_00_00-007-0006-0000) |
| 1878-12-20 | July 1, 1877 to June 30, 1878 | 198 | [H. Misc. Doc. 45-9](https://www.govinfo.gov/app/details/SERIALSET-01861_00_00-010-0009-0000) |
| 1879-12-10 | July 1, 1878 to June 30, 1879 | 186 | [H. Misc. Doc. 46-6](https://www.govinfo.gov/app/details/SERIALSET-01928_00_00-007-0006-0000) |
| 1881-03-01 | Not stated: fiscal 1880 by its place | 208 | [H. Misc. Doc. 46-18](https://www.govinfo.gov/app/details/SERIALSET-01981_00_00-018-0018-0000) |
| 1881-12-09 | July 1, 1880, to June 30, 1881 | 166 | [H. Misc. Doc. 47-6](https://www.govinfo.gov/app/details/SERIALSET-02035_00_00-007-0006-0000) |
| 1881-12-09 | July 1, 1881, to December 5, 1881 | 56 | [H. Misc. Doc. 47-5](https://www.govinfo.gov/app/details/SERIALSET-02035_00_00-006-0005-0000) |
| 1882-12-04 | December 5, 1881, to June 30, 1882 | 166 | [H. Misc. Doc. 47-11](https://www.govinfo.gov/app/details/SERIALSET-02115_00_00-010-0011-0000) |
| 1883-12-04 | June 30, 1882, to June 30, 1883 | 164 | [H. Misc. Doc. 48-8](https://www.govinfo.gov/app/details/SERIALSET-02213_00_00-008-0008-0000) |
| 1883-12-05 | July 1, 1883, to December 3, 1883 | 40 | [H. Misc. Doc. 48-9](https://www.govinfo.gov/app/details/SERIALSET-02213_00_00-009-0009-0000) |
| 1884-12-02 | December 4, 1883, to June 30, 1884 | 178 | [H. Misc. Doc. 48-5](https://www.govinfo.gov/app/details/SERIALSET-02310_00_00-006-0005-0000) |
| 1885-12-09 | June 30, 1884, to June 30, 1885 | 186 | [H. Misc. Doc. 49-5](https://www.govinfo.gov/app/details/SERIALSET-02406_00_00-006-0005-0000) |
| 1886-12-06 | July 1, 1885, to June 30, 1886 | 180 | [H. Misc. Doc. 49-4](https://www.govinfo.gov/app/details/SERIALSET-02488_00_00-005-0004-0000) |
| 1887-12-08 | July 1, 1886, to June 30, 1887 | 144 | [H. Misc. Doc. 50-15](https://www.govinfo.gov/app/details/SERIALSET-02565_00_00-016-0015-0000) |
| 1888-12-04 | July 1, 1887, to June 30, 1888 | 176 | [H. Misc. Doc. 50-16](https://www.govinfo.gov/app/details/SERIALSET-02654_00_00-016-0016-0000) |
| 1889-12-09 | July 1, 1889, to December 2, 1889 | 46 | [H. Misc. Doc. 51-14](https://www.govinfo.gov/app/details/SERIALSET-02760_00_00-012-0014-0000) |
| 1889-12-09 | Year to June 30, 1889 | 176 | [H. Misc. Doc. 51-13](https://www.govinfo.gov/app/details/SERIALSET-02760_00_00-011-0013-0000) |
| 1890-12-02 | 1st December, 1889, to 30th June, 1890 | 156 | [H. Misc. Doc. 51-6](https://www.govinfo.gov/app/details/SERIALSET-02869_00_00-007-0006-0000) |
| 1891-12-16 | July 1, 1890 to June 30, 1891, and July 1 to December 7, 1891 | 214 | [H. Misc. Doc. 52-4](https://www.govinfo.gov/app/details/SERIALSET-02959_00_00-005-0004-0000) |
| 1893-08-08 | July 1, 1892, to June 30, 1893 | 190 | [H. Misc. Doc. 53-5](https://www.govinfo.gov/app/details/SERIALSET-03151_00_00-006-0005-0000) |
| 1894-12-03 | July 1, 1893, to June 30, 1894 | 308 | [H. Misc. Doc. 53-5](https://www.govinfo.gov/app/details/SERIALSET-03327_00_00-006-0005-0000) |
| 1895-12-02 | July 1, 1894 to June 30, 1895, and July 1 to December 2, 1895 | 300 | [H. Doc. 54-16](https://www.govinfo.gov/app/details/SERIALSET-03399_00_00-003-0016-0000) |
| 1896-06-30 | December 2, 1895, to June 30, 1896 | 216 | [H. Doc. 54-19](https://www.govinfo.gov/app/details/SERIALSET-03505_00_00-006-0019-0000) |
| 1897-06-30 | July 1, 1896, to June 30, 1897 | 324 | [H. Doc. 55-165](https://www.govinfo.gov/app/details/SERIALSET-03667_00_00-021-0165-0000) |
| 1898-06-30 | July 1, 1897, to June 30, 1898 | 282 | [H. Doc. 55-18](https://www.govinfo.gov/app/details/SERIALSET-03778_00_00-004-0018-0000) |
| 1899-06-30 | Year to June 30, 1899 | 280 | [H. Doc. 56-20](https://www.govinfo.gov/app/details/SERIALSET-03954_00_00-002-0020-0000) |
| 1900-12-03 | Year to June 30, 1900 | 316 | [H. Doc. 56-19](https://www.govinfo.gov/app/details/SERIALSET-04134_00_00-001-0019-0000) |
| 1901-06-30 | Year to June 30, 1901 | 290 | [H. Doc. 57-21](https://www.govinfo.gov/app/details/SERIALSET-04322_00_00-001-0021-0000) |
| 1902-12-01 | Year to June 30, 1902 | 308 | [H. Doc. 57-23](https://www.govinfo.gov/app/details/SERIALSET-04489_00_00-001-0023-0000) |
| 1903-06-30 | Year to June 30, 1903 | 322 | [H. Doc. 58-17](https://www.govinfo.gov/app/details/SERIALSET-04670_00_00-001-0017-0000) |
| 1904-12-05 | Year to June 30, 1904 | 312 | [H. Doc. 58-21](https://www.govinfo.gov/app/details/SERIALSET-04829_00_00-001-0021-0000) |
| 1905-12-04 | Year to June 30, 1905 | 292 | [H. Doc. 59-23](https://www.govinfo.gov/app/details/SERIALSET-04984_00_00-002-0023-0000) |
| 1907-01-01 | Year to June 30, 1906 | 290 | [H. Doc. 59-27](https://www.govinfo.gov/app/details/SERIALSET-05150_00_00-002-0027-0000) |
| 1907-12-02 | Year to June 30, 1907 | 314 | [H. Doc. 60-27](https://www.govinfo.gov/app/details/SERIALSET-05377_00_00-002-0027-0000) |
| 1908-12-07 | Year to June 30, 1908 | 311 | [H. Doc. 60-1062](https://www.govinfo.gov/app/details/SERIALSET-05541_00_00-002-1062-0000) |
| 1909-12-07 | Year to June 30, 1909 | 349 | [H. Doc. 61-235](https://www.govinfo.gov/app/details/SERIALSET-05831_00_00-002-0235-0000) |
| 1910-12-05 | Year to June 30, 1910 | 378 | [H. Doc. 61-1077](https://www.govinfo.gov/app/details/SERIALSET-06067_00_00-002-1077-0000) |
| 1911-12-07 | Year to June 30, 1911 | 385 | [H. Doc. 62-242](https://www.govinfo.gov/app/details/SERIALSET-06318_00_00-002-0242-0000) |
| 1912-12-03 | Year to June 30, 1912 | 444 | [H. Doc. 62-986](https://www.govinfo.gov/app/details/SERIALSET-06491_00_00-002-0986-0000) |
| 1913-12-03 | Year to June 30, 1913 | 427 | [H. Doc. 63-357](https://www.govinfo.gov/app/details/SERIALSET-06750_00_00-002-0357-0000) |
| 1914-12-08 | Year to June 30, 1914 | 377 | [H. Doc. 63-1204](https://www.govinfo.gov/app/details/SERIALSET-06887_00_00-002-1204-0000) |
| 1915-12-14 | Year to June 30, 1915 | 331 | [H. Doc. 64-2](https://www.govinfo.gov/app/details/SERIALSET-07096_00_00-002-0002-0000) |
| 1916-12-04 | Year to June 30, 1916 | 338 | [H. Doc. 64-1379](https://www.govinfo.gov/app/details/SERIALSET-07236_00_00-002-1379-0000) |
| 1917-12-03 | Year to June 30, 1917 | 376 | [H. Doc. 65-387](https://www.govinfo.gov/app/details/SERIALSET-07441_00_00-002-0387-0000) |
| 1918-12-04 | Year to June 30, 1918 | 324 | [H. Doc. 65-1359](https://www.govinfo.gov/app/details/SERIALSET-07575_00_00-002-1359-0000) |
| 1919-12-01 | Year to June 30, 1919 | 366 | [H. Doc. 66-417](https://www.govinfo.gov/app/details/SERIALSET-07765_00_00-002-0417-0000) |
| 1920-12-07 | Year to June 30, 1920 | 662 | [H. Doc. 66-909](https://www.govinfo.gov/app/details/SERIALSET-07899_00_00-002-0909-0000) |
| 1921-12-05 | Year to June 30, 1921 | 572 | [H. Doc. 67-251](https://www.govinfo.gov/app/details/SERIALSET-08101_00_00-002-0251-0000) |
| 1922-12-04 | Year to June 30, 1922 | 551 | [H. Doc. 67-474](https://www.govinfo.gov/app/details/SERIALSET-08212_00_00-002-0474-0000) |
| 1923-12-05 | Year to June 30, 1923 | 505 | [H. Doc. 68-2](https://www.govinfo.gov/app/details/SERIALSET-08262_00_00-002-0002-0000) |
| 1924-12-01 | Year to June 30, 1924 | 432 | [H. Doc. 68-399](https://www.govinfo.gov/app/details/SERIALSET-08419_00_00-002-0399-0000) |
| 1925-12-07 | Year to June 30, 1925 | 469 | [H. Doc. 69-1](https://www.govinfo.gov/app/details/SERIALSET-08562_00_00-002-0001-0000) |
| 1926-12-06 | Year to June 30, 1926 | 443 | [H. Doc. 69-482](https://www.govinfo.gov/app/details/SERIALSET-08717_00_00-002-0482-0000) |
| 1927-12-05 | Year to June 30, 1927 | 452 | [H. Doc. 70-2](https://www.govinfo.gov/app/details/SERIALSET-08875_00_00-002-0002-0000) |
| 1928-12-03 | Year to June 30, 1928 | 452 | [H. Doc. 70-345](https://www.govinfo.gov/app/details/SERIALSET-09004_00_00-002-0345-0000) |
| 1929-12-02 | Year to June 30, 1929 | 464 | [H. Doc. 71-177](https://www.govinfo.gov/app/details/SERIALSET-09226_00_00-002-0177-0000) |
| 1930-12-01 | Year to June 30, 1930 | 452 | [H. Doc. 71-520](https://www.govinfo.gov/app/details/SERIALSET-09351_00_00-002-0520-0000) |
| 1931-12-07 | Year to June 30, 1931 | 463 | [H. Doc. 72-2](https://www.govinfo.gov/app/details/SERIALSET-09525_00_00-002-0002-0000) |

## Other papers

65 packages: 167 printed before 1940, less the annual accounts.

| What | Printed | Packages |
|---|---|---:|
| Accounts of the Sergeant at Arms: money drawn and disbursed, the Members' pay above all. December to December, 1 to 4 pages; one of 1862 is on a select committee | 1862, 1891 to 1918 | 22 |
| Lists of the Clerk's, Doorkeeper's and Postmaster's people with pay, and letters on rates of pay, extra pay, stationery and a bill for advertising | 1844 to 1919 | 38 |
| Other accounts of the contingent fund: the sums of 1823 to 1835, select committees (1862), committees of investigation (1868), the state of the fund (1892), certain payments (1896) | 1836 to 1896 | 5 |

- **The Sergeant at Arms' years do not match the Clerk's:** his run from December to December when the Clerk's are fiscal.
- **Letters answer a question of the House.** They are not a series, and a year without one means nothing.

## Committee prints, 1961 to 1969

"Detailed statement of disbursements", Committee on House Administration. Their `date_issued` is the first day of the period; when they were printed is not known.

| Period | Pages | Print |
|---|---:|---|
| July 1961 to June 1962 | 362 | [CPRT-88HPRT91477](https://www.govinfo.gov/app/details/CPRT-88HPRT91477) |
| July 1962 to June 1963 | 320 | [CPRT-88HPRT24312](https://www.govinfo.gov/app/details/CPRT-88HPRT24312) |
| July 1963 to June 1964 | 390 | [CPRT-88HPRT38270](https://www.govinfo.gov/app/details/CPRT-88HPRT38270) |
| July to December 1964 | 190 | [CPRT-89HPRT43080](https://www.govinfo.gov/app/details/CPRT-89HPRT43080) |
| January to June 1965 | 248 | [CPRT-89HPRT51653](https://www.govinfo.gov/app/details/CPRT-89HPRT51653) |
| July to December 1965 | 276 | [CPRT-89HPRT58477](https://www.govinfo.gov/app/details/CPRT-89HPRT58477) |
| January to June 1966 | 268 | [CPRT-89HPRT66280](https://www.govinfo.gov/app/details/CPRT-89HPRT66280) |
| July to December 1966 | 220 | [CPRT-89HPRT73899](https://www.govinfo.gov/app/details/CPRT-89HPRT73899) |
| January to June 1967 | 280 | [CPRT-90HPRT81448](https://www.govinfo.gov/app/details/CPRT-90HPRT81448) |
| July to December 1967 | 202 | [CPRT-90HPRT89427](https://www.govinfo.gov/app/details/CPRT-90HPRT89427) |
| January to June 1968 | 192 | [CPRT-90HPRT97015](https://www.govinfo.gov/app/details/CPRT-90HPRT97015) |
| July to December 1968 | 180 | [CPRT-90HPRT24252](https://www.govinfo.gov/app/details/CPRT-90HPRT24252) |
| January to June 1969 | 192 | [CPRT-91HPRT32075](https://www.govinfo.gov/app/details/CPRT-91HPRT32075) |
| July to December 1969 | 204 | [CPRT-91HPRT40559](https://www.govinfo.gov/app/details/CPRT-91HPRT40559) |

The number in an id is GPO's, not one of time.

## Semiannual and quarterly reports, 1971 to 1994

"Report of the Clerk of the House". Calendar quarters, each a House Document.

| Period | Printed | Pages | Report |
|---|---|---:|---|
| January to June 1971 | 1971-09-08 | 365 | [H. Doc. 92-155](https://www.govinfo.gov/app/details/SERIALSET-12948_02_00-002-0155-0000) |
| January to June 1972 | 1972-08-17 | 417 | [H. Doc. 92-346](https://www.govinfo.gov/app/details/SERIALSET-12991_02_00-002-0346-0000) |
| 1982 Q1 | 1982-05-19 | 1,524 | [H. Doc. 97-182](https://www.govinfo.gov/app/details/SERIALSET-13466_00_00-005-0182-0000) |
| 1982 Q2 | 1982-08-10 | 1,483 | [H. Doc. 97-223](https://www.govinfo.gov/app/details/SERIALSET-13471_00_00-003-0223-0000) |
| 1982 Q3 | 1982-11-30 | 1,356 | [H. Doc. 97-256](https://www.govinfo.gov/app/details/SERIALSET-13477_00_00-002-0256-0000) |
| 1982 Q4 | 1983-02-17 | 1,304 | [H. Doc. 98-20](https://www.govinfo.gov/app/details/SERIALSET-13520_00_00-010-0020-0000) |
| 1983 Q1 | 1983-05-17 | 1,514 | [H. Doc. 98-63](https://www.govinfo.gov/app/details/SERIALSET-13524_00_00-002-0063-0000) |
| 1983 Q2 | 1983-09-12 | 1,568 | [H. Doc. 98-109](https://www.govinfo.gov/app/details/SERIALSET-13528_00_00-002-0109-0000) |
| 1983 Q3 | 1983-11-18 | 1,537 | [H. Doc. 98-136](https://www.govinfo.gov/app/details/SERIALSET-13532_00_00-002-0136-0000) |
| 1983 Q4 | 1984-02-22 | 1,528 | [H. Doc. 98-175](https://www.govinfo.gov/app/details/SERIALSET-13571_00_00-010-0175-0000) |
| 1984 Q1 | | | Not on govinfo |
| 1984 Q2 | 1984-09-05 | 1,859 | [H. Doc. 98-247](https://www.govinfo.gov/app/details/SERIALSET-13582_00_00-002-0247-0000) |
| 1984 Q3 | 1985-01-03 | 1,855 | [H. Doc. 99-4](https://www.govinfo.gov/app/details/SERIALSET-13627_00_00-005-0004-0000) |
| 1984 Q4 | 1985-02-21 | 1,669 | [H. Doc. 99-31](https://www.govinfo.gov/app/details/SERIALSET-13632_00_00-003-0031-0000) |
| 1985 Q1 | 1985-05-21 | 1,824 | [H. Doc. 99-70](https://www.govinfo.gov/app/details/SERIALSET-13635_00_00-002-0070-0000) |
| 1985 Q2 | 1985-09-04 | 2,022 | [H. Doc. 99-102](https://www.govinfo.gov/app/details/SERIALSET-13639_00_00-002-0102-0000) |
| 1985 Q3 | 1985-11-12 | 1,854 | [H. Doc. 99-125](https://www.govinfo.gov/app/details/SERIALSET-13641_00_00-002-0125-0000) |
| 1985 Q4 | 1986-01-01* | 1,787 | [H. Doc. 99-165](https://www.govinfo.gov/app/details/SERIALSET-13686_00_00-002-0165-0000) |
| 1986 Q1 | 1986-05-05 | 1,808 | [H. Doc. 99-213](https://www.govinfo.gov/app/details/SERIALSET-13690_00_00-002-0213-0000) |
| 1986 Q2 | 1986-08-11 | 1,838 | [H. Doc. 99-255](https://www.govinfo.gov/app/details/SERIALSET-13695_00_00-002-0255-0000) |
| 1986 Q3 | 1987-01-06 | 1,611 | [H. Doc. 100-15](https://www.govinfo.gov/app/details/SERIALSET-13780_00_00-012-0015-0000) |
| 1986 Q4 | 1987-02-24 | 1,472 | [H. Doc. 100-35](https://www.govinfo.gov/app/details/SERIALSET-13783_00_00-002-0035-0000) |
| 1987 Q1 | 1987-05-21 | 1,882 | [H. Doc. 100-78](https://www.govinfo.gov/app/details/SERIALSET-13787_00_00-002-0078-0000) |
| 1987 Q2 | 1987-06-30* | 1,890 | [H. Doc. 100-101](https://www.govinfo.gov/app/details/SERIALSET-13792_00_00-002-0101-0000) |
| 1987 Q3 | 1987-11-17 | 1,778 | [H. Doc. 100-133](https://www.govinfo.gov/app/details/SERIALSET-13795_00_00-002-0133-0000) |
| 1987 Q4 | | | Not on govinfo |
| 1988 Q1 | | | Not on govinfo |
| 1988 Q2 | 1988-08-11 | 1,871 | [H. Doc. 100-222](https://www.govinfo.gov/app/details/SERIALSET-13882_00_00-002-0222-0000) |
| 1988 Q3 | 1989-01-03 | 1,732 | [H. Doc. 101-15](https://www.govinfo.gov/app/details/SERIALSET-13933_00_00-012-0015-0000) |
| 1988 Q4 | 1989-02-22 | 1,591 | [H. Doc. 101-28](https://www.govinfo.gov/app/details/SERIALSET-13935_00_00-002-0028-0000) |
| 1989 Q1 | 1989-03-31* | 1,736 | [H. Doc. 101-65](https://www.govinfo.gov/app/details/SERIALSET-13938_00_00-002-0065-0000) |
| 1989 Q2 | 1989-09-06 | 1,877 | [H. Doc. 101-92](https://www.govinfo.gov/app/details/SERIALSET-13943_00_00-002-0092-0000) |
| 1989 Q3 | 1989-11-16 | 1,764 | [H. Doc. 101-111](https://www.govinfo.gov/app/details/SERIALSET-13945_00_00-002-0111-0000) |
| 1989 Q4 | 1990-02-27 | 1,690 | [H. Doc. 101-153](https://www.govinfo.gov/app/details/SERIALSET-13990_00_00-002-0153-0000) |
| 1990 Q1 | 1990-05-21 | 1,858 | [H. Doc. 101-195](https://www.govinfo.gov/app/details/SERIALSET-13996_00_00-002-0195-0000) |
| 1990 Q2 | 1990-09-05 | 1,851 | [H. Doc. 101-230](https://www.govinfo.gov/app/details/SERIALSET-14002_00_00-002-0230-0000) |
| 1990 Q3 | 1991-01-03 | 1,674 | [H. Doc. 102-5](https://www.govinfo.gov/app/details/SERIALSET-14055_00_00-003-0005-0000) |
| 1990 Q4 | 1991-02-26 | 1,625 | [H. Doc. 102-46](https://www.govinfo.gov/app/details/SERIALSET-14058_00_00-002-0046-0000) |
| 1991 Q1 | 1991-05-21 | 1,808 | [H. Doc. 102-87](https://www.govinfo.gov/app/details/SERIALSET-14061_00_00-002-0087-0000) |
| 1991 Q2 | 1991-09-11 | 1,951 | [H. Doc. 102-138](https://www.govinfo.gov/app/details/SERIALSET-14067_00_00-002-0138-0000) |
| 1991 Q3 | 1991-11-22 | 1,934 | [H. Doc. 102-168](https://www.govinfo.gov/app/details/SERIALSET-14070_00_00-002-0168-0000) |
| 1991 Q4 | 1992-02-25 | 1,820 | [H. Doc. 102-194](https://www.govinfo.gov/app/details/SERIALSET-14107_00_00-004-0194-0000) |
| 1992 Q1 | 1992-05-28 | 2,157 | [H. Doc. 102-336](https://www.govinfo.gov/app/details/SERIALSET-14113_00_00-002-0336-0000) |
| 1992 Q2 | 1992-09-09 | 1,946 | [H. Doc. 102-368](https://www.govinfo.gov/app/details/SERIALSET-14118_00_00-003-0368-0000) |
| 1992 Q3 | 1993-01-05 | 1,829 | [H. Doc. 103-5](https://www.govinfo.gov/app/details/SERIALSET-14172_00_00-002-0005-0000) |
| 1992 Q4 | 1993-03-03 | 1,684 | [H. Doc. 103-53](https://www.govinfo.gov/app/details/SERIALSET-14177_00_00-005-0053-0000) |
| 1993 Q1 | 1993-05-25 | 1,969 | [H. Doc. 103-90](https://www.govinfo.gov/app/details/SERIALSET-14180_00_00-002-0090-0000) |
| 1993 Q2 | | | Not on govinfo |
| 1993 Q3 | 1993-11-17 | 1,944 | [H. Doc. 103-169](https://www.govinfo.gov/app/details/SERIALSET-14191_00_00-002-0169-0000) |
| 1993 Q4 | 1994-03-02 | 1,866 | [H. Doc. 103-214](https://www.govinfo.gov/app/details/SERIALSET-14234_00_00-002-0214-0000) |
| 1994 Q1 | 1994-05-25 | 2,031 | [H. Doc. 103-261](https://www.govinfo.gov/app/details/SERIALSET-14237_00_00-002-0261-0000) |
| 1994 Q2 | 1994-08-18 | 2,063 | [H. Doc. 103-294](https://www.govinfo.gov/app/details/SERIALSET-14242_00_00-009-0294-0000) |
| 1994 Q3 | 1994-11-29 | 1,863 | [H. Doc. 103-337](https://www.govinfo.gov/app/details/SERIALSET-14250_00_00-013-0337-0000) |

\* GPO's date is too early. The title of 1985 Q4 has "February 18, 1985", which must be 1986, that of 1987 Q2 September 9, 1987, and the date of 1989 Q1 is the last day of the quarter.

- **Late reports carry the next Congress's number:** 1982 Q4 is H. Doc. 98-20. Third quarters of election years are dated the first days of January.
- **The title of 1989 Q2 ends with "June 31"** and that of 1992 Q1 begins with "House document. No. 336.": parse the first month only.
