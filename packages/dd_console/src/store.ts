// The UI's read side of OPFS. Only the worker writes; the UI reads a run's manifest on every poll
// and, once the manifest says done, the stored Arrow IPC stream. Every outcome is a variant, so
// the caller decides what a missing or half-replaced file means for the run.

import { type Table, tableFromIPC, type TypeMap } from "apache-arrow";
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

export type ArrowsRead =
  | { kind: "ok"; table: Table<TypeMap> }
  | { kind: "removed" }
  | { kind: "incomplete"; size: number }
  | { kind: "invalid"; detail: string };

let rootHandle: { kind: "none" } | { kind: "some"; root: Promise<FileSystemDirectoryHandle> } = {
  kind: "none",
};

/** The key directory, /lake-console/v1/queries/<key>/, walked from the cached OPFS root. */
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

/** Read a done run's stored result. The file is trusted only if its size is bytesStored. */
export async function readArrows(m: DoneManifest): Promise<ArrowsRead> {
  let bytes: Uint8Array;
  try {
    const file = await (
      await (await keyDir(m.key)).getFileHandle(arrowsFileName(m.runId))
    ).getFile();
    if (file.size !== m.bytesStored) {
      return { kind: "incomplete", size: file.size };
    }
    bytes = new Uint8Array(await file.arrayBuffer());
  } catch (e) {
    return domError(e, "NotFoundError") || domError(e, "NotReadableError")
      ? { kind: "removed" }
      : { kind: "invalid", detail: errorText(e) };
  }
  try {
    return { kind: "ok", table: tableFromIPC<TypeMap>(bytes) };
  } catch (e) {
    return { kind: "invalid", detail: errorText(e) };
  }
}
