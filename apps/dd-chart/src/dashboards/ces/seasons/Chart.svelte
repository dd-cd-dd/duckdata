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
  import { formatWindow, label, type Seasons, type Sector } from "./model";

  let { seasons }: { seasons: Seasons } = $props();
  const uid = $props.id();

  /** Fixed line heights in px (a 2px gap between lines), so a tooltip can sit by any row. */
  const STRIP = 96;
  const AXIS = 16;
  const HEAD = 30;
  const ROW = 22;
  const GAP = 2;

  // Total nonfarm, then the two groups, each under its heading; `y` is the line's top.
  type Line =
    | { readonly kind: "head"; readonly text: string; readonly y: number }
    | { readonly kind: "row"; readonly sector: Sector; readonly at: number; readonly y: number };
  const lines = $derived.by((): Line[] => {
    const groups: readonly (readonly [string, readonly Sector[]])[] = [
      ["", [seasons.total]],
      ["Swing more than the total, in order of when they peak", seasons.bigger],
      ["Swing less than the total", seasons.smaller],
    ];
    const out: Line[] = [];
    let y = STRIP + GAP + AXIS + GAP;
    let at = 0;
    for (const [text, sectors] of groups) {
      if (sectors.length === 0) continue;
      if (text !== "") {
        out.push({ kind: "head", text, y });
        y += HEAD + GAP;
      }
      for (const sector of sectors) {
        out.push({ kind: "row", sector, at: at++, y });
        y += ROW + GAP;
      }
    }
    return out;
  });
  /** The white fields behind the cells: one for each run of rows, so headings keep the background. */
  const fields = $derived(
    lines.reduce<{ readonly y: number; readonly rows: number }[]>((runs, line, i) => {
      const run = runs.at(-1);
      if (line.kind === "head") return runs;
      return run === undefined || lines[i - 1]?.kind === "head"
        ? [...runs, { y: line.y, rows: 1 }]
        : [...runs.slice(0, -1), { y: run.y, rows: run.rows + 1 }];
    }, []),
  );
  const rows = $derived(lines.flatMap((l) => (l.kind === "row" ? [l] : [])));
  const widest = $derived(Math.max(...rows.map((l) => l.sector.swingJobs)));

  let width = $state(0);
  const narrow = $derived(width < 760);
  const labelWidth = $derived(narrow ? 150 : 270);
  const swingWidth = $derived(narrow ? 100 : 170);
  /** The longest swing bar; the rest of its column holds the label. */
  const barMax = $derived(swingWidth - 48);

  // The strip: total nonfarm's average change from the month before, as counted and as adjusted,
  // on one scale, with room above and below the bars for their labels.
  let stripWidth = $state(0);
  const changes = $derived(seasons.total.months.flatMap((m) => [m.rawChange, m.adjustedChange]));
  const y = $derived(
    scaleLinear()
      .domain([Math.min(0, ...changes), Math.max(0, ...changes)])
      .range([STRIP - 14, 12]),
  );
  const col = $derived(stripWidth / 12);
  const bar = $derived(Math.max(0, Math.min(14, (col - (col < 14 ? 2 : 6)) / 2)));
  /** The month whose unadjusted change is largest: both its bars are labelled. */
  const marked = $derived.by(() => {
    const raw = seasons.total.months.map((m) => Math.abs(m.rawChange));
    return raw.indexOf(Math.max(...raw));
  });

  /** The hovered or keyboard-chosen cell: a row of `rows`, a month 0-11, or 12 for the swing bar. */
  let active = $state<{ readonly row: number; readonly col: number } | undefined>();

  function onkeydown(e: KeyboardEvent) {
    const steps: Partial<Record<string, readonly [number, number]>> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
    };
    if (e.key === "Escape" && active !== undefined) {
      active = undefined;
      e.preventDefault();
      return;
    }
    const step = steps[e.key];
    if (step === undefined) return;
    e.preventDefault();
    const [dr, dc] = active === undefined ? [0, 0] : step;
    const now = active ?? { row: 0, col: 0 };
    active = {
      row: Math.max(0, Math.min(rows.length - 1, now.row + dr)),
      col: Math.max(0, Math.min(12, now.col + dc)),
    };
  }

  const tip = $derived.by(() => {
    const line = active === undefined ? undefined : rows[active.row];
    if (active === undefined || line === undefined) return undefined;
    return {
      sector: line.sector,
      y: line.y,
      col: active.col,
      month: line.sector.months[active.col],
    };
  });
</script>

<div class="font-chart space-y-2">
  <Key label="Unadjusted against adjusted jobs:" scale={SEASON} />

  <div class="relative" bind:clientWidth={width}>
    {#each fields as field (field.y)}
      <div
        class="on-white absolute"
        style:left="{labelWidth}px"
        style:right="{swingWidth}px"
        style:top="{field.y - GAP}px"
        style:height="{field.rows * (ROW + GAP) + GAP}px"
      ></div>
    {/each}
    <!-- An ARIA grid: rows are display: contents, so their cells sit in the one CSS grid. -->
    <div
      role="grid"
      aria-readonly="true"
      aria-label="For each sector and calendar month, how far unadjusted employment sits from the seasonally adjusted count, and each sector's swing in jobs; arrow keys move between cells"
      aria-activedescendant={active === undefined
        ? undefined
        : `${uid}-${String(active.row)}-${String(active.col)}`}
      tabindex="0"
      class="relative grid gap-0.5 text-xs outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
      style:grid-template-columns="{labelWidth}px repeat(12, minmax(0, 1fr)) {swingWidth}px"
      onpointerleave={() => (active = undefined)}
      {onkeydown}
      onfocusout={(e) => {
        // Focus moving onto one of its own cells (a click) keeps the chosen cell.
        if (!(e.relatedTarget instanceof Node && e.currentTarget.contains(e.relatedTarget)))
          active = undefined;
      }}
    >
      <div class="contents" aria-hidden="true">
        <span class="h-[96px] pr-2 leading-snug">
          <span class="font-semibold">{label(seasons.total)}</span>, change from the month before
          <span class="mt-1 flex flex-wrap gap-x-3 text-secondary">
            <span class="inline-flex items-center gap-1"
              ><span
                class="inline-block size-2.5 border border-ink"
                style:background-color={ink.light}
              ></span>unadjusted</span
            >
            <span class="inline-flex items-center gap-1"
              ><span class="inline-block size-2.5" style:background-color={ink.primary}
              ></span>adjusted, as in the news</span
            >
          </span>
        </span>
        <div class="col-span-12 h-[96px]" bind:clientWidth={stripWidth}>
          {#if stripWidth > 0}
            <svg
              width={stripWidth}
              height={STRIP}
              class="block overflow-visible"
              aria-hidden="true"
            >
              <line x1="0" x2={stripWidth} y1={y(0)} y2={y(0)} stroke={ink.axis} />
              {#each seasons.total.months as m, c (c)}
                {@const x = c * col + col / 2}
                {@const on = active?.row === 0 && active.col === c}
                <rect
                  role="presentation"
                  x={c * col}
                  width={col}
                  height={STRIP}
                  fill={on ? ink.wash : "transparent"}
                  onpointerenter={() => (active = { row: 0, col: c })}
                />
                {#each [{ v: m.rawChange, fill: ink.light, dx: -bar - 1 }, { v: m.adjustedChange, fill: ink.primary, dx: 1 }] as b (b.fill)}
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
                {#if marked === c}
                  {@const raw = m.rawChange}
                  {@const adjusted = m.adjustedChange}
                  <!-- The raw label at its bar's end; the adjusted one beside it, across the axis
                     from its own small bar when the two point opposite ways. -->
                  {@const side = Math.sign(adjusted) === Math.sign(raw) ? adjusted : raw}
                  <text
                    class="pointer-events-none tabular-nums"
                    x={x - 1}
                    y={raw < 0 ? y(raw) + 11 : y(raw) - 3}
                    text-anchor="end"
                    font-size="10"
                    fill={ink.primary}>{formatJobsChange(raw)}</text
                  >
                  <text
                    class="pointer-events-none tabular-nums"
                    x={x + 1}
                    y={side === raw
                      ? raw < 0
                        ? y(0) + 11
                        : y(0) - 3
                      : adjusted < 0
                        ? y(adjusted) + 11
                        : y(adjusted) - 3}
                    font-size="10"
                    fill={ink.primary}>{formatJobsChange(adjusted)}</text
                  >
                {/if}
              {/each}
            </svg>
          {/if}
        </div>
        <span></span>
      </div>
      <div role="row" class="contents">
        <span role="columnheader"></span>
        {#each MONTHS as month (month)}
          <span
            role="columnheader"
            aria-label={month}
            class="h-4 text-center leading-4 text-secondary"
            >{narrow ? month.slice(0, 1) : month.slice(0, 3)}</span
          >
        {/each}
        <span role="columnheader" class="h-4 truncate pl-2 leading-4 text-secondary"
          >Swing in jobs</span
        >
      </div>
      {#each lines as line (line.kind === "row" ? line.sector.code : line.text)}
        {#if line.kind === "head"}
          <span
            class="col-span-full flex h-[30px] items-end pb-0.5 text-secondary"
            aria-hidden="true">{line.text}</span
          >
        {:else}
          {@const s = line.sector}
          {@const on = active?.row === line.at}
          <div role="row" class="contents">
            <span
              role="rowheader"
              class={[
                "h-[22px] truncate pr-2 leading-[22px]",
                s === seasons.total ? "font-semibold" : "",
                on ? "underline" : "",
              ]}
              title={label(s)}>{label(s)}</span
            >
            {#each s.months as m, c (c)}
              <span
                role="gridcell"
                tabindex="-1"
                id="{uid}-{line.at}-{c}"
                aria-label="{MONTHS[c]}: {formatChange(m.gap)}"
                class="h-[22px] rounded-[2px]"
                style:background-color={diverging(m.gap, SEASON)}
                style:outline={on && active?.col === c ? `2px solid ${ink.primary}` : "none"}
                onpointerenter={() => (active = { row: line.at, col: c })}
              ></span>
            {/each}
            <span
              role="gridcell"
              tabindex="-1"
              id="{uid}-{line.at}-12"
              class="relative flex h-[22px] items-center pl-2"
              onpointerenter={() => (active = { row: line.at, col: 12 })}
            >
              <span
                class="h-3 shrink-0 rounded-r-[2px]"
                style:width="{Math.max(1, (s.swingJobs / widest) * barMax)}px"
                style:background-color={on && active?.col === 12 ? ink.tinted : ink.mixed}
              ></span>
              <span class="ml-1 tabular-nums">{formatJobs(s.swingJobs)}</span>
            </span>
          </div>
        {/if}
      {/each}
    </div>

    {#if tip !== undefined}
      {@const s = tip.sector}
      {@const m = tip.month}
      {@const lo = s.months[s.low]}
      {@const hi = s.months[s.high]}
      <Tip
        title={label(s)}
        sub={m === undefined
          ? s.rest
            ? `${s.name} less its sectors shown here`
            : undefined
          : `${MONTHS[tip.col] ?? ""}, average of ${formatWindow(seasons)}`}
        facts={m === undefined
          ? [
              {
                label: "Swing",
                value: `${formatJobs(s.swingJobs)} jobs, ${formatPoints(s.swing)}`,
                strong: true,
              },
              ...(lo === undefined || hi === undefined
                ? []
                : [
                    {
                      label: `Lowest, ${MONTHS[s.low] ?? ""}`,
                      value: `${formatChange(lo.gap)} · ${formatJobsChange(lo.jobs)}`,
                    },
                    {
                      label: `Highest, ${MONTHS[s.high] ?? ""}`,
                      value: `${formatChange(hi.gap)} · ${formatJobsChange(hi.jobs)}`,
                    },
                  ]),
            ]
          : [
              {
                label: "Unadjusted against adjusted",
                value: `${formatChange(m.gap)} · ${formatJobsChange(m.jobs)}`,
                strong: true,
              },
              {
                label: `From ${MONTHS[(tip.col + 11) % 12]?.slice(0, 3) ?? ""}, unadjusted`,
                value: formatJobsChange(m.rawChange),
              },
              {
                label: `From ${MONTHS[(tip.col + 11) % 12]?.slice(0, 3) ?? ""}, adjusted`,
                value: formatJobsChange(m.adjustedChange),
              },
            ]}
        note={m !== undefined && s.rest ? `${s.name} less its sectors shown here.` : undefined}
        width="w-72"
        at={{
          top: tip.y + ROW + 6,
          ...(tip.col < 6 ? { left: labelWidth + 8 } : { right: swingWidth + 8 }),
        }}
      />
    {/if}
  </div>
</div>
