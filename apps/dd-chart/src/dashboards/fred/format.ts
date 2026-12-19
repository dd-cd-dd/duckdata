import { chartFont } from "../../font";
import { ink } from "../../palette";

export const MONTHS = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
] as const;

const whole = new Intl.NumberFormat("en");
const compact = new Intl.NumberFormat("en", { notation: "compact", maximumSignificantDigits: 3 });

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
  `${MONTHS[month % 12] ?? ""} ${String(Math.floor(month / 12))}`;

/** Release names short enough to label a mark with; others keep their full name. */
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
  ["Charge-Off and Delinquency Rates on Loans and Leases at Commercial Banks", "Bank charge-offs"],
  ["NBER Macrohistory Database", "NBER Macrohistory"],
  ["Optimal Blue Mortgage Market Indices", "Optimal Blue"],
  ["Cleveland Financial Stress Index", "Cleveland stress index"],
  ["H.4.1 Factors Affecting Reserve Balances", "H.4.1 Fed balance sheet"],
  ["H.15 Selected Interest Rates", "H.15 Interest rates"],
  ["AD&Co US Mortgage High Yield Index", "AD&Co mortgage index"],
  ["SOI Tax Stats - Historical Data Tables", "SOI tax tables"],
  ["Interest Rate on Reserve Balances", "Interest on reserves"],
  ["Job Openings and Labor Turnover Survey", "JOLTS"],
  ["S&P Cotality Case-Shiller Home Price Indices", "Case-Shiller"],
  ["Unemployment Insurance Weekly Claims Report", "Weekly jobless claims"],
  ["Distributional Financial Accounts", "Distributional Accounts"],
  ["Temporary Open Market Operations", "Temporary open market ops"],
  ["A Millennium of Macroeconomic Data for the UK", "UK millennium of data"],
  [
    "Survey of Secondary Market Prices and Yields, and Interest Rates for Home Loans",
    "HUD secondary market survey",
  ],
]);
export const shortRelease = (name: string): string => SHORT.get(name) ?? name;

/** Text ink on a `#rrggbb` fill: white or near-black, whichever has the higher WCAG contrast. */
export function labelInk(fill: string): string {
  const channel = (i: number): number => {
    const c = Number.parseInt(fill.slice(1 + 2 * i, 3 + 2 * i), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  const lum = 0.2126 * channel(0) + 0.7152 * channel(1) + 0.0722 * channel(2);
  // Near-black #191919 has luminance 0.0097.
  return 1.05 / (lum + 0.05) >= (lum + 0.05) / 0.0597 ? ink.surface : ink.primary;
}

const context = document.createElement("canvas").getContext("2d");

/** The width in px of `text` in the chart font at `font` ("11px", "600 12px"). */
export function textWidth(text: string, font = "11px"): number {
  if (context === null) return text.length * 6.5;
  context.font = `${font} ${chartFont()}`;
  return context.measureText(text).width;
}
