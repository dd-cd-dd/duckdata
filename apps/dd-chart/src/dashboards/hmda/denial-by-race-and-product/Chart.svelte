<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { denialRate, type Decisions } from "../data";
  import { formatCompact, formatPercent, formatTimes } from "../format";
  import { FOCUS } from "../ui";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import { GROUPS, type Denials, type Plotted, type Row } from "./load";

  let { denials }: { denials: Denials } = $props();

  let width = $state(0);
  let svg = $state.raw<SVGSVGElement>();
  const wide = $derived(width >= 640);
  // Wide, the product names sit in a column on the left; narrow, each sits above its row.
  const pad = $derived({ top: 8, right: 16, bottom: 50, left: wide ? 168 : 8 });
  const step = $derived(wide ? 40 : 52);
  const height = $derived(pad.top + step * denials.rows.length + pad.bottom);

  const rate = (c: Decisions | undefined): number | undefined => c && denialRate(c);
  /** A row's dots, in GROUPS order, the groups it has. */
  const dotsOf = (row: Row): { group: Plotted; r: number }[] =>
    GROUPS.flatMap((group) => {
      const r = rate(row.groups.get(group.key));
      return r === undefined ? [] : [{ group, r }];
    });
  /** Rows from the product turned down least often to the most, each with its dots. */
  const rows = $derived(
    denials.rows
      .toSorted((a, b) => (rate(a.all) ?? 0) - (rate(b.all) ?? 0))
      .map((row) => {
        const dots = dotsOf(row);
        const rs = dots.map((d) => d.r);
        return { row, dots, all: rate(row.all) ?? 0, lo: Math.min(...rs), hi: Math.max(...rs) };
      }),
  );
  const x = $derived(
    scaleLinear()
      .domain([0, Math.ceil(Math.max(0.1, ...rows.map((r) => r.hi)) * 10) / 10])
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const ticks = $derived(x.ticks(wide ? 6 : 4));
  /** The centre line of row `i`; narrow, it sits low enough to leave its name room above. */
  const cy = (i: number): number => pad.top + step * i + (wide ? step / 2 : step - 16);

  // The groups are named once, on the row whose dots stand furthest apart; a name that would
  // touch the one before it drops below the line.
  const named = $derived.by(() => {
    const gap = (r: (typeof rows)[number]): number => {
      const xs = r.dots.map((d) => x(d.r)).toSorted((a, b) => a - b);
      return Math.min(...xs.slice(1).map((v, i) => v - (xs[i] ?? 0)));
    };
    const best = rows.reduce<number | undefined>(
      (b, r, i) => (b === undefined || gap(r) > gap(rows[b] ?? r) ? i : b),
      undefined,
    );
    if (best === undefined) return [];
    const placed: { key: string; label: string; x: number; y: number }[] = [];
    let edge = -Infinity;
    for (const d of rows[best]?.dots.toSorted((a, b) => a.r - b.r) ?? []) {
      const half = d.group.label.length * 3.4;
      const px = x(d.r);
      const above = px - half > edge + 4;
      if (above) edge = px + half;
      placed.push({
        key: d.group.key,
        label: d.group.label,
        x: px,
        y: cy(best) + (above ? -10 : 19),
      });
    }
    return placed;
  });

  // The dot under the pointer or picked by the keyboard: a row and a group.
  let at = $state<{ row: number; group: string }>();
  const white = GROUPS[0]?.key ?? "";
  const pointed = $derived.by(() => {
    if (at === undefined) return undefined;
    const r = rows[at.row];
    const group = GROUPS.find((g) => g.key === at?.group);
    const count = r?.row.groups.get(at.group);
    const v = rate(count);
    if (r === undefined || group === undefined || count === undefined || v === undefined)
      return undefined;
    const base = rate(r.row.groups.get(white));
    return {
      ...r,
      group,
      count,
      v,
      y: cy(at.row),
      times: base === undefined ? undefined : v / base,
    };
  });

  /** The dot nearest the pointer along its row. */
  function onpointermove(e: PointerEvent, i: number) {
    const px = e.clientX - (svg?.getBoundingClientRect().left ?? 0);
    const nearest = rows[i]?.dots.toSorted(
      (a, b) => Math.abs(x(a.r) - px) - Math.abs(x(b.r) - px),
    )[0];
    if (nearest) at = { row: i, group: nearest.group.key };
  }

  function onkeydown(e: KeyboardEvent) {
    const now = at ?? { row: 0, group: white };
    const order = (rows[now.row]?.dots ?? []).toSorted((a, b) => a.r - b.r).map((d) => d.group.key);
    const g = order.indexOf(now.group);
    const next =
      e.key === "ArrowUp"
        ? { row: Math.max(0, now.row - 1), group: now.group }
        : e.key === "ArrowDown"
          ? { row: Math.min(rows.length - 1, now.row + 1), group: now.group }
          : e.key === "ArrowLeft"
            ? { row: now.row, group: order[Math.max(0, g - 1)] ?? now.group }
            : e.key === "ArrowRight"
              ? { row: now.row, group: order[Math.min(order.length - 1, g + 1)] ?? now.group }
              : undefined;
    if (next === undefined) return;
    e.preventDefault();
    at = next;
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
    <svg
      bind:this={svg}
      {width}
      {height}
      role="img"
      tabindex="0"
      aria-label="Denial rate by applicant group, one row per product; arrow keys step through the dots"
      class={FOCUS}
      {onkeydown}
      onpointerleave={() => (at = undefined)}
      onblur={() => (at = undefined)}
    >
      <text
        x={(pad.left + width - pad.right) / 2}
        y={height - 6}
        text-anchor="middle"
        class="axis-title">Share of applications denied</text
      >
      {#each ticks as t (t)}
        <line
          x1={x(t)}
          x2={x(t)}
          y1={pad.top}
          y2={height - pad.bottom}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text x={x(t)} y={height - pad.bottom + 18} text-anchor="middle" class="tick"
          >{Math.round(t * 100)}%</text
        >
      {/each}
      {#each rows as { row, dots, lo, hi }, i (row.product.key)}
        {@const y = cy(i)}
        <text
          x={wide ? pad.left - 12 : pad.left + 6}
          {y}
          dy={wide ? "0.32em" : "-1.2em"}
          text-anchor={wide ? "end" : "start"}
          stroke={ink.surface}
          stroke-width="4"
          paint-order="stroke"
          class={["tick", at?.row === i && "fill-ink"]}>{row.product.label}</text
        >
        <line x1={x(lo)} x2={x(hi)} y1={y} y2={y} stroke={ink.axis} stroke-width="2" />
        {#each dots as d (d.group.key)}
          <circle
            cx={x(d.r)}
            cy={y}
            r="5"
            fill={d.group.fill}
            stroke={ink.surface}
            opacity={at !== undefined && at.group !== d.group.key ? 0.3 : 1}
          />
        {/each}
        <rect
          role="presentation"
          x="0"
          y={y - step / 2}
          {width}
          height={step}
          fill="transparent"
          onpointermove={(e) => {
            onpointermove(e, i);
          }}
        />
      {/each}
      {#each named as n (n.key)}
        <text
          x={n.x}
          y={n.y}
          text-anchor="middle"
          class="mark-label"
          fill={ink.primary}
          opacity={at !== undefined && at.group !== n.key ? 0.3 : 1}
          pointer-events="none">{n.label}</text
        >
      {/each}
      {#if pointed}
        <circle
          cx={x(pointed.v)}
          cy={pointed.y}
          r="8.5"
          fill="none"
          stroke={ink.primary}
          stroke-width="1.5"
          pointer-events="none"
        />
      {/if}
    </svg>
    {#if pointed}
      {@const p = pointed}
      <Tip
        {...beside(x(p.v), width)}
        top={p.y > height / 2 ? undefined : p.y + 14}
        bottom={p.y > height / 2 ? height - p.y + 14 : undefined}
        title="{formatPercent(p.v, 1)} denied"
        sub="{p.group.long} · {p.row.product.label}"
        facts={[
          {
            label: "Decided applications",
            value: `${formatCompact(p.count.denied)} denied of ${formatCompact(p.count.decided)}`,
          },
          ...(p.times !== undefined && p.group.key !== white
            ? [{ label: "Against the White rate", value: formatTimes(p.times) }]
            : []),
          { label: "All applicants", value: formatPercent(p.all, 1) },
        ]}
      />
    {/if}
  {/if}
</div>
