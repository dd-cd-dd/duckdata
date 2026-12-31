import { ABOUT_NAMES, TIE_NAMES, iriOf, tieStatements, type Statement, type Tie } from "./branches";
import type { Related } from "./load";
import { FIRST, issuers, type Tree } from "./tree.svelte";

// What of the tree is in view: the lines of a tie's branch, and every statement for the table.

/** An entity in a tie's branch: the status of the tie, and what is known of the entity. */
export interface Line {
  readonly status: string;
  readonly there: Related;
}
/** The lines of a tie's branch by name, those without one last; undefined until all are read. */
export function linesOf(tree: Tree, lei: string, tie: Tie): readonly Line[] | undefined {
  const links = tree.ties.get(lei)?.links.get(tie) ?? [];
  const lines = links.flatMap(({ lei: other, status }) => {
    const there = tree.related.get(other);
    return there === undefined ? [] : [{ status, there }];
  });
  if (lines.length < links.length) return undefined;
  const key = ({ there }: Line): string => (there.name === "" ? "\uffff" : there.name) + there.lei;
  return lines.toSorted((a, b) => (key(a) < key(b) ? -1 : 1));
}

/** Every statement of the branches that are open under `path`, in the order of the tree. */
export function shownStatements(tree: Tree, path: string, lei: string): Statement[] {
  const all = [
    ...TIE_NAMES.filter((tie) => tree.open.has(`${path}/${tie}`)).flatMap((tie) => [
      ...(linesOf(tree, lei, tie) ?? [])
        .slice(0, tree.drawn.get(`${path}/${tie}`) ?? FIRST)
        .flatMap(({ status, there }) => [
          ...tieStatements(tie, lei, status, there),
          ...(tree.open.has(`${path}/${tie}/${there.lei}`)
            ? shownStatements(tree, `${path}/${tie}/${there.lei}`, there.lei)
            : []),
        ]),
      ...(tie === "successor" ? (tree.ties.get(lei)?.successorNames ?? []) : []).map((name) => ({
        s: iriOf(lei),
        p: "gleif-base:hasSuccessorName",
        o: name,
      })),
    ]),
    ...ABOUT_NAMES.filter((branch) => tree.open.has(`${path}/${branch}`)).flatMap((branch) => [
      ...(tree.says.get(lei)?.get(branch) ?? []),
      ...(branch === "record" ? issuers(tree.says.get(lei)) : []).map((issuer) => ({
        s: iriOf(issuer),
        p: "gleif-L1:hasLegalName",
        o: tree.related.get(issuer)?.name ?? "",
      })),
    ]),
  ];
  return [...new Map(all.map((s) => [`${s.s} ${s.p} ${s.o}`, s])).values()];
}
