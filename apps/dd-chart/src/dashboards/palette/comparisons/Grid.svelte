<script lang="ts">
  import { scaleBand } from "d3-scale";
  import { Chart, Layer, Rect, Text } from "layerchart";
  import { palette } from "../palette.svelte";
  import { closest, named, pairsOf } from "./pairs";

  // Every pair once, as a staircase whose steps name its columns and rows: the seven colours, then
  // the page and font colours, so the last two rows are the palette against those.
  const STEP = 68;
  const colours = $derived(named(palette.colors));
  const all = $derived([
    ...colours,
    { name: "Page", hex: palette.page },
    { name: "Font", hex: palette.ink },
  ]);
  const names = $derived(all.map((c) => c.name));
  const pairs = $derived(pairsOf(all));
  /** The closest two of the palette, then the colour closest to the page and the one to the font. */
  const ringed = $derived([
    closest(pairsOf(colours)),
    ...["Page", "Font"].map((name) =>
      closest(pairs.filter((p) => p.b.name === name && p.a.name !== "Page")),
    ),
  ]);
  const isRinged = (a: string, b: string) => ringed.some((p) => p?.a.name === a && p.b.name === b);
</script>

<div class="relative">
  <p class="mb-3 max-w-xl text-sm lg:absolute lg:top-0 lg:right-0 lg:w-1/2">
    Each box holds two colours edge to edge: the one its column ends in on the left, the one its row
    ends in on the right. Under it, <strong>their distance (ΔE, CIEDE2000)</strong> and then their difference
    in lightness (ΔL, of 100). Outlined: the palette's closest two, the colour closest to the page, and
    the colour closest to the font and marker colour.
  </p>
  <div style:height="{STEP * all.length}px">
    <Chart>
      {#snippet children({ context })}
        {@const x = scaleBand(names, [0, context.width]).paddingInner(0.1)}
        {@const y = scaleBand(names, [0, context.height])}
        {@const w = x.bandwidth()}
        {@const roomy = w >= 56}
        <Layer type="svg">
          {#each all as { name, hex } (name)}
            {@const [left, top] = [x(name) ?? 0, y(name) ?? 0]}
            <g data-colour={name}>
              <Rect x={left} y={top} width={w} height={30} fill={hex} stroke="var(--rule)" />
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
            <g data-pair="{a.name} {b.name}">
              <Rect x={left} y={top} width={w / 2} height={30} fill={a.hex} />
              <Rect x={left + w / 2} y={top} width={w / 2} height={30} fill={b.hex} />
              <Rect
                x={left}
                y={top}
                width={w}
                height={30}
                fill="none"
                stroke={isRinged(a.name, b.name) ? palette.ink : "var(--rule)"}
                strokeWidth={isRinged(a.name, b.name) ? 3 : 1}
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
