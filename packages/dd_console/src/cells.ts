// One result cell as exact text, the way DuckDB's own ::varchar prints it. Arrow's get() is lossy
// or wrong for several of the types DuckDB sends (timestamps come back as float milliseconds,
// MONTH_DAY_NANO intervals as a 2-word array, nested values through Data.slice, which mis-strides
// intervals), so every value is read from the raw buffers of the chunk that holds the row and
// formatted with integer arithmetic. Nested values are formatted item by item through formatCell.
// NULL is its own kind and never an empty string.

import {
  type Data,
  DataType,
  type Field,
  IntervalUnit,
  Precision,
  type Table,
  TimeUnit,
  Type,
  type TypeMap,
  Vector,
} from "apache-arrow";
import * as v from "valibot";

export interface CellText {
  text: string;
  /** "number" cells are right-aligned; "null" cells get the NULL token style. */
  kind: "null" | "number" | "text";
}

/**
 * A result column as the table shows it. "opaque" is an Arrow extension type this console cannot
 * decode (DuckDB's BIGNUM), shown as an explicit note per value instead of raw bytes; "missing" is
 * a schema field with no data, shown as an explicit note instead of looking like NULL.
 */
export type Column =
  | { kind: "values"; name: string; type: string; vector: Vector<DataType> }
  | { kind: "opaque"; name: string; type: string; vector: Vector<DataType>; note: string }
  | { kind: "missing"; name: string; type: string };

const NULL_CELL: CellText = { text: "NULL", kind: "null" };
const BINARY_SHOWN = 64;
const INT64_MAX = 9_223_372_036_854_775_807n;
const INT32_MAX = 2_147_483_647;

const OpaqueMetadataSchema = v.object({ type_name: v.string() });

/** The columns of a page's table, with their header text. */
export function columnsOf(table: Table<TypeMap>): Column[] {
  return table.schema.fields.map((field, index): Column => {
    const vector = table.getChildAt<DataType>(index);
    const opaque = opaqueTypeName(field);
    if (vector === null) {
      return { kind: "missing", name: field.name, type: typeText(field.type) };
    }
    return opaque.kind === "opaque"
      ? {
          kind: "opaque",
          name: field.name,
          type: `${opaque.name} (not decoded)`,
          vector,
          note: `(${opaque.name}: cast to varchar to view)`,
        }
      : { kind: "values", name: field.name, type: typeText(field.type), vector };
  });
}

/** The cell of `column` at `row`. */
export function columnCell(column: Column, row: number): CellText {
  switch (column.kind) {
    case "values":
      return formatCell(column.vector, row);
    case "opaque":
      return column.vector.isValid(row) ? { text: column.note, kind: "text" } : NULL_CELL;
    case "missing":
      return { text: "(column missing from the stored result)", kind: "text" };
  }
}

/** The extension type of an `arrow.opaque` field, e.g. DuckDB's BIGNUM, by its type_name. */
function opaqueTypeName(field: Field): { kind: "opaque"; name: string } | { kind: "none" } {
  if (field.metadata.get("ARROW:extension:name") !== "arrow.opaque") {
    return { kind: "none" };
  }
  const raw = ((): unknown => {
    try {
      return JSON.parse(field.metadata.get("ARROW:extension:metadata") ?? "");
    } catch {
      return undefined;
    }
  })();
  const parsed = v.safeParse(OpaqueMetadataSchema, raw);
  return {
    kind: "opaque",
    name: parsed.success ? parsed.output.type_name.toUpperCase() : "OPAQUE",
  };
}

/** Format row `row` of `vector`. A row outside the vector is a programming error and throws. */
export function formatCell(vector: Vector<DataType>, row: number): CellText {
  if (!Number.isInteger(row) || row < 0 || row >= vector.length) {
    throw new RangeError(`row ${String(row)} is outside a column of ${String(vector.length)} rows`);
  }
  const type: DataType = vector.type;
  if (DataType.isNull(type) || !vector.isValid(row)) {
    return NULL_CELL;
  }
  const text = (t: string): CellText => ({ text: t, kind: "text" });
  const number = (t: string): CellText => ({ text: t, kind: "number" });
  /**
   * A value whose buffer is not what apache-arrow 17 gives this type, so it cannot be read
   * exactly. Said as a note, never get()'s lossy text passed off as the value.
   */
  const unreadable = (found: unknown): CellText =>
    text(
      `(cannot show this ${typeText(type)} value: unexpected ${
        typeof found === "object" && found !== null ? found.constructor.name : typeof found
      })`,
    );

  // The chunk that holds the row, and the row's index in it. Data is never sliced here, so the
  // index into a chunk's value buffers is `local` itself.
  let local = row;
  let found: { kind: "none" } | { kind: "at"; data: Data } = { kind: "none" };
  for (const data of vector.data) {
    if (local < data.length) {
      found = { kind: "at", data };
      break;
    }
    local -= data.length;
  }
  if (found.kind === "none") {
    throw new RangeError(`row ${String(row)} is in no chunk of its column`);
  }
  const { data } = found;
  const values: unknown = data.values;
  const offsets: unknown = data.valueOffsets;
  const child = (index: number): Vector<DataType> => {
    const childData = data.children[index];
    if (childData === undefined) {
      throw new RangeError(`a ${typeText(type)} value has no child ${String(index)}`);
    }
    return new Vector([childData]);
  };
  const span = (): { begin: number; end: number } => {
    const begin = offsets instanceof Int32Array ? offsets[local] : undefined;
    const end = offsets instanceof Int32Array ? offsets[local + 1] : undefined;
    if (begin === undefined || end === undefined) {
      throw new RangeError(`a ${typeText(type)} value has no offsets for row ${String(row)}`);
    }
    return { begin, end };
  };
  const items = (of: Vector<DataType>, begin: number, end: number): string[] =>
    Array.from({ length: end - begin }, (_, i) => nestedText(of, begin + i));

  if (DataType.isInt(type)) {
    const value: unknown = vector.get(row);
    return typeof value === "number" || typeof value === "bigint"
      ? number(value.toString())
      : unreadable(value);
  }
  if (DataType.isFloat(type)) {
    const value: unknown = vector.get(row);
    return typeof value === "number"
      ? number(floatText(value, type.precision === Precision.DOUBLE ? "float64" : "float32"))
      : unreadable(value);
  }
  if (DataType.isDecimal(type)) {
    // DECIMAL, and HUGEINT/UHUGEINT, which DuckDB sends as Decimal with scale 0: little-endian
    // two's-complement 32-bit words, scaled by 10^scale. The point is inserted, never computed.
    const stride = type.bitWidth / 32;
    return values instanceof Uint32Array
      ? number(
          decimalText(
            wordsToBigInt(values.subarray(local * stride, (local + 1) * stride)),
            type.precision,
            type.scale,
          ),
        )
      : unreadable(values);
  }
  if (DataType.isBool(type)) {
    const value: unknown = vector.get(row);
    return typeof value === "boolean" ? text(value ? "true" : "false") : unreadable(value);
  }
  if (DataType.isBinary(type) || DataType.isLargeBinary(type)) {
    // DuckDB's Blob::ToString: printable ASCII as itself, except \, " and ', which are escaped
    // like every other byte as \xHH.
    const value: unknown = vector.get(row);
    if (!(value instanceof Uint8Array)) {
      return unreadable(value);
    }
    const shown = Array.from(value.subarray(0, BINARY_SHOWN), (byte) =>
      byte >= 0x20 && byte <= 0x7e && byte !== 0x5c && byte !== 0x22 && byte !== 0x27
        ? String.fromCharCode(byte)
        : `\\x${byte.toString(16).toUpperCase().padStart(2, "0")}`,
    ).join("");
    return text(value.length > BINARY_SHOWN ? `${shown}… (${String(value.length)} bytes)` : shown);
  }
  if (DataType.isList(type)) {
    const { begin, end } = span();
    return text(`[${items(child(0), begin, end).join(", ")}]`);
  }
  if (DataType.isFixedSizeList(type)) {
    const size = type.listSize;
    return text(`[${items(child(0), local * size, (local + 1) * size).join(", ")}]`);
  }
  if (DataType.isStruct(type)) {
    const fields = type.children.map(
      (field, index) => `${quoted(field.name)}: ${nestedText(child(index), local)}`,
    );
    return text(`{${fields.join(", ")}}`);
  }
  if (DataType.isMap(type)) {
    // A map is a list of {key, value} structs.
    const { begin, end } = span();
    const entries = data.children[0];
    const keys = entries?.children[0];
    const vals = entries?.children[1];
    if (keys === undefined || vals === undefined) {
      throw new RangeError(`a MAP value has no key or value child`);
    }
    const keyVector = new Vector([keys]);
    const valueVector = new Vector([vals]);
    const pairs = Array.from(
      { length: end - begin },
      (_, i) => `${nestedText(keyVector, begin + i)}=${nestedText(valueVector, begin + i)}`,
    );
    return text(`{${pairs.join(", ")}}`);
  }
  if (DataType.isDate(type)) {
    // DATE32 is days since 1970-01-01; DATE64 is milliseconds.
    const days =
      values instanceof Int32Array
        ? values[local]
        : values instanceof BigInt64Array
          ? ((ms) => (ms === undefined ? undefined : Number(floorDiv(ms, 86_400_000n))))(
              values[local],
            )
          : undefined;
    if (days === undefined) {
      return unreadable(values);
    }
    return text(
      days === INT32_MAX ? "infinity" : days === -INT32_MAX ? "-infinity" : dateText(BigInt(days)),
    );
  }
  if (DataType.isTimestamp(type)) {
    const value = values instanceof BigInt64Array ? values[local] : undefined;
    if (value === undefined) {
      return unreadable(values);
    }
    if (value === INT64_MAX || value === -INT64_MAX) {
      return text(value > 0n ? "infinity" : "-infinity");
    }
    const perSecond = PER_SECOND[type.unit];
    const perDay = 86_400n * perSecond;
    const days = floorDiv(value, perDay);
    // TIMESTAMPTZ arrives in UTC, and the engine runs with TimeZone = 'UTC' (TIMEZONE_SQL), so
    // DuckDB's own text always ends in +00.
    const zone = typeof type.timezone === "string" && type.timezone !== "" ? "+00" : "";
    return text(`${dateText(days)} ${clockText(value - days * perDay, perSecond)}${zone}`);
  }
  if (DataType.isTime(type)) {
    const value =
      values instanceof BigInt64Array
        ? values[local]
        : values instanceof Int32Array
          ? ((n) => (n === undefined ? undefined : BigInt(n)))(values[local])
          : undefined;
    return value === undefined ? unreadable(values) : text(clockText(value, PER_SECOND[type.unit]));
  }
  if (DataType.isInterval(type) && type.unit === IntervalUnit.MONTH_DAY_NANO) {
    // 16 bytes a row: months int32, days int32, nanoseconds int64 (low word first).
    const i = local * 4;
    const words = values instanceof Int32Array ? values.subarray(i, i + 4) : new Int32Array(0);
    const [months, days, low, high] = words;
    if (months === undefined || days === undefined || low === undefined || high === undefined) {
      return unreadable(values);
    }
    return text(
      intervalText(months, days, BigInt.asIntN(64, (BigInt(high) << 32n) | BigInt(low >>> 0))),
    );
  }
  return text(String(vector.get(row)));
}

/** A run of text as the table shows it: as it is, or a control character spelled as an escape. */
export interface TextSegment {
  kind: "plain" | "escape";
  text: string;
}

const ESCAPES: Partial<Record<number, string>> = { 9: "\\t", 10: "\\n", 13: "\\r" };

/**
 * Text split so that every control character (U+0000–U+001F, U+007F) is its own escape segment,
 * "\n", "\t", "\r" or "\x01", which the table shows marked. A value then stays on one line, and a
 * newline or tab never looks like a space.
 */
export function textSegments(text: string): TextSegment[] {
  const segments: TextSegment[] = [];
  let start = 0;
  for (let i = 0; i < text.length; i += 1) {
    const code = text.charCodeAt(i);
    if (code < 0x20 || code === 0x7f) {
      if (i > start) {
        segments.push({ kind: "plain", text: text.slice(start, i) });
      }
      segments.push({
        kind: "escape",
        text: ESCAPES[code] ?? `\\x${code.toString(16).toUpperCase().padStart(2, "0")}`,
      });
      start = i + 1;
    }
  }
  if (start < text.length || segments.length === 0) {
    segments.push({ kind: "plain", text: text.slice(start) });
  }
  return segments;
}

/**
 * One item inside a LIST, STRUCT or MAP, as DuckDB prints it there: NULL bare, nested values as
 * they are, and text quoted only when DuckDB would quote it.
 */
function nestedText(vector: Vector<DataType>, row: number): string {
  const cell = formatCell(vector, row);
  const type: DataType = vector.type;
  const nested =
    DataType.isList(type) ||
    DataType.isFixedSizeList(type) ||
    DataType.isStruct(type) ||
    DataType.isMap(type);
  return cell.kind === "text" && !nested && needsQuotes(cell.text) ? quoted(cell.text) : cell.text;
}

/** DuckDB quotes nested text that is empty, padded, spells null, or holds a syntax character. */
function needsQuotes(text: string): boolean {
  return (
    text === "" ||
    /^\s|\s$/.test(text) ||
    text.toLowerCase() === "null" ||
    /[=\\"():,'[\]{}]/.test(text)
  );
}

/** 'text' with backslashes and single quotes escaped, as DuckDB writes struct keys. */
function quoted(text: string): string {
  return `'${text.replace(/\\/g, "\\\\").replace(/'/g, "\\'")}'`;
}

/**
 * A FLOAT or DOUBLE as DuckDB prints it: the shortest digits that read back as the same value,
 * fixed-point with at least one decimal (`1.0`, `0.0001`) for exponents -4 to 15, and exponent
 * form otherwise (`1e+16`, `2.5e-07`); `nan`, `inf`, `-inf` and `-0.0` spelled out.
 */
function floatText(value: number, width: "float32" | "float64"): string {
  if (Number.isNaN(value)) {
    return "nan";
  }
  if (!Number.isFinite(value)) {
    return value > 0 ? "inf" : "-inf";
  }
  if (value === 0) {
    return Object.is(value, -0) ? "-0.0" : "0.0";
  }
  // The shortest decimal that reads back as `value` at its own width.
  let shortest = value;
  if (width === "float32") {
    for (let digits = 1; digits <= 9; digits += 1) {
      const candidate = Number(value.toPrecision(digits));
      if (Math.fround(candidate) === value) {
        shortest = candidate;
        break;
      }
    }
  }
  const sign = shortest < 0 ? "-" : "";
  const match = /^(\d)(?:\.(\d+))?e([+-]\d+)$/.exec(Math.abs(shortest).toExponential());
  const lead = match?.[1];
  const exponentText = match?.[3];
  if (lead === undefined || exponentText === undefined) {
    return String(value);
  }
  const rest = match?.[2] ?? "";
  const exponent = Number(exponentText);
  if (exponent < -4 || exponent >= 16) {
    const mantissa = rest === "" ? lead : `${lead}.${rest}`;
    const power = String(Math.abs(exponent)).padStart(2, "0");
    return `${sign}${mantissa}e${exponent < 0 ? "-" : "+"}${power}`;
  }
  const digits = lead + rest;
  if (exponent < 0) {
    return `${sign}0.${"0".repeat(-exponent - 1)}${digits}`;
  }
  const whole = digits.slice(0, exponent + 1).padEnd(exponent + 1, "0");
  const fraction = digits.slice(exponent + 1);
  return `${sign}${whole}.${fraction === "" ? "0" : fraction}`;
}

/**
 * Arrow's name for a column type, e.g. "Utf8", "Int64", "Timestamp<MICROSECOND, UTC>", with every
 * decimal, nested ones included, as DuckDB writes it: "Decimal(10,2)", "List<Decimal(5,2)>", never
 * Arrow's "Decimal[5e+2]". Nested types are built from their children's typeText, in Arrow's form.
 */
export function typeText(type: DataType): string {
  // apache-arrow types a nested type's parts (field.type, valueType, indices, dictionary) as any,
  // so each is checked to be a DataType before it is named. instanceof alone narrows to
  // DataType<any>; the predicate states the DataType it is.
  const isType = (found: unknown): found is DataType => found instanceof DataType;
  const part = (found: unknown): string => {
    if (!isType(found)) {
      throw new TypeError(`a ${Type[type.typeId]} type has a part that is not an Arrow type`);
    }
    return typeText(found);
  };
  const fields = (children: readonly Field[]): string =>
    children.map((field) => `${field.name}:${part(field.type)}`).join(", ");
  if (DataType.isDecimal(type)) {
    return `Decimal(${String(type.precision)},${String(type.scale)})`;
  }
  if (DataType.isList(type)) {
    return `List<${part(type.valueType)}>`;
  }
  if (DataType.isFixedSizeList(type)) {
    return `FixedSizeList[${String(type.listSize)}]<${part(type.valueType)}>`;
  }
  if (DataType.isStruct(type)) {
    return `Struct<{${fields(type.children)}}>`;
  }
  if (DataType.isMap(type)) {
    // A map's one child is its entries struct, {key, value}.
    return `Map<{${fields(type.children.flatMap((entries) => entries.type.children))}}>`;
  }
  if (DataType.isDictionary(type)) {
    return `Dictionary<${part(type.indices)}, ${part(type.dictionary)}>`;
  }
  if (DataType.isUnion(type)) {
    return `Union<${type.children.map((field) => part(field.type)).join(" | ")}>`;
  }
  return DataType.isNull(type) ||
    DataType.isInt(type) ||
    DataType.isFloat(type) ||
    DataType.isBinary(type) ||
    DataType.isLargeBinary(type) ||
    DataType.isUtf8(type) ||
    DataType.isLargeUtf8(type) ||
    DataType.isBool(type) ||
    DataType.isDate(type) ||
    DataType.isTime(type) ||
    DataType.isTimestamp(type) ||
    DataType.isInterval(type) ||
    DataType.isDuration(type) ||
    DataType.isFixedSizeBinary(type)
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

/**
 * -10000000000 at scale 10 → "-1.0000000000". A DECIMAL(p,p) has no integer digits, and DuckDB
 * prints none: 5 at (1,1) → ".5", -5 at (2,2) → "-.05".
 */
function decimalText(n: bigint, precision: number, scale: number): string {
  const digits = (n < 0n ? -n : n)
    .toString()
    .padStart(scale === precision ? scale : scale + 1, "0");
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
