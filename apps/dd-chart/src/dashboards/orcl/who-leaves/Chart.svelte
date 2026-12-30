<script lang="ts">
  // A unit chart, hand-drawn: a square a firm, ten across, in four blocks that stand on one line (or
  // two by two on a phone), by what the firm filed for the quarter. The firms that have left since
  // come first in each block, from the bottom, in order of their ceasing day.
  import { ink } from "../../../palette";
  import { formatDay, formatPercent, formatQuarterMonths, plural, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import { COHORTS, firmsOf, leftOf, type Cohort, type Firm, type Leaving } from "./load";
  import { shortName } from "./words";

  let { leaving, cohort }: { leaving: Leaving; cohort: Cohort } = $props();

  // Left or not is no category of the palette's: the leavers are in the figure's own ink, and the
  // rest in a faint mix of it, 13:1 apart on the light figure and 3:1 on the dark one, by lightness
  // alone. Both keep their value in a white tooltip, as the palette's variables do.
  const LEFT = "var(--palette-ink)";
  /** A firm still on the register: context, fainter than the grey of a folded group. */
  const STILL = "color-mix(in srgb, var(--palette-ink) 16%, var(--figure-background))";
  /** The figure itself, for the dot knocked out of a square. */
  const HOLE = "var(--figure-background)";

  /**
   * How a square is drawn. A leaver is solid; one that left on the day most did has a dot knocked
   * out of it, a lesser cue than the fill; one whose company is back as a new entry is an outline.
   */
  interface Mark {
    readonly left: boolean;
    readonly commonest: boolean;
    readonly back: boolean;
  }
  const markOf = (firm: Firm): Mark => ({
    left: firm.ceased !== undefined,
    commonest: firm.ceased === leaving.commonest,
    back: firm.back !== undefined,
  });
  const anyBack = $derived(
    leaving.cohorts.all.some((band) => band.firms.some((firm) => firm.back !== undefined)),
  );
  const key = $derived<readonly { readonly label: string; readonly mark: Mark }[]>([
    {
      label: `Still registered on ${formatDay(leaving.crawled)}`,
      mark: { left: false, commonest: false, back: false },
    },
    { label: "Left the register", mark: { left: true, commonest: false, back: false } },
    {
      label: `Left on ${formatDay(leaving.commonest)}, the commonest day`,
      mark: { left: true, commonest: true, back: false },
    },
    ...(anyBack
      ? [
          {
            label: "Left, and back as a new entry",
            mark: { left: true, commonest: false, back: true },
          },
        ]
      : []),
  ]);

  /** Squares in a row. */
  const ACROSS = 10;
  /** Over a block: its count, and the share under it. */
  const HEAD = 44;
  /** Under a block: its name. */
  const FOOT = 24;
  /** From one line of the label of a notable firm to the next. */
  const LINE = 15;

  let width = $state(0);
  const bands = $derived(leaving.cohorts[cohort]);
  const months = $derived(formatQuarterMonths(leaving.quarter));
  /** A remark without the date it opens with: "2026-06-30: Merged with Pagefield". */
  const undated = (note: string): string =>
    note.replace(/^\d{1,4}[-/]\d{1,2}[-/]\d{1,4}\s*[:–-]?\s*/, "");

  /**
   * The one leaver among the firms naming most, if there is just one: it is named on the chart, with
   * the Registrar's remark on it. The room for its label is kept whichever firms are shown.
   */
  const loneLeaver = (of: Cohort): Firm | undefined => {
    const last = leaving.cohorts[of].at(-1);
    return last?.left === 1 ? last.firms[0] : undefined;
  };
  const labelled = $derived(loneLeaver(cohort));
  const labelRoom = loneLeaver("all") === undefined ? 0 : 2 * LINE + 16;

  /** Where everything stands at this width: the rows are those of all the firms, so no pick moves a block. */
  const layout = $derived.by(() => {
    const perTier = width >= 600 ? 4 : 2;
    const column = width / perTier;
    const pitch = Math.max(6, Math.min(24, Math.floor((column - 14) / ACROSS)));
    const side = pitch - (pitch >= 18 ? 3 : 2);
    const rows = leaving.cohorts.all.map((band) => Math.ceil(band.firms.length / ACROSS));
    const tiers = Array.from({ length: Math.ceil(bands.length / perTier) }, (_, t) =>
      Math.max(1, ...rows.slice(t * perTier, (t + 1) * perTier)),
    );
    const blocks = bands.map((band, n) => {
      const tier = Math.floor(n / perTier);
      const floor = tiers
        .slice(0, tier + 1)
        .reduce((y, deep, t) => y + HEAD + deep * pitch + (t < tier ? FOOT + 14 : 0), 0);
      const x0 = (n % perTier) * column;
      const top = floor - Math.max(1, Math.ceil(band.firms.length / ACROSS)) * pitch;
      return { band, x0, floor, top };
    });
    const floor = blocks.at(-1)?.floor ?? 0;
    return { pitch, side, blocks, blockW: ACROSS * pitch - (pitch - side), floor };
  });
  const height = $derived(layout.floor + FOOT + labelRoom + 2);

  /** The lone leaver's label: under its square, shifted left where the chart's edge is too near. */
  const label = $derived.by(() => {
    const block = layout.blocks.at(-1);
    if (labelled === undefined || block === undefined) return undefined;
    const said = undated(labelled.note);
    const lines = [shortName(labelled.name), ...(said === "" ? [] : [`Registrar: “${said}”`])];
    const wide = Math.max(...lines.map(textWidth));
    const stem = block.x0 + layout.side / 2;
    return { lines, stem, x: Math.max(0, Math.min(stem - 3, width - wide - 1)) };
  });

  // The firm whose square the pointer is on, or in whose cell: the gaps between squares are not dead.
  let over = $state.raw<Firm>();
  const hit = $derived(
    layout.blocks.flatMap(({ band, x0, floor }) => {
      const i = over === undefined ? -1 : band.firms.indexOf(over);
      return over === undefined || i < 0
        ? []
        : [
            {
              firm: over,
              x: x0 + (i % ACROSS) * layout.pitch + layout.side / 2,
              y: floor - Math.floor(i / ACROSS) * layout.pitch - layout.side / 2,
            },
          ];
    })[0],
  );
  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    over = layout.blocks.flatMap(({ band, x0, floor }) => {
      const col = Math.floor((px - x0) / layout.pitch);
      const row = Math.floor((floor - py) / layout.pitch);
      const firm =
        col >= 0 && col < ACROSS && row >= 0 ? band.firms[row * ACROSS + col] : undefined;
      return firm === undefined ? [] : [firm];
    })[0];
  }

  /** Under a block's count: its share too, where the block is big enough for one to mean much. */
  const hadLeft = (part: number, total: number): string =>
    total < 10 ? "had left" : `had left (${formatPercent(part / total, 0)})`;
</script>

{#snippet square(mark: Mark, x: number, y: number, side: number)}
  {#if mark.back}
    <rect
      x={x + 0.75}
      y={y + 0.75}
      width={side - 1.5}
      height={side - 1.5}
      rx="1"
      fill="none"
      stroke={LEFT}
      stroke-width="1.5"
    />
  {:else}
    <rect {x} {y} width={side} height={side} rx="1.5" fill={mark.left ? LEFT : STILL} />
  {/if}
  {#if mark.commonest}
    <circle
      cx={x + side / 2}
      cy={y + side / 2}
      r={Math.max(1.5, side * 0.14)}
      fill={mark.back ? LEFT : HOLE}
    />
  {/if}
{/snippet}
<!-- The key's swatches are the squares themselves, dot and outline and all, which a flat swatch cannot show. -->
<ul class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label="What became of the firm">
  {#each key as item (item.label)}
    <li class="inline-flex items-center gap-1.5">
      <svg width="10" height="10" class="shrink-0" aria-hidden="true">
        {@render square(item.mark, 0, 0, 10)}
      </svg>
      {item.label}
    </li>
  {/each}
</ul>

<div class="font-chart">
  <p class="axis-title mb-1">
    Firms, by the clients named on their return for {months}
  </p>
  <div
    class="relative"
    style:height="{height}px"
    bind:clientWidth={width}
    role="img"
    aria-label="Four blocks of squares, one square a firm that filed for {months}, {COHORTS[cohort]
      .label}: {bands
      .map(
        (b) =>
          `${b.long}, ${plural(b.firms.length, 'firm')}, of which ${String(b.left)} had left by ${formatDay(leaving.crawled)}`,
      )
      .join('; ')}; in all, {String(leftOf(bands))} of {String(
      firmsOf(bands),
    )} had left. The table view has every firm."
  >
    {#if width > 0}
      <svg
        {width}
        {height}
        class="block touch-pan-y select-none"
        aria-hidden="true"
        onpointermove={point}
        onpointerdown={point}
        onpointerleave={() => (over = undefined)}
      >
        {#each layout.blocks as { band, x0, floor, top } (band.key)}
          <text x={x0} y={top - 24} class="fill-ink text-[17px] font-semibold tabular-nums">
            {band.left} of {band.firms.length}
          </text>
          <text x={x0} y={top - 8} class="tick">
            {hadLeft(band.left, band.firms.length)}
          </text>
          {#each band.firms as firm, i (firm.id)}
            {@render square(
              markOf(firm),
              x0 + (i % ACROSS) * layout.pitch,
              floor - Math.floor(i / ACROSS) * layout.pitch - layout.side,
              layout.side,
            )}
          {/each}
          <line
            x1={x0}
            x2={x0 + layout.blockW}
            y1={floor + 2.5}
            y2={floor + 2.5}
            stroke={ink.axis}
          />
          <text
            x={x0 + layout.blockW / 2}
            y={floor + 18}
            text-anchor="middle"
            class="tick fill-ink font-semibold">{band.label}</text
          >
        {/each}
        {#if label !== undefined}
          <line
            x1={label.stem}
            x2={label.stem}
            y1={layout.floor + 1}
            y2={layout.floor + FOOT + 6}
            stroke={ink.mixed}
          />
          {#each label.lines as line, i (i)}
            <text
              x={label.x}
              y={layout.floor + FOOT + 19 + i * LINE}
              class="mark-label"
              fill={i === 0 ? ink.primary : ink.secondary}>{line}</text
            >
          {/each}
        {/if}
        {#if hit !== undefined}
          <rect
            x={hit.x - layout.side / 2 - 2}
            y={hit.y - layout.side / 2 - 2}
            width={layout.side + 4}
            height={layout.side + 4}
            rx="3"
            fill="none"
            stroke={ink.primary}
            stroke-width="1.5"
          />
        {/if}
      </svg>
      {#if hit !== undefined}
        {@const firm = hit.firm}
        <Tip x={hit.x} y={hit.y} gap={layout.side / 2 + 8} {width} {height}>
          <p class="max-w-64 text-[13px] font-semibold whitespace-normal">{firm.name}</p>
          <table class="mt-1 tabular-nums">
            <tbody>
              <tr>
                <td class="pr-3 text-secondary">Filed for {months}</td>
                <td>{firm.clients === 0 ? "nil return" : plural(firm.clients, "client")}</td>
              </tr>
              <tr>
                <td class="pr-3 text-secondary">Registered since</td>
                <td>{formatDay(firm.registered)}</td>
              </tr>
              <tr>
                <td class="pr-3 text-secondary">
                  <!-- On a chip of the figure, as its ink is near white where the system is dark. -->
                  <svg
                    width="14"
                    height="14"
                    class="on-figure mr-1 inline-block rounded-[2px] align-[-3px]"
                    aria-hidden="true"
                  >
                    {@render square(markOf(firm), 2, 2, 10)}
                  </svg>{firm.ceased === undefined ? "Still registered" : "Left the register"}
                </td>
                <td>
                  {firm.ceased === undefined
                    ? `at ${formatDay(leaving.crawled)}`
                    : formatDay(firm.ceased)}
                </td>
              </tr>
              {#if firm.back !== undefined}
                <tr>
                  <td class="pr-3 text-secondary">Back as a new entry</td>
                  <td>{formatDay(firm.back.on)}</td>
                </tr>
              {/if}
            </tbody>
          </table>
          {#if firm.ceased !== undefined && firm.note !== ""}
            <p class="mt-1 max-w-64 whitespace-normal text-secondary">
              Registrar’s note: {firm.note}
            </p>
          {/if}
        </Tip>
      {/if}
    {/if}
  </div>
</div>
