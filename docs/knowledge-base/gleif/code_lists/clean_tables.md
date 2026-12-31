# GLEIF code lists: how the clean tables are derived

Why `duckdata.data.gleif.code_lists` has its shape, how to join it safely, what a build checks and what a person does when it refuses. Every column is in the [clean data dictionary](code_lists_clean_data_dictionary.md). The DDL and comments are [V39](../../../../incubator/V39__data_gleif_code_lists.sql), the build is [`_code_lists.py`](../../../../packages/dd_clean/src/dd_clean/gleif/_code_lists.py), the raw tables are in the [sourcing file](../../../sourcing/gleif/CODE_LISTS_names_behind_the_codes.md#raw-tables). Counts are of the lists as of 2026-12-31. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## Shape

One table per list, and a second for the accreditations of an issuer, which repeat.

| Rule | Why |
|---|---|
| A code has the column name it has in `golden_copy` | The join is then plain to see: `legal_form_code` to `legal_form_code`. These differ: `jurisdiction_code` joins `legal_jurisdiction`, `issuer_lei` joins `managing_lou_lei`, and `registration_authority_code` also joins `validation_authority_code` and `authority_code` |
| A code with several names has a row for each, numbered by `name_no` | The names are the data. `name_no = 1` is one row per code: the English name, else the first GLEIF lists |
| `registration_authorities` has one row per code, its countries in lists | The list repeats a register for each country it serves, 43 rows in all. A join on the code would count each French entity of `RA000189` 12 times |
| Text loses its outer spaces, no-break ones too, and an empty one is null | 20 names of legal forms end in a space. Nothing else in a text is changed |
| `''` in a list column is left out | The three special `RA` codes have no country |
| `accredited_as` has `/` for the `\/` GLEIF sends | It is a JSON escape sent twice |
| Exact repeats among a region's names are dropped | 10 of 6,260 |

What is odd at the source stays: a role whose legal form is not listed, an issuer accredited twice for one country.

## Joining

- **Filter `name_no = 1`** on `legal_forms`, `regions` and `roles`, in the join and not after it. Without it an entity counts once per name.
- **Use a left join.** `8888`, `9999` and 28 region codes have no name.
- **Show the place beside a name.** Forms and registers of different countries share names.

Which are the most frequent legal forms? After `8888`, no code yet (324,610), the Dutch *besloten vennootschap* (170,346), the Italian *Società A Responsabilità Limitata* (169,264) and India's Private Limited Company (159,100).

```sql
select e.legal_form_code, f.name, f.country, f.jurisdiction, count(*) as entities
from duckdata.data.gleif.golden_copy.lei_entities as e
left join duckdata.data.gleif.code_lists.legal_forms as f
    on e.legal_form_code = f.legal_form_code and f.name_no = 1
group by all
order by entities desc
limit 4;
```

## How it is written

`just build gleif code_lists` builds the lists one after the other, each from its current landing and in a transaction of its own; `just build gleif code_lists.roles` builds one. The two tables of the issuers are built from one landing and replaced together, by `code_lists.issuers`. A list that fails keeps its rows and holds back no other. All eight take about a second. `just build gleif` builds these and then the Golden Copy.

```sh
just scrape --from-scratch gleif code_lists
just build gleif code_lists
```

A code that GLEIF drops from a list leaves the table with the next build. Raw keeps every version landed.

## What a person does when a check refuses

The command logs the check with the first rows that fail it, goes on with the other lists, and exits 1 naming those that failed.

| Message | Refuses | What to do |
|---|---|---|
| `holds nothing: just scrape ...` | A list that has never landed | Run the command it gives |
| `unique_key` | A repeated key: for names, the same code, language and name twice; for `registration_authorities`, a code whose names or website differ between its countries | Read the rows in raw. If GLEIF now means it so, change the key or the shape |
| `nothing to write` | A table with no rows | Look at the landing in raw |
| `column_emptied` | A column that has values in the table being replaced and none in the new build | GLEIF has stopped filling it, or sends it in another form. Compare the current landing in raw with the one before |
| `GLEIF status not in _code_lists.py: X` | A status that is not `ACTV` or `INAC` | Find out what it means, add it to `_code_lists.py` and to the [dictionary](code_lists_clean_data_dictionary.md) |
| A conversion error | A date in another form | Read the row in raw |
| A not-null constraint | A column that has always been sent is missing | If the list is right, allow the null in a new migration, and in the dictionary |

One finding is logged as a warning and refuses nothing: roles whose legal form is not in `legal_forms`, by code. Today it names [15](README.md#roles).

## Deliberately left out

- **`modification`, `modification_date` and `reason` of a role:** empty on every row. Raw has them.
- **The language in words:** `language_code` says it, and the words are spelt in several ways.
- **The `name` of a region:** null on every row.
- **Any repair:** the 15 legal form codes, `rs` for Serbian, spellings, web addresses without `http`.
- **History.** Query raw by `version` or `dd_sourced_at`.
- **RDF.** The [mapping](../golden_copy/rdf.md) covers the Golden Copy only.

## Reference figures

A later version of a list moves them; no check holds them.

| Figure | Value |
|---|---|
| Rows of each table | [data dictionary](code_lists_clean_data_dictionary.md#tables) |
| Codes: `legal_forms`, `roles`, `regions` | 3,599, 2,127, 5,046 |
| Codes with several names: `legal_forms`, `roles`, `regions` | 277, 219, 961 |
| `legal_forms.status`, by code | `ACTV` 3,448, `INAC` 151 |
| `registration_authorities` that serve several countries | 9 |
| `issuer_jurisdictions` for funds | 923 |
