# Reading the PDFs

What the PDF of a filing looks like, by kind and age, and what a program meets in it. From a sample of 1,158 PDFs read on 2026-12-31: all 539 PTRs of 2026, 321 other filings of 2026, and 298 spread over the earlier folder years. `duckdata.data.house.financial_disclosures.pages` has the text, page by page ([how it is taken](clean_tables.md)).

## Scans and text

| `doc_id` | Made by | Text |
|---|---|---|
| 8 digits | The [e-filing system](https://fd.house.gov/Help/Financial%20Disclosure-toc.htm), from 2014 | Yes, in all 877 of the sample |
| 4 digits | The same system, for withdrawal notices | Yes, in all 22 |
| 7 digits | A scanner, from paper | None, in all 259 |

By the rule 14,192 of 42,343 index rows are scans:

| Folder year | Scans | Folder year | Scans |
|---|---:|---|---:|
| 2008 to 2012 | 100% | 2020 | 14% |
| 2013 | 79% | 2021 | 13% |
| 2014 | 56% | 2022 | 14% |
| 2015 | 41% | 2023 | 13% |
| 2016 | 37% | 2024 | 11% |
| 2017 | 30% | 2025 | 10% |
| 2018 | 31% | 2026 | 12% |
| 2019 | 22% | | |

- **No OCR has been run,** by the Clerk or by us. 78 recent scans name an OCR program as their producer, OmniPage CSDK 22, and still hold images only.
- **Scans are not random.** A filer tends to stay with paper, so leaving scans out leaves the same people out every year.
- **Many are handwritten, turned sideways or marked with stamps.** The forms to 2012 are landscape tables, scanned upright.
- **The Clerk's stamp has the hour of receipt.** A handwritten `MC`, `FM` or `CC` beside it seems to mean Member of Congress, former Member and congressional candidate (inference).
- **A scan can say what the list does not,** such as the seat and date of a [withdrawal](filing_types.md#notices).

## Text of e-filed PDFs

- **Encrypted, with no password.** The files forbid copying, and tools that heed that return nothing; `pdftotext`, `qpdf` and pypdfium2 read them. Some PTRs are not encrypted.
- **Small capitals are lost.** Headings and labels lose letters or change case, by the program that made the PDF:

| Meant | To March 2022 | From April 2022 |
|---|---|---|
| Filing Status: New | `FILING STaTUS: New` | `F S : New` |
| Subholding Of | `SUBHoLDING oF` | `S O :` |
| Filer Information | `filer information` | `F I` |
| Schedule A: Assets and "Unearned" Income | `scheDule a: aSSetS anD "unearneD" income` | `S A: A "U I` |
| Investment Vehicle Details | `aSSet claSS DetailS` | `I V D` |

- **To 2021 capitals in names and tickers change case too:** the text of a file says `General Electric Company (gE)`. The page shows `GE`, and so does `ptr_transactions`, which goes by the number of the glyph.
- **So search without regard to case,** and for both forms. `Filing ID #`, `Name:`, `Status:`, `State/District:`, the column heads, the amounts and "None disclosed." survive in all.
- **Rows wrap.** An asset's name, its code and the upper end of its band can stand on the next line: `$15,001 -` and below it `$50,000`. A page break repeats the column heads in the middle of a row.
- **Check boxes are drawn,** with stray letters (`j k l m n`) around them in older files. Which box is ticked does not come out as plain text: it is a letter of the font Marlett to 2021 (`b` after `gfedc`, `i` after `nmlkj`) and a drawn line since.

## An annual, candidate or termination report

1. **Head:** `Filing ID #10073174`, equal to `doc_id`.
2. **Filer:** Name, Status (Member, Former Member, Congressional Candidate), State/District.
3. **Filing:** Filing Type (Annual Report, Amendment Report, Candidate Report, New Filer Report, Terminated Filer Report), Filing Year, Filing Date, and for candidates Period Covered. The only place that states the period.
4. **[Schedules](schedules_and_value_bands.md)** A to I, or A, C to F and J, each with its table or "None disclosed." Under an asset come D (description), L (location) and C (comments).
5. **Investment vehicles:** name, owner, location.
6. **Three questions:** public offerings, trusts, exemption.
7. **Certification** and "Digitally Signed: name, date".

E-filed ones run to 51 pages in the sample, scans to 253. Of e-filed ones, all of this is read into [tables, one per schedule](clean_tables.md#how-the-schedules-are-read). The [e-filing manual](https://fd.house.gov/Help/Financial%20Disclosure-toc.htm) explains each field from the filer's side.

## A trade report

Head and filer as above, then the [table of trades](periodic_transaction_reports.md#the-columns). A trade in text, from [20030977](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2026/20030977.pdf):

```
3M Company Common Stock (MMM) P       01/17/2025   08/11/2025     $1,001 - $15,000
[ST]
F      S     : New
S           O : Merrill Lynch Investment Account #025
```

Every trade has one status line, so the two counts check a parser: 7,391 and 7,391 in the e-filed PTRs of 2026. The trades are in [`ptr_transactions`](clean_tables.md#how-the-trades-are-read).

## Notices

One page of letter text with a few fields, [listed by type](filing_types.md#notices). The Clerk's room printed on them (B-106, 135 or B-81 Cannon) dates the form, not the filing.

## Getting a PDF out of the lake

The lake holds each file as it was served, in parts of at most 4 MiB:

```python
import duckdb

con = duckdb.connect()
con.execute("attach 'ducklake:https://lake.mallard.fish/catalog.duckdb' as duckdata (read_only)")
parts = con.execute("""
    select content
    from duckdata.raw.house.financial_disclosures.documents
    where document_id = 'ptr-pdfs/2026/20033725'
    qualify dense_rank() over (partition by document_id order by dd_sourced_at desc) = 1
    order by part_no
""").fetchall()
with open("20033725.pdf", "wb") as pdf:
    pdf.write(b"".join(content for (content,) in parts))
```

Always filter on `document_id`: the table holds gigabytes.
