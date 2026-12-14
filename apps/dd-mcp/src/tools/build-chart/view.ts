import { implementTool } from "../../view/tool";
import definition from "./tool";
import View from "./View.svelte";

// The machinery (chart.ts: the Svelte compiler, Tailwind, the links to LayerChart and d3) loads
// on the tool's first run, so no other tool's view fetches it.
export default implementTool(definition, {
  run: async (input, context) => (await import("./chart")).draw(input, context),
  View,
});
