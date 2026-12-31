<script lang="ts">
  import { TEXT } from "../../font";
  import { ink } from "../../palette";
  import { textWidth } from "./format";

  // A phrase that points at a mark, in the page's one style: 12 px text and a hairline leader from
  // the text to the mark, or a bracket where it speaks of a span. At most three a chart; value
  // labels, a name beside a dot, a series' end label and the label of a reference rule are not
  // annotations and are plain `mark-label` text. An SVG group for inside a chart's <Svg>.
  let {
    x,
    y,
    text,
    anchor = "start",
    to,
    span,
  }: {
    /** Where the first line's baseline starts, is centred or ends. */
    x: number;
    y: number;
    /** The phrase; each string of a list is a line. */
    text: string | readonly string[];
    anchor?: "start" | "middle" | "end";
    /** The mark it points at: a leader runs to it from the nearest edge of the text. */
    to?: { readonly x: number; readonly y: number };
    /**
     * The span it speaks of, in place of `to`: a bracket from one end to the other of a level or
     * upright line, its ticks turned away from the text.
     */
    span?: { readonly x1: number; readonly y1: number; readonly x2: number; readonly y2: number };
  } = $props();

  const LEADING = 14;
  const TICK = 5;
  const lines = $derived(typeof text === "string" ? [text] : text);
  /** The text's box, a little wider than its ink. */
  const box = $derived.by(() => {
    const width = Math.max(0, ...lines.map(textWidth));
    const left = anchor === "start" ? x : anchor === "middle" ? x - width / 2 : x - width;
    return {
      left: left - 3,
      right: left + width + 3,
      top: y - TEXT.markLabel + 1,
      bottom: y + (lines.length - 1) * LEADING + 4,
    };
  });
  /** The leader: from the point of the box nearest the mark to just short of the mark. */
  const leader = $derived.by(() => {
    if (to === undefined) return undefined;
    const from = {
      x: Math.min(Math.max(to.x, box.left), box.right),
      y: Math.min(Math.max(to.y, box.top), box.bottom),
    };
    const length = Math.hypot(to.x - from.x, to.y - from.y);
    if (length < 6) return undefined;
    const short = (length - 3) / length;
    return {
      from,
      to: { x: from.x + (to.x - from.x) * short, y: from.y + (to.y - from.y) * short },
    };
  });
  /** The bracket's path: the span, with a tick at each end pointing away from the text. */
  const bracket = $derived.by(() => {
    if (span === undefined) return undefined;
    const { x1, y1, x2, y2 } = span;
    const level = Math.abs(y2 - y1) < Math.abs(x2 - x1);
    const middle = { x: (box.left + box.right) / 2, y: (box.top + box.bottom) / 2 };
    const away = level ? (middle.y < y1 ? TICK : -TICK) : middle.x < x1 ? TICK : -TICK;
    return level
      ? `M${String(x1)},${String(y1 + away)}V${String(y1)}H${String(x2)}V${String(y1 + away)}`
      : `M${String(x1 + away)},${String(y1)}H${String(x1)}V${String(y2)}H${String(x1 + away)}`;
  });
</script>

<g class="annotation" pointer-events="none">
  {#if leader !== undefined}
    <line
      x1={leader.from.x}
      y1={leader.from.y}
      x2={leader.to.x}
      y2={leader.to.y}
      stroke={ink.secondary}
      stroke-width="0.75"
    />
  {/if}
  {#if bracket !== undefined}
    <path d={bracket} fill="none" stroke={ink.secondary} stroke-width="0.75" />
  {/if}
  <!-- Knocked out of whatever is behind it. -->
  <text
    {x}
    {y}
    text-anchor={anchor}
    class="mark-label"
    fill={ink.primary}
    stroke={ink.surface}
    stroke-width="3"
    stroke-linejoin="round"
    paint-order="stroke"
  >
    {#each lines as line, i (i)}
      <tspan {x} dy={i === 0 ? 0 : LEADING}>{line}</tspan>
    {/each}
  </text>
</g>
