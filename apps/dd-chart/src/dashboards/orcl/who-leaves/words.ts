import { EARLIEST_CEASED, quarterYear, toDate } from "../data";
import { formatCount, formatDay } from "../format";
import {
  AFTER,
  COHORTS,
  QUARTER,
  REASONS,
  REJOINED_BEFORE,
  firmsOf,
  leaversOf,
  leftOf,
  type Band,
  type Cohort,
  type Firm,
  type Leaving,
} from "./load";

// The section's sentences, written from what the chart draws: the next crawl can add a leaver or
// take one away, so a figure typed in here would come to disagree with the headings over the blocks.
// Each takes no data while it loads and then says only what needs no figure.

const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];
/** The quarter in full, as a title has it: "January to March 2025". */
export const QUARTER_WORDS = `${MONTHS[(QUARTER % 4) * 3] ?? ""} to ${MONTHS[(QUARTER % 4) * 3 + 2] ?? ""} ${String(quarterYear(QUARTER))}`;
const monthWords = (day: number): string =>
  `${MONTHS[toDate(day).getUTCMonth()] ?? ""} ${String(toDate(day).getUTCFullYear())}`;
const dayWords = (day: number): string => `${String(toDate(day).getUTCDate())} ${monthWords(day)}`;
/** A firm's name without the form of company at its end: "Capital Public Relations". */
export const shortName = (name: string): string =>
  name.replace(/(\s+(UK|Limited|Ltd\.?|LLP))+$/i, "");

/** The firms that named one client or none, and those that named more. */
const sides = (bands: readonly Band[]): { low: readonly Band[]; more: readonly Band[] } => ({
  low: bands.filter((band) => band.key === "nil" || band.key === "one"),
  more: bands.filter((band) => band.key !== "nil" && band.key !== "one"),
});
const rate = (bands: readonly Band[]): number => leftOf(bands) / Math.max(1, firmsOf(bands));
const backOf = (firms: readonly Firm[]): Firm[] => firms.filter((firm) => firm.back !== undefined);
/** After a count of leavers, where some of them are on the register again. */
const backSince = (bands: readonly Band[]): string => {
  const back = backOf(leaversOf(bands)).length;
  return back === 0 ? "" : `, ${formatCount(back)} of them back on the register since`;
};

export function title(leaving: Leaving | undefined, cohort: Cohort): string {
  if (leaving === undefined)
    return `Which firms leave the register, by how many clients they named for ${QUARTER_WORDS}`;
  const bands = leaving.cohorts[cohort];
  const { low, more } = sides(bands);
  const by = monthWords(leaving.crawled);
  const [lowLeft, lowFirms] = [formatCount(leftOf(low)), formatCount(firmsOf(low))];
  const [moreLeft, moreFirms] = [formatCount(leftOf(more)), formatCount(firmsOf(more))];
  if (cohort !== "all") {
    const among = `Among firms ${COHORTS[cohort].label}`;
    return rate(low) > rate(more)
      ? `${among}, those that named one client or none again left most often${Math.min(firmsOf(low), firmsOf(more)) < 30 ? ", on small numbers" : ""}: ${lowLeft} of ${lowFirms} had left by ${by}${backSince(low)}, against ${moreLeft} of ${moreFirms} that named more${backSince(more)}`
      : `${among}, ${lowLeft} of the ${lowFirms} that named one client or none had left by ${by}${backSince(low)}, and ${moreLeft} of the ${moreFirms} that named more${backSince(more)}`;
  }
  const many = bands.filter((band) => band.key === "many");
  const [lone] = leaversOf(many);
  const manyLeft = leftOf(many);
  const had = `${manyLeft === 0 ? "none" : manyLeft === 1 ? "one" : formatCount(manyLeft)} had${manyLeft === 1 && lone !== undefined && REASONS[0].told.test(lone.note) ? ", by merger" : ""}`;
  return rate(low) > rate(more) && rate(low) > rate(many)
    ? `Firms that named one client or none left most often: of the ${lowFirms} that did so for ${QUARTER_WORDS}, ${lowLeft} had left the register by ${by}${backSince(low)}; of the ${formatCount(firmsOf(many))} that named six or more, ${had}`
    : `Of the ${lowFirms} firms that named one client or none for ${QUARTER_WORDS}, ${lowLeft} had left the register by ${by}${backSince(low)}; of the ${formatCount(firmsOf(many))} that named six or more, ${had}`;
}

export function deck(leaving: Leaving | undefined): string {
  return `Each square is a firm that filed a return for ${QUARTER_WORDS}, placed by how many clients the return named. A solid square had left the register by ${leaving === undefined ? "the day the register was read" : `${dayWords(leaving.crawled)}, the day the register was read`}; a faint one was still on it. Leaving is a day the Registrar records, not proof that the firm stopped trading or lobbying.`;
}

const NIL =
  "A nil return says that no communication met the legal definition in the quarter, not that the firm had no clients.";
const earlier = (groups: string): string =>
  `${groups}: these are not exit rates for other years, and no earlier quarter can be followed, as a firm that left before ${formatDay(EARLIEST_CEASED)} is gone from the register with all its returns.`;

export function note(leaving: Leaving | undefined, cohort: Cohort): string {
  if (leaving === undefined) return `${earlier("One window and small groups")} ${NIL}`;
  const { cohorts, crawled, unplaced } = leaving;
  const bands = cohorts[cohort];
  const sizes = bands.map((band) => band.firms.length);
  const leavers = leaversOf(bands);
  const firms = bands.flatMap((band) => band.firms);
  const count = (of: readonly Firm[], has: (firm: Firm) => boolean): string =>
    formatCount(of.filter(has).length);

  // What the register says of why they left: a reason for a few, and for one that it is back.
  const reasons = REASONS.flatMap(({ one, many, told }) => {
    const n = leavers.filter((firm) => told.test(firm.note)).length;
    return n === 0 ? [] : [n === 1 ? one : `${formatCount(n)} ${many}`];
  });
  const reasoned = leavers.filter((firm) => REASONS.some(({ told }) => told.test(firm.note)));
  const back = backOf(leavers);
  const [returned] = back;
  const why = [
    reasoned.length === 0
      ? `The register gives no reason for any of the ${formatCount(leavers.length)} leavers`
      : `Of the ${formatCount(leavers.length)} leavers, the register gives a reason for ${formatCount(reasoned.length)} (${reasons.join(" and ")})`,
    ...(returned?.back === undefined
      ? []
      : [
          back.length === 1
            ? `1, ${shortName(returned.name)}, was back on it from ${formatDay(returned.back.on)} as a new entry`
            : `${formatCount(back.length)} were back on it by ${formatDay(crawled)} as new entries`,
        ]),
  ].join(", and ");

  // Firms registered after the quarter are drawn: the law asks a new registrant for the three months
  // before it applied.
  const late = firms.filter((firm) => firm.registered >= AFTER);
  const [newer, older] = [cohorts.since2024, cohorts.before2024];
  const own = {
    all: [
      `${formatCount(unplaced.firms)} more entries had ceased by ${formatDay(crawled)} with no return for the quarter, ${formatCount(unplaced.joinedLater)} of them registered after it, and are not drawn; ${formatCount(late.length)} firms that registered after it are, as they filed for the three months before they applied.`,
      NIL,
      `Of the ${formatCount(firmsOf(newer))} firms registered since 2024, ${formatCount(firmsOf(sides(newer).low))} named one client or none and ${formatCount(leftOf(newer))} had left, against ${formatCount(firmsOf(sides(older).low))} and ${formatCount(leftOf(older))} of the ${formatCount(firmsOf(older))} registered before: the choice of firms shows each side on its own.`,
    ],
    since2024: [
      NIL,
      `${formatCount(late.length)} of these ${formatCount(firms.length)} firms registered after the quarter and filed for the three months before they applied, ${count(late, (firm) => firm.clients === 0)} with a nil return.`,
    ],
    before2024: [
      NIL,
      `A firm that left and rejoined can keep its first registration day: ${count(leavers, (firm) => REJOINED_BEFORE.test(firm.note))} of these ${formatCount(leavers.length)} leavers carry a remark that they had done so before.`,
    ],
  } as const satisfies Readonly<Record<Cohort, readonly string[]>>;

  return [
    earlier(
      `One window, ${QUARTER_WORDS} to ${formatDay(crawled)}, and groups of ${formatCount(Math.min(...sizes))} to ${formatCount(Math.max(...sizes))} firms`,
    ),
    `${why}.`,
    ...own[cohort],
  ].join(" ");
}
