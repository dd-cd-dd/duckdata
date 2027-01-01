# Reading the volumes

How a page is laid out in each period, where things stand, and how far the machine-read text can be trusted. Read from the volumes whose PDFs had landed by 2027-01-01: January to June 1969, January to June 1971, 1989 Q4 and 1994 Q3. The pages of the reports before 1961, and of the other quarters, have not been read for this page.

## Layouts

| Volume | Columns | A line looks like |
|---|---|---|
| Committee print, 1969 | Date, number, account as heading, amount | `Jan. 21   454   Chesapeake & Potomac Telephone Co.:` and below it `Official telephone service, Apr. 13-Oct. 28, 1968 ..... $50.10` |
| Report of 1971, salaries | Name; title and days; amount | `BRITT, PHYLLIS   SECRETARY, FROM APRIL 28 ...... $1,400.01` |
| Report of 1971, contingent fund | As in 1969 | `May 24   7336   Adrienne Fields:` and below it what for, and `$338.00` |
| Quarterly report, 1989 | Date, voucher no., payee, service dates, description, ($) amount | `10-04   9271610003   Do   12/11/89-12/10/90   RENEWAL ...   255.00` |

- **Payee and amount are on different lines** in 1969 and 1971. One payee can have several amounts under it, each with a purpose.
- **Dates and numbers are printed once** for a run of lines: an empty place means "as above". In 1971 the year stands alone at the head of a column.
- **`Do` is ditto,** the payee above.
- **A salary line has no date and no voucher number** in 1989, only the days served.
- **A short period is written out** in 1971 (`FROM APRIL 28`, `TO JAN. 2`). No days means the whole half year.
- **Amounts in parentheses are negative:** refunds and checks cancelled. Text in parentheses is a [charge inside the House](accounts_and_categories.md#charges-in-parentheses).
- **Each office ends with totals,** `EXPENDITURES FOR 4TH QUARTER`, and an account with `Total paid from 1971 appropriations`. Leave them out of a sum, or use them to check it.
- **`Con.` and `Continued`** mark a heading repeated on the next page.

## Voucher numbers of the quarterly reports

Ten digits in 1989, which seem to hold a date: `9276070001` is year 198**9**, day **276** (October 3), then a batch and a line. This is an inference, tested on two volumes:

| Of the lines with a payment date and a ten-digit number | 1989 Q4 | 1994 Q3 |
|---|---:|---:|
| Lines | 26,693 | 29,973 |
| Number begins with the last digit of the year | 99.9% | 100% |
| Payment date is 0 to 7 days after the day in the number | 96.6% | 98.8% |

So the number says when a claim was entered, and the date beside it when it was paid. Claims entered in the last days of September 1989 are in the volume that begins with October. In the older volumes numbers run upwards: in 1969 from 7 on January 2 to 3042 on June 19, in 1971 from 4515 on January 15 to 8527 on June 30, which looks like a count over the fiscal year.

## Where things stand

| Volume | PDF page less printed page | Front matter |
|---|---:|---|
| `CPRT-91HPRT32075` (1969) | 8 | Foreword 5, contents 7 |
| `SERIALSET-12948_02_00-002-0155-0000` (1971) | 6 | Letter to the Speaker, accountability 7 |
| `SERIALSET-13990_00_00-002-0153-0000` (1989 Q4) | 10 | Contents 5, accountability 7 |
| `SERIALSET-14250_00_00-013-0337-0000` (1994 Q3) | 10 | The same |

- **Use the index of a quarterly volume** to find a person: it gives printed pages. The first page of the contents and of the index is often in the catalogue record, `Table of contents, p. V.` and `Index, p. 1627.`
- **The n-th page text by file name is page n of the PDF,** whatever number the name bears.

## Quality of the text

By the page files read, the text of 1971 was made with [Tesseract](https://github.com/tesseract-ocr/tesseract) 5.1.0 and that of the 1969 committee print with ABBYY FineReader (`softwareName` in the ALTO). Two programs state their confidence each in its own way, so compare `WC` within one of them. Amounts that are malformed are 0.4% in the 1969 sample, 15.5% in 1971, 0.9% in 1989 and 0.8% in 1994 ([sourcing](../../../sourcing/house/SDS_disbursement_scans.md#format)).

Page texts landed by 2027-01-01 of four reports:

| | January to June 1969 | January to June 1971 | 1989 Q4 | 1993 Q4 |
|---|---:|---:|---:|---:|
| Pages | 192 | 365 | 1,690 | 1,866 |
| Without a word | 5 | 1 | 4 | 5 |
| Words on the median page | 530 | 662 | 479 | 486 |
| Mean confidence, `WC`, over pages | 0.81 | 0.66 | 0.89 | 0.89 |
| Pages under 0.5 | 0 | 81 | 0 | 0 |

What goes wrong, as seen:

| Error | Example | What to do |
|---|---|---|
| Leader dots read as letters | `cccesccsssccsscsscscscccsas`, `eccecccccccess` | Drop words made of `c`, `e`, `s` and dots between a title and an amount |
| The comma in an amount lost or read as a digit | `29450.01` for 2,450.01; `14662.51` for 1,462.51 or 1,662.51 | Do not repair by rule alone. Check against the office's or the account's total |
| First figure lost | `,000.00` | The same |
| Names changed by a letter | `FQUIPMENT ALLOWANCE` beside `EQUIPMENT ALLOWANCE` | Match loosely |
| Margin text in the lines | `962¢`, `06€T`: page numbers and printer's marks set sideways | Ignore |
| A wrapped description pushes the amount away | 1989, long travel lines | Join lines by their place on the page, from the ALTO `VPOS`, not by order |
| Whole fields missing | Dates and parts of names in 1989 | See the page image |

- **High confidence is not truth.** `WC` speaks of words found, not of those missed.
- **The totals are the best test.** The [statement of accountability](accounts_and_categories.md#statement-of-accountability), the summary by appropriation and each office's block add up in print.

## Words of a page

The text is XML: the words are in `CONTENT`, with `&amp;` for `&`. Pages that name a payee, in the reports whose page texts have landed:

```sql
with pages as (
    from duckdata.raw.house.disbursement_scans.documents
    where media_type = 'text/xml'
    qualify dense_rank() over (partition by document_id order by dd_sourced_at desc) = 1
), texts as (
    select document_id,
        array_to_string(regexp_extract_all(string_agg(decode(content), '' order by part_no), 'CONTENT="([^"]*)"', 1), ' ')
            as words
    from pages
    group by document_id
)
select document_id, substr(words, greatest(1, position('Chesapeake' in words) - 20), 120) as around
from texts
where words like '%Chesapeake%'
order by document_id
limit 10;
```

For columns, take `HPOS` and `VPOS` of each `String` too, or run `pdftotext -layout` on the PDF. The [clean tables](clean_tables.md) have the lines already read.
