// Every tool, found by directory: src/tools/<slug>/view.ts. Adding a tool is adding a directory.

import { z } from "zod";
import { inputSchemaOf } from "../tool";
import { ViewTool } from "./tool";

const modules = import.meta.glob("../tools/*/view.ts", { eager: true, import: "default" });

export const tools: readonly ViewTool[] = Object.entries(modules)
  .map(([path, tool]) => {
    if (!(tool instanceof ViewTool)) {
      throw new Error(`${path} must default-export implementTool(definition, { run, View })`);
    }
    return tool;
  })
  .sort((a, b) => a.definition.name.localeCompare(b.definition.name));

/** An object's JSON Schema as plain JSON, which is what an app tool's listing takes. */
const InputSchema = z.looseObject({
  type: z.literal("object"),
  properties: z.record(z.string(), z.json()).optional(),
  required: z.array(z.string()).optional(),
});

/** Every tool as the view lists it to the host: the JSON Schema the server lists, too. */
export const appTools = tools.map(({ definition }) => ({
  name: definition.name,
  title: definition.title,
  description: definition.description,
  inputSchema: InputSchema.parse(inputSchemaOf(definition.input)),
  annotations: definition.annotations,
}));
