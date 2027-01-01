import { TEXT, chartFont } from "../../font";

const whole = new Intl.NumberFormat("en");
const compact = new Intl.NumberFormat("en", { notation: "compact", maximumSignificantDigits: 3 });
const monthYear = new Intl.DateTimeFormat("en", {
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

/** "1,209,505". */
export const formatCount = (n: number): string => whole.format(n);
/** "9.7M", "741K", "96". */
export const formatCompact = (n: number): string => compact.format(n);
/** A value already in percent: "7.20%", "−0.01%" with a true minus sign, or "36%" with no digits; never "−0.00%". */
export const formatPercent = (v: number, digits = 2): string =>
  `${v
    .toFixed(digits)
    .replace(/^-(0\.?0*)$/, "$1")
    .replace(/^-/, "−")}%`;
/** "+3.15", "−4.18" with a true minus sign, "0" for what rounds to zero. */
export function formatSigned(v: number, digits = 0): string {
  const text = Math.abs(v).toFixed(digits);
  return Number(text) === 0 ? "0" : `${v < 0 ? "−" : "+"}${text}`;
}
/** `part` of `total`: "77%", "4.5%", "0.14%", "<0.01%", "0%"; "–" of nothing. */
export function formatShare(part: number, total: number): string {
  if (total <= 0) return "–";
  const pct = (part / total) * 100;
  if (pct <= 0) return "0%";
  if (pct < 0.01) return "<0.01%";
  return `${pct >= 9.95 ? pct.toFixed(0) : pct >= 1 ? pct.toFixed(1) : String(Number(pct.toPrecision(2)))}%`;
}
/** A month counted as year × 12 + month − 1: "Mar 2019". */
export const formatMonth = (month: number): string =>
  monthYear.format(Date.UTC(1970, month - 1970 * 12));

/** Short names for the releases big or unusual enough to be labelled; others keep their full name. */
const SHORT: ReadonlyMap<string, string> = new Map([
  ["Z.1 Financial Accounts of the United States", "Z.1 Financial Accounts"],
  [
    "H.8 Assets and Liabilities of Commercial Banks in the United States",
    "H.8 bank balance sheets",
  ],
  ["Consumer Expenditure Surveys", "Consumer Expenditure"],
  ["FR Y-14M Large Bank Credit Card and Mortgage Data", "FR Y-14M bank loans"],
  ["Primary Mortgage Market Survey", "Freddie Mac rate survey"],
  ["Senior Loan Officer Opinion Survey on Bank Lending Practices", "Senior Loan Officer survey"],
  ["Optimal Blue Mortgage Market Indices", "Optimal Blue"],
  ["SOI Tax Stats - Historical Data Tables", "SOI tax tables"],
  ["Temporary Open Market Operations", "Temporary open market ops"],
]);
export const shortRelease = (name: string): string => SHORT.get(name) ?? name;

const context = document.createElement("canvas").getContext("2d");

/** The width in px of `text` as a mark label in the chart font. */
export function textWidth(text: string): number {
  if (context === null) return text.length * 6.5;
  context.font = `${String(TEXT.markLabel)}px ${chartFont()}`;
  return context.measureText(text).width;
}
