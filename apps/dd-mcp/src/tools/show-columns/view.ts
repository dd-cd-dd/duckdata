import { implementTool } from "../../view/tool";
import { listingText, readListing } from "./columns";
import definition from "./tool";
import View from "./View.svelte";

// Three catalog reads (DuckDB's keywords, the lake's schemas and tables, the chosen tables'
// columns) and the shown tables' count(*), which DuckLake answers from its catalog; no scan. The
// View draws every table selected; the text holds what fits in an answer. A call that selects no
// table at all fails, with what is there instead.
export default implementTool(definition, {
  run: async (input, { lake, signal, progress }) => {
    const listing = await readListing(lake, input, { signal, progress });
    if (listing.selected === 0) throw new Error(listing.unmatched.join("\n"));
    const { text, fit } = listingText(listing, input.columns);
    return { text, shown: { listing, fit } };
  },
  View,
});
