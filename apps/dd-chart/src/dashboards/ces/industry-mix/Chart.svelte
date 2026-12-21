<script lang="ts">
  import { TEXT, chartFont } from "../../../font";
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import Tip from "../Tip.svelte";
  import { formatValue, type Measure, type Mix, type Sector } from "./model";

  let { mix, measure }: { mix: Mix; measure: Measure } = $props();

  let width = $state(0);
  const height = 420;
  // The right margin holds the end labels: a leader and key (34 px), then the widest name. On a phone
  // only the coloured sectors are named, straight after their lines, so the lines keep their room.
  const canvas = document.createElement("canvas").getContext("2d");
  const narrow = $derived(width < 560);
  const lead = $derived(narrow ? 6 : 34);
  const named = $derived(narrow ? mix.sectors.filter((s) => s.highlight) : mix.sectors);
  const pad = $derived.by(() => {
    if (canvas) canvas.font = `600 ${String(TEXT.markLabel)}px ${chartFont()}`;
    const widest = Math.max(...named.map((s) => canvas?.measureText(s.short).width ?? 150));
    return { top: 32, right: Math.ceil(lead + widest + 4), bottom: 28, left: 44 };
  });
  const LABEL_GAP = 14;

  const first = $derived(mix.years[0] ?? 0);
  const last = $derived(mix.years.at(-1) ?? 0);
  const value = (s: Sector, i: number): number => (measure === "share" ? s.share : s.jobs)[i] ?? 0;
  const x = $derived(
    scaleLinear()
      .domain([first, last])
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const y = $derived(
    scaleLinear()
      .domain([
        0,
        Math.max(...mix.sectors.flatMap((s) => (measure === "share" ? s.share : s.jobs))),
      ])
      .nice()
      .range([height - pad.bottom, pad.top]),
  );
  const yTicks = $derived(y.ticks(5));
  const xTicks = $derived(x.ticks(narrow ? 5 : 9).filter((t) => Number.isInteger(t)));
  const tick = (v: number): string =>
    measure === "share"
      ? `${String(Math.round(v * 100))}%`
      : v === 0
        ? "0"
        : formatValue(v, "jobs").replace(/\.0+(?=[KM])/, "");

  // The year and the sector the pointer or keyboard is on; either may be unset.
  let year = $state<number>();
  let focused = $state<string>();
  const at = $derived(year === undefined ? mix.years.length - 1 : year - first);

  const path = (s: Sector): string =>
    mix.years
      .map((yr, i) => `${i === 0 ? "M" : "L"}${x(yr).toFixed(1)},${y(value(s, i)).toFixed(1)}`)
      .join("");
  // Grey under colour, and whatever is focused on top of both.
  const drawn = $derived(
    mix.sectors.toSorted(
      (a, b) =>
        Number(a.code === focused) - Number(b.code === focused) ||
        Number(a.highlight) - Number(b.highlight),
    ),
  );

  // End labels in value order, pushed apart to LABEL_GAP and pulled back inside the plot; a leader
  // joins each to its line's end.
  const labels = $derived.by(() => {
    const end = mix.years.length - 1;
    const placed = named
      .map((s) => ({ s, target: y(value(s, end)), at: y(value(s, end)) }))
      .toSorted((a, b) => a.target - b.target);
    for (let i = 1; i < placed.length; i++) {
      const [prev, cur] = [placed[i - 1], placed[i]];
      if (prev && cur) cur.at = Math.max(cur.at, prev.at + LABEL_GAP);
    }
    const bottom = height - pad.bottom - 4;
    for (let i = placed.length - 1; i >= 0; i--) {
      const [cur, next] = [placed[i], placed[i + 1]];
      if (cur) cur.at = Math.min(cur.at, next ? next.at - LABEL_GAP : bottom);
    }
    return placed;
  });

  // A dot on manufacturing for every overtake.
  const dots = $derived(
    mix.overtakes.map((o) => ({
      year: o.year,
      x: x(o.year),
      y: y(value(mix.manufacturing, o.year - first)),
    })),
  );

  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    if (box === undefined) return;
    const px = e.clientX - box.left;
    const py = e.clientY - box.top;
    year = Math.min(last, Math.max(first, Math.round(x.invert(px))));
    const i = year - first;
    focused = mix.sectors.reduce((best, s) =>
      Math.abs(y(value(s, i)) - py) < Math.abs(y(value(best, i)) - py) ? s : best,
    ).code;
  }

  function key(e: KeyboardEvent) {
    const ranked = mix.sectors.toSorted((a, b) => value(b, at) - value(a, at));
    const k = ranked.findIndex((s) => s.code === focused);
    if (e.key === "ArrowLeft" || e.key === "ArrowRight")
      year = Math.min(last, Math.max(first, (year ?? last) + (e.key === "ArrowLeft" ? -1 : 1)));
    else if (e.key === "Home") year = first;
    else if (e.key === "End") year = last;
    else if (e.key === "ArrowUp" || e.key === "ArrowDown") {
      year ??= last;
      const next =
        k < 0 ? 0 : Math.min(ranked.length - 1, Math.max(0, k + (e.key === "ArrowUp" ? -1 : 1)));
      focused = ranked[next]?.code;
    } else if (e.key === "Escape") {
      year = undefined;
      focused = undefined;
    } else return;
    e.preventDefault();
  }

  const rows = $derived(mix.sectors.toSorted((a, b) => value(b, at) - value(a, at)));
  const valueText = $derived.by(() => {
    const s = mix.sectors.find((s) => s.code === focused) ?? mix.manufacturing;
    return `${String(first + at)}: ${s.name} ${formatValue(value(s, at), measure)}, ${String(s.rank[at] ?? 0)} of ${String(mix.sectors.length)}`;
  });
  const tipLeft = $derived(year !== undefined && x(year) > (width - pad.right) / 2);
</script>

<!-- A year slider for the keyboard: left and right step the years, up and down the sectors. -->
<div
  class="font-chart relative outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Year; up and down arrows step through the sectors"
  aria-valuemin={first}
  aria-valuemax={last}
  aria-valuenow={first + at}
  aria-valuetext={valueText}
  onkeydown={key}
  onblur={() => {
    year = undefined;
    focused = undefined;
  }}
>
  {#if width > 0}
    <svg {width} {height} class="block overflow-visible select-none" aria-hidden="true">
      <text x="0" y="12" class="axis-title"
        >{measure === "share" ? "Share of nonfarm jobs" : "Nonfarm jobs"}</text
      >
      {#each yTicks as t (t)}
        <line
          x1={pad.left}
          x2={width - pad.right}
          y1={y(t)}
          y2={y(t)}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick">{tick(t)}</text>
      {/each}
      {#each xTicks as t (t)}
        <text x={x(t)} y={height - pad.bottom + 16} text-anchor="middle" class="tick">{t}</text>
      {/each}

      {#if year !== undefined}
        <line x1={x(year)} x2={x(year)} y1={pad.top} y2={height - pad.bottom} stroke={ink.axis} />
      {/if}

      {#each drawn as s (s.code)}
        {@const on = s.code === focused}
        <g opacity={focused === undefined || on ? 1 : s.highlight ? 0.45 : 0.6}>
          <path
            d={path(s)}
            fill="none"
            stroke={on && !s.highlight ? ink.tinted : s.color}
            stroke-width={s.highlight ? 2.5 : on ? 2 : 1.5}
            stroke-linejoin="round"
            stroke-linecap="round"
          />
        </g>
      {/each}

      {#each dots as d (d.year)}
        <circle cx={d.x} cy={d.y} r="4" fill={mix.manufacturing.color} />
      {/each}

      {#if year !== undefined}
        {#each mix.sectors as s (s.code)}
          {#if s.code === focused || s.highlight}
            <circle
              cx={x(year)}
              cy={y(value(s, at))}
              r="4"
              fill={s.code === focused && !s.highlight ? ink.tinted : s.color}
            />
          {/if}
        {/each}
      {/if}

      {#each labels as l (l.s.code)}
        {@const on = l.s.code === focused}
        {@const end = x(last)}
        <g
          role="presentation"
          class="cursor-default"
          onpointerenter={() => (focused = l.s.code)}
          onpointerleave={() => (focused = undefined)}
          opacity={focused === undefined || on ? 1 : 0.5}
        >
          {#if !narrow}
            <path
              d="M{end + 3},{l.target}L{end + 10},{l.target}L{end + 16},{l.at}"
              fill="none"
              stroke={ink.axis}
            />
            <line
              x1={end + 19}
              x2={end + 29}
              y1={l.at}
              y2={l.at}
              stroke={on && !l.s.highlight ? ink.tinted : l.s.color}
              stroke-width="2.5"
              stroke-linecap="round"
            />
          {/if}
          <text
            x={end + lead}
            y={l.at}
            dy="0.32em"
            class={[
              "mark-label",
              l.s.highlight || on ? "fill-ink" : "fill-secondary",
              on && "font-semibold",
            ]}
          >
            {l.s.short}
            <title>{l.s.name}</title>
          </text>
        </g>
      {/each}

      <rect
        x={pad.left}
        y={0}
        width={Math.max(0, width - pad.right - pad.left)}
        {height}
        fill="transparent"
        role="presentation"
        onpointermove={point}
        onpointerleave={() => {
          year = undefined;
          focused = undefined;
        }}
      />
    </svg>

    {#if year !== undefined}
      <Tip
        title="{year} · {formatValue(mix.totals[at] ?? 0, 'jobs')} nonfarm jobs"
        note={mix.overtakes
          .filter((o) => o.year === year)
          .map((o) => `${o.by.name} passes manufacturing.`)
          .join(" ")}
        at={tipLeft
          ? { top: pad.top, right: width - x(year) + 12 }
          : { top: pad.top, left: x(year) + 12 }}
      >
        <ol class="mt-1 space-y-px">
          {#each rows as s (s.code)}
            {@const on = s.code === focused}
            <li class={["flex items-center gap-1.5", on && "font-semibold"]}>
              <span
                class={["inline-block w-2.5 shrink-0", s.highlight ? "h-[3px]" : "h-0.5"]}
                style:background-color={on && !s.highlight ? ink.tinted : s.color}
              ></span>
              <span class="w-10 shrink-0 text-right tabular-nums"
                >{formatValue(value(s, at), measure)}</span
              >
              <span class={["truncate", !on && "text-secondary"]}>{s.short}</span>
            </li>
          {/each}
        </ol>
      </Tip>
    {/if}
  {/if}
</div>
