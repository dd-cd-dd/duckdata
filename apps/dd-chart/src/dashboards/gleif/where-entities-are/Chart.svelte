<script lang="ts">
  // A map of circles with a ranked strip beside it, or under it where there is no room. A circle's
  // whole area is a place's LEIs and its blue part those that are current, on one scale, so the grey
  // ring is what has lapsed; the strip has the same two as a stacked bar, with the numbers. A place
  // under the pointer, or stepped to with the arrow keys, is ringed on the map and shaded in the
  // strip at once. layout.ts says where the circles stand.
  import { scaleLinear } from "d3-scale";
  import { ink, labelInk } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR } from "../data";
  import {
    formatCompact,
    formatCount,
    formatPercent,
    formatPercentWhole,
    textWidth,
  } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import { HEIGHT, WIDTH, inEurope, layOut } from "./layout";
  import { TOP, type Place, type World } from "./load";

  let { world }: { world: World } = $props();

  let width = $state(0);
  let box = $state<HTMLElement>();

  // The strip beside the map, from the width at which both can be read.
  const beside = $derived(width >= 900);
  const GAP = $derived(beside ? 28 : 20);
  const mapWidth = $derived(beside ? Math.round((width - GAP) * 0.65) : width);
  /** Px to a unit of the layout. */
  const scale = $derived(mapWidth / WIDTH);
  const mapHeight = $derived(HEIGHT * scale);
  /** Room above the map for the words over Europe, whose northern circles reach its top. */
  const LINTEL = 26;
  const form = $derived(mapWidth < 560 ? "narrow" : "wide");
  const layout = $derived(layOut(world.places, world.land, form));

  // The strip: a heading, the ten largest, a line that says what they hold, and those after them.
  const HEAD = 26;
  const ROW = 19;
  const BREAK = 26;
  const rows = $derived(world.places.slice(0, width < 640 ? 12 : 20));
  const stripWidth = $derived(beside ? width - mapWidth - GAP : width);
  const stripX = $derived(beside ? mapWidth + GAP : 0);
  const stripHeight = $derived(HEAD + rows.length * ROW + BREAK);
  const height = $derived(
    Math.ceil(
      beside ? Math.max(LINTEL + mapHeight, stripHeight) : LINTEL + mapHeight + GAP + stripHeight,
    ),
  );
  const mapY = $derived(beside ? Math.max(LINTEL, (height - mapHeight) / 2) : LINTEL);
  const stripY = $derived(beside ? 0 : LINTEL + mapHeight + GAP);
  /** The top of a row, inside the strip. */
  const rowY = (i: number): number => HEAD + i * ROW + (i >= TOP ? BREAK : 0);
  const CODE = 24;
  /** The right-hand columns: the total, and the share that is current. */
  const TOTAL = 44;
  const SHARE = 50;
  const barX = $derived(CODE + Math.ceil(Math.max(...rows.map((p) => textWidth(p.name)))) + 8);
  const bar = $derived(
    scaleLinear()
      .domain([0, world.places[0].total])
      .range([0, Math.max(1, stripWidth - barX - TOTAL - SHARE)]),
  );
  /** Whole percent, but for a share so small that rounding would change it: China's 2.5%. */
  const shareText = (p: Place): string =>
    formatPercent(p.current / p.total, p.current / p.total < 0.1 ? 1 : 0);
  const topShare = $derived(
    world.places.slice(0, TOP).reduce((sum, p) => sum + p.current, 0) / world.current,
  );

  /** The circles in px of the figure. */
  const spots = $derived(
    layout.spots.map((s) => ({
      place: s.place,
      x: s.x * scale,
      y: mapY + s.y * scale,
      outer: s.outer * scale,
      inner: s.inner * scale,
    })),
  );
  const spotOf = (code: string) => spots.find((s) => s.place.code === code);

  /**
   * Europe, bracketed: its circles stand well off their countries, over the Atlantic and the Arctic,
   * and would not be read as Europe without it.
   */
  const europe = $derived.by(() => {
    const inside = spots.filter((s) => inEurope(s.place.code));
    if (inside.length === 0) return undefined;
    const [x1, x2] = [
      Math.min(...inside.map((s) => s.x - s.outer)),
      Math.max(...inside.map((s) => s.x + s.outer)),
    ];
    const y = Math.min(...inside.map((s) => s.y - s.outer)) - 8;
    const count = world.places.slice(0, TOP).filter((p) => inEurope(p.code)).length;
    return {
      text: `Europe, spread out to fit${form === "wide" ? `: ${String(count)} of the top ten` : ""}`,
      x: (x1 + x2) / 2,
      y: y - 6,
      span: { x1, y1: y, x2, y2: y },
    };
  });
  /** China, named on the map as the place whose circle is nearly all grey. */
  const china = $derived.by(() => {
    const spot = spotOf("CN");
    if (spot === undefined) return undefined;
    const { total, current } = spot.place;
    const text = [
      `China: ${form === "narrow" ? formatCompact(total) : formatCount(total)} LEIs,`,
      `${formatPercent(current / total)} current`,
    ];
    const half = Math.max(...text.map(textWidth)) / 2 + 2;
    return {
      text,
      // On a phone as far right as it goes, clear of Finland.
      x: form === "narrow" ? mapWidth - half : Math.min(spot.x + 40 * scale, mapWidth - half),
      y: Math.max(mapY + 12, spot.y - 112 * scale),
      to: { x: spot.x, y: spot.y - spot.outer },
    };
  });
  /** The Cayman Islands against Poland, while they have more; no room for it on a phone. */
  const cayman = $derived.by(() => {
    const [spot, poland] = [spotOf("KY"), spotOf("PL")];
    if (spot === undefined || poland === undefined || form === "narrow") return undefined;
    if (spot.place.current <= poland.place.current) return undefined;
    return {
      text: ["Cayman Islands:", `${formatCount(spot.place.current)} current,`, "more than Poland"],
      x: spot.x - 72 * scale,
      y: spot.y + 62 * scale,
      to: { x: spot.x - spot.outer * 0.8, y: spot.y + spot.outer * 0.8 },
    };
  });
  /** The size legend, in the empty South Pacific: circles that share their lowest point. */
  const sizes = $derived([400_000, 100_000].map((n) => ({ n, r: layout.radius(n) * scale })));
  const legend = $derived({ x: 70 * scale, y: mapY + 446 * scale });

  // The place asked about, and from where: over the strip its tooltip is there only when the map may
  // be off the screen.
  let at = $state.raw<{ readonly place: Place; readonly from: "map" | "strip" | "keys" }>();
  const spot = $derived(at === undefined ? undefined : spotOf(at.place.code));
  const row = $derived(at === undefined ? -1 : rows.indexOf(at.place));

  /** How near, in px, a pointer must come to the edge of a circle: most are too small to hit. */
  const NEAR = 10;
  function point(e: MouseEvent) {
    if (box === undefined) return;
    const bounds = box.getBoundingClientRect();
    const [px, py] = [e.clientX - bounds.left, e.clientY - bounds.top];
    if (beside ? px > mapWidth + GAP / 2 : py > stripY - GAP / 2) {
      const place = rows.find((_, i) => {
        const y = py - stripY - rowY(i);
        return y >= 0 && y < ROW;
      });
      at = place === undefined ? undefined : { place, from: "strip" };
      return;
    }
    const near = spots.reduce<{ place: Place; far: number } | undefined>((best, s) => {
      const far = Math.hypot(s.x - px, s.y - py) - s.outer;
      return far <= NEAR && (best === undefined || far < best.far) ? { place: s.place, far } : best;
    }, undefined);
    at = near === undefined ? undefined : { place: near.place, from: "map" };
  }
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || box?.contains(e.target) !== true) at = undefined;
  }
  function onkeydown(e: KeyboardEvent) {
    const last = world.places.length - 1;
    const now = at === undefined ? -1 : world.places.indexOf(at.place);
    const steps: Partial<Record<string, number>> = {
      ArrowDown: now + 1,
      ArrowRight: now + 1,
      ArrowUp: now - 1,
      ArrowLeft: now - 1,
      PageDown: now + 10,
      PageUp: now - 10,
      Home: 0,
      End: last,
    };
    if (e.key === "Escape" && at !== undefined) {
      at = undefined;
      e.preventDefault();
      return;
    }
    const to = steps[e.key];
    if (to === undefined) return;
    e.preventDefault();
    const place = world.places[Math.max(0, Math.min(last, to))];
    if (place !== undefined) at = { place, from: "keys" };
  }

  const facts = (p: Place): { label: string; value: string; colour?: string }[] => [
    { label: "Current", value: formatCount(p.current), colour: COLOUR.entity },
    { label: "Lapsed", value: formatCount(p.lapsed), colour: COLOUR.context },
    { label: "Share current", value: formatPercent(p.current / p.total) },
    { label: "Share that are funds", value: formatPercent(p.funds / p.total) },
    {
      label: "Rank by LEIs",
      value: `${formatCount(world.places.indexOf(p) + 1)} of ${formatCount(world.places.length)}`,
    },
  ];
  /** What the arrow keys have come to, for a screen reader. */
  const spoken = $derived(
    at?.from === "keys"
      ? `${at.place.name}: ${facts(at.place)
          .map((f) => `${f.label} ${f.value}`)
          .join(", ")}`
      : "",
  );
</script>

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

<div class="font-chart space-y-3">
  <Key
    label="Whether an LEI is current"
    mark="dot"
    items={[
      {
        label: "Current",
        colour: COLOUR.entity,
        gloss: "The LEI is issued, and renewed when due",
      },
      {
        label: "Lapsed",
        colour: COLOUR.context,
        gloss: "The LEI was not renewed when due; the entity may well be alive",
      },
    ]}
  />
  <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="relative outline-offset-4 focus-visible:outline-2 focus-visible:outline-ink"
    style:height="{height}px"
    bind:this={box}
    bind:clientWidth={width}
    role="application"
    aria-roledescription="map"
    aria-label="A circle for each of {world.places
      .length} countries and territories, its area the LEIs under its law, current and lapsed, and bars for the {rows.length} with most. Arrow keys step through the places from the largest; the table view has every one."
    tabindex="0"
    onpointermove={(e) => {
      if (e.pointerType === "mouse") point(e);
    }}
    onclick={point}
    onpointerleave={(e) => {
      if (e.pointerType === "mouse") at = undefined;
    }}
    {onkeydown}
    onblur={() => (at = undefined)}
  >
    {#if width > 0}
      <svg {width} {height} class="block" aria-hidden="true">
        <path
          d={layout.land}
          transform="translate(0 {mapY}) scale({scale})"
          fill={ink.track}
          pointer-events="none"
        />

        {#each sizes as s (s.n)}
          <circle cx={legend.x} cy={legend.y - s.r} r={s.r} fill="none" stroke={ink.mixed} />
          <line
            x1={legend.x}
            x2={legend.x + (sizes[0]?.r ?? 0) + 6}
            y1={legend.y - 2 * s.r}
            y2={legend.y - 2 * s.r}
            stroke={ink.axis}
          />
          <text
            x={legend.x + (sizes[0]?.r ?? 0) + 9}
            y={legend.y - 2 * s.r}
            dy="0.32em"
            class="tick">{formatCompact(s.n)}{s === sizes[0] ? " LEIs" : ""}</text
          >
        {/each}

        {#each spots as s (s.place.code)}
          <circle cx={s.x} cy={s.y} r={s.outer} fill={COLOUR.context} />
          <circle cx={s.x} cy={s.y} r={s.inner} fill={COLOUR.entity} />
          <!-- On the blue, or over its edge on to the grey, which takes the same ink; China's blue is
            too small for that, and its annotation names it. Only codes the strip spells out. -->
          {#if rows.includes(s.place) && s.inner >= 6 && textWidth(s.place.code) / 2 + 2 <= s.outer}
            <text
              x={s.x}
              y={s.y}
              dy="0.35em"
              text-anchor="middle"
              class="mark-label"
              fill={labelInk(COLOUR.entity)}>{s.place.code}</text
            >
          {/if}
        {/each}
        {#if spot !== undefined}
          <circle
            cx={spot.x}
            cy={spot.y}
            r={spot.outer + 2}
            fill="none"
            stroke={ink.primary}
            stroke-width="2"
          />
        {/if}
        {#if europe !== undefined}
          <Annotation
            x={europe.x}
            y={europe.y}
            anchor="middle"
            text={europe.text}
            span={europe.span}
          />
        {/if}
        {#if china !== undefined}
          <Annotation x={china.x} y={china.y} anchor="middle" text={china.text} to={china.to} />
        {/if}
        {#if cayman !== undefined}
          <Annotation x={cayman.x} y={cayman.y} anchor="end" text={cayman.text} to={cayman.to} />
        {/if}

        <g transform="translate({stripX} {stripY})">
          <text x="0" y="13" class="axis-title">The {rows.length} with most LEIs</text>
          <text x={stripWidth - SHARE} y="13" text-anchor="end" class="tick">LEIs</text>
          <text x={stripWidth} y="13" text-anchor="end" class="tick">Current</text>
          {#each rows as p, i (p.code)}
            {@const y = rowY(i)}
            {#if i === row}
              <rect x="-4" {y} width={stripWidth + 8} height={ROW} fill={ink.track} />
            {/if}
            <text x="0" y={y + ROW / 2} dy="0.35em" class="tick">{p.code}</text>
            <text x={CODE} y={y + ROW / 2} dy="0.35em" class="mark-label" fill={ink.primary}
              >{p.name}</text
            >
            <rect x={barX} y={y + 3} width={bar(p.current)} height={ROW - 6} fill={COLOUR.entity} />
            <rect
              x={barX + bar(p.current)}
              y={y + 3}
              width={bar(p.lapsed)}
              height={ROW - 6}
              fill={COLOUR.context}
            />
            <text
              x={stripWidth - SHARE}
              y={y + ROW / 2}
              dy="0.35em"
              text-anchor="end"
              class="mark-label tabular-nums"
              fill={ink.primary}>{formatCompact(p.total)}</text
            >
            <text
              x={stripWidth}
              y={y + ROW / 2}
              dy="0.35em"
              text-anchor="end"
              class="mark-label tabular-nums"
              fill={ink.primary}>{shareText(p)}</text
            >
          {/each}
          <!-- The title's ten, marked off, with what they hold. -->
          <line
            x1="0"
            x2={stripWidth}
            y1={rowY(TOP) - BREAK + 3}
            y2={rowY(TOP) - BREAK + 3}
            stroke={ink.axis}
          />
          <text
            x={stripWidth}
            y={rowY(TOP) - BREAK + 17}
            text-anchor="end"
            class="mark-label"
            fill={ink.primary}>These ten: {formatPercentWhole(topShare)} of all current LEIs</text
          >
        </g>
      </svg>

      {#if at !== undefined}
        {@const p = at.place}
        {#if beside && spot !== undefined}
          <Tip x={spot.x} y={spot.y} gap={spot.outer + 10} width={mapWidth + GAP - 6} {height}>
            <TipRows title={p.name} rows={facts(p)} />
          </Tip>
        {:else}
          <!-- No room beside a mark on a narrow figure: the tooltip hangs under it. -->
          {@const under =
            at.from === "strip" || spot === undefined
              ? { x: barX, y: stripY + rowY(Math.max(0, row)) + ROW + 4 }
              : { x: spot.x, y: spot.y + spot.outer + 8 }}
          <div class="absolute inset-x-0" style:top="{under.y}px">
            <Tip x={under.x} y={0} gap={0} {width} height={0}>
              <TipRows title={p.name} rows={facts(p)} />
            </Tip>
          </div>
        {/if}
      {/if}
      <p class="sr-only" aria-live="polite">
        {spoken}
      </p>
    {/if}
  </div>
</div>
