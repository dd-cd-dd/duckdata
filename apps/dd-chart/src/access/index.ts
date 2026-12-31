import {
  AsyncDuckDB,
  DuckDBDataProtocol,
  PACKAGE_VERSION,
  VoidLogger,
  type AsyncDuckDBConnection,
} from "@duckdb/duckdb-wasm";
import workerUrl from "@duckdb/duckdb-wasm/dist/duckdb-browser-base.worker.js?url";
import type { Bool, Int64, TypeMap, Utf8 } from "apache-arrow";

/** The published lake, or a local mirror of one (`dd-flock mirror`) that VITE_LAKE_URL names, ending in "/". */
export const LAKE_URL = import.meta.env.VITE_LAKE_URL ?? "https://lake.mallard.fish/";

export type Row<T extends TypeMap> = { [K in string & keyof T]: T[K]["TValue"] };

// duckdb-wasm reads over HTTP with synchronous XHRs from its one worker: one range request at a
// time, about a round trip each (~40 ms), so a scan of N column chunks costs N round trips. The
// page instead fetches what a query will read itself, many ranges at once, and hands DuckDB the
// bytes as in-memory files: the catalog whole at connect, and for `fetched` queries every column
// chunk the query names, found from the catalog's file list and each file's footer.

/** Parallel range requests in flight. `no-store`: Chrome's HTTP cache holds one request per URL at a time. */
const PARALLEL = 64;
/** Two wanted ranges of a file closer than this are fetched as one request. */
const GAP = 16_384;
/**
 * What a byte no request fetched reads as, in blobs of 1, 2, 4 ... 2^24 bytes (32 MiB held in all):
 * 0xff is no valid thrift field, so DuckDB stops loudly on a page header, and a bloom filter of it
 * rules nothing out.
 */
const FILLER = Array.from({ length: 25 }, (_, i) => new Blob([new Uint8Array(1 << i).fill(0xff)]));

let flying = 0;
const queue: { readonly rank: number; readonly go: () => void }[] = [];
/** Bytes [from, to) of url, at most PARALLEL requests at once; a waiting request of lower rank goes first. */
async function range(url: string, from: number, to: number, rank = 0): Promise<Blob> {
  if (flying >= PARALLEL) await new Promise<void>((go) => queue.push({ rank, go }));
  flying++;
  try {
    // Three tries, as DuckDB's own HTTP reads retry.
    for (let attempt = 1; ; attempt++)
      try {
        const response = await fetch(url, {
          cache: "no-store",
          headers: { Range: `bytes=${String(from)}-${String(to - 1)}` },
        });
        const blob = await response.blob();
        if (response.status !== 206 || blob.size !== to - from)
          throw new Error(
            `${url} bytes ${String(from)}-${String(to)}: HTTP ${String(response.status)}, ${String(blob.size)} bytes`,
          );
        return blob;
      } catch (error: unknown) {
        if (attempt === 3) throw error;
      }
  } finally {
    flying--;
    const next = queue.reduce(
      (best, w, i) => ((queue[best]?.rank ?? Infinity) <= w.rank ? best : i),
      0,
    );
    queue.splice(next, 1)[0]?.go();
  }
}

interface Engine {
  readonly db: AsyncDuckDB;
  readonly conn: AsyncDuckDBConnection;
}
/** Instances `fetched` spreads its queries over: the first is the lake's; the others read only fetched files. */
const ENGINES = Math.max(1, Math.min(4, navigator.hardwareConcurrency - 1));
/** Every instance started, those with no query running, and the fetched queries whose bytes are here. */
const engines: Promise<Engine>[] = [];
const idle: Promise<Engine>[] = [];
const ready: { readonly rank: number; readonly run: (engine: Promise<Engine>) => Promise<void> }[] =
  [];

/** Gives each idle instance (starting one while fewer than ENGINES run) the waiting query of lowest rank. */
function dispatch(): void {
  while (ready.length > 0) {
    let engine = idle.pop();
    if (engine === undefined) {
      if (engines.length >= ENGINES) return;
      engine = engines.length === 0 ? open() : spawn();
      engines.push(engine);
    }
    const next = ready.reduce(
      (best, job, i) => ((ready[best]?.rank ?? Infinity) <= job.rank ? best : i),
      0,
    );
    const [job] = ready.splice(next, 1);
    const free = engine;
    void job?.run(free).finally(() => {
      idle.push(free);
      dispatch();
    });
  }
}

async function spawn(): Promise<Engine> {
  const db = new AsyncDuckDB(new VoidLogger(), new Worker(workerUrl));
  await db.instantiate(
    `https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@${PACKAGE_VERSION}/dist/duckdb-base.wasm`,
  );
  return { db, conn: await db.connect() };
}

let connection: Promise<Engine> | undefined;

function open(): Promise<Engine> {
  connection ??= (async () => {
    // The catalog whole, in one request while the engine starts (DuckDB alone reads it 256 KB at a
    // time, in turn); `no-cache` revalidates it, so a repeat visit gets a 304.
    const catalog = fetch(`${LAKE_URL}catalog.duckdb`, { cache: "no-cache" }).then((response) => {
      if (!response.ok) throw new Error(`catalog.duckdb: HTTP ${String(response.status)}`);
      return response.blob();
    });
    const { db, conn } = await spawn();
    // LOAD fetches one extension at a time; fetched all at once first, each LOAD reads the HTTP cache.
    const repository = `https://extensions.duckdb.org/${await db.getVersion()}/wasm_eh/`;
    await Promise.all(
      ["httpfs", "ducklake", "parquet", "json", "icu"].map((name) =>
        fetch(`${repository}${name}.duckdb_extension.wasm`)
          .then((response) => response.arrayBuffer())
          .catch(() => undefined),
      ),
    );
    await conn.query(
      `LOAD httpfs; LOAD ducklake; LOAD parquet; LOAD json; LOAD icu; SET TimeZone = 'UTC'`,
    );
    await db.registerFileHandle(
      "catalog.duckdb",
      await catalog,
      DuckDBDataProtocol.BROWSER_FILEREADER,
      true,
    );
    await conn.query(`ATTACH 'ducklake:catalog.duckdb' AS lake
      (READ_ONLY, DATA_PATH '${LAKE_URL}duckdata/', OVERRIDE_DATA_PATH true)`);
    return { db, conn };
  })();
  return connection;
}

export async function connect(): Promise<AsyncDuckDBConnection> {
  return (await open()).conn;
}

export async function query<T extends TypeMap>(sql: string): Promise<Row<T>[]> {
  const table = await (await connect()).query<T>(sql);
  return table.batches.flatMap((batch) => batch.toArray().map((row) => row.toJSON()));
}

/** A byte range of a data file that some query reads: a column chunk, a bloom filter or the footer. */
interface Piece {
  readonly from: number;
  readonly to: number;
}
/** A live data file of a table, with the file-level min and max of the pruning column (unbounded without one). */
interface DataFile {
  readonly url: string;
  readonly size: number;
  readonly footer: Piece;
  readonly min: number;
  readonly max: number;
}
/** A data file's column chunks and bloom filters by column, read from its footer. */
type Layout = ReadonlyMap<string, readonly Piece[]>;

/** Per table ("data.ffiec.hmda.loans"): its columns and, per pruning column, its live files. */
const tables = new Map<
  string,
  Promise<{ columns: readonly string[]; files: readonly DataFile[] }>
>();
/** Per file URL: its layout, the byte ranges fetched or in flight, and its registrations so far. */
const files = new Map<
  string,
  { layout?: Promise<Layout>; spans: (Piece & { blob: Promise<Blob> })[]; names: number }
>();

/**
 * The live files of lake.<schema>.<table> and its columns, from the catalog; `by` is the pruning
 * column. What a read of the files alone would get wrong is refused: a delete file, rows inlined in
 * the catalog, a file the catalog's statistics do not cover.
 */
function listing(schema: string, table: string, by: string | undefined) {
  const key = `${schema}.${table}.${by ?? ""}`;
  let entry = tables.get(key);
  if (entry === undefined) {
    entry = (async () => {
      const columns = await query<{ name: Utf8 }>(
        `select column_name as name from (describe lake.${schema}.${table})`,
      );
      const list = await query<{
        url: Utf8;
        size: Int64;
        footer: Int64;
        deletes: Bool;
        known: Bool;
        inlined: Bool;
        lo: Utf8;
        hi: Utf8;
      }>(`
select l.data_file as url, l.data_file_size_bytes::bigint as size, l.data_file_footer_size::bigint as footer,
  l.delete_file is not null as deletes, f.data_file_id is not null as known,
  exists (from __ducklake_metadata_lake.ducklake_inlined_data_tables i where i.table_id = f.table_id) as inlined,
  coalesce(s.min_value, '') as lo, coalesce(s.max_value, '') as hi
from ducklake_list_files('lake', '${table}', schema => '${schema}') l
left join __ducklake_metadata_lake.ducklake_data_file f
  on f.end_snapshot is null and ends_with(l.data_file, '/' || f.path)
left join __ducklake_metadata_lake.ducklake_column c
  on c.table_id = f.table_id and c.end_snapshot is null and c.parent_column is null and c.column_name = '${by ?? ""}'
left join __ducklake_metadata_lake.ducklake_file_column_stats s
  on s.data_file_id = f.data_file_id and s.column_id = c.column_id`);
      const name = `lake.${schema}.${table}`;
      if (new Set(list.map((f) => f.url)).size !== list.length)
        throw new Error(`${name}: the catalog lists a data file twice`);
      return {
        columns: columns.map((c) => c.name),
        files: list.map((f): DataFile => {
          if (f.deletes) throw new Error(`${f.url} has a delete file, which fetched reads skip`);
          if (!f.known) throw new Error(`${f.url} is not in the catalog's data files`);
          if (f.inlined) throw new Error(`${name} has inlined rows, which fetched reads skip`);
          if (by !== undefined && (f.lo === "" || f.hi === ""))
            throw new Error(`${f.url} has no ${by} statistics`);
          const size = Number(f.size);
          return {
            url: f.url,
            size,
            footer: { from: size - Number(f.footer) - 8, to: size },
            min: by === undefined ? -Infinity : Number(f.lo),
            max: by === undefined ? Infinity : Number(f.hi),
          };
        }),
      };
    })();
    tables.set(key, entry);
  }
  return entry;
}

/**
 * The spans `mine` of `file`, as one file under a new name; every other byte reads as 0xff.
 * Built only of whole blobs (Chrome copies a partial slice of an in-memory blob, so slicing would
 * hold a copy of every file per registration): the fetched spans, and filler of power-of-two sizes.
 */
async function register(
  file: DataFile,
  mine: readonly (Piece & { blob: Promise<Blob> })[],
  db: AsyncDuckDB,
): Promise<string> {
  const state = files.get(file.url);
  if (state === undefined) throw new Error(`${file.url} was never fetched`);
  const spans = await Promise.all(mine.map(async (s) => ({ from: s.from, blob: await s.blob })));
  const parts: Blob[] = [];
  const fill = (n: number) => {
    for (const [i, blob] of FILLER.entries()) {
      // The largest blob as often as it takes, the others where n has their bit.
      const times = i === FILLER.length - 1 ? Math.floor(n / blob.size) : (n >> i) & 1;
      for (let t = 0; t < times; t++) parts.push(blob);
    }
  };
  let at = 0;
  for (const { from, blob } of spans.toSorted((x, y) => x.from - y.from)) {
    fill(from - at);
    parts.push(blob);
    at = from + blob.size;
  }
  fill(file.size - at);
  const name = `fetched/${String(state.names++)}-${file.url.slice(file.url.lastIndexOf("/") + 1)}`;
  await db.registerFileHandle(name, new Blob(parts), DuckDBDataProtocol.BROWSER_FILEREADER, true);
  return name;
}

/** Fetches every piece of `file` in `want` no span covers yet, nearby pieces in one request; spans never overlap. */
function fetchPieces(file: DataFile, want: readonly Piece[], rank: number): void {
  const state = files.get(file.url) ?? { spans: [], names: 0 };
  files.set(file.url, state);
  const covered = (from: number, to: number) => state.spans.some((s) => s.from < to && from < s.to);
  const fresh: Piece[] = [];
  for (const piece of want.toSorted((a, b) => a.from - b.from)) {
    if (covered(piece.from, piece.to)) continue;
    const last = fresh.at(-1);
    if (last !== undefined && piece.from <= last.to + GAP && !covered(last.to, piece.from))
      fresh[fresh.length - 1] = { from: last.from, to: piece.to };
    else fresh.push(piece);
  }
  for (const span of fresh)
    state.spans.push({ ...span, blob: range(file.url, span.from, span.to, rank) });
}

/** A value of Thrift's compact protocol: a struct is a map from field id to value. */
type Thrift = number | boolean | Uint8Array | Thrift[] | ThriftStruct;
type ThriftStruct = Map<number, Thrift>;

/**
 * Where each column chunk and bloom filter of a parquet file lies, from its footer (the FileMetaData
 * and the 8-byte tail): row_groups (4) > columns (1) > meta_data (3) > path_in_schema (3),
 * total_compressed_size (7), data_page_offset (9), dictionary_page_offset (11),
 * bloom_filter_offset (14), bloom_filter_length (15).
 */
function layout(footer: Uint8Array): Layout {
  let at = 0;
  const byte = (): number => {
    const b = footer[at++];
    if (b === undefined) throw new Error("parquet footer ends early");
    return b;
  };
  const varint = (): number => {
    let n = 0;
    for (let shift = 1; ; shift *= 128) {
      const b = byte();
      n += (b & 0x7f) * shift;
      if (b < 0x80) return n;
    }
  };
  const zigzag = (): number => {
    const n = varint();
    return n % 2 === 0 ? n / 2 : -(n + 1) / 2;
  };
  const value = (type: number): Thrift => {
    switch (type) {
      case 1:
        return true;
      case 2:
        return false;
      case 3:
        return byte();
      case 4:
      case 5:
      case 6:
        return zigzag();
      case 7:
        at += 8;
        return 0;
      case 8: {
        const n = varint();
        at += n;
        return footer.subarray(at - n, at);
      }
      case 9:
      case 10: {
        const head = byte();
        const n = head >> 4 === 15 ? varint() : head >> 4;
        return Array.from({ length: n }, () =>
          (head & 15) === 1 || (head & 15) === 2 ? byte() === 1 : value(head & 15),
        );
      }
      case 11: {
        const n = varint();
        const kinds = n > 0 ? byte() : 0;
        return Array.from({ length: n * 2 }, (_, i) =>
          value(i % 2 === 0 ? kinds >> 4 : kinds & 15),
        );
      }
      case 12: {
        const struct: ThriftStruct = new Map();
        for (let id = 0, head = byte(); head !== 0; head = byte()) {
          id = head >> 4 === 0 ? zigzag() : id + (head >> 4);
          struct.set(id, value(head & 15));
        }
        return struct;
      }
      default:
        throw new Error(`parquet footer: thrift type ${String(type)}`);
    }
  };
  const struct = (v: Thrift | undefined): ThriftStruct =>
    v instanceof Map ? v : new Map<number, Thrift>();
  const list = (v: Thrift | undefined): Thrift[] => (Array.isArray(v) ? v : []);
  const int = (v: Thrift | undefined): number | undefined =>
    typeof v === "number" ? v : undefined;
  const out = new Map<string, Piece[]>();
  for (const group of list(struct(value(12)).get(4)))
    for (const chunk of list(struct(group).get(1))) {
      const meta = struct(struct(chunk).get(3));
      // A nested column's chunks, such as a list's "reasons.list.element", go under its own name.
      const [root] = list(meta.get(3));
      const column = root instanceof Uint8Array ? new TextDecoder().decode(root) : "";
      // As DuckDB reads it: the dictionary page if there is one (an offset of 0 means none).
      const dictionary = int(meta.get(11));
      const from = dictionary !== undefined && dictionary >= 4 ? dictionary : int(meta.get(9));
      const length = int(meta.get(7));
      if (from === undefined || length === undefined)
        throw new Error(`parquet footer: ${column} has no offsets`);
      const pieces = out.get(column) ?? [];
      out.set(column, pieces);
      pieces.push({ from, to: from + length });
      const bloom = int(meta.get(14));
      if (bloom !== undefined) pieces.push({ from: bloom, to: bloom + (int(meta.get(15)) ?? 0) });
    }
  return out;
}

/** Calls of `fetched` so far: an earlier call's requests go first (the page calls in reading order). */
let ranks = 0;

/**
 * Files of a table to read: those whose catalog statistics of column `by` span one of `values`. It
 * applies to every table the query names, so the query must filter each of them to those values.
 */
export interface Only {
  readonly by: string;
  readonly values: readonly number[];
}

/**
 * Runs `sql` after fetching, many requests at once, every column chunk it names of the live files of
 * the lake tables it names (only the files `only` keeps, if given), and reads them from memory. A
 * column counts as named when its name appears as a word in `sql`, so a query must spell out its
 * columns (no `*`); a chunk it did not name reads as 0xff and fails the query loudly. Results are
 * those of the same query on the attached tables: DuckDB's own parquet reader reads the catalog's
 * live files, and a table with delete files or inlined rows is refused.
 */
export async function fetched<T extends TypeMap>(sql: string, only?: Only): Promise<Row<T>[]> {
  const rank = ranks++;
  const references = [
    ...new Set([...sql.matchAll(/\blake\.([a-z_][\w.]*)\.([a-z_]\w*)\b/g)].map((m) => m[0])),
  ];
  const rewrites = await Promise.all(
    references.map(async (reference) => {
      const [, schema = "", table = ""] = /^lake\.(.+)\.([^.]+)$/.exec(reference) ?? [];
      const { columns, files: all } = await listing(schema, table, only?.by);
      const chosen =
        only === undefined
          ? all
          : all.filter((f) => only.values.some((v) => f.min <= v && v <= f.max));
      if (chosen.length === 0)
        throw new Error(`${reference} has no files for ${JSON.stringify(only)}`);
      const named = columns.filter((c) => new RegExp(`\\b${c}\\b`).test(sql));
      // Footers first (their sizes are in the catalog), read here, then the column chunks.
      for (const f of chosen)
        if (files.get(f.url)?.layout === undefined) {
          fetchPieces(f, [f.footer], rank);
          const state = files.get(f.url);
          const span = state?.spans.find((p) => p.from === f.footer.from);
          if (state === undefined || span === undefined) throw new Error(`${f.url}: no footer`);
          state.layout = span.blob.then(async (blob) =>
            layout(new Uint8Array(await blob.arrayBuffer())),
          );
        }
      const layouts = await Promise.all(
        chosen.map((f) => files.get(f.url)?.layout ?? Promise.reject(new Error(f.url))),
      );
      // A query waits for, and is handed, only the spans that hold its own pieces: another query's
      // columns of the same file (a join's loan_id) neither delay it nor reach it.
      const mine = chosen.map((f, i) => {
        const pieces = [f.footer, ...named.flatMap((c) => layouts[i]?.get(c) ?? [])];
        fetchPieces(f, pieces, rank);
        return (files.get(f.url)?.spans ?? []).filter((s) =>
          pieces.some((p) => s.from < p.to && p.from < s.to),
        );
      });
      await Promise.all(mine.flatMap((spans) => spans.map((s) => s.blob)));
      return { reference, chosen, mine };
    }),
  );
  // Every byte is here: the next instance to fall idle runs it, queries of lower rank first.
  return new Promise<Row<T>[]>((resolve, reject) => {
    ready.push({
      rank,
      run: async (engine) => {
        try {
          const { db, conn } = await engine;
          let rewritten = sql;
          for (const { reference, chosen, mine } of rewrites) {
            const names = await Promise.all(chosen.map((f, i) => register(f, mine[i] ?? [], db)));
            rewritten = rewritten.replaceAll(
              reference,
              `read_parquet([${names.map((n) => `'${n}'`).join(", ")}])`,
            );
          }
          const table = await conn.query<T>(rewritten);
          resolve(table.batches.flatMap((batch) => batch.toArray().map((row) => row.toJSON())));
        } catch (error: unknown) {
          reject(error instanceof Error ? error : new Error(String(error)));
        }
      },
    });
    dispatch();
  });
}
