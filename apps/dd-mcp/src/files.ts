// The files the site serves beside the view, made in Node: by the build (vite.config.ts), by
// `vp dev`, and by the test fixtures (src/test/), so a test reads the same bytes a browser would.

import { createHash } from "node:crypto";
import { createReadStream, createWriteStream } from "node:fs";
import { mkdir, readFile, rename, stat, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { pipeline } from "node:stream/promises";
import { fileURLToPath } from "node:url";
import { createGzip } from "node:zlib";
import { createDuckDB, NODE_RUNTIME, VoidLogger } from "@duckdb/duckdb-wasm/blocking";
import { z } from "zod";
import { docsPath } from "../../dd-docs/src/routes";
import { buildKb } from "./kb/build";
import { DUCKDB_EXTENSION_PATH, DUCKDB_EXTENSIONS, PATHS } from "./site";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const PACKAGE = join(ROOT, "node_modules/@duckdb/duckdb-wasm");
/** Where the gzipped engine and the downloaded extensions are kept between builds. */
const CACHE = join(ROOT, "node_modules/.cache/dd-mcp");

/** duckdb-wasm's engine as Node loads it: the file the site serves gzipped. */
export const ENGINE_WASM = join(PACKAGE, "dist/duckdb-base.wasm");

/**
 * The extensions' bytes, as first built with and tested. extensions.duckdb.org serves each
 * DuckDB version's extensions under one path that is republished in place, so a build checks
 * what it downloads (or kept) against these, and a different binary fails it rather than ships.
 * Updating one is a deliberate edit, after the tests pass on the new bytes.
 */
const EXTENSION_SHA256: Readonly<Record<(typeof DUCKDB_EXTENSIONS)[number], string>> = {
  httpfs: "925f97b32cfc434b83b190ff679b0836e2ff0d08e96b37620368109395267618",
  ducklake: "bff8bca7221a1666a5d68986a82d3aecb1d6a5aba012b57e4e8a1b991604eb7a",
  parquet: "d8dc437687baa417b55a2ed4d251f6c2fe92732cc7d8f7904845b63e7627ac7b",
  json: "0d4e36ac68c53809c27a4f1e7801142409b2735ad2f7cb7f8b09b8db8d558984",
  icu: "0e379b9d688f0df82192f15f9405f60861f478956ad0282ce831572695458308",
};

/**
 * The extensions, downloaded once and checked against their pins, as a directory DuckDB reads as
 * a repository (`<dir>/<version>/<platform>/<name>.duckdb_extension.wasm`). The engine's own
 * version must be the one DUCKDB_EXTENSION_PATH names, or every view would fail at start-up
 * loading extensions built for another DuckDB: so that is checked too, by starting the engine.
 */
export async function extensionRepository(): Promise<string> {
  const db = await createDuckDB(
    { base: { mainModule: ENGINE_WASM, mainWorker: "" } },
    new VoidLogger(),
    NODE_RUNTIME,
  );
  await db.instantiate(() => undefined);
  const version = db.getVersion();
  if (!DUCKDB_EXTENSION_PATH.startsWith(`${version}/`)) {
    throw new Error(
      `dd-mcp: duckdb-wasm runs DuckDB ${version}, but DUCKDB_EXTENSION_PATH (src/site.ts) is ${DUCKDB_EXTENSION_PATH}`,
    );
  }
  for (const name of DUCKDB_EXTENSIONS) {
    const path = `${DUCKDB_EXTENSION_PATH}/${name}.duckdb_extension.wasm`;
    const cached = join(CACHE, path);
    let bytes = await readFile(cached).catch(() => undefined);
    if (bytes === undefined) {
      const response = await fetch(`https://extensions.duckdb.org/${path}`);
      if (!response.ok) throw new Error(`dd-mcp: ${response.url} answered ${response.statusText}`);
      bytes = Buffer.from(await response.arrayBuffer());
      await mkdir(dirname(cached), { recursive: true });
      await writeFile(cached, bytes);
    }
    const sha256 = createHash("sha256").update(bytes).digest("hex");
    if (sha256 !== EXTENSION_SHA256[name]) {
      throw new Error(
        `dd-mcp: ${cached} has sha256 ${sha256}, not the pinned ${EXTENSION_SHA256[name]} (src/files.ts). Delete it to download it again, or pin the new bytes once tested.`,
      );
    }
  }
  return CACHE;
}

/**
 * Every file the site serves beside the view, by the path it is served at: the knowledge base
 * (docs.mallard.fish's markdown as the repo has it, and kb/index.json listing it: src/kb/build.ts),
 * and DuckDB under its package version (the engine gzipped, as it is over Pages' 25 MiB whole and
 * the view inflates it, and the extensions as DuckDB's own repository lays them out).
 */
export async function siteFiles(): Promise<Map<string, () => Promise<Uint8Array>>> {
  const files = new Map<string, () => Promise<Uint8Array>>();
  const kb = await buildKb(docsPath);
  for (const [path, bytes] of kb.files) {
    files.set(`${PATHS.kb}${path}`, () => Promise.resolve(bytes));
  }
  const index = new TextEncoder().encode(JSON.stringify(kb.index));
  files.set(`${PATHS.kb}index.json`, () => Promise.resolve(index));

  const { version } = z
    .object({ version: z.string() })
    .parse(JSON.parse(await readFile(join(PACKAGE, "package.json"), "utf8")));
  const duckdb = `${PATHS.duckdb}${version}/`;
  const engine = join(CACHE, version, "duckdb-base.wasm.gz");
  if (!(await stat(engine).catch(() => undefined))) {
    await mkdir(dirname(engine), { recursive: true });
    await pipeline(
      createReadStream(ENGINE_WASM),
      createGzip({ level: 9 }),
      createWriteStream(`${engine}.partial`),
    );
    await rename(`${engine}.partial`, engine);
  }
  files.set(`${duckdb}duckdb-base.wasm.gz`, () => readFile(engine));
  const repository = await extensionRepository();
  for (const name of DUCKDB_EXTENSIONS) {
    const path = `${DUCKDB_EXTENSION_PATH}/${name}.duckdb_extension.wasm`;
    files.set(`${duckdb}${path}`, () => readFile(join(repository, path)));
  }
  return files;
}
