import { z } from "zod";
import { SaveName, SqlOrFile } from "../../data/protocol";
import { defineTool } from "../../tool";

export default defineTool({
  name: "run_sql",
  title: "Run SQL on the lake",
  description:
    "Run DuckDB SQL on the lake in the user's browser: returns every row as a markdown table, or saves the rows as a file with save_as.\n\n" +
    "The lake is attached read-only as `lake` (from lake.data.bls.ces.annual), and a saved file is read by its name (from 'name.parquet'). DuckDB 2.0 in UTC, with parquet, json and icu; nothing outside the lake and the saved files can be read. Tables you create last only in the view that made them: keep rows for later calls with save_as. A result longer than one answer is saved as a file, and the answer says how to page through it. Column types are as the result carries them (an ENUM or UUID is VARCHAR); show_columns gives the catalog's.",
  // Strict, so an argument it does not take (a `limit`, a `format`) is refused with its name
  // rather than ignored: LIMIT belongs in the SQL, and the format is save_as's extension.
  input: z.strictObject({
    sql: SqlOrFile.describe(
      "DuckDB SQL; statements run in order, and the last one's rows are the answer. A saved file's bare name (result-ab12.parquet) reads all of it",
    ),
    save_as: SaveName.optional().describe(
      "Save the rows as this file instead of returning them: .parquet, .csv, or .json (newline-delimited). The answer then summarises the file, with its first rows",
    ),
    stop: SaveName.optional().describe(
      "A file an earlier run_sql left still being saved: that work is given up, and the file not written, before sql runs (select 1 if there is nothing else to run)",
    ),
  }),
  // save_as writes only into this conversation's own browser storage, which the tools themselves
  // fill and nothing else reads (README.md, "One origin"), so the tool reads the lake and changes
  // nothing of the user's.
  annotations: { readOnlyHint: true },
});
