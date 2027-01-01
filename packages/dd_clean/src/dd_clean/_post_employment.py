"""What ``lake.data.house.post_employment`` and ``lake.data.senate.post_employment`` share.

Each has a table ``notifications`` of one shape, a row for one person leaving one office. ``stated``
makes its rows of what a chamber's own build has read: it adds the keys, the days, whether the
restriction still runs and which row says another again, and checks them. ``house_office`` and
``senate_office`` read an office's name, mostly cut at 30 characters and spelled in several ways. An
office they do not know is ``unclassified``, kept and logged. The rules: each dataset's
``clean_tables.md``.
"""

import re
import unicodedata
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from hashlib import sha256
from typing import Annotated, Final, Literal, NamedTuple, TypedDict

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._bioguide import STAFF_STAY, bioguide_ids
from dd_clean._lake import LakeFrame, Table, columns
from dd_clean._polars import refuse, unique_key
from duckdata.registry import table

type Chamber = Literal["house", "senate"]
type PersonKind = Literal["member", "vice president", "officer or employee", "test"]
type KnownBy = Literal["title", "own office", "two years"]
type OfficeKind = Literal[
    "member",
    "committee",
    "leadership",
    "administration",
    "member organization",
    "vice president",
    "test",
    "other",
    "unclassified",
]
type Party = Literal["D", "R", "N"]


class Notifications(TypedDict, closed=True):
    """The columns of ``notifications``, the same in both chambers."""

    notification_id: nw.String
    chamber: nw.String
    person_name: nw.String
    name_as_published: nw.String
    first_name: nw.String
    middle_name: nw.String
    last_name: nw.String
    name_suffix: nw.String
    nickname: nw.String
    first_name_key: nw.String
    last_name_key: nw.String
    person_kind: nw.String
    member_known_by: nw.String
    bioguide_id: nw.String
    office_name: nw.String
    office_kind: nw.String
    committee_code: nw.String
    committee_name: nw.String
    leadership_office: nw.String
    office_party: nw.String
    office_member_last_name: nw.String
    office_member_first_name: nw.String
    office_member_last_name_key: nw.String
    office_member_first_name_key: nw.String
    office_member_bioguide_id: nw.String
    office_state: nw.String
    office_district: nw.Int16
    termination_date: nw.Date
    termination_year: nw.Int16
    restriction_start_date: nw.Date
    restriction_end_date: nw.Date
    eligibility_date: nw.Date
    restriction_days: nw.Int32
    is_in_force: nw.Boolean
    repeats_notification_id: nw.String
    termination_date_as_published: nw.String
    end_date_as_published: nw.String
    source_filename: nw.String
    source_row_no: nw.Int64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type NotificationsRows = Annotated[pl.DataFrame, Notifications]

NOTIFICATIONS: Final[Mapping[Chamber, Table[LakeFrame, NotificationsRows]]] = {
    chamber: Table[LakeFrame, NotificationsRows](
        name,
        columns(Notifications),
        ("notification_id",),
        nullable=frozenset(
            {
                # not in the name, or not told apart in it
                "first_name",
                "first_name_key",
                "middle_name",
                "name_suffix",
                "nickname",
                # of Members alone
                "member_known_by",
                "bioguide_id",
                # of an office of that kind alone
                "committee_code",
                "committee_name",
                "leadership_office",
                "office_party",
                "office_member_last_name",
                "office_member_first_name",
                "office_member_last_name_key",
                "office_member_first_name_key",
                "office_member_bioguide_id",
                "office_state",
                "office_district",
                # where the published end is no day
                "restriction_end_date",
                "eligibility_date",
                "restriction_days",
                "is_in_force",
                # where the source does not list the person twice
                "repeats_notification_id",
            }
        ),
    )
    for chamber, name in (
        ("house", table("data", "house.post_employment", "notifications")),
        ("senate", table("data", "senate.post_employment", "notifications")),
    )
}


class Person(NamedTuple):
    """A name in parts, each as published."""

    first: str | None
    """With further given names, but for initials after the first: ``Ann Marie``. Null where the
    source does not part it from the last."""
    middle: str | None
    last: str
    suffix: str | None
    nickname: str | None


class Office(NamedTuple):
    """What the name of an office says."""

    kind: OfficeKind
    committee_code: str | None = None
    """Its code today in the chamber's own list of committees, null for one that is gone."""
    committee_name: str | None = None
    leadership_office: str | None = None
    """One name for all the spellings of an office of the leadership."""
    party: Party | None = None
    """``N`` is a mark of the Senate's that it does not explain."""
    member_last: str | None = None
    member_first: str | None = None
    state: str | None = None
    district: int | None = None
    """0 is at large."""


class Notification(NamedTuple):
    """One person leaving one office, as a chamber's build has read it."""

    name_as_published: str
    person: Person
    kind: PersonKind
    known_by: KnownBy | None
    office_name: str
    office: Office
    terminated: str
    ends: str
    end_is_eligibility: bool
    """Whether ``ends`` is the first free day, as in the House, or the last of the restriction."""
    filename: str
    row_no: int
    effective: date
    as_at: datetime
    sourced: datetime


SUFFIX: Final = re.compile(r"(.+?),? +((?:jr|sr|ii|iii|iv)\.?)", re.IGNORECASE)
type Committees = tuple[tuple[str, str | None, str], ...]
"""A pattern of the whole name, the committee's code today and its name, the first match counts."""
_HOUSE_COMMITTEES: Final[Committees] = (
    (r"(SUB)?COMM.* AGRICULTURE", "AG00", "Agriculture"),
    (r"COMM.* APPROPRIATIONS", "AP00", "Appropriations"),
    (r"ARMED SERVICES COMMITTEE|COMM.* ARMED SERVICES", "AS00", "Armed Services"),
    (r"COMM.* FINANCIAL SERVICES?", "BA00", "Financial Services"),
    (r"COMM.* BUDGET", "BU00", "Budget"),
    (r"COMM.* EDU(CATION)? .*", "ED00", "Education and Workforce"),
    (r"COMM.* FOREIGN AFFAIRS|FOREIGN AFFAIRS COMMITTEE", "FA00", "Foreign Affairs"),
    (r"COMM.* OVERSIGHT .*", "GO00", "Oversight and Government Reform"),
    (r"COMM.* HOUSE ADMINISTRATION", "HA00", "House Administration"),
    (r"(COMM.* )?HOMELAND SECURITY", "HM00", "Homeland Security"),
    (r"COMM.* ENERGY (&|AND) COMMERCE", "IF00", "Energy and Commerce"),
    (r"(.*SELECT COMM.* )?INTELLIGENCE", "IG00", "Permanent Select Committee on Intelligence"),
    (r"COMM.* NATURAL RESOURCES?", "II00", "Natural Resources"),
    (r"COMM.* JUDICIARY", "JU00", "Judiciary"),
    (r"(COMM.* )?TRANSPORTATION.*", "PW00", "Transportation and Infrastructure"),
    (r"COMM.* RULES", "RU00", "Rules"),
    (r"COMM.* SMALL BUSINESS", "SM00", "Small Business"),
    (r"COMM.* ETHICS|STANDARDS OF OFFICIAL CONDUCT", "SO00", "Ethics"),
    (r"COMM.* SCI(ENCE)?\b.*", "SY00", "Science, Space, and Technology"),
    (r"(COMM.* )?VETERANS' AFFAIRS", "VR00", "Veterans' Affairs"),
    (r"COMM.* WAYS (&|AND) MEANS", "WM00", "Ways and Means"),
    (r"JOINT COMM.* TAXATION", "IT00", "Joint Committee on Taxation"),
    (
        r"SEL COMM-COMPETITION US&CHINA",
        "ZS00",
        "Select Committee on the Chinese Communist Party",
    ),
    (r"COMM.* BENGHAZI", None, "Select Committee on Benghazi"),
    (r"COMM.* CLIMATE CRISIS", None, "Select Committee on the Climate Crisis"),
    (
        r"SELECT COMM-ENG INDEP&GL WARM",
        None,
        "Select Committee on Energy Independence and Global Warming",
    ),
    (
        r"COMM ECON DISPARITY & FAIR GTH",
        None,
        "Select Committee on Economic Disparity and Fairness in Growth",
    ),
    (
        r"COMM.* JANUARY 6TH",
        None,
        "Select Committee to Investigate the January 6th Attack on the United States Capitol",
    ),
    (
        r"COMM MODERNIZATION OF CONGRESS",
        None,
        "Select Committee on the Modernization of Congress",
    ),
    (r"TASK FORCE", None, "Task force"),  # which one is not said
)
_SENATE_COMMITTEES: Final[Committees] = (
    (r"AGRICULTURE.*", "SSAF00", "Agriculture, Nutrition, and Forestry"),
    (r"COMM.* APPROPRIATIONS", "SSAP00", "Appropriations"),
    (r"ARMED SERVI?CES.*", "SSAS00", "Armed Services"),
    (r"BANKING.*", "SSBK00", "Banking, Housing, and Urban Affairs"),
    (r"COMMERCE.*", "SSCM00", "Commerce, Science, and Transportation"),
    (r"ENERGY.*", "SSEG00", "Energy and Natural Resources"),
    (r"ENVIRONMENT.*", "SSEV00", "Environment and Public Works"),
    (r"COMM.* FINANCE.*", "SSFI00", "Finance"),
    (r"FOREIGN RELATIONS.*", "SSFR00", "Foreign Relations"),
    (r"HEALTH.*|HELP\b.*", "SSHR00", "Health, Education, Labor, and Pensions"),
    (r"HS ?& ?GA.*|HSGA.*", "SSGA00", "Homeland Security and Governmental Affairs"),
    (r"(COMM.* )?JUD.*", "SSJU00", "Judiciary"),
    (r"COMM.* BUDGET.*", "SSBU00", "Budget"),
    (r"RULES.*", "SSRA00", "Rules and Administration"),
    (r"SMALL BUSINESS.*", "SSSB00", "Small Business and Entrepreneurship"),
    (r"VETERANS.*", "SSVA00", "Veterans' Affairs"),
    (r"(COMM.* )?INDIAN AFFAIRS.*", "SLIA00", "Indian Affairs"),
    (r"SEL.* ETHICS", "SLET00", "Select Committee on Ethics"),
    (r"SEL.* INTEL.*", "SLIN00", "Select Committee on Intelligence"),
    (r"SPECIAL COMM.* AGING.*", "SPAG00", "Special Committee on Aging"),
    (r"JOINT ECONOMIC COMMITTEE", "JSEC00", "Joint Economic Committee"),
    (
        r"(JOINT|JT) COMM ON INAUG.*",
        None,
        "Joint Congressional Committee on Inaugural Ceremonies",
    ),
    (r"JT SELECT COM-DEFICIT RED", None, "Joint Select Committee on Deficit Reduction"),
    (r"DISPLACED COMMITTEE", None, "Displaced committee"),  # a payroll of its own, of no committee
)
type Kinds = tuple[tuple[OfficeKind, str, str | None], ...]
"""The kind, a pattern of the whole name and, of a leader's office, its one name; first match."""
_HOUSE_KINDS: Final[Kinds] = (
    ("leadership", r"OFFICE OF THE FORMER SPEAKER", "Former Speaker"),
    ("leadership", r"(.* )?SPEAKER( OFFICE)?", "Speaker"),
    ("leadership", r"(.* )?MAJORITY (FLOOR )?LEADER", "Majority Leader"),
    ("leadership", r"(.* )?MINORITY (FLOOR )?LEADER", "Minority Leader"),
    ("leadership", r"(.* )?MAJORITY WHIP", "Majority Whip"),
    ("leadership", r"(.* )?MINORITY WHIP", "Minority Whip"),
    ("leadership", r"(.* )?DEMOCRATIC CAUCUS", "Democratic Caucus"),
    ("leadership", r"DEMOCRATIC STEERING.*", "Democratic Steering and Policy Committee"),
    ("leadership", r"(.* )?REPUBLICAN CONFERENCE", "Republican Conference"),
    ("leadership", r"REPUBLICAN STEERING.*", "Republican Steering Committee"),
    ("leadership", r"(DS|RC)-TRAINING .*", "Training and program development"),
    ("leadership", r"MINORITY EMPLOYEES", "Minority employees"),
    ("member organization", r"ELIG.*", None),
    (
        "administration",
        (
            r"CHIEF ADMINISTRATIVE OFFICE|OFFICE OF (THE )?(CLERK|SERGEANT AT ARMS|CHAPLAIN|"
            r"PARLIAMENTARIAN|GENERAL COUNSEL|INSPECTOR GENERAL|ATTENDING PHYSICIAN|CONGRESSIONAL "
            r"ETHICS)|LEGISLATIVE COUNSEL|LAW REVISION COUNSEL|OFC OF CONGRESSIONAL CONDUCT|OFC OF "
            r"DIVERSITY & INCLUSION|INTERPARLIAMENTARY AFFAIRS|COMPILATION OF PRECEDENTS|"
            r"EMERGENCY PLAN .*"
        ),
        None,
    ),
)
_SENATE_KINDS: Final[Kinds] = (
    ("leadership", r"MAJORITY LEADER.*", "Majority Leader"),  # with the consultants a leader hires
    ("leadership", r"MINORITY LEADER.*", "Minority Leader"),
    ("leadership", r"MAJORITY WHIP.*", "Majority Whip"),
    ("leadership", r"MINORITY WHIP.*", "Minority Whip"),
    ("leadership", r"MAJORITY POLICY COMMITTEE.*", "Majority Policy Committee"),
    ("leadership", r"MINORITY POLICY COMMITTEE.*", "Minority Policy Committee"),
    ("leadership", r"SECY, CONF.* MAJORITY.*", "Secretary of the Conference of the Majority"),
    ("leadership", r"SECY, CONF.* MINORITY.*", "Secretary of the Conference of the Minority"),
    ("leadership", r"CONF.* OF THE MAJORITY.*", "Conference of the Majority"),
    ("leadership", r"CONF.* OF THE MINORITY.*", "Conference of the Minority"),
    ("leadership", r"PRES PRO TEMP-EMER.*", "President Pro Tempore Emeritus"),
    ("leadership", r"PRES(IDENT)? PRO TEM.*|SENATE PPT", "President Pro Tempore"),
    (
        "administration",
        (
            r"APPOINTMENTS DESK|CAPITOL OPERATIONS.*|EXECUTIVE OFFICE|(OPERATIONS|OPSAC) "
            r"ADMINISTRATION"
        ),
        None,
    ),
    ("other", r"PRIOR FED AGENCY", None),
)
_TYPED: Final[Mapping[str, Office]] = {
    **{
        name: Office("member", member_last=last, member_first=first)
        for name, last, first in (
            ("ANTHONY WEINER", "WEINER", "ANTHONY"),
            ("BLUM. ROD", "BLUM", "ROD"),
            ("CHARLES W. DENT", "DENT", "CHARLES W."),
            ("DUNCAN HUNTER", "HUNTER", "DUNCAN"),
            ("EMANUEL", "EMANUEL", None),
            ("FALEOMAVAEGA", "FALEOMAVAEGA", None),
            ("GIFFORDS", "GIFFORDS", None),
            ("HALVORSON DEBORAH L", "HALVORSON", "DEBORAH L"),
            ("HIMES JAMES A", "HIMES", "JAMES A"),
            ("JO BONNER", "BONNER", "JO"),
            ("KOSMAS SUZANNE M", "KOSMAS", "SUZANNE M"),
            ("MAFFEI DANIEL B", "MAFFEI", "DANIEL B"),
            ("PERRIELLO", "PERRIELLO", None),
            ("ROONEY THOMAS J", "ROONEY", "THOMAS J"),
            ("SABLAN GREGORIO KILILI CAMACHO", "SABLAN", "GREGORIO KILILI CAMACHO"),
            ("SALMON. MATT", "SALMON", "MATT"),
            ("SEAN P. DUFFY", "DUFFY", "SEAN P."),
            ("TAYLOR", "TAYLOR", None),
            ("VITO, FOSSELLA", "FOSSELLA", "VITO"),
        )
    },
    "PRICE, TOM/ REPUBLICAN POLICY COMMITTEE": Office(
        "leadership",
        leadership_office="Republican Policy Committee",
        party="R",
        member_last="PRICE",
        member_first="TOM",
    ),
    "OFFICE OF THE 7TH CONGRESSIONAL DISTRICT OF VIRGINIA": Office(
        "member", state="VA", district=7
    ),
    "TEST": Office("test"),
}
"""House offices typed as no other is."""


def tidy(text: str) -> str:
    """``text`` with single spaces."""
    return " ".join(text.split())


def name_key(text: str) -> str:
    """The letters of a name alone, in lower case without accents, as in ``members.name_keys``."""
    plain: str = unicodedata.normalize("NFKD", text)
    return re.sub(r"[^a-z]", "", plain.lower())


def given_name_key(text: str) -> str:
    """The key of the name a Member goes by: the first that is no initial, nicknames apart.

    ``K. MICHAEL`` and ``MICHAEL K.`` are ``michael``. Where there are initials alone, all of them.
    """
    given: str = re.sub(r"\(.*?\)|\".*?\"", " ", text)
    return next(
        (name_key(word) for word in given.split() if re.search(r"[^\W\d_]{2}", word)),
        name_key(given),
    )


def _committee(name: str, committees: Committees) -> tuple[str | None, str] | None:
    return next(
        ((code, of) for pattern, code, of in committees if re.fullmatch(pattern, name)), None
    )


def house_office(sent: str) -> Office:
    """An office of the House, by its name as published."""
    name: str = tidy(sent).upper()
    if name in _TYPED:
        return _TYPED[name]
    if at := re.fullmatch(
        r"OF(?:C|FICE)(?: OF)? (LRG|\d+)\w* CONGRESS\w* DIST ?([A-Z]{2})?|([A-Z]{2})-(\d\d)", name
    ):
        number: str = at[1] or at[4]
        return Office(
            "member", state=at[2] or at[3], district=0 if number == "LRG" else int(number)
        )
    party: Party | None = (
        "R" if "REPUBLICAN" in name else "D" if name.startswith("DEMOCRATIC") else None
    )
    if committee := _committee(name, _HOUSE_COMMITTEES):
        return Office("committee", *committee)
    for kind, pattern, leader in _HOUSE_KINDS:
        if re.fullmatch(pattern, name):
            return Office(kind, leadership_office=leader, party=party)
    if of := re.fullmatch(r"([^,/]+(?:, ?(?:JR|SR|II|III|IV)\.?)?), ?([^/]+)", name):
        last, first = of[1], of[2]
        return Office(
            "member",
            member_last=m[1] if (m := SUFFIX.fullmatch(last)) else last,
            member_first=m[1] if (m := SUFFIX.fullmatch(first)) else first,
        )
    return Office("unclassified")


def senate_office(sent: str) -> Office:
    """An office of the Senate, by its name as published."""
    name: str = tidy(sent).upper()
    if of := re.fullmatch(r"SENATOR (?:([A-Z])\. )?([^()]+?) ?(?:\(([A-Z]{1,2})\))?", name):
        state: bool = len(of[3] or "") == 2  # else the initial of a first name
        return Office(
            "member",
            member_last=of[2],
            member_first=of[1] or (None if state else of[3]),
            state=of[3] if state else None,
        )
    if of := re.fullmatch(r"VICE PRESIDENT ?(.*)", name):
        return Office("vice president", member_last=of[1] or None)
    side = re.search(r"\(([DRN])\)$|[ -]([DR])$| (DEM|REP)$", name)
    party: Party | None = None
    match side and (side[1] or side[2] or side[3][0]):
        case "D" | "R" | "N" as known:
            party = known
        case _:
            pass
    whose = re.search(r"(?:^JUD(?!IC)| ?- ?|FUNDS-|FAMILY )([A-Z]{3,})(?: 81B?)?$", name)
    member: str | None = whose[1] if whose else None
    if committee := _committee(name, _SENATE_COMMITTEES):
        return Office("committee", *committee, party=party, member_last=member)
    for kind, pattern, leader in _SENATE_KINDS:
        if re.fullmatch(pattern, name):
            return Office(kind, leadership_office=leader, party=party, member_last=member)
    return Office("unclassified")


def day(text: str) -> date | None:
    """The day of a ``MM/DD/YYYY``, null for one the calendar has not."""
    try:
        month, of_month, year = map(int, text.split("/"))
        return date(year, month, of_month)
    except ValueError:
        return None


def notification_id(chamber: Chamber, name: str, office_name: str, terminated: str) -> str:
    """The same for the same person, office and day, whatever the spaces, capitals or file."""
    said: str = "|".join((chamber, *(tidy(t).upper() for t in (name, office_name)), terminated))
    return sha256(said.encode()).hexdigest()[:16]


def stated(
    con: duckdb.DuckDBPyConnection,
    chamber: Chamber,
    read: Sequence[Notification],
    on: date,
    version: int,
) -> NotificationsRows:
    """The rows of ``notifications``, checked; ``on`` is the day the source was last read.

    The Bioguide IDs are those ``house.members`` has at the lake's snapshot ``version``.

    ``CheckError`` for a row without its day of termination, a period that is none, or two rows of
    one person, office and day.
    """
    rows: list[dict[str, object]] = []
    for n in read:
        begins: date | None = day(n.terminated)
        ends: date | None = day(n.ends)
        free: date | None = ends and ends + timedelta(days=not n.end_is_eligibility)
        person: Person = n.person
        rows.append(
            {
                "notification_id": notification_id(
                    chamber,
                    f"{person.last}, {person.first or ''}"
                    if chamber == "senate"
                    else n.name_as_published,
                    n.office_name,
                    f"{begins}",
                ),
                "chamber": chamber,
                "person_name": " ".join(
                    part
                    for part in (person.first, person.middle, person.last, person.suffix)
                    if part
                ),
                "name_as_published": n.name_as_published,
                "first_name": person.first,
                "middle_name": person.middle,
                "last_name": person.last,
                "name_suffix": person.suffix,
                "nickname": person.nickname,
                "first_name_key": person.first and name_key(person.first.split()[0]),
                "last_name_key": name_key(person.last),
                "person_kind": n.kind,
                "member_known_by": n.known_by,
                "bioguide_id": None,
                "office_name": tidy(n.office_name),
                "office_kind": n.office.kind,
                "committee_code": n.office.committee_code,
                "committee_name": n.office.committee_name,
                "leadership_office": n.office.leadership_office,
                "office_party": n.office.party,
                "office_member_last_name": n.office.member_last,
                "office_member_first_name": n.office.member_first,
                "office_member_last_name_key": n.office.member_last
                and name_key(n.office.member_last),
                "office_member_first_name_key": n.office.member_first
                and given_name_key(n.office.member_first),
                "office_member_bioguide_id": None,
                "office_state": n.office.state,
                "office_district": n.office.district,
                "termination_date": begins,
                "termination_year": begins and begins.year,
                "restriction_start_date": begins and begins + timedelta(days=n.end_is_eligibility),
                "restriction_end_date": free and free - timedelta(days=1),
                "eligibility_date": free,
                "restriction_days": free and begins and (free - begins).days,
                "is_in_force": free and begins and begins <= on < free,
                "repeats_notification_id": None,
                "termination_date_as_published": n.terminated,
                "end_date_as_published": n.ends,
                "source_filename": n.filename,
                "source_row_no": n.row_no,
                "dd_effective_date": n.effective,
                "dd_as_at_date": n.as_at,
                "dd_sourced_at": n.sourced,
            }
        )
    target: Table[LakeFrame, NotificationsRows] = NOTIFICATIONS[chamber]
    same: Final = ("last_name_key", "first_name_key", "office_name", "termination_date")
    built: pl.DataFrame = pl.DataFrame(rows, target.schema.to_polars(), orient="row").with_columns(
        repeats_notification_id=pl.when(
            pl.col("member_known_by").is_not_null()
            & (pl.col("source_row_no") < pl.col("source_row_no").max().over(same))
        ).then(pl.col("notification_id").sort_by("source_row_no").last().over(same))
    )
    name: pl.Expr = pl.col("office_member_first_name")
    for column, people, days in (
        (
            "bioguide_id",
            built.filter(person_kind="member").select(
                "last_name",
                first_names=pl.concat_str(
                    "first_name", "nickname", separator=" ", ignore_nulls=True
                ),
                state_code=pl.lit(None, pl.String()),
                least=1,
                key="notification_id",
                day="termination_date",
            ),
            5,
        ),
        (
            "office_member_bioguide_id",
            built.filter(
                pl.col("office_member_last_name").is_not_null(),
                pl.col("office_kind") != "vice president",
            ).select(
                last_name="office_member_last_name",
                first_names=name,
                state_code="office_state",
                # the Senate mostly writes a surname alone, if only one Senator has it
                least=name.is_not_null() & pl.col("office_state").is_null(),
                key="notification_id",
                day="termination_date",
            ),
            STAFF_STAY,
        ),
    ):
        ids: pl.DataFrame = bioguide_ids(
            con,
            f"{target.name}.{column}",
            people.with_columns(chamber=pl.lit(chamber)),
            version=version,
            after=days,
        ).rename({"bioguide_id": column})
        built = built.drop(column).join(
            ids, left_on="notification_id", right_on="key", how="left", maintain_order="left"
        )
    built = built.select(target.schema.names())
    if not target.staged(built):
        raise ValueError(f"{target.name}: built with the columns {built.schema}")
    lf: pl.LazyFrame = built.lazy()
    unique_key(target.name, target.key, lf, ": one person, office and day of leaving")
    refuse(
        target.name,
        "termination_is_a_day",
        "every row has the day the person left.",
        lf.filter(pl.col("termination_date").is_null()),
    )
    refuse(
        target.name,
        "a_year_or_two",
        "a restriction runs for about a year, or in the Senate alone for about two.",
        lf.filter(
            ~pl.col("restriction_days").is_between(335, 370)
            & ~(pl.col("restriction_days").is_between(725, 735) & (pl.col("chamber") == "senate"))
        ),
    )
    refuse(
        target.name,
        "name_in_parts",
        "every last name, and every first name there is, has letters in it.",
        lf.filter((pl.col("first_name_key") == "") | (pl.col("last_name_key") == "")),
    )
    if whole := built.filter(pl.col("first_name").is_null())["name_as_published"].to_list():
        logger.warning(f"{target.name}: no first name told from the last: {'; '.join(whole)}")
    unknown: list[str] = (
        built.filter(office_kind="unclassified")["office_name"].unique().sort().to_list()
    )
    if unknown:
        logger.warning(f"{target.name}: offices not in _post_employment.py: {'; '.join(unknown)}")
    for name, end in (
        built.filter(pl.col("eligibility_date").is_null())
        .select("person_name", "end_date_as_published")
        .iter_rows()
    ):
        logger.warning(f"{target.name}: the restriction of {name} ends on {end}, which is no day")
    return built
