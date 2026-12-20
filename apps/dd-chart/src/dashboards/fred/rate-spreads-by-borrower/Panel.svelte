<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatPercent, formatSigned } from "../format";
  import Tip from "../Tip.svelte";
  import { formatBp, formatQuarter, type Panel, type Quarter, type Role } from "./model";

  // One panel of spread lines on the y scale every panel shares. The quarter under the pointer (or
  // the keyboard's cursor) is shared too: each panel rules it, the one in use shows the tooltip.
  let {
    panel,
    quarters,
    domain,
    active = $bindable(),
  }: {
    panel: Panel;
    quarters: readonly Quarter[];
    domain: readonly [number, number];
    active?: number | undefined;
  } = $props();

  const M = { top: 8, right: 78, bottom: 22, left: 46 } as const;
  // Every panel draws a basis point the same height, so a shorter range makes a shorter panel.
  const PX_PER_BP = 1.8;
  const LABEL_GAP = 12;
  /** How far the black field runs past the plot, so a line's end keeps its whole width. */
  const EDGE = 3;
  const DRAW: Readonly<Record<Role, { width: number; order: number }>> = {
    quiet: { width: 2, order: 0 },
    reference: { width: 1.5, order: 1 },
    lead: { width: 2, order: 2 },
  };
  let width = $state(0);
  // Whether this panel holds the pointer or focus, so it alone shows the tooltip.
  let here = $state(false);
  const plotW = $derived(Math.max(0, width - M.left - M.right));
  const plotH = $derived((domain[1] - domain[0]) * PX_PER_BP);
  const height = $derived(plotH + M.top + M.bottom);
  const xs = $derived(
    scaleLinear()
      .domain([0, quarters.length - 1])
      .range([0, plotW]),
  );
  const ys = $derived(scaleLinear().domain(domain).range([plotH, 0]));
  const yTicks = $derived(
    Array.from(
      { length: Math.floor(domain[1] / 20) - Math.ceil(domain[0] / 20) + 1 },
      (_, i) => (Math.ceil(domain[0] / 20) + i) * 20,
    ),
  );
  const xTicks = $derived(
    quarters.flatMap((p, i) =>
      p.quarter === 1 && (plotW >= 360 || p.year % 2 === 0) ? [{ year: p.year, i }] : [],
    ),
  );

  function path(values: Panel["lines"][number]["values"]): string {
    let d = "";
    let pen = false;
    values.forEach((v, i) => {
      if (v === undefined) pen = false;
      else {
        d += `${pen ? "L" : "M"}${xs(i).toFixed(1)},${ys(v.spread).toFixed(1)}`;
        pen = true;
      }
    });
    return d;
  }

  // Right-edge names, each with its line's colour, at the line's last quarter, pushed apart to
  // LABEL_GAP, then back up from the bottom.
  const labels = $derived.by(() => {
    const placed = panel.lines
      .map((line) => {
        const last = line.values.findLast((v) => v !== undefined);
        return { line, y: last === undefined ? plotH : ys(last.spread) };
      })
      .toSorted((a, b) => a.y - b.y);
    for (let i = 1; i < placed.length; i++) {
      const [prev, now] = [placed[i - 1], placed[i]];
      if (prev && now) now.y = Math.max(now.y, prev.y + LABEL_GAP);
    }
    for (let i = placed.length - 1; i >= 0; i--) {
      const [now, next] = [placed[i], placed[i + 1]];
      if (now) now.y = Math.min(now.y, next ? next.y - LABEL_GAP : plotH);
    }
    return placed;
  });

  const at = $derived.by(() => {
    const quarter = active === undefined ? undefined : quarters[active];
    if (active === undefined || quarter === undefined) return undefined;
    const i = active;
    const rows = panel.lines
      .flatMap((line) => {
        const v = line.values[i];
        return v === undefined ? [] : [{ line, ...v }];
      })
      .toSorted((a, b) => b.spread - a.spread);
    return { i, quarter, rows };
  });

  function move(e: PointerEvent) {
    const box = (
      e.currentTarget instanceof Element ? e.currentTarget : undefined
    )?.getBoundingClientRect();
    if (!box) return;
    const x = e.clientX - box.left - M.left;
    here = true;
    active = Math.round(xs.invert(Math.max(0, Math.min(plotW, x))));
  }

  function key(e: KeyboardEvent) {
    if (e.key === "Escape" && active !== undefined) {
      active = undefined;
      e.preventDefault();
      return;
    }
    const steps: Readonly<Record<string, number>> = {
      ArrowLeft: -1,
      ArrowRight: 1,
      PageUp: -4,
      PageDown: 4,
    };
    const step = steps[e.key];
    if (step === undefined) return;
    e.preventDefault();
    here = true;
    active = Math.max(0, Math.min(quarters.length - 1, (active ?? quarters.length) + step));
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
        aria-label="{panel.title}: mean spread over the best-priced borrower by quarter, in basis points. Arrow keys move between quarters, Esc leaves."
        aria-valuemin={0}
        aria-valuemax={quarters.length - 1}
        aria-valuenow={at?.i ?? quarters.length - 1}
        aria-valuetext={at === undefined
          ? undefined
          : `${formatQuarter(at.quarter)}: ${at.rows.map((r) => `${r.line.label} ${formatBp(r.spread)}`).join(", ")}`}
        tabindex="0"
        class="block touch-none outline-none select-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
        onpointermove={move}
        onpointerleave={() => {
          here = false;
          active = undefined;
        }}
        onkeydown={key}
        onblur={() => {
          here = false;
          active = undefined;
        }}
      >
        <g transform="translate({M.left},{M.top})">
          {#each yTicks as t (t)}
            <text x={-8} y={ys(t)} dy="0.32em" text-anchor="end" font-size="11" fill={ink.secondary}
              >{formatSigned(t)}{t === yTicks.at(-1) ? " bp" : ""}</text
            >
          {/each}
          {#each xTicks as t (t.year)}
            <line x1={xs(t.i)} x2={xs(t.i)} y1={plotH + EDGE} y2={plotH + 6} stroke={ink.axis} />
            <text
              x={xs(t.i)}
              y={plotH + 18}
              text-anchor="middle"
              font-size="11"
              fill={ink.secondary}>{t.year}</text
            >
          {/each}
          <g class={panel.ordered ? "on-black" : undefined}>
            {#if panel.ordered}
              <rect
                x={-EDGE}
                y={-EDGE}
                width={plotW + 2 * EDGE}
                height={plotH + 2 * EDGE}
                fill={ink.surface}
              />
            {/if}
            {#each yTicks as t (t)}
              <line
                x1={0}
                x2={plotW}
                y1={ys(t)}
                y2={ys(t)}
                stroke={t === 0 ? ink.axis : ink.hairline}
              />
            {/each}
            {#if at !== undefined}
              <line
                x1={xs(at.i)}
                x2={xs(at.i)}
                y1={0}
                y2={plotH}
                stroke={ink.mixed}
                stroke-dasharray={here ? undefined : "2 3"}
              />
            {/if}
            <!-- Quiet lines underneath, lead lines on top. -->
            {#each panel.lines.toSorted((a, b) => DRAW[a.role].order - DRAW[b.role].order) as line (line.id)}
              <path
                d={path(line.values)}
                fill="none"
                stroke={line.colour}
                stroke-width={DRAW[line.role].width}
                stroke-linejoin="round"
              />
            {/each}
            {#if at !== undefined}
              {#each at.rows as r (r.line.id)}
                <circle
                  cx={xs(at.i)}
                  cy={ys(r.spread)}
                  r="3.5"
                  fill={r.line.colour}
                  stroke={panel.ordered ? ink.surface : ink.primary}
                />
              {/each}
            {/if}
          </g>
          {#each labels as l (l.line.id)}
            <circle cx={plotW + 10} cy={l.y} r="3.5" fill={l.line.colour} stroke={ink.primary} />
            <text x={plotW + 18} y={l.y} dy="0.32em" font-size="11" fill={ink.primary}
              >{l.line.label}</text
            >
          {/each}
        </g>
      </svg>
      {#if at !== undefined && here}
        <Tip x={M.left + xs(at.i)} y={M.top + plotH / 2} {width} {height}>
          <p class="font-semibold">{formatQuarter(at.quarter)}</p>
          <p class="text-secondary">
            Best-priced borrower {formatPercent(at.quarter.base)}
          </p>
          <table class="mt-1 w-full">
            <tbody>
              {#each at.rows as r (r.line.id)}
                <tr>
                  <td class="pr-2 whitespace-nowrap">
                    <span class="inline-flex items-center gap-1.5">
                      <span
                        class="size-2.5 rounded-full border border-ink"
                        style:background={r.line.colour}
                      ></span>
                      {r.line.label}
                    </span>
                  </td>
                  <td class="text-right font-semibold whitespace-nowrap tabular-nums"
                    >{formatBp(r.spread)}</td
                  >
                  <td class="pl-2 text-right whitespace-nowrap text-secondary tabular-nums"
                    >{formatPercent(r.rate)}</td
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
