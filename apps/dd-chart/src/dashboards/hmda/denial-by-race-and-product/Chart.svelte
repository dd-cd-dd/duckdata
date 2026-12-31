<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import type { Decisions } from "../data";
  import { formatCompact, formatPercent, formatTimes } from "../format";
  import Tip from "../Tip.svelte";
  import { beside, FOCUS, pointing } from "../ui";
  import { GROUPS, WHITE, type Denials } from "./load";

  let { denials }: { denials: Denials } = $props();

  let width = $state(0);
  const wide = $derived(width >= 640);
  // Wide, the product names sit in a column on the left; narrow, each sits above its row.
  const pad = $derived({ top: 8, right: 16, bottom: 50, left: wide ? 168 : 8 });
  const step = $derived(wide ? 40 : 52);
  const height = $derived(pad.top + step * denials.products.length + pad.bottom);

  // Every count holds a decided application, so this never divides by zero.
  const rate = (c?: Decisions): number => (c ? c.denied / c.decided : 0);
  /** From the product turned down least often to the most, the dots of each from left to right. */
  const rows = $derived(
    denials.products
      .map(({ label, groups }) => ({
        label,
        all: rate(groups.get("all")),
        dots: GROUPS.flatMap((group) => {
          const count = groups.get(group.key);
          return count ? [{ ...group, count, rate: rate(count) }] : [];
        }).toSorted((a, b) => a.rate - b.rate),
      }))
      .toSorted((a, b) => a.all - b.all),
  );
  const x = $derived(
    scaleLinear()
      .domain([0, Math.max(0.1, ...rows.flatMap((r) => r.dots.map((d) => d.rate)))])
      .nice(6)
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  /** The centre line of row `i`; narrow, it sits low enough to leave its name room above. */
  const cy = (i: number): number => pad.top + step * i + (wide ? step / 2 : step - 16);

  // The dot under the pointer or picked by the keyboard: a row and a group.
  let at = $state.raw<{ row: number; group: string }>();
  const pointed = $derived.by(() => {
    const row = rows[at?.row ?? -1];
    const dot = row?.dots.find((d) => d.key === at?.group);
    const white = row?.dots.find((d) => d.key === WHITE);
    return at && row && dot && { row, dot, white, x: x(dot.rate), y: cy(at.row) };
  });

  /** Picks the dot nearest the pointer along its row. */
  function read(e: PointerEvent & { currentTarget: SVGSVGElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    const px = e.clientX - box.left;
    const row = Math.floor((e.clientY - box.top - pad.top) / step);
    const [nearest] = (rows[row]?.dots ?? []).toSorted(
      (a, b) => Math.abs(x(a.rate) - px) - Math.abs(x(b.rate) - px),
    );
    at = nearest && { row, group: nearest.key };
  }

  /** Arrows: up and down keep the group, left and right step along the row's dots. */
  function onkeydown(e: KeyboardEvent) {
    const down = Number(e.key === "ArrowDown") - Number(e.key === "ArrowUp");
    const right = Number(e.key === "ArrowRight") - Number(e.key === "ArrowLeft");
    if (down === 0 && right === 0) return;
    e.preventDefault();
    if (at === undefined) {
      at = { row: 0, group: WHITE };
      return;
    }
    const row = Math.min(Math.max(at.row + down, 0), rows.length - 1);
    const dots = rows[row]?.dots ?? [];
    const next = dots.findIndex((d) => d.key === at?.group) + right;
    at = { row, group: dots[Math.min(Math.max(next, 0), dots.length - 1)]?.key ?? at.group };
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <svg
      {width}
      {height}
      role="img"
      tabindex="0"
      aria-label="Denial rate by applicant group, one row per product; arrow keys step through the dots"
      class={FOCUS}
      {onkeydown}
      {...pointing(() => (at = undefined), read)}
    >
      <text
        x={(pad.left + width - pad.right) / 2}
        y={height - 6}
        text-anchor="middle"
        class="axis-title">Share of applications denied</text
      >
      {#each x.ticks(wide ? 6 : 4) as t (t)}
        <line
          x1={x(t)}
          x2={x(t)}
          y1={pad.top}
          y2={height - pad.bottom}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text x={x(t)} y={height - pad.bottom + 18} text-anchor="middle" class="tick"
          >{formatPercent(t)}</text
        >
      {/each}
      {#each rows as { label, dots }, i (label)}
        {@const y = cy(i)}
        <text
          x={wide ? pad.left - 12 : pad.left + 6}
          {y}
          dy={wide ? "0.32em" : "-1.2em"}
          text-anchor={wide ? "end" : "start"}
          stroke={ink.surface}
          stroke-width="4"
          paint-order="stroke"
          class={["tick", at?.row === i && "fill-ink"]}>{label}</text
        >
        <line
          x1={x(dots[0]?.rate ?? 0)}
          x2={x(dots.at(-1)?.rate ?? 0)}
          y1={y}
          y2={y}
          stroke={ink.axis}
          stroke-width="2"
        />
        {#each dots as d (d.key)}
          <circle
            cx={x(d.rate)}
            cy={y}
            r="5"
            fill={d.colour}
            stroke={ink.surface}
            opacity={at !== undefined && at.group !== d.key ? 0.3 : 1}
          />
        {/each}
      {/each}
      {#if pointed}
        <circle
          cx={pointed.x}
          cy={pointed.y}
          r="8.5"
          fill="none"
          stroke={ink.primary}
          stroke-width="1.5"
        />
      {/if}
    </svg>
    {#if pointed}
      {@const { row, dot, white, y } = pointed}
      <Tip
        {...beside(pointed.x, width)}
        top={y > height / 2 ? undefined : y + 14}
        bottom={y > height / 2 ? height - y + 14 : undefined}
        title="{formatPercent(dot.rate, 1)} denied"
        sub="{dot.label} · {row.label}"
        facts={[
          {
            label: "Decided applications",
            value: `${formatCompact(dot.count.denied)} denied of ${formatCompact(dot.count.decided)}`,
          },
          ...(white && white !== dot
            ? [{ label: "Against the White rate", value: formatTimes(dot.rate / white.rate) }]
            : []),
          { label: "All applicants", value: formatPercent(row.all, 1) },
        ]}
      />
    {/if}
  {/if}
</div>
