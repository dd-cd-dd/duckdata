import type { Float64, Int32, Utf8 } from "apache-arrow";
import { COLOUR, TABLE, once, read } from "../data";
import { FORMS } from "./forms";

// What holds an LEI and when it was founded: ACTIVE entities by plain kind, and in each kind the
// spread of their founding dates by age. An entity that has ended has no age.

/** The day of the snapshot, which every age is counted to. */
export const AS_OF = "2026-12-30";
const DAY = 86_400_000;
const YEAR = 365.25 * DAY;
export const timeOf = (iso: string): number => Date.parse(`${iso}T00:00:00Z`);

/**
 * The axis is log10(age in years + 1), so that today has a place on it, in bins of 0.15: the last
 * runs over 0 to 0.4 years and the first over 1,258 to 1,777, which holds every date from 300 on.
 */
export const STEP = 0.15;
export const BINS = 22;
/** Where a founding day, as a UTC time, falls on the axis, and the day at a place on it. */
export const placeOf = (time: number): number =>
  Math.log10(Math.max(0, timeOf(AS_OF) - time) / YEAR + 1);
export const timeAt = (place: number): number => timeOf(AS_OF) - (10 ** place - 1) * YEAR;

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
    ticked: true,
    // 5299009BDP7ZQ4185U27. The date is the traditional one.
    example: {
      name: "Repubblica di San Marino",
      label: "San Marino, 301",
      short: "San Marino, 301",
      day: "0301-09-03",
    },
  },
  {
    id: "church",
    label: "Churches and orders",
    ticked: true,
    // 959800TV80DGVC5Y5A20.
    example: {
      name: "Diócesis de Salamanca",
      label: "Diocese of Salamanca, 589",
      short: "Salamanca, 589",
      day: "0589-01-01",
    },
  },
  {
    id: "foundation",
    label: "Foundations",
    ticked: true,
    // 391200HNSBFFNI2YQ547.
    example: {
      name: "Heiliggeistspital-Stiftung München",
      label: "Holy Ghost hospital, Munich, 1208",
      short: "Munich hospital, 1208",
      day: "1208-01-26",
    },
  },
  {
    id: "coop",
    label: "Co-operatives and mutuals",
    ticked: true,
    // 391200PEIJ2IXXW0FH17.
    example: {
      name: "Totenlade der Wildeshauser Schützengilde VVaG",
      label: "Wildeshausen burial fund, 1403",
      short: "Burial fund, 1403",
      day: "1403-01-01",
    },
  },
  {
    id: "assoc",
    label: "Associations and non-profits",
    ticked: true,
    // 9SFB6DIM0FRWV0EV8S84.
    example: {
      name: "Yale University",
      label: "Yale University, 1701",
      short: "Yale, 1701",
      day: "1701-10-09",
    },
  },
  {
    id: "trust",
    label: "Trusts and pension schemes",
    ticked: false,
    // 213800FJTKPZMU7XFC20.
    example: {
      name: "The Northern Meeting",
      label: "The Northern Meeting, 1788",
      short: "Northern Meeting, 1788",
      day: "1788-06-11",
    },
  },
  {
    id: "partner",
    label: "Partnerships",
    ticked: false,
    // 724500J34ZPPL4HWOG89.
    example: {
      name: "Koninklijke maatschap de Wilhelminapolder",
      label: "Wilhelminapolder, 1809",
      short: "Wilhelminapolder, 1809",
      day: "1809-04-13",
    },
  },
  {
    id: "company",
    label: "Companies",
    ticked: false,
    // E57ODZWZ7FF32TWEFA76.
    example: {
      name: "Citibank, National Association",
      label: "Citibank, 1812",
      short: "Citibank, 1812",
      day: "1812-06-16",
    },
  },
  {
    id: "fund",
    label: "Funds",
    ticked: false,
    // 213800XWBTPFBBL8SI86, Metochiko Tameio Politikon Ypallilon.
    example: {
      name: "Civil servants’ share fund, Greece",
      label: "Greek civil servants’ fund, 1867",
      short: "Greek fund, 1867",
      day: "1867-10-12",
    },
  },
  {
    id: "intl",
    label: "International bodies",
    ticked: false,
    // 549300HYGYJKXU2J8X74.
    example: {
      name: "United Nations",
      label: "United Nations, 1945",
      short: "UN, 1945",
      day: "1945-10-24",
    },
  },
  { id: "branch", label: "Branches abroad", ticked: false, example: undefined },
  { id: "sole", label: "Sole proprietors", ticked: false, example: undefined },
] as const;

export interface Example {
  /** As its record has it, or that shortened or in English, for the tooltip and the table. */
  readonly name: string;
  readonly label: string;
  /** For a narrow chart. */
  readonly short: string;
  /** The founding date in its record. */
  readonly day: string;
}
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
  /** Entities in each bin of age, the youngest first. */
  readonly bins: readonly number[];
  /**
   * The founding years before 1800, and how many entities give one; undefined for the kinds with
   * few of them, where many are typing errors.
   */
  readonly old: { readonly years: readonly number[]; readonly entities: number } | undefined;
  readonly example: Example | undefined;
}
export interface Kinds {
  /** By median founding date, earliest first. */
  readonly kinds: readonly Kind[];
  /** The largest share of its kind in one bin. */
  readonly peak: number;
  /** Over the kinds drawn. */
  readonly entities: number;
  readonly undated: number;
  /** ACTIVE entities whose form is not on the list, or who give none. */
  readonly unlisted: number;
  /** Dates left out, over every ACTIVE entity: before 300, after the snapshot, days that stand for none. */
  readonly early: number;
  readonly late: number;
  readonly filler: number;
  /** Sole proprietors founded on 1 July 2017. */
  readonly taxDay: number;
}

/** The day India's goods and services tax began: https://en.wikipedia.org/wiki/Goods_and_Services_Tax_(India) */
export const TAX_DAY = "2017-07-01";
/**
 * Days that stand for "unknown", found as spikes. 31 December 2016 is given by 5,976 funds, where the
 * last day of no other year from 2010 to 2025 has more than 68; 10 November 2016 by 3,154 funds,
 * nearly all French, 2,496 of which had an LEI before it.
 */
const FILLERS = [
  "1111-11-11",
  "1500-01-01",
  "1752-12-31",
  "1753-01-01",
  "1800-01-01",
  "1899-12-30",
  "1899-12-31",
  "1900-01-01",
  "1901-01-01",
  "2016-12-31",
] as const;
const FUND_FILLERS = ["2016-11-10", "2016-12-30"] as const;

const days = (list: readonly string[]): string => list.map((d) => `date '${d}'`).join(", ");
const TYPED = "upper(coalesce(legal_form_text, ''))";
/** Every ACTIVE entity: its kind, its founding date `d` where it gives one, and what is wrong with it. */
const DATED = `with e as (
  select case entity_category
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
        ${Object.entries(FORMS)
          .map(
            ([kind, codes]) =>
              `when legal_form_code in ('${codes.split(" ").join("', '")}') then '${kind}'`,
          )
          .join("\n        ")}
        else 'company' end end as kind,
    entity_creation_date as d
  from ${TABLE.entities}
  where entity_status = 'ACTIVE'
), u as (
  select kind, d, case
      when d is null then 'none'
      when d < date '0300-01-01' then 'early'
      when d > date '${AS_OF}' then 'late'
      when d in (${days(FILLERS)}) or (kind = 'fund' and d in (${days(FUND_FILLERS)})) then 'filler'
      else 'used' end as state
  from e
)`;

/**
 * The twelve kinds, 3.2m entities: 11 MB for five columns of the entities, 6.9 of them the founding
 * date, which is the chart. Counted three ways over the same rows: a row a kind, a kind and bin, and
 * a kind and year before 1800.
 */
export const loadKinds = once(async (): Promise<Kinds> => {
  const [totals, bins, years] = await Promise.all([
    read<{
      kind: Utf8;
      entities: Int32;
      used: Int32;
      median: Utf8;
      over100: Int32;
      under10: Int32;
      undated: Int32;
      early: Int32;
      late: Int32;
      filler: Int32;
      tax_day: Int32;
    }>(
      `${DATED}
      select kind,
        count(*)::int as entities,
        (count(*) filter (state = 'used'))::int as used,
        coalesce(strftime(quantile_disc(d, 0.5) filter (state = 'used'), '%Y-%m-%d'), '') as median,
        (count(*) filter (state = 'used' and d < date '${AS_OF}' - interval 100 year))::int as over100,
        (count(*) filter (state = 'used' and d > date '${AS_OF}' - interval 10 year))::int as under10,
        (count(*) filter (state = 'none'))::int as undated,
        (count(*) filter (state = 'early'))::int as early,
        (count(*) filter (state = 'late'))::int as late,
        (count(*) filter (state = 'filler'))::int as filler,
        (count(*) filter (d = date '${TAX_DAY}'))::int as tax_day
      from u group by kind`,
      "entities by kind",
    ),
    read<{ kind: Utf8; bin: Int32; entities: Float64 }>(
      `${DATED}
      select kind,
        floor(log10(datediff('day', d, date '${AS_OF}') / 365.25 + 1) / ${String(STEP)})::int as bin,
        count(*)::double as entities
      from u where state = 'used' group by kind, bin`,
      "founding dates by age",
    ),
    read<{ kind: Utf8; year: Int32; entities: Int32 }>(
      `${DATED}
      select kind, year(d)::int as year, count(*)::int as entities
      from u where state = 'used' and d < date '1800-01-01' group by kind, year order by year`,
      "founding dates before 1800",
    ),
  ]);

  const kinds = KINDS.map(({ id, label, ticked, example }): Kind => {
    const row = totals.find((t) => t.kind === id);
    if (row === undefined || row.used === 0) throw new Error(`No dated ${label} in the lake`);
    const mine = new Map(bins.filter((b) => b.kind === id).map((b) => [b.bin, b.entities]));
    const before = years.filter((y) => y.kind === id);
    return {
      id,
      label,
      colour: id === "fund" ? COLOUR.fund : COLOUR.entity,
      entities: row.entities,
      used: row.used,
      median: row.median,
      over100: row.over100,
      under10: row.under10,
      bins: Array.from({ length: BINS }, (_, i) => mine.get(i) ?? 0),
      old: ticked
        ? { years: before.map((y) => y.year), entities: before.reduce((n, y) => n + y.entities, 0) }
        : undefined,
      example,
    };
  }).toSorted((a, b) => a.median.localeCompare(b.median));
  const drawn = totals.filter((t) => t.kind !== "unlisted");
  const total = (
    rows: typeof totals,
    of: "entities" | "undated" | "early" | "late" | "filler",
  ): number => rows.reduce((n, row) => n + row[of], 0);
  return {
    kinds,
    peak: Math.max(...kinds.flatMap((k) => k.bins.map((n) => n / k.used))),
    entities: total(drawn, "entities"),
    undated: total(drawn, "undated"),
    unlisted: total(totals, "entities") - total(drawn, "entities"),
    early: total(totals, "early"),
    late: total(totals, "late"),
    filler: total(totals, "filler"),
    taxDay: totals.find((t) => t.kind === "sole")?.tax_day ?? 0,
  };
});
