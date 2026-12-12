/** A focus as the hash spells it: a node id ("" for the lake) and a column name ("" for none). */
interface Place {
  readonly id: string;
  readonly column: string;
}

/** #/lake, #/lake/<node id> or #/lake/<table id>/<column>; anything else is the lake. */
function parse(hash: string): Place {
  if (hash !== "#/lake" && !hash.startsWith("#/lake/")) return { id: "", column: "" };
  const [id = "", column = ""] = hash.slice("#/lake/".length).split("/");
  try {
    return { id: decodeURIComponent(id), column: id === "" ? "" : decodeURIComponent(column) };
  } catch {
    return { id: "", column: "" };
  }
}

let place = $state.raw<Place>(parse(location.hash));
addEventListener("hashchange", () => {
  const next = parse(location.hash);
  if (next.id !== place.id || next.column !== place.column) place = next;
});

/** The page's one focus, held in the URL hash: #/lake, #/lake/<node id>, #/lake/<table id>/<column>. */
export const focus: {
  readonly id: string;
  readonly column: string;
  set(id: string, column?: string): void;
} = {
  get id() {
    return place.id;
  },
  get column() {
    return place.column;
  },
  /** Focus a node (and a column of a table): a history entry, so browser Back undoes it. */
  set(id: string, column = "") {
    const next = { id, column: id === "" ? "" : column };
    if (next.id === place.id && next.column === place.column) return;
    place = next;
    location.hash =
      next.id === ""
        ? "#/lake"
        : `#/lake/${encodeURIComponent(next.id)}${next.column === "" ? "" : `/${encodeURIComponent(next.column)}`}`;
  },
};
