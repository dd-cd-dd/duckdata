<script lang="ts">
  import { untrack } from "svelte";
  import { loadCatalog } from "./catalog";
  import Compression from "./compression/Section.svelte";
  import Files from "./files/Section.svelte";
  import FocusBar from "./FocusBar.svelte";
  import { focus } from "./focus.svelte";
  import { formatBytes, formatCompact, formatCount, formatDate, plural } from "./format";
  import { above, buildLake, resolve, type Lake } from "./hierarchy";
  import { HATCH } from "./palette";
  import Pending from "./Pending.svelte";
  import Schema from "./schema/Section.svelte";
  import Treemap from "./treemap/Section.svelte";
  import { COPY } from "./ui";

  // The page reads the catalog once and builds the lake's node tree; every section takes `lake` and
  // follows the one shared focus, which lives in the URL hash.
  let load = $state.raw<
    | { readonly state: "loading" }
    | { readonly state: "ready"; readonly lake: Lake }
    | { readonly state: "failed"; readonly error: string }
  >({ state: "loading" });
  loadCatalog().then(
    (catalog) => (load = { state: "ready", lake: buildLake(catalog) }),
    (error: unknown) => (load = { state: "failed", error: String(error) }),
  );
  const at = $derived(load.state === "ready" ? resolve(load.lake, focus.id) : undefined);

  const WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
  const GLOSS: Readonly<Record<string, string>> = {
    raw: "as landed from the source",
    data: "analysis-ready",
  };
  /** Layers in pipeline order: raw, then data, then any other alphabetically. */
  const rank = (layer: string): number => (layer === "raw" ? 0 : layer === "data" ? 1 : 2);

  function summary(lake: Lake): string[] {
    const t = lake.root.totals;
    const names = lake.root.children
      .map((layer) => layer.name)
      .sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
    const glossed = names.map((name) => (name in GLOSS ? `${name}, ${GLOSS[name] ?? ""}` : name));
    const last = glossed.at(-1) ?? "";
    // "raw, as landed from the source, and data, analysis-ready": a comma closes a gloss before "and".
    const listed =
      glossed.length <= 1
        ? last
        : `${glossed.slice(0, -1).join(", ")}${glossed.length > 2 || (names.at(-2) ?? "") in GLOSS ? ", and " : " and "}${last}`;
    const inline = lake.tables.filter((table) => table.totals.files === 0).length;
    const date = formatDate(lake.snapshot);
    return [
      `${plural(t.tables, "table")} in ${plural(lake.datasets.length, "dataset")} from ${plural(lake.sources.length, "source")} (${lake.sources.join(", ")}), in ${WORDS[names.length] ?? formatCount(names.length)} ${names.length === 1 ? "layer" : "layers"}: ${listed}.`,
      `${formatCompact(t.rows)} rows and ${plural(t.columns, "column")} in ${formatBytes(t.bytes)} of parquet across ${plural(t.files, "file")}${inline > 0 ? `; ${plural(inline, "small table")} ${inline === 1 ? "is" : "are"} stored inline in the catalog` : ""}.`,
      ...(date === "" ? [] : [`Catalog snapshot of ${date}.`]),
    ];
  }

  // A focus change re-lays every section, and the explorer at the top changes height with it, so the
  // page holds still the section the reader acted in: the one holding the pointer's target for a
  // click, the one holding DOM focus for a key, else the first one below the bar. Its top is read
  // just before the DOM changes and restored after, and again whenever a section resizes (an outro
  // ending), until the reader scrolls. A press inside a section holds the pressed element the same
  // way, so a control that only re-lays its own section (a radio that shortens the chart, or
  // rewraps the deck above it) stays under the pointer; a press inside an inner scroller holds the
  // scroller, which that scroller's own scrolling cannot move. When the page has grown too short to
  // scroll that far, a spacer under the last section makes up the difference, and gives it back as
  // the reader scrolls up. The browser's own scroll anchoring is off (overflow-anchor: none on
  // main) and so is its scroll restoration on Back, which would scroll the old layout before the
  // new one is drawn.
  let sections = $state.raw<HTMLElement>();
  let spacer = $state.raw<HTMLElement>();
  let acted: { readonly by: "pointer" | "key"; readonly section: HTMLElement | undefined } = {
    by: "key",
    section: undefined,
  };
  let hold: { readonly anchor: Element; readonly top: number; readonly place: string } | undefined;
  /** The scrollY the hold last set; a scroll to anywhere else is the reader's, and ends the hold. */
  let held = 0;

  function sectionOf(target: EventTarget | null): HTMLElement | undefined {
    const section = target instanceof Element ? target.closest("[data-section]") : null;
    return section instanceof HTMLElement && sections?.contains(section) ? section : undefined;
  }

  function anchor(): HTMLElement | undefined {
    const own =
      acted.by === "pointer" ? acted.section : (sectionOf(document.activeElement) ?? acted.section);
    if (own !== undefined) return own;
    const below = document.querySelector("[data-focus-bar]")?.getBoundingClientRect().bottom ?? 0;
    return [...(sections?.querySelectorAll("[data-section]") ?? [])]
      .filter((el) => el instanceof HTMLElement)
      .find((el) => el.getBoundingClientRect().bottom > below);
  }

  /**
   * Size the spacer so the page reaches down to `bottom` (a viewport bottom, in page px) and no
   * further; `shrink` only ever takes space away, so it never moves what is on screen.
   */
  function pad(bottom: number, shrink: boolean) {
    if (spacer === undefined) return;
    const extra = Math.max(
      0,
      Math.ceil(bottom - (document.documentElement.scrollHeight - spacer.offsetHeight)),
    );
    if (!shrink || extra < spacer.offsetHeight) spacer.style.height = `${String(extra)}px`;
  }

  function restore() {
    if (hold === undefined) return;
    // A pressed element the section has since redrawn leaves nothing to hold.
    if (!hold.anchor.isConnected) {
      hold = undefined;
      return;
    }
    const shift = hold.anchor.getBoundingClientRect().top - hold.top;
    if (Math.abs(shift) >= 1) {
      // Tall enough for where the page is and where it is going, before it moves.
      pad(scrollY + innerHeight + Math.max(0, shift), false);
      scrollBy({ top: shift, behavior: "instant" });
    }
    held = scrollY;
  }

  // Read before the DOM changes for a new focus, restored once it has.
  const place = $derived(`${focus.id}/${focus.column}`);
  $effect.pre(() => {
    const now = place;
    untrack(() => {
      const section = anchor();
      hold = section && { anchor: section, top: section.getBoundingClientRect().top, place: now };
    });
  });
  $effect(() => {
    if (hold?.place === place) untrack(restore);
  });
  $effect(() => {
    if (sections === undefined) return;
    // Each section, since one growing as another shrinks leaves their container's size unchanged.
    const observer = new ResizeObserver(restore);
    for (const section of sections.children) observer.observe(section);
    // Captured, so the record is made before any chart's own handler changes the focus.
    const grip = (by: "pointer" | "key", target: EventTarget | null) => {
      const section = sectionOf(target);
      acted = { by, section };
      if (section === undefined || !(target instanceof Element)) return;
      // Inside a scroller (the ranked list, the notes rail) the scroller is held instead: a key
      // there (End, Home, a wrap) scrolls it, moving the pressed element while the page stays.
      let pinned = target;
      for (let el = target.parentElement; el !== null && el !== section; el = el.parentElement) {
        const { overflowY } = getComputedStyle(el);
        if ((overflowY === "auto" || overflowY === "scroll") && el.scrollHeight > el.clientHeight)
          pinned = el;
      }
      hold = { anchor: pinned, top: pinned.getBoundingClientRect().top, place };
      held = scrollY;
    };
    const pointer = (e: PointerEvent) => {
      grip("pointer", e.target);
    };
    const key = (e: KeyboardEvent) => {
      grip("key", e.target);
    };
    addEventListener("pointerdown", pointer, { capture: true });
    addEventListener("keydown", key, { capture: true });
    const restoration = history.scrollRestoration;
    history.scrollRestoration = "manual";
    return () => {
      observer.disconnect();
      removeEventListener("pointerdown", pointer, { capture: true });
      removeEventListener("keydown", key, { capture: true });
      history.scrollRestoration = restoration;
    };
  });

  function onkeydown(e: KeyboardEvent) {
    // Esc goes up one step from anywhere on the page, except while typing in a field (a chart's
    // slider or a radio button is not one).
    if (e.key !== "Escape" || e.defaultPrevented || at === undefined) return;
    const target = e.target;
    if (
      (target instanceof HTMLInputElement &&
        !["range", "radio", "checkbox"].includes(target.type)) ||
      target instanceof HTMLTextAreaElement ||
      target instanceof HTMLSelectElement
    )
      return;
    const up = above(at);
    if (focus.column !== "") focus.set(at.id);
    else if (up !== at) focus.set(up.id);
    else return;
    e.preventDefault();
  }
</script>

<svelte:window
  {onkeydown}
  onwheel={() => (hold = undefined)}
  ontouchmove={() => (hold = undefined)}
  onscroll={() => {
    // The page shrinking under the hold pulls the scroll up to the new bottom; that is not the
    // reader, and the resize that caused it restores the hold.
    const clamped =
      scrollY < held && scrollY + innerHeight >= document.documentElement.scrollHeight - 1;
    if (Math.abs(scrollY - held) >= 1 && !clamped) hold = undefined;
    pad(scrollY + innerHeight, true);
  }}
/>

<!-- The raw layer's hatch, defined once for every chart's SVG (HATCH.url). -->
<svg class="absolute size-0" aria-hidden="true">
  <defs>
    <pattern
      id={HATCH.id}
      width="6"
      height="6"
      patternUnits="userSpaceOnUse"
      patternTransform="rotate(45)"
    >
      <rect width="2.5" height="6" fill={HATCH.stripe} />
    </pattern>
  </defs>
</svg>

<main class="mx-auto max-w-7xl px-4 pb-16 text-ink [overflow-anchor:none]">
  <header class="space-y-1.5 pb-3">
    <h1 class="text-2xl font-semibold">The lake</h1>
    {#if load.state === "ready"}
      <p class="max-w-4xl text-sm">{summary(load.lake).join(" ")}</p>
      <p class="text-sm text-secondary">
        Click any layer, source, dataset or table in any chart to focus the whole page on it; the
        path in the bar goes back up, and so does Esc.
      </p>
    {:else if load.state === "failed"}
      <p class={COPY.failed}>Could not read the catalog: {load.error}</p>
    {/if}
  </header>
  {#if load.state === "loading"}
    <Pending height="640px" label="Reading the lake's catalog…" />
  {:else if load.state === "ready" && at !== undefined}
    {@const lake = load.lake}
    <!-- A direct child of main, so the bar stays stuck the whole way down the page. -->
    <FocusBar {lake} {at} />
    <div class="mt-8 space-y-10" bind:this={sections}>
      <div id="explorer" data-section class="scroll-mt-28"><Schema {lake} /></div>
      <div id="size" data-section class="scroll-mt-28"><Treemap {lake} /></div>
      <div id="compression" data-section class="scroll-mt-28"><Compression {lake} /></div>
      <div id="files" data-section class="scroll-mt-28"><Files {lake} /></div>
    </div>
    <div bind:this={spacer} aria-hidden="true"></div>
  {/if}
</main>
