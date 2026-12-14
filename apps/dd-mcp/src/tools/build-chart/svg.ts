// A drawn chart as one standalone SVG: every top-level <svg> and <canvas> in it, placed as drawn.
// A chart is styled by classes (Tailwind, LayerChart's own CSS, Svelte's scoped styles) that mean
// nothing outside the page, so each element's computed style is written onto it, in sRGB.

const NS = "http://www.w3.org/2000/svg";

/** Properties an SVG element inherits: written where an element's value differs from its parent's. */
const INHERITED = [
  "fill",
  "fill-opacity",
  "fill-rule",
  "stroke",
  "stroke-width",
  "stroke-opacity",
  "stroke-dasharray",
  "stroke-dashoffset",
  "stroke-linecap",
  "stroke-linejoin",
  "paint-order",
  "font-family",
  "font-size",
  "font-style",
  "font-weight",
  "letter-spacing",
  "text-anchor",
  "dominant-baseline",
  "visibility",
] as const;

/** Properties an element does not inherit, with their initial values: written where they differ. */
const OWN = { opacity: "1", "mix-blend-mode": "normal", filter: "none" } as const;

/**
 * A computed colour as sRGB. Chromium computes Tailwind's colours (`oklch(…)`) and anything mixed
 * from them (`fill-primary/50`: `oklab(… / 0.5)`) in OKLab, which SVG tools other than browsers
 * do not all read, so those are converted (Björn Ottosson's OKLab matrices, out-of-gamut values
 * clamped); any other value is kept as computed.
 */
export function srgb(value: string): string {
  const found = /^okl(ab|ch)\(([^)]*)\)$/.exec(value);
  if (found === null) return value;
  const [colour = "", alpha = "1"] = (found[2] ?? "").split("/").map((part) => part.trim());
  const [L = 0, x = 0, y = 0] = colour
    .split(/\s+/)
    .map((part) => (part.endsWith("%") ? Number.parseFloat(part) / 100 : Number.parseFloat(part)))
    .map((number) => (Number.isNaN(number) ? 0 : number));
  const [a, b] =
    found[1] === "ch"
      ? [x * Math.cos((y * Math.PI) / 180), x * Math.sin((y * Math.PI) / 180)]
      : [x, y];
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const channel = (linear: number): string => {
    const gamma = linear <= 0.0031308 ? 12.92 * linear : 1.055 * linear ** (1 / 2.4) - 0.055;
    return String(Math.round(Math.min(1, Math.max(0, gamma)) * 255));
  };
  const rgb = [
    channel(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s),
    channel(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s),
    channel(-0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s),
  ].join(", ");
  const opacity = alpha.endsWith("%") ? Number.parseFloat(alpha) / 100 : Number.parseFloat(alpha);
  return opacity >= 1 || Number.isNaN(opacity)
    ? `rgb(${rgb})`
    : `rgba(${rgb}, ${String(Math.round(opacity * 1000) / 1000)})`;
}

/**
 * Write `from`'s computed style onto its copy `to`, and so on down; drop what is not displayed,
 * the page's classes, and attributes that read the page's CSS variables (the style holds their
 * values now).
 */
function inline(from: Element, to: Element, parent: CSSStyleDeclaration | undefined): void {
  const style = getComputedStyle(from);
  if (style.display === "none") {
    to.remove();
    return;
  }
  const value = (name: string): string => srgb(style.getPropertyValue(name));
  const declared = [
    (to.getAttribute("style") ?? "").trim().replace(/;$/, ""),
    ...INHERITED.flatMap((name) =>
      parent !== undefined && value(name) === srgb(parent.getPropertyValue(name))
        ? []
        : [`${name}: ${value(name)}`],
    ),
    ...Object.entries(OWN).flatMap(([name, initial]) =>
      value(name) === "" || value(name) === initial ? [] : [`${name}: ${value(name)}`],
    ),
    // Axis labels may lie outside an svg's box, which LayerChart lets show.
    ...(from.localName === "svg" ? [`overflow: ${style.overflow}`] : []),
  ].filter((declaration) => declaration !== "");
  for (const { name, value: given } of [...to.attributes]) {
    if (name === "class" || given.includes("var(")) to.removeAttribute(name);
  }
  if (declared.length > 0) to.setAttribute("style", declared.join("; "));
  const copies = [...to.children];
  [...from.children].forEach((child, i) => {
    const copy = copies[i];
    if (copy !== undefined) inline(child, copy, style);
  });
}

/**
 * `box`'s chart as SVG text, in the light colour scheme (a chart is usually wanted on a light
 * page, whatever the view's scheme), or undefined if it holds no svg or canvas with a size. HTML
 * in the chart (a legend drawn as HTML, say) is not part of it; a canvas is, as a PNG image.
 */
export function svgOf(box: HTMLElement): string | undefined {
  const scheme = box.style.colorScheme;
  box.style.colorScheme = "light";
  try {
    const layers = [...box.querySelectorAll("svg, canvas")].flatMap((layer) => {
      const rect = layer.getBoundingClientRect();
      return layer.parentElement?.closest("svg") == null && rect.width > 0 && rect.height > 0
        ? [{ layer, rect }]
        : [];
    });
    if (layers.length === 0) return undefined;
    const left = Math.min(...layers.map(({ rect }) => rect.left));
    const top = Math.min(...layers.map(({ rect }) => rect.top));
    const root = document.createElementNS(NS, "svg");
    for (const { layer, rect } of layers) {
      const copy =
        layer instanceof HTMLCanvasElement
          ? document.createElementNS(NS, "image")
          : layer.cloneNode(true);
      if (!(copy instanceof Element)) continue;
      if (layer instanceof HTMLCanvasElement) {
        copy.setAttribute("href", layer.toDataURL("image/png"));
      } else {
        inline(layer, copy, undefined);
        // Svelte's anchors (empty comments) and the blanks between its elements mean nothing here.
        const walker = document.createTreeWalker(
          copy,
          NodeFilter.SHOW_COMMENT | NodeFilter.SHOW_TEXT,
        );
        const dropped: Node[] = [];
        for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
          const blank =
            node.parentElement?.closest("text") == null && (node.textContent ?? "").trim() === "";
          if (node.nodeType === Node.COMMENT_NODE || blank) dropped.push(node);
        }
        for (const node of dropped) node.parentNode?.removeChild(node);
      }
      const place = {
        x: rect.left - left,
        y: rect.top - top,
        width: rect.width,
        height: rect.height,
      };
      for (const [name, at] of Object.entries(place)) copy.setAttribute(name, String(at));
      root.append(copy);
    }
    const width = String(Math.ceil(Math.max(...layers.map(({ rect }) => rect.right)) - left));
    const height = String(Math.ceil(Math.max(...layers.map(({ rect }) => rect.bottom)) - top));
    root.setAttribute("xmlns", NS);
    root.setAttribute("width", width);
    root.setAttribute("height", height);
    root.setAttribute("viewBox", `0 0 ${width} ${height}`);
    return new XMLSerializer().serializeToString(root);
  } finally {
    box.style.colorScheme = scheme;
  }
}
