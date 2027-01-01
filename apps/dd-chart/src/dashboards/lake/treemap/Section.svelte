<script lang="ts">
  import { hierarchy } from "d3-hierarchy";
  import { tick } from "svelte";
  import { focus } from "../focus.svelte";
  import Frame from "../Frame.svelte";
  import { resolve, scopeOf, within, type Lake, type LakeNode } from "../hierarchy";
  import RadioGroup from "../RadioGroup.svelte";
  import Chart from "./Chart.svelte";
  import { METRICS, valueOf, type Pointer } from "./model";
  import Ranking from "./Ranking.svelte";

  let { lake }: { lake: Lake } = $props();

  let metric: (typeof METRICS)[number]["value"] = $state("bytes");
  const spec = $derived(METRICS.find((m) => m.value === metric) ?? METRICS[0]);
  let pointer: Pointer = $state.raw({ from: "map", id: "" });

  const at = $derived(resolve(lake, focus.id));
  const scope = $derived(scopeOf(at));
  const selected = $derived(at.level === "table" ? at.id : "");

  /** Skips a level with one schema in it (raw.ffiec for raw.ffiec.hmda), so every click changes the map. */
  function merged(node: LakeNode): LakeNode {
    const [only] = node.children;
    return only && node.children.length === 1 && only.level !== "table" ? merged(only) : node;
  }
  // The nodes' data are the lake's own whatever the metric, which is how the chart matches `view`.
  const root = $derived(
    hierarchy<LakeNode>(lake.root, (node) => node.children.map(merged))
      .sum((node) => (node.level === "table" ? spec.of(node.totals) : 0))
      .sort((a, b) => valueOf(b) - valueOf(a)),
  );
  // The shallowest node at or under the focus's scope (raw.ffiec shows the merged raw.ffiec.hmda);
  // one with nothing to show under this metric climbs to the nearest ancestor with something.
  const view = $derived.by(() => {
    let v = root.find((n) => n.data.level !== "table" && within(n.data.id, scope.id)) ?? root;
    while (valueOf(v) <= 0 && v.parent) v = v.parent;
    return v;
  });

  let shown = "";
  let body: HTMLElement | undefined = $state.raw();
  let list: HTMLElement | undefined = $state.raw();

  // A new view redraws the map and the list. The list turns to the row that had DOM focus if it is
  // still there, else to its top; and focus stays in this section, not dropped to the page.
  $effect.pre(() => {
    if (view.data.id === shown) return;
    shown = view.data.id;
    pointer = { from: "map", id: "" };
    const was = document.activeElement;
    if (!body?.contains(was)) return;
    const keyboard = was?.matches(":focus-visible");
    void tick().then(() => {
      const id = CSS.escape(was?.getAttribute("data-row") ?? "");
      const row = list?.querySelector<HTMLElement>(`[data-row="${id}"]`);
      if (list) list.scrollTop = row ? row.offsetTop - list.clientHeight / 2 : 0;
      if (was?.isConnected) return;
      const stop = row ?? body?.querySelector<SVGElement>('[data-stop][tabindex="0"]');
      (keyboard ? stop : body)?.focus({ preventScroll: true });
    });
  });
</script>

<Frame
  title="Which tables make up most of the lake?"
  deck="One tile per table, sized by {spec.area}. Click to zoom in, Esc to go back up."
>
  <RadioGroup label="Area" options={METRICS} bind:value={metric} />

  <!-- Focusable (not tabbable) so a click keeps DOM focus in the section. -->
  <div class="flex flex-col gap-4 outline-none md:flex-row" tabindex="-1" bind:this={body}>
    <div class="h-[420px] w-full min-w-0 md:h-[560px] md:flex-1">
      <Chart {root} {view} {spec} {selected} bind:pointer />
    </div>
    <div
      bind:this={list}
      class="relative max-h-96 shrink-0 overflow-y-auto text-sm md:max-h-[560px] md:w-72"
    >
      <Ranking {view} {spec} {selected} bind:pointer />
    </div>
  </div>
</Frame>
