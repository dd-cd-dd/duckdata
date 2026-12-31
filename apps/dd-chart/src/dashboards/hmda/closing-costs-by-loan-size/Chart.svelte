<script lang="ts">
  // Two panels on one log axis of loan amount: the closing costs in dollars, and the same costs as a
  // percent of the loan. One line per loan type at the median; the tooltip adds its middle half.
  // Hovering either panel (or focusing it and using the arrow keys) reads both at that band.
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatAmount, formatCompact, formatDollars, formatPercent } from "../format";
  import { beside, FOCUS, pointing } from "../ui";
  import Tip from "../Tip.svelte";
  import type { Band, Costs } from "./load";

  let { costs }: { costs: Costs } = $props();

  /** `steps`: about how many the y axis is cut into. */
  const PANELS = [
    {
      reading: "dollars",
      title: "Total loan costs",
      steps: 3,
      tick: formatAmount,
      format: formatDollars,
    },
    {
      reading: "percent",
      title: "Costs as a share of the loan",
      steps: 5,
      tick: (v: number) => formatPercent(v),
      format: (v: number) => formatPercent(v, 2),
    },
  ] as const;

  let width = $state(0);
  const wide = $derived(width >= 720);
  const panelWidth = $derived(wide ? (width - 24) / 2 : width);
  const height = $derived(wide ? 360 : 300);
  const pad = { top: 32, right: 84, bottom: 50, left: 44 };

  const smallest = $derived(Math.min(...costs.all.map((b) => b.from)));
  const largest = $derived(Math.max(...costs.all.map((b) => b.to)));
  const x = $derived(
    scaleLog()
      .domain([smallest, largest])
      .range([pad.left, Math.max(pad.left + 1, panelWidth - pad.right)]),
  );
  const xTicks = $derived(
    (panelWidth < 450
      ? [50e3, 200e3, 1e6, 5e6]
      : [50e3, 100e3, 200e3, 500e3, 1e6, 2e6, 5e6]
    ).filter((t) => t >= smallest && t <= largest),
  );
  /** Each panel with its scale, from 0 to its highest median, and its lines' names. */
  const panels = $derived(
    PANELS.map((panel) => {
      const mid = (b: Band) => b[panel.reading].mid;
      const y = scaleLinear()
        .domain([0, Math.max(...costs.lines.flatMap((l) => l.bands.map(mid)))])
        .nice(5)
        .range([height - pad.bottom, pad.top]);
      // Each name is at the end of its line, a little high where another line goes on further, and
      // pushed down where it would touch the name above.
      const names = costs.lines
        .flatMap(({ label, bands }) =>
          bands.slice(-1).map((b) => ({
            label,
            x: x(b.amount) + 6,
            y: y(mid(b)) - (b.bin === costs.all.at(-1)?.bin ? 0 : 6),
          })),
        )
        .toSorted((a, b) => a.y - b.y);
      names.forEach((here, i) => {
        const above = names[i - 1];
        if (above && Math.abs(here.x - above.x) < 80) here.y = Math.max(here.y, above.y + 14);
      });
      return { ...panel, mid, y, names };
    }),
  );

  /** The band under the pointer or the keys, as its place in the all-loans list. */
  let active = $state<number>();
  const shown = $derived(active === undefined ? undefined : costs.all[active]);

  function point(e: PointerEvent & { currentTarget: SVGSVGElement }) {
    const px = e.clientX - e.currentTarget.getBoundingClientRect().left;
    const away = costs.all.map((b) => Math.abs(x(b.amount) - px));
    active = away.indexOf(Math.min(...away));
  }

  function onkeydown(e: KeyboardEvent) {
    const last = costs.all.length - 1;
    const moves: Partial<Record<string, number>> = {
      ArrowLeft: Math.max(0, (active ?? 0) - 1),
      ArrowRight: Math.min(last, (active ?? -1) + 1),
      Home: 0,
      End: last,
    };
    const next = moves[e.key];
    if (next === undefined) return;
    e.preventDefault();
    active = next;
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <div class={wide ? "flex gap-6" : "space-y-4"}>
      {#each panels as { reading, title, steps, tick, format, mid, y, names } (reading)}
        <div class="relative">
          <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
          <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
          <svg
            width={panelWidth}
            {height}
            role="application"
            tabindex="0"
            aria-label="{title} by loan amount, the median and middle half of each loan type; arrow keys step through the loan amounts"
            class={FOCUS}
            {...pointing(() => (active = undefined), point)}
            {onkeydown}
          >
            <text x="0" y="12" class="axis-title">{title}</text>
            {#each y.ticks(steps) as t (t)}
              <line
                x1={pad.left}
                x2={panelWidth - pad.right}
                y1={y(t)}
                y2={y(t)}
                stroke={t === 0 ? ink.axis : ink.hairline}
              />
              <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick"
                >{tick(t)}</text
              >
            {/each}
            {#each xTicks as t (t)}
              <line
                x1={x(t)}
                x2={x(t)}
                y1={height - pad.bottom}
                y2={height - pad.bottom + 4}
                stroke={ink.axis}
              />
              <text x={x(t)} y={height - pad.bottom + 18} text-anchor="middle" class="tick"
                >{formatAmount(t)}</text
              >
            {/each}
            <text
              x={(pad.left + panelWidth - pad.right) / 2}
              y={height - 6}
              text-anchor="middle"
              class="axis-title">Loan amount</text
            >
            {#if shown}
              <line
                x1={x(shown.amount)}
                x2={x(shown.amount)}
                y1={pad.top}
                y2={height - pad.bottom}
                stroke={ink.secondary}
              />
            {/if}
            {#each costs.lines as { key, stroke, bands } (key)}
              <polyline
                points={bands.map((b) => `${String(x(b.amount))},${String(y(mid(b)))}`).join(" ")}
                fill="none"
                {stroke}
                stroke-width="2"
                stroke-linejoin="round"
              />
              {#each bands.filter((b) => b.bin === shown?.bin) as b (b.bin)}
                <circle cx={x(b.amount)} cy={y(mid(b))} r="4" fill={stroke} />
              {/each}
            {/each}
            {#each names as name (name.label)}
              <text x={name.x} y={name.y} dy="0.32em" class="mark-label" fill={ink.primary}
                >{name.label}</text
              >
            {/each}
          </svg>
          {#if shown}
            <Tip
              {...beside(x(shown.amount), panelWidth)}
              top={24}
              title="Loans of {formatAmount(shown.from)} to {formatAmount(shown.to)}"
              sub="Median, middle half and number of loans"
              facts={costs.lines.map(({ label, stroke, bands }) => {
                const b = bands.find((c) => c.bin === shown.bin);
                return {
                  label,
                  colour: stroke,
                  strong: b !== undefined,
                  value: b ? format(mid(b)) : "–",
                  aside: b
                    ? `${format(b[reading].low)}–${format(b[reading].high)} · ${formatCompact(b.loans)}`
                    : "too few loans",
                };
              })}
            />
          {/if}
        </div>
      {/each}
    </div>
  {/if}
</div>
