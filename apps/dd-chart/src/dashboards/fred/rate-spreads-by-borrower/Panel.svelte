<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import Field from "../Field.svelte";
  import { formatPercent, formatSigned } from "../format";
  import { pointing } from "../pointer";
  import Tip from "../Tip.svelte";
  import type { Panel, Quarter } from "./load";

  let {
    panel,
    quarters,
    active = $bindable(),
  }: {
    panel: Panel;
    quarters: readonly Quarter[];
    active: { readonly i: number; readonly title: string } | undefined;
  } = $props();

  const M = { top: 30, right: 98, bottom: 24, left: 34 } as const;
  const PX_PER_BP = 1.8;
  const LABEL_GAP = TEXT.markLabel + 2;
  let width = $state(0);
  const plotW = $derived(Math.max(0, width - M.left - M.right));
  // Every panel has the same top and the same height per basis point, but its own bottom: the
  // credit panels never go below 0.
  const yTicks = $derived.by(() => {
    const own = quarters.flatMap((q) => panel.lines.map((l) => q.spreads.get(l.id) ?? 0));
    const low = Math.floor(Math.min(0, ...own) / 20);
    const high = Math.ceil(Math.max(...quarters.flatMap((q) => [...q.spreads.values()])) / 20);
    return Array.from({ length: high - low + 1 }, (_, i) => (low + i) * 20);
  });
  const plotH = $derived((yTicks.length - 1) * 20 * PX_PER_BP);
  const height = $derived(plotH + M.top + M.bottom);
  const xs = $derived(
    scaleLinear()
      .domain([0, quarters.length - 1])
      .range([0, plotW]),
  );
  const ys = $derived((bp: number) => plotH - (bp - (yTicks[0] ?? 0)) * PX_PER_BP);
  // Every year, or every other where those would touch.
  const xTicks = $derived(
    quarters.flatMap(({ year, quarter }, i) =>
      quarter === 1 && (xs(4) >= 36 || year % 2 === 1) ? [{ year, i }] : [],
    ),
  );

  // Right-edge names at each line's last value, from the lowest up, each pushed clear of the one below.
  const labels = $derived.by(() => {
    let below = plotH + LABEL_GAP;
    return panel.lines
      .flatMap((line) => {
        const last = quarters.findLast((q) => q.spreads.has(line.id))?.spreads.get(line.id);
        return last === undefined ? [] : [{ line, y: ys(last) }];
      })
      .toSorted((a, b) => b.y - a.y)
      .map(({ line, y }) => {
        below = Math.min(y, below - LABEL_GAP);
        return { line, y: below };
      });
  });

  const at = $derived.by(() => {
    const quarter = active && quarters[active.i];
    if (active === undefined || quarter === undefined) return undefined;
    const rows = panel.lines
      .flatMap((line) => {
        const spread = quarter.spreads.get(line.id);
        return spread === undefined ? [] : [{ line, spread }];
      })
      .toSorted((a, b) => b.spread - a.spread);
    return { i: active.i, here: active.title === panel.title, quarter, rows };
  });

  const read = (i: number) => {
    active = { i: Math.max(0, Math.min(quarters.length - 1, i)), title: panel.title };
  };
  const leave = () => {
    active = undefined;
  };

  function key(e: KeyboardEvent) {
    const steps: Readonly<Record<string, number>> = {
      ArrowLeft: -1,
      ArrowRight: 1,
      PageUp: -4,
      PageDown: 4,
    };
    const step = steps[e.key];
    if (step !== undefined) read((active?.i ?? quarters.length) + step);
    else if (e.key === "Escape" && active !== undefined) leave();
    else return;
    e.preventDefault();
  }
</script>

<figure class="space-y-1">
  <figcaption class="text-sm font-medium">{panel.title}</figcaption>
  <div class="relative" bind:clientWidth={width}>
    {#if width > 0}
      <svg
        {width}
        {height}
        role="slider"
        aria-label="{panel.title}: mean spread over the benchmark by quarter, in basis points. Arrow keys move between quarters, Esc leaves."
        aria-valuemin={0}
        aria-valuemax={quarters.length - 1}
        aria-valuenow={at?.i ?? quarters.length - 1}
        aria-valuetext={at === undefined
          ? undefined
          : `${at.quarter.label}: ${at.rows.map((r) => `${r.line.label} ${formatSigned(r.spread)} bp`).join(", ")}`}
        tabindex="0"
        class="block touch-pan-y select-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
        onkeydown={key}
        {...pointing((x) => {
          read(Math.round(xs.invert(x - M.left)));
        }, leave)}
      >
        <g transform="translate({M.left},{M.top})">
          <text x={-M.left} y="-14" class="axis-title">Basis points over the benchmark</text>
          {#each yTicks as t (t)}
            <text x={-10} y={ys(t)} dy="0.32em" text-anchor="end" class="tick"
              >{formatSigned(t)}</text
            >
          {/each}
          {#each xTicks as t (t.year)}
            <text x={xs(t.i)} y={plotH + 20} text-anchor="middle" class="tick">{t.year}</text>
          {/each}
          {#each labels as l (l.line.id)}
            <text x={plotW + 18} y={l.y} dy="0.32em" class="mark-label" fill={ink.primary}
              >{l.line.label}</text
            >
          {/each}
          {#if panel.field}
            <!-- Out to the names' dots, which are in the lines' colours. -->
            <Field width={plotW} height={plotH} out={15}>{@render marks()}</Field>
          {:else}
            {@render marks()}
          {/if}
        </g>
        {#snippet marks()}
          {#each yTicks as t (t)}
            <line x2={plotW} y1={ys(t)} y2={ys(t)} stroke={t === 0 ? ink.axis : ink.hairline} />
          {/each}
          {#each xTicks as t (t.year)}
            <line x1={xs(t.i)} x2={xs(t.i)} y1={plotH} y2={plotH + 5} stroke={ink.axis} />
          {/each}
          {#if at !== undefined}
            <line
              x1={xs(at.i)}
              x2={xs(at.i)}
              y2={plotH}
              stroke={ink.mixed}
              stroke-dasharray={at.here ? undefined : "2 3"}
            />
          {/if}
          {#each panel.lines as { id, colour } (id)}
            <polyline
              points={quarters
                .flatMap(({ spreads }, i) => {
                  const bp = spreads.get(id);
                  return bp === undefined ? [] : [`${String(xs(i))},${String(ys(bp))}`];
                })
                .join(" ")}
              fill="none"
              stroke={colour}
              stroke-width="2"
              stroke-linejoin="round"
            />
          {/each}
          {#if at !== undefined}
            {#each at.rows as r (r.line.id)}
              <circle cx={xs(at.i)} cy={ys(r.spread)} r="3.5" fill={r.line.colour} />
            {/each}
          {/if}
          {#each labels as l (l.line.id)}
            <circle cx={plotW + 9} cy={l.y} r="3.5" fill={l.line.colour} />
          {/each}
        {/snippet}
      </svg>
      {#if at?.here}
        <Tip x={M.left + xs(at.i)} y={M.top + plotH / 2} {width} {height}>
          <p class="font-semibold">{at.quarter.label}</p>
          <p class="text-secondary">Benchmark {formatPercent(at.quarter.base)}</p>
          <table class="mt-1 w-full">
            <tbody>
              {#each at.rows as r (r.line.id)}
                <tr>
                  <td class="pr-2 whitespace-nowrap">
                    <span class="inline-flex items-center gap-1.5">
                      <span class="size-2.5 rounded-full" style:background={r.line.colour}></span>
                      {r.line.label}
                    </span>
                  </td>
                  <td class="text-right font-semibold whitespace-nowrap tabular-nums"
                    >{formatSigned(r.spread)} bp</td
                  >
                  <td class="pl-2 text-right whitespace-nowrap text-secondary tabular-nums"
                    >{formatPercent(at.quarter.base + r.spread / 100)}</td
                  >
                </tr>
              {/each}
            </tbody>
          </table>
        </Tip>
      {/if}
    {/if}
  </div>
</figure>
