<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import {
    MONTHS,
    SEASON,
    diverging,
    formatChange,
    formatJobs,
    formatJobsChange,
    formatPoints,
  } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import type { Seasons } from "./model";

  let { seasons }: { seasons: Seasons } = $props();
  const uid = $props.id();

  const groups = $derived([
    { heading: "", sectors: [seasons.total] },
    { heading: "Bigger % swing than the total, by when they peak", sectors: seasons.bigger },
    { heading: "Smaller % swing, biggest first", sectors: seasons.smaller },
  ]);
  const rows = $derived(groups.flatMap((g) => g.sectors));
  const widest = $derived(Math.max(...rows.map((s) => s.swingJobs)));

  let width = $state(0);
  const narrow = $derived(width < 760);
  const labelWidth = $derived(narrow ? 128 : 270);
  const swingWidth = $derived(narrow ? 84 : 170);
  /** The longest swing bar; the rest of its column holds the label. */
  const barMax = $derived(swingWidth - 48);

  // The strip: total nonfarm's average change from the month before, as counted and as adjusted,
  // on one scale, with room above and below the bars for their labels.
  const STRIP = 96;
  let stripWidth = $state(0);
  const changes = $derived(seasons.total.months.flatMap((m) => [m.rawChange, m.adjustedChange]));
  const y = $derived(
    scaleLinear()
      .domain([Math.min(0, ...changes), Math.max(0, ...changes)])
      .range([STRIP - 15, 14]),
  );
  const col = $derived(stripWidth / 12);
  const bar = $derived(Math.max(0, Math.min(14, (col - (col < 14 ? 2 : 6)) / 2)));
  /** The month whose unadjusted change is largest: both its bars are labelled. */
  const marked = $derived(
    seasons.total.months.reduce((a, b) => (Math.abs(b.rawChange) > Math.abs(a.rawChange) ? b : a)),
  );

  /** The hovered or keyboard-chosen cell: a sector and a month 0-11, or 12 for the swing bar. */
  let active = $state.raw<{ readonly sector: Seasons["total"]; readonly col: number }>();

  function onkeydown(e: KeyboardEvent) {
    const steps: Partial<Record<string, readonly [number, number]>> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
    };
    if (e.key === "Escape") active = undefined;
    const step = steps[e.key];
    if (step === undefined) return;
    e.preventDefault();
    if (active === undefined) {
      active = { sector: seasons.total, col: 0 };
      return;
    }
    const row = Math.max(0, Math.min(rows.length - 1, rows.indexOf(active.sector) + step[0]));
    active = {
      sector: rows[row] ?? active.sector,
      col: Math.max(0, Math.min(12, active.col + step[1])),
    };
  }
</script>

<div class="font-chart space-y-2">
  <div class="flex flex-wrap items-center gap-x-4">
    <span class="axis-title">Unadjusted jobs against adjusted, {seasons.years} average</span>
    <Key scale={SEASON} />
  </div>

  <div bind:clientWidth={width}>
    <!-- An ARIA grid: every row is a subgrid of the one CSS grid. -->
    <div
      role="grid"
      aria-readonly="true"
      aria-label="For each sector and calendar month, how far unadjusted employment sits from the seasonally adjusted count, and each sector's swing in jobs; arrow keys move between cells"
      aria-activedescendant={active === undefined
        ? undefined
        : `${uid}-${active.sector.code}-${String(active.col)}`}
      tabindex="0"
      class="grid gap-0.5 text-xs outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
      style:grid-template-columns="{labelWidth}px repeat(12, minmax(0, 1fr)) {swingWidth}px"
      onpointerleave={(e) => {
        // A finger leaves as it lifts: what it tapped stays until the focus goes.
        if (e.pointerType === "mouse") active = undefined;
      }}
      {onkeydown}
      onfocusout={(e) => {
        // Focus moving onto one of its own cells (a click) keeps the chosen cell.
        if (!(e.relatedTarget instanceof Node && e.currentTarget.contains(e.relatedTarget)))
          active = undefined;
      }}
    >
      <div class="contents" aria-hidden="true">
        <span class="h-24 pr-2 leading-snug">
          <span class="axis-title block">Monthly change in nonfarm jobs</span>
          <span class="mt-1 flex flex-wrap gap-x-3 text-secondary">
            <span class="inline-flex items-center gap-1"
              ><span
                class="inline-block size-2.5 border border-ink"
                style:background-color={ink.hollow}
              ></span>unadjusted</span
            >
            <span class="inline-flex items-center gap-1"
              ><span class="inline-block size-2.5" style:background-color={ink.primary}
              ></span>adjusted</span
            >
          </span>
        </span>
        <div class="col-span-12 h-24" bind:clientWidth={stripWidth}>
          {#if stripWidth > 0}
            {@const raw = marked.rawChange}
            {@const adjusted = marked.adjustedChange}
            <svg
              width={stripWidth}
              height={STRIP}
              class="block overflow-visible"
              aria-hidden="true"
            >
              <line x1="0" x2={stripWidth} y1={y(0)} y2={y(0)} stroke={ink.axis} />
              {#each seasons.total.months as m, c (c)}
                {@const x = c * col + col / 2}
                <rect
                  role="presentation"
                  x={c * col}
                  width={col}
                  height={STRIP}
                  fill={active?.sector === seasons.total && active.col === c
                    ? ink.wash
                    : "transparent"}
                  onpointerenter={() => (active = { sector: seasons.total, col: c })}
                />
                {#each [{ v: m.rawChange, fill: ink.hollow, dx: -bar - 1 }, { v: m.adjustedChange, fill: ink.primary, dx: 1 }] as b (b.fill)}
                  <rect
                    class="pointer-events-none"
                    x={x + b.dx}
                    y={Math.min(y(0), y(b.v))}
                    width={bar}
                    height={Math.max(1, Math.abs(y(b.v) - y(0)))}
                    fill={b.fill}
                    stroke={ink.primary}
                    stroke-width={bar < 4 ? 0.5 : 1}
                  />
                {/each}
              {/each}
              <!-- The raw label at its bar's end; the adjusted one beside it, on the same side of the
                 axis, where the next month's bars are not. -->
              <g
                transform="translate({(marked.month + 0.5) * col} 0)"
                class="mark-label pointer-events-none tabular-nums"
                fill={ink.primary}
              >
                <text x="-1" y={raw < 0 ? y(raw) + 12 : y(raw) - 3} text-anchor="end"
                  >{formatJobsChange(raw)}</text
                >
                <text
                  x="1"
                  y={raw < 0 ? y(Math.min(0, adjusted)) + 11 : y(Math.max(0, adjusted)) - 3}
                  >{formatJobsChange(adjusted)}</text
                >
              </g>
            </svg>
          {/if}
        </div>
        <span></span>
      </div>
      <div role="row" class="contents">
        <span role="columnheader"></span>
        {#each MONTHS as month (month)}
          <span role="columnheader" aria-label={month} class="tick h-4 text-center leading-4"
            >{month.slice(0, narrow ? 1 : 3)}</span
          >
        {/each}
        <span role="columnheader" class="axis-title h-4 pl-2 leading-4" aria-label="Swing in jobs"
          >{narrow ? "Swing" : "Swing in jobs"}</span
        >
      </div>
      {#each groups as { heading, sectors } (heading)}
        {#if heading !== ""}
          <span class="col-span-full flex h-[30px] items-end pb-0.5 text-secondary">{heading}</span>
        {/if}
        <div role="rowgroup" class="relative col-span-full grid grid-cols-subgrid gap-y-0.5">
          <!-- The white field behind the cells; headings keep the background. -->
          <div class="on-white absolute -inset-0.5 col-start-2 col-end-14"></div>
          {#each sectors as s (s.code)}
            {@const at = active?.sector === s ? active.col : undefined}
            <div role="row" class="relative col-span-full grid h-[22px] grid-cols-subgrid">
              <span
                role="rowheader"
                class={[
                  "truncate pr-2 leading-[22px]",
                  s === seasons.total && "font-semibold",
                  at !== undefined && "underline",
                ]}
                title={s.label}>{s.label}</span
              >
              {#each s.months as m, c (c)}
                <span
                  role="gridcell"
                  tabindex="-1"
                  id="{uid}-{s.code}-{c}"
                  aria-label="{MONTHS[c]}: {formatChange(m.gap)}"
                  class={["on-white rounded-[2px]", at === c && "outline-2 outline-ink"]}
                  style:background-color={diverging(m.gap, SEASON)}
                  onpointerenter={() => (active = { sector: s, col: c })}
                ></span>
              {/each}
              <span
                role="gridcell"
                tabindex="-1"
                id="{uid}-{s.code}-12"
                class="flex items-center pl-2"
                onpointerenter={() => (active = { sector: s, col: 12 })}
              >
                <span
                  class="h-3 shrink-0 rounded-r-[2px]"
                  style:width="{Math.max(1, (s.swingJobs / widest) * barMax)}px"
                  style:background-color={at === 12 ? ink.tinted : ink.mixed}
                ></span>
                <span class="ml-1 tabular-nums">{formatJobs(s.swingJobs)}</span>
              </span>
              {#if at !== undefined}
                {@const m = s.months[at]}
                {@const before = MONTHS[(at + 11) % 12]?.slice(0, 3) ?? ""}
                <Tip
                  title={s.label}
                  sub={m && `${MONTHS[at] ?? ""}, average of ${seasons.years}`}
                  facts={m === undefined
                    ? [
                        {
                          label: "Swing",
                          value: `${formatJobs(s.swingJobs)} jobs, ${formatPoints(s.swing)}`,
                          strong: true,
                        },
                        ...[s.low, s.high].map((end) => ({
                          label: `${end === s.low ? "Lowest" : "Highest"}, ${MONTHS[end.month] ?? ""}`,
                          value: `${formatChange(end.gap)} · ${formatJobsChange(end.jobs)}`,
                        })),
                      ]
                    : [
                        {
                          label: "Unadjusted against adjusted",
                          value: `${formatChange(m.gap)} · ${formatJobsChange(m.jobs)}`,
                          strong: true,
                        },
                        {
                          label: `From ${before}, unadjusted`,
                          value: formatJobsChange(m.rawChange),
                        },
                        {
                          label: `From ${before}, adjusted`,
                          value: formatJobsChange(m.adjustedChange),
                        },
                      ]}
                  note={s.note}
                  width={288}
                  at={{ x: labelWidth + Math.min(at + 0.5, 12) * col, within: width, top: 28 }}
                />
              {/if}
            </div>
          {/each}
        </div>
      {/each}
    </div>
  </div>
</div>
