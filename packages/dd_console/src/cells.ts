// One result cell as exact text. Arrow's get() is lossy or wrong for several of the types DuckDB
// sends (timestamps come back as float milliseconds, MONTH_DAY_NANO intervals as a 2-word
// array), so those are read from the raw column buffers and formatted with integer arithmetic,
// the way DuckDB itself prints them. NULL is its own kind and never an empty string.

import { DataType, IntervalUnit, TimeUnit, Type, type Vector } from "apache-arrow";

export interface CellText {
  text: string;
  /** "number" cells are right-aligned; "null" cells get the NULL token style. */
  kind: "null" | "number" | "text";
}

const NULL_CELL: CellText = { text: "NULL", kind: "null" };
const BINARY_SHOWN = 64;
const INT64_MAX = 9_223_372_036_854_775_807n;
const INT32_MAX = 2_147_483_647;

/** Format row `row` (an absolute index into the whole column) of `vector`. */
export function formatCell(vector: Vector<DataType> | null, row: number): CellText {
  if (vector === null || row < 0 || row >= vector.length || !vector.isValid(row)) {
    return NULL_CELL;
  }
  const type: DataType = vector.type;
  const text = (t: string): CellText => ({ text: t, kind: "text" });
  const number = (t: string): CellText => ({ text: t, kind: "number" });

  if (DataType.isInt(type) || DataType.isFloat(type)) {
    const value: unknown = vector.get(row);
    return typeof value === "number" || typeof value === "bigint"
      ? number(value.toString())
      : text(String(value));
  }
  if (DataType.isDecimal(type)) {
    // DECIMAL, and HUGEINT/UHUGEINT, which DuckDB sends as Decimal with scale 0: little-endian
    // two's-complement 32-bit words, scaled by 10^scale. The point is inserted, never computed.
    const value: unknown = vector.get(row);
    return value instanceof Uint32Array
      ? number(decimalText(wordsToBigInt(value), type.scale))
      : text(String(value));
  }
  if (DataType.isBool(type)) {
    const value: unknown = vector.get(row);
    return text(value === true ? "true" : value === false ? "false" : String(value));
  }
  if (DataType.isBinary(type) || DataType.isLargeBinary(type)) {
    const value: unknown = vector.get(row);
    if (!(value instanceof Uint8Array)) {
      return text(String(value));
    }
    const hex = Array.from(
      value.subarray(0, BINARY_SHOWN),
      (byte) => `\\x${byte.toString(16).toUpperCase().padStart(2, "0")}`,
    ).join("");
    return text(value.length > BINARY_SHOWN ? `${hex}… (${String(value.length)} bytes)` : hex);
  }
  if (DataType.isList(type) || DataType.isStruct(type) || DataType.isMap(type)) {
    const value: unknown = vector.get(row);
    return text(
      JSON.stringify(value, (_key: string, v: unknown): unknown =>
        typeof v === "bigint" ? v.toString() : v,
      ),
    );
  }

  // The rest are read from the raw buffer of the chunk that holds the row.
  let local = row;
  let found: { kind: "none" } | { kind: "at"; values: unknown; at: number } = { kind: "none" };
  for (const data of vector.data) {
    if (local < data.length) {
      const values: unknown = data.values;
      found = { kind: "at", values, at: data.offset + local };
      break;
    }
    local -= data.length;
  }
  if (found.kind === "none") {
    return text(String(vector.get(row)));
  }
  const { values, at } = found;

  if (DataType.isDate(type)) {
    // DATE32 is days since 1970-01-01; DATE64 is milliseconds.
    const days =
      values instanceof Int32Array
        ? values[at]
        : values instanceof BigInt64Array
          ? ((ms) => (ms === undefined ? undefined : Number(floorDiv(ms, 86_400_000n))))(values[at])
          : undefined;
    if (days === undefined) {
      return text(String(vector.get(row)));
    }
    return text(
      days === INT32_MAX ? "infinity" : days === -INT32_MAX ? "-infinity" : dateText(BigInt(days)),
    );
  }
  if (DataType.isTimestamp(type)) {
    const value = values instanceof BigInt64Array ? values[at] : undefined;
    if (value === undefined) {
      return text(String(vector.get(row)));
    }
    if (value === INT64_MAX || value === -INT64_MAX) {
      return text(value > 0n ? "infinity" : "-infinity");
    }
    const perSecond = PER_SECOND[type.unit];
    const perDay = 86_400n * perSecond;
    const days = floorDiv(value, perDay);
    const zone = typeof type.timezone === "string" && type.timezone !== "" ? "Z" : "";
    return text(`${dateText(days)} ${clockText(value - days * perDay, perSecond)}${zone}`);
  }
  if (DataType.isTime(type)) {
    const value =
      values instanceof BigInt64Array
        ? values[at]
        : values instanceof Int32Array
          ? ((v) => (v === undefined ? undefined : BigInt(v)))(values[at])
          : undefined;
    return value === undefined
      ? text(String(vector.get(row)))
      : text(clockText(value, PER_SECOND[type.unit]));
  }
  if (DataType.isInterval(type) && type.unit === IntervalUnit.MONTH_DAY_NANO) {
    // 16 bytes a row: months int32, days int32, nanoseconds int64 (low word first).
    const i = at * 4;
    const words = values instanceof Int32Array ? values.subarray(i, i + 4) : new Int32Array(0);
    const [months, days, low, high] = words;
    if (months === undefined || days === undefined || low === undefined || high === undefined) {
      return text(String(vector.get(row)));
    }
    return text(
      intervalText(months, days, BigInt.asIntN(64, (BigInt(high) << 32n) | BigInt(low >>> 0))),
    );
  }
  return text(String(vector.get(row)));
}

/** Arrow's own name for a column type, e.g. "Utf8", "Int64", "Timestamp<MICROSECOND, UTC>". */
export function typeText(type: DataType): string {
  return DataType.isNull(type) ||
    DataType.isInt(type) ||
    DataType.isFloat(type) ||
    DataType.isBinary(type) ||
    DataType.isLargeBinary(type) ||
    DataType.isUtf8(type) ||
    DataType.isLargeUtf8(type) ||
    DataType.isBool(type) ||
    DataType.isDecimal(type) ||
    DataType.isDate(type) ||
    DataType.isTime(type) ||
    DataType.isTimestamp(type) ||
    DataType.isInterval(type) ||
    DataType.isDuration(type) ||
    DataType.isList(type) ||
    DataType.isStruct(type) ||
    DataType.isUnion(type) ||
    DataType.isFixedSizeBinary(type) ||
    DataType.isFixedSizeList(type) ||
    DataType.isMap(type) ||
    DataType.isDictionary(type)
    ? type.toString()
    : Type[type.typeId];
}

const PER_SECOND: Record<TimeUnit, bigint> = {
  [TimeUnit.SECOND]: 1n,
  [TimeUnit.MILLISECOND]: 1_000n,
  [TimeUnit.MICROSECOND]: 1_000_000n,
  [TimeUnit.NANOSECOND]: 1_000_000_000n,
};

function floorDiv(a: bigint, b: bigint): bigint {
  const q = a / b;
  return a % b !== 0n && a < 0n !== b < 0n ? q - 1n : q;
}

function wordsToBigInt(words: Uint32Array): bigint {
  let n = 0n;
  for (let i = words.length - 1; i >= 0; i -= 1) {
    n = (n << 32n) | BigInt(words[i] ?? 0);
  }
  return BigInt.asIntN(32 * words.length, n);
}

/** -10000000000 at scale 10 → "-1.0000000000". */
function decimalText(n: bigint, scale: number): string {
  const digits = (n < 0n ? -n : n).toString().padStart(scale + 1, "0");
  const body = scale === 0 ? digits : `${digits.slice(0, -scale)}.${digits.slice(-scale)}`;
  return n < 0n ? `-${body}` : body;
}

const pad = (n: bigint, width: number): string => n.toString().padStart(width, "0");

/**
 * Days since 1970-01-01 as a proleptic Gregorian date, as DuckDB prints it: "2024-02-29",
 * "294000-01-01", and years before 1 as "0045-03-15 (BC)". Integer-only (H. Hinnant's
 * civil_from_days), so it is exact far outside the range of a JS Date.
 */
function dateText(days: bigint): string {
  const z = days + 719_468n;
  const era = floorDiv(z, 146_097n);
  const doe = z - era * 146_097n;
  const yoe = (doe - doe / 1460n + doe / 36_524n - doe / 146_096n) / 365n;
  const doy = doe - (365n * yoe + yoe / 4n - yoe / 100n);
  const mp = (5n * doy + 2n) / 153n;
  const day = doy - (153n * mp + 2n) / 5n + 1n;
  const month = mp < 10n ? mp + 3n : mp - 9n;
  const year = yoe + era * 400n + (month <= 2n ? 1n : 0n);
  const ymd = (y: bigint): string => `${pad(y, 4)}-${pad(month, 2)}-${pad(day, 2)}`;
  return year > 0n ? ymd(year) : `${ymd(1n - year)} (BC)`;
}

/** A non-negative span in `perSecond` units as HH:MM:SS[.fraction], trailing zeros dropped. */
function clockText(units: bigint, perSecond: bigint): string {
  const seconds = units / perSecond;
  const fraction = units % perSecond;
  const width = perSecond.toString().length - 1;
  const hms = `${pad(seconds / 3600n, 2)}:${pad((seconds / 60n) % 60n, 2)}:${pad(seconds % 60n, 2)}`;
  const digits = pad(fraction, width).replace(/0+$/, "");
  return digits === "" ? hms : `${hms}.${digits}`;
}

/** DuckDB's interval text: "1 year 2 months 3 days 04:05:06.5", "-1 day -02:00:00", "00:00:00". */
function intervalText(months: number, days: number, nanos: bigint): string {
  const count = (n: number, unit: string): string =>
    `${String(n)} ${unit}${Math.abs(n) === 1 ? "" : "s"}`;
  const years = Math.trunc(months / 12);
  const restMonths = months - years * 12;
  const parts = [
    ...(years === 0 ? [] : [count(years, "year")]),
    ...(restMonths === 0 ? [] : [count(restMonths, "month")]),
    ...(days === 0 ? [] : [count(days, "day")]),
  ];
  if (nanos !== 0n) {
    const size = nanos < 0n ? -nanos : nanos;
    const clock =
      size % 1000n === 0n ? clockText(size / 1000n, 1_000_000n) : clockText(size, 1_000_000_000n);
    parts.push(`${nanos < 0n ? "-" : ""}${clock}`);
  }
  return parts.length === 0 ? "00:00:00" : parts.join(" ");
}
