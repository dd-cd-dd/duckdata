// What a tool is to the agent: its name, what it says it does and the arguments it takes. Each
// src/tools/<slug>/tool.ts default-exports one, made by defineTool. The server lists it
// (src/server/mcp.ts) and the view offers it as an app tool (src/view/main.ts), both through
// inputSchemaOf, so the two cannot drift apart. Nothing here may import the DOM or Svelte: the
// function is built from these.

import { z } from "zod";

/**
 * A tool's arguments: a z.strictObject, so a key the tool does not take (a misspelt `schema`, a
 * `format` it has no use for) is refused by name rather than dropped, which would answer a
 * different question without a word.
 */
export type ToolInput = z.ZodObject<z.core.$ZodLooseShape, z.core.$strict>;

export interface ToolDefinition<Input extends ToolInput = ToolInput> {
  /** What the agent calls: lowercase letters, digits and `_`, unique across the tools. */
  readonly name: string;
  /** What an approval prompt names. */
  readonly title: string;
  /**
   * The first line must stand alone: Claude lists a view's tools by name and that line, up to
   * 200 characters, and reads the rest only when it looks the tool up.
   */
  readonly description: string;
  /** The arguments: the source of the JSON Schema the agent sees, and what checks a call. */
  readonly input: Input;
  readonly annotations: { readonly readOnlyHint: boolean };
}

export const defineTool = <Input extends ToolInput>(
  definition: ToolDefinition<Input>,
): ToolDefinition<Input> => definition;

/**
 * The JSON Schema the agent reads, the same in the server's list and the view's. zod writes
 * `z.int()`'s safe-integer bounds into it, which no argument will reach and every listing would
 * carry, so they are left out; a bound a field sets itself (`min(0)`) stays.
 */
export const inputSchemaOf = (input: z.ZodObject) =>
  z.toJSONSchema(input, {
    io: "input",
    override: ({ jsonSchema }) => {
      if (jsonSchema.maximum === Number.MAX_SAFE_INTEGER) delete jsonSchema.maximum;
      if (jsonSchema.minimum === Number.MIN_SAFE_INTEGER) delete jsonSchema.minimum;
    },
  });

/**
 * What a tool definition must be beyond its type. The function checks every one as it starts, and
 * the build starts it once, so a bad one fails the build.
 */
export const ToolDefinitionShape = z.object({
  name: z.string().regex(/^[a-z][a-z0-9_]{0,63}$/),
  title: z.string().min(1),
  description: z
    .string()
    .min(1)
    .refine((text) => (text.split("\n")[0] ?? "").length <= 200, {
      error: "the first line of a description is at most 200 characters",
    }),
  input: z
    .instanceof(z.ZodObject)
    .refine((input) => inputSchemaOf(input).additionalProperties === false, {
      error: "a tool's input is a z.strictObject, so a key it does not take is refused by name",
    }),
  annotations: z.object({ readOnlyHint: z.boolean() }),
});
