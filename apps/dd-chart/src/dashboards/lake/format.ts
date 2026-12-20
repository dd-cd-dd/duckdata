// The lake dashboard's one set of number and date formatters (spec S7).

const exact = new Intl.NumberFormat("en");
const threeFigures = new Intl.NumberFormat("en", {
  minimumSignificantDigits: 3,
  maximumSignificantDigits: 3,
});
const upToThree = new Intl.NumberFormat("en", { maximumSignificantDigits: 3 });
const compactFigures = new Intl.NumberFormat("en", {
  notation: "compact",
  minimumSignificantDigits: 3,
  maximumSignificantDigits: 3,
});
const compactShort = new Intl.NumberFormat("en", {
  notation: "compact",
  maximumSignificantDigits: 3,
});
const twoFigures = new Intl.NumberFormat("en", { maximumSignificantDigits: 2 });

/** Decimal units from the top; a value rounding up to 1,000 of one unit is shown in the next. */
const byteUnits = [
  [1e12, "TB"],
  [1e9, "GB"],
  [1e6, "MB"],
  [1e3, "KB"],
] as const;

/** Decimal bytes to exactly three significant figures: "45.7 GB", "14.0 GB", "4.00 GB", "512 B". */
export function formatBytes(bytes: number): string {
  for (const [size, unit] of byteUnits)
    if (bytes >= size * 0.9995) return `${threeFigures.format(bytes / size)} ${unit}`;
  return `${exact.format(Math.round(bytes))} B`;
}

/** Bytes with trailing zeros dropped, for axis ticks, size keys and round thresholds: "10 MB", "1 GB". */
export function formatBytesShort(bytes: number): string {
  const units = ["B", "KB", "MB", "GB", "TB"] as const;
  const unit = Math.max(0, Math.min(Math.floor(Math.log10(bytes) / 3 + 1e-9), units.length - 1));
  return `${upToThree.format(bytes / 1000 ** unit)} ${units[unit] ?? "B"}`;
}

/** An exact count with separators: "408,440,560". */
export function formatCount(n: number): string {
  return exact.format(n);
}

/** A count to three significant figures past a thousand ("2.20B", "408M", "78.8K"); exact below. */
export function formatCompact(n: number): string {
  return Math.abs(n) < 1000 ? exact.format(n) : compactFigures.format(n);
}

/** A compact count with trailing zeros dropped, for axis ticks: "1K", "2.5M", "20K", "100". */
export function formatCompactShort(n: number): string {
  return compactShort.format(n);
}

/** `part` as a share of `whole`: "31%", "<1%" for a sliver, ">99%" for nearly all, "0%" for none. */
export function formatShare(part: number, whole: number): string {
  if (whole <= 0) return "0%";
  const share = (part / whole) * 100;
  if (share > 0 && share < 0.5) return "<1%";
  if (share > 99.5 && part < whole) return ">99%";
  return `${String(Math.round(share))}%`;
}

/** A fraction as a short percentage: "0%", "<0.1%", "3.4%", "34%". */
export function formatPercent(p: number): string {
  if (p === 0) return "0%";
  if (p < 0.001) return "<0.1%";
  return p < 0.1 ? `${(p * 100).toFixed(1)}%` : `${String(Math.round(p * 100))}%`;
}

/**
 * A ratio, a number then "×": one decimal under 10 ("2.4×"), whole above ("63×", "1,063×"), and
 * the reciprocal below 1 ("1/2×", "1/190×"). "—" when there is no ratio to give.
 */
export function formatRatio(r: number): string {
  if (!Number.isFinite(r) || r <= 0) return "—";
  if (r < 1) return `1/${twoFigures.format(1 / r)}×`;
  return r < 9.95 ? `${r.toFixed(1)}×` : `${exact.format(Math.round(r))}×`;
}

/** A ratio with trailing zeros dropped, for axis ticks: "1×", "1.5×", "100×", "1/100×". */
export function formatRatioShort(r: number): string {
  return formatRatio(r).replace(/\.0×$/, "×");
}

/** An exact count and its noun: "1 table", "1,336 files", "3 sources". */
export function plural(n: number, one: string, many = `${one}s`): string {
  return `${formatCount(n)} ${n === 1 ? one : many}`;
}

/**
 * Ticks for a log axis `px` wide, at one steady multiple: the first of `multiples` that sets them
 * at least 60 px apart, counted from whichever of `starts` puts the most on the axis.
 */
export function logTicks(
  [lo, hi]: readonly [number, number],
  px: number,
  multiples: readonly number[],
  starts: readonly number[],
): number[] {
  const perDecade = px / Math.log10(hi / lo);
  const multiple = multiples.find((m) => perDecade * Math.log10(m) >= 60) ?? multiples.at(-1) ?? 10;
  return starts
    .map((start) => {
      const power = (v: number) => Math.log(v / start) / Math.log(multiple);
      const [first, last] = [Math.ceil(power(lo) - 1e-9), Math.floor(power(hi) + 1e-9)];
      return Array.from(
        { length: Math.max(0, last - first + 1) },
        (_, i) => start * multiple ** (first + i),
      );
    })
    .reduce((best, ticks) => (ticks.length > best.length ? ticks : best));
}
