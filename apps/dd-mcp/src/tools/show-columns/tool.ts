import { z } from "zod";
import { ColumnGlob, LakePath, once } from "../../catalog/path";
import { defineTool } from "../../tool";

export default defineTool({
  name: "show_columns",
  title: "Show the lake's columns",
  description:
    "List the columns of lake tables, or of every table under a schema: each column's type, NOT NULL and comment, and each table's exact row count and comment.",
  input: z.strictObject({
    tables: z
      .array(LakePath)
      .min(1)
      .transform(once)
      .describe(
        'Table or schema paths, lake. optional: lake.data.bls.ces.annual, data.bls.ces (every table under it), data.**.*_annual. * matches within one name, ** any number of names; SQL\'s "quotes" keep a name as written',
      ),
    columns: z
      .array(ColumnGlob)
      .min(1)
      // The default before the transform, so the JSON Schema the agent reads still shows it.
      .default(["*"])
      .transform(once)
      .describe("Column-name globs, such as *_fips; a table with no matching column is left out"),
  }),
  annotations: { readOnlyHint: true },
});
