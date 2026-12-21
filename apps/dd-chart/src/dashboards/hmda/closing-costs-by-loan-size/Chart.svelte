<script lang="ts">
  // Two panels on one log axis of loan amount: the closing costs in dollars, and the same costs as a
  // percent of the loan. One line per loan type at the median; the tooltip adds its middle half.
  // Hovering either panel (or focusing it and using the arrow keys) reads every type at that band.
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatAmount, formatCompact, formatDollars, formatPercent } from "../format";
  import { FOCUS } from "../ui";
  import Tip from "../Tip.svelte";
  import { KINDS, type Band, type Costs } from "./load";

  let { costs }: { costs: Costs } = $props();

  type Reading = "dollars" | "percent";
  /** `steps`: about how many the y axis is cut into. */
  const PANELS: readonly {
    readonly reading: Reading;
    readonly title: string;
    readonly steps: number;
  }[] = [
    { reading: "dollars", title: "Total loan costs", steps: 3 },
    { reading: "percent", title: "Costs as a share of the loan", steps: 5 },
  ];

  let width = $state(0);
  const wide = $derived(width >= 720);
  const panelWidth = $derived(wide ? (width - 24) / 2 : width);
  const height = $derived(wide ? 360 : 300);
  const pad = { top: 32, right: 84, bottom: 50, left: 44 };

  const drawn = $derived(
    KINDS.flatMap((k) => (costs.lines.get(k.key) ?? []).map((b) => ({ k, b }))),
  );
  const x = $derived(
    scaleLog()
      .domain([Math.min(...drawn.map((d) => d.b.from)), Math.max(...drawn.map((d) => d.b.to))])
      .range([pad.left, Math.max(pad.left + 1, panelWidth - pad.right)]),
  );
  /** 1, 2, 5 steps; narrow, tens. */
  const xTicks = $derived(
    (wide ? [50e3, 100e3, 200e3, 500e3, 1e6, 2e6, 5e6] : [50e3, 500e3, 5e6]).filter((t) => {
      const [lo, hi] = x.domain();
      return lo !== undefined && hi !== undefined && t >= lo && t <= hi;
    }),
  );
  /** Each reading's scale, from 0 to its highest median. */
  const scale = (reading: Reading) =>
    scaleLinear()
      .domain([0, Math.max(...drawn.map((d) => d.b[reading].mid))])
      .nice(5)
      .range([height - pad.bottom, pad.top]);
  const y = $derived({ dollars: scale("dollars"), percent: scale("percent") });
  const format = (reading: Reading, v: number): string =>
    reading === "dollars" ? formatDollars(v) : formatPercent(v, 2);
  const tickLabel = (reading: Reading, v: number): string =>
    reading === "dollars" ? formatAmount(v) : formatPercent(v);

  function path(reading: Reading, bands: readonly Band[]) {
    const yy = y[reading];
    return `M${bands.map((b) => `${x(b.amount).toFixed(1)},${yy(b[reading].mid).toFixed(1)}`).join("L")}`;
  }

  /** The band under the pointer or the keys: a bin of the all-loans list. */
  let active = $state<number>();
  let over = $state<Reading>("dollars");
  const bins = $derived(costs.all.filter((b) => drawn.some((d) => d.b.bin === b.bin)));
  const shown = $derived(bins.find((b) => b.bin === active));

  function point(e: PointerEvent, reading: Reading) {
    const svg = e.currentTarget;
    if (!(svg instanceof SVGSVGElement)) return;
    const px = e.clientX - svg.getBoundingClientRect().left;
    let best: Band | undefined;
    for (const b of bins)
      if (best === undefined || Math.abs(x(b.amount) - px) < Math.abs(x(best.amount) - px))
        best = b;
    active = best?.bin;
    over = reading;
  }

  function onkeydown(e: KeyboardEvent, reading: Reading) {
    const i = bins.findIndex((b) => b.bin === active);
    const moves: Partial<Record<string, Band>> = {
      ArrowLeft: bins[Math.max(0, i - 1)],
      ArrowRight: bins[i < 0 ? 0 : Math.min(bins.length - 1, i + 1)],
      Home: bins[0],
      End: bins.at(-1),
    };
    const next = moves[e.key];
    if (next === undefined) return;
    e.preventDefault();
    active = next.bin;
    over = reading;
  }

  /**
   * Each type's name at the end of its median line, pushed apart where two are within a line. Beside
   * a line that goes on further, it sits a little high, clear of it.
   */
  function labels(reading: Reading) {
    const yy = y[reading];
    const end = Math.max(...drawn.map((d) => d.b.amount));
    const placed = KINDS.flatMap((k) => {
      const last = costs.lines.get(k.key)?.at(-1);
      return last === undefined
        ? []
        : [
            {
              k,
              x: x(last.amount) + 6,
              y: yy(last[reading].mid) - (last.amount < end ? 6 : 0),
            },
          ];
    }).toSorted((a, b) => a.y - b.y);
    for (let i = 1; i < placed.length; i++) {
      const [above, here] = [placed[i - 1], placed[i]];
      if (above && here && here.y - above.y < 14 && Math.abs(here.x - above.x) < 80)
        here.y = above.y + 14;
    }
    return placed;
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <div class={wide ? "flex gap-6" : "space-y-4"}>
      {#each PANELS as panel (panel.reading)}
        {@const yy = y[panel.reading]}
        <div class="relative">
          <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
          <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
          <svg
            width={panelWidth}
            {height}
            role="application"
            tabindex="0"
            aria-label="{panel.title} by loan amount, the median and middle half of each loan type; arrow keys step through the loan amounts"
            class={FOCUS}
            onpointermove={(e) => {
              point(e, panel.reading);
            }}
            onpointerleave={() => (active = undefined)}
            onkeydown={(e) => {
              onkeydown(e, panel.reading);
            }}
            onblur={() => (active = undefined)}
          >
            <text x="0" y="12" class="axis-title">{panel.title}</text>
            {#each yy.ticks(panel.steps) as t (t)}
              <line
                x1={pad.left}
                x2={panelWidth - pad.right}
                y1={yy(t)}
                y2={yy(t)}
                stroke={t === 0 ? ink.axis : ink.hairline}
              />
              <text x={pad.left - 6} y={yy(t)} dy="0.32em" text-anchor="end" class="tick"
                >{tickLabel(panel.reading, t)}</text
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
            {#each KINDS as k (k.key)}
              <path
                d={path(panel.reading, costs.lines.get(k.key) ?? [])}
                fill="none"
                stroke={k.stroke}
                stroke-width="2"
                stroke-linejoin="round"
              />
            {/each}
            {#each labels(panel.reading) as l (l.k.key)}
              <text x={l.x} y={l.y} dy="0.32em" class="mark-label" fill={ink.primary}
                >{l.k.label}</text
              >
            {/each}
            {#if shown}
              <line
                x1={x(shown.amount)}
                x2={x(shown.amount)}
                y1={pad.top}
                y2={height - pad.bottom}
                stroke={ink.secondary}
                stroke-width="1"
              />
              {#each KINDS as k (k.key)}
                {@const b = costs.lines.get(k.key)?.find((c) => c.bin === shown.bin)}
                {#if b}
                  <circle cx={x(b.amount)} cy={yy(b[panel.reading].mid)} r="4" fill={k.stroke} />
                {/if}
              {/each}
            {/if}
          </svg>
          {#if shown && over === panel.reading}
            <Tip
              {...x(shown.amount) > panelWidth / 2 ? { left: pad.left + 4 } : { right: 0 }}
              top={24}
              title="Loans of {formatAmount(shown.from)} to {formatAmount(shown.to)}"
            >
              <table>
                <thead class="text-secondary">
                  <tr>
                    <th></th>
                    <th class="pl-3 text-right font-normal">Median</th>
                    <th class="pl-3 text-right font-normal">Of loan</th>
                    <th class="pl-3 text-right font-normal">Middle half</th>
                    <th class="pl-3 text-right font-normal">Loans</th>
                  </tr>
                </thead>
                <tbody>
                  {#each KINDS as k (k.key)}
                    {@const b = costs.lines.get(k.key)?.find((c) => c.bin === shown.bin)}
                    <tr>
                      <td>
                        <span
                          class="mr-1.5 inline-block size-2.5 rounded-[2px] align-[-1px]"
                          style:background-color={k.stroke}
                        ></span>{k.label}
                      </td>
                      {#if b}
                        <td class="pl-3 text-right font-semibold">{formatDollars(b.dollars.mid)}</td
                        >
                        <td class="pl-3 text-right font-semibold"
                          >{formatPercent(b.percent.mid, 2)}</td
                        >
                        <td class="pl-3 text-right text-secondary"
                          >{format(panel.reading, b[panel.reading].low)}–{format(
                            panel.reading,
                            b[panel.reading].high,
                          )}</td
                        >
                        <td class="pl-3 text-right text-secondary">{formatCompact(b.loans)}</td>
                      {:else}
                        <td class="pl-3 text-right text-secondary" colspan="4">too few loans</td>
                      {/if}
                    </tr>
                  {/each}
                </tbody>
              </table>
            </Tip>
          {/if}
        </div>
      {/each}
    </div>
  {/if}
</div>
