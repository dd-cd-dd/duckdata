// ls_docs against the real index (https://mcp.mallard.fish/kb/index.json): what the model reads
// for the listings it is told to make, and that a miss says what is there instead.

import { expect, test } from "vite-plus/test";
import { DEFINITIONS } from "./definitions";
import ls from "./tools/ls_docs";

/** What the model reads, as calls.svelte.ts answers it (a thrown error is an error result). */
const listing = async (args: unknown): Promise<{ text: string; isError: boolean }> => {
  const context = {
    query: () => Promise.reject(new Error("ls_docs runs no SQL")),
    signal: new AbortController().signal,
    call: () => Promise.reject(new Error("ls_docs calls no tool")),
  };
  return ls.call(args, context).then(
    ({ text, isError }) => ({ text, isError }),
    (error: unknown) => ({ text: String(error), isError: true }),
  );
};

test("the default lists the top of the docs", async () => {
  const { text, isError } = await listing({});
  expect(isError).toBe(false);
  expect(text.split("\n")[0]).toBe("docs:");
  expect(text).toMatch(/^ *\d+ {2}README\.md +duckdata$/m);
  expect(text).toMatch(/^ +dev\/$/m);
});

test("files are named by path, directories by their contents", async () => {
  const { text } = await listing({ paths: ["docs/**/README.md", "docs/dev/"] });
  const [files = "", dev = ""] = text.split("\n\n");
  expect(files).toMatch(/^ *\d+ {2}docs\/README\.md /);
  expect(files).toMatch(/docs\/knowledge-base\/bls\/README\.md +BLS: Bureau of Labor Statistics/);
  expect(dev.split("\n")[0]).toBe("docs/dev:");
  expect(dev).toMatch(/ARCHITECTURE\.md +Architecture$/m);
});

test("a page URL, . and a glob with no / all name files", async () => {
  const page = await listing({ paths: ["https://docs.mallard.fish/knowledge-base/bls/"] });
  expect(page.text).toMatch(/^ *\d+ {2}docs\/knowledge-base\/bls\/README\.md /);
  expect((await listing({ paths: ["."] })).text.split("\n")[0]).toBe("docs:");
  const everyReadme = (await listing({ paths: ["README.md"] })).text.split("\n");
  expect(everyReadme.length).toBeGreaterThan(5);
  expect(everyReadme.every((line) => / docs\/(?:.+\/)?README\.md /.test(line))).toBe(true);
});

test("a miss says what is there, and nothing named fails", async () => {
  const some = await listing({ paths: ["docs/nope", "docs/dev/concurrency.md"] });
  expect(some.isError).toBe(false);
  expect(some.text).toMatch(/^ls: cannot access 'docs\/nope': .*under docs\/ are .*dev\//);
  const none = await listing({ paths: ["docs/dev/nope.md"] });
  expect(none.isError).toBe(true);
  expect(none.text).toMatch(/under docs\/dev\/ are .*concurrency\.md/);
  expect((await listing({ long: true })).text).toMatch(/not run; fix its arguments/);
});

test("the answer is the listing as data, each file with its page", async () => {
  const outcome = await ls.call(
    { paths: ["docs/dev/"] },
    {
      query: () => Promise.reject(new Error("ls_docs runs no SQL")),
      signal: new AbortController().signal,
      call: () => Promise.reject(new Error("ls_docs calls no tool")),
    },
  );
  if (outcome.isError) throw new Error(outcome.text);
  const { missing, blocks } = DEFINITIONS.ls_docs.output.parse(outcome.output);
  expect(missing).toEqual([]);
  const [dev] = blocks;
  expect(dev?.kind === "dir" && dev.dir).toBe("docs/dev");
  const file = dev?.entries.find((entry) => entry.name === "ARCHITECTURE.md");
  expect(file).toMatchObject({
    kind: "file",
    path: "docs/dev/ARCHITECTURE.md",
    title: "Architecture",
  });
  expect(file?.kind === "file" && file.url).toMatch(/^https:\/\/docs\.mallard\.fish\/dev\//);
});
