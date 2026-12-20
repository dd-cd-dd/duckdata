<script lang="ts">
  import { hierarchy, type HierarchyNode } from "d3-hierarchy";
  import { tick } from "svelte";
  import { focus } from "../focus.svelte";
  import { formatCount, formatShare } from "../format";
  import Frame from "../Frame.svelte";
  import { relative, resolve, scopeOf, within, type Lake } from "../hierarchy";
  import RadioGroup from "../RadioGroup.svelte";
  import { COPY } from "../ui";
  import Chart from "./Chart.svelte";
  import {
    buildTree,
    METRIC_ORDER,
    METRICS,
    valueOf,
    viewLabel,
    type Metric,
    type Tile,
  } from "./model";
  import Ranking from "./Ranking.svelte";

  let { lake }: { lake: Lake } = $props();

  const AREAS = METRIC_ORDER.map((key) => ({ value: key, label: METRICS[key].label }));

  let metric: Metric = $state("bytes");
  /** What the pointer or keyboard focus is on, and on which side: a tile on the map, any row. */
  let pointer: { from: "map" | "list"; id: string } = $state({ from: "map", id: "" });
  /** In-view tables with area too thin to see, as the chart laid them out. */
  let hidden = $state(0);
  let section: HTMLElement | undefined = $state();
  let chart: HTMLElement | undefined = $state();
  let list: HTMLElement | undefined = $state();

  const duration = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 450;

  const at = $derived(resolve(lake, focus.id));
  const scope = $derived(scopeOf(at));
  const selected = $derived(at.level === "table" ? at.id : "");

  const tree = $derived(buildTree(lake.root));
  // A fresh hierarchy per metric over the same Tile objects, so the chart's `selected` (matched by
  // data identity) and the zoom survive a metric change.
  const root = $derived(
    hierarchy<Tile>(tree, (d) => (d.kind === "table" ? undefined : d.children))
      .sum((d) => (d.kind === "table" ? d.size[metric] : 0))
      .sort((a, b) => valueOf(b) - valueOf(a) || a.data.name.localeCompare(b.data.name)),
  );
  // The shallowest tile at or under the focus's scope (raw.ffiec shows the merged raw.ffiec.hmda);
  // one with nothing to show under this metric climbs to the nearest ancestor with something.
  const view = $derived.by(() => {
    let v = root.find((n) => n.data.kind !== "table" && within(n.data.id, scope.id)) ?? root;
    while (valueOf(v) <= 0 && v.parent) v = v.parent;
    return v;
  });
  const spec = $derived(METRICS[metric]);
  const label = $derived(viewLabel(view));
  const whole = $derived(valueOf(view));

  const takeaway = $derived.by(() => {
    if (whole <= 0) return "";
    const of = (n: HierarchyNode<Tile>) =>
      `${spec.phrase(valueOf(n))} (${formatShare(valueOf(n), whole)}`;
    const largest = (kind: Tile["kind"], not?: HierarchyNode<Tile>) =>
      view
        .descendants()
        .filter((n) => n !== view && n !== not && n.data.kind === kind && valueOf(n) > 0)
        .reduce<HierarchyNode<Tile> | undefined>(
          (best, n) => (best && valueOf(best) >= valueOf(n) ? best : n),
          undefined,
        );

    // A focused table: where it ranks among the tables in view.
    if (selected !== "") {
      const ranked = view
        .leaves()
        .filter((l) => l.data.kind === "table")
        .toSorted((a, b) => valueOf(b) - valueOf(a));
      const index = ranked.findIndex((l) => l.data.id === selected);
      const me = ranked[index];
      if (me) {
        const name = relative(me.data.id, view.data.id);
        if (valueOf(me) <= 0)
          return metric === "bytes"
            ? `${name} is stored inline in the catalog, so it has no area under bytes.`
            : `${name} has no ${spec.label.toLowerCase()}, so it has no area.`;
        const n = index + 1;
        const nth =
          n === 1
            ? "the largest"
            : `the ${String(n)}${n % 100 >= 11 && n % 100 <= 13 ? "th" : (["th", "st", "nd", "rd"][n % 10] ?? "th")} largest`;
        return ranked.length === 1
          ? `${name} is the only table in ${label}, at ${spec.phrase(valueOf(me))}.`
          : `${name} is ${nth} of ${formatCount(ranked.length)} tables in ${label}, at ${of(me)}).`;
      }
    }

    const table = largest("table");
    if (!table) return "";
    const head = `${relative(table.data.id, view.data.id)} is the largest table at ${of(table)} of ${label})`;
    const dataset = view.data.kind === "group" ? largest("schema") : undefined;
    if (!dataset) return `${head}.`;
    const name = relative(dataset.data.id, view.data.id);
    // A dataset that is nearly all its largest table says nothing new; name the runner-up instead.
    if (table.parent === dataset && valueOf(table) >= 0.95 * valueOf(dataset)) {
      const next = largest("schema", dataset);
      return next
        ? `${head}, almost all of ${name}, the largest dataset; next is ${relative(next.data.id, view.data.id)} at ${of(next)}).`
        : `${head}, almost all of ${name}.`;
    }
    return `${head}; ${name} the largest dataset at ${of(dataset)}).`;
  });

  const inline = $derived(
    metric === "bytes"
      ? view.leaves().filter((l) => l.data.kind === "table" && l.data.node.totals.files === 0)
          .length
      : 0,
  );

  // Labels wait for the tiles to stop moving after every zoom or metric change.
  const layoutKey = $derived(`${metric} ${view.data.id}`);
  let settledKey = $state("");
  const settled = $derived(settledKey === layoutKey);
  $effect(() => {
    const key = layoutKey;
    const timer = setTimeout(() => (settledKey = key), duration + 30);
    return () => {
      clearTimeout(timer);
    };
  });

  /** Puts DOM focus on the list row `row` if still listed, else the map's keyboard stop, else the list's. */
  function refocus(row: string) {
    if (!section || !list) return;
    const next =
      (row === "" ? null : list.querySelector<HTMLElement>(`[data-row="${CSS.escape(row)}"]`)) ??
      section.querySelector<SVGElement>('[data-treemap-target][tabindex="0"]') ??
      list.querySelector<HTMLElement>('[data-row][tabindex="0"]');
    next?.focus({ preventScroll: true });
  }

  /**
   * A focused list row is the pointed-at row too, so it stays tinted and shows its tooltip; and the
   * list scrolls (never the page) to keep it in sight, as a re-ranked list can move it anywhere.
   */
  function pointAtFocusedRow() {
    const active = document.activeElement;
    const row = active?.getAttribute("data-row");
    if (!active || !row) return;
    pointer = { from: "list", id: row };
    if (!list?.contains(active)) return;
    const [r, l] = [active.getBoundingClientRect(), list.getBoundingClientRect()];
    if (r.top < l.top) list.scrollTop += r.top - l.top;
    else if (r.bottom > l.bottom) list.scrollTop += r.bottom - l.bottom;
  }

  let opening = false;
  /**
   * Focus the page on `id`, a child of the view: one level down, or a table selected. Focus that
   * survives the change stays put; otherwise a pointer open leaves it on the chart and a keyboard
   * open moves it to the same list row if still listed, else the map's keyboard stop.
   */
  async function open(id: string, via: "pointer" | "keyboard", row = "") {
    const before = document.activeElement;
    const from = view.data.id;
    opening = true;
    focus.set(id);
    await tick();
    opening = false;
    if (view.data.id !== from) pointer = { from: "map", id: "" };
    if (!section || !chart) return;
    if (!(before && before.isConnected && section.contains(before))) {
      if (via === "pointer") chart.focus({ preventScroll: true });
      else refocus(row);
    }
    pointAtFocusedRow();
  }

  // When the focus changes elsewhere (Esc, the path in the bar, browser Back) and that removes the
  // element that had DOM focus here, focus stays in the section rather than dropping to the page.
  let lastInside: Element | undefined;
  let seen = "";
  $effect(() => {
    const id = view.data.id;
    if (id === seen) return;
    seen = id;
    if (opening) return;
    const was = lastInside;
    const active = document.activeElement;
    if (!was || was.isConnected || (active && active !== document.body)) return;
    refocus(was.getAttribute("data-row") ?? "");
    pointAtFocusedRow();
  });
</script>

<Frame
  title="Size by dataset and table"
  deck="Each tile is a table and its area is its {spec.area}. Tiles nest by layer, source and dataset."
>
  <div
    bind:this={section}
    class="space-y-3"
    onfocusin={(e) => {
      if (e.target instanceof Element) lastInside = e.target;
    }}
  >
    <p class={COPY.takeaway}>{takeaway}</p>
    <RadioGroup label="Area" options={AREAS} bind:value={metric} />

    <div class="flex flex-col gap-4 md:flex-row">
      <!-- Focusable (not tabbable) so a click on the map keeps DOM focus in the section. -->
      <div
        class="h-[420px] w-full min-w-0 outline-none md:h-[560px] md:flex-1"
        tabindex="-1"
        bind:this={chart}
      >
        <Chart
          {root}
          {view}
          {metric}
          {selected}
          {pointer}
          {settled}
          {duration}
          bind:hidden
          onhover={(id: string) => (pointer = { from: "map", id })}
          onopen={(id: string, viaKeyboard: boolean) =>
            void open(id, viaKeyboard ? "keyboard" : "pointer")}
        />
      </div>
      <div
        bind:this={list}
        class="max-h-96 shrink-0 overflow-y-auto text-sm md:max-h-[560px] md:w-72"
      >
        <Ranking
          {view}
          {metric}
          {selected}
          activeId={pointer.id}
          onpoint={(id: string) => (pointer = { from: "list", id })}
          onopen={(id: string, viaKeyboard: boolean, row: string) =>
            void open(id, viaKeyboard ? "keyboard" : "pointer", row)}
        />
      </div>
    </div>
  </div>
  {#snippet notes()}
    <p class={COPY.caption}>{spec.caption}</p>
    {#if inline > 0}
      <p class={COPY.note}>
        {inline === 1
          ? `1 table in ${label} is stored inline in the catalog, so it has no area under bytes.`
          : `${formatCount(inline)} tables in ${label} are stored inline in the catalog, so they have no area under bytes.`}
      </p>
    {/if}
    {#if hidden > 0}
      <p class={COPY.note}>
        {hidden === 1
          ? `1 table is too thin to see at this level; ${view.data.kind === "schema" ? "find it in the list" : "open what holds it, or find it in the list"}.`
          : `${formatCount(hidden)} tables are too thin to see at this level; ${view.data.kind === "schema" ? "find them in the list" : "open what holds them, or find them in the list"}.`}
      </p>
    {/if}
  {/snippet}
</Frame>
