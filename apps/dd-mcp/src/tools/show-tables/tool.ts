import { z } from "zod";
import { LakePath, once } from "../../catalog/path";
import { defineTool } from "../../tool";

export default defineTool({
  name: "show_tables",
  title: "Show the lake's tables",
  description:
    "List the lake's tables as a tree under each schema given, with every table's exact row count and comment.\n\n" +
    "Counts come from DuckLake's catalog, so no data is read. show_columns gives a table's columns.",
  input: z.strictObject({
    schemas: z
      .array(LakePath)
      .min(1)
      // The default before the transform, so the JSON Schema the agent reads still shows it.
      .default(["data"])
      .transform(once)
      .describe(
        "Schema paths, lake. optional: data, raw.bls, data.fred.series, raw.* (each raw source); lake lists every table",
      ),
  }),
  annotations: { readOnlyHint: true },
});
