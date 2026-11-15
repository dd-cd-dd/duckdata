// The UI's read side of OPFS. Only the worker writes; the UI reads a run's manifest on every poll
// and, once the manifest says done, one page of the stored Arrow IPC stream at a time. Every
// outcome is a variant, so the caller decides what a missing or half-replaced file means for the
// run.

import { type RecordBatch, RecordBatchReader, Table, type TypeMap } from "apache-arrow";
import * as v from "valibot";
import {
  arrowsFileName,
  type DoneManifest,
  errorText,
  manifestFileName,
  QUERIES_PATH,
  type RunManifest,
  RunManifestSchema,
} from "./shared/protocol";

export type ManifestRead =
  | { kind: "ok"; m: RunManifest }
  /** NotFoundError: the run is gone, or the worker's atomic replace was caught mid-swap. */
  | { kind: "removed" }
  /** NotReadableError: a heartbeat replaced the file while it was being read. */
  | { kind: "busy" }
  /** The file is there but is not this run's manifest. */
  | { kind: "invalid"; detail: string }
  /** Browser storage itself failed. */
  | { kind: "unreadable"; detail: string };

/** A page's rows: rows [skip, skip + count) of `table`, see rowsFromStream. */
export interface PageRows {
  table: Table<TypeMap>;
  skip: number;
}

export type PageRead =
  | ({ kind: "ok" } & PageRows)
  | { kind: "removed" }
  | { kind: "incomplete"; size: number }
  | { kind: "invalid"; detail: string };

let rootHandle: { kind: "none" } | { kind: "some"; root: Promise<FileSystemDirectoryHandle> } = {
  kind: "none",
};

/** The key directory, /lake-console/v2/queries/<key>/, walked from the cached OPFS root. */
async function keyDir(key: string): Promise<FileSystemDirectoryHandle> {
  if (rootHandle.kind === "none") {
    rootHandle = { kind: "some", root: navigator.storage.getDirectory() };
  }
  let dir = await rootHandle.root;
  for (const name of [...QUERIES_PATH, key]) {
    dir = await dir.getDirectoryHandle(name);
  }
  return dir;
}

const domError = (e: unknown, name: string): boolean =>
  e instanceof DOMException && e.name === name;

/** Read and validate one run's manifest. It must name the key and run it was read from. */
export async function readManifest(key: string, runId: string): Promise<ManifestRead> {
  let text: string;
  try {
    const file = await (await (await keyDir(key)).getFileHandle(manifestFileName(runId))).getFile();
    text = await file.text();
  } catch (e) {
    return domError(e, "NotFoundError")
      ? { kind: "removed" }
      : domError(e, "NotReadableError")
        ? { kind: "busy" }
        : { kind: "unreadable", detail: errorText(e) };
  }
  let raw: unknown;
  try {
    raw = JSON.parse(text);
  } catch (e) {
    return { kind: "invalid", detail: errorText(e) };
  }
  const parsed = v.safeParse(RunManifestSchema, raw);
  if (!parsed.success) {
    return { kind: "invalid", detail: v.summarize(parsed.issues) };
  }
  const m = parsed.output;
  return m.key === key && m.runId === runId
    ? { kind: "ok", m }
    : { kind: "invalid", detail: `it names key ${m.key}, run ${m.runId}` };
}

/**
 * Rows [first, first + count) of a done run's stored result, read by streaming the file: whole
 * record batches before `first` are skipped, the rows needed are taken, and reading stops there.
 * Only one page and the batch being read are ever in memory, never the whole result. The file is
 * trusted only if its size is bytesStored.
 */
export async function readPage(m: DoneManifest, first: number, count: number): Promise<PageRead> {
  let file: File;
  try {
    file = await (await (await keyDir(m.key)).getFileHandle(arrowsFileName(m.runId))).getFile();
  } catch (e) {
    return readFailure(e);
  }
  if (file.size !== m.bytesStored) {
    return { kind: "incomplete", size: file.size };
  }
  try {
    return { kind: "ok", ...(await rowsFromStream(file.stream(), first, count)) };
  } catch (e) {
    return readFailure(e);
  }
}

/** NotFoundError or NotReadableError: the file was removed, before or while it was read. */
function readFailure(e: unknown): Extract<PageRead, { kind: "removed" | "invalid" }> {
  return domError(e, "NotFoundError") || domError(e, "NotReadableError")
    ? { kind: "removed" }
    : { kind: "invalid", detail: errorText(e) };
}

/** Batches read between two yields to the event loop while a page read skips ahead. */
const SKIP_YIELD = 16;

/**
 * Rows [first, first + count) of an Arrow IPC stream: the whole record batches that hold them, as
 * a table with the stream's schema, and `skip`, the number of rows before `first` in that table.
 * Batches are read in order and the stream is cancelled as soon as the last row needed has been
 * read. Batches are never sliced: apache-arrow's slice moves both the buffers and the offset, and
 * mis-strides MONTH_DAY_NANO intervals, so formatCell reads unsliced chunks only. Every
 * SKIP_YIELD batches skipped the read yields a macrotask, so the UI clock and paint keep running
 * through a long skip.
 */
export async function rowsFromStream(
  stream: ReadableStream<Uint8Array>,
  first: number,
  count: number,
): Promise<PageRows> {
  const reader = await (await RecordBatchReader.from<TypeMap>(stream)).open();
  // Taken now: returning the reader resets it, and that clears its schema.
  const schema = reader.schema;
  const end = first + count;
  const batches: RecordBatch<TypeMap>[] = [];
  let seen = 0;
  let skip = 0;
  let read = 0;
  // Leaving the loop early (break or throw) returns the reader, which cancels the stream.
  for await (const batch of reader) {
    const start = seen;
    seen += batch.numRows;
    if (seen > first && batch.numRows > 0) {
      if (batches.length === 0) {
        skip = first - start;
      }
      batches.push(batch);
    }
    if (seen >= end) {
      break;
    }
    read += 1;
    if (read % SKIP_YIELD === 0) {
      await new Promise<void>((resolve) => {
        setTimeout(resolve, 0);
      });
    }
  }
  return { table: new Table(schema, batches), skip };
}
