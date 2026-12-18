// declarations(): tools as TypeScript, for code that calls them to be written against
// (definitions.ts prints API_DECLARATIONS with it, which execute's description holds: the `tools`
// that execute's and build_chart's code are given). One `declare const tools`, a method per tool
// with its arguments and answer typed and each doc comment its schema's description, and the
// named recursive types (Cell, LakeSchema) once beside it.
// Printed from the tools' JSON Schemas, which are printed from the same zod schemas that check
// every call and answer, so it cannot drift from them. It prints only what those schemas use and
// throws on anything else, so a new kind of schema fails the tests rather than printing wrong.
// Imports no definitions, so definitions.ts can import it; no DOM: the tests read it in Node.

import { z } from "zod";

/** A schema's JSON Schema as a call's arguments (`input`) or its answer (`output`) reads. */
export const jsonSchema = (
  schema: z.ZodType,
  io: "input" | "output",
): z.core.JSONSchema.JSONSchema =>
  z.toJSONSchema(schema, {
    io,
    // zod writes z.int()'s safe-integer bounds into the schema, which no value reaches.
    override: ({ jsonSchema: written }) => {
      if (written.maximum === Number.MAX_SAFE_INTEGER) delete written.maximum;
      if (written.minimum === Number.MIN_SAFE_INTEGER) delete written.minimum;
    },
  });

type Schema = z.core.JSONSchema.JSONSchema;
/** A schema, or true (anything) or false (nothing). */
type Part = z.core.JSONSchema._JSONSchema;

/** Keywords that would change a type this printer does not print. */
const UNPRINTED = ["allOf", "not", "if", "patternProperties", "$dynamicRef"] as const;

/** `text` as a doc comment at `indent`, or nothing. */
const doc = (text: string, indent: string): string[] => {
  const lines = text === "" ? [] : text.replaceAll("*/", "*\\/").split("\n");
  if (lines.length < 2) return lines.map((line) => `${indent}/** ${line} */`);
  return [`${indent}/**`, ...lines.map((line) => `${indent} * ${line}`.trimEnd()), `${indent} */`];
};

/** A property's doc: its description, and its default when it has one. */
const about = (node: Part): string =>
  typeof node === "boolean"
    ? ""
    : [
        node.description ?? "",
        ...(node.default === undefined ? [] : [`@default ${JSON.stringify(node.default)}`]),
      ]
        .filter((line) => line !== "")
        .join("\n");

/**
 * Prints schemas as types, all from `root` (one tool's arguments or answer); each $defs entry it
 * names is printed into `named`, once, as `type Name = …`.
 */
function printer(root: Schema, named: Map<string, string>): (node: Part, indent: string) => string {
  const print = (node: Part, indent: string): string => {
    if (node === true) return "unknown";
    if (node === false) return "never";
    for (const keyword of UNPRINTED) {
      if (keyword in node) throw new Error(`declarations.ts does not print ${keyword}`);
    }
    if (node.$ref !== undefined) {
      const name = /^#\/\$defs\/([A-Z]\w*)$/.exec(node.$ref)?.[1];
      const def = name === undefined ? undefined : root.$defs?.[name];
      if (name === undefined || def === undefined) {
        throw new Error(`${node.$ref} names no schema: give it .meta({ id })`);
      }
      if (!named.has(name)) {
        named.set(name, "");
        named.set(
          name,
          [...doc(def.description ?? "", ""), `type ${name} = ${print(def, "")};`].join("\n"),
        );
      }
      return name;
    }
    const union = node.anyOf ?? node.oneOf;
    if (union !== undefined) return union.map((option) => print(option, indent)).join(" | ");
    if (node.const !== undefined) return JSON.stringify(node.const);
    if (node.enum !== undefined) return node.enum.map((value) => JSON.stringify(value)).join(" | ");
    const types = node.type === undefined ? [] : [node.type].flat();
    if (types.length === 0) return "unknown";
    return types
      .map((type): string => {
        switch (type) {
          case "string":
          case "boolean":
          case "null":
          case "number":
            return type;
          case "integer":
            return "number";
          case "array": {
            if (node.prefixItems !== undefined) {
              return `[${node.prefixItems.map((item) => print(item, indent)).join(", ")}]`;
            }
            const { items = true } = node;
            if (Array.isArray(items)) throw new Error("declarations.ts prints no items array");
            const item = print(items, indent);
            const union =
              typeof items !== "boolean" &&
              (items.anyOf ?? items.oneOf ?? items.enum ?? [items.type].flat()).length > 1;
            return union ? `(${item})[]` : `${item}[]`;
          }
          case "object": {
            const required = new Set(node.required);
            const inner = `${indent}  `;
            const properties = Object.entries(node.properties ?? {}).flatMap(([key, value]) => [
              ...doc(about(value), inner),
              `${inner}${/^[A-Za-z_$][\w$]*$/.test(key) ? key : JSON.stringify(key)}${required.has(key) ? "" : "?"}: ${print(value, inner)};`,
            ]);
            // An index signature, not Record<…>: a type alias may refer to itself only inside one.
            const { additionalProperties: rest = false } = node;
            if (properties.length === 0) {
              return rest === false
                ? "Record<string, never>"
                : `{ [key: string]: ${print(rest, indent)} }`;
            }
            const index = rest === false ? [] : [`${inner}[key: string]: ${print(rest, inner)};`];
            return ["{", ...properties, ...index, `${indent}}`].join("\n");
          }
        }
      })
      .join(" | ");
  };
  return print;
}

/** Each tool as a method of `tools`, with the named types they use printed before it. */
export function declarations(
  definitions: Readonly<
    Record<
      string,
      { readonly title: string; readonly input: z.ZodType; readonly output: z.ZodType }
    >
  >,
): string {
  const named = new Map<string, string>();
  const methods = Object.entries(definitions).flatMap(([name, { title, input, output }]) => {
    const [args, answer] = [jsonSchema(input, "input"), jsonSchema(output, "output")];
    // One object of arguments, which may be left out when every key may.
    const optional = (args.required ?? []).length === 0 ? "?" : "";
    const signature = `  ${name}(args${optional}: ${printer(args, named)(args, "  ")}): Promise<${printer(answer, named)(answer, "  ")}>;`;
    return [...doc(`${title}.\n@returns ${answer.description ?? ""}`, "  "), signature];
  });
  return [
    ...named.values(),
    ...doc(
      "The duckdata sidebar's tools as functions. Each checks its arguments as the tool does, and resolves with the tool's answer as data, or rejects with an Error whose message is the text the tool would answer.",
      "",
    ),
    "declare const tools: {",
    ...methods,
    "};",
    "",
  ].join("\n");
}
