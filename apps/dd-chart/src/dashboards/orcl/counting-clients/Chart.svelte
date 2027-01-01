<script lang="ts">
  // One panel of labelled bars on a linear scale from zero. A row shows its tooltip under a pointer,
  // on a tap and on focus.
  import { scaleLinear } from "d3-scale";
  import { Axis, Chart, Svg } from "layerchart";
  import { COLOUR } from "../data";
  import { formatCount, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import type { Bar } from "./load";

  let { title, unit, bars }: { title: string; unit: string; bars: readonly Bar[] } = $props();

  let width = $state(0);
  let at = $state.raw<{ readonly row: number; readonly x: number }>();
  const max = $derived(Math.max(...bars.map((bar) => bar.value ?? 0)));
  /** The room right of the longest bar for its value, which is semibold: wider than `textWidth` measures. */
  const margin = $derived(textWidth(formatCount(max)) * 1.07 + 8);
  const x = $derived(
    scaleLinear()
      .domain([0, max])
      .range([0, Math.max(0, width - margin)]),
  );

  function point(e: PointerEvent & { readonly currentTarget: HTMLElement }, row: number) {
    at = { row, x: e.clientX - e.currentTarget.getBoundingClientRect().left };
  }
  const leave = () => {
    at = undefined;
  };
</script>

<div class="font-chart" bind:clientWidth={width}>
  <h4 class="axis-title mb-1">
    {title}<span class="font-normal text-secondary">: {unit}</span>
  </h4>
  <ul>
    {#each bars as bar, row (bar.name)}
      <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
      <li
        class="relative touch-pan-y pb-2 outline-offset-2 leading-[15px]"
        style:opacity={at === undefined || at.row === row ? 1 : 0.45}
        tabindex="0"
        onpointerdown={(e) => {
          point(e, row);
        }}
        onpointermove={(e) => {
          point(e, row);
        }}
        onpointerleave={(e) => {
          if (e.pointerType === "mouse") leave();
        }}
        onpointercancel={leave}
        onfocus={() => {
          at = { row, x: at?.x ?? 0 };
        }}
        onblur={leave}
      >
        <p class={["pb-px", bar.copy ? "tick" : "mark-label"]}>
          <span class={["mr-1", !bar.copy && "font-semibold"]}>{bar.name}</span>
          <span class="tick">{bar.gloss}</span>
        </p>
        <div class="flex items-center gap-1.5">
          <div
            class={[
              "shrink-0",
              bar.copy ? "h-2" : "h-[17px]",
              bar.value === undefined && "border border-axis",
            ]}
            style:width="{x(bar.value ?? max)}px"
            style:background-color={bar.value === undefined
              ? undefined
              : bar.copy
                ? COLOUR.context
                : COLOUR.named}
          ></div>
          <span class={bar.copy ? "tick" : "mark-label font-semibold tabular-nums"}
            >{bar.value === undefined ? "?" : formatCount(bar.value)}</span
          >
          <span class="tick">{bar.after}</span>
        </div>
        {#if at?.row === row}
          <div class="absolute inset-x-0 top-full h-0">
            <Tip x={at.x} y={0} {width} height={0}>
              <TipRows title={bar.name} rows={bar.tip} />
            </Tip>
          </div>
        {/if}
      </li>
    {/each}
  </ul>
  <div class="h-6">
    <Chart
      data={[]}
      xScale={scaleLinear()}
      xDomain={[0, max]}
      padding={{ right: margin, bottom: 22 }}
    >
      <Svg>
        <Axis
          placement="bottom"
          rule
          ticks={x.ticks(4).filter(Number.isInteger)}
          format={formatCount}
          classes={{ tickLabel: "tick" }}
        />
      </Svg>
    </Chart>
  </div>
</div>
