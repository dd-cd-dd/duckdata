import page from "../../../../../../docs/knowledge-base/gleif/golden_copy/README.md?raw";

// The knowledge base's own words on what GLEIF covers: the section "Coverage" of the Golden Copy's
// page, read from docs/ when the site is built, so the quotation cannot drift from its source. Only
// the Markdown that section uses is understood; anything else stops the page, and is not shown raw.

const DOCS = "https://docs.mallard.fish/";
/** Where the page's file is under docs/, for its relative links. */
const DIRECTORY = "knowledge-base/gleif/golden_copy/";
const HEADING = "Coverage";
/** The section on the published site. */
export const SOURCE = `${DOCS}${DIRECTORY}#${HEADING.toLowerCase()}`;

/** A run of text of one kind; a link has where it leads. */
export type Span =
  | { readonly kind: "text" | "bold" | "code"; readonly text: string }
  | { readonly kind: "link"; readonly text: string; readonly href: string };

/** A link of the page as the published site has it: `x.md` is the page `x/`, and `README.md` its directory's. */
const published = (href: string): string => {
  const url = new URL(href, `${DOCS}${DIRECTORY}`);
  if (url.href.startsWith(DOCS))
    url.pathname = url.pathname.replace(/README\.md$/, "").replace(/\.md$/, "/");
  return url.href;
};

function spansOf(paragraph: string): Span[] {
  const spans = [
    ...paragraph.matchAll(/\[([^\]]+)\]\(([^)\s]+)\)|\*\*([^*]+)\*\*|`([^`]+)`|[^[*`]+|./gs),
  ].map(([all, link, href, bold, code]): Span => {
    if (link !== undefined && href !== undefined)
      return { kind: "link", text: link, href: published(href) };
    if (bold !== undefined) return { kind: "bold", text: bold };
    if (code !== undefined) return { kind: "code", text: code };
    return { kind: "text", text: all };
  });
  // What is left of emphasis, HTML, an escape or an image; and a heading, a list, a quotation or a table.
  const stray = spans.find((s) => s.kind !== "code" && /[[\]*`<\\]|\b_|_\b|!$/.test(s.text));
  if (stray !== undefined || /^\s*(#|[-+>|]|\d+\.\s)/m.test(paragraph))
    throw new Error(`Golden Copy README, ${HEADING}: Markdown not understood in "${paragraph}"`);
  return spans;
}

const section = new RegExp(`^## ${HEADING}\\n(.*?)(?=^## |$(?![^]))`, "ms").exec(page)?.[1]?.trim();
if (section === undefined || section === "")
  throw new Error(`The Golden Copy README has no section "${HEADING}"`);

/** The section, a paragraph an item. */
export const COVERAGE: readonly (readonly Span[])[] = section.split(/\n{2,}/).map(spansOf);
