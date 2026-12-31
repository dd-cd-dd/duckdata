import { SvelteMap, SvelteSet } from "svelte/reactivity";
import type { About, Tie } from "./branches";
import { readAbout, readRelated, readTies, type Related, type Says, type Ties } from "./load";

// What has been read and what is open. A node is known by its path from the root, LEIs and branches
// by turns ("F0HU…/directChildren/2138…"), as one entity can be in the tree several times: two pairs
// of steps can lead to it, and some entities are each other's parents. So nothing opens by itself
// below the root.

export interface Tree {
  readonly open: SvelteSet<string>;
  /** By LEI. */
  readonly says: SvelteMap<string, Says>;
  readonly ties: SvelteMap<string, Ties>;
  readonly related: SvelteMap<string, Related>;
  /** How many entities of a long list are drawn, by path; `FIRST` until asked for more. */
  readonly drawn: SvelteMap<string, number>;
  /** Why a node could not be read, by path. */
  readonly failed: SvelteMap<string, string>;
}
/** How many entities a list starts with, and how many more a press of its button gives. */
export const FIRST = 30;
export const MORE = 100;

export const plant = (): Tree => ({
  open: new SvelteSet(),
  says: new SvelteMap(),
  ties: new SvelteMap(),
  related: new SvelteMap(),
  drawn: new SvelteMap(),
  failed: new SvelteMap(),
});

/** Runs `read` for the node at `path`, and keeps why it failed if it does. */
async function reading(tree: Tree, path: string, read: () => Promise<void>): Promise<void> {
  tree.failed.delete(path);
  try {
    await read();
  } catch (error: unknown) {
    tree.failed.set(path, String(error));
    throw error;
  }
}

/** Reads the lines of the entities that are not here yet. */
async function relate(tree: Tree, leis: readonly string[]): Promise<void> {
  const wanted = [...new Set(leis)].filter((lei) => !tree.related.has(lei));
  for (const related of await readRelated(wanted)) tree.related.set(related.lei, related);
}

/** Reads an entity's ties, then its own rows and the name of its issuer. */
const readEntity = (tree: Tree, path: string, lei: string): Promise<void> =>
  reading(tree, path, async () => {
    await Promise.all([
      (async () => {
        if (!tree.ties.has(lei)) tree.ties.set(lei, await readTies(lei));
      })(),
      (async () => {
        if (tree.says.has(lei)) return;
        const says = await readAbout(lei);
        await relate(tree, [lei, ...issuers(says)]);
        tree.says.set(lei, says);
      })(),
    ]);
  });
/** The LEI of who issued its LEI, which a record gives as an entity. */
export const issuers = (says: Says | undefined): string[] =>
  (says?.get("record") ?? [])
    .filter((s) => s.p === "gleif-L1:hasManagingLOU")
    .map((s) => s.o.slice(-20));

/** The branches of an entity that is the root which are open from the start. */
const OPEN_ABOUT = ["exceptions", "names", "entity", "record"] as const satisfies readonly About[];
/** At the root, a tie is open from the start if it leads to this many entities at most. */
const OPEN_TIES = 5;

/** Reads `lei` as the root, whose path is its LEI, with the short branches open the first time. */
export async function openRoot(tree: Tree, lei: string): Promise<string> {
  await readEntity(tree, lei, lei);
  if (tree.open.has(lei)) return lei;
  const short = [...(tree.ties.get(lei)?.links ?? [])].filter(([, l]) => l.length <= OPEN_TIES);
  await relate(
    tree,
    short.flatMap(([, links]) => links.map((link) => link.lei)),
  );
  for (const branch of [...OPEN_ABOUT, ...short.map(([tie]) => tie)])
    tree.open.add(`${lei}/${branch}`);
  if ((tree.ties.get(lei)?.successorNames.length ?? 0) > 0) tree.open.add(`${lei}/successor`);
  tree.open.add(lei);
  return lei;
}

/** Opens or closes a node; one that needs reading is read as it opens, and again after a failure. */
export function toggle(tree: Tree, path: string, read?: () => Promise<void>): void {
  if (tree.open.delete(path)) return;
  tree.open.add(path);
  // Why it failed is kept by then, and shown at the node.
  read?.().catch(() => undefined);
}
export const entityReader =
  (tree: Tree, path: string, lei: string): (() => Promise<void>) =>
  () =>
    readEntity(tree, path, lei);
export const tieReader =
  (tree: Tree, path: string, lei: string, tie: Tie): (() => Promise<void>) =>
  () =>
    reading(tree, path, () =>
      relate(
        tree,
        (tree.ties.get(lei)?.links.get(tie) ?? []).map((link) => link.lei),
      ),
    );
