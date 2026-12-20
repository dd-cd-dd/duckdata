<script lang="ts">
  // Two panels on one log axis of loan amount: the closing costs in dollars, and the same costs as a
  // percent of the loan. One line per loan type at the median; the tooltip adds its middle half.
  // Hovering either panel (or focusing it and using the arrow keys) reads every type at that band.
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatAmount, formatCompact, formatDollars, formatPercent } from "../format";
  import { FOCUS } from "../ui";
  import Tip from "../Tip.svelte";
  import { KINDS, nearest, type Band, type Costs } from "./load";

  let { costs }: { costs: Costs } = $props();

  type Reading = "dollars" | "percent";
  const PANELS: readonly { readonly reading: Reading; readonly title: string }[] = [
    { reading: "dollars", title: "Total loan costs, dollars" },
    { reading: "percent", title: "As a percent of the loan" },
  ];

  let width = $state(0);
  const wide = $derived(width >= 720);
  const panelWidth = $derived(wide ? (width - 24) / 2 : width);
  const height = $derived(wide ? 340 : 280);
  const pad = { top: 28, right: 92, bottom: 30, left: 48 };

  const drawn = $derived(
    KINDS.flatMap((k) => (costs.lines.get(k.key) ?? []).map((b) => ({ k, b }))),
  );
  const x = $derived(
    scaleLog()
      .domain([Math.min(...drawn.map((d) => d.b.from)), Math.max(...drawn.map((d) => d.b.to))])
      .range([pad.left, Math.max(pad.left + 1, panelWidth - pad.right)]),
  );
  const xTicks = $derived(
    [50e3, 100e3, 200e3, 500e3, 1e6, 2e6, 5e6].filter((t) => {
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

  /** Each type's name at the end of its median line, pushed apart where two are within a line. */
  function labels(reading: Reading) {
    const yy = y[reading];
    const placed = KINDS.flatMap((k) => {
      const last = costs.lines.get(k.key)?.at(-1);
      return last === undefined ? [] : [{ k, x: x(last.amount) + 6, y: yy(last[reading].mid) }];
    }).toSorted((a, b) => a.y - b.y);
    for (let i = 1; i < placed.length; i++) {
      const [above, here] = [placed[i - 1], placed[i]];
      if (above && here && here.y - above.y < 14 && Math.abs(here.x - above.x) < 80)
        here.y = above.y + 14;
    }
    return placed;
  }

  /**
   * The dollars a conventional loan would cost if its costs kept the share they take of a $100k
   * loan: the curve the flat-ish lines are read against, cut where it leaves the panel's top.
   */
  const pace = $derived.by(() => {
    const at = nearest(costs.lines.get("conventional") ?? [], 100_000);
    const yy = y.dollars;
    if (at === undefined) return undefined;
    const rate = at.dollars.mid / at.amount;
    const [lo = at.amount, hi = at.amount] = x.domain();
    const top = Math.min(hi, (yy.domain()[1] ?? 0) / rate);
    const steps = Array.from({ length: 41 }, (_, i) => lo * (top / lo) ** (i / 40));
    return {
      d: `M${steps.map((a) => `${x(a).toFixed(1)},${yy(a * rate).toFixed(1)}`).join("L")}`,
      end: { x: x(top), y: yy(top * rate) },
    };
  });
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
            <text x={pad.left} y={12} font-size="12" font-weight="600" fill={ink.primary}
              >{panel.title}</text
            >
            {#each yy.ticks(5) as t (t)}
              <line
                x1={pad.left}
                x2={panelWidth - pad.right}
                y1={yy(t)}
                y2={yy(t)}
                stroke={t === 0 ? ink.axis : ink.hairline}
              />
              <text
                x={pad.left - 6}
                y={yy(t)}
                dy="0.32em"
                text-anchor="end"
                font-size="11"
                fill={ink.secondary}>{tickLabel(panel.reading, t)}</text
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
              <text
                x={x(t)}
                y={height - pad.bottom + 16}
                text-anchor="middle"
                font-size="11"
                fill={ink.secondary}>{formatAmount(t)}</text
              >
            {/each}
            <text
              x={panelWidth - pad.right}
              y={height - 2}
              text-anchor="end"
              font-size="11"
              fill={ink.secondary}>Loan amount</text
            >
            {#if pace && panel.reading === "dollars"}
              <path
                d={pace.d}
                fill="none"
                stroke={ink.mixed}
                stroke-width="1.5"
                stroke-dasharray="4 3"
              />
              <text
                x={pace.end.x - 6}
                y={pace.end.y + 4}
                dy="0.71em"
                text-anchor="end"
                font-size="11"
                fill={ink.secondary}>If costs kept pace with the loan</text
              >
            {/if}
            {#each KINDS as k (k.key)}
              <path
                d={path(panel.reading, costs.lines.get(k.key) ?? [])}
                fill="none"
                stroke={ink.primary}
                stroke-width="3.5"
                stroke-linejoin="round"
              />
              <path
                d={path(panel.reading, costs.lines.get(k.key) ?? [])}
                fill="none"
                stroke={k.stroke}
                stroke-width="2"
                stroke-linejoin="round"
              />
            {/each}
            {#each labels(panel.reading) as l (l.k.key)}
              <text x={l.x} y={l.y} dy="0.32em" font-size="12" fill={ink.primary}>{l.k.label}</text>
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
                  <circle
                    cx={x(b.amount)}
                    cy={yy(b[panel.reading].mid)}
                    r="4"
                    fill={k.stroke}
                    stroke={ink.primary}
                  />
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
                          class="mr-1.5 inline-block size-2.5 rounded-[2px] border border-ink align-[-1px]"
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
