<script lang="ts">
  import { untrack } from "svelte";
  import { loadCatalog, type Load } from "./catalog";
  import Compression from "./compression/Section.svelte";
  import Files from "./files/Section.svelte";
  import FocusBar from "./FocusBar.svelte";
  import { focus } from "./focus.svelte";
  import { above, buildLake, resolve, type Lake } from "./hierarchy";
  import { HATCH } from "./palette";
  import Pending from "./Pending.svelte";
  import Schema from "./schema/Section.svelte";
  import Treemap from "./treemap/Section.svelte";
  import { COPY } from "./ui";

  // The page reads the catalog once and builds the lake's node tree; every section takes `lake` and
  // follows the one shared focus, which lives in the URL hash.
  let load = $state.raw<Load<Lake>>({ state: "loading" });
  loadCatalog().then(
    (catalog) => (load = { state: "ready", value: buildLake(catalog) }),
    (error: unknown) => (load = { state: "failed", error: String(error) }),
  );
  const at = $derived(load.state === "ready" ? resolve(load.value, focus.id) : undefined);

  // A focus change re-lays every section, so the page holds still the section the reader last acted
  // in (else the first below the bar): its top is read just before the DOM changes and restored
  // after, and again whenever a section resizes, until the reader scrolls. A press holds the pressed
  // element the same way. A spacer under the last section makes up the height when the page has
  // grown too short to scroll that far. The browser's own scroll anchoring (overflow-anchor on main)
  // and scroll restoration on Back are off, as both would fight this.
  let sections = $state.raw<HTMLElement>();
  let spacer = $state.raw<HTMLElement>();
  let acted: Element | undefined;
  let hold: { readonly anchor: Element; readonly top: number; readonly place: string } | undefined;
  /** The scrollY the hold last set; a scroll to anywhere else is the reader's, and ends the hold. */
  let held = 0;

  function belowBar(): Element | undefined {
    const bar = document.querySelector("[data-focus-bar]")?.getBoundingClientRect().bottom ?? 0;
    return [...(sections?.children ?? [])].find((el) => el.getBoundingClientRect().bottom > bar);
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
      const section = acted ?? belowBar();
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
    const restoration = history.scrollRestoration;
    history.scrollRestoration = "manual";
    return () => {
      observer.disconnect();
      history.scrollRestoration = restoration;
    };
  });

  /** A press or key, seen before any chart's own handler can change the focus. */
  function grip({ target }: Event) {
    if (!(target instanceof Element)) return;
    acted = target.closest("[data-section]") ?? undefined;
    if (acted === undefined) return;
    // Inside a scroller (the ranked list, the notes rail) the scroller is held instead: a key
    // there (End, Home, a wrap) scrolls it, moving the pressed element while the page stays.
    let pinned = target;
    for (let el = target.parentElement; el !== null && el !== acted; el = el.parentElement) {
      const { overflowY } = getComputedStyle(el);
      if ((overflowY === "auto" || overflowY === "scroll") && el.scrollHeight > el.clientHeight)
        pinned = el;
    }
    hold = { anchor: pinned, top: pinned.getBoundingClientRect().top, place };
    held = scrollY;
  }

  /** Esc goes up one step from anywhere on the page, except in the search box, which it clears. */
  function onkeydown({ key, target }: KeyboardEvent) {
    if (key !== "Escape" || at === undefined) return;
    if (target instanceof HTMLInputElement && target.type === "search") return;
    focus.set(focus.column === "" ? above(at).id : at.id);
  }
</script>

<svelte:window
  {onkeydown}
  onkeydowncapture={grip}
  onpointerdowncapture={grip}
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
    <p class="max-w-4xl text-sm">
      The tables behind these dashboards: raw as landed from each source, data cleaned for analysis.
    </p>
    {#if load.state === "failed"}
      <p class={COPY.failed}>Could not read the catalog: {load.error}</p>
    {/if}
  </header>
  {#if load.state === "loading"}
    <Pending height="640px" label="Reading the lake's catalog…" />
  {:else if load.state === "ready" && at !== undefined}
    {@const lake = load.value}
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
