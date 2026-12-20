<script lang="ts">
  import { fade } from "svelte/transition";
  import { prefersReducedMotion } from "svelte/motion";
  import { ink } from "../../../palette";
  import { isLenderKind, LENDER_KIND_ORDER, LENDER_KINDS } from "../data";
  import { formatCompact, formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import { beside, FOCUS, type Fact } from "../ui";
  import { BAR, LINE, layout, type Link, type Node } from "./flows";
  import type { Preset, Products } from "./model";

  // Parallel sets: lender type, then the cut's two product dimensions, every column the same
  // total, each ribbon one lender type's loans taking one path, so a type stays traceable to the
  // right-hand column. Hovering a ribbon or a node (or stepping through the nodes with the arrow
  // keys) names it; changing the cut fades the new layout in, as its ribbons change topology.
  let { products, preset }: { products: Products; preset: Preset } = $props();

  const uid = $props.id();
  let width = $state(0);
  const wide = $derived(width >= 640);
  const height = $derived(wide ? 480 : 420);
  const flows = $derived(layout(products, preset, { width, height, wide }));
  const font = $derived(wide ? 12 : 11);

  // The pointer's or keyboard's mark, held as the key of a node or ribbon and looked up in the
  // current layout, so a change of cut never leaves a stale tooltip.
  let at = $state<string>();
  const node = $derived(flows.nodes.find((n) => n.key === at));
  const link = $derived(flows.links.find((l) => l.key === at));
  const ribbon = (l: Link): number =>
    link !== undefined
      ? l === link
        ? 0.95
        : 0.15
      : node !== undefined
        ? l.source === node || l.target === node
          ? 0.95
          : 0.15
        : 0.75;

  const fill = (n: Node): string =>
    n.unknown
      ? `url(#${uid}-hatch)`
      : n.dim === "kind" && isLenderKind(n.id)
        ? LENDER_KINDS[n.id].fill
        : ink.tinted;
  const pct = (f: number): string => formatPercent(f, f < 0.1 ? 1 : 0);
  /** A value's name run on in a sentence: lower case, but not a name (FHA, Ginnie Mae). */
  const lc = (s: string): string =>
    /^([A-Z]{2}|Fannie|Ginnie)/.test(s) ? s : s.charAt(0).toLowerCase() + s.slice(1);
  /** Where the pointer is in the drawing: a ribbon's tooltip sits beside it. */
  let pointer = $state({ x: 0, y: 0 });

  function onkeydown(e: KeyboardEvent) {
    const list = flows.nodes;
    const i = list.findIndex((n) => n.key === at);
    const moves: Partial<Record<string, Node | undefined>> = {
      ArrowDown: list[Math.min(list.length - 1, i + 1)],
      ArrowRight: list[Math.min(list.length - 1, i + 1)],
      ArrowUp: list[Math.max(0, i - 1)],
      ArrowLeft: list[Math.max(0, i - 1)],
      Home: list[0],
      End: list.at(-1),
    };
    const next = moves[e.key];
    if (next === undefined) return;
    e.preventDefault();
    at = next.key;
  }

  /** What a node says of its lender types: "non-bank lenders 66%, banks 25%, credit unions 9%". */
  const breakdown = (n: Node): string =>
    LENDER_KIND_ORDER.map(
      (k) => `${LENDER_KINDS[k].plural.toLowerCase()} ${pct(n.byKind[k] / n.loans)}`,
    ).join(", ");
  const valueText = $derived.by(() => {
    if (link !== undefined)
      return `${LENDER_KINDS[link.kind].plural}, ${link.source.label} to ${link.target.label}: ${formatCompact(link.loans)} loans`;
    const n = node ?? flows.nodes[0];
    if (n === undefined) return "";
    return `${n.label}: ${formatCompact(n.loans)} loans, ${pct(n.loans / products.loans)} of all${n.column === 0 ? "" : `; ${breakdown(n)}`}`;
  });

  const linkFacts = (l: Link): readonly Fact[] =>
    l.gap === 0
      ? [
          { label: "Loans", value: formatCompact(l.loans), strong: true },
          { label: "Of this type's loans", value: pct(l.loans / l.source.loans) },
          { label: `Of ${lc(l.target.label)}`, value: pct(l.loans / l.target.loans) },
        ]
      : [
          { label: "Loans", value: formatCompact(l.loans), strong: true },
          {
            label: `Of this type's loans in ${lc(l.source.label)}`,
            value: pct(l.loans / l.source.byKind[l.kind]),
          },
          {
            label: `Of all lenders' ${lc(l.source.label)} → ${lc(l.target.label)}`,
            value: pct(l.loans / l.path),
          },
        ];
  /** A tooltip's top: beside the mark, kept inside the drawing. */
  const tipTop = (y: number): number => Math.max(4, Math.min(y - 24, height - 210));
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-label="Loans originated in {products.year}, from lender type through {flows.heads[1]
        ?.text} to {flows.heads[2]
        ?.text}: the arrow keys step through the bars, column by column, top to bottom"
      aria-valuemin={0}
      aria-valuemax={Math.max(0, flows.nodes.length - 1)}
      aria-valuenow={Math.max(
        0,
        flows.nodes.findIndex((n) => n.key === (node?.key ?? at)),
      )}
      aria-valuetext={valueText}
      class={FOCUS}
      {onkeydown}
      onpointermove={(e) => {
        const box = e.currentTarget.getBoundingClientRect();
        pointer = { x: e.clientX - box.left, y: e.clientY - box.top };
      }}
      onpointerleave={() => (at = undefined)}
      onblur={() => (at = undefined)}
    >
      <defs>
        <pattern
          id="{uid}-hatch"
          width="4"
          height="4"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(45)"
        >
          <rect width="4" height="4" fill={ink.light} />
          <line x1="0" y1="0" x2="0" y2="4" stroke={ink.primary} stroke-width="1.6" />
        </pattern>
      </defs>
      {#key preset.key}
        <g in:fade={{ duration: prefersReducedMotion.current ? 0 : 250 }}>
          {#each flows.heads as head (head.text)}
            <text
              x={head.x}
              y={16}
              text-anchor={head.anchor}
              font-size="11"
              fill={ink.secondary}
              pointer-events="none">{head.text}</text
            >
          {/each}
          <!-- Ribbons have a thin black edge, but for those so thin that it would hide their colour. -->
          {#each flows.links as l (l.key)}
            <path
              role="presentation"
              d={l.d}
              fill={LENDER_KINDS[l.kind].fill}
              fill-opacity={ribbon(l)}
              stroke={l.h < 2 ? LENDER_KINDS[l.kind].fill : ink.primary}
              stroke-width="0.5"
              stroke-opacity={ribbon(l)}
              onpointerenter={() => (at = l.key)}
            />
          {/each}
          {#each flows.nodes as n (n.key)}
            <rect
              x={n.x}
              y={n.y}
              width={BAR}
              height={Math.max(n.h, 1.5)}
              fill={fill(n)}
              stroke={n.key === at || n.dim === "kind"
                ? ink.primary
                : n.unknown
                  ? ink.secondary
                  : "none"}
              stroke-width={n.key === at ? 2 : 1}
              pointer-events="none"
            />
            <rect
              role="presentation"
              x={n.x - 4}
              y={n.y - flows.nodePad / 2}
              width={BAR + 8}
              height={n.h + flows.nodePad}
              fill="transparent"
              onpointerenter={() => (at = n.key)}
            />
          {/each}
          {#each flows.labels as l (l.node.key)}
            <text
              x={l.x}
              y={l.y - ((l.rows - 1) * LINE) / 2}
              dy="0.32em"
              text-anchor={l.anchor}
              font-size={font}
              fill={ink.primary}
              pointer-events="none"
            >
              {#each l.lines as line, i (i)}
                <tspan x={l.x} dy={i === 0 ? 0 : LINE}>{line}</tspan>
              {/each}
              {#if l.count !== ""}
                {#if l.inline}
                  <tspan fill={ink.tinted} dx="6">{l.count}</tspan>
                {:else}
                  <tspan x={l.x} dy={LINE} fill={ink.secondary}>{l.count}</tspan>
                {/if}
              {/if}
            </text>
          {/each}
        </g>
      {/key}
    </svg>
    {#if link}
      <Tip
        {...beside(pointer.x, width, 16)}
        top={tipTop(pointer.y)}
        title={link.gap === 0
          ? `${link.source.label} → ${link.target.label}`
          : `${LENDER_KINDS[link.kind].plural}: ${link.source.label} → ${link.target.label}`}
        facts={linkFacts(link)}
      />
    {:else if node}
      {@const n = node}
      <Tip
        {...beside(n.x + BAR / 2, width, BAR + 6)}
        top={tipTop(n.y + n.h / 2)}
        title={n.label}
        facts={[
          { label: "Loans", value: formatCompact(n.loans), strong: true },
          { label: "Of all loans", value: pct(n.loans / products.loans) },
        ]}
      >
        <p class="mb-1 max-w-72 whitespace-normal text-secondary">{n.gloss}</p>
        {#if n.column !== 0}
          <table>
            <tbody>
              {#each LENDER_KIND_ORDER as kind (kind)}
                <tr>
                  <td class="pr-3">
                    <span
                      class="mr-1.5 inline-block size-2.5 rounded-[2px] border border-ink align-[-1px]"
                      style:background-color={LENDER_KINDS[kind].fill}
                    ></span>{LENDER_KINDS[kind].plural}
                  </td>
                  <td class="pr-2 text-right">{formatCompact(n.byKind[kind])}</td>
                  <td class="text-right text-secondary">{pct(n.byKind[kind] / n.loans)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        {/if}
      </Tip>
    {/if}
  {/if}
</div>
