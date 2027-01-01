# Reading the volumes

Read from all eight volumes: 1982, 1984, 1985 (both), 1987 (volume 1), 1988 (volume 1), 1989 (volume 2) and 1991 (volume 3). Of 1982, 1984 and 1985 only the first and last pages were looked at. Page texts had landed for 1991 alone; the others are read from the text in the PDF.

## Order of a volume

| Pages of the PDF | What |
|---|---|
| 1 | Cover: number of the House Document, period, statute, volume of how many |
| 3 | The Clerk's letter of submittal to the Speaker |
| 5 | "Alphabetical compilation" |
| 7 on | The reports, in order of last name, each with its continuation sheets, attachments, then amended forms and letters |

In the volumes of 1982 and 1984 and volume 1 of 1985 a blank form with its instructions stands on pages 5 to 8, the "Alphabetical compilation" on page 9 and the first report on page 11. Volume 2 of 1985 begins with a report on page 3.

There is no list of names and no index.

| Volume | PDF page less printed page | Seen |
|---|---:|---|
| 1982 | 10 | Page 1700, the last, is printed 1690 |
| 1984 | 10 | Page 1825 is printed 1815 |
| 1985, volume 1 | 10 | Page 1773 is printed 1763 |
| 1985, volume 2 | -1,786 | Page 4 is printed 1790: the numbers go on from volume 1 |
| 1987, volume 1 | 6 | Page 1902 is printed 1896 |
| 1988, volume 1 | 6 | Page 1909, the last, is printed 1903 |
| 1989, volume 2 | -1,706 | Page 7 is printed 1713: the numbers go on from volume 1 |
| 1991, volume 3 | -3,282 | Page 7 is printed 3289; the last, 1741, is 5023 |

**So volume 1 of 1989 had 1,712 printed pages and volumes 1 and 2 of 1991 together 3,288,** about what is missing. Printed page numbers stand sideways in the margin of most forms, and the text has them upside down: `962¢` for 3296.

## Finding a Member

The first page of a form has "(Full Name)" under the name, and a phrase with the year: "Financial Disclosure Statement for 1988" or "for Calendar Year 1991". First pages of the volumes whose page texts have landed:

```sql
with pages as (
    from duckdata.raw.house.printed_financial_disclosures.documents
    where media_type = 'text/xml'
    qualify dense_rank() over (partition by document_id order by dd_sourced_at desc) = 1
), texts as (
    select document_id,
        array_to_string(regexp_extract_all(string_agg(decode(content), '' order by part_no), 'CONTENT="([^"]*)"', 1), ' ')
            as words
    from pages
    group by document_id
), numbered as (
    select package_id, file_name, row_number() over (partition by package_id order by file_name) as pdf_page
    from (
        from duckdata.raw.house.printed_financial_disclosures.files
        qualify dense_rank() over (partition by package_id order by dd_sourced_at desc) = 1
    )
    where media_type = 'text/xml'
)
select n.package_id, n.pdf_page, left(t.words, 200) as starts_with
from numbered as n
inner join texts as t on n.file_name = t.document_id
where t.words ilike '%full name%' and t.words ilike '%calendar year%'
order by n.package_id, n.pdf_page;
```

How many first pages a rule finds in `page_text` of the clean table [`pages`](clean_tables.md), by either "(Full Name)" with "(Mailing Address)" or "FORM A" with "For use by". The blank form at the front counts too:

| Volume | Pages | First pages found | Median distance between them | Longest stretch without one |
|---|---:|---:|---:|---|
| 1982 | 1,700 | 464 | 3 | 175 pages |
| 1984 | 1,850 | 461 | 3 | 207 pages |
| 1985, volume 1 | 1,798 | 290 | 5 | 22 pages |
| 1985, volume 2 | 1,648 | 240 | 5 | 187 pages |
| 1987, volume 1 | 1,903 | 268 | 6 | 63 pages |
| 1988, volume 1 | 1,909 | 255 | 6 | 94 pages |
| 1989, volume 2 | 2,047 | 273 | 5 | 228 pages |
| 1991, volume 3 | 1,741 | 102 | 9 | 520 pages |

- **Some are amended forms,** some headings the text lost: of 1991 at least three names come twice within a few pages. A count of Members needs the names.
- **A long stretch is mostly one report with its attachments,** but a first page that was not recognised looks the same. The order of the names shows which.
- **A form takes two pages** on 1982 and 1984, four on 1985, five or six with its sheets on 1987 to 1989, nine and more on 1991.
- **A Member who files a computer listing** has only "see attached" on the form.

## Quality of the text

Page texts of the volume of 1991, made with Tesseract 5.1.0:

| | |
|---|---:|
| Pages | 1,741 |
| Without a word | 3 |
| Words on the median page; the most on one | 222; 1,046 |
| Mean confidence, `WC`, over pages | 0.83 |
| Pages under 0.5 | 4 |

| What | How it reads |
|---|---|
| Typed names, sources, amounts | Well |
| Handwriting | Not at all, or as noise |
| A tick in a column of a grid | As `X` with no sign of the column: the band of an asset on 1991 is lost in plain text. Use the place of the `X` in the ALTO, `HPOS`, or the image |
| Letters written in the column "Category", on 1987 to 1989 | Often, but `A` may be `Aa`, `B` be `BR` |
| The Clerk's stamp "Hand delivered", with date | As letters across the name, often upside down |
| Forms printed sideways, most of the grids of 1991 | By the page; some fail |
| The form's own words | Always there: filter out examples such as `ABC Corp` and `State College`, which are printed on every form of 1991 |

Account and tax numbers were blacked out before printing on a page seen; home addresses were not.
