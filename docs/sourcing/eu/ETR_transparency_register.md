# EU Transparency Register (not collected)

Found through the [data.europa.eu dataset page](https://data.europa.eu/data/datasets/transparency-register?locale=en). Not in the lake yet.

One record is one registered interest representative: an organisation or self-employed person seeking to influence EU policy. Registrants file it themselves and renew it yearly. The European Parliament, Council and Commission run the register under the [2021 Interinstitutional Agreement](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=uriserv:OJ.L_.2021.207.01.0001.01.ENG). The joint register opened in [2011](https://transparency-register.europa.eu/find-out-more/history_en). A second file lists people accredited to enter Parliament.

## Coverage and limitations

- **Size:** 18,265 registrants in the 2026-12-19 file; 16,474 on 31 December 2025 ([2025 report](https://transparency-register.europa.eu/document/download/699a0b36-789d-400e-bc04-641e26939a8c_en?filename=22%20May%202026%20MB%20Annual%20Report%202025.pdf)), up from 13,118 a year earlier ([2024 report](https://transparency-register.europa.eu/document/download/4edaf52f-e103-4682-935e-457eeca1d6cc_en?filename=2024%20Annual%20report.pdf)). The head office can be in any country.
- **Left out:** registration is voluntary, but required for certain meetings and Parliament access. Public authorities, intergovernmental bodies, legal advice in proceedings, social dialogue and private individuals are exempt ([guidelines](https://transparency-register.europa.eu/guidelines_en)).
- **Money:** own-interest registrants give lobbying cost as a range. Intermediaries give revenue, with a bracket per client. Non-commercial registrants give their total budget, and name contributors above both €10,000 and 10% of it ([guidelines, heading 14](https://transparency-register.europa.eu/guidelines_en)).
- **2021 break:** a new form began on 20 September 2021, and older registrants had until 19 March 2022 to move ([2021 report](https://transparency-register.europa.eu/document/download/baf98862-2395-4e7c-a48b-a53cc40b3901_en?filename=ar_2021_en%20%282%29.pdf)). LobbyFacts found financial data missing from the daily XML until 13 May 2022 ([disclaimer](https://www.lobbyfacts.eu/disclaimer)).
- **History:** official half-yearly snapshots of organisations start in January 2015; past accredited persons have none. LobbyFacts is searchable for any date since 17 February 2012 ([how to](https://www.lobbyfacts.eu/how-to)), with gaps.
- **Quality:** entries are self-declared. Auditors found duplicates, missing costs, and EU grants matching Commission accounts in 6 of 135 cases ([ECA 05/2024](https://www.eca.europa.eu/ECAHTML/SR-2024-05/en/body.html), paragraph 68). The Secretariat checked 2,567 entries in 2025 ([2025 report](https://transparency-register.europa.eu/document/download/699a0b36-789d-400e-bc04-641e26939a8c_en?filename=22%20May%202026%20MB%20Annual%20Report%202025.pdf)).
- **Identifiers:** the key is the REG number, called TR Id before 2 April 2024 ([guidelines](https://transparency-register.europa.eu/guidelines_en)). The XML holds it without the `REG` prefix, such as `880143435725-46`. An entry removed under two years ago can return with its old number ([FAQ](https://transparency-register.europa.eu/faqs-and-contact_en)); LobbyFacts counts several hundred re-registrations under new ones ([disclaimer](https://www.lobbyfacts.eu/disclaimer)). The files have no LEI or VAT number.

## Links

| Link | Why |
|---|---|
| [Transparency Register](https://transparency-register.europa.eu/index_en) | Official landing page and search |
| [Dataset page](https://data.europa.eu/data/datasets/transparency-register?locale=en) | Every file; the page is a script shell to plain HTTP clients, so use the JSON record below |
| [Guidelines](https://transparency-register.europa.eu/guidelines_en) | Closest thing to field definitions: the form, heading by heading |
| [FAQs](https://transparency-register.europa.eu/faqs-and-contact_en) | Who registers, cost estimates, re-activation, what is not public |
| [2021 Interinstitutional Agreement](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=uriserv:OJ.L_.2021.207.01.0001.01.ENG) | The legal basis, OJ L 207; EUR-Lex returned an empty 202 to curl, text not read |
| [Conditions on contacts](https://transparency-register.europa.eu/conditions-contacts-eu-institutions_en) | Which meetings and access need registration, by institution |
| [Update or reactivate](https://transparency-register.europa.eu/apply-or-update/update-or-reactivate-your-registration_en) | Yearly update, suspension and removal rules |
| [History](https://transparency-register.europa.eu/find-out-more/history_en) | 2008 Commission register, then the 2011, 2014 and 2021 agreements |
| [Reports and publications](https://transparency-register.europa.eu/find-out-more/reports-and-publications_en) | Annual reports 2012 to 2025: counts by category, checks, removals |
| [ECA special report 05/2024](https://www.eca.europa.eu/ECAPublications/SR-2024-05/SR-2024-05_EN.pdf) | Audit of 2019 to 2022: data quality tests and lost history |
| [Ombudsman, February 2024](https://www.ombudsman.europa.eu/en/news-document/en/181772.md) | Maladministration finding on how complaints about entries were handled |
| [Commission meetings](https://data.europa.eu/data/datasets/european-commission-meetings-with-interest-representatives?locale=en) | Companion dataset: Commission meetings with interest representatives |
| [LobbyFacts](https://www.lobbyfacts.eu/about) | Third-party history since 2012, joined to Commission meetings; search results download |
| [LobbyFacts disclaimer](https://www.lobbyfacts.eu/disclaimer) | Archive gaps, duplicate registrants, how it derives lobbying costs |
| [Integrity Watch EU](https://integritywatch.eu/about) | Transparency International dashboards on the register and meetings |
| [eu-parl-observatory](https://github.com/Matteo404404/eu-parl-observatory) | 2026 open-source parser and CSVs: register, finances, Commission meetings |
| [eulob](https://github.com/AritzUMA/eulob) | R package: bundled catalogue of 21 lobbying registers, with name matching |
| [pudo/transparency-register](https://github.com/pudo/transparency-register) | Older scripts that parse and clean the XML; last push 2015 |

## Access

One anonymous GET returns the whole register as XML, rebuilt daily. Official history is 24 half-yearly exports, January 2015 to June 2026; revisions between those dates exist only at third parties.

| Channel | Result | Notes |
|---|---|---|
| [Organisations, current XML](https://transparency-register.europa.eu/odplastorganisationxml_en) | 200, 121 MB (24 MB gzipped locally), 18,265 rows | 301 to `https://ec.europa.eu/transparencyregister/public/files/ODP/download/XML/latest`. UTF-8, declared XML 1.1. File `ODP_19-12-2026.xml`, `exportDate` 2026-12-19 21:00 UTC. Key `identificationCode`, unique. Registered 2008-06-23 to 2026-12-15 |
| [Organisations, current XLS](https://transparency-register.europa.eu/odplastorganisationxls_en) | 200, 83 MB, 18,265 rows | `.../ODP/download/XLS/latest`. Old binary `.xls`, 51 columns, header on row 1; nested lists flattened into text; no last-update column. polars with calamine reads it |
| [Accredited persons, current XML](https://transparency-register.europa.eu/odplastaccreditedxml_en) | 200, 3.4 MB, 9,157 rows | `.../ODP/download/ACCRED_XML/latest`. Name, organisation, start and end date (`DD/MM/YYYY`). No person key; joins on `orgIdentificationCode` (3,311 organisations, 1 absent from the organisations file). No expired passes: end dates from 2026-12-20; 4 rows start after the export |
| Half-yearly archive, 2015 to 2024 | HEAD 200 on all 38 files, 38 to 86 MB per XML; 13 XML sampled | Direct links in the dataset record, such as [January 2015](https://data.europa.eu/euodp/en/data/storage/f/2023-05-11T111107/Organisations%20in%20Transparency%20Register%20-%202015%20-%20JANUARY.xml) (exported 2015-01-21, 7,526 rows by its own count). `ETag`, `Last-Modified` and ranges work; `If-None-Match` gave 304 |
| Half-yearly archive, 2025 and 2026 | Range GET 206 on all 8 files, HEAD 401; 83 to 113 MB per XML; all 4 XML sampled | `https://data.europa.eu/api/hub/store/data/<id>` (2025) and `https://data.europa.eu/data-management/store/api/data/sg/<id>` (2026). Newest: [June 2026](https://data.europa.eu/data-management/store/api/data/sg/01M323JV693WY8VP2989DA0ZR2), exported 2026-06-30, 17,424 rows by its own count. No `ETag` or `Last-Modified` |
| [Dataset record, JSON](https://data.europa.eu/api/hub/search/datasets/transparency-register) | 200, 60 KB | All 49 distributions: 3 current, 46 archived |
| [Register search](https://transparency-register.europa.eu/search-register_en) | 200, page shell only | Results are HTML fragments from `ec.europa.eu/transparencyregister/public/snippets/`. `registrants?lang=en` returned 200: letter A, 10 rows a page, 210 pages. It ignored a `queryText` parameter; the keyword search call was not found. No documented API found |
| [LobbyFacts search](https://www.lobbyfacts.eu/search-all) download | 200, CSV, 17,849 rows for 2026-12-19 (4.2 MB), 4,052 for 2012-03-01 (0.7 MB) | Form POST with any `cutoff_date` and `download=1`. 11 columns: cost, FTE, country, passes, meetings |
| LobbyFacts datacard CSV | 200, 94 KB for [Apple](https://www.lobbyfacts.eu/csv_export/588327811384-96) | `/csv_export/<id>`: 64 columns, one row per revision (29, 2013-06-20 to 2026-09-15). `/csv_export_meetings/<id>`: Commission meetings |
| [Wayback Machine index](https://web.archive.org/cdx/search/cdx?url=ec.europa.eu/transparencyregister/public/files/ODP/*&fl=timestamp,original,statuscode,mimetype,length) | 200 | Scattered 2026 captures of the daily files with status 200: 9 organisations XML, 1 XLS, 7 accredited persons. Some are labelled `text/html` at a similar size; none opened. Older captures, 2013 to 2020, sit under a `statistics.do?action=getLobbyistsXml` URL (not rechecked) |

### Policy

| Route | robots.txt | Policy found | Decision |
|---|---|---|---|
| Current files, `ec.europa.eu/transparencyregister/` | [Disallows](https://ec.europa.eu/robots.txt) | Dataset record: "European Commission reuse notice" ([Decision 2011/833/EU](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32011D0833)) | Use, with conditions |
| Half-yearly archive, `data.europa.eu` | [Allows](https://data.europa.eu/robots.txt) | Same notice to 2024. None on 2025 and 2026 files: the [portal](https://data.europa.eu/en/copyright-notice) defers to the source site, which is [CC BY 4.0](https://european-union.europa.eu/legal-notice_en) | Use, with conditions |
| Dataset record, `/api/hub/search/` | [Disallows](https://data.europa.eu/robots.txt) | Metadata is [CC0](https://data.europa.eu/en/copyright-notice); [API documented](https://data.europa.eu/api/hub/search/) | Use |
| Register search, `ec.europa.eu/transparencyregister/` | [Disallows](https://ec.europa.eu/robots.txt) | [CC BY 4.0](https://european-union.europa.eu/legal-notice_en) | Use, with conditions; not needed, the daily files hold every entry |
| LobbyFacts | [Allows](https://www.lobbyfacts.eu/robots.txt) | No data licence; [privacy page](https://www.lobbyfacts.eu/privacy), [disclaimer](https://www.lobbyfacts.eu/disclaimer) | Use, with conditions |
| Wayback Machine | [404](https://web.archive.org/robots.txt) | [Terms](https://archive.org/about/terms) of 2014-12-31, still current ([text without JavaScript](https://archive.org/metadata/ia-page-terms)): "scholarship and research purposes only", "not to collect or store personal data about anyone". [Bot rules](https://archive.org/developers/bots.html) | Not by script: the files name people. Not needed, the official archive covers organisations |

No EU policy on scripts or request rates was found.

- **EU files:** commercial and non-commercial reuse is allowed. Credit the source, indicate changes, do not distort the meaning.
- **Names of people:** data protection law applies to [our own processing](https://dataeuropa.gitlab.io/data-provider-manual/legal-notice/pers-data-protection/). Accredited persons are all names; organisation files can name self-employed registrants and donors ([notice](https://transparency-register.europa.eu/document/download/1cf9062f-8474-49d3-81f7-dad802819266_en?filename=PrivacyStatementConcerningRegistrant_en%20%284%29.pdf)).
- **LobbyFacts:** 2 seconds between requests; check figures against the official files.

### Keys and accounts

None needed.

### Difficulties

- The current organisations XML fails in expat, an XML 1.0 parser: it declares XML 1.1 and has 8 references to control characters such as `&#x2;`. It parses once they are removed.
- Four XML layouts by root namespace: `intws/20110715` (January 2015, rows named `interestRepresentativeNew`), `intws/20141104` (June 2015 to June 2020), `intws/20200626` (January 2021 to January 2022), `odp` (June 2022 on). 17 of 23 files sampled, the rest inferred from their neighbours. The dataset record dates the new format to 2022-04-28.
- Within `odp`, child elements are in the root namespace up to January 2024 and in none (`xmlns=""`) from June 2024. Match on local names.
- The three older layouts have a `status` element; `odp` has none.
- Archive gaps and mislabels: no January 2015 XLS, no January 2019 XML; the January 2026 "XLS" link serves the XML; June 2017 XML is labelled E00. The January 2025 XML was exported on 2024-12-31, its XLS is named 31-01-2025.
- No official archive of accredited persons.
- The organisations XML took 76 seconds and range requests were ignored; the dataset record warns that downloads may fail under load.
- LobbyFacts has no bulk file of revisions. One CSV per registrant at its 2-second `Crawl-delay` is about 10 hours for the 17,849 current ones (inferred); past registrants add more. Its [disclaimer](https://www.lobbyfacts.eu/disclaimer) reports archive gaps.
- A full official pull is 26 requests and about 1.9 GB: 23 archived XML files (1.7 GB), the January 2019 XLS and the two current XML files.

Observed 2026-12-20. Plain curl was accepted by every host in this table.

## Updates and revisions

| Aspect | Detail |
|---|---|
| Update frequency | Current files daily; archive twice a year (dataset record). The record was last modified 2026-08-24 |
| Publication lag | The file exported 2026-12-19 21:00 UTC was the latest at 17:30 UTC the next day. Archive lag unverified |
| Change detection | Current files have no `ETag` or `Last-Modified`: HEAD shows the date in `Content-Disposition`. Per row, `lastUpdateDate`, absent on 3,886 rows |
| Revised in place | Yes. The current file holds only the latest version of each entry; all but one `lastUpdateDate` are 2025-12-18 or later |
| Removed | The current file has no status or removal field, so a removed entry simply disappears (inferred). Missing the yearly update leads to suspension, then [removal](https://transparency-register.europa.eu/apply-or-update/update-or-reactivate-your-registration_en). Compare exports on `identificationCode` |
| Vintages | Official: half-yearly from January 2015. LobbyFacts: per revision from 2012. Keeping each daily XML is the only way to build a full official series |
