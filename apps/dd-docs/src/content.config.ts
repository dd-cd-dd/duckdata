import { defineCollection } from "astro:content";
import { glob } from "astro/loaders";
import { DOCS_GLOB, docsDir, routeOf } from "./routes.ts";

// Every doc under docs/ (DOCS_GLOB). An entry's id is its route (the root README.md is "index", as
// an id cannot be empty).
export const collections = {
  docs: defineCollection({
    loader: glob({
      pattern: DOCS_GLOB,
      base: docsDir,
      generateId: ({ entry }) => routeOf(entry) || "index",
    }),
  }),
};
