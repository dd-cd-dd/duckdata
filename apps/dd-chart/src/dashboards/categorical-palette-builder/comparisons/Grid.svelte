<script lang="ts">
  import { scaleBand } from "d3-scale";
  import { Chart, Layer, Rect, Text } from "layerchart";
  import { ink } from "../../../palette";
  import { palette } from "../../palette/palette.svelte";
  import { closest, named, pairsOf } from "./pairs";

  // Every pair once, as a staircase whose steps name its columns and rows.
  const STEP = 68;
  const colours = $derived(named(palette.colors));
  const names = $derived(colours.map((c) => c.name));
  const pairs = $derived(pairsOf(colours));
  const worst = $derived(closest(pairs));
</script>

<div class="font-chart relative">
  <p class="mb-3 max-w-xl text-sm lg:absolute lg:top-0 lg:right-0 lg:w-1/2">
    Each box holds two colours edge to edge: the one its column ends in on the left, the one its row
    ends in on the right. Under it, <strong>their distance (ΔE, CIEDE2000)</strong> and then their difference
    in lightness (ΔL, of 100). Outlined: the closest two.
  </p>
  <div style:height="{STEP * colours.length}px">
    <Chart>
      {#snippet children({ context })}
        {@const x = scaleBand(names, [0, context.width]).paddingInner(0.1)}
        {@const y = scaleBand(names, [0, context.height])}
        {@const w = x.bandwidth()}
        {@const roomy = w >= 56}
        <Layer type="svg">
          {#each colours as { name, hex } (name)}
            {@const [left, top] = [x(name) ?? 0, y(name) ?? 0]}
            <g data-colour={name}>
              <Rect x={left} y={top} width={w} height={30} fill={hex} stroke={ink.hairline} />
              <Text
                x={left}
                y={top + 44}
                value={name}
                fontSize={roomy ? 13 : 11}
                font-weight="600"
              />
              {#if roomy}
                <Text x={left} y={top + 58} value={hex} fontSize={11} class="font-mono" />
              {/if}
            </g>
          {/each}
          {#each pairs as { a, b, distance, lightness } (`${a.name} ${b.name}`)}
            {@const [left, top] = [x(a.name) ?? 0, y(b.name) ?? 0]}
            {@const ringed = a.name === worst?.a.name && b.name === worst.b.name}
            <g data-pair="{a.name} {b.name}">
              <Rect x={left} y={top} width={w / 2} height={30} fill={a.hex} />
              <Rect x={left + w / 2} y={top} width={w / 2} height={30} fill={b.hex} />
              <Rect
                x={left}
                y={top}
                width={w}
                height={30}
                fill="none"
                stroke={ringed ? palette.ink : ink.hairline}
                strokeWidth={ringed ? 3 : 1}
              />
              <Text
                x={left}
                y={top + 44}
                value={distance.toFixed(1)}
                fontSize={roomy ? 13 : 11}
                font-weight="600"
                class="tabular-nums"
              />
              <Text
                x={left}
                y={top + 58}
                value="{roomy ? 'ΔL ' : ''}{lightness.toFixed(1)}"
                fontSize={11}
                class="tabular-nums"
              />
            </g>
          {/each}
        </Layer>
      {/snippet}
    </Chart>
  </div>
</div>
