import type { Float64, Utf8 } from "apache-arrow";
import { connect, query } from "../../../access";
import { loadDataFiles } from "../catalog";
import { within, type LakeNode } from "../hierarchy";

/** Footers read per table, evenly spaced over its files; a table with no more files is read in full. */
const SAMPLE_FILES = 8;
const FETCH_CONCURRENCY = 16;

export interface TableSample {
  /** The table's node id */
  readonly table: string;
  /** ≈ The table's bytes before compression: its files' bytes × the sampled files' ratio */
  readonly before: number;
  /** "ZSTD", or "SNAPPY, ZSTD" for a table that mixes them */
  readonly codecs: string;
  readonly sampled: number;
}

/** What compression did to a table, or to a dataset or the lake summed over its tables. */
export interface Bubble {
  readonly node: LakeNode;
  readonly bytes: number;
  /** ≈ Bytes before compression */
  readonly before: number;
  /** The share of those bytes compression took off */
  readonly saved: number;
  readonly codecs: string;
  /** How many files' footers were read */
  readonly sampled: number;
}

let loads = 0;

/**
 * Reads the footers of a few of each table's files. Each is one HTTP range request for a file's
 * tail; with the leading magic put back, that tail is a parquet file parquet_metadata() reads as if
 * it were the whole one.
 */
export async function loadSamples(
  onProgress: (done: number, total: number) => void,
): Promise<TableSample[]> {
  const files = await loadDataFiles();
  const load = `compression-${String(++loads)}`;
  const picks = [...new Set(files.map((f) => f.table))].flatMap((table) =>
    files
      .filter((f) => f.table === table)
      .filter((_, i, held) => (i * SAMPLE_FILES) % held.length < SAMPLE_FILES)
      .map((f) => ({ ...f, name: `${load}/${table}/${String(f.id)}.parquet` })),
  );
  const names = picks.map((p) => p.name);
  const db = (await connect()).bindings;
  const queue = picks.values(); // shared, so each worker takes the next file
  let done = 0;
  await Promise.all(
    Array.from({ length: FETCH_CONCURRENCY }, async () => {
      for (const { name, url, bytes, footer } of queue) {
        const response = await fetch(url, {
          headers: { Range: `bytes=${String(bytes - footer - 8)}-${String(bytes - 1)}` },
        });
        if (response.status !== 206) throw new Error(`${url}: HTTP ${String(response.status)}`);
        const file = await new Blob(["PAR1", await response.blob()]).arrayBuffer();
        await db.registerFileBuffer(name, new Uint8Array(file));
        onProgress(++done, picks.length);
      }
    }),
  );
  const samples = await query<{ table: Utf8; ratio: Float64; codecs: Utf8; sampled: Float64 }>(
    `select
  split_part(file_name, '/', 2) as "table",
  sum(total_uncompressed_size) / sum(total_compressed_size) as ratio,
  string_agg(distinct compression, ', ') as codecs,
  count(distinct file_name)::double as sampled
from parquet_metadata(['${names.join("', '")}'])
group by all`,
  );
  await db.dropFiles(names);
  return samples.map(({ table, ratio, codecs, sampled }) => {
    const bytes = files.reduce((sum, f) => sum + (f.table === table ? f.bytes : 0), 0);
    return { table, before: bytes * ratio, codecs, sampled };
  });
}

export function bubbleOf(node: LakeNode, samples: readonly TableSample[]): Bubble {
  const held = samples.filter((s) => within(s.table, node.id));
  const { bytes } = node.totals;
  const before = held.reduce((sum, s) => sum + s.before, 0);
  return {
    node,
    bytes,
    before,
    saved: 1 - bytes / before,
    codecs: [...new Set(held.flatMap((s) => s.codecs.split(", ")))].join(", "),
    sampled: held.reduce((sum, s) => sum + s.sampled, 0),
  };
}
