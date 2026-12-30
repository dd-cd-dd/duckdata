import { EARLIEST_CEASED, quarterNumber, quarterYear } from "../data";
import {
  formatCount,
  formatMonth,
  formatQuarter,
  formatQuarterMonths,
  formatQuarters,
  plural,
} from "../format";
import { short, type Clients, type Former, type Shows, type Source, type Unreturned } from "./load";

// The section's sentences, written from what the chart draws: a return is rewritten in place and a
// new quarter arrives four times a year, so a figure typed in here would come to disagree with the
// dots. Each takes no data while it loads and then says only what needs no figure.

const NUMBERS = [
  "no",
  "one",
  "two",
  "three",
  "four",
  "five",
  "six",
  "seven",
  "eight",
  "nine",
  "ten",
  "eleven",
  "twelve",
  "thirteen",
  "fourteen",
  "fifteen",
  "sixteen",
  "seventeen",
  "eighteen",
  "nineteen",
  "twenty",
];
/** A small count in words, as a title has it: "seven"; in figures past twenty. */
export const numberWord = (n: number): string => NUMBERS[n] ?? formatCount(n);
const capital = (text: string): string => `${text.charAt(0).toUpperCase()}${text.slice(1)}`;
/** "a", "a and b", "a, b and c". */
const list = (items: readonly string[]): string =>
  items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1) ?? ""}`;
/** Roughly when in its year a quarter falls: "late 2023". */
const partOfYear = (quarter: number): string =>
  `${["early ", "mid-", "mid-", "late "][quarterNumber(quarter) - 1] ?? ""}${String(quarterYear(quarter))}`;
/** Quarters as a phrase, the year said once where they share it: "2024 Q3 and Q4". */
const quarterList = (quarters: readonly number[]): string => {
  const [head] = quarters;
  return head !== undefined && quarters.every((q) => quarterYear(q) === quarterYear(head))
    ? `${String(quarterYear(head))} ${list(quarters.map((q) => `Q${String(quarterNumber(q))}`))}`
    : list(quarters.map(formatQuarter));
};

export function title(clients: Clients | undefined): string {
  if (clients === undefined)
    return "Foreign states and other governments are named as a client on the lobbying returns the register still shows";
  const { governments, kinds, year, run } = clients;
  const all = numberWord(governments.length);
  return [
    `At least ${all} governments are named as a client on the lobbying returns the register still shows, ${numberWord(kinds.foreign)} of them foreign states: ${numberWord(year.governments)} of the ${all} were on a return in ${String(year.year)}`,
    ...(run === undefined
      ? []
      : [`${run.government} has been on one every quarter since ${partOfYear(run.since)}`]),
  ].join(", and ");
}

export function deck(clients: Clients | undefined): string {
  const says =
    "each says that a firm lobbied UK ministers or permanent secretaries for that client in the quarter, or was paid to, and nothing of what was asked or for how much";
  if (clients === undefined)
    return `The client rows on quarterly returns to the Register of Consultant Lobbyists whose client is a name we read as a government: ${says}.`;
  return `The ${formatCount(clients.marks.length)} client rows on quarterly returns to the Register of Consultant Lobbyists, ${formatQuarters(clients.first, clients.last)}, whose client is one of ${formatCount(clients.readNames)} names we read as a government, out of the ${formatCount(clients.clientNames)} names on all ${formatCount(clients.rows)} rows: ${says}.`;
}

/** Over the columns with the most governments: "2024 Q3 and Q4: six or seven governments at once". */
export function peakText({ peak }: Clients): string {
  const most =
    peak.low === peak.high
      ? numberWord(peak.high)
      : `${numberWord(peak.low)} ${peak.high - peak.low === 1 ? "or" : "to"} ${numberWord(peak.high)}`;
  return `${quarterList(peak.quarters)}: ${most} governments at once`;
}

/** A firm's other name: "Hill & Knowlton Limited in the yearly files of 2023 and 2024". */
export const formerly = (f: Former): string =>
  f.first === f.last
    ? `${f.name} in the yearly file of ${String(f.first)}`
    : `${f.name} in the yearly files of ${String(f.first)} ${f.last - f.first === 1 ? "and" : "to"} ${String(f.last)}`;

const HOLDER: Readonly<Record<Source, string>> = {
  file: "a quarterly file",
  page: "the client's page on the register",
};
const INSTEAD: Readonly<Record<Shows, string>> = {
  no_profile: "which has no entry on the register today",
  no_return: "whose entry shows no return for that quarter",
  nil: "whose return for that quarter now says it had no clients",
  other_clients: "whose return for that quarter now names other clients",
  blank: "whose return for that quarter shows nothing",
};
/** Who holds a declaration that no return shows, and why none does: the end of a sentence. */
export const unreturnedText = (u: Unreturned): string =>
  `${HOLDER[u.source]} names it for ${formatQuarter(u.quarter)} under ${u.firm}, ${INSTEAD[u.shows]}`;

/** Under the chart: what was counted as a government, what was not, and which rows are in doubt. */
export function rule(
  clients: Clients,
): readonly { readonly lead: string; readonly text: string }[] {
  const { bare, leftOut, doubts, year, peak } = clients;
  const within = (names: readonly string[]): string =>
    names.length === 0 ? "" : ` (${names.join(", ")})`;
  const leans = year.sure < year.governments || peak.low < peak.high;
  return [
    {
      lead: "Counted as a government",
      text: `a national, territorial or devolved government and its ministries, parliament, embassies and high commissions${
        bare.rows === 0
          ? ""
          : `; ${list(bare.names.map((name) => `“${name}”`))} with nothing more (${plural(bare.rows, "row")}) ${bare.names.length === 1 ? "is read as its government" : "are read as their governments"}`
      }.`,
    },
    {
      lead: "Not counted",
      text: `state agencies and state-owned bodies${within(leftOut.agencies)}; UK councils, London boroughs and combined authorities, which are on returns under ${formatCount(leftOut.local)} names; and names that only sound official${within(leftOut.lookalikes)}.`,
    },
    ...(doubts.length === 0
      ? []
      : [
          {
            lead: "In doubt",
            text: [
              ...doubts.map(
                ({ mark, reads }) =>
                  `“${mark.listed}” is one of ${formatCount(mark.among)} clients on the return of ${short(mark.firm)} for ${formatQuarter(mark.quarter)}, a list that reads to us as ${reads}.`,
              ),
              ...(leans
                ? [
                    `Without ${doubts.length === 1 ? "that row" : "those rows"}, ${String(year.year)} has ${numberWord(year.sure)} governments${peak.low < peak.high ? ` and no quarter more than ${numberWord(peak.low)}` : ""}.`,
                  ]
                : []),
            ].join(" "),
          },
        ]),
  ];
}

export function note(clients: Clients | undefined): string {
  const reading =
    "the register has no client type, another reader could draw the list differently, and a government behind a name that has no country or office of state in it is missed";
  const gone = `firms that left the register before ${formatMonth(EARLIEST_CEASED)} are gone from it with all their returns, so the thin early years and the rise to`;
  const gap = "A gap in a row is a quarter without a declaration, not proof of no contact";
  const outside =
    "A government's own diplomats are outside the Act, as is lobbying of anyone below a minister or permanent secretary.";
  if (clients === undefined)
    return `The list is our reading of the names: ${reading}. The count is a floor: ${gone} the later ones are no trend in lobbying for governments. ${gap}. ${outside}`;
  const { governments, offReturns, unreturned, missing } = clients;
  /** A government on no return, as the file or page that names it has it. */
  const more = offReturns.flatMap((g, i) =>
    unreturned
      .filter((u) => u.row === governments.length + i)
      .slice(0, 1)
      .map(
        (u) =>
          `${capital(HOLDER[u.source])} names one more, ${g.name}, for ${formatQuarter(u.quarter)} under ${u.firm}, ${INSTEAD[u.shows]}.`,
      ),
  );
  /** A quarter that no return shows, and whatever a file or page holds of it all the same. */
  const unshown = missing.map((q) => {
    const held = unreturned.filter((u) => u.quarter === q);
    const names = list(
      held.map(
        (u) =>
          `${HOLDER[u.source]} names ${[...governments, ...offReturns][u.row]?.name ?? ""} for it under ${u.firm}`,
      ),
    );
    return `; ${formatQuarterMonths(q)} (${formatQuarter(q)}) is on no firm's return page${held.length === 0 ? "" : `, though ${names}`}`;
  });
  return [
    `The list is our reading of the names, typed into the chart as exact strings, ${formatCount(clients.readNames)} of which a return uses: ${reading}.`,
    `${capital(numberWord(governments.length))} is a floor: ${gone} ${String(clients.year.year)} are no trend in lobbying for governments.`,
    ...more,
    `${gap}${unshown.join("")}.`,
    outside,
  ].join(" ");
}
