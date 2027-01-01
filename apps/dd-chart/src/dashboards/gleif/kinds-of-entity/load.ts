import type { Int32, List, Utf8 } from "apache-arrow";
import { COLOUR, TABLE, loadAsOf, once, read } from "../data";
import { formatPercent } from "../format";
import { FORMS } from "./forms";

// What holds an LEI and when it was founded: ACTIVE entities by plain kind, and in each kind the
// spread of their founding dates by age. An entity that has ended has no age.

/** The axis is log10(age in years + 1), so that today has a place on it, in BINS bins of STEP. */
export const STEP = 0.15;
export const BINS = 22;

/**
 * The kinds: GLEIF's own category where it says more than GENERAL, else read from the legal form.
 * The examples are typed in, each an early member of its kind, at the founding date in its
 * record; the LEI beside it finds that. None for branches, whose dates may be their head
 * office's, nor for sole proprietors, who are private people.
 */
const KINDS = [
  {
    id: "public",
    label: "Towns and public bodies",
    // 5299009BDP7ZQ4185U27. The date is the traditional one.
    example: {
      name: "Repubblica di San Marino",
      label: "San Marino",
      short: "San Marino",
      day: "0301-09-03",
    },
  },
  {
    id: "church",
    label: "Churches and orders",
    // 959800TV80DGVC5Y5A20.
    example: {
      name: "Diócesis de Salamanca",
      label: "Diocese of Salamanca",
      short: "Salamanca",
      day: "0589-01-01",
    },
  },
  {
    id: "foundation",
    label: "Foundations",
    // 391200HNSBFFNI2YQ547.
    example: {
      name: "Heiliggeistspital-Stiftung München",
      label: "Holy Ghost hospital, Munich",
      short: "Munich hospital",
      day: "1208-01-26",
    },
  },
  {
    id: "coop",
    label: "Co-operatives and mutuals",
    // 391200PEIJ2IXXW0FH17.
    example: {
      name: "Totenlade der Wildeshauser Schützengilde VVaG",
      label: "Wildeshausen burial fund",
      short: "Burial fund",
      day: "1403-01-01",
    },
  },
  {
    id: "assoc",
    label: "Associations and non-profits",
    // 9SFB6DIM0FRWV0EV8S84.
    example: {
      name: "Yale University",
      label: "Yale University",
      short: "Yale",
      day: "1701-10-09",
    },
  },
  {
    id: "trust",
    label: "Trusts and pension schemes",
    // 213800FJTKPZMU7XFC20.
    example: {
      name: "The Northern Meeting",
      label: "The Northern Meeting",
      short: "Northern Meeting",
      day: "1788-06-11",
    },
  },
  {
    id: "partner",
    label: "Partnerships",
    // 724500J34ZPPL4HWOG89.
    example: {
      name: "Koninklijke maatschap de Wilhelminapolder",
      label: "Wilhelminapolder",
      short: "Wilhelminapolder",
      day: "1809-04-13",
    },
  },
  {
    id: "company",
    label: "Companies",
    // E57ODZWZ7FF32TWEFA76.
    example: {
      name: "Citibank, National Association",
      label: "Citibank",
      short: "Citibank",
      day: "1812-06-16",
    },
  },
  {
    id: "fund",
    label: "Funds",
    // 213800XWBTPFBBL8SI86, Metochiko Tameio Politikon Ypallilon.
    example: {
      name: "Civil servants’ share fund, Greece",
      label: "Greek civil servants’ fund",
      short: "Greek fund",
      day: "1867-10-12",
    },
  },
  {
    id: "intl",
    label: "International bodies",
    // 549300HYGYJKXU2J8X74.
    example: { name: "United Nations", label: "United Nations", short: "UN", day: "1945-10-24" },
  },
  { id: "branch", label: "Branches abroad", example: undefined },
  { id: "sole", label: "Sole proprietors", example: undefined },
] as const;

export interface Kind {
  readonly id: (typeof KINDS)[number]["id"];
  readonly label: string;
  readonly colour: string;
  readonly entities: number;
  /** Those with a founding date that can be one: the whole that every share is of. */
  readonly used: number;
  /** The median founding date, "2012-09-17". */
  readonly median: string;
  readonly over100: number;
  readonly under10: number;
  /** Founded on TAX_DAY. */
  readonly taxDay: number;
  /** Entities in each bin of age, the youngest first. */
  readonly bins: readonly number[];
  /**
   * The founding years before 1800, and how many entities give one; undefined for companies and
   * the kinds with fewer than ten, where most are typing errors.
   */
  readonly old: { readonly years: readonly number[]; readonly entities: number } | undefined;
  /** An early member: its name as in its record, or that shortened or in English, and two for the chart. */
  readonly example:
    | {
        readonly name: string;
        readonly label: string;
        readonly short: string;
        readonly day: string;
      }
    | undefined;
}
export interface Kinds {
  /** The day of GLEIF's files, which every age is counted to. */
  readonly asOf: string;
  /** By median founding date, earliest first. */
  readonly kinds: readonly Kind[];
  /** ACTIVE entities whose form is not on the list, or who give none: in no kind, nor in what follows. */
  readonly unlisted: number;
  readonly entities: number;
  readonly undated: number;
  /** Dates left out: before 300, after the files' day, days that stand for none. */
  readonly early: number;
  readonly late: number;
  readonly filler: number;
}

/** A share to one decimal, but never "0.0%" of what there is some of. */
export const formatShare = (n: number, of: number): string =>
  n > 0 && n / of < 0.0005 ? "under 0.1%" : formatPercent(n / of);

/** The day India's goods and services tax began: https://en.wikipedia.org/wiki/Goods_and_Services_Tax_(India) */
export const TAX_DAY = "2017-07-01";
/**
 * Days that stand for "unknown", found as spikes. 31 December 2016 is given by 5,976 funds, where the
 * last day of no other year from 2010 to 2025 has more than 68; 10 November 2016 by 3,154 funds,
 * nearly all French, 2,496 of which had an LEI before it.
 */
const FILLERS = `'1111-11-11', '1500-01-01', '1752-12-31', '1753-01-01', '1800-01-01', '1899-12-30',
        '1899-12-31', '1900-01-01', '1901-01-01', '2016-12-31'`;
const FUND_FILLERS = "'2016-11-10', '2016-12-30'";

const TYPED = "upper(coalesce(legal_form_text, ''))";
/** FORMS as rows to join: a case over its 1,119 codes takes four times as long. */
const CODES = Object.entries(FORMS)
  .flatMap(([kind, codes]) => codes.split(" ").map((code) => `('${code}', '${kind}')`))
  .join(", ");
/** A row a kind. `given` is the date in the record, `d` the same where it can be a founding date. */
const SQL = `with e as (
  select entity_creation_date as given, dd_effective_date as today, case entity_category
      when 'FUND' then 'fund'
      when 'SOLE_PROPRIETOR' then 'sole'
      when 'BRANCH' then 'branch'
      when 'RESIDENT_GOVERNMENT_ENTITY' then 'public'
      when 'INTERNATIONAL_ORGANIZATION' then 'intl'
      else case
        -- Not on the list, or no form: a few say what they are in words.
        when legal_form_code in ('8888', '9999') then case
          when regexp_matches(${TYPED}, 'TRUST|PENSION')
            and not regexp_matches(${TYPED}, 'SOCIETY|COMPANY') then 'trust'
          when regexp_matches(${TYPED}, 'CHARIT|SOCIETY|ASSOCIA|NON-PROFIT|CLUB') then 'assoc'
          else 'unlisted' end
        else coalesce(form, 'company') end end as kind
  from ${TABLE.entities}
    left join (values ${CODES}) as forms(code, form) on legal_form_code = code
  where entity_status = 'ACTIVE'
), u as (
  select kind, today, case
      when given is null then 'undated'
      when given < '0300-01-01' then 'early'
      when given > today then 'late'
      when given in (${FILLERS}) or (kind = 'fund' and given in (${FUND_FILLERS})) then 'filler'
      else 'used' end as state,
    case when state = 'used' then given end as d,
    floor(log10((today - d) / 365.25 + 1) / ${String(STEP)}) as bin
  from e
)
select kind,
  count(*)::int as entities,
  count(d)::int as used,
  coalesce(quantile_disc(d, 0.5)::varchar, '') as median,
  (count(*) filter (d < today - interval 100 year))::int as over100,
  (count(*) filter (d > today - interval 10 year))::int as under10,
  (count(*) filter (d = '${TAX_DAY}'))::int as "taxDay",
  (count(*) filter (d < '1800-01-01'))::int as old,
  coalesce(list(distinct year(d)::int) filter (d < '1800-01-01'), []) as years,
  [${Array.from({ length: BINS }, (_, i) => `count(*) filter (bin = ${String(i)})`).join(", ")}]::int[] as bins,
  (count(*) filter (state = 'undated'))::int as undated,
  (count(*) filter (state = 'early'))::int as early,
  (count(*) filter (state = 'late'))::int as late,
  (count(*) filter (state = 'filler'))::int as filler
from u group by kind`;

/** 11 MB of the entities, 6.9 of them the founding date, which is the chart. */
export const loadKinds = once(async (): Promise<Kinds> => {
  const [asOf, rows] = await Promise.all([
    loadAsOf(),
    read<{
      kind: Utf8;
      entities: Int32;
      used: Int32;
      median: Utf8;
      over100: Int32;
      under10: Int32;
      taxDay: Int32;
      old: Int32;
      years: List<Int32>;
      bins: List<Int32>;
      undated: Int32;
      early: Int32;
      late: Int32;
      filler: Int32;
    }>(SQL, "entities by kind"),
  ]);
  const drawn = KINDS.map(({ id, label, example }) => {
    const row = rows.find((r) => r.kind === id);
    if (row === undefined || row.used === 0) throw new Error(`No dated ${label} in the lake`);
    return {
      ...row,
      id,
      label,
      example,
      colour: id === "fund" ? COLOUR.fund : COLOUR.entity,
      bins: [...row.bins.toArray()],
      old:
        id !== "company" && row.old >= 10
          ? { years: [...row.years.toArray()], entities: row.old }
          : undefined,
    };
  });
  const total = (of: "entities" | "undated" | "early" | "late" | "filler"): number =>
    drawn.reduce((n, row) => n + row[of], 0);
  return {
    asOf,
    kinds: drawn.toSorted((a, b) => a.median.localeCompare(b.median)),
    unlisted: rows.find((r) => r.kind === "unlisted")?.entities ?? 0,
    entities: total("entities"),
    undated: total("undated"),
    early: total("early"),
    late: total("late"),
    filler: total("filler"),
  };
});
