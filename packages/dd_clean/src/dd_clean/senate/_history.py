"""The Senate's historical lists as rows, and the Bioguide ID of every Senator they name.

The Historical Office serves them as pages to read: a PDF of each Senator's service since 1789, and
HTML tables of those appointed, those who died in office and the former Senators, most of whom they
link to the Bioguide. The PDF has no IDs: ``lay_history`` finds them by name, State and time among
all that first-party sources tell of Senators.
"""

import html
import io
import re
from collections.abc import Mapping
from datetime import date, datetime
from typing import Final

import duckdb
import polars as pl
import pypdf

from dd_clean._member_lists import STATES, lay, served

CHRONOLOGY: Final = "artandhistory/history/resources/pdf/chronlist.pdf"
APPOINTED: Final = "senators/AppointedSenators.htm"
DIED: Final = "senators/SenatorsDiedinOffice.htm"
LIVING: Final = "senators/Biographical/former_senators_alphabetical.htm"
NECROLOGY: Final = "senators/Biographical/necrology.htm"
CHANGED: Final = "senators/SenatorsWhoChangedPartiesDuringSenateService.htm"
_MONTH: Final = (
    "(?:January|February|March|April|May|June|July|August|September|October|November|December|"
    "Nov\\.)"
)
_ROW: Final = re.compile(
    rf"^\s*(?:(?P<day>{_MONTH} \d{{1,2}}|\(unknown\)) +)?(?P<name>[^()\d*•][^()\d]*?(?: 1st,)?"
    r"(?:\([^()]+\)[^()\d]*)?)(?P<a>\d{1,2})? *,? *\((?P<party>[^()]+?)- ?(?P<state>[A-Z]{2})\) ?"
    r"(?P<b>\d{1,2}(?= |$))? *(?P<end>.*?)\s*$"
)
_LINK: Final = r'<a [^>]*href="([^"]*)"[^>]*>(.*?)</a>'


def _text(fragment: str) -> str:
    shown: str = re.sub(r"(?is)<sup>.*?</sup>", " ", fragment)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", shown))).strip()


def _day(text: str, *shapes: str) -> date | None:
    """``text`` as a day by the first of ``shapes`` it has, none where it is not one."""
    for shape in shapes:
        try:
            return datetime.strptime(text, shape).date()  # noqa: DTZ007
        except ValueError:
            continue
    return None


def _member(cell: str) -> tuple[str | None, str, str | None, str | None]:
    """A cell ``<a>Name</a> (Party-ST)``: its Bioguide ID, the name, the party, the State.

    The pages leave out the link, the party or, once, both in brackets.
    """
    link = re.search(r"/bio/([A-Z]\d{6})", cell)
    shown: str = _text(re.sub(r'(?is)<span style="display: ?none">.*?</span>', "", cell))
    name, party, state = re.findall(r"^(.*?) *(?:\((?:([^()]*?) ?- ?)?([A-Z]{2})\).*)?$", shown)[0]
    return link[1] if link else None, name, party or None, state or None


def read_chronology(document: bytes) -> pl.DataFrame:
    """Every period of service in the Historical Office's chronological list, in its order."""
    year: int = 0
    day: str = ""
    rows: list[dict[str, str | int | date | None]] = []
    notes: dict[str, str] = {}
    for page in pypdf.PdfReader(io.BytesIO(document)).pages:
        note: str | None = None
        for line in (x.strip() for x in page.extract_text().split("\n")):
            if heading := re.search(r"\* ?\* ?\* ?(\d{4}) ?\* ?\* ?\*", line):
                year, note = int(heading[1]), None
            elif (begun := re.match(r"(\d{1,2}) ([A-Z].*)", line)) and int(begun[1]) == len(
                notes
            ) + 1:
                note = begun[1]
                notes[note] = begun[2]
            elif year and (row := _ROW.match(line)):
                day, note = row["day"] or day, None
                end: str = re.sub(r"^(\w+ \d+) (\d{4})$", r"\1, \2", row["end"].rstrip(","))
                rows.append(
                    {
                        "name_as_printed": row["name"].strip(" ,"),
                        "party": row["party"],
                        "state": row["state"],
                        "start_year": year,
                        "start_as_printed": f"{day}, {year}",
                        "start_date": _day(
                            f"{day}, {year}".replace("Nov.", "November"), "%B %d, %Y"
                        ),
                        "end_as_printed": row["end"] or None,
                        "end_date": _day(end.replace("Nov.", "November"), "%B %d, %Y"),
                        "other_service": None,
                        "footnote_no": row["a"] or row["b"],
                    }
                )
            elif rows and re.match(r"\((?:Served|First served|Prior service)", line):
                rows[-1]["other_service"] = line.strip("()")
            elif year and re.search(r"\([^()]+-[A-Z]{2}\)", line):
                raise ValueError(
                    f"the chronological list of Senators has a line of no known shape: {line}"
                )
            elif note is not None and line:
                notes[note] += f" {line}"
    if not rows:
        raise ValueError("the chronological list of Senators has no row that can be read")
    return (
        pl.DataFrame(
            rows,
            {
                "name_as_printed": pl.String(),
                "party": pl.String(),
                "state": pl.String(),
                "start_year": pl.Int32(),
                "start_as_printed": pl.String(),
                "start_date": pl.Date(),
                "end_as_printed": pl.String(),
                "end_date": pl.Date(),
                "other_service": pl.String(),
                "footnote_no": pl.String(),
            },
        )
        .with_columns(
            footnote=pl.col("footnote_no").replace_strict(
                notes, default=None, return_dtype=pl.String()
            ),
            # three are printed without a comma: "Wagner Robert F.", "Benjamin Fitzpatrick"
            name=pl.col("name_as_printed")
            .str.replace(r"^([^ ,]+) ([^ ,]+ [A-Z]\.)$", "$1, $2")
            .str.replace(r"^([^ ,]+) ([^ ,]+)$", "$2, $1"),
        )
        .with_row_index("service_no", 1)
        .with_columns(pl.col("service_no").cast(pl.Int32()))
    )


def read_appointed(page: str) -> pl.DataFrame:
    """Those appointed to a vacant seat since 1913, in the page's order.

    One row has no name: ``lay_history`` fills it from the chronological list.
    """
    notes: dict[str, str] = {
        n: _text(said)
        for n, said in re.findall(
            r"(?is)<(?:p|li|div)[^>]*>\s*(\d{1,2})\. (.*?)</(?:p|li|div)>", page
        )
    }
    rows: list[
        tuple[
            str | None,
            str,
            str | None,
            str | None,
            str,
            date | None,
            date | None,
            str,
            str | None,
            str | None,
        ]
    ] = []
    for cells in (re.findall(r"(?is)<td[^>]*>(.*?)</td>", row) for row in _rows(page)):
        if len(cells) != 4 or "display:none" not in cells[1]:
            continue
        seen: list[str] = [_text(re.sub(r"(?is)<span.*?</span>", "", c)) for c in cells[1:3]]
        note = re.search(r"(?is)<sup>\s*(\d+)\s*</sup>", "".join(cells))
        number: str | None = note[1] if note else None
        began, sworn = (_day(x, "%b %d, %Y", "%B %d, %Y") for x in seen)
        surname: str = _text(cells[0].partition("</span>")[0])
        rows.append(
            (
                *_member(cells[0]),
                surname,
                began,
                sworn,
                _text(cells[3]),
                number,
                notes.get(number or ""),
            )
        )
    return pl.DataFrame(
        rows,
        {
            "bioguide_id": pl.String(),
            "name": pl.String(),
            "party": pl.String(),
            "state": pl.String(),
            "surname": pl.String(),
            "appointed_date": pl.Date(),
            "oath_date": pl.Date(),
            "elected": pl.String(),
            "footnote_no": pl.String(),
            "footnote": pl.String(),
        },
        orient="row",
    )


def _rows(page: str) -> list[str]:
    return re.findall(r"(?is)<tr\b[^>]*>(.*?)</tr>", page)


def read_died(page: str) -> pl.DataFrame:
    """Those who died in office since 1790, in the page's order."""
    rows: list[tuple[str | None, str, str | None, int, int, date | None, bool]] = []
    for cells in (re.findall(r"(?is)<td[^>]*>(.*?)</td>", row) for row in _rows(page)):
        if len(cells) != 3 or not (at := re.fullmatch(r"(\d+)/(\d)", _text(cells[1]))):
            continue
        member, name, _, state = _member(cells[0])
        died: str = _text(cells[2])
        day: date | None = _day(died.rstrip("* "), "%m/%d/%Y")
        rows.append((member, name, state, int(at[1]), int(at[2]), day, "*" in died))
    return pl.DataFrame(
        rows,
        {
            "bioguide_id": pl.String(),
            "name": pl.String(),
            "state": pl.String(),
            "congress": pl.Int16(),
            "session": pl.Int8(),
            "died_date": pl.Date(),
            "after_adjournment": pl.Boolean(),
        },
        orient="row",
    )


def read_former(living: str, necrology: str) -> pl.DataFrame:
    """The former Senators alive and, after them, those who died since 2000 with their service."""
    rows: list[tuple[str | None, str, str | None, str | None, list[str] | None, date | None]] = [
        (*_member(found), None, None)
        for found in re.findall(r"(?is)<a [^>]*>[^<]*</a>\s*\([^()]*-[A-Z]{2}\)", living)
    ]
    for cells in (re.findall(r"(?is)<td[^>]*>(.*?)</td>", row) for row in _rows(necrology)):
        if len(cells) == 3 and (
            spans := re.findall(r"\d\d/\d\d/\d{4} ?- ?\d\d/\d\d/\d{4}", cells[1])
        ):
            rows.append((*_member(cells[0]), spans, _day(_text(cells[2]), "%m/%d/%Y")))  # noqa: PERF401
    return pl.DataFrame(
        rows,
        {
            "bioguide_id": pl.String(),
            "name": pl.String(),
            "party": pl.String(),
            "state": pl.String(),
            "service": pl.List(pl.String()),
            "died_date": pl.Date(),
        },
        orient="row",
    )


def read_changed(page: str) -> pl.DataFrame:
    """The parties of each Senator who changed party since 1890, in order, with an account of it."""
    rows: list[tuple[str, str, int, str | None, str, int | None, int | None, str]] = []
    codes: dict[str, str] = {name: code for code, name in STATES.items()}
    for head, body in re.findall(
        r'(?is)<div class="contenttitle">\s*<a [^>]*name="\d+">.*?</a>(.*?)</div>(.*?)'
        r'(?=<div class="contenttitle">|$)',
        page,
    ):
        name, _, state = _text(head).rpartition(" of ")
        account: str = "\n".join(
            x
            for p in re.findall(r"(?is)<p[^>]*>(.*?)</p>", body)
            if (x := _text(p)) and "<i>" not in p[:12]
        )
        listed = re.search(r"(?is)<i>(.*?)</i>", body)
        lines: list[str] = (
            [_text(x) for x in re.split(r"(?i)<br */?>", listed[1])] if listed else []
        )
        for no, line in enumerate(filter(None, lines), 1):
            spell = re.fullmatch(
                r"(.*?),? ?(?:(?:\w+ \d+,|November) )?(\d{4}) ?(?:[-–]|to) ?"  # noqa: RUF001
                r"(?:\w+ \d+, )?(\d{2,4}|present)?\.?",
                line,
            )
            party: str | None = None
            start: int | None = None
            end: int | None = None
            if spell:  # the one line that is none: a Republican who ran for President otherwise
                party, start = spell[1], int(spell[2])
                end = (
                    int(spell[2][: 4 - len(spell[3])] + spell[3])
                    if (spell[3] or "p").isdigit()
                    else None
                )
            rows.append((name.strip(" ,"), codes[state], no, party, line, start, end, account))
    return pl.DataFrame(
        rows,
        {
            "name": pl.String(),
            "state": pl.String(),
            "spell_no": pl.Int32(),
            "party": pl.String(),
            "as_printed": pl.String(),
            "start_year": pl.Int32(),
            "end_year": pl.Int32(),
            "account": pl.String(),
        },
        orient="row",
    )


def read_states(pages: Mapping[str, str]) -> pl.DataFrame:
    """Every Senator of each State since 1789, by class of seat, from a page a State.

    ``pages`` are by the postal code of the State. ``ValueError`` where one lists nobody.
    """
    rows: list[dict[str, str | int | bool | date | None]] = []
    for state, page in pages.items():
        notes: dict[str, str] = {
            n: re.sub(r"^\d+\. ?", "", _text(said))
            for n, said in re.findall(r'(?is)<a name="note(\d+)">.*?</a>(.*?)</p>', page)
        }
        seat_class: int = 0
        before: int = len(rows)
        for row in _rows(page):
            if heading := re.search(r"<th[^>]*>\s*Class (\d)", row):
                seat_class = int(heading[1])
            cells: list[str] = re.findall(r"(?is)<td data-label[^>]*>(.*?)</td>", row)
            if len(cells) != 5:
                continue
            member = re.search(r"/bio/([A-Z]\d{6})", cells[1])
            congresses: list[str] = re.findall(r"\d+", _text(cells[0]))
            name, party = re.findall(r"^(.*?) *\(([^()]*)\)$", _text(cells[1]))[0]
            told: list[str] = [
                re.sub(r"^([A-Z][a-z]{2})[a-z]*\.?", r"\1", _text(c)) for c in cells[2:4]
            ]
            began, ended = (_day(x, "%b %d, %Y") for x in told)
            rows.append(
                {
                    "state": state,
                    "row_no": len(rows) - before + 1,
                    "senate_class": seat_class,
                    "congresses_as_printed": _text(cells[0]),
                    "first_congress": int(congresses[0]),
                    "last_congress": None if told[1] == "Present" else int(congresses[-1]),
                    "bioguide_id": member[1] if member else None,
                    "name": name or None,
                    "party": party or None,
                    "start_date": began,
                    "end_date": ended,
                    "start_as_printed": _text(cells[2]),
                    "end_as_printed": _text(cells[3]),
                    "comments": _text(cells[4]) or None,
                    "footnotes": " ".join(
                        notes[n] for n in dict.fromkeys(re.findall(r'href="#note(\d+)"', row))
                    )
                    or None,
                }
            )
        if len(rows) == before:
            raise ValueError(f"the Senate's page of {state} lists no Senator")
    return pl.DataFrame(
        rows,
        {
            "state": pl.String(),
            "row_no": pl.Int16(),
            "senate_class": pl.Int8(),
            "congresses_as_printed": pl.String(),
            "first_congress": pl.Int16(),
            "last_congress": pl.Int16(),
            "bioguide_id": pl.String(),
            "name": pl.String(),
            "party": pl.String(),
            "start_date": pl.Date(),
            "end_date": pl.Date(),
            "start_as_printed": pl.String(),
            "end_as_printed": pl.String(),
            "comments": pl.String(),
            "footnotes": pl.String(),
        },
    )


_KNOWN: Final = """
create or replace temp table s_known as
with told as (
    select bioguide_id, last_name || ', ' || first_name as name, state, current_date as since,
        current_date as till
    from s_senators
    union all select bioguide_id, tidy(last) || ', ' || first, state, current_date, current_date
        from s_senators_lis
    union all select bioguide_id, surname || ', ' || replace(name, surname, ''), state,
        appointed_date, appointed_date + 60
    from s_appointed
    union all select bioguide_id, name, state, start_date, coalesce(end_date, current_date)
        from s_service where start_date is not null
    union all select bioguide_id, name, state, died_date, died_date from s_died
    union all select bioguide_id, name, state, strptime(s[1:10], '%m/%d/%Y')::date,
        strptime(s[-10:], '%m/%d/%Y')::date
    from (select bioguide_id, name, state, unnest(service) as s from s_former)
    union all select bioguide_id, name, state, date '1977-01-01', current_date from s_former
        where service is null
    union all select bioguide_id, coalesce(name_last_first, name_parsed), state,
        congress_start(congress::int), congress_start(congress::int + 1)
    from (select m.bioguide_id, m.name_last_first, m.name_parsed, m.state, r.congress
        from h_gpo_record_members as m join h_gpo_records as r using (package_id)
        where m.chamber = 'S' and r.congress is not null)
    union all select bioguide_id, coalesce(name_last_first, name_parsed), state,
        congress_start(congress::int), congress_start(congress::int + 1)
    from h_directory_members where chamber = 'S'
)
select distinct bioguide_id, state, since, till, name_key(last_part(name)) as last_key,
    suffix_part(name) as suffix, name_words(regexp_replace(name, '^[^,]*,', '')) as words
from told where bioguide_id is not null
"""
"""Who is known by Bioguide ID to have been a Senator for a State, and when."""
_FOUND: Final = """
create or replace temp table {table} as
with pairs as (
    select r.{key} as row_key, k.bioguide_id,
        bool_or(len(list_filter(k.words, lambda w: len(list_filter(r.words, lambda v:
            starts_with(w, v[:3]) or starts_with(v, w[:3]))) > 0)) > 0) as first_too
    from (select *, name_key(last_part(name)) as last_key,
        name_words(regexp_replace(name, '^[^,]*,', '')) as words from {table}) as r
    join s_known as k on r.state = coalesce(k.state, r.state) and (r.last_key = k.last_key
        or starts_with(r.last_key, k.last_key) and length(k.last_key) > 5
        or starts_with(k.last_key, r.last_key) and length(r.last_key) > 5)
        and ({overlap})
    group by all
), best as (
    select row_key, bioguide_id from pairs
    qualify first_too = max(first_too) over (partition by row_key)
)
select r.* exclude (bioguide_id),
    coalesce(r.bioguide_id, b.bioguide_id) as bioguide_id,
    case when r.bioguide_id is not null then 'link' when b.bioguide_id is not null then 'name' end
        as bioguide_id_from
from {table} as r left join (
    select row_key, any_value(bioguide_id) as bioguide_id from best
        group by 1 having count(distinct bioguide_id) = 1
) as b on b.row_key = r.{key}
"""
"""The table again with the IDs its page leaves out: the one Senator of the State, by surname and
time, and where there are two, the one whose first names agree."""

_BY_STATE: Final = """
create or replace temp table s_states as select * replace (
    coalesce(congress_of(start_date), first_congress)::smallint as first_congress,
    coalesce(congress_of(greatest(end_date - 1, start_date)), last_congress)::smallint
        as last_congress) from s_states;
create or replace temp table s_service as
with found as (
    select s.service_no, arg_min(p.bioguide_id,
        abs(date_diff('day', coalesce(s.start_date, make_date(s.start_year, 1, 1)),
            coalesce(p.start_date, s.start_date, make_date(s.start_year, 1, 1))))) as bioguide_id
    from s_service as s join s_states as p on p.state = s.state
        and (p.name is null or contains(name_key(p.name), name_key(last_part(s.name)))
            or (p.start_date, p.end_date) = (s.start_date, s.end_date)  -- "Robert C. Withrop"
            and starts_with(name_key(p.name), name_key(first_part(s.name))))
        and coalesce(p.start_date, make_date(s.start_year, 1, 1))
            <= coalesce(s.end_date, make_date(s.start_year + 6, 1, 1))
        and coalesce(p.end_date, congress_start(p.last_congress + 1), current_date)
            >= coalesce(s.start_date, make_date(s.start_year, 1, 1))
    group by 1
)
select s.*, f.bioguide_id from s_service as s left join found as f using (service_no);
update s_appointed as a set bioguide_id = s.bioguide_id, party = s.party, state = s.state,
    surname = last_part(s.name), name = first_part(s.name) || ' ' || last_part(s.name)
from s_service as s where a.state is null and s.start_date = a.appointed_date;
"""
"""The page of the State has the ID of each service: of the surname, at the time. The two sources
differ by some days on when 60 of them began, so the nearest is taken. A Congress is counted from
the days, as over a hundred of those printed are of another: "50th-51st" for 1887 to 1891. The page
of those appointed leaves out the name of William Purtell of Connecticut, as does that of his State,
and the State of Arthur Vandenberg."""
_AGAIN: Final = """
create or replace temp table s_named as select name, state, any_value(bioguide_id) as bioguide_id
from s_service group by all having count(distinct bioguide_id) = 1;
update s_service as s set bioguide_id = n.bioguide_id, bioguide_id_from = 'name' from s_named as n
where s.bioguide_id is null and s.other_service is not null and s.name = n.name
    and s.state = n.state;
update s_died as d set bioguide_id = s.bioguide_id, bioguide_id_from = 'name' from s_service as s
where d.bioguide_id is null and s.end_date = d.died_date and s.state = d.state
    and name_key(last_part(s.name)) = name_key(last_part(d.name));
update s_changed as c set bioguide_id = s.bioguide_id, bioguide_id_from = 'name' from s_service as s
where s.state = c.state and year(s.start_date) = c.since and s.bioguide_id is not null
    and name_key(last_part(s.name)) = name_key(last_part(c.name));
"""
"""Who served again is the same Senator, and so is who died on the day a service ended, and who
began in the year that the spells of a change of party do: two La Follettes, father and son."""


def lay_history(con: duckdb.DuckDBPyConnection, version: int) -> None:
    """The historical lists of the snapshot ``version`` as temp tables, ``s_service`` and others.

    ``view_raw`` must have laid the tables of both datasets. Each list has its rows numbered.
    """

    def page(document_id: str) -> str:
        return served(con, "senate.members", document_id, version).decode()

    lay(con, "s_service", read_chronology(served(con, "senate.members", CHRONOLOGY, version)))
    lay(con, "s_appointed", read_appointed(page(APPOINTED)).with_row_index("row_no", 1))
    lay(con, "s_died", read_died(page(DIED)).with_row_index("row_no", 1))
    lay(con, "s_former", read_former(page(LIVING), page(NECROLOGY)).with_row_index("row_no", 1))
    lay(con, "s_changed", read_changed(page(CHANGED)).with_row_index("row_no", 1))
    lay(
        con,
        "s_states",
        read_states(
            {
                document_id[7:9]: page(document_id)
                for (document_id,) in con.sql(
                    "select document_id from s_documents where starts_with(document_id, 'states/')"
                ).fetchall()
            }
        ),
    )
    con.execute(_BY_STATE)
    con.execute(  # "John P. Jones" as the other lists have it
        "create or replace temp table s_changed as select *, null::varchar as bioguide_id, "
        "regexp_extract(bare_name(name), '((?:La |Van )?\\S+)$', 1) || ', ' || name as named, "
        "min(start_year) over (partition by name) as since, "
        "max(coalesce(end_year, year(current_date))) over (partition by name) as till "
        "from s_changed"
    )
    con.execute("alter table s_changed rename name to as_headed")
    con.execute("alter table s_changed rename named to name")
    con.execute(_KNOWN)
    con.execute(
        _FOUND.format(
            table="s_died", key="row_no", overlap="r.died_date between k.since and k.till"
        )
    )
    con.execute(_KNOWN)  # those who died in office without a link now count too
    near: str = (
        "k.till >= coalesce(r.start_date, make_date(r.start_year, 1, 1)) and k.since <= "
        "case when r.end_as_printed is null then current_date "
        "else coalesce(r.end_date, make_date(r.start_year + 10, 1, 1)) end"
    )
    con.execute(_FOUND.format(table="s_service", key="service_no", overlap=near))
    con.execute(
        _FOUND.format(
            table="s_changed",
            key="row_no",
            overlap="year(k.till) >= r.since and year(k.since) <= r.till",
        )
    )
    con.execute(_AGAIN)
