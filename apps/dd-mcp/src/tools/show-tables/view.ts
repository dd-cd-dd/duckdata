import { countRows, missed, readCatalog } from "../../catalog/catalog";
import { implementTool } from "../../view/tool";
import definition from "./tool";
import { catalogTree, drawTrees, pickSchemas } from "./tree";
import View from "./View.svelte";

// One read of the whole catalog (24 schemas and 111 tables, 2026-12-13), which is what lets a
// path that picks nothing be answered with what is there; then each picked table's count(*),
// which DuckLake answers from its catalog.
export default implementTool(definition, {
  run: async ({ schemas }, { lake, signal, progress }) => {
    const catalog = await readCatalog(lake, { signal });
    const { picked, unpicked } = pickSchemas(catalogTree(catalog.schemas, catalog.quoted), schemas);
    const notes = unpicked.map((path) => missed(catalog, path, "schema"));
    if (picked.length === 0) throw new Error(notes.join("\n"));
    const within = (names: readonly string[]): boolean =>
      picked.some(({ path }) => path.every((n, i) => names[i] === n));
    const counts = await countRows(
      lake,
      catalog.tables.filter(({ names }) => within(names)),
      { signal, progress },
    );
    const rows = catalog.schemas
      .filter(({ path }) => within(path))
      .map(({ path, tables }) => ({
        path,
        tables: tables.map(({ oid, name, comment }) => {
          const counted = counts.get(oid);
          if (counted === undefined)
            throw new Error(`lake.${[...path, name].join(".")} was not counted`);
          return { name, comment, rows: counted };
        }),
      }));
    const trees = picked.map(({ path }) => catalogTree(rows, catalog.quoted, path));
    return { text: drawTrees(trees, notes, catalog.quoted), shown: { trees, missed: notes } };
  },
  View,
});
