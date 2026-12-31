/** A focus as the hash spells it: a node id ("" for the lake) and a column name ("" for none). */
interface Place {
  readonly id: string;
  readonly column: string;
}

function read(): Place {
  const [, , id = "", column = ""] = location.hash.split("/");
  try {
    return { id: decodeURIComponent(id), column: decodeURIComponent(column) };
  } catch {
    // A mistyped escape in a pasted link.
    return { id: "", column: "" };
  }
}

let place = $state.raw(read());
addEventListener("hashchange", () => (place = read()));

/** The page's one focus, held in the URL hash: #/lake, #/lake/<node id>, #/lake/<table id>/<column>. */
export const focus = {
  get id(): string {
    return place.id;
  },
  get column(): string {
    return place.column;
  },
  /** Focus a node (and a column of a table): a history entry, so browser Back undoes it. */
  set(id: string, column = ""): void {
    place = { id, column };
    const parts = [id, column].filter((part) => part !== "");
    location.hash = ["#/lake", ...parts.map(encodeURIComponent)].join("/");
  },
};
