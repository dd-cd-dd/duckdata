import type { Float64, Utf8 } from "apache-arrow";
import { connect, query } from "../../../access";
import { loadDataFiles, type DataFile } from "../catalog";
import type { Lake, TableNode } from "../hierarchy";

/**
 * Footers read per table, evenly spaced by data_file_id; a table with this many files or fewer is
 * read in full. Tables of LARGE_TABLE_BYTES or more on disk read SAMPLE_FILES_LARGE. Checked
 * against all 3,741 footers: 583 footers put every table within 0.9% and every dataset within
 * 0.34% of the all-footer ratio, and each rounds to the same one decimal (raw.bls.qcew 2.4×).
 */
export const SAMPLE_FILES_PER_TABLE = 8;
export const SAMPLE_FILES_LARGE = 32;
export const LARGE_TABLE_BYTES = 1e9;
const FETCH_CONCURRENCY = 16;
const PAR1 = new Uint8Array([0x50, 0x41, 0x52, 0x31]);

export interface TableCompression {
  readonly node: TableNode;
  /** Σ total_compressed_size over the sampled files' column chunks: page bytes after Snappy. */
  readonly compressed: number;
  /** Σ total_uncompressed_size over the same chunks: encoded page bytes before Snappy. */
  readonly uncompressed: number;
  readonly sampledFiles: number;
}

export interface FooterSample {
  readonly tables: readonly TableCompression[];
  /** Tables with data files but no column chunk bytes in their sampled footers. */
  readonly skipped: number;
  readonly filesRead: number;
  readonly totalFiles: number;
  readonly footerBytes: number;
}

/** `k` of a table's files, evenly spaced over its files in id order; all of them when n ≤ k. */
function pick(files: readonly DataFile[], bytes: number): DataFile[] {
  const k = bytes >= LARGE_TABLE_BYTES ? SAMPLE_FILES_LARGE : SAMPLE_FILES_PER_TABLE;
  const n = files.length;
  return files.toSorted((a, b) => a.id - b.id).filter((_, i) => (i * k) % n < k);
}

/** The file's last `length` bytes, by one HTTP Range GET that must come back as exactly that. */
async function tail(url: string, size: number, length: number, signal: AbortSignal) {
  const response = await fetch(url, {
    headers: { Range: `bytes=${String(size - length)}-${String(size - 1)}` },
    signal,
  });
  const bytes = new Uint8Array(await response.arrayBuffer());
  if (response.status !== 206 || bytes.length !== length)
    throw new Error(
      `${url}: expected a ${String(length)} byte range, got HTTP ${String(response.status)} with ${String(bytes.length)} bytes`,
    );
  if (!PAR1.every((byte, i) => bytes[length - 4 + i] === byte))
    throw new Error(`${url}: the file does not end in the parquet magic`);
  return bytes;
}

let loads = 0;

/**
 * Reads the footers of a few evenly spaced files per table (see `pick`) from the catalog's file
 * list. Each footer is one HTTP Range GET of the file's tail (footer, its length and the trailing
 * magic); prefixed with the leading magic, that tail is a parquet file duckdb's parquet_metadata()
 * reads as if it were the whole one. A file whose footer size the catalog does not record costs one
 * more GET, for its last 8 bytes, which hold that size.
 */
export async function loadFooterSample(
  lake: Lake,
  onProgress: (done: number, total: number) => void,
): Promise<FooterSample> {
  const files = await loadDataFiles();
  const byTable = new Map<string, DataFile[]>();
  for (const f of files) {
    const id = `${f.schema}.${f.table}`;
    byTable.set(id, (byTable.get(id) ?? []).concat(f));
  }
  const stored = lake.tables.filter((t) => t.table.files > 0);
  const picks = stored.flatMap((node) =>
    pick(byTable.get(node.id) ?? [], node.totals.bytes).map((file) => ({ node, file })),
  );

  const db = (await connect()).bindings;
  const load = ++loads;
  const name = (id: number) => `compression-${String(load)}-${String(id)}.parquet`;
  const registered: string[] = [];
  // The first failure aborts the other workers' fetches; every worker has settled (and registered
  // whatever it registered) before the finally block drops the files.
  const abort = new AbortController();
  let failure: Error | undefined;
  let next = 0;
  let done = 0;
  let footerBytes = 0;
  onProgress(done, picks.length);
  try {
    await Promise.all(
      Array.from({ length: FETCH_CONCURRENCY }, async () => {
        try {
          for (let p = picks[next++]; p && !abort.signal.aborted; p = picks[next++]) {
            const { url, bytes, footer: recorded, id } = p.file;
            const footer =
              recorded > 0
                ? recorded
                : new DataView((await tail(url, bytes, 8, abort.signal)).buffer).getUint32(0, true);
            const end = await tail(url, bytes, footer + 8, abort.signal);
            const file = new Uint8Array(end.length + PAR1.length);
            file.set(PAR1);
            file.set(end, PAR1.length);
            await db.registerFileBuffer(name(id), file);
            registered.push(name(id));
            footerBytes += footer;
            onProgress(++done, picks.length);
          }
        } catch (error) {
          if (abort.signal.aborted) return;
          failure = error instanceof Error ? error : new Error(String(error));
          abort.abort();
        }
      }),
    );
    if (failure) throw failure;
    const sums =
      picks.length === 0
        ? []
        : await query<{ name: Utf8; compressed: Float64; uncompressed: Float64 }>(
            `select file_name as name, sum(total_compressed_size)::double as compressed, sum(total_uncompressed_size)::double as uncompressed
from parquet_metadata([${picks.map((p) => `'${name(p.file.id)}'`).join(", ")}])
group by file_name`,
          );
    const byName = new Map(sums.map((sum) => [sum.name, sum]));
    const measured = new Map<TableNode, TableCompression>();
    for (const { node, file } of picks) {
      const sum = byName.get(name(file.id));
      if (!sum) throw new Error(`${file.url}: parquet_metadata() returned no column chunks`);
      const acc = measured.get(node) ?? { node, compressed: 0, uncompressed: 0, sampledFiles: 0 };
      measured.set(node, {
        node,
        compressed: acc.compressed + sum.compressed,
        uncompressed: acc.uncompressed + sum.uncompressed,
        sampledFiles: acc.sampledFiles + 1,
      });
    }
    const tables = [...measured.values()].filter((t) => t.compressed > 0);
    return {
      tables,
      skipped: stored.length - tables.length,
      filesRead: picks.length,
      totalFiles: lake.root.totals.files,
      footerBytes,
    };
  } finally {
    await db.dropFiles(registered);
  }
}
