import { defineCollection } from "astro:content";
import { glob } from "astro/loaders";
import { docsDir, routeOf } from "./routes.ts";

// Every .md under docs/ but the CLAUDE.md files, which instruct agents and are not docs. An entry's
// id is its route (the root README.md is "index", as an id cannot be empty).
export const collections = {
  docs: defineCollection({
    loader: glob({
      pattern: ["**/*.md", "!**/CLAUDE.md"],
      base: docsDir,
      generateId: ({ entry }) => routeOf(entry) || "index",
    }),
  }),
};
