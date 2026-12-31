<script lang="ts">
  import { scaleLinear, scaleLog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink, palette } from "../../../palette";
  import { formatAmount, formatChange, formatCount } from "../format";
  import Tip from "../Tip.svelte";
  import { beside, FOCUS, pointing, type Fact } from "../ui";
  import type { Comparison, State } from "./load";

  let { comparison }: { comparison: Comparison } = $props();
  const { from, to, states } = $derived(comparison);

  let width = $state(0);
  const height = $derived(width < 560 ? 420 : 500);
  const pad = { top: 34, right: 18, bottom: 50, left: 46 };

  const values = $derived(states.map((s) => s.from_value));
  const changes = $derived(states.map((s) => s.change));
  const x = $derived(
    scaleLog()
      .domain([Math.min(...values) * 0.9, Math.max(...values) * 1.1])
      .range([pad.left, width - pad.right]),
  );
  const y = $derived(
    scaleLinear()
      .domain([Math.min(0, ...changes) - 0.04, Math.max(0, ...changes) + 0.04])
      .nice()
      .range([height - pad.bottom, pad.top]),
  );
  /** Every dot is the same size: the states are the units, whatever their volume. */
  const R = 4.5;

  /** The fitted line's height at a pixel across. */
  const trend = $derived(
    scaleLinear(
      values.map((v) => x(v)),
      states.map((s) => y(s.fitted)),
    ),
  );

  /** Where a dot's label may go, in order of preference: beside, above, below, then the corners. */
  const D = Math.SQRT1_2;
  const SPOTS = [
    [1, 0],
    [-1, 0],
    [0, -1],
    [0, 1],
    [D, -D],
    [-D, -D],
    [D, D],
    [-D, D],
  ] as const;

  // A dot carries its postal code in the first spot that hits no dot and no label placed before it,
  // off the fitted line if it can be; states with more records are placed first. With no clear spot
  // it has none.
  const labels = $derived.by(() => {
    const [w, h] = [TEXT.markLabel * 1.45, TEXT.markLabel];
    const taken = states.map((s) => ({ x: x(s.from_value), y: y(s.change), w: 2 * R, h: 2 * R }));
    const out: Record<string, { readonly x: number; readonly y: number }> = {};
    for (const s of states.toSorted((a, b) => b.to_records - a.to_records)) {
      const clear = SPOTS.map(([dx, dy]) => ({
        x: x(s.from_value) + dx * (R + 2) + (Math.sign(dx) * w) / 2,
        y: y(s.change) + dy * (R + 2) + (Math.sign(dy) * h) / 2,
        w,
        h,
      })).filter(
        (at) =>
          at.x > w / 2 &&
          at.x < width - w / 2 &&
          at.y < height - pad.bottom - h / 2 &&
          !taken.some(
            (t) => Math.abs(t.x - at.x) < (t.w + w) / 2 && Math.abs(t.y - at.y) < (t.h + h) / 2,
          ),
      );
      const rise = Math.abs(trend(w / 2) - trend(0));
      const spot = clear.find((at) => Math.abs(trend(at.x) - at.y) > h / 2 + rise) ?? clear[0];
      if (spot === undefined) continue;
      taken.push(spot);
      out[s.code] = spot;
    }
    return out;
  });

  /** The state under the pointer or the keyboard. */
  let picked = $state.raw<State>();

  /** Picks the state whose dot or label is nearest: two dots can lie on each other. */
  function read(e: PointerEvent) {
    const reach = states.map((s) => {
      const dot = { x: x(s.from_value), y: y(s.change) };
      return Math.min(
        ...[dot, labels[s.code] ?? dot].map((at) => Math.hypot(at.x - e.offsetX, at.y - e.offsetY)),
      );
    });
    const least = Math.min(...reach);
    picked = least < 28 ? states[reach.indexOf(least)] : undefined;
  }

  function onkeydown(e: KeyboardEvent) {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    const step = e.key === "ArrowRight" ? 1 : -1;
    const start = step === 1 ? 0 : states.length - 1;
    picked = states[picked ? states.indexOf(picked) + step : start] ?? picked;
  }

  const facts = $derived<Fact[]>(
    picked
      ? [
          {
            label: "HMDA records",
            value: `${formatCount(picked.from_records)} to ${formatCount(picked.to_records)}`,
            aside: formatChange(picked.change),
            strong: true,
          },
          {
            label: "Median property value",
            value: `${formatAmount(picked.from_value)} to ${formatAmount(picked.to_value)}`,
            aside: formatChange(picked.to_value / picked.from_value - 1),
          },
        ]
      : [],
  );
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <svg
      {width}
      {height}
      role="application"
      tabindex="0"
      aria-label="Each state's change in HMDA records from {from} to {to} against its median property value in {from}. Left and right arrow keys step through the states from cheapest to dearest."
      class="{FOCUS} touch-pan-y"
      {...pointing(() => (picked = undefined), read)}
      {onkeydown}
    >
      {#each y.ticks(4) as t (t)}
        <line
          x1={pad.left}
          x2={width - pad.right}
          y1={y(t)}
          y2={y(t)}
          stroke={t === 0 ? ink.mixed : ink.hairline}
        />
        <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick"
          >{formatChange(t)}</text
        >
      {/each}
      <!-- Each the double of the one before. -->
      {#each [150e3, 300e3, 600e3] as t (t)}
        <line
          x1={x(t)}
          x2={x(t)}
          y1={height - pad.bottom}
          y2={height - pad.bottom + 5}
          stroke={ink.axis}
        />
        <text x={x(t)} y={height - pad.bottom + 18} text-anchor="middle" class="tick"
          >{formatAmount(t)}</text
        >
      {/each}
      <text
        x={(pad.left + width - pad.right) / 2}
        y={height - 6}
        text-anchor="middle"
        class="axis-title">Median property value, {from} (log scale)</text
      >
      <text x="0" y="12" class="axis-title">Change in records, {from} to {to}</text>
      <polyline
        points={values.map((v) => `${String(x(v))},${String(trend(x(v)))}`).join(" ")}
        fill="none"
        stroke={ink.mixed}
        stroke-width="2"
        stroke-linecap="round"
      />
      {#each states as s (s.code)}
        {@const label = labels[s.code]}
        <circle
          cx={x(s.from_value)}
          cy={y(s.change)}
          r={R}
          fill={palette.categorical[0]}
          opacity={picked && picked !== s ? 0.25 : 1}
          stroke={picked === s ? ink.primary : ink.surface}
          stroke-width={picked === s ? 2.5 : 1}
        />
        {#if label}
          <text
            x={label.x}
            y={label.y}
            dy="0.35em"
            text-anchor="middle"
            class={["mark-label", picked === s ? "fill-ink font-semibold" : "fill-tinted"]}
            opacity={picked && picked !== s ? 0.35 : 1}>{s.code}</text
          >
        {/if}
      {/each}
    </svg>
  {/if}
  <p class="sr-only" aria-live="polite">
    {picked?.name}
    {facts.map((f) => `${f.label} ${f.value}, ${f.aside ?? ""}`).join("; ")}
  </p>
  {#if picked}
    {@const at = y(picked.change)}
    <!-- Under the dot, or over it where the card would not fit below. -->
    <Tip
      {...beside(x(picked.from_value), width)}
      top={at < height - 120 ? at + R + 8 : undefined}
      bottom={at < height - 120 ? undefined : height - at + R + 8}
      title="{picked.name} · {picked.code}"
      sub="{from} to {to}"
      {facts}
    />
  {/if}
</div>
